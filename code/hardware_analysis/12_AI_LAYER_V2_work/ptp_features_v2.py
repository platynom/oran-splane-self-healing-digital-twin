#!/usr/bin/env python3
"""Time-offset-free, identity-invariant, context-conditioned 6-s PTP window feature extractor (V2).

Fixes Run 11 defects:
  - Excludes ALL features measuring absolute time, run length, capture start offset,
    or unnormalized raw packet counts (removes win_span_s, origin_capture_diff_abs_max_s,
    n_frames, n_sync, n_followup, n_announce, n_delay_req, n_delay_resp,
    ctx_off_allow_gm_count, ctx_unknown_src_count, and per-frame dt_frac / log_orig_diff).
  - Replaces raw counts with rates (Hz) & fractions, replaces epoch origin diff with
    relative consecutive step-delta jitter, and carries causal pre-window Sync PDV &
    allowlisted-GM continuity state forward within a run.
"""
from __future__ import annotations

import collections
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

CORE_FEATURES_V2: List[str] = [
    # Normalized rates (6)
    "total_hz",
    "sync_hz",
    "ann_hz",
    "fup_hz",
    "dreq_hz",
    "dresp_hz",
    # Message mix fractions (5)
    "frac_sync",
    "frac_followup",
    "frac_announce",
    "frac_delay_req",
    "frac_delay_resp",
    # Self-declared cadence ratios (6)
    "min_sync_obs_over_decl_ratio",
    "max_sync_obs_over_decl_ratio",
    "min_ann_obs_over_decl_ratio",
    "max_ann_obs_over_decl_ratio",
    "bad_log_sync_frac",
    "bad_log_ann_frac",
    # Intra-window PDV & relative origin-step jitter (7)
    "sync_iat_median_ms",
    "sync_iat_iqr_ms",
    "sync_iat_p95_ms",
    "sync_iat_cv",
    "ann_iat_median_ms",
    "ann_iat_cv",
    "origin_ts_step_jitter_ms",
    # Causal prior-window active continuity memory (4)
    "prev_active_sync_iat_median_ms",
    "prev_active_sync_iat_iqr_ms",
    "prev_active_sync_iat_p95_ms",
    "prev_active_corr_mean_ns",
    # Sequence & relative origin backwards jumps (rates/fractions, 6)
    "sync_seq_regressions_rate",
    "ann_seq_regressions_rate",
    "fup_seq_regressions_rate",
    "delay_resp_req_seq_regressions_rate",
    "sync_seq_gap_gt1_frac",
    "origin_ts_backwards_jump_rate",
    # Header & G.8275.1 conformance fractions/correction (12)
    "bad_version_frac",
    "bad_control_frac",
    "illegal_msgtype_frac",
    "short_len_frac",
    "bad_domain_frac",
    "bad_mcast_frac",
    "bad_priority1_frac",
    "illegal_cc_frac",
    "steps_ge255_frac",
    "alt_master_frac",
    "mean_correction_ns",
    "max_correction_ns",
    # Timescale & hops (7)
    "leap_asserted_frac",
    "utc_offset_not37_frac",
    "utc_offset_n_unique",
    "utc_valid_wrong_offset_frac",
    "cc_le6_untraceable_frac",
    "max_steps_removed",
    "mean_steps_removed",
    # Within-window identity-invariant multiplicity/entropy (8)
    "n_unique_eth_src",
    "n_unique_src_clk",
    "n_unique_sync_src",
    "n_unique_ann_src",
    "n_unique_gm_id",
    "src_entropy_norm",
    "gm_equals_src_frac",
    "max_eth_per_clk",
]

CONTEXT_FEATURES_V2: List[str] = [
    "ctx_maint_open",
    "ctx_leap_open",
    "ctx_secondary_bc_provisioned",
    "ctx_gm_allow_frac",
    "ctx_off_allow_gm_frac",
    "ctx_src_known_frac",
    "ctx_unknown_src_frac",
    "ctx_n_provisioned_gms_seen",
    "ctx_relay_unknown_frac",
    "ctx_cc_le6_untraceable_non_emul_frac",
    "ctx_prov_gms_seen_causal",
    "ctx_unplanned_gm_switch_causal",
]

