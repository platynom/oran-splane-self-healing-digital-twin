import numpy as np, pandas as pd, json
from sklearn.neighbors import NearestNeighbors

from typing import *

from ptp_features_v2 import *

ALPHAS=[0.05,0.10]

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

