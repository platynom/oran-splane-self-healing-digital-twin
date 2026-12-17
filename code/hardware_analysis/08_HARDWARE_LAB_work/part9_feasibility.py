#!/usr/bin/env python3
"""
part9_feasibility.py - Compute exact digital-twin distribution parameters from
baseline logs and export ai_and_twin_feasibility.json.
"""
import json
import os
import re
import statistics as st

OUT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin\08_HARDWARE_LAB_2026-11-16"
RESULTS = os.path.join(OUT, "results")
SLV_BASE = os.path.join(OUT, "raw", "slave", "oran_lab", "logs_baseline")


def main():
    nf = json.load(open(os.path.join(RESULTS, "noise_floor.json"), encoding="utf-8"))
    tri = json.load(open(os.path.join(RESULTS, "triangulation_610ppm.json"), encoding="utf-8"))
    dips = json.load(open(os.path.join(RESULTS, "path_delay_dips.json"), encoding="utf-8"))

    # Compute exact std devs and bimodal path-delay state parameters from ptp4l_slave.log and slave pmc
    ptp_rows = []
    for line in open(os.path.join(SLV_BASE, "ptp4l_slave.log"), encoding="utf-8", errors="replace"):
        m = re.search(
            r"ptp4l\[([\d.]+)\]: rms\s+(\d+)\s+max\s+(\d+)\s+freq\s+([+-]?\d+)\s+\+/-\s+(\d+)\s+delay\s+([+-]?\d+)",
            line,
        )
        if m:
            ptp_rows.append((float(m.group(1)), int(m.group(2)), int(m.group(4)), int(m.group(6))))

    slv_pmc = open(os.path.join(SLV_BASE, "pmc_glab-System-Product-Name.log"), encoding="utf-8", errors="replace").read()
    offsets = [float(m.group(1)) for m in re.finditer(r"offsetFromMaster\s+([+-]?\d+(?:\.\d+)?)", slv_pmc)]
    mpds = [float(m.group(1)) for m in re.finditer(r"meanPathDelay\s+([+-]?\d+(?:\.\d+)?)", slv_pmc)]

    # Steady-state rms (excluding initial lock-in sample > 1 ms)
    steady_rms = [r[1] for r in ptp_rows if r[1] < 1_000_000]
    delays = [r[3] for r in ptp_rows]
    freqs = [r[2] for r in ptp_rows]

    upper_delays = [d for d in delays if d >= 101863]
    lower_delays = [d for d in delays if d < 101863]

    total_dip_dur_s = sum(d["plateau_duration_s"] for d in dips)
    total_span_s = ptp_rows[-1][0] - ptp_rows[0][0]

    data = {
        "evidence_label": "MEASURED-HW",
        "training_readiness": {
            "can_train_or_evaluate_classifier_now": False,
            "reason": "Session 1 baseline contains healthy/benign traffic only (0 attack labels). Session 2 labelled attack/benign runs are required before ML training or evaluation.",
            "ml_comparison_ref": "ML_VS_RULE_COMPARISON.md: previous software ML arm saw only 6 of 28 features and scored 24/56 (not distinguishable from always-BENIGN 20/56, McNemar p=0.21875).",
        },
        "feature_groups": [
            {
                "group": "Timing (servo / offset / path delay)",
                "ml_features": ["offset_mean", "offset_std", "offset_abs_max", "path_delay_mean", "pdv_std"],
                "available": "yes",
                "source_files": ["slave/pmc_*.log (CURRENT_DATA_SET ~1 Hz)", "slave/ptp4l_slave.log (1 Hz summary)", "capture/ptp_*.pcap (packet inter-arrival jitter)"],
                "notes": "Complete time series available; unlike software testbed, slave clock is steered (free_running 0).",
            },
            {
                "group": "Protocol regularity",
                "ml_features": ["seq_regressions", "msg_irregularity"],
                "available": "yes",
                "source_files": ["capture/ptp_*.pcap via ptp_deep_extract.py (sequence_id, capture_ts_ns, requesting_clock_identity)"],
                "notes": "Previously missing/NaN in software ML comparison; fully derivable from passive wire PCAPs.",
            },
            {
                "group": "Message rate",
                "ml_features": ["msg_rate_mean", "msg_rate_std"],
                "available": "yes",
                "source_files": ["capture/ptp_*.pcap via ptp_deep_extract.py (capture_ts_ns, message_type, log_message_interval)"],
                "notes": "Previously excluded in software ML comparison; fully observable at wire cadence (16/s Sync/Delay_Req, 8/s Announce).",
            },
            {
                "group": "BMCA / grandmaster",
                "ml_features": ["gm_identity_changes", "gm_identity_churn", "clock_class_changes", "clock_class_improve_jump", "priority1_changes", "steps_removed_changes", "steps_removed_min"],
                "available": "yes",
                "source_files": ["capture/ptp_*.pcap (Announce fields)", "slave/pmc_*.log (PARENT_DATA_SET ~1 Hz)"],
                "notes": "Both wire Announce fields and slave selected parent/GM state are logged continuously (pmc -d 24 fixed).",
            },
            {
                "group": "Time source (GNSS / SyncE / external)",
                "ml_features": ["synce_ql_max", "gnss_loss_rate", "gnss_status_changes", "antenna_fault_rate", "satellites_drop_max", "satellites_mean"],
                "available": "no",
                "source_files": ["None (partial PTP metadata only in gm/pmc TIME_PROPERTIES_DATA_SET and pcap time_source=0xA0)"],
                "notes": "NOT MEASURED: lab has no GNSS receiver, antenna, or SyncE PHY; cannot produce GNSS/SyncE telemetry.",
            },
            {
                "group": "Oscillator / holdover / state consistency",
                "ml_features": ["holdover_rate", "holdover_entry_count", "drift_vs_declared_state_residual", "holdover_spec_violation_rate", "status_behaviour_disagreement", "offset_step_vs_drift_ratio"],
                "available": "partial",
                "source_files": ["slave/ptp4l_slave.log (freq_ppb)", "slave/pmc_*.log (PORT_DATA_SET portState, CURRENT_DATA_SET)", "host_*.log (temp, cpu_mhz)"],
                "notes": "holdover_rate, holdover_entry_count, and offset_step_vs_drift_ratio are derivable from pmc portState + offset + freq; drift_vs_declared_state_residual and holdover_spec_violation_rate are partial because no GNSS/OCXO ground-truth oscillator spec exists.",
            },
        ],
        "digital_twin_parameters": {
            "slave_rms_steady_ns": {
                "n": len(steady_rms),
                "median": round(st.median(steady_rms), 1),
                "mean": round(st.mean(steady_rms), 2),
                "std": round(st.stdev(steady_rms), 2),
                "p5": nf["full_baseline_log_all_samples"]["slave_rms_ns"]["p5"],
                "p95": nf["full_baseline_log_all_samples"]["slave_rms_ns"]["p95_linear"],
                "p99": nf["full_baseline_log_all_samples"]["slave_rms_ns"]["p99"],
                "initial_lockin_max_ns": max(r[1] for r in ptp_rows),
            },
            "slave_offset_pmc_ns": {
                "n": len(offsets),
                "signed_mean": round(st.mean(offsets), 2),
                "signed_std": round(st.stdev(offsets), 2),
                "abs_median": nf["full_baseline_log_all_samples"]["slave_abs_offset_pmc_ns"]["median"],
                "abs_p95": nf["full_baseline_log_all_samples"]["slave_abs_offset_pmc_ns"]["p95_linear"],
                "abs_p99": nf["full_baseline_log_all_samples"]["slave_abs_offset_pmc_ns"]["p99"],
                "abs_max": nf["full_baseline_log_all_samples"]["slave_abs_offset_pmc_ns"]["max"],
            },
            "path_delay_ptp4l_ns": {
                "n": len(delays),
                "bimodal_split_threshold_ns": 101863,
                "overall_median": round(st.median(delays), 1),
                "overall_mean": round(st.mean(delays), 2),
                "overall_std": round(st.stdev(delays), 2),
                "upper_state_n": len(upper_delays),
                "upper_state_fraction": round(len(upper_delays) / len(delays), 4),
                "upper_state_median": round(st.median(upper_delays), 1),
                "upper_state_std": round(st.stdev(upper_delays), 2),
                "lower_state_n": len(lower_delays),
                "lower_state_fraction": round(len(lower_delays) / len(delays), 4),
                "lower_state_median": round(st.median(lower_delays), 1),
                "lower_state_std": round(st.stdev(lower_delays), 2),
                "n_dip_episodes": len(dips),
                "dip_duration_range_s": [min(d["plateau_duration_s"] for d in dips), max(d["plateau_duration_s"] for d in dips)],
                "total_dip_duration_s": round(total_dip_dur_s, 1),
                "total_span_s": round(total_span_s, 1),
            },
            "path_delay_pmc_ns": {
                "n": len(mpds),
                "median": nf["full_baseline_log_all_samples"]["pmc_mean_path_delay_ns"]["median"],
                "mean": round(st.mean(mpds), 2),
                "std": round(st.stdev(mpds), 2),
                "p5": nf["full_baseline_log_all_samples"]["pmc_mean_path_delay_ns"]["p5"],
                "p95": nf["full_baseline_log_all_samples"]["pmc_mean_path_delay_ns"]["p95_linear"],
            },
            "servo_frequency_ppb": {
                "n": len(freqs),
                "median": nf["full_baseline_log_all_samples"]["servo_freq_ppb"]["median"],
                "mean": round(st.mean(freqs), 2),
                "std": round(st.stdev(freqs), 2),
                "min": min(freqs),
                "max": max(freqs),
                "gm_vs_nuc_ppm": tri["part6_4a_followup_vs_matching_sync_all"]["slope_ppm"],
            },
        },
    }

    with open(os.path.join(RESULTS, "ai_and_twin_feasibility.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print("Saved results/ai_and_twin_feasibility.json")


if __name__ == "__main__":
    main()
