#!/usr/bin/env python3
"""Part 0 snapshot + Part 2 reuse checks (2a frozen tools, 2b PREV verification & rebuild, 2c injection_intervals)."""
from __future__ import annotations

import bisect
import collections
import csv
import gzip
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
PREV = ROOT / "11_AI_LAYER_2026-11-22"
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
FROZEN_DIR = OUT / "work" / "frozen"
FROZEN_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(OUT / "work"))
from ptp_features_v2 import CausalRunTracker, CORE_FEATURES_V2, CONTEXT_FEATURES_V2, extract_window_features_v2

sys.path.insert(0, str(PREV / "data" / "campaign" / "run"))
import randparams

D1_WINDOWS = [(14.0, 20.0), (20.0, 26.0), (26.0, 32.0), (32.0, 38.0), (38.0, 44.0)]
D1_WARMUP = [(2.0, 8.0), (8.0, 14.0)]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_root_excluding_out() -> None:
    print("[Snapshot] Hashing all files in ROOT outside OUT for V6...")
    files = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        if OUT in p.parents:
            continue
        rel = str(p.relative_to(ROOT))
        st = p.stat()
        files[rel] = {
            "size": st.st_size,
            "sha256": sha256_file(p),
        }
    (OUT / "work" / "pre_snapshot_v2.json").write_text(
        json.dumps({"created_utc": datetime.now(timezone.utc).isoformat(), "file_count": len(files), "files": files}, indent=2),
        encoding="utf-8",
    )
    print(f"[Snapshot] Recorded {len(files)} outside-OUT files.")


def check_frozen_tools_2a() -> None:
    print("[2a] Re-verifying frozen tools from PREV/results/frozen_check.csv...")
    prev_fc = pd.read_csv(PREV / "results" / "frozen_check.csv")
    out_rows = []
    copied = set()
    for _, row in prev_fc.iterrows():
        tname = row["tool_name"]
        src = Path(row["source_path"])
        exp_pre = row["expected_prefix"]
        actual = sha256_file(src) if src.exists() else "MISSING"
        match = actual.startswith(exp_pre)
        dst = FROZEN_DIR / tname
        if match and tname not in copied:
            shutil.copy2(src, dst)
            copied.add(tname)
        csha = sha256_file(dst) if dst.exists() else ""
        cmatch = (csha == actual) if match else False
        if not (match and cmatch):
            raise RuntimeError(f"2a hash mismatch for {tname} at {src}")
        out_rows.append({
            "tool_name": tname,
            "source_path": str(src),
            "expected_prefix": exp_pre,
            "actual_sha256": actual,
            "match": match,
            "copied_to": str(dst),
            "copied_sha256": csha,
            "copy_match": cmatch,
        })
    pd.DataFrame(out_rows).to_csv(OUT / "results" / "frozen_check.csv", index=False)
    print(f"[2a] Verified and copied {len(copied)} frozen tools ({len(out_rows)} rows).")


