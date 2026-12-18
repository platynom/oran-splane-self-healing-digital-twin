"""Development check of D4 on 8 Dec deep CSVs (complete non-overlapping 6 s windows). NOT evidence.
Usage: dev_check_d4.py <deep_csv_dir>"""
import sys, glob, os, csv, bisect, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "healer"))
import decision_rule_v5 as v5
PROV = ["2c:58:b9:94:3f:ba", "1c:69:7a:cb:dc:d4"]
agg = collections.defaultdict(lambda: [0, 0])
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv"))):
    n = os.path.basename(f)[:-4]; part = n.split("__")[1]
    if part == "full" and not n.startswith(("null", "b2", "overnight", "leadin")): continue
    if n.startswith("null") and part != "full": continue
    rows = sorted(csv.DictReader(open(f)), key=lambda r: int(r["capture_ts_ns"])); ts = [int(r["capture_ts_ns"]) for r in rows]
    c = n.split("__")[0]; c = "overnight" if c.startswith("overnight") else c.rsplit("_r", 1)[0]; key = f"{c}__{part}"
    k = 0
    while ts[0] + (k + 1) * 6e9 <= ts[-1]:
        sub = rows[bisect.bisect_left(ts, ts[0] + k * 6e9):bisect.bisect_left(ts, ts[0] + (k + 1) * 6e9)]
        agg[key][0 if v5.detect_unprovisioned_delayreq(sub, PROV, {}) else 1] += 1; k += 1
ben = 0
for key in sorted(agg):
    fi, no = agg[key]; print(f"{key:28s} fired {fi:5d} / {fi+no}")
    if not key.endswith("__inj"): ben += fi + no
print("benign windows:", ben)
