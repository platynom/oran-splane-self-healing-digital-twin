#!/usr/bin/env python3
"""V1-V8 Comprehensive Independent Verification -> OUT/report/VERIFICATION.md & results/verification_v1_v8.json."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
sys.path.insert(0, str(OUT / "work"))

from step4b_train_eval import aggregate_runs_32, compute_run_metrics, compute_win_metrics

VERBATIM_31_38 = """3.1 Data: D1 168 detection runs (14 scenarios x 12 reps; C1/C2/C3 design_id groups kept together). D2 140 recovery runs. D3 328 hardware benign segments (session 1). D4 de-duplicated TIMESAFE sessions.
3.2 Label-free run aggregation (used for every test number): score all windows of the run. Run = ATTACK if >= 2 windows are ATTACK; else UNKNOWN if >= 1 window is UNKNOWN; else BENIGN. Report window-level metrics too.
3.3 Splits (by run; design_id groups never split):
   S-HELD: per scenario reps 1–8 train, 9–10 calibration, 11–12 test; 5 rotations of rep blocks.
   S-LOSO: leave-one-scenario-out for ALL 13 non-UNKNOWN scenarios (8 attack, 5 benign); train+calibrate on the other 12; test on the held-out one (all 12 runs).
   S-HW: train/calibrate on D1; test on D3 with RAW lab context (no emulated_gm_identities). Variant S-HW-COMM: commissioning calibration on the chronologically first 20% of D3 segments (benign only, no labels needed beyond "commissioning period"), test on the remaining 80%.
   S-TS: train/calibrate on D1; test on D4. Variant S-TS-COMM: commissioning calibration on the chronologically first 20% of each TIMESAFE benign session, test on the rest.
3.4 Decision layer (the AI functions being tested):
   (a) Classifier: M-GBT (HistGradientBoosting) and M-TF (small Transformer on frame sequences), identity-invariant features + context features, as in PREV but with any feature measuring absolute time, run length, or capture start offset removed.
   (b) Benign acceptance (open-set, conformal): a window may be called BENIGN only if its benign-class conformal p-value (nonconformity fitted on benign calibration windows, using a k-NN distance in standardized feature space AND the classifier score) is >= alpha. ATTACK if the attack-class conformal set contains only ATTACK. Otherwise UNKNOWN. alpha = 0.05 primary, 0.10 secondary.
   (c) Commissioning calibration (S-HW-COMM, S-TS-COMM): recompute only the benign nonconformity calibration set from the commissioning period; the classifier is not retrained.
   (d) Ablations: no-context; no benign-acceptance (plain argmax); identity-using M-ID (raw MAC/clockIdentity encoded).
   Comparators: rule v3, rule v4 (raw context), base rule, always-BENIGN.
3.5 Hypotheses (pass/fail exactly as written; Wilson 95% CI on every proportion; McNemar exact at run level vs rule v3):
   H1 (context, N1): best model with context has run-level balanced accuracy >= 5 pp higher than the same model without context on S-HELD (McNemar p < 0.05), AND B_bc_replacement false-ATTACK <= 8.3% of test runs.
   H2 (abstention, N2): on S-HELD, B_unplanned -> UNKNOWN in >= 83% of test runs; false-ATTACK on known benign test runs <= 5%; UNKNOWN on known benign test runs <= 20%.
   H3 (identity shortcut, N3): identity-invariant model beats M-ID by >= 5 pp balanced accuracy on S-TS OR on S-HW (benign accuracy), where identities differ from training.
   H4 (hardware, N4): S-HW-COMM false-ATTACK <= 3 of the test segments (raw context); report S-HW (no commissioning) too.
   H5 (open set): on S-LOSO, every held-out ATTACK scenario predicted BENIGN in <= 20% of its runs; every held-out BENIGN scenario predicted ATTACK in <= 20% of its runs.
   H6 (cross-dataset): on S-TS or S-TS-COMM, window-level attack recall >= 0.80 at benign false-ATTACK <= 0.05.
   H7 (fusion): on D2 offline replay, policy "act only if rule = ATTACK and model != BENIGN" loses 0 restorations and vetoes >= 90% of B_bc_replacement false ATTACKs.
   H8 (rule repair, N6): the synthesized clause (Part 5) removes >= 90% of rule false-ATTACKs on benign D1 runs plus D3 segments, with 0 attack runs in D1 changing away from ATTACK.
