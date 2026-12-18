#!/usr/bin/env python3
"""Part 4b & 3.7: Train & evaluate M-GBT, M-TF, open-set conformal benign acceptance,
commissioning calibration, ablations (no-context, argmax, M-ID), and 3.7 fingerprint probe.
Runs across fixed seeds 0..4 using label-free 5-window aggregation (Section 3.2).
"""
from __future__ import annotations

import collections
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.neighbors import NearestNeighbors

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
sys.path.insert(0, str(OUT / "work"))

from ptp_features_v2 import CONTEXT_FEATURES_V2, CORE_FEATURES_V2, SEQ_CORE_DIM_V2
from splits_v2 import (
    ATTACK_SCENARIOS,
    BENIGN_SCENARIOS,
    UNKNOWN_SCENARIO,
    get_comm_masks_d3,
    get_comm_masks_d4,
    get_sheld_folds_v2,
    get_sloso_folds_v2,
)
from stats_utils_v2 import exact_mcnemar_p, run_level_bootstrap, wilson_ci, wilson_dict

SEEDS = [0, 1, 2, 3, 4]
ALPHAS = [0.05, 0.10]

torch.set_num_threads(4)


def assert_prereg_frozen_first() -> None:
    frozen_meta = OUT / "prereg" / "FROZEN_PREREG_V2.json"
    prereg_md = OUT / "prereg" / "PREREG_V2.md"
    if not frozen_meta.exists() or not prereg_md.exists():
        raise RuntimeError("PREREG_V2.md / FROZEN_PREREG_V2.json missing before model training.")


# ---------------------------------------------------------------------------
# Compact Transformer (M-TF)
# ---------------------------------------------------------------------------
class CompactTransformerClassifier(nn.Module):
    def __init__(self, seq_dim: int, ctx_dim: int = 0, d_model: int = 32, nhead: int = 4, num_layers: int = 2, dim_ff: int = 64, dropout: float = 0.1):
        super().__init__()
        self.ctx_dim = ctx_dim
        self.proj = nn.Linear(seq_dim, d_model)
        self.cls_token = nn.Parameter(torch.zeros(1, 1, d_model))
        nn.init.normal_(self.cls_token, std=0.02)
        self.pos_emb = nn.Parameter(torch.zeros(1, 65, d_model))
        nn.init.normal_(self.pos_emb, std=0.02)
        enc_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_ff,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(enc_layer, num_layers=num_layers, enable_nested_tensor=False)
        head_in = d_model * 2
        if ctx_dim > 0:
            self.ctx_net = nn.Sequential(nn.Linear(ctx_dim, 16), nn.GELU())
            head_in += 16
        else:
            self.ctx_net = None
        self.head = nn.Sequential(
            nn.LayerNorm(head_in),
            nn.Linear(head_in, 32),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(32, 1),
        )

    def forward(self, seq_x: torch.Tensor, valid_mask: torch.Tensor, ctx_x: Optional[torch.Tensor] = None) -> torch.Tensor:
        bsz = seq_x.size(0)
        h = self.proj(seq_x)
        cls_tok = self.cls_token.expand(bsz, -1, -1)
        h = torch.cat([cls_tok, h], dim=1) + self.pos_emb[:, : h.size(1) + 1, :]
        cls_valid = torch.zeros((bsz, 1), dtype=torch.bool, device=seq_x.device)
        kpm = torch.cat([cls_valid, ~valid_mask], dim=1)
        out = self.encoder(h, src_key_padding_mask=kpm)
        cls_out = out[:, 0, :]
        tok_out = out[:, 1:, :]
        vm = valid_mask.unsqueeze(-1).float()
        denom = vm.sum(dim=1).clamp(min=1.0)
        mean_out = (tok_out * vm).sum(dim=1) / denom
        feats = [cls_out, mean_out]
        if self.ctx_net is not None and ctx_x is not None:
            feats.append(self.ctx_net(ctx_x))
        return self.head(torch.cat(feats, dim=-1)).squeeze(-1)


class TFWrapper:
    def __init__(self, with_context: bool, seed: int):
        self.with_context = with_context
        self.seed = seed
        self.seq_dim = 23 if with_context else SEQ_CORE_DIM_V2
        self.ctx_dim = len(CONTEXT_FEATURES_V2) if with_context else 0
        self.seq_mean: Optional[np.ndarray] = None
        self.seq_std: Optional[np.ndarray] = None
        self.ctx_med: Optional[np.ndarray] = None
        self.ctx_scale: Optional[np.ndarray] = None
        self.model: Optional[CompactTransformerClassifier] = None

    def _prep_inputs(self, seq_raw: np.ndarray, ctx_raw: Optional[np.ndarray]) -> Tuple[torch.Tensor, torch.Tensor, Optional[torch.Tensor]]:
        s = seq_raw[:, :, : self.seq_dim].astype(np.float32)
        valid = np.abs(seq_raw[:, :, :SEQ_CORE_DIM_V2]).sum(axis=-1) > 0.0
        s_norm = np.clip((s - self.seq_mean) / self.seq_std, -10.0, 10.0)
        s_norm[~valid] = 0.0
        c_t = None
        if self.with_context and ctx_raw is not None:
            c_norm = np.clip((ctx_raw.astype(np.float32) - self.ctx_med) / self.ctx_scale, -10.0, 10.0)
            c_t = torch.from_numpy(c_norm)
        return torch.from_numpy(s_norm), torch.from_numpy(valid), c_t

    def fit(self, seq_tr: np.ndarray, ctx_tr: Optional[np.ndarray], y_tr: np.ndarray) -> "TFWrapper":
        np.random.seed(self.seed)
        torch.manual_seed(self.seed)
        valid_tr = np.abs(seq_tr[:, :, :SEQ_CORE_DIM_V2]).sum(axis=-1) > 0.0
        s_sub = seq_tr[:, :, : self.seq_dim]
        toks = s_sub[valid_tr] if np.any(valid_tr) else s_sub.reshape(-1, self.seq_dim)
        self.seq_mean = toks.mean(axis=0).astype(np.float32)
        self.seq_std = np.maximum(toks.std(axis=0), 0.05).astype(np.float32)
        if self.with_context and ctx_tr is not None:
            self.ctx_med = np.median(ctx_tr, axis=0).astype(np.float32)
            self.ctx_scale = np.maximum(np.std(ctx_tr, axis=0), 0.05).astype(np.float32)

        xs_t, vm_t, xc_t = self._prep_inputs(seq_tr, ctx_tr)
        y_t = torch.from_numpy(y_tr.astype(np.float32))
        n_pos = float(np.sum(y_tr == 1))
        n_neg = float(np.sum(y_tr == 0))
        pos_w = torch.tensor([max(0.5, min(4.0, n_neg / max(n_pos, 1.0)))], dtype=torch.float32)

        self.model = CompactTransformerClassifier(seq_dim=self.seq_dim, ctx_dim=self.ctx_dim)
        opt = torch.optim.AdamW(self.model.parameters(), lr=2e-3, weight_decay=1e-2)
        crit = nn.BCEWithLogitsLoss(pos_weight=pos_w)

        n = len(y_tr)
        bs = 64
        self.model.train()
        for _epoch in range(35):
            perm = torch.randperm(n)
            for start in range(0, n, bs):
                idx = perm[start : start + bs]
                opt.zero_grad()
                logits = self.model(xs_t[idx], vm_t[idx], xc_t[idx] if xc_t is not None else None)
                loss = crit(logits, y_t[idx])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                opt.step()
        self.model.eval()
        return self

    def predict_proba(self, seq_x: np.ndarray, ctx_x: Optional[np.ndarray]) -> np.ndarray:
        assert self.model is not None
        self.model.eval()
        xs_t, vm_t, xc_t = self._prep_inputs(seq_x, ctx_x)
        probs = []
        with torch.no_grad():
            for start in range(0, len(xs_t), 256):
                logits = self.model(
                    xs_t[start : start + 256],
                    vm_t[start : start + 256],
                    xc_t[start : start + 256] if xc_t is not None else None,
                )
                probs.append(torch.sigmoid(logits).cpu().numpy())
        return np.concatenate(probs, axis=0)