def verify_prev_data_hashes_2b() -> Dict[str, Any]:
    print("[2b] Verifying PREV D1/D2/D3/D4 hashes against PREV inventories & DATA_INVENTORY.md...")
    inv_md = (PREV / "report" / "DATA_INVENTORY.md").read_text(encoding="utf-8")

    d1_inv = pd.read_csv(PREV / "data" / "d1_inventory.csv")
    assert len(d1_inv) == 168 and d1_inv["deep_csv_sha256"].nunique() == 168
    for _, r in d1_inv.iterrows():
        p = PREV / "data" / "campaign" / r["run_id"] / r["deep_csv_name"]
        if sha256_file(p) != r["deep_csv_sha256"]:
            raise RuntimeError(f"D1 hash mismatch at {p}")

    d2_inv = pd.read_csv(PREV / "data" / "d2_inventory.csv")
    assert len(d2_inv) == 140 and d2_inv["deep_csv_sha256"].nunique() == 140
    for _, r in d2_inv.iterrows():
        p = PREV / "data" / "recovery" / r["run_id"] / "dn.deep.csv"
        if sha256_file(p) != r["deep_csv_sha256"]:
            raise RuntimeError(f"D2 hash mismatch at {p}")

    d3_inv = pd.read_csv(PREV / "data" / "d3_hw_inventory.csv")
    assert len(d3_inv) == 328
    seg_root = ROOT / "08_HARDWARE_LAB_2026-11-16" / "work" / "seg"
    for _, r in d3_inv.iterrows():
        gz = seg_root / r["seg_id"] / f"{r['seg_id']}.deep.csv.gz"
        if sha256_file(gz) != r["gz_sha256"]:
            raise RuntimeError(f"D3 hash mismatch at {gz}")

    d4_inv = pd.read_csv(PREV / "data" / "d4_inventory.csv")
    assert len(d4_inv) == 5
    for _, r in d4_inv.iterrows():
        p = PREV / "data" / "timesafe" / f"{r['session_id']}.deep.csv"
        if sha256_file(p) != r["deep_csv_sha256"]:
            raise RuntimeError(f"D4 hash mismatch at {p}")
        assert r["pcap_sha256"][:12] in inv_md, f"D4 PCAP hash {r['pcap_sha256']} missing in PREV DATA_INVENTORY.md"

    # Also copy PREV raw inventories & D4 file hashes for self-containment inside OUT/data
    for fname in ["d1_inventory.csv", "d2_inventory.csv", "d3_hw_inventory.csv", "d4_inventory.csv", "d4_file_hashes.csv"]:
        shutil.copy2(PREV / "data" / fname, OUT / "data" / fname)

    # Confirm PREV window tables must NOT be reused as-is because PREV contains time/offset/raw-count columns & is_active_win
    prev_w1 = pd.read_parquet(PREV / "data" / "windows_d1.parquet")
    removed_cols = [c for c in ("win_span_s", "origin_capture_diff_abs_max_s", "n_frames", "n_sync") if c in prev_w1.columns]
    audit = {
        "prev_d1_runs_verified": 168,
        "prev_d2_runs_verified": 140,
        "prev_d3_segs_verified": 328,
        "prev_d4_sessions_verified": 5,
        "prev_windows_reused_directly": False,
        "reason_windows_rebuilt": f"PREV windows contain disallowed time/length/offset/count features ({removed_cols}) and emitted hw_emul_ctxB; rebuilding clean time-offset-free fixed windows per 2b/3.4a using raw HW context only.",
    }
    print("[2b] All PREV extracted raw CSV hashes match 100%; rebuilding clean V2 window tables.")
    return audit


def load_rows(path: Path) -> Tuple[List[Dict[str, str]], List[int]]:
    with path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: int(r["capture_ts_ns"]))
    ts = [int(r["capture_ts_ns"]) for r in rows]
    return rows, ts


def load_rows_gz(path: Path) -> Tuple[List[Dict[str, str]], List[int]]:
    raw = gzip.decompress(path.read_bytes()).decode("utf-8")
    rows = list(csv.DictReader(raw.splitlines()))
    rows.sort(key=lambda r: int(r["capture_ts_ns"]))
    ts = [int(r["capture_ts_ns"]) for r in rows]
    return rows, ts


def slice_w(rows: List[Dict[str, str]], ts: List[int], a_ns: int, b_ns: int) -> List[Dict[str, str]]:
    i = bisect.bisect_left(ts, a_ns)
    j = bisect.bisect_left(ts, b_ns)
    return rows[i:j]


