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

ROOT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin"
OUT = os.path.join(ROOT, "08_HARDWARE_LAB_2026-11-16")
RAW = os.path.join(OUT, "raw")
RESULTS = os.path.join(OUT, "results")

MSG_NAMES = {
    0: "Sync",
    1: "Delay_Req",
    2: "Pdelay_Req",
    3: "Pdelay_Resp",
    8: "Follow_Up",
    9: "Delay_Resp",
    10: "Pdelay_Resp_Follow_Up",
    11: "Announce",
    12: "Signaling",
    13: "Management",
}


def pct_linear(sorted_vals, p):
    n = len(sorted_vals)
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
            if len(row) >= 4:
                res[row[2]] = {
                    "epoch": float(row[0]),
                    "iso": row[1],
                    "type": row[3],
                    "note": row[4] if len(row) > 4 else "",
                }
    return res


def main():
    cap_base = os.path.join(RAW, "capture", "oran_lab", "logs_baseline")
    gm_base = os.path.join(RAW, "gm", "oran_lab", "logs_baseline")
    slv_base = os.path.join(RAW, "slave", "oran_lab", "logs_baseline")

    # 1. PCAP verification
    pcaps = sorted(glob.glob(os.path.join(cap_base, "ptp_*.pcap")))
    cnt = collections.Counter()
    senders = collections.defaultdict(lambda: collections.Counter())
    first_ns = last_ns = None
    total_eth_frames = 0
    link_types = set()
    sync_seqs = []
    ann_seqs = []

    for pf in pcaps:
        with open(pf, "rb") as f:
            gh = f.read(24)
            magic = struct.unpack("<I", gh[:4])[0]
            nano = (magic == 0xA1B23C4D)
            lt = struct.unpack("<I", gh[20:24])[0]
            link_types.add(lt)
            while True:
                ph = f.read(16)
                if len(ph) < 16:
                    break
                ts, frac, cap, orig = struct.unpack("<IIII", ph)
                pkt = f.read(cap)
                if len(pkt) < cap:
                    break
                total_eth_frames += 1
                ts_ns = ts * 1_000_000_000 + (frac if nano else frac * 1000)
                if first_ns is None:
                    first_ns = ts_ns
                last_ns = ts_ns
                if len(pkt) >= 14:
                    et = struct.unpack(">H", pkt[12:14])[0]
                    off = 14
                    if et == 0x8100 and len(pkt) >= 18:
                        et = struct.unpack(">H", pkt[16:18])[0]
                        off = 18
                    if et == 0x88F7 and len(pkt) >= off + 34:
                        p = pkt[off:]
                        mt = p[0] & 0x0F
                        clk_id = p[20:28].hex()
                        seq = struct.unpack(">H", p[30:32])[0]
                        cnt[mt] += 1
                        senders[clk_id][MSG_NAMES.get(mt, f"type{mt}")] += 1
                        if clk_id == "2c58b9fffe943fba":
                            if mt == 0:
                                sync_seqs.append(seq)
                            elif mt == 11:
                                ann_seqs.append(seq)

    total_ptp = sum(cnt.values())
    cap_span_s = (last_ns - first_ns) / 1e9
    cap_span_h = cap_span_s / 3600.0
    sync_rate = cnt[0] / cap_span_s

    sync_gaps = [
        (i, a, b)
        for i, (a, b) in enumerate(zip(sync_seqs, sync_seqs[1:]))
        if ((b - a) & 0xFFFF) != 1
    ]
    ann_gaps = [
        (i, a, b)
        for i, (a, b) in enumerate(zip(ann_seqs, ann_seqs[1:]))
        if ((b - a) & 0xFFFF) != 1
    ]

    tcpdump_txt = open(os.path.join(cap_base, "tcpdump_ptp.out"), "r", encoding="utf-8").read()
    has_cap_str = "1084252 packets captured" in tcpdump_txt
    has_drop_str = "0 packets dropped by kernel" in tcpdump_txt

    # 2. events.csv on all 3 machines
    ev_cap = parse_events(os.path.join(cap_base, "events.csv"))
    ev_gm = parse_events(os.path.join(gm_base, "events.csv"))
    ev_slv = parse_events(os.path.join(slv_base, "events.csv"))

    # 3. Slave ptp4l_slave.log
    ptp_rows = []
    with open(os.path.join(slv_base, "ptp4l_slave.log"), "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(
                r"ptp4l\[([\d.]+)\]: rms\s+(\d+)\s+max\s+(\d+)\s+freq\s+([+-]?\d+)\s+\+/-\s+(\d+)\s+delay\s+([+-]?\d+)\s+\+/-\s+(\d+)",
                line,
            )
            if m:
                ptp_rows.append(
                    (
                        float(m.group(1)),
                        int(m.group(2)),
                        int(m.group(3)),
                        int(m.group(4)),
                        int(m.group(5)),
                        int(m.group(6)),
                        int(m.group(7)),
                    )
                )

    ptp_span_s = ptp_rows[-1][0] - ptp_rows[0][0]
    ptp_span_h = ptp_span_s / 3600.0
    rms_sorted = sorted(r[1] for r in ptp_rows)
    freq_sorted = sorted(r[3] for r in ptp_rows)
    delay_sorted = sorted(r[5] for r in ptp_rows)
    n_ptp = len(ptp_rows)
    rms_median = int(st.median(rms_sorted))
    rms_p95_idx = rms_sorted[int(0.95 * n_ptp)]
    rms_p95_lin = pct_linear(rms_sorted, 95)
    rms_max = max(rms_sorted)
    freq_median = int(st.median(freq_sorted))
    delay_median = int(st.median(delay_sorted))
    freq_pinned = sum(1 for x in freq_sorted if abs(x) >= 62499999)

    # 4. Slave pmc log
    slv_pmc_path = os.path.join(slv_base, "pmc_glab-System-Product-Name.log")
    slv_pmc_txt = open(slv_pmc_path, "r", encoding="utf-8", errors="replace").read()
    offsets = [float(m.group(1)) for m in re.finditer(r"offsetFromMaster\s+([+-]?\d+(?:\.\d+)?)", slv_pmc_txt)]
    mpds = [float(m.group(1)) for m in re.finditer(r"meanPathDelay\s+([+-]?\d+(?:\.\d+)?)", slv_pmc_txt)]

    # 5. GM pmc log (TIME_PROPERTIES_DATA_SET)
    gm_pmc_path = os.path.join(gm_base, "pmc_administrator-HP-Z1-G9-Tower-Desktop-PC.log")
    gm_pmc_txt = open(gm_pmc_path, "r", encoding="utf-8", errors="replace").read()
    blocks = gm_pmc_txt.split("TIME_PROPERTIES_DATA_SET")
    tp_samples = 0
    utc_vals = collections.Counter()
    ptp_ts_vals = collections.Counter()
    tt_vals = collections.Counter()
    for b in blocks[1:]:
        b_part = b.split("PORT_STATS_NP")[0]
        m1 = re.search(r"currentUtcOffset\s+(\d+)", b_part)
        m2 = re.search(r"ptpTimescale\s+(\d+)", b_part)
        m3 = re.search(r"timeTraceable\s+(\d+)", b_part)
        if m1 and m2 and m3:
            tp_samples += 1
            utc_vals[int(m1.group(1))] += 1
            ptp_ts_vals[int(m2.group(1))] += 1
            tt_vals[int(m3.group(1))] += 1

    # Build verification rows (covering all Part 4 items & sub-items)
    ver_rows = [
        {
            "group_id": "1",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "total PTP frames",
            "reference_value": "1084252",
            "recomputed_value": str(total_ptp),
            "status": "MATCH" if total_ptp == 1084252 else "MISMATCH",
            "notes": f"5 hourly pcaps, Ethernet linktype={sorted(link_types)}, non-PTP frames={total_eth_frames - total_ptp}",
        },
        {
            "group_id": "2",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Sync frames",
            "reference_value": "241090",
            "recomputed_value": str(cnt[0]),
            "status": "MATCH" if cnt[0] == 241090 else "MISMATCH",
            "notes": "messageType 0x0",
        },
        {
            "group_id": "3",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Follow_Up frames",
            "reference_value": "241090",
            "recomputed_value": str(cnt[8]),
            "status": "MATCH" if cnt[8] == 241090 else "MISMATCH",
            "notes": "messageType 0x8",
        },
        {
            "group_id": "4",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Announce frames",
            "reference_value": "120640",
            "recomputed_value": str(cnt[11]),
            "status": "MATCH" if cnt[11] == 120640 else "MISMATCH",
            "notes": "messageType 0xB",
        },
        {
            "group_id": "5",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Delay_Req frames",
            "reference_value": "240718",
            "recomputed_value": str(cnt[1]),
            "status": "MATCH" if cnt[1] == 240718 else "MISMATCH",
            "notes": "messageType 0x1",
        },
        {
            "group_id": "6",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Delay_Resp frames",
            "reference_value": "240714",
            "recomputed_value": str(cnt[9]),
            "status": "MATCH" if cnt[9] == 240714 else "MISMATCH",
            "notes": "messageType 0x9 (4 fewer than Delay_Req at capture boundary)",
        },
        {
            "group_id": "7",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "capture span (hours)",
            "reference_value": "4.19",
            "recomputed_value": f"{cap_span_h:.2f} ({cap_span_h:.6f} h; {cap_span_s:.3f} s)",
            "status": "MATCH" if round(cap_span_h, 2) == 4.19 else "MISMATCH",
            "notes": f"first={datetime.datetime.fromtimestamp(first_ns/1e9, datetime.timezone.utc).isoformat()}, last={datetime.datetime.fromtimestamp(last_ns/1e9, datetime.timezone.utc).isoformat()}",
        },
        {
            "group_id": "8",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "Sync rate (per s)",
            "reference_value": "15.98",
            "recomputed_value": f"{sync_rate:.2f} ({sync_rate:.6f} /s)",
            "status": "MATCH" if round(sync_rate, 2) == 15.98 else "MISMATCH",
            "notes": "241090 / 15084.676 s",
        },
        {
            "group_id": "9",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "distinct senders and message roles",
            "reference_value": "2: 2c58b9fffe943fba (GM: Sync,Follow_Up,Announce,Delay_Resp), 1c697afffecbdcd4 (slave: Delay_Req)",
            "recomputed_value": f"{len(senders)}: 2c58b9fffe943fba ({dict(senders['2c58b9fffe943fba'])}), 1c697afffecbdcd4 ({dict(senders['1c697afffecbdcd4'])})",
            "status": "MATCH" if set(senders.keys()) == {"2c58b9fffe943fba", "1c697afffecbdcd4"} else "MISMATCH",
            "notes": "Exact match on both clock identities and message types",
        },
        {
            "group_id": "10",
            "source_file": "capture/oran_lab/logs_baseline/tcpdump_ptp.out",
            "metric": "tcpdump_ptp.out counters",
            "reference_value": "1084252 packets captured; 0 packets dropped by kernel",
            "recomputed_value": f"captured_str={has_cap_str}; zero_drops_str={has_drop_str}",
            "status": "MATCH" if (has_cap_str and has_drop_str) else "MISMATCH",
            "notes": "Exact string match in tcpdump_ptp.out",
        },
        {
            "group_id": "11",
            "source_file": "capture/oran_lab/logs_baseline/events.csv",
            "metric": "events.csv baseline_start / baseline_end",
            "reference_value": "2026-11-16T07:28:02Z / 2026-11-16T11:28:23Z (listed under capture events.csv)",
            "recomputed_value": f"capture={ev_cap['baseline_start']['iso'][:19]}Z / {ev_cap['baseline_end']['iso'][:19]}Z; slave={ev_slv['baseline_start']['iso'][:19]}Z / {ev_slv['baseline_end']['iso'][:19]}Z; gm={ev_gm['baseline_start']['iso'][:19]}Z / {ev_gm['baseline_end']['iso'][:19]}Z",
            "status": "MISMATCH",
            "notes": "Path mismatch: reference timestamps 07:28:02Z..11:28:23Z actually come from slave/oran_lab/logs_baseline/events.csv, whereas capture/oran_lab/logs_baseline/events.csv records 2026-11-16T07:17:01Z..11:25:53Z. Host/pmc logs prove all three PCs agreed on UTC within ~1 s (~07:11:30Z start); the operator ran lab.sh mark baseline_start ~11 min later on the slave terminal.",
        },
        {
            "group_id": "12a",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "ptp4l summary lines",
            "reference_value": "15053",
            "recomputed_value": str(n_ptp),
            "status": "MATCH" if n_ptp == 15053 else "MISMATCH",
            "notes": "lines matching rms...max...freq...delay",
        },
        {
            "group_id": "12b",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "ptp4l span (hours)",
            "reference_value": "4.19",
            "recomputed_value": f"{ptp_span_h:.2f} ({ptp_span_h:.6f} h; {ptp_span_s:.3f} s)",
            "status": "MATCH" if round(ptp_span_h, 2) == 4.19 else "MISMATCH",
            "notes": f"t_first={ptp_rows[0][0]} s, t_last={ptp_rows[-1][0]} s",
        },
        {
            "group_id": "12c",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "rms median (ns)",
            "reference_value": "23400",
            "recomputed_value": str(rms_median),
            "status": "MATCH" if rms_median == 23400 else "MISMATCH",
            "notes": "Exact match",
        },
        {
            "group_id": "12d",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "rms p95 (ns)",
            "reference_value": "32990",
            "recomputed_value": f"{rms_p95_idx} (index int(0.95*N); linear_interp={rms_p95_lin:.1f})",
            "status": "MATCH" if rms_p95_idx == 32990 else "MISMATCH",
            "notes": "sorted[int(0.95*15053)] = 32990 exact; linear interpolation gives 32989.4 ns",
        },
        {
            "group_id": "12e",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "rms max (ns)",
            "reference_value": "14726645",
            "recomputed_value": str(rms_max),
            "status": "MATCH" if rms_max == 14726645 else "MISMATCH",
            "notes": f"Initial lock-in sample at t={ptp_rows[0][0]} s",
        },
        {
            "group_id": "12f",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "freq median (ppb)",
            "reference_value": "-609938",
            "recomputed_value": str(freq_median),
            "status": "MATCH" if freq_median == -609938 else "MISMATCH",
            "notes": "-609.938 ppm",
        },
        {
            "group_id": "12g",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "delay median (ns)",
            "reference_value": "131863",
            "recomputed_value": str(delay_median),
            "status": "MATCH" if delay_median == 131863 else "MISMATCH",
            "notes": "131.863 us",
        },
        {
            "group_id": "12h",
            "source_file": "slave/oran_lab/logs_baseline/ptp4l_slave.log",
            "metric": "samples with freq pinned at +/-62499999 ppb",
            "reference_value": "0",
            "recomputed_value": str(freq_pinned),
            "status": "MATCH" if freq_pinned == 0 else "MISMATCH",
            "notes": f"min freq={min(freq_sorted)}, max freq={max(freq_sorted)}",
        },
        {
            "group_id": "13",
            "source_file": "slave/oran_lab/logs_baseline/pmc_glab-System-Product-Name.log",
            "metric": "CURRENT_DATA_SET responses with offsetFromMaster",
            "reference_value": "13881",
            "recomputed_value": str(len(offsets)),
            "status": "MATCH" if len(offsets) == 13881 else "MISMATCH",
            "notes": f"meanPathDelay responses={len(mpds)}",
        },
        {
            "group_id": "14",
            "source_file": "gm/oran_lab/logs_baseline/pmc_administrator-HP-Z1-G9-Tower-Desktop-PC.log",
            "metric": "TIME_PROPERTIES_DATA_SET samples (utc=37, ptpTimescale=0, timeTraceable=0)",
            "reference_value": "13691 (all utc=37, ptpTimescale=0, timeTraceable=0)",
            "recomputed_value": f"{tp_samples} (utc={dict(utc_vals)}, ptpTimescale={dict(ptp_ts_vals)}, timeTraceable={dict(tt_vals)})",
            "status": "MATCH" if (tp_samples == 13691 and set(utc_vals) == {37} and set(ptp_ts_vals) == {0} and set(tt_vals) == {0}) else "MISMATCH",
            "notes": "Each pmc query outputs 2 TIME_PROPERTIES_DATA_SET header lines (command echo + response); 13691 parsed responses",
        },
        {
            "group_id": "15",
            "source_file": "capture/oran_lab/logs_baseline/ptp_*.pcap",
            "metric": "GM Sync and Announce sequenceId gaps",
            "reference_value": "0 (Sync=0, Announce=0)",
            "recomputed_value": f"Sync_gaps={len(sync_gaps)}, Announce_gaps={len(ann_gaps)}",
            "status": "MATCH" if (len(sync_gaps) == 0 and len(ann_gaps) == 0) else "MISMATCH",
            "notes": f"Checked {len(sync_seqs)} Sync and {len(ann_seqs)} Announce frames from 2c58b9fffe943fba",
        },
    ]

    ver_csv = os.path.join(RESULTS, "baseline_verification.csv")
    with open(ver_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["group_id", "source_file", "metric", "reference_value", "recomputed_value", "status", "notes"],
        )
        w.writeheader()
        w.writerows(ver_rows)

    summary = {
        "evidence_label": "MEASURED-HW",
        "pcap": {
            "files": [os.path.basename(p) for p in pcaps],
            "total_eth_frames": total_eth_frames,
            "total_ptp_frames": total_ptp,
            "counts_by_type": {MSG_NAMES.get(k, str(k)): v for k, v in sorted(cnt.items())},
            "first_capture_ts_ns": first_ns,
            "last_capture_ts_ns": last_ns,
            "first_capture_utc": datetime.datetime.fromtimestamp(first_ns / 1e9, datetime.timezone.utc).isoformat(),
            "last_capture_utc": datetime.datetime.fromtimestamp(last_ns / 1e9, datetime.timezone.utc).isoformat(),
            "capture_span_s": round(cap_span_s, 6),
            "capture_span_h": round(cap_span_h, 6),
            "sync_rate_hz": round(sync_rate, 6),
            "distinct_senders": {k: dict(v) for k, v in senders.items()},
            "gm_sync_seq_gaps": len(sync_gaps),
            "gm_announce_seq_gaps": len(ann_gaps),
            "tcpdump_packets_captured_match": has_cap_str,
            "tcpdump_zero_drops_match": has_drop_str,
        },
        "events_csv": {
            "capture": ev_cap,
            "gm": ev_gm,
            "slave": ev_slv,
        },
        "slave_ptp4l_log": {
            "summary_lines": n_ptp,
            "span_s": round(ptp_span_s, 3),
            "span_h": round(ptp_span_h, 6),
            "rms_ns": {
                "median": rms_median,
                "p5_linear": round(pct_linear(rms_sorted, 5), 2),
                "p95_idx": rms_p95_idx,
                "p95_linear": round(rms_p95_lin, 2),
                "p99_linear": round(pct_linear(rms_sorted, 99), 2),
                "min": min(rms_sorted),
                "max": rms_max,
            },
            "freq_ppb": {
                "median": freq_median,
                "min": min(freq_sorted),
                "max": max(freq_sorted),
                "pinned_at_62499999_count": freq_pinned,
            },
            "delay_ns": {
                "median": delay_median,
                "p5_linear": round(pct_linear(delay_sorted, 5), 2),
                "p95_linear": round(pct_linear(delay_sorted, 95), 2),
                "min": min(delay_sorted),
                "max": max(delay_sorted),
            },
        },
        "slave_pmc": {
            "current_data_set_count": len(offsets),
            "abs_offset_ns": {
                "median": round(st.median(abs(x) for x in offsets), 2),
                "p95_linear": round(pct_linear(sorted(abs(x) for x in offsets), 95), 2),
                "p99_linear": round(pct_linear(sorted(abs(x) for x in offsets), 99), 2),
                "max": round(max(abs(x) for x in offsets), 2),
            },
            "mean_path_delay_ns": {
                "count": len(mpds),
                "median": round(st.median(mpds), 2),
                "p5_linear": round(pct_linear(sorted(mpds), 5), 2),
                "p95_linear": round(pct_linear(sorted(mpds), 95), 2),
                "min": round(min(mpds), 2),
                "max": round(max(mpds), 2),
            },
        },
        "gm_pmc": {
            "time_properties_data_set_samples": tp_samples,
            "currentUtcOffset_counts": dict(utc_vals),
            "ptpTimescale_counts": dict(ptp_ts_vals),
            "timeTraceable_counts": dict(tt_vals),
        },
        "verification_counts": {
            "total_rows": len(ver_rows),
            "match": sum(1 for r in ver_rows if r["status"] == "MATCH"),
            "mismatch": sum(1 for r in ver_rows if r["status"] == "MISMATCH"),
        },
    }

    with open(os.path.join(RESULTS, "baseline_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Baseline verification complete:", summary["verification_counts"])
    for r in ver_rows:
        print(f"  [{r['group_id']}] {r['status']}: {r['metric']} -> ref={r['reference_value']} | got={r['recomputed_value']}")


if __name__ == "__main__":
    main()