# ---------------------------------------------------------------------------
# Identity Strawman M-ID vocabulary encoder (strictly fit on train_mask)
# ---------------------------------------------------------------------------
class IDVocabEncoder:
    def __init__(self) -> None:
        self.vocab_src: List[str] = []
        self.vocab_gm: List[str] = []
        self.vocab_eth: List[str] = []
        self.feat_names: List[str] = []

    def fit(self, df_tr: pd.DataFrame) -> "IDVocabEncoder":
        srcs, gms, eths = set(), set(), set()
        for js in df_tr["id_meta_json"]:
            m = json.loads(js)
            srcs.update(m.get("src_clk_counts", {}).keys())
            gms.update(m.get("gm_clk_counts", {}).keys())
            eths.update(m.get("eth_src_counts", {}).keys())
        self.vocab_src = sorted(s for s in srcs if s)
        self.vocab_gm = sorted(s for s in gms if s)
        self.vocab_eth = sorted(s for s in eths if s)
        self.feat_names = (
            [f"id_src_{s}" for s in self.vocab_src]
            + ["id_src_unseen"]
            + [f"id_gm_{g}" for g in self.vocab_gm]
            + ["id_gm_unseen"]
            + [f"id_eth_{e}" for e in self.vocab_eth]
            + ["id_eth_unseen"]
        )
        return self

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        src_idx = {s: i for i, s in enumerate(self.vocab_src)}
        gm_idx = {g: i for i, g in enumerate(self.vocab_gm)}
        eth_idx = {e: i for i, e in enumerate(self.vocab_eth)}
        ls, lg, le = len(self.vocab_src), len(self.vocab_gm), len(self.vocab_eth)
        mat = np.zeros((len(df), len(self.feat_names)), dtype=np.float32)
        for row_i, js in enumerate(df["id_meta_json"]):
            m = json.loads(js)
            # src
            sc = m.get("src_clk_counts", {})
            tot_s = max(sum(sc.values()), 1)
            un_s = 0.0
            for k, v in sc.items():
                if k in src_idx:
                    mat[row_i, src_idx[k]] = v / tot_s
                else:
                    un_s += v / tot_s
            mat[row_i, ls] = un_s
            # gm
            off = ls + 1
            gc = m.get("gm_clk_counts", {})
            tot_g = max(sum(gc.values()), 1)
            un_g = 0.0
            for k, v in gc.items():
                if k in gm_idx:
                    mat[row_i, off + gm_idx[k]] = v / tot_g
                else:
                    un_g += v / tot_g
            mat[row_i, off + lg] = un_g
            # eth
            off2 = off + lg + 1
            ec = m.get("eth_src_counts", {})
            tot_e = max(sum(ec.values()), 1)
            un_e = 0.0
            for k, v in ec.items():
                if k in eth_idx:
                    mat[row_i, off2 + eth_idx[k]] = v / tot_e
                else:
                    un_e += v / tot_e
            mat[row_i, off2 + le] = un_e
        return mat


# ---------------------------------------------------------------------------
# Open-Set Conformal Benign Acceptance (3.4(b)) & Commissioning (3.4(c))
# ---------------------------------------------------------------------------
def _knn_rms(Z_ref: np.ndarray, Z_q: np.ndarray, k: int = 5) -> np.ndarray:
    k_eff = min(k, len(Z_ref))
    nn_m = NearestNeighbors(n_neighbors=k_eff, metric="euclidean")
    nn_m.fit(Z_ref)
    dists, _ = nn_m.kneighbors(Z_q)
    dim = max(Z_ref.shape[1], 1)
    return dists.mean(axis=1) / np.sqrt(dim)


def _knn_rms_grouped_loo(Z: np.ndarray, groups: np.ndarray, k: int = 5) -> np.ndarray:
    """Compute kNN RMS excluding same-group rows (or self-row if <= 5 distinct groups)."""
    uniq = set(groups.tolist())
    dim = max(Z.shape[1], 1)
    out = np.zeros(len(Z), dtype=np.float64)
    if len(uniq) >= 8:
        for i in range(len(Z)):
            mask = groups != groups[i]
            Z_ref = Z[mask]
            k_eff = min(k, len(Z_ref))
            dists = np.linalg.norm(Z_ref - Z[i], axis=1)
            out[i] = float(np.mean(np.sort(dists)[:k_eff]) / np.sqrt(dim))
    else:
        k_eff = min(k, max(len(Z) - 1, 1))
        for i in range(len(Z)):
            mask = np.ones(len(Z), dtype=bool)
            mask[i] = False
            Z_ref = Z[mask] if np.any(mask) else Z
            dists = np.linalg.norm(Z_ref - Z[i], axis=1)
            out[i] = float(np.mean(np.sort(dists)[: min(k_eff, len(Z_ref))]) / np.sqrt(dim))
    return out


def fit_conformal_calibrator(
    X_tr_ben: np.ndarray,
    X_cal_ben: np.ndarray,
    p_cal_ben: np.ndarray,
    p_cal_atk: np.ndarray,
    k: int = 5,
) -> Dict[str, Any]:
    center = np.median(X_tr_ben, axis=0)
    iqr = np.percentile(X_tr_ben, 75, axis=0) - np.percentile(X_tr_ben, 25, axis=0)
    std = np.std(X_tr_ben, axis=0)
    scale = np.maximum(np.maximum(iqr, std), 0.05)

    Z_ref0 = (X_tr_ben - center) / scale
    Z_cal0 = (X_cal_ben - center) / scale
    d0_cal0 = _knn_rms(Z_ref0, Z_cal0, k=k)
    med_d0 = float(np.median(d0_cal0)) + 1e-6
    q90_p0 = float(np.percentile(p_cal_ben, 90)) + 1e-3
    s0_cal = np.maximum(d0_cal0 / med_d0, p_cal_ben / q90_p0)
    s1_cal = 1.0 - p_cal_atk
    return {
        "center": center,
        "scale": scale,
        "Z_ref0": Z_ref0,
        "med_d0": med_d0,
        "q90_p0": q90_p0,
        "s0_cal": s0_cal,
        "s1_cal": s1_cal,
        "k": k,
    }


