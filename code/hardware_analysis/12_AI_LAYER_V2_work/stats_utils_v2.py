#!/usr/bin/env python3
"""Statistical utilities for AI Layer v2: Wilson 95% CI, exact McNemar test, 2000-resample run bootstrap."""
from __future__ import annotations

from typing import Dict, Tuple
import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import average_precision_score, roc_auc_score
from statsmodels.stats.proportion import proportion_confint


def wilson_ci(k: int, n: int, alpha: float = 0.05) -> Tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    lo, hi = proportion_confint(int(k), int(n), alpha=alpha, method="wilson")
    return (round(float(lo), 6), round(float(hi), 6))


def wilson_dict(k: int, n: int, alpha: float = 0.05) -> Dict[str, object]:
    rate = round(float(k) / float(n), 6) if n > 0 else 0.0
    lo, hi = wilson_ci(k, n, alpha=alpha)
    return {"k": int(k), "n": int(n), "rate": rate, "ci95": [lo, hi]}


def exact_mcnemar_p(y_true: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> Dict[str, float]:
    """Two-sided exact McNemar test comparing exact correctness of A vs B."""
    ca = (pred_a == y_true)
    cb = (pred_b == y_true)
    b = int(np.sum(ca & (~cb)))  # A right, B wrong
    c = int(np.sum((~ca) & cb))  # A wrong, B right
    n_disc = b + c
    if n_disc == 0:
        p = 1.0
    else:
        p = float(binomtest(min(b, c), n=n_disc, p=0.5, alternative="two-sided").pvalue)
    return {
        "n_a_only_correct": b,
        "n_b_only_correct": c,
        "n_discordant": n_disc,
        "p_value": round(p, 8),
    }


def run_level_bootstrap(
    y_true: np.ndarray,
    y_score: np.ndarray,
    y_pred: np.ndarray,
    n_boot: int = 2000,
    seed: int = 0,
) -> Dict[str, Tuple[float, float]]:
    """Stratified 2,000-resample run-level bootstrap for balanced accuracy and ROC/PR AUC."""
    rng = np.random.default_rng(seed)
    idx0 = np.where(y_true == 0)[0]
    idx1 = np.where(y_true == 1)[0]
    if len(idx0) == 0 or len(idx1) == 0:
        return {}
    bals, aucs, praucs = [], [], []
    for _ in range(n_boot):
        s0 = rng.choice(idx0, size=len(idx0), replace=True)
        s1 = rng.choice(idx1, size=len(idx1), replace=True)
        idx = np.concatenate([s0, s1])
        yt = y_true[idx]
        yp = y_pred[idx]
        ys = y_score[idx]
        tnr = float(np.mean(yp[: len(idx0)] == 0))
        tpr = float(np.mean(yp[len(idx0) :] == 1))
        bals.append(0.5 * (tnr + tpr))
        try:
            aucs.append(float(roc_auc_score(yt, ys)))
            praucs.append(float(average_precision_score(yt, ys)))
        except Exception:
            pass
    out = {
        "balanced_acc_ci": [round(float(np.percentile(bals, 2.5)), 6), round(float(np.percentile(bals, 97.5)), 6)],
    }
    if aucs:
        out["roc_auc_ci"] = [round(float(np.percentile(aucs, 2.5)), 6), round(float(np.percentile(aucs, 97.5)), 6)]
    if praucs:
        out["pr_auc_ci"] = [round(float(np.percentile(praucs, 2.5)), 6), round(float(np.percentile(praucs, 97.5)), 6)]
    return out
