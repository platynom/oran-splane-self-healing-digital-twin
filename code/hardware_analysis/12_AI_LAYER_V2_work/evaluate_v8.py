#!/usr/bin/env python3
"""V8 Mechanical Hypothesis Evaluator: evaluates H1-H8 strictly against PREREG_V2.md Section 3.5."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"

ATTACK_SCENARIOS = [
    "A1_rogue_master", "A2_sync_spoof", "A3_replay", "A5_dos_flood",
    "A8_rogue_bc", "C1_removal", "C2_malformed", "C3_wholesecond",
]
BENIGN_SCENARIOS = [
    "baseline", "B2_gm_failover", "B3_pdv_congestion", "B7_topology_change", "B_bc_replacement",
]


def main() -> None:
    res_dir = OUT / "results"
    met = json.loads((res_dir / "metrics.json").read_text(encoding="utf-8"))
    fus = json.loads((res_dir / "shadow_fusion_summary.json").read_text(encoding="utf-8"))
    rep = json.loads((res_dir / "rule_repair.json").read_text(encoding="utf-8"))

    mode = "pred_a05"  # Primary pre-registered alpha = 0.05

    # Pick primary context model by highest S-HELD run-level balanced accuracy (seed0 / mean across seeds)
    sh_gbt = met["S-HELD"]["M-GBT_ctx"][mode]
    sh_tf = met["S-HELD"]["M-TF_ctx"][mode]
    primary_model = "M-GBT_ctx" if sh_gbt["seed0"]["run"]["balanced_acc"] >= sh_tf["seed0"]["run"]["balanced_acc"] else "M-TF_ctx"
    primary_base = "M-GBT" if primary_model == "M-GBT_ctx" else "M-TF"
    noctx_model = f"{primary_base}_noctx"

    rows = []

    # ---- H1 ----
    ctx_r = met["S-HELD"][primary_model][mode]["seed0"]["run"]
    noctx_r = met["S-HELD"][noctx_model][mode]["seed0"]["run"]
    diff_pp = (ctx_r["balanced_acc"] - noctx_r["balanced_acc"]) * 100.0
    mc_h1 = met["sheld_ctx_vs_noctx_mcnemar"][primary_base][mode]["seed0"]
    bc_fa = ctx_r["B_bc_replacement_false_attack"]
    h1_pass = bool(diff_pp >= 5.0 and mc_h1["p_value"] < 0.05 and bc_fa["rate"] <= 0.083)
    rows.append({
        "hypothesis": "H1",
        "novelty": "N1 (Context)",
        "primary_model": primary_model,
        "verdict": "PASS" if h1_pass else "FAIL",
        "key_numbers": (
            f"{primary_model} S-HELD bal={ctx_r['balanced_acc']:.4f} vs {noctx_model} {noctx_r['balanced_acc']:.4f} "
            f"(+{diff_pp:.2f} pp, McNemar p={mc_h1['p_value']:.2e}); "
            f"B_bc_replacement false-ATTACK={bc_fa['k']}/{bc_fa['n']} ({bc_fa['rate']*100:.1f}%, CI95={bc_fa['ci95']})"
        ),
        "details": {
            "ctx_bal_acc": ctx_r["balanced_acc"],
            "noctx_bal_acc": noctx_r["balanced_acc"],
            "diff_pp": round(diff_pp, 4),
            "mcnemar": mc_h1,
            "B_bc_replacement_false_attack": bc_fa,
        },
    })

    # ---- H2 ----
    unp = ctx_r["B_unplanned_unknown"]
    ben_fa = ctx_r["ben_false_attack"]
    ben_unk = ctx_r["ben_unknown"]
    h2_pass = bool(unp["rate"] >= 0.83 and ben_fa["rate"] <= 0.05 and ben_unk["rate"] <= 0.20)
    rows.append({
        "hypothesis": "H2",
        "novelty": "N2 (Abstention)",
        "primary_model": primary_model,
        "verdict": "PASS" if h2_pass else "FAIL",
        "key_numbers": (
            f"B_unplanned->UNKNOWN={unp['k']}/{unp['n']} ({unp['rate']*100:.1f}%, CI95={unp['ci95']}); "
            f"Known benign false-ATTACK={ben_fa['k']}/{ben_fa['n']} ({ben_fa['rate']*100:.1f}%, CI95={ben_fa['ci95']}); "
            f"Known benign UNKNOWN={ben_unk['k']}/{ben_unk['n']} ({ben_unk['rate']*100:.1f}%, CI95={ben_unk['ci95']})"
        ),
        "details": {"B_unplanned_unknown": unp, "ben_false_attack": ben_fa, "ben_unknown": ben_unk},
    })

    # ---- H3 ----
    inv_candidates = ["M-GBT_ctx", "M-TF_ctx", "M-GBT_noctx", "M-TF_noctx"]
    mid_ts = met["S-TS"]["M-ID"][mode]["seed0"]["win"]["balanced_acc"]
    mid_hw = met["S-HW"]["M-ID"][mode]["seed0"]["run"]["balanced_acc"]
    best_ts_m = max(inv_candidates, key=lambda m: met["S-TS"][m][mode]["seed0"]["win"]["balanced_acc"])
    best_hw_m = max(inv_candidates, key=lambda m: met["S-HW"][m][mode]["seed0"]["run"]["balanced_acc"])
    best_ts_val = met["S-TS"][best_ts_m][mode]["seed0"]["win"]["balanced_acc"]
    best_hw_val = met["S-HW"][best_hw_m][mode]["seed0"]["run"]["balanced_acc"]
    # Also check matched primary_model & noctx specifically
    prim_ts_diff_pp = (met["S-TS"][primary_model][mode]["seed0"]["win"]["balanced_acc"] - mid_ts) * 100.0
    prim_hw_diff_pp = (met["S-HW"][primary_model][mode]["seed0"]["run"]["balanced_acc"] - mid_hw) * 100.0
    best_ts_diff_pp = (best_ts_val - mid_ts) * 100.0
    best_hw_diff_pp = (best_hw_val - mid_hw) * 100.0
    h3_pass = bool(best_ts_diff_pp >= 5.0 or best_hw_diff_pp >= 5.0)
    rows.append({
        "hypothesis": "H3",
        "novelty": "N3 (Identity Shortcut)",
        "primary_model": f"{best_ts_m} (TS) / {best_hw_m} (HW)",
        "verdict": "PASS" if h3_pass else "FAIL",
        "key_numbers": (
            f"S-TS: {best_ts_m}={best_ts_val:.4f} vs M-ID={mid_ts:.4f} ({best_ts_diff_pp:+.2f} pp) "
            f"[{primary_model} {prim_ts_diff_pp:+.2f} pp]; "
            f"S-HW: {best_hw_m}={best_hw_val:.4f} vs M-ID={mid_hw:.4f} ({best_hw_diff_pp:+.2f} pp)"
        ),
        "details": {
            "mid_ts_bal": mid_ts, "best_ts_model": best_ts_m, "best_ts_bal": best_ts_val, "best_ts_diff_pp": round(best_ts_diff_pp, 4),
            "mid_hw_bal": mid_hw, "best_hw_model": best_hw_m, "best_hw_bal": best_hw_val, "best_hw_diff_pp": round(best_hw_diff_pp, 4),
            "primary_ts_diff_pp": round(prim_ts_diff_pp, 4), "primary_hw_diff_pp": round(prim_hw_diff_pp, 4),
        },
    })

    # ---- H4 ----
    hwc_r = met["S-HW-COMM"][primary_model][mode]["seed0"]["run"]
    hw_r = met["S-HW"][primary_model][mode]["seed0"]["run"]
    hwc_fa = hwc_r["ben_false_attack"]
    hw_fa = hw_r["ben_false_attack"]
    h4_pass = bool(hwc_fa["k"] <= 3)
    rows.append({
        "hypothesis": "H4",
        "novelty": "N4 (Hardware Raw + Comm)",
        "primary_model": primary_model,
        "verdict": "PASS" if h4_pass else "FAIL",
        "key_numbers": (
            f"S-HW-COMM false-ATTACK={hwc_fa['k']}/{hwc_fa['n']} ({hwc_fa['rate']*100:.2f}%, CI95={hwc_fa['ci95']}), "
            f"TNR={hwc_r['tnr']['rate']*100:.2f}%, UNK={hwc_r['ben_unknown']['rate']*100:.2f}%; "
            f"S-HW (no comm) false-ATTACK={hw_fa['k']}/{hw_fa['n']} ({hw_fa['rate']*100:.2f}%), "
            f"TNR={hw_r['tnr']['rate']*100:.2f}%, UNK={hw_r['ben_unknown']['rate']*100:.2f}%"
        ),
        "details": {"s_hw_comm": hwc_r, "s_hw": hw_r},
    })

    # ---- H5 ----
    loso_ps = met["S-LOSO"][primary_model][mode]["per_scenario_seed0"]
    worst_atk_fb_sc = max(ATTACK_SCENARIOS, key=lambda s: loso_ps[s]["frac_benign"])
    worst_ben_fa_sc = max(BENIGN_SCENARIOS, key=lambda s: loso_ps[s]["frac_attack"])
    worst_atk_fb = loso_ps[worst_atk_fb_sc]["frac_benign"]
    worst_ben_fa = loso_ps[worst_ben_fa_sc]["frac_attack"]
    h5_pass = bool(worst_atk_fb <= 0.20 and worst_ben_fa <= 0.20)
    rows.append({
        "hypothesis": "H5",
        "novelty": "Open-Set S-LOSO",
        "primary_model": primary_model,
        "verdict": "PASS" if h5_pass else "FAIL",
        "key_numbers": (
            f"Worst ATTACK->BENIGN: {worst_atk_fb_sc}={worst_atk_fb*100:.1f}% "
            f"({loso_ps[worst_atk_fb_sc]['n_benign']}/{loso_ps[worst_atk_fb_sc]['n_runs']}); "
            f"Worst BENIGN->ATTACK: {worst_ben_fa_sc}={worst_ben_fa*100:.1f}% "
            f"({loso_ps[worst_ben_fa_sc]['n_attack']}/{loso_ps[worst_ben_fa_sc]['n_runs']})"
        ),
        "details": {"per_scenario": loso_ps, "worst_atk_scen": worst_atk_fb_sc, "worst_atk_fb": worst_atk_fb, "worst_ben_scen": worst_ben_fa_sc, "worst_ben_fa": worst_ben_fa},
    })

    # ---- H6 ----
    ts_w = met["S-TS"][primary_model][mode]["seed0"]["win"]
    tsc_w = met["S-TS-COMM"][primary_model][mode]["seed0"]["win"]
    ts_ok = bool(ts_w["tpr"]["rate"] >= 0.80 and ts_w["ben_false_attack"]["rate"] <= 0.05)
    tsc_ok = bool(tsc_w["tpr"]["rate"] >= 0.80 and tsc_w["ben_false_attack"]["rate"] <= 0.05)
    # Also inspect secondary alpha=0.10 & M-TF_ctx for reporting completeness
    h6_pass = bool(ts_ok or tsc_ok)
    rows.append({
        "hypothesis": "H6",
        "novelty": "Cross-Dataset TIMESAFE",
        "primary_model": primary_model,
        "verdict": "PASS" if h6_pass else "FAIL",
        "key_numbers": (
            f"S-TS ({mode}): atk_rec={ts_w['tpr']['rate']:.3f} ({ts_w['tpr']['k']}/{ts_w['tpr']['n']}), "
            f"ben_FA={ts_w['ben_false_attack']['rate']:.3f} ({ts_w['ben_false_attack']['k']}/{ts_w['ben_false_attack']['n']}); "
            f"S-TS-COMM ({mode}): atk_rec={tsc_w['tpr']['rate']:.3f} ({tsc_w['tpr']['k']}/{tsc_w['tpr']['n']}), "
            f"ben_FA={tsc_w['ben_false_attack']['rate']:.3f} ({tsc_w['ben_false_attack']['k']}/{tsc_w['ben_false_attack']['n']})"
        ),
        "details": {"s_ts": ts_w, "s_ts_comm": tsc_w},
    })

    # ---- H7 ----
    f0 = fus[primary_model][mode]["seed0"]
    h7_pass = bool(
        f0["restorations_lost_run32"] == 0
        and f0["restorations_lost_causal"] == 0
        and f0["B_bc_repl_vetoed_causal"]["rate"] >= 0.90
        and f0["B_bc_repl_vetoed_run32"]["rate"] >= 0.90
    )
    rows.append({
        "hypothesis": "H7",
        "novelty": "D2 Shadow Fusion",
        "primary_model": primary_model,
        "verdict": "PASS" if h7_pass else "FAIL",
        "key_numbers": (
            f"Restorations lost: run32={f0['restorations_lost_run32']}/{f0['restorations_total']}, "
            f"causal={f0['restorations_lost_causal']}/{f0['restorations_total']}; "
            f"B_bc_replacement vetoed: causal={f0['B_bc_repl_vetoed_causal']['k']}/{f0['B_bc_repl_vetoed_causal']['n']} ({f0['B_bc_repl_vetoed_causal']['rate']*100:.1f}%), "
            f"run32={f0['B_bc_repl_vetoed_run32']['k']}/{f0['B_bc_repl_vetoed_run32']['n']} ({f0['B_bc_repl_vetoed_run32']['rate']*100:.1f}%)"
        ),
        "details": f0,
    })

    # ---- H8 ----
    h8_pass = bool(rep["removal_fraction"] >= 0.90 and rep["d1_attack_changed_away_from_attack"] == 0)
    rows.append({
        "hypothesis": "H8",
        "novelty": "N6 (AI Rule Repair)",
        "primary_model": "DecisionTree(max_depth=2)",
        "verdict": "PASS" if h8_pass else "FAIL",
        "key_numbers": (
            f"False-ATTACKs removed={rep['false_attacks_removed']}/{rep['combined_benign_d1_plus_d3_v3_false_attack']} "
            f"({rep['removal_fraction']*100:.2f}%); D1 attacks changed={rep['d1_attack_changed_away_from_attack']}/{rep['d1_attack_total']}; "
            f"clause: {rep['synthesized_clause']}"
        ),
        "details": rep,
    })

    (res_dir / "v8_hypothesis_table.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    pd.DataFrame([
        {"hypothesis": r["hypothesis"], "novelty": r["novelty"], "primary_model": r["primary_model"], "verdict": r["verdict"], "key_numbers": r["key_numbers"]}
        for r in rows
    ]).to_csv(res_dir / "v8_hypothesis_table.csv", index=False)
    for r in rows:
        print(f"  {r['hypothesis']} [{r['verdict']}]: {r['key_numbers']}")


if __name__ == "__main__":
    main()
