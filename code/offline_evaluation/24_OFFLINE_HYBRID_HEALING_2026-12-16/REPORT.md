# Does adding AI/ML give self-healing that a rule can't? — offline evaluation
16–17 Dec 2026. All work offline on recorded data in an isolated sandbox. No lab, no network, no clock touched.
Protocol: PROTOCOL.md (sha256 d055919c…), frozen before any result below.

## Bottom line
Two separate claims. One holds with a measured, statistically significant result. One holds only in part, and at a cost.

1. **AI/ML improves detection of an attack the rule was never built for — PROVEN, but narrowly.** When the rule is stripped of the clause written for an attack and the model is trained without that attack's scenario, the hybrid beats the blinded rule (pooled 0.78 vs 0.58 segment detection, McNemar p<0.0001, bootstrap +0.16 to +0.25). **The entire gain is the Delay_Req flood.** For the forged-Sync attack the rule still catches it through a general (replay) clause, so ML adds nothing; for the whole-second attack neither the blinded rule nor the blinded model generalises.
2. **AI/ML-driven self-healing covers attacks the rule-based healer cannot — PARTLY, not for free, and it fails its pre-registered criteria.** Across 36 replays in which the attacker forges the grandmaster's MAC (where the rule-based healer v2 never acts), a healer that acts on ML/OWL alarms took a source-agnostic holdover in 30/36 with the any-gate (every case except the 6 whole-second variants) and 23/36 with the stricter agree-gate, 12–54 s after injection. But the same ML path produces 5 false holdovers in 13.8 h of benign traffic (≈9 per 24 h), failing the pre-registered ≤1/24 h bound; the rule-based healer had zero false actions because the rule never false-fired. The coverage is real; the cost is real.

Net: **the hybrid is better than the rule where the rule is blind to a rate-based or identity-spoofed attack. It is not uniformly better, and ML alone is not better than the rule.** This matches the earlier conclusion and now has numbers and a fairness control behind it.

## WP1 — fair "attack neither side has seen" test (MEASURED, software-trained models on HW/variant data)
Detection = fraction of a class's attack segments called ATTACK, pooled over the original Run-2 trials and all 14 red-team variants (n per class in table). `rule_blind` = rule with that class's own clause(s) removed. `*_blind` models = retrained with that class's training scenario removed. `control` = retrained with nothing removed (isolates the retraining procedure from the blinding).

| Class | rule (full) | rule (blind) | M-TF (blind) | OWL (blind) | **Hybrid (blind)** | M-TF (control) |
|---|---|---|---|---|---|---|
| a3 Delay_Req flood | 0.80 | **0.00** | 1.00 | 1.00 | **1.00** | 1.00 |
| a1 forged Sync | 0.94 | 0.94 | 0.79 | 0.79 | 0.94 | 0.92 |
| a2 rogue GM | 0.98 | 0.98 | 0.95 | 0.96 | 1.00 | 0.99 |
| c3 whole-second | 0.88 | **0.00** | 0.00 | 0.00 | **0.00** | 0.83 |

Benign false-ATTACK under every blinded model ≤ 0.014 (≤1 of 70 segments).

Reading it honestly:
- **a3 is the real win.** The flood's own clause (D4) was added to the rule only after the flood was first seen. Remove it and the rule sees nothing (0.00), on the original flood and on every spoofed/thinned variant. A model trained without any flood scenario still flags 100 %. This is ML generalising to an unseen attack where a rule, by construction, cannot.
- **a1 is not a win.** Removing the forged-Sync clause leaves detection at 0.94, because the attack trips the *replay* clause (sequence regression) instead. Blinded ML is worse (0.79). The rule's general clauses already cover it.
- **c3 is a shared blind spot.** Blind the rule and blind the model, and neither catches the whole-second attack (both 0.00). ML gives no zero-shot protection here.
- **a2** is a marginal win (0.996 vs 0.981, 4 segments, not significant on its own, p=0.125).

Per-class McNemar, Holm-adjusted: a3 p<0.001 (significant); a2 p=0.125 (ns); a1, c3 no discordant pairs.

## WP2 — ML-triggered self-healing (healer v3), replayed offline
v3 = healer v2 (unchanged rule path) + an ML path that, when M-TF/OWL alarm and v2 has NOT isolated an unprovisioned source, takes a **source-agnostic** action (holdover / failover-to-standby). It never blocks a MAC — verified: every v3 action in every trial was HOLDOVER, 0 MAC blocks.

