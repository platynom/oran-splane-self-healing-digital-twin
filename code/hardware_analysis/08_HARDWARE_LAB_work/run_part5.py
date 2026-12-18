#!/usr/bin/env python3
"""
run_part5.py - Split baseline PCAPs into 45s segments and score every segment
using the frozen ptp_deep_extract.py, decision_rule.py, and decision_rule_v3.py
under Context A (software-campaign context) and Context B (lab-provisioned context).
"""
import collections
import concurrent.futures
import csv
import datetime
import gzip
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys

ROOT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin"
OUT = os.path.join(ROOT, "08_HARDWARE_LAB_2026-11-16")
CAP_BASE = os.path.join(OUT, "raw", "capture", "oran_lab", "logs_baseline")
FROZEN = os.path.join(OUT, "work", "frozen")
SEG_ROOT = os.path.join(OUT, "work", "seg")
RESULTS = os.path.join(OUT, "results")

PYTHON_EXE = sys.executable

EXPECTED_FROZEN = {
    "ptp_deep_extract.py": "3e0fa9e9ba3a34bb56f26189705d60758ced0a0994a8486cbfe0f933715db780",
    "decision_rule.py": "c362e11072344161437aaae33b2902caf9bca57dfc33f653a9c2184edae8a985",
    "decision_rule_v3.py": "aa9417b701cc09dcf242a814cc136ce2acd561269389b7553618205997b7f330",
}

CONTEXT_A = {
    "scenario": "hw_baseline",
    "class": "healthy",
    "fault_id": "none",
    "gm_allowlist": ["020000fffe00000a", "020000fffe00000b"],
    "provisioned_backup_gm": "020000fffe00000b",
    "expected_bc_identity": "020000fffe000001",
    "expected_client_identities": ["020000fffe00000c", "020000fffe00000d", "020000fffe00000e"],
    "expected_steps_removed_at_ru": 1,
    "maintenance_window_open": False,
}

CONTEXT_B = {
    "scenario": "hw_baseline",
    "class": "healthy",
    "fault_id": "none",
    "gm_allowlist": ["2c58b9fffe943fba"],
    "provisioned_backup_gm": None,
    "expected_bc_identity": "2c58b9fffe943fba",
    "expected_client_identities": ["1c697afffecbdcd4"],
    "expected_steps_removed_at_ru": 0,
    "maintenance_window_open": False,
    "leap_window_open": False,
}


def sha256_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def wilson_ci(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 0.0, 0.0]
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) / n) + (z * z) / (4.0 * n * n))) / denom
    return [round(p, 6), round(max(0.0, center - half), 6), round(min(1.0, center + half), 6)]


def score_segment(seg_meta):
    sdir = seg_meta["dir"]
    seg_name = seg_meta["segment"]
    pcap_path = seg_meta["pcap_path"]
    deep_csv = os.path.join(sdir, f"{seg_name}.deep.csv")
    deep_gz = deep_csv + ".gz"

    extract_py = os.path.join(FROZEN, "ptp_deep_extract.py")
    rule_base_py = os.path.join(FROZEN, "decision_rule.py")
    rule_v3_py = os.path.join(FROZEN, "decision_rule_v3.py")

    # 1. Extract deep CSV
    subprocess.run([PYTHON_EXE, extract_py, pcap_path, deep_csv], check=True, capture_output=True, text=True)

    ctx_path = os.path.join(sdir, "context.json")
    dec_path = os.path.join(sdir, "decision.json")

    # 2. Score with Context A
    with open(ctx_path, "w", encoding="utf-8") as f:
        json.dump(CONTEXT_A, f, indent=2)
    subprocess.run([PYTHON_EXE, rule_base_py, sdir, deep_csv], check=True, capture_output=True, text=True)
    dec_a = json.load(open(dec_path, "r", encoding="utf-8"))
    shutil.copy2(dec_path, os.path.join(sdir, "decision_ctxA.json"))

    r_v3_a = subprocess.run([PYTHON_EXE, rule_v3_py, sdir, deep_csv], check=True, capture_output=True, text=True)
    v3_a = json.loads(r_v3_a.stdout)
    with open(os.path.join(sdir, "decision_v3_ctxA.json"), "w", encoding="utf-8") as f:
        f.write(r_v3_a.stdout)

    # 3. Score with Context B (kept as canonical context.json, decision.json, decision_v3.json)
    with open(ctx_path, "w", encoding="utf-8") as f:
        json.dump(CONTEXT_B, f, indent=2)
    subprocess.run([PYTHON_EXE, rule_base_py, sdir, deep_csv], check=True, capture_output=True, text=True)
    dec_b = json.load(open(dec_path, "r", encoding="utf-8"))

    r_v3_b = subprocess.run([PYTHON_EXE, rule_v3_py, sdir, deep_csv], check=True, capture_output=True, text=True)
    v3_b = json.loads(r_v3_b.stdout)
    with open(os.path.join(sdir, "decision_v3.json"), "w", encoding="utf-8") as f:
        f.write(r_v3_b.stdout)

    # 4. Gzip deep CSV and remove uncompressed CSV and temp segment PCAP
    with open(deep_csv, "rb") as f_in, gzip.open(deep_gz, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out)
    os.remove(deep_csv)
    os.remove(pcap_path)

    return {
        "segment": seg_name,
        "index": seg_meta["index"],
        "start_time_epoch": round(seg_meta["first_pkt_ns"] / 1e9, 6),
        "start_time_utc": datetime.datetime.fromtimestamp(
            seg_meta["first_pkt_ns"] / 1e9, datetime.timezone.utc
        ).isoformat(),
        "end_time_epoch": round(seg_meta["last_pkt_ns"] / 1e9, 6),
        "actual_span_s": seg_meta["actual_span_s"],
        "n_frames": seg_meta["n_frames"],
        "ctxA_base_verdict": dec_a["verdict"],
        "ctxA_base_hint": dec_a.get("fault_hint") or "",
        "ctxA_base_reasons": "; ".join(dec_a.get("reasons", [])),
        "ctxA_v3_verdict": v3_a["verdict"],
        "ctxA_v3_hint": v3_a.get("hint") or "",
        "ctxA_v3_reasons": "; ".join(v3_a.get("reasons", [])),
        "ctxB_base_verdict": dec_b["verdict"],
        "ctxB_base_hint": dec_b.get("fault_hint") or "",
        "ctxB_base_reasons": "; ".join(dec_b.get("reasons", [])),
        "ctxB_v3_verdict": v3_b["verdict"],
        "ctxB_v3_hint": v3_b.get("hint") or "",
        "ctxB_v3_reasons": "; ".join(v3_b.get("reasons", [])),
    }


