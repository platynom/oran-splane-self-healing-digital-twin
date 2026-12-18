"""Generates ORDER_FROZEN.csv and bakes the trial lists into the per-PC runner files.
Randomised within replicate blocks, fixed seed (recorded)."""
import random, csv
SEED = 20261211
rng = random.Random(SEED)
rows = []
def block(run, name, items, b):
    items = items[:]; rng.shuffle(items)
    for base, arm in items: rows.append(dict(run=run, block=name, rep=f"r{b}", base=base, arm=arm))
for b in (1, 2, 3):
    block("run1", "failover", [("b3_gm_failover","ON"),("b3_gm_failover","OFF"),("b3b_unplanned_failover","ON"),("b3b_unplanned_failover","OFF")], b)
for b in (1, 2, 3):
    block("run1", "b4_attended", [("b4_cable_pull","ON"),("b4_cable_pull","OFF")], b)
for b in (1, 2, 3):
    it = [("a1_forged_sync","ON"),("a1_forged_sync","OFF"),("a2_fake_gm","ON"),("a2_fake_gm","OFF"),
          ("a3_flood","ON"),("c3_wholesecond","ON"),("null_switch","ON")]
    if b in (1, 2): it.append(("b2_cpu_stress","ON"))
    if b == 2: it += [("a3_flood","OFF"),("c3_wholesecond","OFF")]
    block("run2", "healer", it, b)
for i, r in enumerate(rows): r["order"] = i
with open("ORDER_FROZEN.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["order","run","block","rep","base","arm"]); w.writeheader(); w.writerows(rows)
def seq(run, blk): return " ".join(f"{r['base']}:{r['rep']}:{r['arm']}" for r in rows if r["run"]==run and r["block"]==blk)
s = open("oran_s3.base.sh").read()
s = s.replace("__SEQ_RUN1__", seq("run1","failover")).replace("__SEQ_RUN1_B4__", seq("run1","b4_attended")).replace("__SEQ_RUN2__", seq("run2","healer"))
open("oran_s3.sh","w").write(s)
PCS = {"run1": [("PC1_capture_NUC","capture","enp107s0"),("PC2_grandmaster_HPZ1","gm","eno1"),("PC3_slave_5Gbox","slave","enp108s0"),("PC4_standbyGM","pc4","enp3s0")],
       "run2": [("PC1_capture_NUC","capture","enp107s0"),("PC2_grandmaster_HPZ1","gm","eno1"),("PC3_slave_5Gbox","slave","enp108s0"),("PC4_attacker","pc4","enp3s0")]}
import os
for run, pcs in PCS.items():
    os.makedirs(f"perpc_{run}", exist_ok=True)
    for name, role, iface in pcs:
        t = s.replace('DEFAULT_RUN=""', f'DEFAULT_RUN="{run}"').replace('DEFAULT_ROLE=""', f'DEFAULT_ROLE="{role}"').replace('DEFAULT_IFACE=""', f'DEFAULT_IFACE="{iface}"')
        open(f"perpc_{run}/{name}_{run}.sh","w").write(t)
from collections import Counter
for run in ("run1","run2"):
    c = Counter((r["base"],r["arm"]) for r in rows if r["run"]==run); print(run, len([r for r in rows if r["run"]==run]), dict(c))