FORBIDDEN_IDENTITY_COLS = {
    "eth_src",
    "eth_dst",
    "source_clock_identity",
    "gm_clock_identity",
    "requesting_clock_identity",
}

FORBIDDEN_TIME_OR_LEN_COLS = {
    "win_span_s",
    "origin_capture_diff_abs_max_s",
    "t_start_rel",
    "t_end_rel",
    "capture_ts_ns",
    "origin_ts_ns",
    "n_frames",
    "n_sync",
    "n_followup",
    "n_announce",
    "n_delay_req",
    "n_delay_resp",
}

SEQ_LEN = 64
SEQ_CORE_DIM_V2 = 19
SEQ_CTX_DIM_V2 = 4
SEQ_TOTAL_DIM_V2 = SEQ_CORE_DIM_V2 + SEQ_CTX_DIM_V2  # 23

MIN_LEN = {
    "Announce": 64,
    "Sync": 44,
    "Follow_Up": 44,
    "Delay_Req": 44,
    "Delay_Resp": 54,
    "Pdelay_Req": 54,
    "Pdelay_Resp": 54,
}
LEGAL_MSGTYPE_RAW = {"0", "1", "2", "3", "8", "9", "10", "11", "12", "13"}
TRUE_UTC_OFFSET = 37


def _to_int(x: Any) -> Optional[int]:
    if x in ("", None):
        return None
    if isinstance(x, bool):
        return int(x)
    try:
        if isinstance(x, float) and math.isnan(x):
            return None
        return int(float(x))
    except Exception:
        return None


def _to_float(x: Any) -> Optional[float]:
    if x in ("", None):
        return None
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except Exception:
        return None


def _ctx_sets(ctx: Dict[str, Any]) -> Tuple[set, set, set, set, bool, bool, bool, int]:
    gm_allow = set(ctx.get("gm_allowlist") or [])
    allow_ann = gm_allow | ({ctx["expected_bc_identity"]} if ctx.get("expected_bc_identity") else set())
    known_src = set(gm_allow) | set(ctx.get("expected_client_identities") or [])
    if ctx.get("expected_bc_identity"):
        known_src.add(ctx["expected_bc_identity"])
    sec_bc = ctx.get("expected_bc_identity_secondary")
    if sec_bc:
        known_src.add(sec_bc)
        allow_ann.add(sec_bc)
    emul_gms = set(ctx.get("emulated_gm_identities") or []) & gm_allow
    maint = bool(ctx.get("maintenance_window_open", False))
    leap_open = bool(ctx.get("leap_window_open", False))
    has_sec = bool(sec_bc)
    true_utc = int(ctx.get("true_utc_offset", TRUE_UTC_OFFSET))
    return gm_allow, allow_ann, known_src, emul_gms, maint, leap_open, has_sec, true_utc


class CausalRunTracker:
    """Tracks causal within-run active stats without exposing time, run length, or labels."""

    def __init__(self, gm_allowlist: List[str]):
        self.gm_allow = set(gm_allowlist)
        self.prev_sync_iat_median_ms: float = 0.0
        self.prev_sync_iat_iqr_ms: float = 0.0
        self.prev_sync_iat_p95_ms: float = 0.0
        self.prev_corr_mean_ns: float = 0.0
        self.prov_gms_seen: set[str] = set()
        self.has_prior: bool = False

    def snapshot_prior(self) -> Tuple[float, float, float, float]:
        return (
            self.prev_sync_iat_median_ms,
            self.prev_sync_iat_iqr_ms,
            self.prev_sync_iat_p95_ms,
            self.prev_corr_mean_ns,
        )

    def update(self, ann_rows: List[Dict[str, str]], sync_med: float, sync_iqr: float, sync_p95: float, corr_mean: float, n_sync: int, n_frames: int) -> None:
        for r in ann_rows:
            g = r.get("gm_clock_identity") or ""
            if g in self.gm_allow:
                self.prov_gms_seen.add(g)
        if n_sync >= 4:
            self.prev_sync_iat_median_ms = sync_med
            self.prev_sync_iat_iqr_ms = sync_iqr
            self.prev_sync_iat_p95_ms = sync_p95
            self.has_prior = True
        if n_frames >= 4:
            self.prev_corr_mean_ns = corr_mean


