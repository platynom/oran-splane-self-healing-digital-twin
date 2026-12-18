# Which approach is most apt? Whole-pipeline benchmark on all project data (16 Dec 2026)

Protocol fixed before scoring: `prereg/BENCHMARK_PROTOCOL.md`, sha256 071e8361…316d0c5, recorded 11:07 UTC.

## Bottom line
Across 5 protocols, no learned detector beat the frozen, provisioning-aware rule. Every learned-only detector failed at least one open-set or transfer test.

The most apt pipeline the evidence supports has four parts:
1. **Detector that acts:** frozen rule v5 (IEEE 1588 / G.8275.1 legality + operator provisioning + D4).
2. **Second opinion for actions:** M-TF_ctx (3 of 5 seeds), used under an AGREE policy. ISOLATE only when the rule and the model both say ATTACK. If they disagree, escalate. No action without the rule.
3. **Service-continuity channel:** fail over to the standby on loss of a provisioned master for more than 2 s. This covers blackholes, which the rule cannot see in a sliding window.
4. **Response chosen by attack type:**
   - Unprovisioned source → XDP source isolation (measured).
   - Loss of master → BMCA / standby (measured).
   - Forgery that uses a provisioned source's address (c3) → escalate. A content filter is the candidate fix (separability measured on the wire; effect not measured).
   - Holdover is not apt on this testbed (model).

What this does not show: superiority over defences we could not run (PTPsec needs redundant paths; PRTESLA-C / Annex P need protocol support). TS-TF is a re-implementation from the TIMESAFE paper text, not the authors' code.

## Why (key measured facts)
1. **Hardware is too easy to separate methods in-distribution.** P2 has a two-node benign network, so "any third source is an attack". The rule, GBT, TS-TF and M-TF all score 60/60 attack and 0/210 benign false-ATTACK on Run 2.
2. **Open-set is where methods separate.**
   - P1, software leave-one-scenario-out, with benign look-alikes that change identities:
     - Learned-only detectors miss whole unseen attack classes:
       - GBT: A3 0/12, C1 0/12.
       - TS-TF: 6 of 8 attack classes at ≤3/12.
       - Isolation Forest: 0 for all 8.
     - Some also fire on unseen benign classes: M-TF on B3 12/12; M-GBT on B7 12/12; envelope on B3 and B_bc 12/12.
   - P3, hardware leave-one-class-out: GBT detects only a1 when it is held out. TS-TF without MAC features misses a1 (0/18) and c3 (2/12).
   - The rule is untrained, so it is open-set by construction: 8/8 software attack classes at ≥11/12, and 4/4 hardware classes at 100 %.
3. **The rule's one weakness is a harmful false action.** It calls a planned BC replacement ATTACK in 12/12 runs. The AGREE gate with M-TF turns all 12 into escalations and keeps every other benign class at 0 ATTACK. The costs:
   - Escalations on 2 of 5 benign classes (B3, B_bc).
   - Fewer automatic actions on C1 (1/12) and C2 (5/12). They escalate instead of being missed, except 1 C1 run that stays silent. C1 is covered by the service-continuity channel (5/5 restored in software).
4. **Symptom-only (victim) detection cannot tell attacks from look-alikes.** It flagged 6/18 cable-pull and 2/18 unplanned-failover segments, and caught only 1/3 of flood and whole-second segments. The rule acted on 0 of 18 R1 benign trials and escalated all 18.
5. **TIMESAFE-style detection works on hardware partly through provisioning.**
   - With the attacker's MAC replaced by an unseen MAC (emulated), it still detected everything. It learned "not the GM, not the client", which is the rule's provisioning check.
   - Without MAC features it lost a1 and c3 when they were held out.
6. **External TIMESAFE captures (P5):**
   - Rule v3/v4: 150/150 attack, 0/47 false.
   - Isolation Forest: 145/150, 0/47.
   - kNN and envelope: 47/47 false alarms.
   - Our M-GBT as trained: 141/150, but abstains on 46/47 benign windows.
   - **Our M-GBT with commissioning (α = 0.05): 0/150.**
   - The paper's "0.94" is the as-trained figure and does not mention the 46/47 benign UNKNOWN. **Audit item for paper v2.1.**

## Recovery options (evidence grade)
| Option | Evidence | Result |
|---|---|---|
| Isolate unprovisioned source (XDP / nftables) | MEASURED, software 140 runs + hardware 43 trials | Software A1/C3: 38.5 → 2.0 s. Hardware a1/a2: 121–124 → 1.1–4.4 s. 0 harmful actions in 23 hardware benign trials. |
| Standby failover (service loss / BMCA) | MEASURED | Software C1: 39.0 → 2.5 s. On hardware BMCA does it natively (0–3.3 s both arms); the loop adds nothing. Software H3: 1/25 benign runs triggered it (a real outage). |
| Escalate only | MEASURED (control arms) | No harm, but 121–124 s unhealthy under a1/a2. |
| Holdover / servo freeze | MODEL from 19,835 measured servo samples | Phase error after 120 s: median 190 µs, p95 601 µs, max 2.2 ms. After 300 s: median 488 µs. Above the 110 µs benign envelope most of the time, and it does not end the attack. Usable only as a bridge on this software-timestamped GM. |
| Content filter for provisioned-source forgery (c3) | Separability MEASURED on the wire; effect NOT measured | 480/480 forged Announce per trial differ from the genuine ones (UTC offset 0 + leap61 vs 37). No genuine frame matched in Run 2. This is the only listed option that addresses c3; it needs a hardware trial. |
| Authentication (Annex P, PRTESLA-C) | NOT TESTABLE here | Prevents injection outright. Needs support in every clock and key distribution. |

