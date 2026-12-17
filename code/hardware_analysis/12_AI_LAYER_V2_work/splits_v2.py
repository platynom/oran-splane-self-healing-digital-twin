#!/usr/bin/env python3
"""Deterministic, leakage-free V2 splits matching PREREG_V2.md Section 3.3."""
from __future__ import annotations

from typing import Dict, List
import pandas as pd

ATTACK_SCENARIOS = [
    "A1_rogue_master",
    "A2_sync_spoof",
    "A3_replay",
    "A5_dos_flood",
    "A8_rogue_bc",
    "C1_removal",
    "C2_malformed",
    "C3_wholesecond",
]
BENIGN_SCENARIOS = [
    "baseline",
    "B2_gm_failover",
    "B3_pdv_congestion",
    "B7_topology_change",
    "B_bc_replacement",
]
UNKNOWN_SCENARIO = "B_unplanned_failover"

# Ordered so rot0 tests reps 11-12, cal reps 9-10, train reps 1-8 per Section 3.3 literally
REP_BLOCKS = [
    {1, 2},    # B0
    {3, 4},    # B1
    {5, 6},    # B2
    {7, 8},    # B3
    {9, 10},   # B4
    {11, 12},  # B5
]
ROT_TEST_CAL = [
    (5, 4),  # rot0: test=(11,12), cal=(9,10), train=(1..8)
    (4, 3),  # rot1: test=(9,10), cal=(7,8)
    (3, 2),  # rot2: test=(7,8), cal=(5,6)
    (2, 1),  # rot3: test=(5,6), cal=(3,4)
    (1, 0),  # rot4: test=(3,4), cal=(1,2)
]

C_SHELD_MAP: Dict[int, Dict[str, Dict[str, List[str]]]] = {
    0: {
        "C1_removal": {"test": ["C1_removal__pct65"], "cal": ["C1_removal__pct70"], "train": ["C1_removal__pct75", "C1_removal__pct60"]},
        "C2_malformed": {"test": ["C2_malformed__gap80"], "cal": ["C2_malformed__gap100"], "train": ["C2_malformed__gap150"]},
        "C3_wholesecond": {"test": ["C3_wholesecond__gap100"], "cal": ["C3_wholesecond__gap125"], "train": ["C3_wholesecond__gap150", "C3_wholesecond__gap200"]},
    },
    1: {
        "C1_removal": {"test": ["C1_removal__pct70"], "cal": ["C1_removal__pct60"], "train": ["C1_removal__pct75", "C1_removal__pct65"]},
        "C2_malformed": {"test": ["C2_malformed__gap100"], "cal": ["C2_malformed__gap150"], "train": ["C2_malformed__gap80"]},
        "C3_wholesecond": {"test": ["C3_wholesecond__gap125"], "cal": ["C3_wholesecond__gap150"], "train": ["C3_wholesecond__gap100", "C3_wholesecond__gap200"]},
    },
    2: {
        "C1_removal": {"test": ["C1_removal__pct60"], "cal": ["C1_removal__pct75"], "train": ["C1_removal__pct70", "C1_removal__pct65"]},
        "C2_malformed": {"test": ["C2_malformed__gap150"], "cal": ["C2_malformed__gap80"], "train": ["C2_malformed__gap100"]},
        "C3_wholesecond": {"test": ["C3_wholesecond__gap150"], "cal": ["C3_wholesecond__gap200"], "train": ["C3_wholesecond__gap100", "C3_wholesecond__gap125"]},
    },
    3: {
        "C1_removal": {"test": ["C1_removal__pct75"], "cal": ["C1_removal__pct70"], "train": ["C1_removal__pct65", "C1_removal__pct60"]},
        "C2_malformed": {"test": ["C2_malformed__gap80"], "cal": ["C2_malformed__gap150"], "train": ["C2_malformed__gap100"]},
        "C3_wholesecond": {"test": ["C3_wholesecond__gap200"], "cal": ["C3_wholesecond__gap100"], "train": ["C3_wholesecond__gap125", "C3_wholesecond__gap150"]},
    },
    4: {
        "C1_removal": {"test": ["C1_removal__pct70"], "cal": ["C1_removal__pct65"], "train": ["C1_removal__pct75", "C1_removal__pct60"]},
        "C2_malformed": {"test": ["C2_malformed__gap150"], "cal": ["C2_malformed__gap100"], "train": ["C2_malformed__gap80"]},
        "C3_wholesecond": {"test": ["C3_wholesecond__gap100"], "cal": ["C3_wholesecond__gap150"], "train": ["C3_wholesecond__gap125", "C3_wholesecond__gap200"]},
    },
}

C_LOSO_MAP = {
    "C1_removal": {"cal": ["C1_removal__pct65"], "train": ["C1_removal__pct75", "C1_removal__pct70", "C1_removal__pct60"]},
    "C2_malformed": {"cal": ["C2_malformed__gap150"], "train": ["C2_malformed__gap80", "C2_malformed__gap100"]},
    "C3_wholesecond": {"cal": ["C3_wholesecond__gap150"], "train": ["C3_wholesecond__gap100", "C3_wholesecond__gap125", "C3_wholesecond__gap200"]},
}


