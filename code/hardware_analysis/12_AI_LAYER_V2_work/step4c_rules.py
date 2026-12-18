#!/usr/bin/env python3
"""Part 4c: Re-run rules v3, v4 (RAW lab context only), and base on D1, D3, D4 runs and 6s windows."""
from __future__ import annotations

import bisect
import csv
import gzip
import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
PREV = ROOT / "11_AI_LAYER_2026-11-22"
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
FROZEN_DIR = OUT / "work" / "frozen"

D1_WINDOWS = [(14.0, 20.0), (20.0, 26.0), (26.0, 32.0), (32.0, 38.0), (38.0, 44.0)]


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rule_base = load_mod("decision_rule", FROZEN_DIR / "decision_rule.py")
rule_v3 = load_mod("decision_rule_v3", FROZEN_DIR / "decision_rule_v3.py")
rule_v4 = load_mod("decision_rule_v4", FROZEN_DIR / "decision_rule_v4.py")
ptp_ext = load_mod("ptp_deep_extract", FROZEN_DIR / "ptp_deep_extract.py")


def eval_window(sub: List[Dict[str, str]], ctx: Dict[str, Any], tmp_csv: Path) -> Dict[str, str]:
    if not sub:
        return {
            "base_verdict": "UNKNOWN", "base_hint": "",
            "v3_verdict": "UNKNOWN", "v3_hint": "",
            "v4_raw_verdict": "UNKNOWN", "v4_raw_hint": "",
        }
    with tmp_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ptp_ext.COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sub)
    vb, hb, _, _ = rule_base.decide(str(tmp_csv), ctx)
    v3, h3, _, _ = rule_v3.decide_v2(str(tmp_csv), ctx)
    v4, h4, _, _ = rule_v4.decide_v2(str(tmp_csv), ctx)
    return {
        "base_verdict": vb, "base_hint": hb or "",
        "v3_verdict": v3, "v3_hint": h3 or "",
        "v4_raw_verdict": v4, "v4_raw_hint": h4 or "",
    }