3.6 Results that fail are reported as FAIL with numbers. No re-labelling of a FAIL as PASS. Extra analyses are labelled EXPLORATORY.
3.7 Fingerprint probe (diagnostic, pre-specified): train M-GBT to predict scenario ID among the 5 benign scenarios using the final feature set; report accuracy vs chance (0.20) and top-10 permutation-importance features. Report only; do not use it to change features after freezing.
3.8 Recovery-harm predictor (N5, EXPLORATORY): on D2, predict "action would be harmful" (action taken on a benign run, or action during a real benign outage) from pre-action windows; leave-one-scenario-out; report AUROC and the B3 r17 case. No pass/fail claim."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_v1() -> Dict[str, Any]:
    frozen_p = OUT / "prereg" / "FROZEN_PREREG_V2.json"
    prereg_p = OUT / "prereg" / "PREREG_V2.md"
    notes_p = OUT / "prereg" / "IMPLEMENTATION_NOTES.md"
    meta = json.loads(frozen_p.read_text(encoding="utf-8"))
    m_prereg = prereg_p.stat().st_mtime
    m_frozen = frozen_p.stat().st_mtime
    model_files = [p for p in (OUT / "models").rglob("*") if p.is_file()]
    bad_mtime = [p.name for p in model_files if p.stat().st_mtime <= m_prereg or p.stat().st_mtime <= m_frozen]
    ok = (
        sha256_file(prereg_p) == meta["prereg_v2_md_sha256"]
        and sha256_file(notes_p) == meta["implementation_notes_md_sha256"]
        and meta.get("models_dir_file_count_at_freeze") == 0
        and len(model_files) > 0
        and len(bad_mtime) == 0
    )
    return {"passed": ok, "n_models": len(model_files), "bad_mtime_models": bad_mtime, "frozen_utc": meta.get("frozen_utc")}


def check_v2() -> Dict[str, Any]:
    raw = (OUT / "prereg" / "PREREG_V2.md").read_text(encoding="utf-8")
    norm_actual = raw.replace("\r\n", "\n").rstrip("\n")
    norm_exp = VERBATIM_31_38.replace("\r\n", "\n").rstrip("\n")
    return {
        "passed": norm_actual == norm_exp,
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "expected_norm_sha256": hashlib.sha256(norm_exp.encode("utf-8")).hexdigest(),
    }


def check_v3() -> Dict[str, Any]:
    lk = json.loads((OUT / "results" / "leakage_checks.json").read_text(encoding="utf-8"))
    ctx_hw = json.loads((OUT / "data" / "context_hw_raw.json").read_text(encoding="utf-8"))
    return {"passed": bool(lk["all_passed"] and ctx_hw.get("emulated_gm_identities") == []), "leakage": lk, "hw_emulated": ctx_hw.get("emulated_gm_identities")}


def check_v4() -> Dict[str, Any]:
    rr = json.loads((OUT / "results" / "rule_reproduction.json").read_text(encoding="utf-8"))
    d3 = rr["d3_raw_run_counts"]
    d1_v3 = rr["d1_v3_per_scenario"]
    ok = (
        d3["v3"].get("ATTACK") == 328
        and d3["v4_raw"].get("ATTACK") == 328
        and d3["base"].get("BENIGN") == 328
        and d1_v3.get("B_bc_replacement", {}).get("ATTACK") == 12
        and d1_v3.get("B_unplanned_failover", {}).get("UNKNOWN") == 12
    )
    return {"passed": ok, "d3_raw_run_counts": d3}


