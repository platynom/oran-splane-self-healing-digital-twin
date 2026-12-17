#!/usr/bin/env python3
"""
split_pcap.py - Split capture PCAP files into consecutive non-overlapping
45-second PCAP segments within [baseline_start, baseline_end].
Standard library only.
"""
import csv
import glob
import json
import os
import struct
import sys


def read_baseline_window(events_csv_path):
    start_ns = end_ns = None
    with open(events_csv_path, "r", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 3:
                continue
            if row[2] == "baseline_start":
                start_ns = int(round(float(row[0]) * 1_000_000_000))
            elif row[2] == "baseline_end":
                end_ns = int(round(float(row[0]) * 1_000_000_000))
    if start_ns is None or end_ns is None:
        raise ValueError(f"Could not find baseline_start/baseline_end in {events_csv_path}")
    return start_ns, end_ns


def split_pcaps(pcap_files, start_ns, end_ns, seg_dir, seg_len_s=45):
    os.makedirs(seg_dir, exist_ok=True)
    seg_len_ns = int(seg_len_s * 1_000_000_000)
    global_hdr = None
    segments = {}  # k -> {'fh': file, 'path': str, 'n_frames': int, 'first_ns': int, 'last_ns': int}

    for pf in sorted(pcap_files):
        with open(pf, "rb") as f:
            gh = f.read(24)
            if len(gh) < 24:
                continue
            if global_hdr is None:
                global_hdr = gh
            magic = struct.unpack("<I", gh[:4])[0]
            if magic == 0xA1B23C4D:
                endian, nano = "<", True
            elif magic == 0xA1B2C3D4:
                endian, nano = "<", False
            else:
                raise ValueError(f"Unexpected pcap magic {hex(magic)} in {pf}")

            while True:
                ph = f.read(16)
                if len(ph) < 16:
                    break
                ts, frac, cap, orig = struct.unpack(endian + "IIII", ph)
                pkt = f.read(cap)
                if len(pkt) < cap:
                    break
                ts_ns = ts * 1_000_000_000 + (frac if nano else frac * 1000)
                if ts_ns < start_ns or ts_ns > end_ns:
                    continue

                k = (ts_ns - start_ns) // seg_len_ns
                if k not in segments:
                    s_folder = os.path.join(seg_dir, f"seg_{k:03d}")
                    os.makedirs(s_folder, exist_ok=True)
                    p_path = os.path.join(s_folder, f"seg_{k:03d}.pcap")
                    fh = open(p_path, "wb")
                    fh.write(global_hdr)
                    segments[k] = {
                        "segment": f"seg_{k:03d}",
                        "index": k,
                        "dir": s_folder,
                        "pcap_path": p_path,
                        "fh": fh,
                        "n_frames": 0,
                        "bin_start_ns": start_ns + k * seg_len_ns,
                        "bin_end_ns": min(end_ns, start_ns + (k + 1) * seg_len_ns),
                        "first_pkt_ns": ts_ns,
                        "last_pkt_ns": ts_ns,
                    }
                rec = segments[k]
                rec["fh"].write(ph + pkt)
                rec["n_frames"] += 1
                rec["last_pkt_ns"] = ts_ns

    manifest = []
    for k in sorted(segments):
        rec = segments[k]
        rec["fh"].close()
        del rec["fh"]
        rec["actual_span_s"] = round((rec["last_pkt_ns"] - rec["first_pkt_ns"]) / 1e9, 6)
        manifest.append(rec)
    return manifest


if __name__ == "__main__":
    base_dir = sys.argv[1]
    out_seg_dir = sys.argv[2]
    seg_len = int(sys.argv[3]) if len(sys.argv) > 3 else 45
    ev_csv = os.path.join(base_dir, "events.csv")
    pcaps = sorted(glob.glob(os.path.join(base_dir, "ptp_*.pcap")))
    s_ns, e_ns = read_baseline_window(ev_csv)
    manifest = split_pcaps(pcaps, s_ns, e_ns, out_seg_dir, seg_len_s=seg_len)
    with open(os.path.join(out_seg_dir, "segments_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Split complete: {len(manifest)} segments ({sum(m['n_frames'] for m in manifest)} frames)")
