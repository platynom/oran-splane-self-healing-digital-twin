#!/usr/bin/env python3
"""Gate G2: healer in observe mode for 10 min with no trial. PASS = zero WOULD_ISOLATE/ACT records.
Usage: python3 g2_check.py <healer_G2_runX.jsonl>"""
import json, sys, collections
L = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
k = collections.Counter(r["kind"] for r in L)
v = collections.Counter(r.get("verdict") for r in L if r["kind"] == "EVAL")
iso = k.get("WOULD_ISOLATE", 0) + k.get("ACT", 0)
print(f"evaluations={k.get('EVAL',0)} verdicts={dict(v)} escalations={k.get('ESCALATE',0)} isolations={iso}")
for r in L:
    if r["kind"] in ("ESCALATE", "WOULD_ISOLATE", "ACT"): print("  ", r["t_wall"], r["kind"], r.get("target", ""), r.get("reason", "")[:120])
print("RESULT:", "PASS" if iso == 0 and k.get("EVAL", 0) >= 500 else "FAIL")
sys.exit(0 if iso == 0 and k.get("EVAL", 0) >= 500 else 1)