def main() -> None:
    tmp_csv = OUT / "work" / "tmp_rules_v2.csv"

    # ---- D1 runs + 5 windows ----
    d1_inv = pd.read_csv(OUT / "data" / "d1_inventory.csv")
    d1_runs, d1_wins = [], []
    for _, meta in d1_inv.iterrows():
        rid = meta["run_id"]
        rdir = PREV / "data" / "campaign" / rid
        deep_csv = rdir / meta["deep_csv_name"]
        ctx = json.loads((rdir / "context.json").read_text(encoding="utf-8"))
        ctx["emulated_gm_identities"] = []  # Raw context

        vb, hb, _, _ = rule_base.decide(str(deep_csv), ctx)
        v3, h3, _, _ = rule_v3.decide_v2(str(deep_csv), ctx)
        v4, h4, _, _ = rule_v4.decide_v2(str(deep_csv), ctx)
        d1_runs.append({
            "run_id": rid, "scenario": meta["scenario"], "rep": int(meta["rep"]),
            "design_id": meta["design_id"], "truth_label": meta["truth_label"],
            "base_verdict": vb, "base_hint": hb or "",
            "v3_verdict": v3, "v3_hint": h3 or "",
            "v4_raw_verdict": v4, "v4_raw_hint": h4 or "",
        })

        with deep_csv.open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        rows.sort(key=lambda r: int(r["capture_ts_ns"]))
        ts = [int(r["capture_ts_ns"]) for r in rows]
        t0 = ts[0]
        for widx, (a_s, b_s) in enumerate(D1_WINDOWS):
            a_ns = t0 + int(round(a_s * 1e9))
            b_ns = t0 + int(round(b_s * 1e9))
            i, j = bisect.bisect_left(ts, a_ns), bisect.bisect_left(ts, b_ns)
            d1_wins.append({
                "run_id": rid, "scenario": meta["scenario"], "rep": int(meta["rep"]),
                "truth_label": meta["truth_label"], "win_idx": widx,
                **eval_window(rows[i:j], ctx, tmp_csv),
            })

    pd.DataFrame(d1_runs).to_csv(OUT / "results" / "rule_d1_runs.csv", index=False)
    pd.DataFrame(d1_wins).to_csv(OUT / "results" / "rule_d1_windows.csv", index=False)

    # ---- D3 HW segments + 7 windows (RAW lab context ONLY!) ----
    d3_inv = pd.read_csv(OUT / "data" / "d3_hw_inventory.csv")
    seg_root = ROOT / "08_HARDWARE_LAB_2026-11-16" / "work" / "seg"
    ctx_hw = json.loads((OUT / "data" / "context_hw_raw.json").read_text(encoding="utf-8"))
    d3_runs, d3_wins = [], []
    for _, meta in d3_inv.iterrows():
        sid = meta["seg_id"]
        raw = gzip.decompress((seg_root / sid / f"{sid}.deep.csv.gz").read_bytes()).decode("utf-8")
        rows = list(csv.DictReader(raw.splitlines()))
        rows.sort(key=lambda r: int(r["capture_ts_ns"]))
        tmp_seg = OUT / "work" / "tmp_hw_seg.csv"
        with tmp_seg.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=ptp_ext.COLUMNS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        vb, hb, _, _ = rule_base.decide(str(tmp_seg), ctx_hw)
        v3, h3, _, _ = rule_v3.decide_v2(str(tmp_seg), ctx_hw)
        v4, h4, _, _ = rule_v4.decide_v2(str(tmp_seg), ctx_hw)
        d3_runs.append({
            "run_id": sid, "rep": int(sid.split("_")[1]),
            "base_verdict": vb, "base_hint": hb or "",
            "v3_verdict": v3, "v3_hint": h3 or "",
            "v4_raw_verdict": v4, "v4_raw_hint": h4 or "",
        })
        ts = [int(r["capture_ts_ns"]) for r in rows]
        t0 = ts[0]
        for widx in range(7):
            i = bisect.bisect_left(ts, t0 + int(round(widx * 6.0 * 1e9)))
            j = bisect.bisect_left(ts, t0 + int(round((widx + 1) * 6.0 * 1e9)))
            d3_wins.append({"run_id": sid, "win_idx": widx, **eval_window(rows[i:j], ctx_hw, tmp_csv)})
    (OUT / "work" / "tmp_hw_seg.csv").unlink(missing_ok=True)
    pd.DataFrame(d3_runs).to_csv(OUT / "results" / "rule_d3_runs.csv", index=False)
    pd.DataFrame(d3_wins).to_csv(OUT / "results" / "rule_d3_windows.csv", index=False)

    # ---- D4 TIMESAFE windows ----
    d4_w = pd.read_parquet(OUT / "data" / "windows_d4_ts.parquet")
    ts_dir = PREV / "data" / "timesafe"
    d4_wins = []
    for sid, g in d4_w.groupby("run_id"):
        ctx = json.loads((ts_dir / f"{sid}.context.json").read_text(encoding="utf-8"))
        with (ts_dir / f"{sid}.deep.csv").open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        rows.sort(key=lambda r: int(r["capture_ts_ns"]))
        ts = [int(r["capture_ts_ns"]) for r in rows]
        t0 = ts[0]
        for _, wm in g.iterrows():
            widx = int(wm["win_idx"])
            i = bisect.bisect_left(ts, t0 + int(round(widx * 6.0 * 1e9)))
            j = bisect.bisect_left(ts, t0 + int(round((widx + 1) * 6.0 * 1e9)))
            d4_wins.append({
                "run_id": sid, "win_idx": widx,
                "y_active": int(wm["y_active"]), "y_raw": int(wm["y_raw"]),
                **eval_window(rows[i:j], ctx, tmp_csv),
            })
    tmp_csv.unlink(missing_ok=True)
    pd.DataFrame(d4_wins).to_csv(OUT / "results" / "rule_d4_windows.csv", index=False)

    df1r, df3r, df4w = pd.DataFrame(d1_runs), pd.DataFrame(d3_runs), pd.DataFrame(d4_wins)
    summary = {
        "d1_v3_per_scenario": {sc: g["v3_verdict"].value_counts().to_dict() for sc, g in df1r.groupby("scenario")},
        "d1_v4_raw_per_scenario": {sc: g["v4_raw_verdict"].value_counts().to_dict() for sc, g in df1r.groupby("scenario")},
        "d1_base_per_scenario": {sc: g["base_verdict"].value_counts().to_dict() for sc, g in df1r.groupby("scenario")},
        "d3_raw_run_counts": {
            "base": df3r["base_verdict"].value_counts().to_dict(),
            "v3": df3r["v3_verdict"].value_counts().to_dict(),
            "v4_raw": df3r["v4_raw_verdict"].value_counts().to_dict(),
        },
        "d4_win_v3": {str(y): g["v3_verdict"].value_counts().to_dict() for y, g in df4w.groupby("y_active")},
    }
    (OUT / "results" / "rule_reproduction.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("STEP_4C_RULES_OK", json.dumps({"d3_raw": summary["d3_raw_run_counts"], "d4": summary["d4_win_v3"]}))


if __name__ == "__main__":
    main()