def get_sheld_folds_v2(d1_win_df: pd.DataFrame) -> List[Dict]:
    """5 rotations of S-HELD; train/cal filter out train_eligible==False windows per 2c; test keeps ALL 5 windows."""
    elig = d1_win_df["train_eligible"].astype(bool)
    folds = []
    for k, (test_bi, cal_bi) in enumerate(ROT_TEST_CAL):
        test_reps = REP_BLOCKS[test_bi]
        cal_reps = REP_BLOCKS[cal_bi]
        tr_m = pd.Series(False, index=d1_win_df.index)
        cal_m = pd.Series(False, index=d1_win_df.index)
        te_m = pd.Series(False, index=d1_win_df.index)
        unk_te_m = pd.Series(False, index=d1_win_df.index)

        for idx, row in d1_win_df.iterrows():
            sc = row["scenario"]
            rep = int(row["rep"])
            did = row["design_id"]
            is_el = bool(elig.at[idx])
            if sc == UNKNOWN_SCENARIO:
                if rep in test_reps:
                    unk_te_m.at[idx] = True
            elif sc in C_SHELD_MAP[k]:
                cmap = C_SHELD_MAP[k][sc]
                if did in cmap["test"]:
                    te_m.at[idx] = True
                elif did in cmap["cal"] and is_el:
                    cal_m.at[idx] = True
                elif did in cmap["train"] and is_el:
                    tr_m.at[idx] = True
            else:
                if rep in test_reps:
                    te_m.at[idx] = True
                elif rep in cal_reps and is_el:
                    cal_m.at[idx] = True
                elif rep not in test_reps and rep not in cal_reps and is_el:
                    tr_m.at[idx] = True

        folds.append({
            "fold_name": f"rot{k}",
            "train_mask": tr_m,
            "cal_mask": cal_m,
            "test_mask": te_m,
            "unk_test_mask": unk_te_m,
        })
    return folds


def get_sloso_folds_v2(d1_win_df: pd.DataFrame) -> List[Dict]:
    """Leave-one-scenario-out across ALL 13 non-UNKNOWN scenarios (8 attack, 5 benign)."""
    elig = d1_win_df["train_eligible"].astype(bool)
    all_13 = ATTACK_SCENARIOS + BENIGN_SCENARIOS
    folds = []
    for held in all_13:
        tr_m = pd.Series(False, index=d1_win_df.index)
        cal_m = pd.Series(False, index=d1_win_df.index)
        te_m = pd.Series(False, index=d1_win_df.index)

        for idx, row in d1_win_df.iterrows():
            sc = row["scenario"]
            rep = int(row["rep"])
            did = row["design_id"]
            is_el = bool(elig.at[idx])
            if sc == UNKNOWN_SCENARIO:
                continue
            if sc == held:
                te_m.at[idx] = True  # ALL 12 runs x 5 windows tested
            elif is_el:
                if sc in C_LOSO_MAP:
                    cmap = C_LOSO_MAP[sc]
                    if did in cmap["cal"]:
                        cal_m.at[idx] = True
                    elif did in cmap["train"]:
                        tr_m.at[idx] = True
                else:
                    if rep in (9, 10):
                        cal_m.at[idx] = True
                    else:
                        tr_m.at[idx] = True

        folds.append({
            "fold_name": f"loso_{held}",
            "held_scenario": held,
            "held_truth": "ATTACK" if held in ATTACK_SCENARIOS else "BENIGN",
            "train_mask": tr_m,
            "cal_mask": cal_m,
            "test_mask": te_m,
        })
    return folds


def get_comm_masks_d3(d3_df: pd.DataFrame) -> Dict[str, pd.Series]:
    """First 20% chronologically of D3 segments (seg_000..seg_064 = 65 segs) commissioning; rest (263 segs) test."""
    n_segs = int(d3_df["run_id"].nunique())
    n_comm = int(0.20 * n_segs)  # 65
    comm_mask = d3_df["rep"].astype(int) < n_comm
    return {"comm_mask": comm_mask, "test_mask": ~comm_mask}


def get_comm_masks_d4(d4_df: pd.DataFrame) -> Dict[str, pd.Series]:
    """First 20% chronologically of benign windows in each TIMESAFE benign session -> comm; rest -> test."""
    comm_mask = pd.Series(False, index=d4_df.index)
    for sid, g in d4_df.groupby("run_id"):
        ben = g[g["y_active"] == 0].sort_values("win_idx")
        if len(ben) > 0:
            n_c = max(1, int(0.20 * len(ben)))
            comm_idx = ben.index[:n_c]
            comm_mask.loc[comm_idx] = True
    return {"comm_mask": comm_mask, "test_mask": ~comm_mask}
