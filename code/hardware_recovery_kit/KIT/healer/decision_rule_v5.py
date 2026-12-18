#!/usr/bin/env python3
"""
decision_rule_v5.py -- additive extension of the frozen decision_rule_v4.py.

parent  = decision_rule_v4.py  sha256 41a1c978fa0f0298e358e7485ec9d7361e6fe34436be8229be7201ee362d2464
          (which imports decision_rule.py sha256 c362e11072344161437aaae33b2902caf9bca57dfc33f653a9c2184edae8a985)
date    = 2026-12-11
reason  = 8 Dec 2026 hardware data (DEVELOPMENT data): the a3 Delay_Req flood put a NEW random
          clockIdentity on every frame, so each forged identity stayed below the base rule's 1%
          TRANSIENT_FRACTION and v4 returned BENIGN on 3/3 flood runs.
change  = ONE additive detector D4. v4 is imported unchanged and hash-checked. v5 never turns an
          ATTACK into BENIGN; it can only escalate a v4 BENIGN/UNKNOWN to ATTACK.

D4  Delay_Req from an unprovisioned network source
    In the 6 s window, take all Delay_Req frames. If the frames whose Ethernet source address is NOT
    in the operator's provisioning list are
      (a) more than TRANSIENT_FRACTION (1%, the base rule's own constant) of all Delay_Req frames, AND
      (b) at least MIN_COUNT (10, the same structural floor v3/v4 use for D2: MALFORMED_MIN_COUNT),
    -> ATTACK, hint "A_unprovisioned_delayreq".
    Basis: operator provisioning (which machines may send PTP on this segment) -- configuration, not a
    fitted threshold. Grouping by Ethernet source address, not by the self-declared clockIdentity, is
    what defeats per-frame identity randomisation.

Development check (8 Dec data, NOT evidence; complete non-overlapping 6 s windows, kit script
tests/dev_check_d4.py): fires on 57/57 a3 attack windows; 0 of 8,111 benign windows (18 pre-windows,
3 null runs, b2, 15-min lead-in, 69 overnight 10-min slices); 0 of 228 a1/a2/c2/c3 attack windows.
"""
from __future__ import annotations
import csv, hashlib, importlib.util, os

V4_SHA256 = "41a1c978fa0f0298e358e7485ec9d7361e6fe34436be8229be7201ee362d2464"
BASE_SHA256 = "c362e11072344161437aaae33b2902caf9bca57dfc33f653a9c2184edae8a985"
_HERE = os.path.dirname(os.path.abspath(__file__))
_FROZEN = os.path.join(_HERE, "frozen")

def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

for _name, _want in (("decision_rule_v4.py", V4_SHA256), ("decision_rule.py", BASE_SHA256)):
    _got = _sha(os.path.join(_FROZEN, _name))
    if _got != _want:
        raise SystemExit(f"REFUSING: {_name} sha256 {_got} != frozen {_want}")

_spec = importlib.util.spec_from_file_location("frozen_v4", os.path.join(_FROZEN, "decision_rule_v4.py"))
v4 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(v4)

VERDICT_ATTACK = "ATTACK"
TRANSIENT_FRACTION = v4.frozen.TRANSIENT_FRACTION     # 0.01, read from the frozen base rule
MIN_COUNT = 10                                        # same structural floor as v3/v4 D2

def norm_mac(m):
    return (m or "").replace(":", "").replace("-", "").lower()

def detect_unprovisioned_delayreq(rows, provisioned_macs, ev):
    prov = {norm_mac(m) for m in provisioned_macs}
    dreq = [r for r in rows if r.get("message_type") == "Delay_Req"]
    ev["d4_delay_req_total"] = len(dreq)
    if not dreq:
        return None
    foreign = [r for r in dreq if norm_mac(r.get("eth_src")) not in prov]
    ev["d4_unprovisioned_delay_req"] = len(foreign)
    if len(foreign) >= MIN_COUNT and len(foreign) > TRANSIENT_FRACTION * len(dreq):
        srcs = sorted({norm_mac(r.get("eth_src")) for r in foreign})
        ev["d4_sources"] = srcs
        return ("A_unprovisioned_delayreq",
                f"D4: {len(foreign)}/{len(dreq)} Delay_Req frames from unprovisioned source(s) {srcs}")
    return None

def decide(deep_csv, ctx, provisioned_macs):
    """Return (verdict, hint, reasons, evidence). provisioned_macs: Ethernet addresses allowed to send PTP."""
    v, hint, why, ev = v4.decide_v2(deep_csv, ctx)
    ev["v4_verdict"] = v
    if v == VERDICT_ATTACK:
        return v, hint, why, ev
    try:
        rows = list(csv.DictReader(open(deep_csv)))
    except Exception:
        return v, hint, why, ev
    hit = detect_unprovisioned_delayreq(rows, provisioned_macs, ev)
    if hit:
        return VERDICT_ATTACK, hit[0], [hit[1], f"(v5 D4; frozen v4 said {v})"], ev
    return v, hint, why, ev
