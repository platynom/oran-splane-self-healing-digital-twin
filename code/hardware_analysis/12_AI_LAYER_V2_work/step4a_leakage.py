#!/usr/bin/env python3
"""Part 4a: Comprehensive pre-training leakage & feature-hygiene checks -> results/leakage_checks.json."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
sys.path.insert(0, str(OUT / "work"))

from ptp_features_v2 import (
    CORE_FEATURES_V2,
    CONTEXT_FEATURES_V2,
    FORBIDDEN_IDENTITY_COLS,
    FORBIDDEN_TIME_OR_LEN_COLS,
)
from splits_v2 import (
    get_comm_masks_d3,
    get_comm_masks_d4,
    get_sheld_folds_v2,
    get_sloso_folds_v2,
)


def check_disjoint(df: pd.DataFrame, masks: dict, col: str) -> dict:
    sets = {name: set(df.loc[m, col].astype(str)) for name, m in masks.items() if m.any()}
    overlaps = {}
    names = list(sets.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            inter = sorted(sets[a] & sets[b])
            if inter:
                overlaps[f"{a}_vs_{b}"] = inter[:20]
    return {"passed": len(overlaps) == 0, "overlaps": overlaps}


def row_hashes(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    sub = df[cols].round(6)
    return pd.Series(
        [hashlib.sha256(",".join(map(str, r)).encode()).hexdigest() for r in sub.to_numpy()],
        index=df.index,
    )


def main() -> None:
    d1 = pd.read_parquet(OUT / "data" / "windows_d1.parquet").copy()
    d3 = pd.read_parquet(OUT / "data" / "windows_d3_hw.parquet").copy()
    d4 = pd.read_parquet(OUT / "data" / "windows_d4_ts.parquet").copy()

    used = set(CORE_FEATURES_V2) | set(CONTEXT_FEATURES_V2)
    forbidden_id = sorted(FORBIDDEN_IDENTITY_COLS & used)
    forbidden_time = sorted(FORBIDDEN_TIME_OR_LEN_COLS & used)
    scenario_derived_present = sorted({"is_active_win"} & set(d1.columns))

    feat_policy_ok = (len(forbidden_id) == 0 and len(forbidden_time) == 0 and len(scenario_derived_present) == 0)

    d1["fhash_all"] = row_hashes(d1, CORE_FEATURES_V2 + CONTEXT_FEATURES_V2)
    d3["fhash_all"] = row_hashes(d3, CORE_FEATURES_V2 + CONTEXT_FEATURES_V2)
    d4["fhash_all"] = row_hashes(d4, CORE_FEATURES_V2 + CONTEXT_FEATURES_V2)

    sheld = get_sheld_folds_v2(d1)
    sheld_ok = True
    sheld_details = []
    for f in sheld:
        masks = {"train": f["train_mask"], "cal": f["cal_mask"], "test": f["test_mask"], "unk_test": f["unk_test_mask"]}
        r_chk = check_disjoint(d1, masks, "run_id")
        d_chk = check_disjoint(d1, masks, "design_id")
        # Check ALL non-test vs test feature hashes (train+cal vs test)
        h_chk = check_disjoint(d1, {"train_cal": f["train_mask"] | f["cal_mask"], "test": f["test_mask"] | f["unk_test_mask"]}, "fhash_all")
        f_ok = r_chk["passed"] and d_chk["passed"] and h_chk["passed"]
        sheld_ok = sheld_ok and f_ok
        sheld_details.append({
            "fold": f["fold_name"],
            "n_train": int(f["train_mask"].sum()),
            "n_cal": int(f["cal_mask"].sum()),
            "n_test": int(f["test_mask"].sum()),
            "n_unk_test": int(f["unk_test_mask"].sum()),
            "run_disjoint": r_chk["passed"],
            "design_disjoint": d_chk["passed"],
            "hash_disjoint": h_chk["passed"],
        })

    sloso = get_sloso_folds_v2(d1)
    sloso_ok = True
    sloso_details = []
    for f in sloso:
        held = f["held_scenario"]
        masks = {"train": f["train_mask"], "cal": f["cal_mask"], "test": f["test_mask"]}
        r_chk = check_disjoint(d1, masks, "run_id")
        d_chk = check_disjoint(d1, masks, "design_id")
        h_chk = check_disjoint(d1, {"train_cal": f["train_mask"] | f["cal_mask"], "test": f["test_mask"]}, "fhash_all")
        held_absent = held not in set(d1.loc[f["train_mask"] | f["cal_mask"], "scenario"])
        f_ok = r_chk["passed"] and d_chk["passed"] and h_chk["passed"] and held_absent
        sloso_ok = sloso_ok and f_ok
        sloso_details.append({
            "fold": f["fold_name"],
            "held_scenario": held,
            "held_absent_from_train_cal": held_absent,
            "run_disjoint": r_chk["passed"],
            "design_disjoint": d_chk["passed"],
            "hash_disjoint": h_chk["passed"],
        })

    # D1 train vs D3/D4 hash & run disjoint + commissioning disjoint
    rot0 = sheld[0]
    d1_tc_hashes = set(d1.loc[rot0["train_mask"] | rot0["cal_mask"], "fhash_all"])
    d3_comm = get_comm_masks_d3(d3)
    d4_comm = get_comm_masks_d4(d4)
    shw_hash_ok = len(d1_tc_hashes & set(d3["fhash_all"])) == 0
    shw_comm_ok = check_disjoint(d3, d3_comm, "run_id")["passed"] and check_disjoint(d3, d3_comm, "fhash_all")["passed"]
    sts_hash_ok = len(d1_tc_hashes & set(d4["fhash_all"])) == 0
    sts_comm_ok = check_disjoint(d4, d4_comm, "fhash_all")["passed"]

    report = {
        "all_passed": bool(feat_policy_ok and sheld_ok and sloso_ok and shw_hash_ok and shw_comm_ok and sts_hash_ok and sts_comm_ok),
        "feature_policy": {
            "passed": feat_policy_ok,
            "core_count": len(CORE_FEATURES_V2),
            "context_count": len(CONTEXT_FEATURES_V2),
            "forbidden_identity_cols_present": forbidden_id,
            "forbidden_time_or_len_cols_present": forbidden_time,
            "scenario_derived_cols_present": scenario_derived_present,
        },
        "s_held": {"passed": sheld_ok, "folds": sheld_details},
        "s_loso": {"passed": sloso_ok, "folds": sloso_details},
        "s_hw": {"passed": shw_hash_ok and shw_comm_ok, "d1_vs_d3_hash_disjoint": shw_hash_ok, "comm_run_and_hash_disjoint": shw_comm_ok},
        "s_ts": {"passed": sts_hash_ok and sts_comm_ok, "d1_vs_d4_hash_disjoint": sts_hash_ok, "comm_hash_disjoint": sts_comm_ok},
    }
    (OUT / "results" / "leakage_checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("LEAKAGE_CHECKS_V2:", json.dumps({k: v["passed"] if isinstance(v, dict) else v for k, v in report.items()}, indent=2))
    if not report["all_passed"]:
        raise RuntimeError("V2 leakage check failed!")


if __name__ == "__main__":
    main()