def make_comm_calibrator(
    base_cal: Dict[str, Any],
    X_comm0: np.ndarray,
    p_comm0: np.ndarray,
    comm_groups: np.ndarray,
) -> Dict[str, Any]:
    """3.4(c): Recompute ONLY benign reference & calibration distribution from commissioning windows."""
    center = base_cal["center"]
    scale = base_cal["scale"]
    Z_comm = (X_comm0 - center) / scale
    k = base_cal["k"]
    d0_comm = _knn_rms_grouped_loo(Z_comm, comm_groups, k=k)
    med_d0 = float(np.median(d0_comm)) + 1e-6
    q90_p0 = float(np.percentile(p_comm0, 90)) + 1e-3
    s0_cal = np.maximum(d0_comm / med_d0, p_comm0 / q90_p0)
    return {
        "center": center,
        "scale": scale,
        "Z_ref0": Z_comm,
        "med_d0": med_d0,
        "q90_p0": q90_p0,
        "s0_cal": s0_cal,
        "s1_cal": base_cal["s1_cal"],
        "k": k,
    }


def apply_conformal(
    X_test: np.ndarray,
    p_test: np.ndarray,
    cal: Dict[str, Any],
) -> Dict[str, np.ndarray]:
    Z_test = (X_test - cal["center"]) / cal["scale"]
    d0 = _knn_rms(cal["Z_ref0"], Z_test, k=cal["k"])
    s0 = np.maximum(d0 / cal["med_d0"], p_test / cal["q90_p0"])
    s1 = 1.0 - p_test

    s0_cal = cal["s0_cal"]
    s1_cal = cal["s1_cal"]
    # vectorized empirical p-values: (1 + count(s_cal >= s_test)) / (N_cal + 1)
    p0 = (1.0 + (s0_cal[:, None] >= s0[None, :]).sum(axis=0)) / (len(s0_cal) + 1.0)
    p1 = (1.0 + (s1_cal[:, None] >= s1[None, :]).sum(axis=0)) / (len(s1_cal) + 1.0)

    out: Dict[str, np.ndarray] = {"d0": d0, "s0": s0, "s1": s1, "p0": p0, "p1": p1}
    for a in ALPHAS:
        lbl = np.full(len(p_test), "UNKNOWN", dtype=object)
        is_atk = (p1 >= a) & (p0 < a)
        is_ben = (p0 >= a) & (p1 < a)
        lbl[is_atk] = "ATTACK"
        lbl[is_ben] = "BENIGN"
        out[f"pred_a{int(round(a * 100)):02d}"] = lbl
    out["pred_argmax"] = np.where(p_test >= 0.5, "ATTACK", "BENIGN").astype(object)
    return out


# ---------------------------------------------------------------------------
# Section 3.2 Run Aggregation & Metric Summarization
# ---------------------------------------------------------------------------
def aggregate_runs_32(win_df: pd.DataFrame, pred_col: str) -> pd.DataFrame:
    """PREREG 3.2: score all windows of run; ATTACK if >=2 ATTACK; else UNKNOWN if >=1 UNKNOWN; else BENIGN."""
    rows = []
    group_cols = ["split", "fold", "seed", "model", "alpha_mode", "dataset", "run_id", "scenario", "design_id", "truth_label"]
    # Simpler: caller groups by run_id within each (split, fold, seed) chunk
    for rid, g in win_df.groupby("run_id", sort=False):
        preds = g[pred_col].tolist()
        n_atk = sum(1 for x in preds if x == "ATTACK")
        n_unk = sum(1 for x in preds if x == "UNKNOWN")
        if n_atk >= 2:
            rv = "ATTACK"
        elif n_unk >= 1:
            rv = "UNKNOWN"
        else:
            rv = "BENIGN"
        ps = sorted(g["p_hat"].tolist(), reverse=True)
        run_score = float(ps[1] if len(ps) >= 2 else ps[0])
        first = g.iloc[0]
        rows.append({
            "split": first["split"],
            "fold": first["fold"],
            "seed": int(first["seed"]),
            "model": first["model"],
            "alpha_mode": pred_col,
            "dataset": first["dataset"],
            "run_id": rid,
            "scenario": first["scenario"],
            "design_id": first["design_id"],
            "truth_label": first["truth_label"],
            "n_windows": len(g),
            "n_win_attack": n_atk,
            "n_win_unknown": n_unk,
            "run_pred": rv,
            "run_score": run_score,
        })
    return pd.DataFrame(rows)


