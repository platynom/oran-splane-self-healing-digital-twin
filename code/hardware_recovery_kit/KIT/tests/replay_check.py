"""Offline verification: replay 8 Dec frozen-extractor deep CSVs through healer_hw.py (actions mocked).
Usage: replay_check.py <deep_csv_dir> <out_dir>.  8 Dec data = development data, not evidence."""
import glob, json, os, subprocess, sys, collections, csv
from concurrent.futures import ThreadPoolExecutor
KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
deep, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
jobs = []
for f in sorted(glob.glob(os.path.join(deep, "*__full.csv"))):
    n = os.path.basename(f)[:-9]
    jobs.append(("run2", n, f))
    if n.startswith(("null", "b2", "leadin", "overnight", "a1_", "a2_")): jobs.append(("run1", n, f))
def go(j):
    run, n, f = j; log = os.path.join(out, f"{run}__{n}.jsonl")
    if os.path.exists(log): os.unlink(log)
    subprocess.run([sys.executable, os.path.join(KIT, "healer", "healer_hw.py"), "--mode", "act", "--run", run,
                    "--label", n, "--replay", f, "--log", log], check=True)
    L = [json.loads(l) for l in open(log)]
    ev = [l for l in L if l["kind"] == "EVAL"]; t_first = ev[0]["t_epoch"] - 13 if ev else 0
    acts = [(l["target"], round(l["t_epoch"] - t_first, 1)) for l in L if l["kind"] == "ACT"]
    esc = [l["reason"][:90] for l in L if l["kind"] == "ESCALATE"]
    return dict(run=run, slice=n, evals=len(ev), attack_evals=sum(e.get("verdict") == "ATTACK" for e in ev),
                acts=";".join(f"{t}@{s}s" for t, s in acts), first_act_s=acts[0][1] if acts else "",
                escalations=len(esc), first_escalation=esc[0] if esc else "")
with ThreadPoolExecutor(2) as ex: R = list(ex.map(go, jobs))
with open(os.path.join(out, "replay_check.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=R[0].keys()); w.writeheader(); w.writerows(R)
def cls(s): return "overnight" if s.startswith("overnight") else s.rsplit("_r", 1)[0]
agg = collections.defaultdict(lambda: collections.Counter())
for r in R:
    k = (r["run"], cls(r["slice"])); agg[k]["slices"] += 1; agg[k]["with_ACT"] += bool(r["acts"]); agg[k]["with_ESC"] += r["escalations"] > 0
    agg[k]["evals"] += r["evals"]
for k in sorted(agg): print(k, dict(agg[k]))
for r in R:
    if r["acts"]: print("ACT", r["run"], r["slice"], r["acts"])
