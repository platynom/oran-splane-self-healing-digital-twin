from pathlib import Path
from collections import Counter
import ast
import difflib
import hashlib
import os
import random
import shutil
import subprocess
import sys
import traceback
import warnings

import joblib
import numpy as np
import pandas as pd
import pyarrow
import scipy
import sklearn
import torch

OUT = Path(__file__).resolve().parent
REPLAY = OUT.parent / "frozen_AI_replay"
PROJECT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
RUN12 = PROJECT / "12_AI_LAYER_V2_2026-11-22"
TRAIN = RUN12 / "work"
MODELS = RUN12 / "models"
RUN11 = PROJECT / "11_AI_LAYER_2026-11-22"
ENV = RUN11 / "env"
GATE = OUT / "reproduction"
GATE.mkdir(exist_ok=True)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
# Match the training code and keep GPU out of the replay.
torch.set_num_threads(4)
MODEL_NAMES = ("M-GBT_ctx", "M-GBT_noctx", "M-ID")
TF_NAMES = ("M-TF_ctx", "M-TF_noctx")
SEEDS = range(5)
CAL_MODES = ("S-HW (as trained)", "S-HW-COMM (lead-in recalibrated)")
MODES = ("pred_a05", "pred_a10", "pred_argmax")
NATIVE_PATH = "/tmp/s2in/C_project/12_AI_LAYER_V2_2026-11-22/models/"
MODEL_HASHES = {}
REPORT = ["# M-TF evaluation on 8 December hardware data", ""]
VERSIONS = {
 "Python": sys.version.split()[0], "scikit-learn": sklearn.__version__, "PyTorch": torch.__version__,
 "NumPy": np.__version__, "pandas": pd.__version__, "PyArrow": pyarrow.__version__,
 "SciPy": scipy.__version__, "joblib": joblib.__version__,
}
REPORT += ["## Environment", "", "CPU inference in the original Run 11 environment reused by Run 12.", ""]
REPORT += [f"- {name} {version}" for name, version in VERSIONS.items()]
REPORT += ["", "Run 12 PROGRESS.md identifies the interpreter. Run 11 PROGRESS.md and its requirements_frozen.txt record the package pins.", ""]

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def model_path(kind,seed,extension):
    return MODELS / f"{kind}_rot0_seed{seed}{extension}"

def record_models(kinds, model_ext):
    for kind in kinds:
        for seed in SEEDS:
            for ext in (model_ext, "_cal.joblib"):
                path = model_path(kind,seed,ext)
                MODEL_HASHES[path.name] = sha256(path)

INPUTS = [p for p in REPLAY.iterdir() if p.is_file()]
INPUTS += [p for folder in (MODELS, TRAIN, RUN12/"prereg") for p in folder.rglob("*") if p.is_file()]
INPUTS += [RUN12/"PROGRESS.md",RUN11/"PROGRESS.md",ENV/"pyvenv.cfg",ENV/"requirements_frozen.txt",Path(sys.executable)]
INPUTS = list(dict.fromkeys(INPUTS))
def stamps():
    return {p:(st.st_size,st.st_mtime_ns) for p in INPUTS if p.is_file() for st in [p.stat()]}
BEFORE = stamps()

def diff_sources(expected, actual):
    left = expected.read_text(encoding="utf-8-sig").splitlines()
    right = actual.read_text(encoding="utf-8-sig").splitlines()
    return list(difflib.unified_diff(left,right,fromfile="expected/"+expected.name,tofile="reproduced/"+actual.name,lineterm=""))

def add_text(path,language):
    REPORT.extend([f"### {path.name}", "", "~~~"+language, path.read_text(encoding="utf-8-sig").strip(), "~~~", ""])

