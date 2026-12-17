#!/usr/bin/env python3
"""Gate G3 (on PC3 after the 15-min lead-in): is the baseline clean enough to start the trials?
PASS: every pmc sample in the lead-in has portState SLAVE, grandmasterIdentity 2c58b9.fffe.943fba,
max |master_offset| <= 1,000,000 ns and 99.9th percentile < 150,000 ns.
8 Dec reference (MEASURED, 37,608 overnight samples): median 15.4 us, p99.9 112 us, max 135 us, none > 1 ms.
Usage: python3 g3_leadin_check.py <PC3 logs dir> <run1|run2>"""
import sys, os, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analysis"))
from analyse_healer import parse_pmc, parse_marks
d, run = sys.argv[1], sys.argv[2]
m = parse_marks(os.path.join(d, "events.csv")).get(f"leadin_{run}")
if not m or "start" not in m or "end" not in m:
    print(f"RESULT: FAIL (no complete leadin_{run} marks in events.csv)"); sys.exit(1)
S = [x for f in glob.glob(os.path.join(d, "pmc_*.log")) for x in parse_pmc(f) if m["start"] <= x["t"] < m["end"]]
if not S:
    print("RESULT: FAIL (no pmc samples in lead-in)"); sys.exit(1)
a = sorted(abs(x["offset"]) for x in S); n = len(a)
p999 = a[min(n - 1, int(0.999 * n))]; med = a[n // 2]
bad_state = sum(x.get("state") != "SLAVE" for x in S); bad_gm = sum(x.get("gm") != "2c58b9.fffe.943fba" for x in S)
over = sum(v > 1_000_000 for v in a)
print(f"lead-in {m['end']-m['start']:.0f}s  samples={n}  median={med/1e3:.1f}us  p99.9={p999/1e3:.1f}us  max={a[-1]/1e3:.1f}us  >1ms={over}  non-SLAVE={bad_state}  other-GM={bad_gm}")
ok = a[-1] <= 1_000_000 and p999 < 150_000 and bad_state == 0 and bad_gm == 0
print("RESULT:", "PASS" if ok else "FAIL - fix (NTP/timesyncd off, hotspot off on PC2/PC4), then redo the lead-in")
sys.exit(0 if ok else 1)
