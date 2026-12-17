#!/usr/bin/env python3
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

SYNTHESIZED_CLAUSE_DESC = 'd3_only_incon > 0.500'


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
    allow_ann = gm_allow | ({ctx["expected_bc_identity"]} if ctx.get("expected_bc_identity") else set()) | ({sec_bc} if sec_bc else set())
    d3_list = ev.get("D3_wholesecond") or []
    d3_leap = int(any("leap61/59" in x for x in d3_list))
    d3_step = int(any("not constant per source" in x for x in d3_list))
    d3_wrong_valid = int(any("offset!=" in x for x in d3_list))
    d3_incon = int(any("clockClass<=6" in x for x in d3_list))
    unk_sids = set((ev.get("unknown_sources_sustained") or {}).keys()) | set((ev.get("unknown_relaying_sources") or {}).keys())
    min_len = {"Announce": 64, "Sync": 44, "Follow_Up": 44, "Delay_Req": 44, "Delay_Resp": 54, "Pdelay_Req": 54, "Pdelay_Resp": 54}
    legal_mt = {"0", "1", "2", "3", "8", "9", "10", "11", "12", "13"}
    bad_hdr = any(
        (_to_int(r.get("version_ptp")) not in (None, 2))
        or (_to_int(r.get("control_field")) is not None and _to_int(r.get("control_field")) > 5)
        or (r.get("message_type_raw") not in ("", None) and r.get("message_type_raw") not in legal_mt)
        or (_to_int(r.get("message_length")) is not None and r.get("message_type") in min_len and _to_int(r.get("message_length")) < min_len[r.get("message_type")])
        for r in rows
    )
    ccs = [_to_int(r.get("gm_clock_class")) for r in ann if _to_int(r.get("gm_clock_class")) is not None]
    steps = [_to_int(r.get("steps_removed")) for r in ann if _to_int(r.get("steps_removed")) is not None]
    return {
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
        "proto_all_ann_gm_in_allowlist": int(bool(ann) and all((r.get("gm_clock_identity") or "") in (gm_allow | ({ctx["expected_bc_identity"]} if ctx.get("expected_bc_identity") else set())) for r in ann)),
        "proto_all_ann_src_in_allow_or_bc": int(bool(ann) and all((r.get("source_clock_identity") or "") in allow_ann for r in ann)),
        "proto_zero_illegal_cc": int(int(ev.get("illegal_clockclass_pkts", 0)) == 0),
        "proto_zero_bad_header": int(not bad_hdr),
        "proto_min_cc": float(min(ccs) if ccs else 255),
        "proto_max_steps_removed": float(max(steps) if steps else 0),
    }


def decide_repaired(deep_csv: str, ctx: Dict[str, Any]) -> Tuple[str, Any, Any, Dict[str, Any]]:
    v, hint, why, ev = _v3.decide_v2(deep_csv, ctx)
    if v != VERDICT_ATTACK:
        return v, hint, why, ev
    flags = _compute_compliance_flags(deep_csv, ctx, ev)
    exempt = bool((flags['d3_only_incon'] == 1))
    if exempt:
        ev = dict(ev)
        ev["ai_repair_exemption_applied"] = True
        ev["ai_repair_flags"] = flags
        return VERDICT_BENIGN, None, ["(AI rule repair exemption applied: " + SYNTHESIZED_CLAUSE_DESC + ")"] + list(why), ev
    return v, hint, why, ev