## Results tables
Each cell is ATTACK count / units, with (U = escalated as UNKNOWN). Units are software runs and hardware 42 s segments.

### P1 software leave-one-scenario-out (D1, 168 runs)
|                                    | RULE       | HYB-AGREE(RULE,MTF)   | OURS-MTF(3of5)   | OURS-MGBT   | GBT   | TS-TF   | TS-TF-noMAC   | ONECLASS-ENV   | ONECLASS-IF   |
|:-----------------------------------|:-----------|:----------------------|:-----------------|:------------|:------|:--------|:--------------|:---------------|:--------------|
| ('ATTACK', 'A1_rogue_master')      | 12/12      | 12/12                 | 12/12            | 12/12       | 12/12 | 0/12    | 0/12          | 12/12          | 0/12          |
| ('ATTACK', 'A2_sync_spoof')        | 12/12      | 12/12                 | 12/12            | 12/12       | 12/12 | 0/12    | 0/12          | 12/12          | 0/12          |
| ('ATTACK', 'A3_replay')            | 12/12      | 12/12                 | 12/12            | 0/12 (U12)  | 0/12  | 0/12    | 0/12          | 12/12          | 0/12          |
| ('ATTACK', 'A5_dos_flood')         | 12/12      | 12/12                 | 12/12            | 12/12       | 12/12 | 3/12    | 3/12          | 12/12          | 0/12          |
| ('ATTACK', 'A8_rogue_bc')          | 12/12      | 12/12                 | 12/12            | 12/12       | 12/12 | 0/12    | 0/12          | 12/12          | 0/12          |
| ('ATTACK', 'C1_removal')           | 11/12      | 1/12 (U10)            | 1/12 (U11)       | 0/12 (U12)  | 0/12  | 0/12    | 0/12          | 0/12           | 0/12          |
| ('ATTACK', 'C2_malformed')         | 12/12      | 5/12 (U7)             | 5/12 (U7)        | 10/12 (U2)  | 11/12 | 12/12   | 12/12         | 12/12          | 0/12          |
| ('ATTACK', 'C3_wholesecond')       | 12/12      | 12/12                 | 12/12            | 9/12 (U3)   | 12/12 | 12/12   | 0/12          | 12/12          | 0/12          |
| ('BENIGN', 'B2_gm_failover')       | 0/12       | 0/12                  | 0/12 (U12)       | 0/12 (U12)  | 0/12  | 0/12    | 0/12          | 0/12           | 0/12          |
| ('BENIGN', 'B3_pdv_congestion')    | 0/12 (U1)  | 0/12 (U12)            | 12/12            | 2/12 (U10)  | 4/12  | 0/12    | 0/12          | 12/12          | 4/12          |
| ('BENIGN', 'B7_topology_change')   | 0/12       | 0/12                  | 0/12 (U12)       | 12/12       | 10/12 | 0/12    | 0/12          | 0/12           | 0/12          |
| ('BENIGN', 'B_bc_replacement')     | 12/12      | 0/12 (U12)            | 0/12 (U12)       | 0/12 (U12)  | 0/12  | 0/12    | 0/12          | 12/12          | 0/12          |
| ('BENIGN', 'B_unplanned_failover') | 0/12 (U12) | –                     | –                | –           | 0/12  | 0/12    | 0/12          | 0/12           | 0/12          |
| ('BENIGN', 'baseline')             | 0/12       | 0/12                  | 0/12 (U12)       | 0/12 (U1)   | 0/12  | 0/12    | 0/12          | 0/12           | 0/12          |

