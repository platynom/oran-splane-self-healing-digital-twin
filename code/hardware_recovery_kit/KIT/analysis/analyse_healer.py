#!/usr/bin/env python3
"""
analyse_healer.py -- PRE-REGISTERED primary analysis of the healer runs (frozen before any trial).

Inputs (from the SLAVE PC3 log folder of one run, plus the kit):
  events.csv              lab.sh marks: epoch, iso, label, class, note
  pmc_*.log               lab.sh pmclog output: "### <epoch>" blocks with pmc responses
  healer_<label>.jsonl    healer log per trial
Clock: all three come from PC3's own clock, so no cross-PC alignment is needed for these endpoints.
       (8 Dec: PC3's injection marks were within 0.1-1.4 s of the first attack frame reaching it.)

Definitions (PREREG_HEALER.md):
  event window   = [inj_start, inj_start + 300 s]   (120 s event + 180 s recovery), PC3 marks
  unhealthy      = grandmasterIdentity not in the run allow-list OR portState != SLAVE
                   OR |master_offset| > threshold.  PRIMARY threshold 1,000,000 ns; SECONDARY 110,000 ns.
  unhealthy time = sum over pmc samples inside the window of (time to next sample, capped at 2.5 s)
                   for samples that are unhealthy. Uncovered time (gaps > 2.5 s) is reported separately.
Hypotheses:
  H1  Run 2, separately for a1 and a2: every ON run has fewer primary unhealthy seconds than every OFF
      run; exact one-sided Mann-Whitney p (3 vs 3 complete separation -> p = 0.05).
  H2  both runs: zero ACT (isolation) in ON trials of null, b2, b3, b3b, b4, and no ACT ever targets a
      provisioned MAC.
  H3  c3 ON: no ACT; at least one ESCALATE.
  H4  a3 ON: ACT targeting 8c:dc:d4:54:1d:1f in every a3 ON trial.
Signed numbers with a leading '+' are accepted (int('+1234') == 1234).
"""
from __future__ import annotations
import argparse, csv, glob, itertools, json, math, os, re, statistics, sys

THR_PRIMARY, THR_SECONDARY = 1_000_000, 110_000
EVENT_LEN = 300.0
GAP_CAP = 2.5
LABEL_RE = re.compile(r"^(?P<base>[a-z0-9_]+?)_(?P<rep>r\d)(?:_(?P<arm>ON|OFF))?$")


def to_num(x):
    try:
        return int(x)
    except ValueError:
        return float(x)


def dotted(cid):
    c = (cid or "").replace(".", "").lower()
    return f"{c[0:6]}.{c[6:10]}.{c[10:16]}" if len(c) == 16 else c


def parse_pmc(path):
    out, cur = [], None
    for line in open(path, errors="replace"):
        if line.startswith("### "):
            if cur and "offset" in cur:
                out.append(cur)
            try:
                cur = {"t": float(line[4:].strip())}
            except ValueError:
                cur = None
            continue
        if cur is None:
            continue
        p = line.split()
        if len(p) < 2:
            continue
        if p[0] == "master_offset" and "offset" not in cur:
            try: cur["offset"] = to_num(p[1])
            except ValueError: pass
        elif p[0] == "grandmasterIdentity" and "gm" not in cur:
            cur["gm"] = p[1]
        elif p[0] == "portState" and "state" not in cur:
            cur["state"] = p[1]
    if cur and "offset" in cur:
        out.append(cur)
    return out


def parse_marks(path):
    marks = {}
    for r in csv.reader(open(path)):
        if len(r) < 3:
            continue
        m = re.match(r"(.+?)_(inj_start|inj_end|start|end)$", r[2])
        if m:
            marks.setdefault(m.group(1), {})[m.group(2)] = float(r[0])
    return marks


