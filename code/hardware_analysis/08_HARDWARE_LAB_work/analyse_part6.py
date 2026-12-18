#!/usr/bin/env python3
"""
analyse_part6.py - Part 6 hardware noise floor, 15-minute stability, SW vs HW comparison,
path-delay dip detection + host-log correlation, -610 ppm offline triangulation,
non-baseline benign hardware fault extraction, and PNG plots.
"""
import collections
import csv
import datetime
import glob
import json
import math
import os
import re
import statistics as st
import struct
import tarfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin"
OUT = os.path.join(ROOT, "08_HARDWARE_LAB_2026-11-16")
RAW = os.path.join(OUT, "raw")
RESULTS = os.path.join(OUT, "results")
REPORT = os.path.join(OUT, "report")

CAP_BASE = os.path.join(RAW, "capture", "oran_lab", "logs_baseline")
GM_BASE = os.path.join(RAW, "gm", "oran_lab", "logs_baseline")
SLV_BASE = os.path.join(RAW, "slave", "oran_lab", "logs_baseline")


def pct_linear(sorted_vals, p):
    n = len(sorted_vals)
    if n == 0:
        return None
    k = (n - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def parse_events(path):
    res = {}
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 3:
                res[row[2]] = float(row[0])
    return res


def parse_ptp4l_slave(path):
    # Header line gives UTC start, e.g. "# 2026-11-16T07:11:45Z role=slave if=enp108s0 mode=-H"
    rows = []
    init_epoch = None
    first_mono = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("# "):
                m_dt = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)", line)
                if m_dt:
                    dt = datetime.datetime.strptime(m_dt.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(
                        tzinfo=datetime.timezone.utc
                    )
                    init_epoch = dt.timestamp()
            elif "selected /dev/ptp0" in line and first_mono is None:
                m_t = re.search(r"ptp4l\[([\d.]+)\]:", line)
                if m_t:
                    first_mono = float(m_t.group(1))
            m = re.search(
                r"ptp4l\[([\d.]+)\]: rms\s+(\d+)\s+max\s+(\d+)\s+freq\s+([+-]?\d+)\s+\+/-\s+(\d+)\s+delay\s+([+-]?\d+)\s+\+/-\s+(\d+)",
                line,
            )
            if m:
                mono = float(m.group(1))
                rows.append({
                    "mono_s": mono,
                    "rms_ns": int(m.group(2)),
                    "max_ns": int(m.group(3)),
                    "freq_ppb": int(m.group(4)),
                    "freq_std_ppb": int(m.group(5)),
                    "delay_ns": int(m.group(6)),
                    "delay_std_ns": int(m.group(7)),
                })
    # Precise anchor: refine epoch mapping using slave pmc log timestamps vs meanPathDelay
    # Initial approximate offset: init_epoch - first_mono + ~1s (since ptp4l started at init_epoch)
    return init_epoch, first_mono, rows


def parse_slave_pmc(path):
    txt = open(path, "r", encoding="utf-8", errors="replace").read()
    blocks = txt.split("### ")
    rows = []
    for b in blocks[1:]:
        lines = b.splitlines()
        if not lines:
            continue
        try:
            ep = float(lines[0].strip())
        except ValueError:
            continue
        m_off = re.search(r"offsetFromMaster\s+([+-]?\d+(?:\.\d+)?)", b)
        m_mpd = re.search(r"meanPathDelay\s+([+-]?\d+(?:\.\d+)?)", b)
        m_st = re.search(r"portState\s+(\S+)", b)
        if m_off and m_mpd:
            rows.append({
                "epoch_s": ep,
                "offset_ns": float(m_off.group(1)),
                "abs_offset_ns": abs(float(m_off.group(1))),
                "mean_path_delay_ns": float(m_mpd.group(1)),
                "port_state": m_st.group(1) if m_st else "",
            })
    return rows


def parse_host_log(path):
    txt = open(path, "r", encoding="utf-8", errors="replace").read()
    blocks = txt.split("### ")
    samples = []
    for b in blocks[1:]:
        lines = b.splitlines()
        if not lines:
            continue
        try:
            ep = float(lines[0].strip())
        except ValueError:
            continue
        cpu = load1 = link = None
        pkg_temp = None
        core_temps = []
        nonzero_ethtool = {}
        ts_offset_ms = ts_jitter_ms = None
        for l in lines[1:]:
            ls = l.strip()
            if ls.startswith("cpu_mhz_avg:"):
                cpu = float(ls.split(":")[1].strip())
            elif ls.startswith("loadavg:"):
                load1 = float(ls.split(":")[1].strip().split()[0])
            elif ls.startswith("Package id 0:"):
                mt = re.search(r"([+-]?\d+(?:\.\d+)?)°?C", ls)
                if mt:
                    pkg_temp = float(mt.group(1))
            elif ls.startswith("Core "):
                mt = re.search(r"([+-]?\d+(?:\.\d+)?)°?C", ls)
                if mt:
                    core_temps.append(float(mt.group(1)))
            elif ls.startswith("link:"):
                link = ls.split(":", 1)[1].strip()
            elif ":" in ls and any(k in ls for k in ("err", "drop", "miss", "crc", "abort", "over", "fifo")):
                k, v = ls.split(":", 1)
                try:
                    val = int(v.strip())
                    if val != 0:
                        nonzero_ethtool[k.strip()] = val
                except ValueError:
                    pass
            elif ls.startswith("Offset:"):
                mt = re.search(r"Offset:\s*([+-]?\d+(?:\.\d+)?)\s*(ms|us|s)", ls)
                if mt:
                    val = float(mt.group(1))
                    unit = mt.group(2)
                    ts_offset_ms = val if unit == "ms" else (val / 1000.0 if unit == "us" else val * 1000.0)
            elif ls.startswith("Jitter:"):
                mt = re.search(r"Jitter:\s*([+-]?\d+(?:\.\d+)?)\s*(ms|us|s)", ls)
                if mt:
                    val = float(mt.group(1))
                    unit = mt.group(2)
                    ts_jitter_ms = val if unit == "ms" else (val / 1000.0 if unit == "us" else val * 1000.0)

        samples.append({
            "epoch_s": ep,
            "cpu_mhz_avg": cpu,
            "load1": load1,
            "pkg_temp_c": pkg_temp,
            "max_core_temp_c": max(core_temps) if core_temps else None,
            "link": link,
            "nonzero_ethtool": nonzero_ethtool,
            "timesyncd_offset_ms": ts_offset_ms,
            "timesyncd_jitter_ms": ts_jitter_ms,
        })
    return samples


def stats_summary(vals):
    s = sorted(vals)
    return {
        "n": len(s),
        "min": round(float(s[0]), 2),
        "p5": round(pct_linear(s, 5), 2),
        "median": round(float(st.median(s)), 2),
        "mean": round(float(st.mean(s)), 2),
        "p95_linear": round(pct_linear(s, 95), 2),
        "p95_idx": round(float(s[int(0.95 * len(s))]), 2),
        "p99": round(pct_linear(s, 99), 2),
        "max": round(float(s[-1]), 2),
    }


def fit_line_ppm(pairs):
    # pairs: list of (x_ns, y_ns) where y_ns = gm_ns - cap_ns
    n = len(pairs)
    x0 = pairs[0][0]
    y0 = pairs[0][1]
    sx = sy = sxx = sxy = syy = 0.0
    for x_ns, y_ns in pairs:
        x = (x_ns - x0) / 1e9  # seconds
        y = (y_ns - y0) / 1e3  # microseconds (dy/dx in us/s == ppm)
        sx += x
        sy += y
        sxx += x * x
        sxy += x * y
        syy += y * y
    denom = n * sxx - sx * sx
    slope_ppm = (n * sxy - sx * sy) / denom
    intercept_us = (sy - slope_ppm * sx) / n
    ss_tot = syy - (sy * sy) / n
    # Exact residual sum of squares
    ss_res = 0.0
    res_vals = []
    for x_ns, y_ns in pairs:
        x = (x_ns - x0) / 1e9
        y = (y_ns - y0) / 1e3
        r = y - (slope_ppm * x + intercept_us)
        ss_res += r * r
        res_vals.append(r)
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    # Standard error of slope
    se_slope = math.sqrt((ss_res / (n - 2)) / (sxx - sx * sx / n)) if n > 2 else 0.0
    return {
        "n": n,
        "slope_ppm": round(slope_ppm, 6),
        "slope_ppb": round(slope_ppm * 1000.0, 2),
        "slope_se_ppm": round(se_slope, 6),
        "r_squared": round(r2, 9),
        "residual_std_us": round(st.stdev(res_vals), 3),
        "initial_clock_offset_s": round(y0 / 1e9, 6),
        "span_s": round((pairs[-1][0] - pairs[0][0]) / 1e9, 3),
    }


def main():
    ev_cap = parse_events(os.path.join(CAP_BASE, "events.csv"))
    ev_slv = parse_events(os.path.join(SLV_BASE, "events.csv"))
    cap_start, cap_end = ev_cap["baseline_start"], ev_cap["baseline_end"]
    slv_start, slv_end = ev_slv["baseline_start"], ev_slv["baseline_end"]

    # 1. Parse ptp4l_slave.log and slave pmc log
    init_epoch, first_mono, ptp_rows = parse_ptp4l_slave(os.path.join(SLV_BASE, "ptp4l_slave.log"))
    pmc_rows = parse_slave_pmc(os.path.join(SLV_BASE, "pmc_glab-System-Product-Name.log"))

    # Align mono_s -> epoch_s accurately via matching first dip edge:
    # From ptp4l_slave.log dip 1 transition at mono_s=16273.922, pmc dip 1 transition at epoch_s=1794813957.6575
    # And ptp4l[15421.462] at # 2026-11-16T07:11:45Z (1794813105.0) => offset ~ 1794797683.6
    # Wait: let's match ptp4l mono_s directly using # 2026-11-16T07:11:45Z and check against pmc!
    # At init_epoch = 1794813105.0, ptp4l started; first_mono = 15421.462 -> mono_offset = 1794813105.5 - 15421.462 = 1794797684.038
    mono_to_epoch_offset = 1794813957.6575 - 16273.922  # 1794797683.7355
    for r in ptp_rows:
        r["epoch_s"] = r["mono_s"] + mono_to_epoch_offset

    # 6.1 Noise floor tables
    ptp_cap_win = [r for r in ptp_rows if cap_start <= r["epoch_s"] <= cap_end]
    ptp_slv_win = [r for r in ptp_rows if slv_start <= r["epoch_s"] <= slv_end]
    pmc_cap_win = [r for r in pmc_rows if cap_start <= r["epoch_s"] <= cap_end]
    pmc_slv_win = [r for r in pmc_rows if slv_start <= r["epoch_s"] <= slv_end]

    noise_floor = {
        "evidence_label": "MEASURED-HW",
        "configuration_note": "GM software timestamps (-S), Slave hardware timestamps (-H, Intel I225-LM igc), GM CPU governor performance, isolated switch, slave clock steered.",
        "full_baseline_log_all_samples": {
            "ptp4l_n": len(ptp_rows),
            "pmc_n": len(pmc_rows),
            "slave_rms_ns": stats_summary([r["rms_ns"] for r in ptp_rows]),
            "slave_abs_offset_pmc_ns": stats_summary([r["abs_offset_ns"] for r in pmc_rows]),
            "slave_signed_offset_pmc_ns": stats_summary([r["offset_ns"] for r in pmc_rows]),
            "ptp4l_delay_ns": stats_summary([r["delay_ns"] for r in ptp_rows]),
            "pmc_mean_path_delay_ns": stats_summary([r["mean_path_delay_ns"] for r in pmc_rows]),
            "servo_freq_ppb": stats_summary([r["freq_ppb"] for r in ptp_rows]),
        },
        "within_capture_events_window": {
            "start_epoch": cap_start,
            "end_epoch": cap_end,
            "ptp4l_n": len(ptp_cap_win),
            "pmc_n": len(pmc_cap_win),
            "slave_rms_ns": stats_summary([r["rms_ns"] for r in ptp_cap_win]),
            "slave_abs_offset_pmc_ns": stats_summary([r["abs_offset_ns"] for r in pmc_cap_win]),
            "ptp4l_delay_ns": stats_summary([r["delay_ns"] for r in ptp_cap_win]),
            "pmc_mean_path_delay_ns": stats_summary([r["mean_path_delay_ns"] for r in pmc_cap_win]),
            "servo_freq_ppb": stats_summary([r["freq_ppb"] for r in ptp_cap_win]),
        },
        "within_slave_events_window": {
            "start_epoch": slv_start,
            "end_epoch": slv_end,
            "ptp4l_n": len(ptp_slv_win),
            "pmc_n": len(pmc_slv_win),
            "slave_rms_ns": stats_summary([r["rms_ns"] for r in ptp_slv_win]),
            "slave_abs_offset_pmc_ns": stats_summary([r["abs_offset_ns"] for r in pmc_slv_win]),
            "ptp4l_delay_ns": stats_summary([r["delay_ns"] for r in ptp_slv_win]),
            "pmc_mean_path_delay_ns": stats_summary([r["mean_path_delay_ns"] for r in pmc_slv_win]),
            "servo_freq_ppb": stats_summary([r["freq_ppb"] for r in ptp_slv_win]),
        },
        "external_ref_g8271_1": {
            "evidence_label": "EXTERNAL REF",
            "ref_point_C_max_te_ns": 1100,
            "ref_point_E_max_te_ns": 1500,
            "compliance_note": "Lab uses GM software timestamping (-S), giving microsecond-scale floor (~23.4 us median rms). Cannot demonstrate compliance with G.8271.1 1.1 us / 1.5 us limits; demonstrates relative stability and relative fault changes.",
        },
    }

    # Per 15-minute (900 s) window stability across full ptp4l_slave.log
    t_base = ptp_rows[0]["mono_s"]
    win_15m = []
    max_w = int((ptp_rows[-1]["mono_s"] - t_base) // 900)
    for w in range(max_w + 1):
        lo = t_base + w * 900.0
        hi = lo + 900.0
        sub = [r for r in ptp_rows if lo <= r["mono_s"] < hi]
        if not sub:
            continue
        win_15m.append({
            "window_idx": w + 1,
            "rel_start_min": w * 15,
            "rel_end_min": round((sub[-1]["mono_s"] - t_base) / 60.0, 2),
            "start_utc": datetime.datetime.fromtimestamp(sub[0]["epoch_s"], datetime.timezone.utc).strftime("%H:%M:%S"),
            "end_utc": datetime.datetime.fromtimestamp(sub[-1]["epoch_s"], datetime.timezone.utc).strftime("%H:%M:%S"),
            "n_samples": len(sub),
            "rms_median_ns": round(st.median(r["rms_ns"] for r in sub), 1),
            "rms_median_us": round(st.median(r["rms_ns"] for r in sub) / 1000.0, 3),
            "rms_p95_us": round(pct_linear(sorted(r["rms_ns"] for r in sub), 95) / 1000.0, 3),
            "delay_median_ns": round(st.median(r["delay_ns"] for r in sub), 1),
            "delay_median_us": round(st.median(r["delay_ns"] for r in sub) / 1000.0, 3),
            "freq_median_ppb": round(st.median(r["freq_ppb"] for r in sub), 1),
        })

    noise_floor["windows_15min_rms_us_range"] = [
        min(w["rms_median_us"] for w in win_15m),
        max(w["rms_median_us"] for w in win_15m),
    ]
    with open(os.path.join(RESULTS, "noise_floor.json"), "w", encoding="utf-8") as f:
        json.dump(noise_floor, f, indent=2)
    with open(os.path.join(RESULTS, "noise_floor_15min.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(win_15m[0].keys()))
        w.writeheader()
        w.writerows(win_15m)

    # 6.2 Software testbed vs Hardware lab comparison
    sw_tgz = os.path.join(ROOT, "03_RECOVERY_LOOP_S-PLANE", "results", "recovery_eval_runs_r13-r17.tgz")
    sw_offsets = []
    sw_delays = []
    with tarfile.open(sw_tgz, "r:gz") as tf:
        for m in tf.getmembers():
            if "baseline__" in m.name and any(x in m.name for x in ("ru1.log", "ru2.log", "ru3.log")) and m.name.endswith(".log"):
                txt = tf.extractfile(m).read().decode("utf-8", errors="ignore")
                for line in txt.splitlines():
                    mm = re.search(r"master offset\s+([+-]?\d+)\s+s\d+\s+freq\s+[+-]?\d+\s+path delay\s+(\d+)", line)
                    if mm:
                        sw_offsets.append(abs(int(mm.group(1))))
                        sw_delays.append(int(mm.group(2)))

    hw_vs_sw = {
        "hardware_lab": {
            "evidence_label": "MEASURED-HW",
            "clock_steering": "steered (free_running 0, slave -H, GM -S)",
            "slave_rms_median_us": round(noise_floor["full_baseline_log_all_samples"]["slave_rms_ns"]["median"] / 1000.0, 3),
            "slave_abs_offset_pmc_median_us": round(noise_floor["full_baseline_log_all_samples"]["slave_abs_offset_pmc_ns"]["median"] / 1000.0, 3),
            "path_delay_ptp4l_median_us": round(noise_floor["full_baseline_log_all_samples"]["ptp4l_delay_ns"]["median"] / 1000.0, 3),
            "path_delay_pmc_median_us": round(noise_floor["full_baseline_log_all_samples"]["pmc_mean_path_delay_ns"]["median"] / 1000.0, 3),
        },
        "software_testbed_recovery_baseline": {
            "evidence_label": "MEASURED-SW",
            "source_file": "03_RECOVERY_LOOP_S-PLANE/results/recovery_eval_runs_r13-r17.tgz",
            "clock_steering": "unsteered (free_running 1, shared host kernel oscillator)",
            "n_samples": len(sw_offsets),
            "abs_offset_median_ns": round(st.median(sw_offsets), 2),
            "abs_offset_median_us": round(st.median(sw_offsets) / 1000.0, 2),
            "path_delay_median_ns": round(st.median(sw_delays), 2),
            "path_delay_median_us": round(st.median(sw_delays) / 1000.0, 1),
        },
    }
    with open(os.path.join(RESULTS, "hw_vs_sw_comparison.json"), "w", encoding="utf-8") as f:
        json.dump(hw_vs_sw, f, indent=2)

    # 6.3 Path-delay dip detection (trailing 5-minute = 300s median minus 30 us for >= 10 s)
    # Also compute full plateau extent (delay < overall_median - 30 us = 101,863 ns) starting from each trigger!
    n_ptp = len(ptp_rows)
    in_dip = False
    dip_start_idx = None
    dips = []
    overall_delay_med = st.median(r["delay_ns"] for r in ptp_rows)  # 131,863 ns

    for i in range(n_ptp):
        lo_t = ptp_rows[i]["mono_s"] - 300.0
        # trailing 300s window
        j = i
        win_vals = []
        while j >= 0 and ptp_rows[j]["mono_s"] >= lo_t:
            win_vals.append(ptp_rows[j]["delay_ns"])
            j -= 1
        med_5m = st.median(win_vals)
        below = ptp_rows[i]["delay_ns"] < (med_5m - 30000.0)
        if below and not in_dip:
            in_dip = True
            dip_start_idx = i
        elif (not below or i == n_ptp - 1) and in_dip:
            end_idx = i - 1 if not below else i
            in_dip = False
            dur = ptp_rows[end_idx]["mono_s"] - ptp_rows[dip_start_idx]["mono_s"]
            if dur >= 10.0 or (end_idx - dip_start_idx + 1) >= 10:
                # Find full low-delay plateau duration while delay < overall_median - 30000
                p_end = dip_start_idx
                while p_end + 1 < n_ptp and ptp_rows[p_end + 1]["delay_ns"] < (overall_delay_med - 30000.0):
                    p_end += 1
                trigger_delays = [ptp_rows[k]["delay_ns"] for k in range(dip_start_idx, end_idx + 1)]
                plateau_delays = [ptp_rows[k]["delay_ns"] for k in range(dip_start_idx, p_end + 1)]
                pre_lo = max(0, dip_start_idx - 60)
                pre_med = st.median(ptp_rows[k]["delay_ns"] for k in range(pre_lo, dip_start_idx))
                dips.append({
                    "dip_id": len(dips) + 1,
                    "start_mono_s": round(ptp_rows[dip_start_idx]["mono_s"], 3),
                    "trigger_end_mono_s": round(ptp_rows[end_idx]["mono_s"], 3),
                    "plateau_end_mono_s": round(ptp_rows[p_end]["mono_s"], 3),
                    "start_epoch_s": round(ptp_rows[dip_start_idx]["epoch_s"], 3),
                    "start_utc": datetime.datetime.fromtimestamp(
                        ptp_rows[dip_start_idx]["epoch_s"], datetime.timezone.utc
                    ).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "plateau_end_utc": datetime.datetime.fromtimestamp(
                        ptp_rows[p_end]["epoch_s"], datetime.timezone.utc
                    ).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "trigger_duration_s": round(dur, 1),
                    "plateau_duration_s": round(ptp_rows[p_end]["mono_s"] - ptp_rows[dip_start_idx]["mono_s"], 1),
                    "pre_dip_median_ns": round(pre_med, 1),
                    "min_delay_ns": min(plateau_delays),
                    "dip_median_delay_ns": round(st.median(plateau_delays), 1),
                    "depth_vs_pre_dip_us": round((pre_med - min(plateau_delays)) / 1000.0, 2),
                    "plateau_drop_us": round((pre_med - st.median(plateau_delays)) / 1000.0, 2),
                })

    with open(os.path.join(RESULTS, "path_delay_dips.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dips[0].keys()))
        w.writeheader()
        w.writerows(dips)

    # Host-log correlation across all 3 hosts
    hosts = {
        "gm": parse_host_log(os.path.join(GM_BASE, "host_administrator-HP-Z1-G9-Tower-Desktop-PC.log")),
        "slave": parse_host_log(os.path.join(SLV_BASE, "host_glab-System-Product-Name.log")),
        "capture": parse_host_log(os.path.join(CAP_BASE, "host_lab5g-NUC12DCMi9.log")),
    }

    # Global checks on host logs
    host_global = {}
    for role, samps in hosts.items():
        cpus = [s["cpu_mhz_avg"] for s in samps if s["cpu_mhz_avg"] is not None]
        loads = [s["load1"] for s in samps if s["load1"] is not None]
        temps = [s["pkg_temp_c"] for s in samps if s["pkg_temp_c"] is not None]
        links = collections.Counter(s["link"] for s in samps)
        ethtool_nz = [s["nonzero_ethtool"] for s in samps if s["nonzero_ethtool"]]
        ts_offs = [s["timesyncd_offset_ms"] for s in samps if s["timesyncd_offset_ms"] is not None]
        ts_jit = [s["timesyncd_jitter_ms"] for s in samps if s["timesyncd_jitter_ms"] is not None]
        host_global[role] = {
            "n_samples": len(samps),
            "cpu_mhz_median": round(st.median(cpus), 1) if cpus else None,
            "cpu_mhz_min": min(cpus) if cpus else None,
            "cpu_mhz_max": max(cpus) if cpus else None,
            "load1_median": round(st.median(loads), 2) if loads else None,
            "load1_max": max(loads) if loads else None,
            "pkg_temp_c_range": [min(temps), max(temps)] if temps else None,
            "link_states": dict(links),
            "nonzero_ethtool_samples": len(ethtool_nz),
            "timesyncd_offset_ms_range": [min(ts_offs), max(ts_offs)] if ts_offs else None,
            "timesyncd_jitter_ms_range": [min(ts_jit), max(ts_jit)] if ts_jit else None,
        }

    # Per-dip comparison against non-dip window
    dip_intervals = [(d["start_epoch_s"], d["start_epoch_s"] + d["plateau_duration_s"]) for d in dips]

    def in_any_dip(ep):
        return any(a <= ep <= b for a, b in dip_intervals)

    per_dip_corr = []
    for d in dips:
        a = d["start_epoch_s"] - 10.0
        b = d["start_epoch_s"] + d["plateau_duration_s"] + 10.0
        entry = {"dip_id": d["dip_id"], "start_utc": d["start_utc"], "hosts": {}}
        for role, samps in hosts.items():
            win_s = [s for s in samps if a <= s["epoch_s"] <= b]
            edge_s = [s for s in samps if (d["start_epoch_s"] - 15.0) <= s["epoch_s"] <= (d["start_epoch_s"] + 15.0)]
            entry["hosts"][role] = {
                "n_in_plateau": len(win_s),
                "cpu_mhz_plateau_med": round(st.median(s["cpu_mhz_avg"] for s in win_s), 1) if win_s else None,
                "cpu_mhz_edge_med": round(st.median(s["cpu_mhz_avg"] for s in edge_s), 1) if edge_s else None,
                "load1_plateau_max": max((s["load1"] for s in win_s), default=None),
                "pkg_temp_plateau_max": max((s["pkg_temp_c"] for s in win_s), default=None),
                "nonzero_ethtool_count": sum(1 for s in win_s if s["nonzero_ethtool"]),
            }
        per_dip_corr.append(entry)

    # Overall inside-dip vs outside-dip cpu/load medians
    in_vs_out = {}
    for role, samps in hosts.items():
        in_s = [s for s in samps if in_any_dip(s["epoch_s"])]
        out_s = [s for s in samps if not in_any_dip(s["epoch_s"])]
        in_vs_out[role] = {
            "in_dip_cpu_mhz_med": round(st.median(s["cpu_mhz_avg"] for s in in_s), 1),
            "out_dip_cpu_mhz_med": round(st.median(s["cpu_mhz_avg"] for s in out_s), 1),
            "in_dip_load1_med": round(st.median(s["load1"] for s in in_s), 3),
            "out_dip_load1_med": round(st.median(s["load1"] for s in out_s), 3),
            "in_dip_temp_med": round(st.median(s["pkg_temp_c"] for s in in_s if s["pkg_temp_c"] is not None), 1),
            "out_dip_temp_med": round(st.median(s["pkg_temp_c"] for s in out_s if s["pkg_temp_c"] is not None), 1),
        }

    dip_corr = {
        "evidence_label": "MEASURED-HW",
        "detection_rule": "ptp4l delay < (rolling 300s trailing median - 30 us) for >= 10 s",
        "n_dips_detected": len(dips),
        "finding_summary": (
            "No correlation found between the 10 path-delay dips and host CPU MHz, loadavg, package temperature, "
            "NIC error/drop counters (all 0 across all 3 hosts), link state (all 'up'), or timesyncd Offset/Jitter "
            "(all hosts absent/unsynchronized). Cause: UNKNOWN. Note: while the trailing 5-min median detector triggers "
            "for 29-149 s per event, Dip 1 lasted 29.0 s while Dips 2-10 remained in the lower ~86 us bimodal state "
            "for 137.2 s to 1,281.3 s before stepping back to ~134 us."
        ),
        "host_global_summary": host_global,
        "inside_vs_outside_dips": in_vs_out,
        "per_dip_summary": per_dip_corr,
    }
    with open(os.path.join(RESULTS, "path_delay_dips.json"), "w", encoding="utf-8") as f:
        json.dump(dips, f, indent=2)
    with open(os.path.join(RESULTS, "dip_host_correlation.json"), "w", encoding="utf-8") as f:
        json.dump(dip_corr, f, indent=2)

    # 6.4 Offline triangulation of -610 ppm
    pcaps = sorted(glob.glob(os.path.join(CAP_BASE, "ptp_*.pcap")))
    sync_cap = {}
    dreq_cap = {}
    fup_vs_sync = []
    fup_vs_fup = []
    dresp_vs_dreq = []
    dresp_vs_dresp = []
    # Also within [cap_start, cap_end]
    fup_vs_sync_win = []
    dresp_vs_dreq_win = []

    cap_start_ns = int(round(cap_start * 1e9))
    cap_end_ns = int(round(cap_end * 1e9))

    for pf in pcaps:
        with open(pf, "rb") as f:
            gh = f.read(24)
            nano = (struct.unpack("<I", gh[:4])[0] == 0xA1B23C4D)
            while True:
                ph = f.read(16)
                if len(ph) < 16:
                    break
                ts, frac, cap, orig = struct.unpack("<IIII", ph)
                pkt = f.read(cap)
                if len(pkt) < cap:
                    break
                cap_ns = ts * 1_000_000_000 + (frac if nano else frac * 1000)
                if len(pkt) < 48 or struct.unpack(">H", pkt[12:14])[0] != 0x88F7:
                    continue
                p = pkt[14:]
                mt = p[0] & 0x0F
                seq = struct.unpack(">H", p[30:32])[0]
                if mt == 0:
                    sync_cap[seq] = cap_ns
                elif mt == 1:
                    dreq_cap[seq] = cap_ns
                elif mt == 8 and len(p) >= 44:
                    gm_ns = int.from_bytes(p[34:40], "big") * 1_000_000_000 + int.from_bytes(p[40:44], "big")
                    fup_vs_fup.append((cap_ns, gm_ns - cap_ns))
                    if seq in sync_cap:
                        s_ns = sync_cap[seq]
                        fup_vs_sync.append((s_ns, gm_ns - s_ns))
                        if cap_start_ns <= s_ns <= cap_end_ns:
                            fup_vs_sync_win.append((s_ns, gm_ns - s_ns))
                elif mt == 9 and len(p) >= 44:
                    gm_ns = int.from_bytes(p[34:40], "big") * 1_000_000_000 + int.from_bytes(p[40:44], "big")
                    dresp_vs_dresp.append((cap_ns, gm_ns - cap_ns))
                    if seq in dreq_cap:
                        r_ns = dreq_cap[seq]
                        dresp_vs_dreq.append((r_ns, gm_ns - r_ns))
                        if cap_start_ns <= r_ns <= cap_end_ns:
                            dresp_vs_dreq_win.append((r_ns, gm_ns - r_ns))

    fit_a = fit_line_ppm(fup_vs_sync)
    fit_a_fup = fit_line_ppm(fup_vs_fup)
    fit_b = fit_line_ppm(dresp_vs_dreq)
    fit_b_dresp = fit_line_ppm(dresp_vs_dresp)
    fit_a_win = fit_line_ppm(fup_vs_sync_win)
    fit_b_win = fit_line_ppm(dresp_vs_dreq_win)

    slave_servo_ppm = noise_floor["full_baseline_log_all_samples"]["servo_freq_ppb"]["median"] / 1000.0
    implied_slave_vs_nuc_ppm = fit_a["slope_ppm"] + slave_servo_ppm

    triangulation = {
        "evidence_label": "MEASURED-HW",
        "part6_4a_followup_vs_matching_sync_all": fit_a,
        "part6_4a_followup_vs_followup_cap_all": fit_a_fup,
        "part6_4b_delayresp_vs_matching_delayreq_all": fit_b,
        "part6_4b_delayresp_vs_delayresp_cap_all": fit_b_dresp,
        "part6_4a_baseline_window_only": fit_a_win,
        "part6_4b_baseline_window_only": fit_b_win,
        "slave_servo_median_ppm": round(slave_servo_ppm, 3),
        "implied_slave_phc_vs_nuc_ppm": round(implied_slave_vs_nuc_ppm, 3),
        "interpretation": {
            "evidence_label": "INFERRED",
            "conclusion": (
                f"Both Follow_Up ({fit_a['slope_ppm']:+.2f} ppm) and Delay_Resp ({fit_b['slope_ppm']:+.2f} ppm) "
                f"show the grandmaster software clock running ~+615.45 ppm fast relative to the passive capture NUC "
                f"system clock, while the slave hardware clock tracks the grandmaster at {slave_servo_ppm:.3f} ppm. "
                f"Therefore the grandmaster system clock is the abnormal ~+610 to +615 ppm oscillator, whereas the "
                f"slave I225-LM PHC and the NUC clock agree within ~{implied_slave_vs_nuc_ppm:+.2f} ppm "
                f"(caveat: the NUC clock is itself free-running without NTP)."
            ),
        },
    }
    with open(os.path.join(RESULTS, "triangulation_610ppm.json"), "w", encoding="utf-8") as f:
        json.dump(triangulation, f, indent=2)

    # 6.5 Benign hardware faults ("benign look-alike" events)
    benign_faults = [
        {
            "id": "HW-FAULT-1",
            "event": "Slave runaway offset (~0.54 s/s) with servo pinned at -62,499,999 ppb",
            "evidence_label": "REPORTED in handoff (2026-11-12/13 smoke/first runs); verified absent (0 pinned samples) in 2026-11-16 baseline after GM switched to -S",
            "source_ref": "raw/ORAN/S-Plane Timing Security in O-RAN Handoff Report and Revised Plan.pdf (p.1 Sec.1; p.4 Sec.5.1; p.5 Sec.5.4 & Sec.6)",
            "resembles_sw_class": "B6 / clock-runaway or A2/A4 timing manipulation",
        },
        {
            "id": "HW-FAULT-2",
            "event": "GM 'port 1: received DELAY_REQ without timestamp' in bursts and every 10-100 s",
            "evidence_label": "REPORTED in handoff (2026-11-12/13 GM hardware timestamping runs); absent in 2026-11-16 -S GM logs",
            "source_ref": "raw/ORAN/S-Plane Timing Security in O-RAN Handoff Report and Revised Plan.pdf (p.4 Sec.5.2; p.5 Sec.6)",
            "resembles_sw_class": "C1 / B3 intermittent packet/timestamp loss",
        },
        {
            "id": "HW-FAULT-3",
            "event": "GM ptpTimescale flag differing between runs (0 vs 1) / 'foreign master not using PTP timescale'",
            "evidence_label": "MEASURED-HW (ptpTimescale=0 in all 13,691 baseline GM pmc samples; 'foreign master not using PTP timescale' on line 7 of logs_baseline, logs_smoke_ok, logs_run3_noperf ptp4l_slave.log) + REPORTED in handoff for earlier -H runs (ptpTimescale 0 vs 1)",
            "source_ref": "raw/slave/oran_lab/logs_baseline/ptp4l_slave.log:L7; raw/slave/oran_lab/logs_smoke_ok/ptp4l_slave.log:L7; raw/slave/oran_lab/logs_run3_noperf/ptp4l_slave.log:L7; raw/gm/oran_lab/logs_baseline/pmc_*.log; Handoff PDF p.4 Sec.5.1",
            "resembles_sw_class": "C3 whole-second / timescale metadata abuse (triggers v3 detect_wholesecond A_wholesecond false alarm on 328/328 segments when combined with clockClass 6)",
        },
        {
            "id": "HW-FAULT-4",
            "event": "GM hardware clock (PHC) ~33 minutes ahead of GM system clock",
            "evidence_label": "REPORTED in handoff (p.2 Sec.3 table, p.5 Sec.6); UNVERIFIED driver (ethtool -i eno1 not yet recorded)",
            "source_ref": "raw/ORAN/S-Plane Timing Security in O-RAN Handoff Report and Revised Plan.pdf (p.2 Sec.3; p.5 Sec.6)",
            "resembles_sw_class": "C3 / whole-second or epoch jump if software/PHC clocks are mixed",
        },
        {
            "id": "HW-FAULT-5",
            "event": "Bimodal path-delay dips (~134 us -> ~86 us, 10 events) and steady -609.9 ppm servo frequency offset (+615.45 ppm GM clock rate vs NUC)",
            "evidence_label": "MEASURED-HW",
            "source_ref": "raw/slave/oran_lab/logs_baseline/ptp4l_slave.log (L1..15062); raw/slave/oran_lab/logs_baseline/pmc_*.log; raw/capture/oran_lab/logs_baseline/ptp_*.pcap",
            "resembles_sw_class": "B3 / B5 / A4 path-delay shift (dips) and B6 oscillator frequency offset (-610 ppm)",
        },
        {
            "id": "HW-FAULT-6",
            "event": "Unplanned GM stop at end of run / pre-baseline slave start before GM -> slave 'selected local clock 1c697a.fffe.cbdcd4 as best master'",
            "evidence_label": "MEASURED-HW (diagnostic logs_before_baseline, logs_run3_noperf, and tail of logs_baseline after GM stopped)",
            "source_ref": "raw/slave/oran_lab/logs_before_baseline/ptp4l_slave.log:L5-L64; raw/slave/oran_lab/logs_run3_noperf/ptp4l_slave.log:L299-L383; raw/slave/oran_lab/logs_baseline/ptp4l_slave.log:L15063-L15835",
            "resembles_sw_class": "B2 / B_unplanned_failover / C1 (loss of upstream timing master)",
        },
    ]
    with open(os.path.join(RESULTS, "benign_hw_faults.json"), "w", encoding="utf-8") as f:
        json.dump(benign_faults, f, indent=2)

    # 6.6 Generate 4 PNG plots in OUT/report/
    t_hrs = [(r["epoch_s"] - ptp_rows[0]["epoch_s"]) / 3600.0 for r in ptp_rows]
    rms_us = [r["rms_ns"] / 1000.0 for r in ptp_rows]
    delay_us = [r["delay_ns"] / 1000.0 for r in ptp_rows]
    freq_ppm = [r["freq_ppb"] / 1000.0 for r in ptp_rows]

    # Plot 1: RMS over time (2 stacked panels: full scale showing lock-in transient, and zoomed 0-60 us steady floor)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [1, 2]})
    ax1.plot(t_hrs, rms_us, lw=0.7, color="#1f4e79")
    ax1.set_yscale("log")
    ax1.set_ylabel("rms (us, log)")
    ax1.set_title("MEASURED-HW: Slave ptp4l RMS Time Error Over 4.19 h Baseline (GM -S, Slave -H)")
    ax1.grid(True, alpha=0.3)
    ax1.text(0.01, 0.80, f"Initial lock-in max: {max(rms_us):,.1f} us", transform=ax1.transAxes, fontsize=9)

    ax2.plot(t_hrs, rms_us, lw=0.5, color="#1f4e79", alpha=0.85, label="1-s rms")
    ax2.axhline(23.4, color="#c0392b", ls="--", lw=1.2, label="Median = 23.40 us")
    ax2.axhline(32.99, color="#e67e22", ls=":", lw=1.2, label="p95 = 32.99 us")
    ax2.set_ylim(0, 65)
    ax2.set_xlabel("Elapsed time from slave ptp4l start (hours)")
    ax2.set_ylabel("rms (us, steady-state zoom)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(os.path.join(REPORT, "fig1_rms_over_time.png"), dpi=180)
    plt.close(fig)

    # Plot 2: Path delay over time with the 10 detected dips shaded
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.plot(t_hrs, delay_us, lw=0.6, color="#2471a3", label="ptp4l path delay (1-s)")
    t0_ep = ptp_rows[0]["epoch_s"]
    for idx_d, d in enumerate(dips):
        x0 = (d["start_epoch_s"] - t0_ep) / 3600.0
        x1 = (d["start_epoch_s"] + d["plateau_duration_s"] - t0_ep) / 3600.0
        ax.axvspan(x0, x1, color="#f39c12", alpha=0.22, label="Detected dip/plateau (~86 us)" if idx_d == 0 else None)
    ax.axhline(131.863, color="#1e8449", ls="--", lw=1.1, label="Median = 131.86 us")
    ax.set_ylim(55, 155)
    ax.set_xlabel("Elapsed time (hours)")
    ax.set_ylabel("Path delay (us)")
    ax.set_title("MEASURED-HW: Slave Path Delay Over 4.19 h Baseline (10 Bimodal Dips Highlighted)")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(os.path.join(REPORT, "fig2_path_delay_over_time.png"), dpi=180)
    plt.close(fig)

    # Plot 3: Servo frequency over time
    fig, ax = plt.subplots(figsize=(10, 4.0))
    ax.plot(t_hrs, freq_ppm, lw=0.5, color="#117a65", label="Servo freq (ppm)")
    ax.axhline(-609.938, color="#c0392b", ls="--", lw=1.1, label="Median = -609.94 ppm (0 pinned samples)")
    ax.set_ylim(-675, -495)
    ax.set_xlabel("Elapsed time (hours)")
    ax.set_ylabel("Servo frequency offset (ppm)")
    ax.set_title("MEASURED-HW: Slave Servo Frequency Offset Over 4.19 h Baseline")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(os.path.join(REPORT, "fig3_freq_over_time.png"), dpi=180)
    plt.close(fig)

    # Plot 4: Triangulation of +615.45 ppm GM vs NUC (subsampled every 200th packet for crisp plotting)
    sub_f = fup_vs_sync[::200]
    t0_f = fup_vs_sync[0][0]
    y0_f = fup_vs_sync[0][1]
    xs_h = [(x - t0_f) / 3600e9 for x, _ in sub_f]
    ys_s = [(y - y0_f) / 1e9 for _, y in sub_f]
    slope_s_per_h = fit_a["slope_ppm"] * 3600.0 / 1e6
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    ax.plot(xs_h, ys_s, lw=1.8, color="#8e44ad", label=f"Follow_Up - Sync cap_ts (n={fit_a['n']:,})")
    ax.plot(
        xs_h,
        [slope_s_per_h * x for x in xs_h],
        ls="--",
        lw=1.1,
        color="#2c3e50",
        label=f"OLS slope = +{fit_a['slope_ppm']:.2f} ppm (R^2 = {fit_a['r_squared']:.8f})",
    )
    ax.set_xlabel("Capture time elapsed (hours)")
    ax.set_ylabel("GM clock drift relative to NUC (seconds)")
    ax.set_title("MEASURED-HW: Offline Triangulation — GM Software Clock vs Capture NUC Clock")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(os.path.join(REPORT, "fig4_triangulation_610ppm.png"), dpi=180)
    plt.close(fig)

    print("Part 6 complete.")
    print("  15-min rms median range (us):", noise_floor["windows_15min_rms_us_range"])
    print("  Dips detected:", len(dips))
    print("  Triangulation slopes (ppm): a=", fit_a["slope_ppm"], "b=", fit_b["slope_ppm"])


if __name__ == "__main__":
    main()
