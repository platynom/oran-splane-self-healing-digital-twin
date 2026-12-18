# PRISM worklet: AI-Native Self-Healing O-RAN Network using a Digital Twin

**Team:** Tanmaya Kumar, Raghu Ram K, Munipalle Jaswanth Kumar
**Mentors:** Navin Kumar (Amrita School of Engineering, Bengaluru, Amrita Vishwa Vidyapeetham), Bikas Singh (NovaThink Tech)
**Paper:** "Telling Timing Attacks from Benign Faults on the O-RAN Fronthaul S-Plane: Standards-Grounded Detection with Abstention and Control-Matched Recovery on Software and Hardware PTP Testbeds" (IEEE conference draft v2.1, 17 Dec 2026)

## Problem
In Open RAN the radio unit takes its time from PTP on the open fronthaul (S-plane). PTP there is normally unauthenticated. A monitor must therefore decide quickly whether a timing anomaly is an attack or a benign fault that looks like one, such as a grandmaster failover, congestion or a topology change, because the right response differs.

## Approach
- A frozen, non-tunable decision rule. It is derived from IEEE 1588-2019, ITU-T G.8275.1 and operator-provisioned context, and returns ATTACK, BENIGN or UNKNOWN.
- A detect - isolate - verify - roll-back recovery loop. It is evaluated against matched no-action controls on software and on hardware.
- Learned detectors with conformal abstention, evaluated alongside the rule.

## Results (measured)
- **Software testbed**, 168 runs: macro sensitivity 0.990, macro specificity 0.783.
- **Software recovery**, 140 pre-registered runs: unhealthy time fell from 38.5-39.0 s of 40 s to a median of 2.0-2.5 s. One benign run in 25 triggered a disruptive action.
- **Hardware Session 1**: 4.19 h benign baseline. **Hardware Session 2**: five attack classes. Frozen rule v4 detected four of five with no false alarm over 11.5 h of benign traffic. Forged Sync moved the client offset to a median of 25.8-25.9 s.
- **Hardware recovery trials**: 43 pre-registered trials on 14-15 Dec, healer acting vs observe-only.
  - Forged Sync and rogue GM: unhealthy time cut from 121-124 s to 1.1-4.4 s, with the attacker isolated 1-2 s after its first frame. Three trials per arm, exact one-sided p = 0.05, the smallest attainable.
  - Flood: isolated 3/3. This is the first test of the D4 clause on new data.
  - Whole-second attack: escalated without action, because it uses the real GM's address. The loop cannot repair it.
  - 23 benign trials, including 12 failovers and 6 cable pulls: no action in either arm.
- **Pre-registered AI re-test** on the Run 2 captures:
  - v4 OR transformer: 60/60 attack segments and 0/210 benign segments flagged.
  - The gradient-boosted model falsely flagged 6/28 CPU-stress segments.

## Offline evaluation on the recorded captures (development evidence, not run on the lab)
- **Method comparison** (5 protocols): the rule is the best single method on unseen attacks; the learned-only detectors fail most held-out classes.
- **Rule v6, content shield, healer v2** (replay): BC-replacement false alarm 12/12 -> 0/12; shield dropped 0 of 7.5 M legitimate frames and every c2, c3 and rogue-GM Announce; isolation 0.2-1.0 s after the first frame; automatic release 30-31 s after the attack.
- **Red-team** (14 transformations of the attacker's frames): thinning and bursts barely affect the rule; copying the GM's address hides the flood (0/12) and, with its identity and sequence numbers, forged Sync (2/18) from the rule, but not from the transformer and the self-learning memory. The gradient-boosted model abstains on any thinned attack.
- **Leave-one-attack-out**: without its purpose-built clause the rule misses every flood segment (0/180); a transformer retrained without any flood flags 180/180. No gain for forged Sync or whole-second abuse. Pooled 0.78 vs 0.58, McNemar p < 1e-4, but 180 of the 184 gained segments are the flood.
- **ML-triggered holdover** (healer v3): acts on 30/36 replays where the attacker forges the GM's address (healer v2: 0/36), but 5 false holdovers in 13.8 h of benign traffic (about 9 per day). Both pre-registered criteria failed.
- **Not detected by any layer**: timestamp manipulation by the GM itself (ramp) or an on-path asymmetric delay. MAC-to-port binding would stop the address-forging cases without ML.
- **Clock-servo model** failed its calibration check (56 % vs 80 %), so no modelled clock impact is reported.

## Limitations
- Small samples: 3 trials per arm.
- One attacker host.
- No radio unit in the loop.
- The GM uses software timestamps, so G.8271.1 time error was not measured.
- Run 1 has no packet capture.
- No head-to-head benchmark against other defences.
- Shield, automatic release and ML-triggered holdover are evaluated only offline; one attacker host; no adaptive attacker.

## Beneficiaries
Operators and vendors who must decide automatically, and safely, whether to act on a fronthaul timing alarm.