def check_v5() -> Dict[str, Any]:
    met = json.loads((OUT / "results" / "metrics.json").read_text(encoding="utf-8"))
    res_dir = OUT / "results"
    rd1 = pd.read_csv(res_dir / "rule_d1_runs.csv")
    rd3 = pd.read_csv(res_dir / "rule_d3_runs.csv")
    v3_d1_map = dict(zip(rd1["run_id"], rd1["v3_verdict"]))
    v3_d3_map = dict(zip(rd3["run_id"], rd3["v3_verdict"]))

    mismatches = []
    checked = 0
    for split, mlist, ref_v3, is_w in [
        ("S-HELD", ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"], v3_d1_map, False),
        ("S-LOSO", ["M-GBT_ctx", "M-TF_ctx"], v3_d1_map, False),
        ("S-HW", ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"], v3_d3_map, False),
        ("S-HW-COMM", ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"], v3_d3_map, False),
        ("S-TS", ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"], None, True),
        ("S-TS-COMM", ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"], None, True),
    ]:
        safe_s = split.replace("-", "_").lower()
        for mname in mlist:
            safe_m = mname.replace("-", "_")
            wdf = pd.read_csv(res_dir / f"predictions_{safe_s}_{safe_m}_win.csv")
            w0 = wdf[wdf["seed"] == 0].copy()
            for pcol in ["pred_a05", "pred_a10", "pred_argmax"]:
                w_rec = compute_win_metrics(w0, pcol)
                if not is_w:
                    r_rec = compute_run_metrics(
                        pd.concat([aggregate_runs_32(gf, pcol) for _, gf in w0.groupby("fold", sort=False)], ignore_index=True),
                        ref_v3_map=ref_v3,
                    )
                else:
                    r_rec = w_rec
                stored = met[split][mname][pcol]["seed0"]
                checked += 2
                if abs(r_rec["balanced_acc"] - stored["run"]["balanced_acc"]) > 1e-6:
                    mismatches.append((split, mname, pcol, "run_bal", r_rec["balanced_acc"], stored["run"]["balanced_acc"]))
                if abs(w_rec["balanced_acc"] - stored["win"]["balanced_acc"]) > 1e-6:
                    mismatches.append((split, mname, pcol, "win_bal", w_rec["balanced_acc"], stored["win"]["balanced_acc"]))
    return {"passed": len(mismatches) == 0, "metrics_checked": checked, "mismatches": mismatches}


def check_v6() -> Dict[str, Any]:
    snap = json.loads((OUT / "work" / "pre_snapshot_v2.json").read_text(encoding="utf-8"))
    exp_files = snap["files"]
    cur_rels = set()
    modified, size_mismatch = [], []
    for idx, p in enumerate(sorted(ROOT.rglob("*"))):
        if not p.is_file() or OUT in p.parents:
            continue
        rel = str(p.relative_to(ROOT))
        cur_rels.add(rel)
        if rel not in exp_files:
            continue
        st = p.stat()
        e = exp_files[rel]
        if st.st_size != e["size"]:
            size_mismatch.append(rel)
        elif sha256_file(p) != e["sha256"]:
            modified.append(rel)
        if (idx + 1) % 25000 == 0:
            print(f"[V6] verified {idx + 1} files outside OUT...", flush=True)
    added = sorted(cur_rels - set(exp_files.keys()))
    deleted = sorted(set(exp_files.keys()) - cur_rels)
    ok = (len(added) == 0 and len(deleted) == 0 and len(modified) == 0 and len(size_mismatch) == 0)
    return {
        "passed": ok,
        "expected_file_count": len(exp_files),
        "current_file_count": len(cur_rels),
        "added": added[:20],
        "deleted": deleted[:20],
        "modified": modified[:20],
        "size_mismatch": size_mismatch[:20],
    }


def check_v7() -> Dict[str, Any]:
    phone_re = re.compile(r"(?:^|[\s:(])(?:\+?\d{1,3}[\s.-])?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?:$|[\s),.])")
    hits = []
    for sub in ["prereg", "results", "report", "work"]:
        for p in (OUT / sub).rglob("*"):
            if not p.is_file() or p.suffix.lower() not in {".md", ".txt", ".json", ".csv", ".py"}:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(txt.splitlines(), 1):
                if phone_re.search(line):
                    hits.append(f"{p.relative_to(OUT)}:{lineno}")
    du = shutil.disk_usage("C:\\")
    free_gb = round(du.free / (1024 ** 3), 4)
    return {"passed": (len(hits) == 0 and free_gb >= 4.0), "phone_hits": hits, "free_gb_end": free_gb}


def check_v8() -> Dict[str, Any]:
    v8 = json.loads((OUT / "results" / "v8_hypothesis_table.json").read_text(encoding="utf-8"))
    rpt_p = OUT / "report" / "AI_LAYER_V2_REPORT.md"
    if not rpt_p.exists():
        return {"passed": False, "reason": "AI_LAYER_V2_REPORT.md missing"}
    rpt = rpt_p.read_text(encoding="utf-8")
    missing = []
    for row in v8:
        h, v = row["hypothesis"], row["verdict"]
        if h not in rpt or v not in rpt:
            missing.append((h, v))
    return {"passed": len(missing) == 0 and len(v8) == 8, "n_hypotheses": len(v8), "missing": missing, "verdicts": {r["hypothesis"]: r["verdict"] for r in v8}}


def main() -> None:
    print("[V1..V8] Running full verification suite...", flush=True)
    res = {
        "V1_freeze_order": check_v1(),
        "V2_prereg_verbatim": check_v2(),
        "V3_leakage_hygiene": check_v3(),
        "V4_rule_sanity": check_v4(),
        "V5_metrics_recomputation": check_v5(),
        "V7_phone_and_disk": check_v7(),
        "V8_hypothesis_consistency": check_v8(),
        "V6_outside_out_immutable": check_v6(),
    }
    all_ok = all(v["passed"] for v in res.values())
    res["ALL_PASSED"] = all_ok
    (OUT / "results" / "verification_v1_v8.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    lines = [
        "# Verification Report (`V1–V8`)",
        "",
        f"**Overall Status:** `{'ALL PASSED' if all_ok else 'FAILURES DETECTED'}`",
        "",
        "| Check | Status | Summary |",
        "|---|---|---|",
    ]
    for k, v in res.items():
        if k == "ALL_PASSED":
            continue
        st = "PASS" if v["passed"] else "FAIL"
        summary = json.dumps({sk: sv for sk, sv in v.items() if sk not in ("passed", "leakage")})[:240]
        lines.append(f"| `{k}` | **{st}** | `{summary}` |")
    (OUT / "report" / "VERIFICATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[DONE] V1-V8 ALL_PASSED =", all_ok)


if __name__ == "__main__":
    main()
