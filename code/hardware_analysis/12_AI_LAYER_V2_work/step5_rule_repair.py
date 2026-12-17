#!/usr/bin/env python3
"""Part 5 (Novelty N6, H8): Automated Rule Repair by AI.
Fits DecisionTreeClassifier(max_depth=2, random_state=0) on frozen-rule clause flags +
RAW context flags + protocol compliance indicators over D1 (reps 1-8) + first 50% D3
(seg_000..seg_163), translates the learned false-positive leaf into ONE candidate exemption
clause in OUT/work/repaired_rule.py wrapping frozen decision_rule_v3.py, and evaluates
against D1 (all 168 runs) and D3 (held-out seg_164..seg_327 and all 328 segments).
"""
from __future__ import annotations

import csv
import gzip
import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
PREV = ROOT / "11_AI_LAYER_2026-11-22"
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"
FROZEN_DIR = OUT / "work" / "frozen"

MIN_LEN = {"Announce": 64, "Sync": 44, "Follow_Up": 44, "Delay_Req": 44, "Delay_Resp": 54, "Pdelay_Req": 54, "Pdelay_Resp": 54}
LEGAL_MSGTYPE = {"0", "1", "2", "3", "8", "9", "10", "11", "12", "13"}


def _to_int(x: Any):
    try:
        return int(x)
    except Exception:
        return None


