#!/usr/bin/env python3
import json
from pathlib import Path
import pandas as pd

OUT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin\12_AI_LAYER_V2_2026-11-22")
m = json.loads((OUT / "results" / "metrics.json").read_text(encoding="utf-8"))

print("=== S-LOSO per_scenario_seed0 ===")
for mname in ["M-GBT_ctx", "M-TF_ctx"]:
    for mode in ["pred_a05", "pred_argmax"]:
        print(f"-- {mname} {mode} --")
        for sc, v in m["S-LOSO"][mname][mode]["per_scenario_seed0"].items():
            print(f"  {sc:22s} ({v['truth']:6s}): BEN={v['n_benign']:2d}, ATK={v['n_attack']:2d}, UNK={v['n_unknown']:2d}")

print("\n=== S-HELD McNemar ctx vs noctx ===")
for b in ["M-GBT", "M-TF"]:
    for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
        print(b, mo, m["sheld_ctx_vs_noctx_mcnemar"][b][mo]["seed0"])

print("\n=== S-HELD key rates (seed0) ===")
for k in ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"]:
    for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
        r = m["S-HELD"][k][mo]["seed0"]["run"]
        print(
            f"  {k:12s} {mo:11s}: bal={r['balanced_acc']:.4f} "
            f"benFA={r['ben_false_attack']['k']}/{r['ben_false_attack']['n']} "
            f"benUNK={r['ben_unknown']['k']}/{r['ben_unknown']['n']} "
            f"bcFA={r['B_bc_replacement_false_attack']['k']}/{r['B_bc_replacement_false_attack']['n']} "
            f"unpUNK={r['B_unplanned_unknown']['k']}/{r['B_unplanned_unknown']['n']} "
            f"mc_v3={r.get('mcnemar_vs_rule_v3', {}).get('p_value')}"
        )

print("\n=== S-HW & S-HW-COMM seed0 ===")
for sp in ["S-HW", "S-HW-COMM"]:
    for k in ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"]:
        for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
            r = m[sp][k][mo]["seed0"]["run"]
            print(f"  {sp:9s} {k:12s} {mo:11s}: FA={r['ben_false_attack']['k']}/{r['ben_false_attack']['n']} TNR={r['tnr']['rate']:.4f} UNK={r['ben_unknown']['rate']:.4f} mc_v3={r.get('mcnemar_vs_rule_v3', {}).get('p_value')}")

print("\n=== S-TS & S-TS-COMM seed0 (win) ===")
for sp in ["S-TS", "S-TS-COMM"]:
    for k in ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"]:
        for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
            w = m[sp][k][mo]["seed0"]["win"]
            print(f"  {sp:9s} {k:12s} {mo:11s}: bal={w['balanced_acc']:.4f} TPR={w['tpr']['rate']:.4f} ({w['tpr']['k']}/{w['tpr']['n']}) benFA={w['ben_false_attack']['rate']:.4f} ({w['ben_false_attack']['k']}/{w['ben_false_attack']['n']}) benUNK={w['ben_unknown']['rate']:.4f}")

print("\n=== D2 Shadow Fusion B_bc_replacement & argmax lost ===")
sf = pd.read_csv(OUT / "results" / "shadow_fusion_d2.csv")
print(sf[sf["scenario"] == "B_bc_replacement"][["model", "run_id", "model_run_32", "model_causal_at_trig", "model_win_at_trig"]].to_string())

print("\n=== Seed0 vs Mean/Std across seeds 0..4 (selected modes) ===")
for sp in ["S-HELD", "S-LOSO", "S-HW", "S-HW-COMM", "S-TS", "S-TS-COMM"]:
    for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
        if mo != "pred_a05" and sp in ("S-HW", "S-LOSO"):
            continue
        for mn in m[sp]:
            ent = m[sp][mn][mo]
            s0 = ent["seed0"]
            r0 = s0["run"]
            w0 = s0["win"]
            print(
                f"{sp:9s} {mn:11s} {mo:11s} | "
                f"run_bal0={r0['balanced_acc']:.4f} mean={ent['seeds_mean_run_bal_acc']:.4f}+/-{ent['seeds_std_run_bal_acc']:.4f} | "
                f"win_bal0={w0['balanced_acc']:.4f} | "
                f"FA={r0['ben_false_attack']['k']}/{r0['ben_false_attack']['n']} "
                f"UNK={r0['ben_unknown']['k']}/{r0['ben_unknown']['n']} "
                f"TPR={r0['tpr']['k']}/{r0['tpr']['n']}"
            )

print("\n=== Rule D1 strict metrics (N=156 known + 12 unplanned) ===")
d1r = pd.read_csv(OUT / "results" / "rule_d1_runs.csv")
kn = d1r[d1r["truth_label"].isin(["BENIGN", "ATTACK"])]
for col in ["base_verdict", "v3_verdict", "v4_raw_verdict"]:
    ben = kn[kn["truth_label"] == "BENIGN"]
    atk = kn[kn["truth_label"] == "ATTACK"]
    tnr = (ben[col] == "BENIGN").mean()
    tpr = (atk[col] == "ATTACK").mean()
    print(
        f"{col:15s}: strict_bal={0.5*(tnr+tpr):.4f}, tpr={int((atk[col]=='ATTACK').sum())}/{len(atk)}, "
        f"ben_ok={int((ben[col]=='BENIGN').sum())}/{len(ben)}, ben_fa={int((ben[col]=='ATTACK').sum())}/{len(ben)}, "
        f"unp_unk={int((d1r[d1r['truth_label']=='UNKNOWN'][col]=='UNKNOWN').sum())}/12"
    )

print("\n=== Per-seed S-HELD H1/H2 & S-HW-COMM H4 details ===")
for mname in ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx"]:
    for mo in ["pred_a05", "pred_argmax"]:
        # check seed0 Wilson CIs
        r = m["S-HELD"][mname][mo]["seed0"]["run"]
        print(f"S-HELD {mname:11s} {mo:11s}: bal={r['balanced_acc']} bootCI={r.get('balanced_acc_boot_ci95')} tprCI={r['tpr']['ci95']} tnrCI={r['tnr']['ci95']} benFA={r['ben_false_attack']} unpUNK={r['B_unplanned_unknown']} bcFA={r['B_bc_replacement_false_attack']}")

for sp in ["S-HW", "S-HW-COMM", "S-TS", "S-TS-COMM"]:
    for mname in ["M-GBT_ctx", "M-TF_ctx", "M-ID"]:
        for mo in ["pred_a05", "pred_a10", "pred_argmax"]:
            key = "win" if "TS" in sp else "run"
            r = m[sp][mname][mo]["seed0"][key]
            print(f"{sp:9s} {mname:10s} {mo:11s}: bal={r['balanced_acc']} tpr={r['tpr']} fa={r['ben_false_attack']} unk={r['ben_unknown']}")