def verify_input_hashes():
    pins = {}
    for line in (REPLAY/"SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines():
        checksum,basename = line.split(maxsplit=1)
        pins[basename] = checksum
    filenames = ("score_ai.py","comm_sens.py","ai_helpers.py","ptp_features_v2.py","windows_v2.parquet",
                 "seq_v2.npz","ai_summary.csv","comm_sensitivity.txt")
    for name in filenames:
        actual = sha256(REPLAY/name)
        if actual != pins[name]:
            raise ValueError(f"Frozen replay input checksum mismatch for {name}: {actual} vs {pins[name]}")
    REPORT.extend([f"Validated saved SHA-256 values for all {len(filenames)} frozen replay inputs and references.", ""])

def reproduction():
    REPORT.extend(["## Reproduction gate", ""])
    for name in ("ai_helpers.py","ptp_features_v2.py","windows_v2.parquet"):
        shutil.copyfile(REPLAY/name,GATE/name)
    for name, stdout in (("score_ai.py","score_ai_stdout.txt"),("comm_sens.py","comm_sensitivity.txt")):
        body=(REPLAY/name).read_bytes()
        if body.count(NATIVE_PATH.encode())!=1:
            raise ValueError(f"Unexpected model path declaration in {name}")
        adjusted=body.replace(NATIVE_PATH.encode(),(MODELS.as_posix()+"/").encode())
        (GATE/name).write_bytes(adjusted)
        print(f"Reproducing {name} using the frozen implementation.",flush=True)
        with (GATE/stdout).open("wb") as log, (GATE/(name+".stderr.txt")).open("wb") as err:
            cmd=[sys.executable,"-B",name]
            completed=subprocess.run(cmd,cwd=GATE,stdout=log,stderr=err,check=False)
        if completed.returncode!=0:
            err_text=(GATE/(name+".stderr.txt")).read_text(encoding="utf-8",errors="replace")
            raise RuntimeError(f"{name} exited {completed.returncode}.\n{err_text[-5000:]}")
    diffs=[]
    for name in ("ai_summary.csv","comm_sensitivity.txt"):
        diff=diff_sources(REPLAY/name,GATE/name)
        if diff: diffs.extend(diff)
    if diffs:
        REPORT.extend(["**FAIL.** The reference outputs differ. M-TF scoring and sensitivity are not done.", "",
                       "~~~diff", *diffs, "~~~",""])
        return False
    REPORT.extend(["**PASS.** All 18 summary rows and all three commissioning-sensitivity lines match exactly after normalizing line endings. The only source adjustment was the model directory.",""])
    add_text(GATE/"ai_summary.csv","csv")
    add_text(GATE/"comm_sensitivity.txt","text")
    return True

def verdict(windows):
    if (windows=="ATTACK").sum()>=2:
        return "ATTACK"
    return "UNKNOWN" if (windows=="UNKNOWN").any() else "BENIGN"

def rebuild_tf(p,seed,with_context,training):
    # The checkpoint's saved NumPy normalization arrays require these known constructors.
    names = torch.serialization.get_unsafe_globals_in_checkpoint(p)
    constructors = {
        "numpy._core.multiarray._reconstruct": np._core.multiarray._reconstruct,
        "numpy.core.multiarray._reconstruct": np._core.multiarray._reconstruct,
        "numpy.ndarray": np.ndarray,
        "numpy.dtype": np.dtype,
    }
    unexpected = set(names) - set(constructors)
    if unexpected:
        raise ValueError(f"Unexpected checkpoint globals in {p.name}: {sorted(unexpected)}")
    safe=[(constructors[n],n) for n in names]+[np.dtypes.Float32DType]
    with torch.serialization.safe_globals(safe):
        saved = torch.load(p,map_location="cpu",weights_only=True)
    assert set(saved)=={"state_dict","with_context","seq_mean","seq_std","ctx_med","ctx_scale"}
    assert saved["with_context"]==with_context
    wrapper=training.TFWrapper(with_context=with_context,seed=seed)
    for attr in ("seq_mean","seq_std","ctx_med","ctx_scale"):
        setattr(wrapper,attr,saved[attr])
    wrapper.model=training.CompactTransformerClassifier(seq_dim=wrapper.seq_dim,ctx_dim=wrapper.ctx_dim)
    wrapper.model.load_state_dict(saved["state_dict"],strict=True)
    return wrapper

def sensitivity_line(label, g):
    benign=g[g.truth_label=="BENIGN"]
    attacks=g[g.truth_label=="ATTACK"]
    pairs={c:f"A{(x.pred=='ATTACK').mean():.2f}/U{(x.pred=='UNKNOWN').mean():.2f}" for c,x in attacks.groupby("cls")}
    return f"{label} | benign segs {len(benign)//5} UNKNOWN {(benign.pred=='UNKNOWN').mean():.2f} ATTACK {(benign.pred=='ATTACK').mean():.3f} | {pairs}"

def mtf():
    # Load the original training classes and constants. Importing does not invoke main().
    sys.path.insert(0,str(TRAIN))
    import step4b_train_eval as training
    training_features=sys.modules["ptp_features_v2"]
    sys.path.insert(0,str(GATE))
    import ai_helpers as scoring
    assert training_features.CORE_FEATURES_V2==scoring.CORE_FEATURES_V2
    assert training_features.CONTEXT_FEATURES_V2==scoring.CONTEXT_FEATURES_V2
    assert scoring.ALPHAS==[0.05,0.10]
    # Reuse the original summary function text. The reference script's top-level scorer is not executed here.
    body=(REPLAY/"score_ai.py").read_text(encoding="utf-8-sig")
    node=next(node for node in ast.parse(body).body if isinstance(node,ast.FunctionDef) and node.name=="summ")
    globals_={"pd":pd}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(REPLAY/"score_ai.py"),"exec"),globals_)
    summarize=globals_["summ"]

    raw = pd.read_parquet(REPLAY/"windows_v2.parquet")
    with np.load(REPLAY/"seq_v2.npz",allow_pickle=False) as data:
        seq_raw=data["seq"]
    assert seq_raw.shape==(len(raw),64,23),seq_raw.shape
    keep=~((raw.cls=="null_switch")&raw.part.isin(["pre","inj"]))
    windows=raw.loc[keep].reset_index(drop=True)
    seq=seq_raw[keep.to_numpy()]
    commission=windows.cls=="leadin"
    evaluate=~commission
    overnight=windows.slice.str.extract(r"overnight_(\d+)")[0].astype(float)
    groups=["run_id","cls","part","truth_label"]
    segment_sizes=windows.groupby(groups).size()
    assert segment_sizes.between(5,7).all(),Counter(segment_sizes)
    assert not windows.duplicated(["run_id","win_idx"]).any()
    sensitivity_masks={
      "lead-in 15 min":commission,
      "lead-in + 2 h overnight":commission|(overnight<12),
      "lead-in + 6 h overnight":commission|(overnight<36),
    }
    out, sensitivity, samples = [], {name:[] for name in sensitivity_masks}, {}
    reference_rows=windows.loc[evaluate,groups].copy()
    sizes=reference_rows.groupby(groups).size()
    sample_keys=random.Random(20261211).sample(list(sizes.index),3)
    recorder={"model":"M-TF_ctx","seed":0,"cal":CAL_MODES[1],"mode":"pred_a05"}
    for kind in TF_NAMES:
        with_context = kind=="M-TF_ctx"
        core=training.CORE_FEATURES_V2
        ctx=training.CONTEXT_FEATURES_V2
        X=windows[core+ctx if with_context else core].to_numpy(dtype=np.float64)
        context=windows[ctx].to_numpy(dtype=np.float32) if with_context else None
        print(f"{kind}: conformal feature dimensions={X.shape[1]}",flush=True)
        for seed in SEEDS:
            model=rebuild_tf(model_path(kind,seed,".pt"),seed,with_context,training)
            p=model.predict_proba(seq,context)
            assert len(p)==len(windows) and np.isfinite(p).all()
            cal=joblib.load(model_path(kind,seed,"_cal.joblib"))
            assert cal["k"]==5 and cal["center"].shape==(X.shape[1],)
            calibrated=scoring.make_comm_calibrator(cal,X[commission.values],p[commission.values],
                                                    windows.loc[commission,"run_id"].to_numpy())
            for mode_cal, mode_model in zip(CAL_MODES,(cal,calibrated)):
                conf=scoring.apply_conformal(X[evaluate.values],p[evaluate.values],mode_model)
                D=reference_rows.copy()
                for mode in MODES:
                    D["pred"]=conf[mode]
                    result=D.groupby(groups).pred.agg(verdict).reset_index()
                    result["model"],result["seed"],result["cal"],result["mode"]=kind,seed,mode_cal,mode
                    out.append(result)
                    if (kind,seed,mode_cal,mode)==tuple(recorder.values()):
                        indices=D.groupby(groups).indices
                        for k in sample_keys:
                            raw_preds=D.iloc[indices[k]].pred.tolist()
                            samples[k]=raw_preds
                if with_context and mode_cal==CAL_MODES[1]:
                    selected=D[groups].copy()
                    selected["pred"]=conf["pred_a05"]
                    sensitivity["lead-in 15 min"].append(selected.groupby(["run_id","cls","truth_label"]).pred.agg(verdict).reset_index())
            if with_context:
                for label,mask in list(sensitivity_masks.items())[1:]:
                    ev=~mask
                    c=scoring.make_comm_calibrator(cal,X[mask.values],p[mask.values],windows.loc[mask,"run_id"].to_numpy())
                    conf=scoring.apply_conformal(X[ev.values],p[ev.values],c)
                    data=windows.loc[ev,["run_id","cls","truth_label"]].copy()
                    data["pred"]=conf["pred_a05"]
                    sensitivity[label].append(data.groupby(["run_id","cls","truth_label"]).pred.agg(verdict).reset_index())
            print(f"Finished {kind} seed {seed}.",flush=True)

    R=pd.concat(out,ignore_index=True)
    assert len(R)==len(sizes)*len(TF_NAMES)*len(SEEDS)*len(CAL_MODES)*len(MODES)
    assert not R.duplicated(groups+list(recorder)).any()
    S=R.groupby(["model","cal","mode"]).apply(summarize)
    assert len(S)==12 and set(S.benign_segs)=={5635}
    S.to_csv(OUT/"mtf_summary.csv")
    R.to_csv(OUT/"mtf_segment_verdicts.csv",index=False)
    sensitivity_rows=[sensitivity_line(label,pd.concat(results)) for label,results in sensitivity.items()]
    (OUT/"mtf_comm_sensitivity.txt").write_text("\n".join(sensitivity_rows)+"\n",encoding="utf-8")

    REPORT.extend(["## Transformer replay","",
        f"Row alignment verified for {len(raw):,} 6-second windows and the {tuple(seq_raw.shape)} sequence array. "
        f"After the frozen null-switch filter, {len(windows):,} windows remained. The lead-in supplied {int(commission.sum()):,} commissioning windows.",
        f"Used {len(training.CORE_FEATURES_V2)} core columns and {len(training.CONTEXT_FEATURES_V2)} context columns. "
        "Conformal k=5, alpha 0.05 and 0.10, unchanged thresholds, CPU inference only, seeds 0–4.",
        f"Kept the supplied segment IDs. Windows per evaluated segment: {dict(sorted(Counter(sizes).items()))}. "
        "The original builder retains final segments with five or six windows. The 42-second nominal window and those short tails were kept for parity.",
        f"Output contains {len(R):,} segment verdicts. Summary counts pool the five seeds exactly as the reference scorer does.", "",
        "## Results", "",
        "Attack-class cells are ATTACK share / UNKNOWN share. Benign counts are pooled seed-segment verdicts.", ""])
    table=pd.read_csv(OUT/"mtf_summary.csv",dtype=str)
    REPORT.append("| "+" | ".join(table.columns)+" |")
    REPORT.append("| "+" | ".join("---" for _ in table.columns)+" |")
    for row in table.itertuples(index=False,name=None):
        REPORT.append("| "+" | ".join(row)+" |")
    REPORT.append("")
    add_text(OUT/"mtf_comm_sensitivity.txt","text")

    REPORT.extend(["## Three independent segment checks","",
                   "Fixed random seed 20261211, M-TF_ctx seed 0, lead-in recalibrated, alpha 0.05. Counts below were recomputed from the saved prediction vectors independently of the aggregation function.",""])
    from_csv=pd.read_csv(OUT/"mtf_segment_verdicts.csv")
    for field,value in recorder.items():
        from_csv=from_csv[from_csv[field]==value]
    indexed=from_csv.set_index(groups).pred
    assert len(samples)==3
    for k, preds in samples.items():
        n_attack=preds.count("ATTACK")
        n_unknown=preds.count("UNKNOWN")
        hand="ATTACK" if n_attack>=2 else "UNKNOWN" if n_unknown else "BENIGN"
        actual=indexed.loc[k]
        assert hand==actual, (k,hand,actual)
        REPORT.append(f"- {k[0]} ({k[1]}, {k[2]}): {' / '.join(preds)}. ATTACK={n_attack}, UNKNOWN={n_unknown}. Recomputed {hand}, CSV {actual}.")
    REPORT.extend(["","## Not done","","None.",""])