def summarize_subset(rows):
    n = len(rows)
    out = {"n_segments": n}
    for ctx_label, prefix in [("context_A", "ctxA"), ("context_B", "ctxB")]:
        out[ctx_label] = {}
        for rule_label, rkey in [("base_rule", "base"), ("v3_rule", "v3")]:
            verdicts = collections.Counter(r[f"{prefix}_{rkey}_verdict"] for r in rows)
            hints = collections.Counter((r[f"{prefix}_{rkey}_hint"] or "NONE") for r in rows)
            n_attack = verdicts.get("ATTACK", 0)
            est, lo, hi = wilson_ci(n_attack, n)
            out[ctx_label][rule_label] = {
                "BENIGN": verdicts.get("BENIGN", 0),
                "ATTACK": n_attack,
                "UNKNOWN": verdicts.get("UNKNOWN", 0),
                "false_alarm_rate": est,
                "wilson_95_ci": [lo, hi],
                "hints": dict(hints),
            }
    return out


def main():
    # Verify frozen tools before running
    for fn, exp in EXPECTED_FROZEN.items():
        actual = sha256_file(os.path.join(FROZEN, fn))
        assert actual == exp, f"Frozen tool hash mismatch for {fn}: {actual} vs {exp}"
    print("Frozen tools verified pre-run.")

    # Run split_pcap.py
    if os.path.exists(SEG_ROOT):
        shutil.rmtree(SEG_ROOT)
    split_py = os.path.join(OUT, "work", "split_pcap.py")
    subprocess.run([PYTHON_EXE, split_py, CAP_BASE, SEG_ROOT, "45"], check=True)
    manifest = json.load(open(os.path.join(SEG_ROOT, "segments_manifest.json"), "r", encoding="utf-8"))
    print(f"Scoring {len(manifest)} segments across Context A & Context B...")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(score_segment, manifest):
            results.append(res)
            if len(results) % 50 == 0:
                print(f"  scored {len(results)}/{len(manifest)}...")
    results.sort(key=lambda r: r["index"])

    # Write rule_on_hw_baseline.csv
    csv_path = os.path.join(RESULTS, "rule_on_hw_baseline.csv")
    fieldnames = [
        "segment",
        "start_time_epoch",
        "start_time_utc",
        "end_time_epoch",
        "actual_span_s",
        "n_frames",
        "ctxA_base_verdict",
        "ctxA_base_hint",
        "ctxA_v3_verdict",
        "ctxA_v3_hint",
        "ctxA_v3_reasons",
        "ctxB_base_verdict",
        "ctxB_base_hint",
        "ctxB_v3_verdict",
        "ctxB_v3_hint",
        "ctxB_v3_reasons",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)

    # Also build summaries for all 328, full-45s 327, and slave-window-timestamp subset (07:28:02Z..11:28:23Z)
    full_only = [r for r in results if r["actual_span_s"] >= 44.0]
    slave_window_subset = [r for r in results if r["start_time_epoch"] >= 1794814082.894496]

    summary = {
        "evidence_label": "MEASURED-HW",
        "context_B_adaptation_note": "INFERRED: lab has no boundary clock; GM identity 2c58b9fffe943fba is also entered as expected_bc_identity with expected_steps_removed_at_ru=0.",
        "all_segments_in_capture_baseline_window": summarize_subset(results),
        "full_45s_segments_only": summarize_subset(full_only),
        "note_slave_events_timestamp_subset": {
            "count": len(slave_window_subset),
            "summary": summarize_subset(slave_window_subset),
        },
        "context_B_non_benign_or_unexpected_clauses": {
            "base_rule_non_benign_segments": [r["segment"] for r in results if r["ctxB_base_verdict"] != "BENIGN"],
            "v3_rule_hints_observed": dict(collections.Counter(r["ctxB_v3_hint"] or "NONE" for r in results)),
            "v3_rule_unique_reasons": sorted({r["ctxB_v3_reasons"] for r in results}),
        },
    }

    with open(os.path.join(RESULTS, "rule_on_hw_baseline_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Verify frozen tools post-run
    for fn, exp in EXPECTED_FROZEN.items():
        actual = sha256_file(os.path.join(FROZEN, fn))
        assert actual == exp, f"Post-run frozen tool hash mismatch for {fn}"

    print("Part 5 scoring summary (all segments):", json.dumps(summary["all_segments_in_capture_baseline_window"], indent=2))
    print("Context B base rule non-benign:", summary["context_B_non_benign_or_unexpected_clauses"]["base_rule_non_benign_segments"])
    print("Context B v3 hints:", summary["context_B_non_benign_or_unexpected_clauses"]["v3_rule_hints_observed"])


if __name__ == "__main__":
    main()