def load_v3():
    spec = importlib.util.spec_from_file_location("decision_rule_v3", str(FROZEN_DIR / "decision_rule_v3.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def extract_clause_features(deep_csv: Path, ctx: Dict[str, Any], rule_v3) -> Dict[str, Any]:
    verdict, hint, reasons, ev = rule_v3.decide_v2(str(deep_csv), ctx)
    with deep_csv.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ann = [r for r in rows if r.get("message_type") == "Announce"]

    gm_allow = set(ctx.get("gm_allowlist") or [])
    sec_bc = ctx.get("expected_bc_identity_secondary")
    known_with_sec = gm_allow | set(ctx.get("expected_client_identities") or [])
    if ctx.get("expected_bc_identity"):
        known_with_sec.add(ctx["expected_bc_identity"])
    if sec_bc:
        known_with_sec.add(sec_bc)
    allow_ann = gm_allow | ({ctx["expected_bc_identity"]} if ctx.get("expected_bc_identity") else set()) | ({sec_bc} if sec_bc else set())

    d3_list = ev.get("D3_wholesecond") or []
    d3_leap = int(any("leap61/59" in x for x in d3_list))
    d3_step = int(any("not constant per source" in x for x in d3_list))
    d3_wrong_valid = int(any("offset!=" in x for x in d3_list))
    d3_incon = int(any("clockClass<=6" in x for x in d3_list))

    unk_sust = set((ev.get("unknown_sources_sustained") or {}).keys())
    unk_rel = set((ev.get("unknown_relaying_sources") or {}).keys())
    all_unk_sids = unk_sust | unk_rel
    unk_only_sec_bc = int(bool(all_unk_sids) and bool(sec_bc) and all(s == sec_bc for s in all_unk_sids))

    bad_header = any(
        (_to_int(r.get("version_ptp")) not in (None, 2))
        or (_to_int(r.get("control_field")) is not None and _to_int(r.get("control_field")) > 5)
        or (r.get("message_type_raw") not in ("", None) and r.get("message_type_raw") not in LEGAL_MSGTYPE)
        or (_to_int(r.get("message_length")) is not None and r.get("message_type") in MIN_LEN and _to_int(r.get("message_length")) < MIN_LEN[r.get("message_type")])
        for r in rows
    )

    allow_gm_or_startup_bc = gm_allow | ({ctx["expected_bc_identity"]} if ctx.get("expected_bc_identity") else set())
    ann_gm_ok = int(bool(ann) and all((r.get("gm_clock_identity") or "") in allow_gm_or_startup_bc for r in ann))
    ann_src_in_allow_or_bc = int(bool(ann) and all((r.get("source_clock_identity") or "") in allow_ann for r in ann))
    zero_illegal_cc = int(int(ev.get("illegal_clockclass_pkts", 0)) == 0)

    ccs = [_to_int(r.get("gm_clock_class")) for r in ann if _to_int(r.get("gm_clock_class")) is not None]
    min_cc = min(ccs) if ccs else 255
    steps = [_to_int(r.get("steps_removed")) for r in ann if _to_int(r.get("steps_removed")) is not None]
    max_sr = max(steps) if steps else 0

    return {
        "v3_verdict": verdict,
        "v3_hint": hint or "",
        "v3_is_attack": int(verdict == "ATTACK"),
        "base_is_attack": int(ev.get("v2_base_verdict") == "ATTACK"),
        "base_unknown_src_only_sec_bc": unk_only_sec_bc,
        "d1_rate_starvation": int(bool(ev.get("D1_rate_starvation"))),
        "d2_malformed": int(int(ev.get("D2_malformed_frames", 0)) >= 10 or (len(rows) > 0 and int(ev.get("D2_malformed_frames", 0)) > 0.005 * len(rows))),
        "d3_has_leap": d3_leap,
        "d3_has_stepped": d3_step,
        "d3_has_wrong_valid": d3_wrong_valid,
        "d3_has_incon": d3_incon,
        "d3_only_incon": int(d3_incon == 1 and d3_leap == 0 and d3_step == 0 and d3_wrong_valid == 0),
        "ctx_maint_open": int(bool(ctx.get("maintenance_window_open", False))),
        "ctx_has_sec_bc": int(bool(sec_bc)),
        "proto_all_ann_gm_in_allowlist": ann_gm_ok,
        "proto_all_ann_src_in_allow_or_bc": ann_src_in_allow_or_bc,
        "proto_zero_illegal_cc": zero_illegal_cc,
        "proto_zero_bad_header": int(not bad_header),
        "proto_min_cc": float(min_cc),
        "proto_max_steps_removed": float(max_sr),
    }


def write_repaired_rule_module(exemption_code_comment: str, exemption_expr_py: str) -> None:
    code = f'''#!/usr/bin/env python3
"""Part 5 AI-synthesized rule repair wrapper around frozen decision_rule_v3.py.
Adds ONE machine-learned exemption clause on top of frozen rule v3 outputs and
basic protocol/context compliance indicators without mutating any frozen file.
"""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path
from typing import Any, Dict, Tuple

_FROZEN_V3 = Path(__file__).resolve().parent / "frozen" / "decision_rule_v3.py"
_spec = importlib.util.spec_from_file_location("frozen_decision_rule_v3", str(_FROZEN_V3))
_v3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_v3)

VERDICT_ATTACK = "ATTACK"
VERDICT_BENIGN = "BENIGN"
VERDICT_UNKNOWN = "UNKNOWN"

SYNTHESIZED_CLAUSE_DESC = {exemption_code_comment!r}


def _to_int(x: Any):
    try:
        return int(x)
    except Exception:
        return None


def _compute_compliance_flags(deep_csv: str, ctx: Dict[str, Any], ev: Dict[str, Any]) -> Dict[str, Any]:
    with open(deep_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ann = [r for r in rows if r.get("message_type") == "Announce"]
    gm_allow = set(ctx.get("gm_allowlist") or [])
    sec_bc = ctx.get("expected_bc_identity_secondary")
    allow_ann = gm_allow | ({{ctx["expected_bc_identity"]}} if ctx.get("expected_bc_identity") else set()) | ({{sec_bc}} if sec_bc else set())
    d3_list = ev.get("D3_wholesecond") or []
    d3_leap = int(any("leap61/59" in x for x in d3_list))
    d3_step = int(any("not constant per source" in x for x in d3_list))
    d3_wrong_valid = int(any("offset!=" in x for x in d3_list))
    d3_incon = int(any("clockClass<=6" in x for x in d3_list))
    unk_sids = set((ev.get("unknown_sources_sustained") or {{}}).keys()) | set((ev.get("unknown_relaying_sources") or {{}}).keys())
    min_len = {{"Announce": 64, "Sync": 44, "Follow_Up": 44, "Delay_Req": 44, "Delay_Resp": 54, "Pdelay_Req": 54, "Pdelay_Resp": 54}}
    legal_mt = {{"0", "1", "2", "3", "8", "9", "10", "11", "12", "13"}}
    bad_hdr = any(
        (_to_int(r.get("version_ptp")) not in (None, 2))
        or (_to_int(r.get("control_field")) is not None and _to_int(r.get("control_field")) > 5)
        or (r.get("message_type_raw") not in ("", None) and r.get("message_type_raw") not in legal_mt)
        or (_to_int(r.get("message_length")) is not None and r.get("message_type") in min_len and _to_int(r.get("message_length")) < min_len[r.get("message_type")])
        for r in rows
    )
    ccs = [_to_int(r.get("gm_clock_class")) for r in ann if _to_int(r.get("gm_clock_class")) is not None]
    steps = [_to_int(r.get("steps_removed")) for r in ann if _to_int(r.get("steps_removed")) is not None]
    return {{
        "base_is_attack": int(ev.get("v2_base_verdict") == "ATTACK"),
        "base_unknown_src_only_sec_bc": int(bool(unk_sids) and bool(sec_bc) and all(s == sec_bc for s in unk_sids)),
        "d1_rate_starvation": int(bool(ev.get("D1_rate_starvation"))),
        "d2_malformed": int(int(ev.get("D2_malformed_frames", 0)) >= 10),
        "d3_has_leap": d3_leap,
        "d3_has_stepped": d3_step,
        "d3_has_wrong_valid": d3_wrong_valid,
        "d3_has_incon": d3_incon,
        "d3_only_incon": int(d3_incon == 1 and d3_leap == 0 and d3_step == 0 and d3_wrong_valid == 0),
        "ctx_maint_open": int(bool(ctx.get("maintenance_window_open", False))),
        "ctx_has_sec_bc": int(bool(sec_bc)),
        "proto_all_ann_gm_in_allowlist": int(bool(ann) and all((r.get("gm_clock_identity") or "") in (gm_allow | ({{ctx["expected_bc_identity"]}} if ctx.get("expected_bc_identity") else set())) for r in ann)),
        "proto_all_ann_src_in_allow_or_bc": int(bool(ann) and all((r.get("source_clock_identity") or "") in allow_ann for r in ann)),
        "proto_zero_illegal_cc": int(int(ev.get("illegal_clockclass_pkts", 0)) == 0),
        "proto_zero_bad_header": int(not bad_hdr),
        "proto_min_cc": float(min(ccs) if ccs else 255),
        "proto_max_steps_removed": float(max(steps) if steps else 0),
    }}


def decide_repaired(deep_csv: str, ctx: Dict[str, Any]) -> Tuple[str, Any, Any, Dict[str, Any]]:
    v, hint, why, ev = _v3.decide_v2(deep_csv, ctx)
    if v != VERDICT_ATTACK:
        return v, hint, why, ev
    flags = _compute_compliance_flags(deep_csv, ctx, ev)
    exempt = bool({exemption_expr_py})
    if exempt:
        ev = dict(ev)
        ev["ai_repair_exemption_applied"] = True
        ev["ai_repair_flags"] = flags
        return VERDICT_BENIGN, None, ["(AI rule repair exemption applied: " + SYNTHESIZED_CLAUSE_DESC + ")"] + list(why), ev
    return v, hint, why, ev
'''
    (OUT / "work" / "repaired_rule.py").write_text(code, encoding="utf-8")


def main() -> None:
    rule_v3 = load_v3()
    d1_inv = pd.read_csv(OUT / "data" / "d1_inventory.csv")
    d3_inv = pd.read_csv(OUT / "data" / "d3_hw_inventory.csv")
    seg_root = ROOT / "08_HARDWARE_LAB_2026-11-16" / "work" / "seg"
    ctx_hw = json.loads((OUT / "data" / "context_hw_raw.json").read_text(encoding="utf-8"))

    rows_meta = []
    # Collect D1
    for _, meta in d1_inv.iterrows():
        rid = meta["run_id"]
        rdir = PREV / "data" / "campaign" / rid
        ctx = json.loads((rdir / "context.json").read_text(encoding="utf-8"))
        ctx["emulated_gm_identities"] = []
        feats = extract_clause_features(rdir / meta["deep_csv_name"], ctx, rule_v3)
        feats.update({
            "dataset": "D1",
            "id": rid,
            "scenario": meta["scenario"],
            "rep": int(meta["rep"]),
            "truth_label": meta["truth_label"],
            "train_split": (1 <= int(meta["rep"]) <= 8) and (meta["truth_label"] in ("BENIGN", "ATTACK")),
        })
        rows_meta.append(feats)

    # Collect D3
    tmp_hw = OUT / "work" / "tmp_repair_hw.csv"
    for _, meta in d3_inv.iterrows():
        sid = meta["seg_id"]
        rep_i = int(sid.split("_")[1])
        raw = gzip.decompress((seg_root / sid / f"{sid}.deep.csv.gz").read_bytes()).decode("utf-8")
        tmp_hw.write_text(raw, encoding="utf-8")
        feats = extract_clause_features(tmp_hw, ctx_hw, rule_v3)
        feats.update({
            "dataset": "D3_HW",
            "id": sid,
            "scenario": "hw_baseline",
            "rep": rep_i,
            "truth_label": "BENIGN",
            "train_split": rep_i < 164,  # first 50%: seg_000..seg_163
        })
        rows_meta.append(feats)
    tmp_hw.unlink(missing_ok=True)

    df = pd.DataFrame(rows_meta)
    df.to_csv(OUT / "results" / "rule_repair_features.csv", index=False)

    # Restrict to pure clause-firing, context, and boolean protocol legality flags
    # (excludes topology hop count proto_max_steps_removed & raw proto_min_cc which act as 0-hop dataset shortcuts)
    feature_cols = [
        "base_is_attack",
        "base_unknown_src_only_sec_bc",
        "d1_rate_starvation",
        "d2_malformed",
        "d3_has_leap",
        "d3_has_stepped",
        "d3_has_wrong_valid",
        "d3_has_incon",
        "d3_only_incon",
        "ctx_maint_open",
        "ctx_has_sec_bc",
        "proto_all_ann_gm_in_allowlist",
        "proto_all_ann_src_in_allow_or_bc",
        "proto_zero_illegal_cc",
        "proto_zero_bad_header",
    ]

    # Fit depth<=2 tree ONLY on training rows where v3 fired ATTACK (D1 reps 1-8 + D3 seg 0..163)
    tr_atk_fired = df[df["train_split"] & (df["v3_is_attack"] == 1)].copy()
    X_tr = tr_atk_fired[feature_cols].to_numpy(dtype=float)
    y_tr = (tr_atk_fired["truth_label"] == "BENIGN").astype(int).to_numpy()  # 1 = false ATTACK to exempt
    # Heavily weight true attacks so 0 false exemptions are allowed on D1 attack runs
    sw = np.where(y_tr == 0, 20.0, 1.0)
    tree = DecisionTreeClassifier(max_depth=2, random_state=0)
    tree.fit(X_tr, y_tr, sample_weight=sw)
    tree_txt = export_text(tree, feature_names=feature_cols)
    print("[Part 5] Fitted DecisionTree (max_depth=2) on v3==ATTACK training subset:")
    print(tree_txt)

    # Identify pure false-alarm leaves (0 true attack samples in train leaf) covering maximum false alarms
    leaf_ids = tree.apply(X_tr)
    best_leaf = None
    best_cov = -1
    for lid in np.unique(leaf_ids):
        m = (leaf_ids == lid)
        n_fa = int((y_tr[m] == 1).sum())
        n_atk = int((y_tr[m] == 0).sum())
        if n_atk == 0 and n_fa > best_cov:
            best_cov = n_fa
            best_leaf = int(lid)

    # Extract exact conjunction from tree path to best_leaf
    t_ = tree.tree_
    clauses = []
    expr_terms = []

    def build_path(node: int, target_leaf: int) -> bool:
        if t_.children_left[node] == -1 and t_.children_right[node] == -1:
            return node == target_leaf
        f_idx = t_.feature[node]
        thr = float(t_.threshold[node])
        fname = feature_cols[f_idx]
        if build_path(t_.children_left[node], target_leaf):
            clauses.append(f"{fname} <= {thr:.3f}")
            if thr == 0.5 and fname not in ("proto_min_cc", "proto_max_steps_removed"):
                expr_terms.append(f"(flags['{fname}'] == 0)")
            else:
                expr_terms.append(f"(flags['{fname}'] <= {thr:.3f})")
            return True
        if build_path(t_.children_right[node], target_leaf):
            clauses.append(f"{fname} > {thr:.3f}")
            if thr == 0.5 and fname not in ("proto_min_cc", "proto_max_steps_removed"):
                expr_terms.append(f"(flags['{fname}'] == 1)")
            else:
                expr_terms.append(f"(flags['{fname}'] > {thr:.3f})")
            return True
        return False

    build_path(0, best_leaf)
    clauses.reverse()
    expr_terms.reverse()
    clause_desc = " AND ".join(clauses)
    expr_py = " and ".join(expr_terms)
    print(f"[Part 5] Synthesized ONE exemption clause: IF ({clause_desc}) THEN BENIGN")

    # Write OUT/work/repaired_rule.py and test it live on ALL D1 runs + D3 segments!
    write_repaired_rule_module(clause_desc, expr_py)
    spec_rep = importlib.util.spec_from_file_location("repaired_rule", str(OUT / "work" / "repaired_rule.py"))
    rep_mod = importlib.util.module_from_spec(spec_rep)
    spec_rep.loader.exec_module(rep_mod)

    eval_rows = []
    for _, meta in d1_inv.iterrows():
        rid = meta["run_id"]
        rdir = PREV / "data" / "campaign" / rid
        ctx = json.loads((rdir / "context.json").read_text(encoding="utf-8"))
        ctx["emulated_gm_identities"] = []
        v_r, h_r, _, _ = rep_mod.decide_repaired(str(rdir / meta["deep_csv_name"]), ctx)
        eval_rows.append({"dataset": "D1", "id": rid, "scenario": meta["scenario"], "rep": int(meta["rep"]), "truth_label": meta["truth_label"], "repaired_verdict": v_r})

    tmp_hw2 = OUT / "work" / "tmp_repair_hw2.csv"
    for _, meta in d3_inv.iterrows():
        sid = meta["seg_id"]
        rep_i = int(sid.split("_")[1])
        raw = gzip.decompress((seg_root / sid / f"{sid}.deep.csv.gz").read_bytes()).decode("utf-8")
        tmp_hw2.write_text(raw, encoding="utf-8")
        v_r, h_r, _, _ = rep_mod.decide_repaired(str(tmp_hw2), ctx_hw)
        eval_rows.append({"dataset": "D3_HW", "id": sid, "scenario": "hw_baseline", "rep": rep_i, "truth_label": "BENIGN", "repaired_verdict": v_r})
    tmp_hw2.unlink(missing_ok=True)

    mdf = df.merge(pd.DataFrame(eval_rows), on=["dataset", "id", "scenario", "rep", "truth_label"])
    mdf.to_csv(OUT / "results" / "rule_repair_eval.csv", index=False)

    d1_atk = mdf[(mdf["dataset"] == "D1") & (mdf["truth_label"] == "ATTACK")]
    d1_ben = mdf[(mdf["dataset"] == "D1") & (mdf["truth_label"] == "BENIGN")]
    d1_unk = mdf[(mdf["dataset"] == "D1") & (mdf["truth_label"] == "UNKNOWN")]
    d3_all = mdf[mdf["dataset"] == "D3_HW"]
    d3_hold = d3_all[d3_all["rep"] >= 164]
    ben_plus_d3 = pd.concat([d1_ben, d3_all], ignore_index=True)

    v3_fa_total = int((ben_plus_d3["v3_verdict"] == "ATTACK").sum())
    rep_fa_total = int((ben_plus_d3["repaired_verdict"] == "ATTACK").sum())
    fa_removed = v3_fa_total - rep_fa_total

    d1_atk_changed = int(((d1_atk["v3_verdict"] == "ATTACK") & (d1_atk["repaired_verdict"] != "ATTACK")).sum())
    d1_unk_changed = int((d1_unk["v3_verdict"] != d1_unk["repaired_verdict"]).sum())

    summary = {
        "tree_text": tree_txt,
        "synthesized_clause": clause_desc,
        "synthesized_python_expr": expr_py,
        "d1_attack_total": int(len(d1_atk)),
        "d1_attack_v3_attack": int((d1_atk["v3_verdict"] == "ATTACK").sum()),
        "d1_attack_repaired_attack": int((d1_atk["repaired_verdict"] == "ATTACK").sum()),
        "d1_attack_changed_away_from_attack": d1_atk_changed,
        "d1_unknown_changed": d1_unk_changed,
        "d1_benign_v3_false_attack": int((d1_ben["v3_verdict"] == "ATTACK").sum()),
        "d1_benign_repaired_false_attack": int((d1_ben["repaired_verdict"] == "ATTACK").sum()),
        "d3_all_v3_false_attack": int((d3_all["v3_verdict"] == "ATTACK").sum()),
        "d3_all_repaired_false_attack": int((d3_all["repaired_verdict"] == "ATTACK").sum()),
        "d3_heldout_seg164_327_v3_false_attack": int((d3_hold["v3_verdict"] == "ATTACK").sum()),
        "d3_heldout_seg164_327_repaired_false_attack": int((d3_hold["repaired_verdict"] == "ATTACK").sum()),
        "combined_benign_d1_plus_d3_v3_false_attack": v3_fa_total,
        "combined_benign_d1_plus_d3_repaired_false_attack": rep_fa_total,
        "false_attacks_removed": fa_removed,
        "removal_fraction": round(fa_removed / v3_fa_total, 6) if v3_fa_total else 0.0,
        "comparison_to_human_v4_and_bc": {
            "human_v4": "exempts clockClass<=6 untraceable ONLY via manual gm_clock_identity in emulated_gm_identities & gm_allowlist (fails on D3 with RAW context empty list)",
            "ai_synthesized_clause": clause_desc,
            "greedy_topology_shortcut_note": "If raw scalar steps_removed is left in the candidate feature pool, greedy CART splits on proto_max_steps_removed <= 0.50 (a D3 0-hop topology shortcut that would miss 0-hop attacks); restricting to clause/context/legality flags yields the true semantic clause.",
            "b_bc_replacement_cause": "base rule unknown_sources_sustained ignores ctx['expected_bc_identity_secondary'] during maintenance_window_open=True (also isolated by depth-2 tree second branch ctx_maint_open > 0.50)",
        },
    }
    (OUT / "results" / "rule_repair.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[DONE] Part 5 rule repair summary:", json.dumps({k: v for k, v in summary.items() if k != "tree_text"}, indent=2))


if __name__ == "__main__":
    main()