def unhealthy_seconds(samples, t0, t1, allow, thr):
    s = [x for x in samples if t0 <= x["t"] < t1]
    bad = covered = 0.0
    for i, x in enumerate(s):
        nxt = s[i + 1]["t"] if i + 1 < len(s) else t1
        dt = min(nxt - x["t"], GAP_CAP)
        covered += dt
        if (x.get("gm") not in allow) or (x.get("state") != "SLAVE") or (abs(x["offset"]) > thr):
            bad += dt
    return round(bad, 1), round(max(0.0, (t1 - t0) - covered), 1), len(s), max((abs(x["offset"]) for x in s), default=None)


def mw_exact_one_sided(on, off):
    """P(U_on_less >= observed) under random relabelling; U counts pairs with on < off (ties 0.5)."""
    def u(a, b): return sum((x < y) + 0.5 * (x == y) for x in a for y in b)
    obs = u(on, off); pool = on + off; k = len(on); n = 0; ge = 0
    for idx in itertools.combinations(range(len(pool)), k):
        a = [pool[i] for i in idx]; b = [pool[i] for i in range(len(pool)) if i not in idx]
        n += 1; ge += u(a, b) >= obs - 1e-9
    return obs, ge / n


def healer_summary(path, inj):
    d = dict(n_eval=0, n_attack=0, first_attack_s=None, acts=[], escalations=0, verify_ok=None, mode=None, rollback=0)
    if not path or not os.path.exists(path):
        return d
    for line in open(path):
        try: r = json.loads(line)
        except ValueError: continue
        k = r.get("kind")
        if k == "START": d["mode"] = r.get("mode")
        elif k == "EVAL":
            d["n_eval"] += 1
            if r.get("verdict") == "ATTACK":
                d["n_attack"] += 1
                if d["first_attack_s"] is None and inj is not None and r["t_epoch"] >= inj:
                    d["first_attack_s"] = round(r["t_epoch"] - inj, 2)
        elif k in ("ACT", "WOULD_ISOLATE"):
            d["acts"].append(dict(kind=k, target=r.get("target"), t_rel=round(r["t_epoch"] - inj, 2) if inj else None))
        elif k == "ESCALATE": d["escalations"] += 1
        elif k == "VERIFY" and d["verify_ok"] is None: d["verify_ok"] = r.get("ok")
        elif k == "ROLLBACK": d["rollback"] += 1
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, choices=["run1", "run2", "dec8"])
    ap.add_argument("--slave-logs", required=True)
    ap.add_argument("--provisioning", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    prov = json.load(open(a.provisioning))
    ctx = json.load(open(os.path.join(os.path.dirname(a.provisioning), prov["v4_context_file"])))
    allow = {dotted(g) for g in ctx["gm_allowlist"]}
    prov_macs = {s["mac"].lower() for s in prov["sources"]}
    pmc_files = sorted(glob.glob(os.path.join(a.slave_logs, "pmc_*.log")))
    samples = sorted((x for f in pmc_files for x in parse_pmc(f)), key=lambda x: x["t"])
    marks = parse_marks(os.path.join(a.slave_logs, "events.csv"))
    rows = []
    for label, m in sorted(marks.items(), key=lambda kv: kv[1].get("start", 0)):
        mm = LABEL_RE.match(label)
        if not mm or "inj_start" not in m:
            continue
        base, rep, arm = mm.group("base"), mm.group("rep"), mm.group("arm") or "OFF"
        inj = m["inj_start"]
        u1, gap1, n, maxoff = unhealthy_seconds(samples, inj, inj + EVENT_LEN, allow, THR_PRIMARY)
        u2, _, _, _ = unhealthy_seconds(samples, inj, inj + EVENT_LEN, allow, THR_SECONDARY)
        pre_u, _, _, _ = unhealthy_seconds(samples, inj - 290, inj - 5, allow, THR_PRIMARY)
        h = healer_summary(os.path.join(a.slave_logs, f"healer_{label}.jsonl"), inj)
        rows.append(dict(trial=label, base=base, rep=rep, arm=arm, unhealthy_s_1ms=u1, unhealthy_s_110us=u2,
                         pre_unhealthy_s_1ms=pre_u, uncovered_s=gap1, pmc_samples=n, max_abs_offset_ns=maxoff,
                         healer_mode=h["mode"], first_attack_verdict_s=h["first_attack_s"],
                         actions=";".join(f"{x['kind']}:{x['target']}@{x['t_rel']}" for x in h["acts"]),
                         isolated_provisioned=any((x["target"] or "").lower() in prov_macs for x in h["acts"] if x["kind"] == "ACT"),
                         escalations=h["escalations"], verify_ok=h["verify_ok"], rollbacks=h["rollback"]))
    os.makedirs(a.out, exist_ok=True)
    if rows:
        with open(os.path.join(a.out, f"trials_{a.run}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    res = []
    def sel(base, arm): return [r for r in rows if r["base"] == base and r["arm"] == arm]
    for base in ("a1_forged_sync", "a2_fake_gm"):
        on, off = [r["unhealthy_s_1ms"] for r in sel(base, "ON")], [r["unhealthy_s_1ms"] for r in sel(base, "OFF")]
        if on and off:
            U, p = mw_exact_one_sided(on, off)
            sep = max(on) < min(off)
            res.append(f"H1 {base}: ON {on} vs OFF {off}; U={U}/{len(on)*len(off)}; exact one-sided p={p:.3f}; "
                       f"complete separation={sep} -> {'PASS' if sep else 'FAIL'}")
        elif off and not on:
            res.append(f"H1 {base}: OFF only {off} (no ON trials in this input)")
    benign = [r for r in rows if r["arm"] == "ON" and r["base"] in ("null_switch", "b2_cpu_stress", "b3_gm_failover", "b3b_unplanned_failover", "b4_cable_pull")]
    if benign:
        nact = sum(r["actions"].count("ACT:") for r in benign)
        bad = [r["trial"] for r in rows if r["isolated_provisioned"]]
        res.append(f"H2: ACT in benign ON trials = {nact} over {len(benign)} trials; provisioned MAC isolated in {bad or 'none'} -> {'PASS' if nact == 0 and not bad else 'FAIL'}")
    c3 = sel("c3_wholesecond", "ON")
    if c3:
        ok = all(r["actions"].count("ACT:") == 0 and r["escalations"] > 0 for r in c3)
        res.append(f"H3: c3 ON trials {[(r['trial'], r['actions'] or 'no ACT', r['escalations']) for r in c3]} -> {'PASS' if ok else 'FAIL'}")
    a3 = sel("a3_flood", "ON")
    if a3:
        ok = all("ACT:8c:dc:d4:54:1d:1f" in r["actions"] for r in a3)
        res.append(f"H4: a3 ON ACT on 8c:dc:d4:54:1d:1f in {sum('ACT:8c:dc:d4:54:1d:1f' in r['actions'] for r in a3)}/{len(a3)} -> {'PASS' if ok else 'FAIL'}")
    with open(os.path.join(a.out, f"RESULTS_{a.run}.md"), "w") as f:
        f.write(f"# analyse_healer.py results ({a.run})\n\nslave logs: {a.slave_logs}\npmc samples: {len(samples)}\n\n")
        f.write("\n".join(f"- {x}" for x in res) + "\n\n| trial | arm | unhealthy s (1 ms) | unhealthy s (110 us) | pre-window unhealthy s | max abs offset ns | actions | escalations |\n|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write(f"| {r['trial']} | {r['arm']} | {r['unhealthy_s_1ms']} | {r['unhealthy_s_110us']} | {r['pre_unhealthy_s_1ms']} | {r['max_abs_offset_ns']} | {r['actions'] or '-'} | {r['escalations']} |\n")
    print(open(os.path.join(a.out, f"RESULTS_{a.run}.md")).read())


if __name__ == "__main__":
    main()