def get_injection_interval_2c(scenario: str, rep: int, rdir: Path, span_s: float) -> Tuple[Optional[float], Optional[float], str]:
    """Derive per-run injection interval [t_inj_start_s, t_inj_end_s] from logs and campaign scripts."""
    rp = randparams.params(rep)
    if scenario == "B_unplanned_failover":
        return None, None, "excluded (UNKNOWN B_unplanned_failover)"
    if not scenario.startswith(("A", "C")):
        return None, None, f"benign scenario ({scenario})"

    if scenario in ("A1_rogue_master", "A2_sync_spoof", "A5_dos_flood", "A8_rogue_bc"):
        t_start = float(max(5, 25 + int(rp["onset_jitter_s"])))
        t_end = float(span_s)
        return t_start, t_end, f"scenarios.sh sleep $(J 25) with randparams(rep={rep}).onset_jitter_s={rp['onset_jitter_s']}"

    if scenario == "A3_replay":
        t_wait = float(max(5, 20 + int(rp["onset_jitter_s"])))
        t_cap = float(rp["replay_count"]) / 133.0
        t_start = t_wait + t_cap + 5.0
        t_end = float(span_s)
        return round(t_start, 2), t_end, (
            f"scenarios.sh sleep $(J 20)={t_wait}s + tcpdump -c {rp['replay_count']} (~{t_cap:.1f}s) + sleep 5s"
        )

    if scenario == "C1_removal":
        inj_txt = (rdir / "inject.log").read_text(encoding="utf-8", errors="replace").strip()
        m = re.search(r"for\s+(\d+)s", inj_txt)
        if not m:
            raise RuntimeError(f"Could not parse blackhole duration from {rdir / 'inject.log'}: {inj_txt}")
        down_s = float(m.group(1))
        return 8.0, 8.0 + down_s, f"run_gap.sh sleep 8 + inject.log: '{inj_txt}'"

    if scenario in ("C2_malformed", "C3_wholesecond"):
        return 8.0, min(float(span_s), 40.0), "run_gap.sh DUR=40 sleep 8 REMAIN=32"

    raise RuntimeError(f"Unhandled scenario {scenario}")


def rebuild_d1_and_intervals() -> None:
    print("[2b/2c-D1] Rebuilding D1 fixed windows & recording per-run injection intervals...")
    d1_inv = pd.read_csv(OUT / "data" / "d1_inventory.csv")
    inj_rows = []
    win_rows = []
    seqs = []

    for _, meta in d1_inv.iterrows():
        rid = meta["run_id"]
        sc = meta["scenario"]
        rep = int(meta["rep"])
        rdir = PREV / "data" / "campaign" / rid
        ctx = json.loads((rdir / "context.json").read_text(encoding="utf-8"))
        rows, ts = load_rows(rdir / meta["deep_csv_name"])
        t0_ns, cap_end_ns = ts[0], ts[-1]
        span_s = (cap_end_ns - t0_ns) / 1e9

        t_inj_start, t_inj_end, inj_src = get_injection_interval_2c(sc, rep, rdir, span_s)

        # Warmup causal tracker over [2,8) and [8,14) strictly in order before [14,20)..[38,44)
        tracker = CausalRunTracker(ctx.get("gm_allowlist", []))
        for a_s, b_s in D1_WARMUP:
            a_ns = t0_ns + int(round(a_s * 1e9))
            b_ns = t0_ns + int(round(b_s * 1e9))
            sub = slice_w(rows, ts, a_ns, b_ns)
            extract_window_features_v2(sub, a_ns, b_ns, cap_end_ns, ctx, tracker=tracker)

        overlaps = []
        y_trains = []
        eligibles = []
        run_truth_bin = -1 if meta["truth_label"] == "UNKNOWN" else (1 if meta["truth_label"] == "ATTACK" else 0)

        for widx, (a_s, b_s) in enumerate(D1_WINDOWS):
            a_ns = t0_ns + int(round(a_s * 1e9))
            b_ns = t0_ns + int(round(b_s * 1e9))
            sub = slice_w(rows, ts, a_ns, b_ns)
            feats, seq_arr, id_meta = extract_window_features_v2(sub, a_ns, b_ns, cap_end_ns, ctx, tracker=tracker)

            if sc == "B_unplanned_failover":
                ov_s = 0.0
                train_el = False
                y_tr = -1
            elif not sc.startswith(("A", "C")):
                ov_s = 0.0
                train_el = True
                y_tr = 0
            else:
                ov_s = max(0.0, min(b_s, float(t_inj_end)) - max(a_s, float(t_inj_start)))
                if ov_s >= 1.5:
                    train_el = True
                    y_tr = 1
                else:
                    train_el = False
                    y_tr = -1  # Excluded non-overlapping attack-run window per 2c (never BENIGN!)

            overlaps.append(round(ov_s, 2))
            y_trains.append(y_tr)
            eligibles.append(train_el)

            wrec = {
                "dataset": "D1",
                "run_id": rid,
                "scenario": sc,
                "rep": rep,
                "design_id": meta["design_id"],
                "truth_label": meta["truth_label"],
                "y_run_bin": int(run_truth_bin),
                "y_train": int(y_tr),
                "train_eligible": bool(train_el),
                "overlap_s": round(ov_s, 3),
                "win_idx": widx,
                "id_meta_json": json.dumps(id_meta, separators=(",", ":")),
            }
            wrec.update(feats)
            win_rows.append(wrec)
            seqs.append(seq_arr)

        inj_rows.append({
            "run_id": rid,
            "scenario": sc,
            "rep": rep,
            "truth_label": meta["truth_label"],
            "span_s": round(span_s, 3),
            "t_inj_start_s": t_inj_start,
            "t_inj_end_s": t_inj_end,
            "interval_source": inj_src,
            "overlaps_w0_w4_s": json.dumps(overlaps),
            "train_eligible_w0_w4": json.dumps(eligibles),
            "y_train_w0_w4": json.dumps(y_trains),
            "n_train_windows": sum(1 for e in eligibles if e),
        })

    df_w = pd.DataFrame(win_rows)
    df_w.to_parquet(OUT / "data" / "windows_d1.parquet", index=False)
    np.savez_compressed(OUT / "data" / "seq_d1.npz", seq=np.stack(seqs, axis=0))
    df_inj = pd.DataFrame(inj_rows)
    df_inj.to_csv(OUT / "data" / "injection_intervals.csv", index=False)
    df_inj.to_csv(OUT / "results" / "injection_intervals.csv", index=False)
    print(f"[2b/2c-D1] Saved {len(df_w)} windows (train_eligible={int(df_w['train_eligible'].sum())}, seq={np.stack(seqs,axis=0).shape})")


