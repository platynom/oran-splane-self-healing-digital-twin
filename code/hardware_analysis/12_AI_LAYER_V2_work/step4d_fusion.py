#!/usr/bin/env python3
"""Part 4d (H7): D2 offline replay of shadow fusion policy
"act only if rule = ATTACK and model != BENIGN" across rot0 seeds 0..4.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import torch

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
PREV = ROOT / "11_AI_LAYER_2026-11-22"
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
sys.path.insert(0, str(OUT / "work"))

from ptp_features_v2 import CONTEXT_FEATURES_V2, CORE_FEATURES_V2, SEQ_CORE_DIM_V2
from stats_utils_v2 import wilson_dict
from step4b_train_eval import CompactTransformerClassifier, SEEDS, apply_conformal


def score_d2_windows(model_name: str, seed: int, d2_df: pd.DataFrame, d2_seq: np.ndarray) -> pd.DataFrame:
    cols = CORE_FEATURES_V2 + CONTEXT_FEATURES_V2
    X_all = d2_df[cols].to_numpy(dtype=np.float64)
    prefix = OUT / "models" / f"{model_name}_rot0_seed{seed}"
    cal_obj = joblib.load(str(prefix) + "_cal.joblib")

    if model_name == "M-GBT_ctx":
        bundle = joblib.load(str(prefix) + ".joblib")
        p_hat = bundle["model"].predict_proba(X_all)[:, 1]
    elif model_name == "M-TF_ctx":
        ckpt = torch.load(str(prefix) + ".pt", map_location="cpu", weights_only=False)
        net = CompactTransformerClassifier(seq_dim=23, ctx_dim=len(CONTEXT_FEATURES_V2))
        net.load_state_dict(ckpt["state_dict"])
        net.eval()
        s = d2_seq[:, :, :23].astype(np.float32)
        valid = np.abs(d2_seq[:, :, :SEQ_CORE_DIM_V2]).sum(axis=-1) > 0.0
        s_norm = np.clip((s - ckpt["seq_mean"]) / ckpt["seq_std"], -10.0, 10.0)
        s_norm[~valid] = 0.0
        c_raw = d2_df[CONTEXT_FEATURES_V2].to_numpy(dtype=np.float32)
        c_norm = np.clip((c_raw - ckpt["ctx_med"]) / ckpt["ctx_scale"], -10.0, 10.0)
        xs_t = torch.from_numpy(s_norm)
        vm_t = torch.from_numpy(valid)
        xc_t = torch.from_numpy(c_norm)
        probs = []
        with torch.no_grad():
            for st in range(0, len(xs_t), 256):
                probs.append(torch.sigmoid(net(xs_t[st : st + 256], vm_t[st : st + 256], xc_t[st : st + 256])).cpu().numpy())
        p_hat = np.concatenate(probs, axis=0)
    else:
        raise ValueError(model_name)

    conf = apply_conformal(X_all, p_hat, cal_obj)
    out = d2_df[["run_id", "scenario", "rep", "arm", "truth_label", "win_idx", "loop_t_rel", "loop_verdict", "loop_hint"]].copy()
    out["p_hat"] = p_hat
    out["p0"] = conf["p0"]
    out["p1"] = conf["p1"]
    out["pred_a05"] = conf["pred_a05"]
    out["pred_a10"] = conf["pred_a10"]
    out["pred_argmax"] = conf["pred_argmax"]
    return out


def agg_32(preds: List[str]) -> str:
    n_atk = sum(1 for p in preds if p == "ATTACK")
    n_unk = sum(1 for p in preds if p == "UNKNOWN")
    if n_atk >= 2:
        return "ATTACK"
    if n_unk >= 1:
        return "UNKNOWN"
    return "BENIGN"


def first_2of3_attack_idx(verdicts: List[str]) -> int | None:
    """First eval index where 2 of last 3 evals are ATTACK (matching PERSIST=2/3)."""
    for i in range(len(verdicts)):
        w = verdicts[max(0, i - 2) : i + 1]
        if sum(1 for v in w if v == "ATTACK") >= 2:
            return i
    return None


def main() -> None:
    d2_df = pd.read_parquet(OUT / "data" / "windows_d2.parquet")
    d2_seq = np.load(OUT / "data" / "seq_d2.npz")["seq"]
    d2_inv = pd.read_csv(OUT / "data" / "d2_inventory.csv")
    inv_map = {r["run_id"]: r for _, r in d2_inv.iterrows()}

    all_run_rows = []
    summary: Dict[str, Any] = {}

    for mname in ["M-GBT_ctx", "M-TF_ctx"]:
        summary[mname] = {}
        for pcol in ["pred_a05", "pred_a10", "pred_argmax"]:
            per_seed_res = []
            for seed in SEEDS:
                wdf = score_d2_windows(mname, seed, d2_df, d2_seq)
                run_records = []
                for rid, g in wdf.groupby("run_id", sort=False):
                    g = g.sort_values("win_idx").reset_index(drop=True)
                    inv_r = inv_map[rid]
                    verdicts = g["loop_verdict"].tolist()
                    trig_idx = first_2of3_attack_idx(verdicts)
                    rule_trig = (trig_idx is not None)

                    preds_all = g[pcol].tolist()
                    model_run_all = agg_32(preds_all)

                    if trig_idx is not None:
                        model_at_trig_win = preds_all[trig_idx]
                        model_causal_up_to_trig = agg_32(preds_all[: trig_idx + 1])
                    else:
                        model_at_trig_win = model_run_all
                        model_causal_up_to_trig = model_run_all

                    # Policy: "act only if rule = ATTACK and model != BENIGN"
                    fused_act_causal = bool(rule_trig and (model_causal_up_to_trig != "BENIGN"))
                    fused_act_run = bool(rule_trig and (model_run_all != "BENIGN"))
                    fused_act_win = bool(rule_trig and (model_at_trig_win != "BENIGN"))

                    act_str = str(inv_r.get("actions", "") or "")
                    if act_str == "nan":
                        act_str = ""
                    verify_str = str(inv_r.get("verify_ok_list", "") or "")
                    if verify_str == "nan":
                        verify_str = ""

                    has_restoration = (str(inv_r["arm"]) == "loop" and str(inv_r["truth_label"]) == "ATTACK" and "True" in verify_str)
                    rec = {
                        "model": mname,
                        "mode": pcol,
                        "seed": seed,
                        "run_id": rid,
                        "scenario": str(inv_r["scenario"]),
                        "rep": int(inv_r["rep"]),
                        "arm": str(inv_r["arm"]),
                        "truth_label": str(inv_r["truth_label"]),
                        "actions": act_str,
                        "has_restoration": bool(has_restoration),
                        "rule_triggered_2of3": bool(rule_trig),
                        "trig_idx": int(trig_idx) if trig_idx is not None else -1,
                        "trig_t_rel": float(g.loc[trig_idx, "loop_t_rel"]) if trig_idx is not None else -1.0,
                        "model_run_32": model_run_all,
                        "model_causal_at_trig": model_causal_up_to_trig,
                        "model_win_at_trig": model_at_trig_win,
                        "fused_act_causal": fused_act_causal,
                        "fused_act_run": fused_act_run,
                        "fused_act_win": fused_act_win,
                        "vetoed_causal": bool(rule_trig and not fused_act_causal),
                        "vetoed_run": bool(rule_trig and not fused_act_run),
                    }
                    run_records.append(rec)
                    if seed == 0 and pcol == "pred_a05":
                        all_run_rows.append(rec)

                rdf = pd.DataFrame(run_records)
                rest = rdf[rdf["has_restoration"]]
                atks = rdf[rdf["truth_label"] == "ATTACK"]
                bc_repl = rdf[rdf["scenario"] == "B_bc_replacement"]
                other_ben = rdf[(rdf["truth_label"] == "BENIGN") & (rdf["scenario"] != "B_bc_replacement")]
                b3_r17 = rdf[(rdf["scenario"] == "B3_pdv_congestion") & (rdf["rep"] == 17)]

                n_rest_total = len(rest)
                n_rest_lost_run = int((~rest["fused_act_run"]).sum())
                n_rest_lost_causal = int((~rest["fused_act_causal"]).sum())
                n_bc_total = len(bc_repl)
                n_bc_vetoed_run = int(bc_repl["vetoed_run"].sum())
                n_bc_vetoed_causal = int(bc_repl["vetoed_causal"].sum())

                per_seed_res.append({
                    "seed": seed,
                    "restorations_total": int(n_rest_total),
                    "restorations_lost_run32": n_rest_lost_run,
                    "restorations_lost_causal": n_rest_lost_causal,
                    "restorations_preserved_run32": wilson_dict(n_rest_total - n_rest_lost_run, n_rest_total),
                    "all_attack_allowed_run32": wilson_dict(int(atks["fused_act_run"].sum()), len(atks)),
                    "B_bc_repl_rule_triggers": int(bc_repl["rule_triggered_2of3"].sum()),
                    "B_bc_repl_vetoed_run32": wilson_dict(n_bc_vetoed_run, n_bc_total),
                    "B_bc_repl_vetoed_causal": wilson_dict(n_bc_vetoed_causal, n_bc_total),
                    "other_benign_rule_triggers": int(other_ben["rule_triggered_2of3"].sum()),
                    "other_benign_vetoed_run32": int(other_ben["vetoed_run"].sum()),
                    "B3_r17_cases": b3_r17[["run_id", "arm", "actions", "rule_triggered_2of3", "model_run_32", "model_causal_at_trig", "fused_act_run"]].to_dict(orient="records"),
                })

            summary[mname][pcol] = {
                "seed0": per_seed_res[0],
                "all_seeds_rest_lost_run32_max": max(x["restorations_lost_run32"] for x in per_seed_res),
                "all_seeds_rest_lost_causal_max": max(x["restorations_lost_causal"] for x in per_seed_res),
                "all_seeds_bc_veto_rate_run32_min": min(x["B_bc_repl_vetoed_run32"]["rate"] for x in per_seed_res),
                "all_seeds_bc_veto_rate_causal_min": min(x["B_bc_repl_vetoed_causal"]["rate"] for x in per_seed_res),
            }

    pd.DataFrame(all_run_rows).to_csv(OUT / "results" / "shadow_fusion_d2.csv", index=False)
    (OUT / "results" / "shadow_fusion_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[DONE] step4d_fusion.py complete.")


if __name__ == "__main__":
    main()
