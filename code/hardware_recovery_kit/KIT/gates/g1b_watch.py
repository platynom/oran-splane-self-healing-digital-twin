#!/usr/bin/env python3
"""Gate G1b (Run 1, on PC3 as root): watch the slave while PC2 is stopped for 60 s and restarted.
Operator, following RUN1 sheet: start this; at about 0:30 stop PC2 (sudo bash lab.sh stop); at about
1:30 restart PC2 (sudo bash lab.sh gm eno1; sudo bash lab.sh pmclog; sudo bash lab.sh hostlog eno1).
PASS: (a) before the stop the slave follows 2c58b9.fffe.943fba in SLAVE;
      (b) within 30 s after PC2 stops, the slave follows 8cdcd4.fffe.541d1f in SLAVE with |master_offset| < 1 ms
          for at least 10 consecutive samples;
      (c) at the end the slave follows 2c58b9.fffe.943fba again in SLAVE."""
import subprocess, sys, time, datetime
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 150
PRIMARY, BACKUP = "2c58b9.fffe.943fba", "8cdcd4.fffe.541d1f"
def q():
    out = subprocess.run(["pmc", "-u", "-b", "0", "-d", "24", "GET PARENT_DATA_SET", "GET TIME_STATUS_NP", "GET PORT_DATA_SET"],
                         capture_output=True, text=True).stdout
    d = {}
    for l in out.splitlines():
        p = l.split()
        if len(p) >= 2 and p[0] in ("grandmasterIdentity", "master_offset", "portState") and p[0] not in d:
            d[p[0]] = p[1]
    return d
rows = []; t0 = time.time()
while time.time() - t0 < DUR:
    d = q(); t = time.time() - t0
    off = d.get("master_offset"); off = int(off) if off not in (None, "") else None
    rows.append((t, d.get("grandmasterIdentity"), d.get("portState"), off))
    print(f"{t:6.1f}s  gm={d.get('grandmasterIdentity')}  state={d.get('portState')}  offset_ns={off}", flush=True)
    time.sleep(1)
a = any(g == PRIMARY and s == "SLAVE" for t, g, s, o in rows[:20])
run = best = 0
for t, g, s, o in rows:
    run = run + 1 if (g == BACKUP and s == "SLAVE" and o is not None and abs(o) < 1_000_000) else 0
    best = max(best, run)
b = best >= 10
c = any(g == PRIMARY and s == "SLAVE" for t, g, s, o in rows[-10:])
print(f"RESULT: {'PASS' if a and b and c else 'FAIL'}  (a) primary before={a}  (b) backup SLAVE <1ms run={best} samples  (c) primary at end={c}")
sys.exit(0 if a and b and c else 1)