def compute_run_metrics(run_df: pd.DataFrame, ref_v3_map: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    known = run_df[run_df["truth_label"].isin(["BENIGN", "ATTACK"])].copy()
    unk = run_df[run_df["truth_label"] == "UNKNOWN"].copy()

    ben = known[known["truth_label"] == "BENIGN"]
    atk = known[known["truth_label"] == "ATTACK"]

    n_ben, n_atk = len(ben), len(atk)
    ben_ok = int((ben["run_pred"] == "BENIGN").sum())
    ben_fa = int((ben["run_pred"] == "ATTACK").sum())
    ben_unk = int((ben["run_pred"] == "UNKNOWN").sum())
    atk_ok = int((atk["run_pred"] == "ATTACK").sum())
    atk_fb = int((atk["run_pred"] == "BENIGN").sum())
    atk_unk = int((atk["run_pred"] == "UNKNOWN").sum())

    tnr = ben_ok / n_ben if n_ben else 0.0
    tpr = atk_ok / n_atk if n_atk else 0.0
    bal_acc = 0.5 * (tnr + tpr) if (n_ben and n_atk) else (tnr if n_ben else tpr)

    res: Dict[str, Any] = {
        "n_known_runs": int(len(known)),
        "n_ben_runs": int(n_ben),
        "n_atk_runs": int(n_atk),
        "balanced_acc": round(float(bal_acc), 6),
        "tpr": wilson_dict(atk_ok, n_atk),
        "tnr": wilson_dict(ben_ok, n_ben),
        "ben_false_attack": wilson_dict(ben_fa, n_ben),
        "ben_unknown": wilson_dict(ben_unk, n_ben),
        "atk_false_benign": wilson_dict(atk_fb, n_atk),
        "atk_unknown": wilson_dict(atk_unk, n_atk),
    }

    if n_ben and n_atk:
        yt = (known["truth_label"] == "ATTACK").astype(int).to_numpy()
        ys = known["run_score"].to_numpy()
        yp = (known["run_pred"] == "ATTACK").astype(int).to_numpy()
        try:
            res["roc_auc"] = round(float(roc_auc_score(yt, ys)), 6)
            res["pr_auc"] = round(float(average_precision_score(yt, ys)), 6)
        except Exception:
            pass
        # Strict correctness bootstrap for balanced accuracy (BENIGN==BENIGN & ATTACK==ATTACK)
        y_corr_ben = (ben["run_pred"] == "BENIGN").astype(int).to_numpy()
        y_corr_atk = (atk["run_pred"] == "ATTACK").astype(int).to_numpy()
        rng = np.random.default_rng(0)
        bals = []
        for _ in range(2000):
            s0 = rng.choice(y_corr_ben, size=len(y_corr_ben), replace=True)
            s1 = rng.choice(y_corr_atk, size=len(y_corr_atk), replace=True)
            bals.append(0.5 * (float(np.mean(s0)) + float(np.mean(s1))))
        res["balanced_acc_boot_ci95"] = [round(float(np.percentile(bals, 2.5)), 6), round(float(np.percentile(bals, 97.5)), 6)]

    # B_bc_replacement subset
    bc = known[known["scenario"] == "B_bc_replacement"]
    if len(bc):
        res["B_bc_replacement_false_attack"] = wilson_dict(int((bc["run_pred"] == "ATTACK").sum()), len(bc))
        res["B_bc_replacement_benign"] = wilson_dict(int((bc["run_pred"] == "BENIGN").sum()), len(bc))

    # B_unplanned_failover subset
    if len(unk):
        res["B_unplanned_unknown"] = wilson_dict(int((unk["run_pred"] == "UNKNOWN").sum()), len(unk))
        res["B_unplanned_attack"] = wilson_dict(int((unk["run_pred"] == "ATTACK").sum()), len(unk))
        res["B_unplanned_benign"] = wilson_dict(int((unk["run_pred"] == "BENIGN").sum()), len(unk))

    # Exact McNemar vs rule v3
    if ref_v3_map is not None and len(known):
        v3_preds = known["run_id"].map(ref_v3_map).to_numpy()
        y_t = known["truth_label"].to_numpy()
        pred_m = known["run_pred"].to_numpy()
        res["mcnemar_vs_rule_v3"] = exact_mcnemar_p(y_t, pred_m, v3_preds)
    return res


def compute_win_metrics(win_df: pd.DataFrame, pred_col: str) -> Dict[str, Any]:
    known = win_df[win_df["truth_label"].isin(["BENIGN", "ATTACK"])].copy()
    ben = known[known["truth_label"] == "BENIGN"]
    atk = known[known["truth_label"] == "ATTACK"]
    n_ben, n_atk = len(ben), len(atk)
    ben_ok = int((ben[pred_col] == "BENIGN").sum())
    ben_fa = int((ben[pred_col] == "ATTACK").sum())
    ben_unk = int((ben[pred_col] == "UNKNOWN").sum())
    atk_ok = int((atk[pred_col] == "ATTACK").sum())
    atk_fb = int((atk[pred_col] == "BENIGN").sum())
    atk_unk = int((atk[pred_col] == "UNKNOWN").sum())
    tnr = ben_ok / n_ben if n_ben else 0.0
    tpr = atk_ok / n_atk if n_atk else 0.0
    out: Dict[str, Any] = {
        "n_known_wins": int(len(known)),
        "balanced_acc": round(float(0.5 * (tnr + tpr) if (n_ben and n_atk) else (tnr if n_ben else tpr)), 6),
        "tpr": wilson_dict(atk_ok, n_atk),
        "tnr": wilson_dict(ben_ok, n_ben),
        "ben_false_attack": wilson_dict(ben_fa, n_ben),
        "ben_unknown": wilson_dict(ben_unk, n_ben),
        "atk_false_benign": wilson_dict(atk_fb, n_atk),
        "atk_unknown": wilson_dict(atk_unk, n_atk),
    }
    if n_ben and n_atk:
        yt = (known["truth_label"] == "ATTACK").astype(int).to_numpy()
        ys = known["p_hat"].to_numpy()
        try:
            out["roc_auc"] = round(float(roc_auc_score(yt, ys)), 6)
            out["pr_auc"] = round(float(average_precision_score(yt, ys)), 6)
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Fold runner
# ---------------------------------------------------------------------------
def train_predict_fold(
    model_name: str,
    seed: int,
    df_tr: pd.DataFrame,
    seq_tr: np.ndarray,
    df_cal: pd.DataFrame,
    seq_cal: np.ndarray,
    targets: Dict[str, Tuple[pd.DataFrame, np.ndarray]],
    save_prefix: Optional[Path] = None,
) -> Dict[str, pd.DataFrame]:
    y_tr = df_tr["y_train"].to_numpy(dtype=int)
    cal_ben_m = (df_cal["y_train"] == 0).to_numpy()
    cal_atk_m = (df_cal["y_train"] == 1).to_numpy()
    tr_ben_m = (y_tr == 0)

    if model_name in ("M-GBT_ctx", "M-GBT_noctx"):
        cols = CORE_FEATURES_V2 + CONTEXT_FEATURES_V2 if model_name == "M-GBT_ctx" else CORE_FEATURES_V2
        X_tr = df_tr[cols].to_numpy(dtype=np.float64)
        X_cal = df_cal[cols].to_numpy(dtype=np.float64)
        clf = HistGradientBoostingClassifier(
            max_iter=150,
            max_depth=5,
            learning_rate=0.06,
            min_samples_leaf=5,
            l2_regularization=1.0,
            class_weight="balanced",
            random_state=seed,
        )
        clf.fit(X_tr, y_tr)
        p_cal = clf.predict_proba(X_cal)[:, 1]
        X_cal_map = {k: v[0][cols].to_numpy(dtype=np.float64) for k, v in targets.items()}
        p_map = {k: clf.predict_proba(X_cal_map[k])[:, 1] for k in targets}
        if save_prefix is not None:
            joblib.dump({"model": clf, "cols": cols}, str(save_prefix) + ".joblib")

    elif model_name in ("M-TF_ctx", "M-TF_noctx"):
        with_ctx = (model_name == "M-TF_ctx")
        cols = CORE_FEATURES_V2 + CONTEXT_FEATURES_V2 if with_ctx else CORE_FEATURES_V2
        ctx_tr = df_tr[CONTEXT_FEATURES_V2].to_numpy(dtype=np.float32) if with_ctx else None
        ctx_cal = df_cal[CONTEXT_FEATURES_V2].to_numpy(dtype=np.float32) if with_ctx else None
        tf = TFWrapper(with_context=with_ctx, seed=seed).fit(seq_tr, ctx_tr, y_tr)
        X_tr = df_tr[cols].to_numpy(dtype=np.float64)
        X_cal = df_cal[cols].to_numpy(dtype=np.float64)
        p_cal = tf.predict_proba(seq_cal, ctx_cal)
        X_cal_map = {k: v[0][cols].to_numpy(dtype=np.float64) for k, v in targets.items()}
        p_map = {}
        for k, (df_t, seq_t) in targets.items():
            ctx_t = df_t[CONTEXT_FEATURES_V2].to_numpy(dtype=np.float32) if with_ctx else None
            p_map[k] = tf.predict_proba(seq_t, ctx_t)
        if save_prefix is not None:
            torch.save(
                {
                    "state_dict": tf.model.state_dict(),
                    "with_context": with_ctx,
                    "seq_mean": tf.seq_mean,
                    "seq_std": tf.seq_std,
                    "ctx_med": tf.ctx_med,
                    "ctx_scale": tf.ctx_scale,
                },
                str(save_prefix) + ".pt",
            )

    elif model_name == "M-ID":
        id_enc = IDVocabEncoder().fit(df_tr)
        X_tr_core = df_tr[CORE_FEATURES_V2].to_numpy(dtype=np.float64)
        X_cal_core = df_cal[CORE_FEATURES_V2].to_numpy(dtype=np.float64)
        X_tr = np.hstack([X_tr_core, id_enc.transform(df_tr)])
        X_cal = np.hstack([X_cal_core, id_enc.transform(df_cal)])
        clf = HistGradientBoostingClassifier(
            max_iter=150,
            max_depth=5,
            learning_rate=0.06,
            min_samples_leaf=5,
            l2_regularization=1.0,
            class_weight="balanced",
            random_state=seed,
        )
        clf.fit(X_tr, y_tr)
        p_cal = clf.predict_proba(X_cal)[:, 1]
        X_cal_map = {
            k: np.hstack([v[0][CORE_FEATURES_V2].to_numpy(dtype=np.float64), id_enc.transform(v[0])])
            for k, v in targets.items()
        }
        p_map = {k: clf.predict_proba(X_cal_map[k])[:, 1] for k in targets}
        if save_prefix is not None:
            joblib.dump({"model": clf, "id_enc": id_enc}, str(save_prefix) + ".joblib")
    else:
        raise ValueError(model_name)

    cal_obj = fit_conformal_calibrator(
        X_tr[tr_ben_m],
        X_cal[cal_ben_m],
        p_cal[cal_ben_m],
        p_cal[cal_atk_m],
        k=5,
    )
    if save_prefix is not None:
        joblib.dump(cal_obj, str(save_prefix) + "_cal.joblib")

    out_dfs = {}
    for k, (df_t, _seq_t) in targets.items():
        if k.endswith(("_comm_cal", "_post_raw")):
            # commissioning fit and post-comm eval handled via make_comm_calibrator
            out_dfs[k] = (X_cal_map[k], p_map[k], cal_obj)
            continue
        conf = apply_conformal(X_cal_map[k], p_map[k], cal_obj)
        res_df = df_t[["dataset", "run_id", "scenario", "rep", "design_id", "truth_label", "win_idx"]].copy()
        res_df["p_hat"] = p_map[k]
        res_df["d0"] = conf["d0"]
        res_df["p0"] = conf["p0"]
        res_df["p1"] = conf["p1"]
        res_df["pred_a05"] = conf["pred_a05"]
        res_df["pred_a10"] = conf["pred_a10"]
        res_df["pred_argmax"] = conf["pred_argmax"]
        out_dfs[k] = res_df
    return out_dfs


# ---------------------------------------------------------------------------
# 3.7 Fingerprint Probe
# ---------------------------------------------------------------------------
def run_fingerprint_probe(d1_df: pd.DataFrame) -> Dict[str, Any]:
    print("[3.7] Running Benign-Scenario Fingerprint Probe...")
    ben = d1_df[d1_df["scenario"].isin(BENIGN_SCENARIOS)].copy().reset_index(drop=True)
    scen_to_idx = {s: i for i, s in enumerate(BENIGN_SCENARIOS)}
    y_all = ben["scenario"].map(scen_to_idx).to_numpy()
    run_df = ben[["run_id", "scenario"]].drop_duplicates().reset_index(drop=True)
    run_y = run_df["scenario"].map(scen_to_idx).to_numpy()

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=0)
    results = {}
    for variant, cols in [
        ("with_context", CORE_FEATURES_V2 + CONTEXT_FEATURES_V2),
        ("no_context", CORE_FEATURES_V2),
    ]:
        X_all = ben[cols].to_numpy(dtype=np.float64)
        seed_win_acc, seed_run_acc = [], []
        imp_acc = np.zeros(len(cols), dtype=np.float64)
        n_imp = 0
        for seed in SEEDS:
            oof_pred = np.zeros(len(ben), dtype=int)
            oof_prob = np.zeros((len(ben), len(BENIGN_SCENARIOS)), dtype=np.float64)
            for tr_r, te_r in skf.split(run_df, run_y):
                tr_runs = set(run_df.iloc[tr_r]["run_id"])
                te_runs = set(run_df.iloc[te_r]["run_id"])
                tr_m = ben["run_id"].isin(tr_runs).to_numpy()
                te_m = ben["run_id"].isin(te_runs).to_numpy()
                clf = HistGradientBoostingClassifier(
                    max_iter=150, max_depth=5, learning_rate=0.06, min_samples_leaf=5, l2_regularization=1.0, random_state=seed
                )
                clf.fit(X_all[tr_m], y_all[tr_m])
                oof_pred[te_m] = clf.predict(X_all[te_m])
                oof_prob[te_m] = clf.predict_proba(X_all[te_m])
                if seed == 0:
                    pi = permutation_importance(clf, X_all[te_m], y_all[te_m], n_repeats=10, random_state=seed)
                    imp_acc += pi.importances_mean
                    n_imp += 1
            win_acc = float(np.mean(oof_pred == y_all))
            ben_tmp = ben[["run_id", "scenario"]].copy()
            ben_tmp["y"] = y_all
            for i in range(len(BENIGN_SCENARIOS)):
                ben_tmp[f"p{i}"] = oof_prob[:, i]
            rm = ben_tmp.groupby("run_id")[[f"p{i}" for i in range(len(BENIGN_SCENARIOS))] + ["y"]].mean()
            rpred = rm[[f"p{i}" for i in range(len(BENIGN_SCENARIOS))]].to_numpy().argmax(axis=1)
            run_acc = float(np.mean(rpred == rm["y"].to_numpy().astype(int)))
            seed_win_acc.append(win_acc)
            seed_run_acc.append(run_acc)

        imp_mean = imp_acc / max(n_imp, 1)
        top_idx = np.argsort(imp_mean)[::-1][:10]
        top10 = [{"feature": cols[i], "perm_importance": round(float(imp_mean[i]), 6)} for i in top_idx]
        results[variant] = {
            "chance_acc": 0.20,
            "n_runs": int(len(run_df)),
            "n_windows": int(len(ben)),
            "win_acc_mean": round(float(np.mean(seed_win_acc)), 6),
            "win_acc_std": round(float(np.std(seed_win_acc)), 6),
            "run_acc_mean": round(float(np.mean(seed_run_acc)), 6),
            "run_acc_std": round(float(np.std(seed_run_acc)), 6),
            "run_acc_seed0": wilson_dict(int(round(seed_run_acc[0] * len(run_df))), len(run_df)),
            "top10_permutation_importance": top10,
        }
    (OUT / "results" / "fingerprint_probe.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


# ---------------------------------------------------------------------------
# 3.8 Recovery-Harm Predictor (N5, EXPLORATORY)
# ---------------------------------------------------------------------------
def run_recovery_harm_n5(d2_df: pd.DataFrame) -> Dict[str, Any]:
    print("[3.8] Running Recovery-Harm Predictor N5 (EXPLORATORY, LOSO on D2)...")
    d2_inv = pd.read_csv(OUT / "data" / "d2_inventory.csv")
    inv_map = {r["run_id"]: r for _, r in d2_inv.iterrows()}
    trig_runs = []
    for rid, g in d2_df.groupby("run_id", sort=False):
        g = g.sort_values("win_idx")
        inv_r = inv_map[rid]
        act_str = str(inv_r.get("actions", "") or "")
        if act_str == "nan":
            act_str = ""
        atk_rows = g[g["loop_verdict"] == "ATTACK"]
        if not act_str and len(atk_rows) == 0:
            continue
        t_trig = None
        if "@" in act_str:
            try:
                t_trig = float(act_str.split("@")[1].split(",")[0])
            except Exception:
                t_trig = None
        if t_trig is None and len(atk_rows) > 0:
            t_trig = float(atk_rows.iloc[0]["loop_t_rel"])
        if t_trig is None:
            continue
        # Strictly pre-action window: latest eval window strictly before trigger
        pre = g[g["loop_t_rel"] < t_trig]
        wrow = pre.iloc[-1] if len(pre) > 0 else g.iloc[0]
        truth = str(wrow["truth_label"])
        harmful = 1 if truth in ("BENIGN", "UNKNOWN") else 0
        rec = dict(wrow)
        rec["harmful"] = harmful
        rec["t_trig_rel"] = float(t_trig)
        rec["trigger_source"] = "act" if "@" in act_str else "rule_attack"
        trig_runs.append(rec)

    tdf = pd.DataFrame(trig_runs).reset_index(drop=True)
    cols = CORE_FEATURES_V2 + CONTEXT_FEATURES_V2
    X = tdf[cols].to_numpy(dtype=np.float64)
    y = tdf["harmful"].to_numpy(dtype=int)

    # Scenario LOSO across triggered runs
    oof_p = np.full(len(tdf), np.nan)
    for sc in sorted(tdf["scenario"].unique()):
        te_m = (tdf["scenario"] == sc).to_numpy()
        tr_m = ~te_m
        if len(np.unique(y[tr_m])) < 2:
            oof_p[te_m] = float(np.mean(y[tr_m]))
            continue
        clf = HistGradientBoostingClassifier(
            max_iter=100, max_depth=4, learning_rate=0.06, min_samples_leaf=3, class_weight="balanced", random_state=0
        )
        clf.fit(X[tr_m], y[tr_m])
        oof_p[te_m] = clf.predict_proba(X[te_m])[:, 1]

    auroc = float(roc_auc_score(y, oof_p)) if len(np.unique(y)) == 2 else None
    ap = float(average_precision_score(y, oof_p)) if len(np.unique(y)) == 2 else None
    b3_rows = tdf[tdf["run_id"].str.contains("r17", na=False) | (tdf["scenario"] == "B3_pdv_congestion")].copy()
    b3_rows["oof_p_harmful"] = oof_p[b3_rows.index]
    b3_summary = [
        {
            "run_id": str(r["run_id"]),
            "scenario": str(r["scenario"]),
            "truth_label": str(r["truth_label"]),
            "harmful_target": int(r["harmful"]),
            "t_trig_rel": float(r["t_trig_rel"]),
            "oof_p_harmful": round(float(r["oof_p_harmful"]), 6),
        }
        for _, r in b3_rows.iterrows()
    ]
    res = {
        "status": "EXPLORATORY",
        "n_triggered_runs": int(len(tdf)),
        "n_harmful": int(y.sum()),
        "n_beneficial": int((1 - y).sum()),
        "loso_auroc": round(auroc, 6) if auroc is not None else None,
        "loso_pr_auc": round(ap, 6) if ap is not None else None,
        "b3_and_r17_cases": b3_summary,
    }
    (OUT / "results" / "recovery_harm_n5.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


def main() -> None:
    t0 = time.time()
    assert_prereg_frozen_first()
    d1_df = pd.read_parquet(OUT / "data" / "windows_d1.parquet")
    d1_seq = np.load(OUT / "data" / "seq_d1.npz")["seq"]
    d2_df = pd.read_parquet(OUT / "data" / "windows_d2.parquet")
    d3_df = pd.read_parquet(OUT / "data" / "windows_d3_hw.parquet")
    d3_seq = np.load(OUT / "data" / "seq_d3_hw.npz")["seq"]
    d4_df = pd.read_parquet(OUT / "data" / "windows_d4_ts.parquet")
    d4_seq = np.load(OUT / "data" / "seq_d4_ts.npz")["seq"]

    # Load rule_v3 reference predictions for exact run-level McNemar
    rule_rep = json.loads((OUT / "results" / "rule_reproduction.json").read_text(encoding="utf-8"))
    rd1 = pd.read_csv(OUT / "results" / "rule_d1_runs.csv")
    rd3 = pd.read_csv(OUT / "results" / "rule_d3_runs.csv")
    v3_d1_map = dict(zip(rd1["run_id"], rd1["v3_verdict"]))
    v3_d3_map = dict(zip(rd3["run_id"], rd3["v3_verdict"]))

    sheld_folds = get_sheld_folds_v2(d1_df)
    sloso_folds = get_sloso_folds_v2(d1_df)
    comm_d3 = get_comm_masks_d3(d3_df)
    comm_d4 = get_comm_masks_d4(d4_df)

    models_dir = OUT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    res_dir = OUT / "results"

    # Storage for summary metrics
    all_metrics: Dict[str, Any] = {}
    table_rows: List[Dict[str, Any]] = []

    models_sheld = ["M-GBT_ctx", "M-GBT_noctx", "M-TF_ctx", "M-TF_noctx", "M-ID"]
    models_sloso = ["M-GBT_ctx", "M-TF_ctx"]

    # ------------------------------------------------------------------
    # 1. S-HELD (5 rotations x 5 seeds) + S-HW / S-HW-COMM / S-TS / S-TS-COMM on rot0
    # ------------------------------------------------------------------
    sheld_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sheld}
    hw_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sheld}
    hw_comm_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sheld}
    ts_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sheld}
    ts_comm_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sheld}

    for mname in models_sheld:
        m_t0 = time.time()
        print(f"[S-HELD + Transfer] Training {mname} across 5 rotations x 5 seeds...")
        for fold in sheld_folds:
            fname = fold["fold_name"]
            tr_m = fold["train_mask"].to_numpy()
            cal_m = fold["cal_mask"].to_numpy()
            te_all_m = (fold["test_mask"] | fold["unk_test_mask"]).to_numpy()

            targets: Dict[str, Tuple[pd.DataFrame, np.ndarray]] = {
                "sheld": (d1_df.loc[te_all_m], d1_seq[te_all_m]),
            }
            if fname == "rot0":
                targets["d3_all"] = (d3_df, d3_seq)
                targets["d3_comm_cal"] = (d3_df.loc[comm_d3["comm_mask"].to_numpy()], d3_seq[comm_d3["comm_mask"].to_numpy()])
                targets["d3_post_raw"] = (d3_df.loc[comm_d3["test_mask"].to_numpy()], d3_seq[comm_d3["test_mask"].to_numpy()])
                targets["d4_all"] = (d4_df, d4_seq)
                targets["d4_comm_cal"] = (d4_df.loc[comm_d4["comm_mask"].to_numpy()], d4_seq[comm_d4["comm_mask"].to_numpy()])
                targets["d4_post_raw"] = (d4_df.loc[comm_d4["test_mask"].to_numpy()], d4_seq[comm_d4["test_mask"].to_numpy()])

            for seed in SEEDS:
                sp = (models_dir / f"{mname}_{fname}_seed{seed}") if fname == "rot0" else None
                out = train_predict_fold(
                    mname,
                    seed,
                    d1_df.loc[tr_m],
                    d1_seq[tr_m],
                    d1_df.loc[cal_m],
                    d1_seq[cal_m],
                    targets,
                    save_prefix=sp,
                )
                df_sh = out["sheld"].copy()
                df_sh["split"], df_sh["fold"], df_sh["seed"], df_sh["model"] = "S-HELD", fname, seed, mname
                sheld_preds_by_model[mname].append(df_sh)

                if fname == "rot0":
                    # S-HW (all 328 segs)
                    df_hw = out["d3_all"].copy()
                    df_hw["split"], df_hw["fold"], df_hw["seed"], df_hw["model"] = "S-HW", "rot0", seed, mname
                    hw_preds_by_model[mname].append(df_hw)

                    # S-HW-COMM: fit comm cal on 65 comm segs, predict 263 post-comm segs
                    X_d3_comm, p_d3_comm, base_cal_hw = out["d3_comm_cal"]
                    X_d3_post, p_d3_post, _ = out["d3_post_raw"]
                    df_d3_comm = d3_df.loc[comm_d3["comm_mask"].to_numpy()]
                    df_d3_post = d3_df.loc[comm_d3["test_mask"].to_numpy()]
                    cal_hw_comm = make_comm_calibrator(base_cal_hw, X_d3_comm, p_d3_comm, df_d3_comm["run_id"].to_numpy())
                    conf_hw_comm = apply_conformal(X_d3_post, p_d3_post, cal_hw_comm)
                    df_hwc = df_d3_post[["dataset", "run_id", "scenario", "rep", "design_id", "truth_label", "win_idx"]].copy()
                    df_hwc["p_hat"] = p_d3_post
                    df_hwc["d0"], df_hwc["p0"], df_hwc["p1"] = conf_hw_comm["d0"], conf_hw_comm["p0"], conf_hw_comm["p1"]
                    df_hwc["pred_a05"], df_hwc["pred_a10"], df_hwc["pred_argmax"] = conf_hw_comm["pred_a05"], conf_hw_comm["pred_a10"], conf_hw_comm["pred_argmax"]
                    df_hwc["split"], df_hwc["fold"], df_hwc["seed"], df_hwc["model"] = "S-HW-COMM", "rot0", seed, mname
                    hw_comm_preds_by_model[mname].append(df_hwc)

                    # S-TS (all 197 wins)
                    df_ts = out["d4_all"].copy()
                    df_ts["split"], df_ts["fold"], df_ts["seed"], df_ts["model"] = "S-TS", "rot0", seed, mname
                    ts_preds_by_model[mname].append(df_ts)

                    # S-TS-COMM: fit comm cal on first 20% benign per session, predict remaining 187 wins
                    X_d4_comm, p_d4_comm, base_cal_ts = out["d4_comm_cal"]
                    X_d4_post, p_d4_post, _ = out["d4_post_raw"]
                    df_d4_comm = d4_df.loc[comm_d4["comm_mask"].to_numpy()]
                    df_d4_post = d4_df.loc[comm_d4["test_mask"].to_numpy()]
                    cal_ts_comm = make_comm_calibrator(base_cal_ts, X_d4_comm, p_d4_comm, df_d4_comm["run_id"].to_numpy())
                    conf_ts_comm = apply_conformal(X_d4_post, p_d4_post, cal_ts_comm)
                    df_tsc = df_d4_post[["dataset", "run_id", "scenario", "rep", "design_id", "truth_label", "win_idx"]].copy()
                    df_tsc["p_hat"] = p_d4_post
                    df_tsc["d0"], df_tsc["p0"], df_tsc["p1"] = conf_ts_comm["d0"], conf_ts_comm["p0"], conf_ts_comm["p1"]
                    df_tsc["pred_a05"], df_tsc["pred_a10"], df_tsc["pred_argmax"] = conf_ts_comm["pred_a05"], conf_ts_comm["pred_a10"], conf_ts_comm["pred_argmax"]
                    df_tsc["split"], df_tsc["fold"], df_tsc["seed"], df_tsc["model"] = "S-TS-COMM", "rot0", seed, mname
                    ts_comm_preds_by_model[mname].append(df_tsc)

        print(f"  done {mname} S-HELD+Transfer in {time.time() - m_t0:.1f}s")

    # ------------------------------------------------------------------
    # 2. S-LOSO (13 scenarios x 5 seeds)
    # ------------------------------------------------------------------
    sloso_preds_by_model: Dict[str, List[pd.DataFrame]] = {m: [] for m in models_sloso}
    for mname in models_sloso:
        m_t0 = time.time()
        print(f"[S-LOSO] Training {mname} across 13 scenarios x 5 seeds...")
        for fold in sloso_folds:
            fname = fold["fold_name"]
            tr_m = fold["train_mask"].to_numpy()
            cal_m = fold["cal_mask"].to_numpy()
            te_m = fold["test_mask"].to_numpy()
            targets = {"sloso": (d1_df.loc[te_m], d1_seq[te_m])}
            for seed in SEEDS:
                out = train_predict_fold(
                    mname, seed, d1_df.loc[tr_m], d1_seq[tr_m], d1_df.loc[cal_m], d1_seq[cal_m], targets
                )
                df_lo = out["sloso"].copy()
                df_lo["split"], df_lo["fold"], df_lo["seed"], df_lo["model"] = "S-LOSO", fname, seed, mname
                sloso_preds_by_model[mname].append(df_lo)
        print(f"  done {mname} S-LOSO in {time.time() - m_t0:.1f}s")

    # ------------------------------------------------------------------
    # 3. Save prediction CSVs & compute full metrics
    # ------------------------------------------------------------------
    def _process_and_save(split_name: str, preds_dict: Dict[str, List[pd.DataFrame]], ref_v3: Optional[Dict[str, str]], is_window_only: bool = False) -> None:
        all_metrics.setdefault(split_name, {})
        for mname, dfs in preds_dict.items():
            wdf = pd.concat(dfs, ignore_index=True)
            safe_m = mname.replace("-", "_")
            safe_s = split_name.replace("-", "_").lower()
            wdf.to_csv(res_dir / f"predictions_{safe_s}_{safe_m}_win.csv", index=False)

            all_metrics[split_name].setdefault(mname, {})
            for pcol in ["pred_a05", "pred_a10", "pred_argmax"]:
                # Per-seed aggregation
                seed_run_list = []
                seed_summaries = []
                for seed in SEEDS:
                    w_sub = wdf[wdf["seed"] == seed]
                    w_met = compute_win_metrics(w_sub, pcol)
                    if not is_window_only:
                        # Group by (fold, run_id) so rotations stay distinct trials cleanly
                        r_parts = []
                        for _f, gf in w_sub.groupby("fold", sort=False):
                            r_parts.append(aggregate_runs_32(gf, pcol))
                        rdf = pd.concat(r_parts, ignore_index=True)
                        seed_run_list.append(rdf)
                        r_met = compute_run_metrics(rdf, ref_v3_map=ref_v3)
                    else:
                        r_met = w_met
                    seed_summaries.append({"seed": seed, "run": r_met, "win": w_met})

                if not is_window_only:
                    all_runs_df = pd.concat(seed_run_list, ignore_index=True)
                    if pcol == "pred_a05":
                        all_runs_df.to_csv(res_dir / f"predictions_{safe_s}_{safe_m}_run.csv", index=False)
                    elif pcol == "pred_argmax":
                        all_runs_df.to_csv(res_dir / f"predictions_{safe_s}_{safe_m}_argmax_run.csv", index=False)
                    elif pcol == "pred_a10":
                        all_runs_df.to_csv(res_dir / f"predictions_{safe_s}_{safe_m}_a10_run.csv", index=False)

                bal_runs = [s["run"]["balanced_acc"] for s in seed_summaries]
                bal_wins = [s["win"]["balanced_acc"] for s in seed_summaries]
                s0 = seed_summaries[0]

                summary_entry: Dict[str, Any] = {
                    "seed0": s0,
                    "seeds_mean_run_bal_acc": round(float(np.mean(bal_runs)), 6),
                    "seeds_std_run_bal_acc": round(float(np.std(bal_runs)), 6),
                    "seeds_min_run_bal_acc": round(float(np.min(bal_runs)), 6),
                    "seeds_max_run_bal_acc": round(float(np.max(bal_runs)), 6),
                    "seeds_mean_win_bal_acc": round(float(np.mean(bal_wins)), 6),
                    "seeds_std_win_bal_acc": round(float(np.std(bal_wins)), 6),
                }
                # Special breakdown for S-LOSO: worst-case across 13 scenarios (seed0 & across seeds mean)
                if split_name == "S-LOSO" and not is_window_only:
                    r0 = seed_run_list[0]
                    per_scen_0 = {}
                    for sc, gsc in r0.groupby("scenario"):
                        per_scen_0[sc] = {
                            "truth": str(gsc["truth_label"].iloc[0]),
                            "n_runs": int(len(gsc)),
                            "n_benign": int((gsc["run_pred"] == "BENIGN").sum()),
                            "n_attack": int((gsc["run_pred"] == "ATTACK").sum()),
                            "n_unknown": int((gsc["run_pred"] == "UNKNOWN").sum()),
                            "frac_benign": round(float((gsc["run_pred"] == "BENIGN").mean()), 6),
                            "frac_attack": round(float((gsc["run_pred"] == "ATTACK").mean()), 6),
                            "frac_unknown": round(float((gsc["run_pred"] == "UNKNOWN").mean()), 6),
                        }
                    # Also across all 5 seeds pooled per scenario
                    r_all = pd.concat(seed_run_list, ignore_index=True)
                    per_scen_all = {}
                    for sc, gsc in r_all.groupby("scenario"):
                        per_scen_all[sc] = {
                            "truth": str(gsc["truth_label"].iloc[0]),
                            "n_trials": int(len(gsc)),
                            "frac_benign": round(float((gsc["run_pred"] == "BENIGN").mean()), 6),
                            "frac_attack": round(float((gsc["run_pred"] == "ATTACK").mean()), 6),
                            "frac_unknown": round(float((gsc["run_pred"] == "UNKNOWN").mean()), 6),
                        }
                    summary_entry["per_scenario_seed0"] = per_scen_0
                    summary_entry["per_scenario_all_seeds"] = per_scen_all

                all_metrics[split_name][mname][pcol] = summary_entry
                table_rows.append({
                    "split": split_name,
                    "model": mname,
                    "mode": pcol,
                    "seed0_run_bal_acc": s0["run"]["balanced_acc"],
                    "seeds_mean_run_bal_acc": summary_entry["seeds_mean_run_bal_acc"],
                    "seeds_std_run_bal_acc": summary_entry["seeds_std_run_bal_acc"],
                    "seed0_win_bal_acc": s0["win"]["balanced_acc"],
                    "seed0_run_ben_fa": s0["run"]["ben_false_attack"]["rate"],
                    "seed0_run_tpr": s0["run"]["tpr"]["rate"],
                    "seed0_run_tnr": s0["run"]["tnr"]["rate"],
                })

    _process_and_save("S-HELD", sheld_preds_by_model, ref_v3=v3_d1_map)
    _process_and_save("S-LOSO", sloso_preds_by_model, ref_v3=v3_d1_map)
    _process_and_save("S-HW", hw_preds_by_model, ref_v3=v3_d3_map)
    _process_and_save("S-HW-COMM", hw_comm_preds_by_model, ref_v3=v3_d3_map)
    _process_and_save("S-TS", ts_preds_by_model, ref_v3=None, is_window_only=True)
    _process_and_save("S-TS-COMM", ts_comm_preds_by_model, ref_v3=None, is_window_only=True)

    # Exact McNemar comparing with_context vs no_context on S-HELD (seed0 AND per-seed)
    sheld_mcnemar = {}
    for base in ["M-GBT", "M-TF"]:
        m_ctx = f"{base}_ctx"
        m_no = f"{base}_noctx"
        sheld_mcnemar[base] = {}
        for pcol in ["pred_a05", "pred_a10", "pred_argmax"]:
            w_c = pd.concat(sheld_preds_by_model[m_ctx], ignore_index=True)
            w_n = pd.concat(sheld_preds_by_model[m_no], ignore_index=True)
            per_seed_mc = []
            for seed in SEEDS:
                rc = pd.concat([aggregate_runs_32(gf, pcol) for _, gf in w_c[w_c["seed"] == seed].groupby("fold", sort=False)], ignore_index=True)
                rn = pd.concat([aggregate_runs_32(gf, pcol) for _, gf in w_n[w_n["seed"] == seed].groupby("fold", sort=False)], ignore_index=True)
                kc = rc[rc["truth_label"].isin(["BENIGN", "ATTACK"])].sort_values(["fold", "run_id"]).reset_index(drop=True)
                kn = rn[rn["truth_label"].isin(["BENIGN", "ATTACK"])].sort_values(["fold", "run_id"]).reset_index(drop=True)
                assert list(kc["run_id"]) == list(kn["run_id"])
                mc = exact_mcnemar_p(kc["truth_label"].to_numpy(), kc["run_pred"].to_numpy(), kn["run_pred"].to_numpy())
                mc["seed"] = seed
                per_seed_mc.append(mc)
            sheld_mcnemar[base][pcol] = {
                "seed0": per_seed_mc[0],
                "all_seeds": per_seed_mc,
            }
    all_metrics["sheld_ctx_vs_noctx_mcnemar"] = sheld_mcnemar

    # Always-BENIGN comparator summary across splits
    all_metrics["comparators"] = {"rule_reproduction_ref": rule_rep}

    # 3.7 & 3.8
    fp_res = run_fingerprint_probe(d1_df)
    n5_res = run_recovery_harm_n5(d2_df)
    all_metrics["fingerprint_probe_3_7"] = fp_res
    all_metrics["recovery_harm_n5_3_8"] = n5_res

    (res_dir / "metrics.json").write_text(json.dumps(all_metrics, indent=2), encoding="utf-8")
    pd.DataFrame(table_rows).to_csv(res_dir / "metrics_tables.csv", index=False)
    print(f"[DONE] step4b_train_eval.py finished in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