try:
    if (sklearn.__version__,torch.__version__)!=("1.8.0","2.10.0+cpu"):
        raise RuntimeError("Installed package versions differ from the recorded environment.")
    verify_input_hashes()
    record_models(MODEL_NAMES,".joblib")
    if reproduction():
        record_models(TF_NAMES,".pt")
        mtf()
except Exception as exc:
    REPORT.extend(["## Not done", "", f"Evaluation could not complete exactly: {exc}", "", "~~~text",traceback.format_exc().strip(),"~~~",""])
    print(traceback.format_exc(),flush=True)
finally:
    after=stamps()
    REPORT.extend(["## Original-file verification",""])
    changes=sorted(str(p) for p in set(BEFORE)|set(after) if BEFORE.get(p)!=after.get(p))
    REPORT.append(f"All {len(BEFORE):,} original inputs retained their file size and modification time." if not changes else "Original input changes observed: "+", ".join(changes))
    REPORT.extend(["", "## Model and calibrator SHA-256", ""])
    REPORT.extend(f"- {name}: {h}" for name,h in sorted(MODEL_HASHES.items()))
    (OUT/"REPORT.md").write_text("\n".join(REPORT)+"\n",encoding="utf-8")
    files=sorted(p for p in OUT.rglob("*") if p.is_file() and p.name!="SHA256SUMS.txt")
    checksum_text="".join(f"{sha256(p)}  {p.relative_to(OUT).as_posix()}\n" for p in files)
    checksums=OUT/"SHA256SUMS.txt"
    checksums.write_text(checksum_text,encoding="utf-8")
    for line in checksums.read_text(encoding="utf-8").splitlines():
        digest,rel=line.split("  ",maxsplit=1)
        if sha256(OUT/rel)!=digest:
            raise RuntimeError(f"Output checksum failed: {rel}")
    print(f"Report saved. Verified {len(files)} output checksums.",flush=True)