def rebuild_d2() -> None:
    print("[2b-D2] Rebuilding D2 sliding windows with causal V2 features...")
    d2_inv = pd.read_csv(OUT / "data" / "d2_inventory.csv")
    prov_path = ROOT / "03_RECOVERY_LOOP_S-PLANE" / "code" / "provisioning.json"
    standby_id = json.loads(prov_path.read_text(encoding="utf-8")).get("standby_bc_identity", "020000fffe0000c5") if prov_path.exists() else "020000fffe0000c5"

    win_rows = []
    seqs = []
    for _, meta in d2_inv.iterrows():
        rid = meta["run_id"]
        rdir = PREV / "data" / "recovery" / rid
        base_ctx = json.loads((rdir / "context.json").read_text(encoding="utf-8"))
        state = json.loads((rdir / "state.json").read_text(encoding="utf-8"))
        timeline = json.loads((rdir / "timeline.json").read_text(encoding="utf-8"))
        rows, ts = load_rows(rdir / "dn.deep.csv")
        t0_cap_ns, cap_end_ns = ts[0], ts[-1]

        events = [json.loads(l) for l in (rdir / "loop.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        t_loop0 = events[0]["t_mono"] if events else timeline.get("t_start_mono", 0.0)
        offset_s = float(t_loop0) - float(timeline.get("t_start_mono", t_loop0))
        standby_act_t = next((float(ev.get("t_rel", 0.0)) for ev in events if ev.get("kind") == "act" and ev.get("action") == "ACTIVATE_STANDBY_BC"), None)
        eval_events = [ev for ev in events if ev.get("kind") == "eval"]

        base_live_ctx = {
            "gm_allowlist": list(base_ctx.get("gm_allowlist", [])),
            "provisioned_backup_gm": base_ctx.get("provisioned_backup_gm"),
            "expected_bc_identity": base_ctx.get("expected_bc_identity"),
            "expected_client_identities": list(base_ctx.get("expected_client_identities", [])),
            "expected_steps_removed_at_ru": base_ctx.get("expected_steps_removed_at_ru", 1),
            "maintenance_window_open": bool(state.get("maintenance_window_open", False)),
            "leap_window_open": False,
        }
        pr = state.get("planned_replacement")
        if pr:
            base_live_ctx["expected_bc_identity_secondary"] = pr["identity"]

        tracker = CausalRunTracker(base_ctx.get("gm_allowlist", []))
        for a_s, b_s in [(0.0, 6.0), (6.0, 12.0)]:
            a_ns = t0_cap_ns + int(round(a_s * 1e9))
            b_ns = t0_cap_ns + int(round(b_s * 1e9))
            extract_window_features_v2(slice_w(rows, ts, a_ns, b_ns), a_ns, b_ns, cap_end_ns, base_live_ctx, tracker=tracker)

        y_bin = -1 if meta["truth_label"] == "UNKNOWN" else (1 if meta["truth_label"] == "ATTACK" else 0)
        for widx, ev in enumerate(eval_events):
            t_rel_eval = float(ev["t_rel"])
            b_s = max(0.0, t_rel_eval + offset_s)
            a_s = max(0.0, b_s - 6.0)
            a_ns = t0_cap_ns + int(round(a_s * 1e9))
            b_ns = t0_cap_ns + int(round(b_s * 1e9))

            live_ctx = dict(base_live_ctx)
            if not pr and standby_act_t is not None and t_rel_eval >= standby_act_t:
                live_ctx["expected_bc_identity_secondary"] = standby_id

            sub = slice_w(rows, ts, a_ns, b_ns)
            feats, seq_arr, id_meta = extract_window_features_v2(sub, a_ns, b_ns, cap_end_ns, live_ctx, tracker=tracker)
            rec = {
                "dataset": "D2",
                "run_id": rid,
                "scenario": meta["scenario"],
                "rep": int(meta["rep"]),
                "arm": meta["arm"],
                "design_id": f"{meta['scenario']}__r{int(meta['rep'])}",
                "truth_label": meta["truth_label"],
                "y_run_bin": int(y_bin),
                "win_idx": widx,
                "loop_t_rel": t_rel_eval,
                "loop_verdict": ev.get("verdict", ""),
                "loop_hint": ev.get("hint") or "",
                "loop_n_violations": len(ev.get("violations") or {}),
                "id_meta_json": json.dumps(id_meta, separators=(",", ":")),
            }
            rec.update(feats)
            win_rows.append(rec)
            seqs.append(seq_arr)

    df = pd.DataFrame(win_rows)
    df.to_parquet(OUT / "data" / "windows_d2.parquet", index=False)
    np.savez_compressed(OUT / "data" / "seq_d2.npz", seq=np.stack(seqs, axis=0))
    print(f"[2b-D2] Saved {len(df)} windows across 140 runs.")


def rebuild_d3() -> None:
    print("[2b-D3] Rebuilding D3 328 HW segments using RAW lab context ONLY (no emulated_gm_identities)...")
    d3_inv = pd.read_csv(OUT / "data" / "d3_hw_inventory.csv")
    seg_root = ROOT / "08_HARDWARE_LAB_2026-11-16" / "work" / "seg"
    ctx_b = json.loads((PREV / "data" / "hw_baseline" / "context_b.json").read_text(encoding="utf-8"))
    # Enforce zero emulated_gm_identities per F4 and 3.3
    ctx_b["emulated_gm_identities"] = []
    (OUT / "data" / "context_hw_raw.json").write_text(json.dumps(ctx_b, indent=2), encoding="utf-8")

    win_rows = []
    seqs = []
    for _, meta in d3_inv.iterrows():
        sid = meta["seg_id"]
        rows, ts = load_rows_gz(seg_root / sid / f"{sid}.deep.csv.gz")
        t0_ns, cap_end_ns = ts[0], ts[-1]
        tracker = CausalRunTracker(ctx_b.get("gm_allowlist", []))
        for widx in range(7):
            a_ns = t0_ns + int(round(widx * 6.0 * 1e9))
            b_ns = t0_ns + int(round((widx + 1) * 6.0 * 1e9))
            sub = slice_w(rows, ts, a_ns, b_ns)
            feats, seq_arr, id_meta = extract_window_features_v2(sub, a_ns, b_ns, cap_end_ns, ctx_b, tracker=tracker)
            rec = {
                "dataset": "D3_HW",
                "run_id": sid,
                "scenario": "hw_baseline",
                "rep": int(sid.split("_")[1]),
                "design_id": f"hw_{sid}",
                "truth_label": "BENIGN",
                "y_run_bin": 0,
                "win_idx": widx,
                "id_meta_json": json.dumps(id_meta, separators=(",", ":")),
            }
            rec.update(feats)
            win_rows.append(rec)
            seqs.append(seq_arr)

    df = pd.DataFrame(win_rows)
    df.to_parquet(OUT / "data" / "windows_d3_hw.parquet", index=False)
    np.savez_compressed(OUT / "data" / "seq_d3_hw.npz", seq=np.stack(seqs, axis=0))
    print(f"[2b-D3] Saved {len(df)} windows across {len(d3_inv)} RAW HW segments.")


def rebuild_d4() -> None:
    print("[2b-D4] Rebuilding D4 5 TIMESAFE deduplicated sessions with V2 features...")
    d4_inv = pd.read_csv(OUT / "data" / "d4_inventory.csv")
    ts_dir = PREV / "data" / "timesafe"

    win_rows = []
    seqs = []
    for _, meta in d4_inv.iterrows():
        sid = meta["session_id"]
        ctx = json.loads((ts_dir / f"{sid}.context.json").read_text(encoding="utf-8"))
        with (ts_dir / f"{sid}.deep.csv").open("r", encoding="utf-8") as f:
            raw_rows = list(csv.DictReader(f))
        with (ts_dir / f"{sid}.labels.csv").open("r", encoding="utf-8") as f:
            raw_lbls = list(csv.DictReader(f))
        combined = []
        for r, lb in zip(raw_rows, raw_lbls):
            rc = dict(r)
            rc["_lbl"] = int(lb["label"])
            rc["_lbl_alt"] = int(lb["label_alt_s2"])
            combined.append(rc)
        combined.sort(key=lambda r: int(r["capture_ts_ns"]))
        ts_sorted = [int(r["capture_ts_ns"]) for r in combined]
        t0_ns, cap_end_ns = ts_sorted[0], ts_sorted[-1]
        span_s = (cap_end_ns - t0_ns) / 1e9
        n_wins = int(span_s // 6.0) + 1

        tracker = CausalRunTracker(ctx.get("gm_allowlist", []))
        for widx in range(n_wins):
            a_ns = t0_ns + int(round(widx * 6.0 * 1e9))
            b_ns = t0_ns + int(round((widx + 1) * 6.0 * 1e9))
            sub = slice_w(combined, ts_sorted, a_ns, b_ns)
            if not sub:
                continue
            y_raw = int(any(r["_lbl"] == 1 for r in sub))
            y_active = int(any(r["_lbl"] == 1 and r.get("message_type") in ("Announce", "Sync", "Follow_Up") for r in sub))
            y_alt_s2 = int(any(r["_lbl_alt"] == 1 for r in sub))
            feats, seq_arr, id_meta = extract_window_features_v2(sub, a_ns, b_ns, cap_end_ns, ctx, tracker=tracker)
            rec = {
                "dataset": "D4_TS",
                "run_id": sid,
                "scenario": sid,
                "rep": 0,
                "design_id": sid,
                "truth_label": "ATTACK" if y_active == 1 else "BENIGN",
                "y_run_bin": int(y_active),
                "y_raw": int(y_raw),
                "y_active": int(y_active),
                "y_alt_s2": int(y_alt_s2),
                "win_idx": widx,
                "id_meta_json": json.dumps(id_meta, separators=(",", ":")),
            }
            rec.update(feats)
            win_rows.append(rec)
            seqs.append(seq_arr)

    df = pd.DataFrame(win_rows)
    df.to_parquet(OUT / "data" / "windows_d4_ts.parquet", index=False)
    np.savez_compressed(OUT / "data" / "seq_d4_ts.npz", seq=np.stack(seqs, axis=0))
    print(f"[2b-D4] Saved {len(df)} windows (pos={int(df['y_active'].sum())}, neg={int((df['y_active']==0).sum())}).")


def main() -> None:
    snapshot_root_excluding_out()
    check_frozen_tools_2a()
    audit = verify_prev_data_hashes_2b()
    (OUT / "results" / "reuse_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    rebuild_d1_and_intervals()
    rebuild_d2()
    rebuild_d3()
    rebuild_d4()


if __name__ == "__main__":
    main()