def extract_window_features_v2(
    rows: List[Dict[str, Any]],
    t_start_ns: int,
    t_end_ns: int,
    cap_end_ns: int,
    ctx: Dict[str, Any],
    tracker: Optional[CausalRunTracker] = None,
) -> Tuple[Dict[str, float], np.ndarray, Dict[str, Any]]:
    """Compute (features_dict, seq_array[SEQ_LEN, SEQ_TOTAL_DIM_V2], id_meta_dict) for one 6s window."""
    gm_allow, allow_ann, known_src, emul_gms, maint, leap_open, has_sec, true_utc = _ctx_sets(ctx)

    n = len(rows)
    eff_end_ns = min(cap_end_ns, t_end_ns) if cap_end_ns > t_start_ns else t_end_ns
    eff_dur_s = max(0.5, (eff_end_ns - t_start_ns) / 1e9)

    mt_counts = collections.Counter(r.get("message_type", "") for r in rows)
    n_sync = mt_counts.get("Sync", 0)
    n_fup = mt_counts.get("Follow_Up", 0)
    n_ann = mt_counts.get("Announce", 0)
    n_dreq = mt_counts.get("Delay_Req", 0)
    n_dresp = mt_counts.get("Delay_Resp", 0)

    sync_rows = [r for r in rows if r.get("message_type") == "Sync"]
    ann_rows = [r for r in rows if r.get("message_type") == "Announce"]

    def cadence_ratios(sub_rows: List[Dict[str, Any]]) -> Tuple[float, float]:
        per = collections.defaultdict(list)
        for r in sub_rows:
            sid = r.get("source_clock_identity") or ""
            if sid:
                per[sid].append(r)
        ratios = []
        for sid, flist in per.items():
            decls = [d for f in flist if (d := _to_int(f.get("log_message_interval"))) is not None]
            if not decls:
                continue
            med_d = sorted(decls)[len(decls) // 2]
            if med_d < -10 or med_d > 10:
                continue
            decl_hz = 2.0 ** (-med_d)
            obs_hz = len(flist) / eff_dur_s
            if decl_hz > 0:
                ratios.append(obs_hz / decl_hz)
        if not ratios:
            return 0.0, 0.0
        return float(min(ratios)), float(max(ratios))

    min_sync_rat, max_sync_rat = cadence_ratios(sync_rows)
    min_ann_rat, max_ann_rat = cadence_ratios(ann_rows)
    bad_log_sync = sum(1 for r in sync_rows if str(r.get("g87251_log_sync_ok", "")) == "0")
    bad_log_ann = sum(1 for r in ann_rows if str(r.get("g87251_log_announce_ok", "")) == "0")

    def iat_stats(sub_rows: List[Dict[str, Any]]) -> Tuple[float, float, float, float]:
        sts = sorted(t for r in sub_rows if (t := _to_int(r.get("capture_ts_ns"))) is not None)
        if len(sts) < 2:
            return 0.0, 0.0, 0.0, 0.0
        diffs = np.diff(np.asarray(sts, dtype=np.float64)) / 1e6
        med = float(np.median(diffs))
        iqr = float(np.percentile(diffs, 75) - np.percentile(diffs, 25))
        p95 = float(np.percentile(diffs, 95))
        mean = float(np.mean(diffs))
        cv = float(np.std(diffs) / mean) if mean > 1e-9 else 0.0
        return med, iqr, p95, cv

    s_med, s_iqr, s_p95, s_cv = iat_stats(sync_rows)
    a_med, _, _, a_cv = iat_stats(ann_rows)

    # Sequence regressions & relative origin timestamp consistency
    seq_by_owner = collections.defaultdict(list)
    for r in rows:
        seq = _to_int(r.get("sequence_id"))
        if seq is None:
            continue
        mt = r.get("message_type", "")
        if mt == "Delay_Resp":
            owner = r.get("requesting_clock_identity") or ""
            port = str(r.get("requesting_port_number") or "")
        else:
            owner = r.get("source_clock_identity") or ""
            port = str(r.get("source_port_number") or "")
        seq_by_owner[(mt, owner, port)].append(seq)

    sync_seq_reg = ann_seq_reg = fup_seq_reg = dresp_seq_reg = 0
    sync_gaps_gt1 = sync_gap_den = 0
    for (mt, owner, port), seqs in seq_by_owner.items():
        regs = sum(1 for a, b in zip(seqs, seqs[1:]) if b < a and (a - b) < 30000)
        if mt == "Sync":
            sync_seq_reg += regs
            for a, b in zip(seqs, seqs[1:]):
                sync_gap_den += 1
                if ((b - a) % 65536) != 1:
                    sync_gaps_gt1 += 1
        elif mt == "Announce":
            ann_seq_reg += regs
        elif mt == "Follow_Up":
            fup_seq_reg += regs
        elif mt == "Delay_Resp":
            dresp_seq_reg += regs

    # Relative consecutive origin-vs-capture step error (independent of epoch or start offset)
    max_step_jitter_ms = 0.0
    orig_back_jumps = 0
    prev_pair: Dict[Tuple[str, str], Tuple[int, int]] = {}
    for r in rows:
        ots = _to_int(r.get("origin_ts_ns"))
        cts = _to_int(r.get("capture_ts_ns"))
        mt = r.get("message_type", "")
        if ots is not None and cts is not None and mt in ("Sync", "Follow_Up", "Announce"):
            k = (r.get("source_clock_identity") or "", mt)
            if k in prev_pair:
                p_ots, p_cts = prev_pair[k]
                if ots < p_ots:
                    orig_back_jumps += 1
                step_err_ms = min(abs((ots - p_ots) - (cts - p_cts)) / 1e6, 1e9)
                if step_err_ms > max_step_jitter_ms:
                    max_step_jitter_ms = step_err_ms
            prev_pair[k] = (ots, cts)

    # Header & G.8275.1 conformance
    bad_ver = bad_ctrl = bad_mt = short_len = bad_dom = bad_mcast = 0
    corr_abs = []
    for r in rows:
        v = _to_int(r.get("version_ptp"))
        if v is not None and v != 2:
            bad_ver += 1
        cf = _to_int(r.get("control_field"))
        if cf is not None and cf > 5:
            bad_ctrl += 1
        mtr = str(r.get("message_type_raw", ""))
        if mtr not in ("", "None") and mtr not in LEGAL_MSGTYPE_RAW:
            bad_mt += 1
        ml = _to_int(r.get("message_length"))
        mt = r.get("message_type", "")
        if ml is not None and mt in MIN_LEN and ml < MIN_LEN[mt]:
            short_len += 1
        dom = _to_int(r.get("domain_number"))
        if dom is not None and not (24 <= dom <= 43):
            bad_dom += 1
        if str(r.get("g87251_mcast_ok", "")) == "0":
            bad_mcast += 1
        cn = _to_float(r.get("correction_ns"))
        if cn is not None:
            corr_abs.append(abs(cn))

    corr_mean = float(np.mean(corr_abs)) if corr_abs else 0.0
    corr_max = float(np.max(corr_abs)) if corr_abs else 0.0

    bad_p1 = ill_cc = steps_255 = alt_m = 0
    leap_cnt = utc_not37 = utc_valid_bad = cc_untrace = gm_eq_src = 0
    utc_vals = set()
    steps_vals = []
    for r in ann_rows:
        p1 = _to_int(r.get("gm_priority1"))
        if p1 is not None and p1 != 128:
            bad_p1 += 1
        cc = _to_int(r.get("gm_clock_class"))
        if cc is not None and cc < 6:
            ill_cc += 1
        sr = _to_int(r.get("steps_removed"))
        if sr is not None:
            steps_vals.append(sr)
            if sr >= 255:
                steps_255 += 1
        if str(r.get("flag_alternateMaster", "")) == "1":
            alt_m += 1
        if str(r.get("flag_leap61", "")) == "1" or str(r.get("flag_leap59", "")) == "1":
            leap_cnt += 1
        uo = _to_int(r.get("current_utc_offset"))
        if uo is not None:
            utc_vals.add(uo)
            if uo != true_utc:
                utc_not37 += 1
                if str(r.get("flag_currentUtcOffsetValid", "")) == "1":
                    utc_valid_bad += 1
        if cc is not None and cc <= 6 and (
            str(r.get("flag_timeTraceable", "")) == "0"
            or str(r.get("flag_currentUtcOffsetValid", "")) == "0"
        ):
            cc_untrace += 1
        if str(r.get("gm_identity_equals_source", "")) == "1":
            gm_eq_src += 1

    # Multiplicity & identity-invariant relational metrics
    eth_srcs = {r.get("eth_src") for r in rows if r.get("eth_src")}
    src_clks = [r.get("source_clock_identity") for r in rows if r.get("source_clock_identity")]
    src_clk_set = set(src_clks)
    sync_src_set = {r.get("source_clock_identity") for r in sync_rows if r.get("source_clock_identity")}
    ann_src_set = {r.get("source_clock_identity") for r in ann_rows if r.get("source_clock_identity")}
    gm_id_set = {r.get("gm_clock_identity") for r in ann_rows if r.get("gm_clock_identity")}

    clk_cnts = collections.Counter(src_clks)
    if len(clk_cnts) > 1 and src_clks:
        tot_c = len(src_clks)
        probs = [c / tot_c for c in clk_cnts.values()]
        ent = -sum(p * math.log(p) for p in probs if p > 0)
        ent_norm = ent / math.log(len(clk_cnts))
    else:
        ent_norm = 0.0

    eth_per_clk = collections.defaultdict(set)
    for r in rows:
        sc = r.get("source_clock_identity")
        es = r.get("eth_src")
        if sc and es:
            eth_per_clk[sc].add(es)
    max_eth_per_clk = max((len(v) for v in eth_per_clk.values()), default=0)

    # Causal state snapshot BEFORE updating for future windows, PLUS update prov_gms_seen causally through current window
    if tracker is not None:
        if tracker.has_prior:
            prev_s_med, prev_s_iqr, prev_s_p95, prev_c_mean = tracker.snapshot_prior()
        else:
            prev_s_med, prev_s_iqr, prev_s_p95, prev_c_mean = s_med, s_iqr, s_p95, corr_mean
        tracker.update(ann_rows, s_med, s_iqr, s_p95, corr_mean, n_sync, n)
        prov_gms_causal = len(tracker.prov_gms_seen)
    else:
        prev_s_med = prev_s_iqr = prev_s_p95 = prev_c_mean = 0.0
        prov_gms_causal = len({g for g in (r.get("gm_clock_identity") or "" for r in ann_rows) if g in gm_allow})

    # Context relational features (all normalized fractions/booleans)
    ann_gms = [r.get("gm_clock_identity") or "" for r in ann_rows if r.get("gm_clock_identity")]
    gm_allow_cnt = sum(1 for g in ann_gms if g in allow_ann)
    off_allow_gm_cnt = sum(1 for g in ann_gms if g not in allow_ann)
    src_known_cnt = sum(1 for s in src_clks if s in known_src)
    unknown_src_cnt = sum(1 for s in src_clks if s not in known_src)
    prov_gms_seen = len({g for g in ann_gms if g in gm_allow})

    relay_unk_cnt = 0
    cc_untrace_non_emul_cnt = 0
    for r in ann_rows:
        sid = r.get("source_clock_identity") or ""
        gmid = r.get("gm_clock_identity") or ""
        sr = _to_int(r.get("steps_removed")) or 0
        if sid and sid not in known_src and str(r.get("gm_identity_equals_source", "")) == "0" and sr > 0:
            relay_unk_cnt += 1
        cc = _to_int(r.get("gm_clock_class"))
        if (
            cc is not None
            and cc <= 6
            and (
                str(r.get("flag_timeTraceable", "")) == "0"
                or str(r.get("flag_currentUtcOffsetValid", "")) == "0"
            )
            and gmid not in emul_gms
        ):
            cc_untrace_non_emul_cnt += 1

    unplanned_switch_causal = 1.0 if (prov_gms_causal > 1 and not maint) else 0.0

    feats: Dict[str, float] = {
        "total_hz": float(n / eff_dur_s) if n > 0 else 0.0,
        "sync_hz": float(n_sync / eff_dur_s) if n_sync > 0 else 0.0,
        "ann_hz": float(n_ann / eff_dur_s) if n_ann > 0 else 0.0,
        "fup_hz": float(n_fup / eff_dur_s) if n_fup > 0 else 0.0,
        "dreq_hz": float(n_dreq / eff_dur_s) if n_dreq > 0 else 0.0,
        "dresp_hz": float(n_dresp / eff_dur_s) if n_dresp > 0 else 0.0,
        "frac_sync": n_sync / n if n > 0 else 0.0,
        "frac_followup": n_fup / n if n > 0 else 0.0,
        "frac_announce": n_ann / n if n > 0 else 0.0,
        "frac_delay_req": n_dreq / n if n > 0 else 0.0,
        "frac_delay_resp": n_dresp / n if n > 0 else 0.0,
        "min_sync_obs_over_decl_ratio": min_sync_rat,
        "max_sync_obs_over_decl_ratio": max_sync_rat,
        "min_ann_obs_over_decl_ratio": min_ann_rat,
        "max_ann_obs_over_decl_ratio": max_ann_rat,
        "bad_log_sync_frac": bad_log_sync / n_sync if n_sync > 0 else 0.0,
        "bad_log_ann_frac": bad_log_ann / n_ann if n_ann > 0 else 0.0,
        "sync_iat_median_ms": s_med,
        "sync_iat_iqr_ms": s_iqr,
        "sync_iat_p95_ms": s_p95,
        "sync_iat_cv": s_cv,
        "ann_iat_median_ms": a_med,
        "ann_iat_cv": a_cv,
        "origin_ts_step_jitter_ms": float(max_step_jitter_ms),
        "prev_active_sync_iat_median_ms": float(prev_s_med),
        "prev_active_sync_iat_iqr_ms": float(prev_s_iqr),
        "prev_active_sync_iat_p95_ms": float(prev_s_p95),
        "prev_active_corr_mean_ns": float(prev_c_mean),
        "sync_seq_regressions_rate": float(sync_seq_reg / eff_dur_s),
        "ann_seq_regressions_rate": float(ann_seq_reg / eff_dur_s),
        "fup_seq_regressions_rate": float(fup_seq_reg / eff_dur_s),
        "delay_resp_req_seq_regressions_rate": float(dresp_seq_reg / eff_dur_s),
        "sync_seq_gap_gt1_frac": sync_gaps_gt1 / sync_gap_den if sync_gap_den > 0 else 0.0,
        "origin_ts_backwards_jump_rate": float(orig_back_jumps / eff_dur_s),
        "bad_version_frac": bad_ver / n if n > 0 else 0.0,
        "bad_control_frac": bad_ctrl / n if n > 0 else 0.0,
        "illegal_msgtype_frac": bad_mt / n if n > 0 else 0.0,
        "short_len_frac": short_len / n if n > 0 else 0.0,
        "bad_domain_frac": bad_dom / n if n > 0 else 0.0,
        "bad_mcast_frac": bad_mcast / n if n > 0 else 0.0,
        "bad_priority1_frac": bad_p1 / n_ann if n_ann > 0 else 0.0,
        "illegal_cc_frac": ill_cc / n_ann if n_ann > 0 else 0.0,
        "steps_ge255_frac": steps_255 / n_ann if n_ann > 0 else 0.0,
        "alt_master_frac": alt_m / n_ann if n_ann > 0 else 0.0,
        "mean_correction_ns": corr_mean,
        "max_correction_ns": corr_max,
        "leap_asserted_frac": leap_cnt / n_ann if n_ann > 0 else 0.0,
        "utc_offset_not37_frac": utc_not37 / n_ann if n_ann > 0 else 0.0,
        "utc_offset_n_unique": float(len(utc_vals)),
        "utc_valid_wrong_offset_frac": utc_valid_bad / n_ann if n_ann > 0 else 0.0,
        "cc_le6_untraceable_frac": cc_untrace / n_ann if n_ann > 0 else 0.0,
        "max_steps_removed": float(max(steps_vals)) if steps_vals else 0.0,
        "mean_steps_removed": float(np.mean(steps_vals)) if steps_vals else 0.0,
        "n_unique_eth_src": float(len(eth_srcs)),
        "n_unique_src_clk": float(len(src_clk_set)),
        "n_unique_sync_src": float(len(sync_src_set)),
        "n_unique_ann_src": float(len(ann_src_set)),
        "n_unique_gm_id": float(len(gm_id_set)),
        "src_entropy_norm": float(ent_norm),
        "gm_equals_src_frac": gm_eq_src / n_ann if n_ann > 0 else 0.0,
        "max_eth_per_clk": float(max_eth_per_clk),
        # Context features (12)
        "ctx_maint_open": 1.0 if maint else 0.0,
        "ctx_leap_open": 1.0 if leap_open else 0.0,
        "ctx_secondary_bc_provisioned": 1.0 if has_sec else 0.0,
        "ctx_gm_allow_frac": gm_allow_cnt / len(ann_gms) if ann_gms else 0.0,
        "ctx_off_allow_gm_frac": off_allow_gm_cnt / len(ann_gms) if ann_gms else 0.0,
        "ctx_src_known_frac": src_known_cnt / len(src_clks) if src_clks else 0.0,
        "ctx_unknown_src_frac": unknown_src_cnt / len(src_clks) if src_clks else 0.0,
        "ctx_n_provisioned_gms_seen": float(prov_gms_seen),
        "ctx_relay_unknown_frac": relay_unk_cnt / n_ann if n_ann > 0 else 0.0,
        "ctx_cc_le6_untraceable_non_emul_frac": cc_untrace_non_emul_cnt / n_ann if n_ann > 0 else 0.0,
        "ctx_prov_gms_seen_causal": float(prov_gms_causal),
        "ctx_unplanned_gm_switch_causal": float(unplanned_switch_causal),
    }

    # Build L=64 time-offset-free sequence tensor for M-TF (23 dims = 19 core + 4 context)
    seq_arr = np.zeros((SEQ_LEN, SEQ_TOTAL_DIM_V2), dtype=np.float32)
    if n > 0:
        chosen_idx = list(range(n)) if n <= SEQ_LEN else np.linspace(0, n - 1, SEQ_LEN, dtype=int).tolist()

        last_seq_full: Dict[Tuple[str, str, str], int] = {}
        reg_flags = [0.0] * n
        for idx_r, r in enumerate(rows):
            seq = _to_int(r.get("sequence_id"))
            if seq is None:
                continue
            mt = r.get("message_type", "")
            if mt == "Delay_Resp":
                k = (mt, r.get("requesting_clock_identity") or "", str(r.get("requesting_port_number") or ""))
            else:
                k = (mt, r.get("source_clock_identity") or "", str(r.get("source_port_number") or ""))
            if k in last_seq_full:
                a = last_seq_full[k]
                if seq < a and (a - seq) < 30000:
                    reg_flags[idx_r] = 1.0
            last_seq_full[k] = seq

        prev_t = None
        prev_frame_ots: Dict[Tuple[str, str], Tuple[int, int]] = {}
        for pos, ridx in enumerate(chosen_idx):
            r = rows[ridx]
            cts = _to_int(r.get("capture_ts_ns"))
            dt_ms = math.log1p(max(0.0, (cts - prev_t) / 1e6)) if (cts is not None and prev_t is not None) else 0.0
            if cts is not None:
                prev_t = cts

            mt = r.get("message_type", "")
            ots = _to_int(r.get("origin_ts_ns"))
            step_jit = 0.0
            if ots is not None and cts is not None and mt in ("Sync", "Follow_Up", "Announce"):
                fk = (r.get("source_clock_identity") or "", mt)
                if fk in prev_frame_ots:
                    po, pc = prev_frame_ots[fk]
                    step_jit = math.log1p(min(abs((ots - po) - (cts - pc)) / 1e6, 1e9))
                prev_frame_ots[fk] = (ots, cts)

            v_ok = 1.0 if _to_int(r.get("version_ptp")) in (None, 2) else 0.0
            c_val = _to_int(r.get("control_field"))
            c_ok = 1.0 if (c_val is None or c_val <= 5) else 0.0
            mtr = str(r.get("message_type_raw", ""))
            mt_ok = 1.0 if (mtr in ("", "None") or mtr in LEGAL_MSGTYPE_RAW) else 0.0
            ml = _to_int(r.get("message_length"))
            len_ok = 1.0 if (ml is None or mt not in MIN_LEN or ml >= MIN_LEN[mt]) else 0.0
            dom = _to_int(r.get("domain_number"))
            dom_ok = 1.0 if (dom is None or 24 <= dom <= 43) else 0.0
            mcast_ok = 1.0 if str(r.get("g87251_mcast_ok", "")) != "0" else 0.0

            is_ann = 1.0 if mt == "Announce" else 0.0
            cc = _to_int(r.get("gm_clock_class"))
            cc_norm = float(cc) / 255.0 if cc is not None else 0.0
            sr = _to_int(r.get("steps_removed"))
            sr_norm = min(float(sr), 255.0) / 255.0 if sr is not None else 0.0
            uo = _to_int(r.get("current_utc_offset"))
            uo_bad = 1.0 if (is_ann and uo is not None and uo != true_utc) else 0.0
            leap_f = 1.0 if (is_ann and (str(r.get("flag_leap61", "")) == "1" or str(r.get("flag_leap59", "")) == "1")) else 0.0
            cc_untr = 1.0 if (
                is_ann and cc is not None and cc <= 6 and (
                    str(r.get("flag_timeTraceable", "")) == "0"
                    or str(r.get("flag_currentUtcOffsetValid", "")) == "0"
                )
            ) else 0.0

            sid = r.get("source_clock_identity") or ""
            gmid = r.get("gm_clock_identity") or ""
            f_src_known = 1.0 if sid in known_src else 0.0
            f_gm_allow = 1.0 if (not is_ann or gmid in allow_ann) else 0.0
            f_maint = 1.0 if maint else 0.0
            f_unpl_causal = unplanned_switch_causal

            seq_arr[pos, :] = np.asarray([
                dt_ms,
                step_jit,
                1.0 if mt == "Sync" else 0.0,
                1.0 if mt == "Follow_Up" else 0.0,
                is_ann,
                1.0 if mt == "Delay_Req" else 0.0,
                1.0 if mt == "Delay_Resp" else 0.0,
                reg_flags[ridx],
                v_ok,
                c_ok,
                mt_ok,
                len_ok,
                dom_ok,
                mcast_ok,
                cc_norm,
                sr_norm,
                uo_bad,
                leap_f,
                cc_untr,
                # 4 context flags at 19..22
                f_src_known,
                f_gm_allow,
                f_maint,
                f_unpl_causal,
            ], dtype=np.float32)

    src_counts = collections.Counter(r.get("source_clock_identity") or "" for r in rows if r.get("source_clock_identity"))
    gm_counts = collections.Counter(r.get("gm_clock_identity") or "" for r in ann_rows if r.get("gm_clock_identity"))
    eth_counts = collections.Counter(r.get("eth_src") or "" for r in rows if r.get("eth_src"))
    id_meta = {
        "src_clk_counts": dict(src_counts),
        "gm_clk_counts": dict(gm_counts),
        "eth_src_counts": dict(eth_counts),
    }

    return feats, seq_arr, id_meta