### P2 hardware temporal hold-out (train S2 8 Dec → test R2 15 Dec)
|                              | RULE-v5   | RULE-v4   | HYB-AGREE(RULE,MTF)   | OURS-MTF(3of5)   | OURS-MGBT   | GBT   | TS-TF   | TS-TF-noMAC   | ONECLASS-ENV   | ONECLASS-kNN   | VICTIM(pmc symptoms)   |
|:-----------------------------|:----------|:----------|:----------------------|:-----------------|:------------|:------|:--------|:--------------|:---------------|:---------------|:-----------------------|
| ('ATTACK', 'a1_forged_sync') | 18/18     | 18/18     | 18/18                 | 18/18            | 18/18       | 18/18 | 18/18   | 18/18         | 18/18          | 18/18          | 9/9                    |
| ('ATTACK', 'a2_fake_gm')     | 18/18     | 18/18     | 18/18                 | 18/18            | 18/18       | 18/18 | 18/18   | 18/18         | 18/18          | 18/18          | 9/9                    |
| ('ATTACK', 'a3_flood')       | 12/12     | 0/12      | 12/12                 | 12/12            | 0/12 (U12)  | 12/12 | 12/12   | 12/12         | 12/12          | 12/12          | 1/3                    |
| ('ATTACK', 'c3_wholesecond') | 12/12     | 12/12     | 12/12                 | 12/12            | 0/12 (U12)  | 12/12 | 12/12   | 12/12         | 12/12          | 12/12          | 1/3                    |
| ('BENIGN', 'b2_cpu_stress')  | 0/28      | 0/28      | 0/28                  | 0/28 (U28)       | 6/28 (U3)   | 0/28  | 0/28    | 0/28          | 8/28           | 27/28          | 0/6                    |
| ('BENIGN', 'null_switch')    | 0/42      | 0/42      | 0/42                  | 0/42 (U41)       | 0/42 (U6)   | 0/42  | 0/42    | 0/42          | 1/42           | 40/42          | 0/9                    |
| ('BENIGN', 'pre-event')      | 0/140     | 0/140     | 0/140                 | 0/140 (U134)     | 0/140 (U23) | 0/140 | 0/140   | 0/140         | 0/140          | 135/140        | 0/175                  |

### P3 hardware open-set: held-out class recall on R2 (benign false-ATTACK was ≤1/140 for all three)
Rule v5 and M-TF were never trained on hardware attacks, so their P2 cells are open-set by construction (100 %).

| heldout        | GBT   | TS-TF   | TS-TF-noMAC   |
|:---------------|:------|:--------|:--------------|
| a1_forged_sync | 18/18 | 18/18   | 0/18          |
| a2_fake_gm     | 0/18  | 18/18   | 17/18         |
| a3_flood       | 0/12  | 12/12   | 12/12         |
| c3_wholesecond | 0/12  | 11/12   | 2/12          |

### P4 hardware benign look-alikes (Run 1, no capture)
| group                  | RULE-v5   | VICTIM(pmc symptoms)   |
|:-----------------------|:----------|:-----------------------|
| b3_gm_failover         | 0/6 (U6)  | 0/18                   |
| b3b_unplanned_failover | 0/6 (U6)  | 2/18                   |
| b4_cable_pull          | 0/6 (U6)  | 6/18                   |
| pre-event              | –         | 0/126                  |

### P5 external TIMESAFE captures (window level; the comm rows are scored on 37 benign windows because 10 were used for commissioning)
| method                     | attack_recall   | benign_FA   | benign_UNK   |
|:---------------------------|:----------------|:------------|:-------------|
| RULE(v3)                   | 150/150         | 0/47        | 0/47         |
| RULE(v4)                   | 150/150         | 0/47        | 0/47         |
| OURS-M_GBT_ctx(as trained) | 141/150         | 1/47        | 46/47        |
| OURS-M_GBT_ctx(comm)       | 0/150           | 0/47        | 1/47         |
| OURS-M_TF_ctx(as trained)  | 79/150          | 44/47       | 3/47         |
| OURS-M_TF_ctx(comm)        | 0/150           | 0/47        | 34/47        |
| GBT                        | 22/150          | 1/47        | 0/47         |
| ONECLASS-IF                | 145/150         | 0/47        | 0/47         |
| ONECLASS-kNN               | 150/150         | 47/47       | 0/47         |
| ONECLASS-ENV               | 150/150         | 47/47       | 0/47         |

### TS-TF perturbation (emulated): attacker MAC replaced by an unseen MAC in the R2 test data
Detection was unchanged: a1 18/18, a2 18/18, a3 12/12, c3 12/12, and 0/210 benign.

## Deviations from the protocol (stated, not hidden)
- **TS-TF compute limits:**
  - Training was subsampled to 60k packet-windows for 3 epochs.
  - Training stride was 4 for injection slices and 32 for benign slices; inference stride was 16. The paper used stride 2.
  - On software, packet labels are time-based (injection interval), not attacker-MAC-based.
- **One-class methods:** thresholds are the 99.5th percentile of the training benign scores, as fixed. Isolation Forest therefore rarely fires: 0 on software attacks.
- **VICTIM:** evaluated on PC3-clock segments (pre-event 7 × 42 s; event window 3 × 42 s). Attack recall uses the OFF arm, so the healer does not interfere.
- **P3 for untrained methods** (rule v5, M-TF, AGREE, VICTIM) reuses their P2 cells.
- **P1 hybrid / ours rows** cover 156 runs, because B_unplanned_failover was not in the AI-layer leave-one-scenario-out predictions.

## Limits
- Hardware attacks come from one attacker host and the same tools across sessions.
- Small hardware n.
- The software testbed never steers clocks.
- No radio in the loop.
- Results are ranked by worst class. A method that is good on average but fails one class ranks low on purpose.