Coverage on the attacks where v2 cannot act (attacker uses the GM's MAC). 73 replays in total (25 original trials + 48 transformed full trials); 36 are in the GM-MAC-forging family:
| Variant | trials | v2 acted | v3-agree acted | v3-any acted | time after injection (any) |
|---|---|---|---|---|---|
| spoofmac (GM MAC) | 12 | 0 | 10 | 10 | 12–18 s |
| spoofid (GM MAC + identity + sequence) | 12 | 0 | 3 | 10 | 12–42 s |
| worst (spoof + 10 % + bursts) | 12 | 0 | 10 | 10 | 12–54 s |
| **all, excluding c3** | 30 | 0 | 23 | **30** | |
| c3 variants | 6 | 0 | 0 | 0 | — |

- The 6 misses are all whole-second (c3) variants: legal-looking content, no rate signature, and no ML alarm.
- spoofid: the agree-gate (M-TF *and* OWL) catches the flood but only 1 of 8 a1/a2 trials (and that one at 132 s, after the attack had ended); M-TF abstains (UNKNOWN) on identity-spoofed forged Sync, consistent with the red-team. The OWL-only or any gate catches all 8 in 24–42 s.
- On the original (un-spoofed) attacks v2 already isolates the attacker in 1–8 s and v3 adds nothing needed (for the flood it adds a late redundant holdover at ~156 s — a defect to suppress).

False actions:
- **0** across the benign parts of all 73 replays: 2.5 h of distinct benign traffic (the 20 attack trials' pre-injection periods plus the 5 benign trials; transformed variants share their original's pre-roll and are not counted twice — an earlier draft double-counted this as 5.5 h).
- **5** false ATTACK segments in 11.3 h of overnight benign (OWL stream). All 5 are M-TF false positives that OWL passes through, so both the agree- and any-gate fire on them. Over all 13.8 h of benign: 5 false holdovers ≈ **9 per 24 h — above the ≤1/24 h target.**
- The rule-based healer v2 had **0** false actions over the same data; the rule never false-fired overnight.

H2 verdict: **not supported as pre-registered.** The coverage criterion (≥80 % for v3-agree) is not met: 23/36 (64 %), or 23/30 (77 %) excluding c3. The any-gate, which was not the pre-registered primary gate, reaches 30/36 (83 %). The false-action criterion fails for both gates. v3 adds the missing action on GM-MAC-forging attacks (the one thing v2 provably cannot do), but its benign false-action rate exceeds the pre-registered bound. A persistence gate (require consecutive segments) or longer OWL commissioning could close this; both untested.

## WP3 — remedy choice
The remedy is implicit in which layer fires: v2 isolates the source for an unprovisioned attacker (correct for a1/a2/a3 original); the shield drops content for c2/c3; v3 holds over when the source is the GM's own identity (the only correct remedy, since blocking the GM would kill the real clock). 0 harmful actions (no provisioned MAC ever blocked) across all 73 replays. No case was observed where the system isolated the real GM.

## WP4 — the port-binding counter-argument, and what defeats everything (MEASURED detection)
Modelled MAC-to-port binding (drop a frame whose source MAC is bound to another port) closes the GM-MAC-spoof hole without any ML — on the spoofmac/spoofid variants it blocks the forged frames at the port. **This is the strongest argument against needing ML for the spoof case, and it is correct for that case.** But:
- Port binding is one countermeasure for one attack (forged L2 source). It does nothing for the flood-without-spoof or for content attacks.
- **Insider / on-path attacks defeat port binding AND the ML AND the rule.** Two new transforms that touch only the real GM's own Follow_Up timestamps — a slow offset ramp (compromised GM) and a constant asymmetric delay (on-path) — were caught by nothing: rule 0/30, M-TF 0/30, OWL 0/30, and port binding passes them (no MAC is spoofed). This is the genuine open problem; neither approach addresses it. (Tested at one magnitude; a larger-magnitude insider attack's detectability is untested.)

## WP6 — clock-impact model: UNVALIDATED
A re-implemented linuxptp 4.0 PI servo + simplified BMCA reproduced the measured victim offset for a1, a3, benign and null_switch, but **over-predicted a2 by ~1000× and mis-handled c3**, passing only 56 % of the calibration gate (threshold 80 %). Per the protocol, every modelled clock number is UNVALIDATED and is not used. Clock harm is therefore reported only from the MEASURED victim log, and only for the original trials:
- Measured peak |offset| during injection: a1 ≈ 0.87 s, c3 ≈ 9.8 ms, a2 ≈ 5.7 ms (healer OFF); a3 ≈ 0.14 ms; benign ≈ 0.13 ms. a1, a2 and c3 breach the 1 ms bound; a3 does not materially move the clock.
- Consequence: we **cannot** say whether the legal-content c3 variant (which evades shield + rule but is flagged by the models when trained on c3) is harmful — the model that would answer this is the one that failed calibration for c3.

## WP5 — software twin
linuxptp runs in isolated namespaces are available here, but the servo model (WP6) is unvalidated for the two attacks where a twin would matter most (a2, c3), so a twin built on it would inherit that. Not run as evidence; noted as the next step if a validated servo is built.

## WP7 — adaptive attacker
Not completed as a search in this pass (the potency constraint depends on WP6, which is unvalidated; the fallback forged-frames/s objective was not swept). The red-team's fixed transforms already bound the result: thinning and duty-cycling do not evade the hybrid for the flood; identity spoofing evades the rule but not the models; the untested gap is the insider/on-path class (WP4).

## What changed vs the earlier write-up
- Corrected: M-TF / M-GBT are **supervised** models (trained on software attack + benign scenarios, then commissioned on the benign lead-in), not "trained only on normal traffic."
- The red-team claim "ML beats the rule on the flood" is now backed by a fair leave-one-out test with a retraining control, and is shown to be the *only* class where blinded-ML beats the blinded-rule.
- New limitation surfaced: ML-driven healing carries a benign false-action cost the rule-based healer does not.

## Limits
Offline transforms of one hardware day (Run-2) + one earlier day (S2), one attacker host. Software-trained models. Clock model unvalidated for a2/c3. Insider attacks tested at one magnitude. False-action rate estimated over 13.8 h of benign, 5 events — wide CI. Feature-space and adaptive-attacker searches not run.
