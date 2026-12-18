# Whole-pipeline benchmark: which approach is most apt for attack-vs-benign discrimination and recovery on the S-plane?
Recorded 2026-12-16, before any candidate in this file is scored on any test split below. Hash this file; results that deviate must be reported as deviations.

## Units and data (all already collected)
- D1: software detection campaign, 168 runs, 14 scenarios (8 attack, 5 benign incl. B_bc_replacement, B3, B7, B2 failover, baseline; 1 ambiguous B_unplanned_failover). Unit = run (≈45 s, 5 × 6 s windows).
- S1: hardware Session 1 benign baseline (16 Nov) - windows_d3_hw (2,296 windows).
- S2: hardware Session 2 (8 Dec): a1, a2, a3, c2, c3 × 3 + null, b2, overnight. Unit = 42 s segment (7 × 6 s windows), segments as in frozen build_windows.py.
- R2: hardware Run 2 (15 Dec): a1, a2, a3, c3 + null, b2. Same unit. Never used for training or tuning of anything below.
- R1: hardware Run 1 (14 Dec) benign failovers / cable pulls: no capture; only victim (pmc) and healer logs.
- TS: public TIMESAFE captures (windows_d4_ts).

## Candidates (fixed now)
1. RULE: frozen rule (v3 on software, v4 on hardware; v5 = v4 + D4 also reported on hardware). No training.
2. TS-TF: TIMESAFE-style transformer reimplemented from the paper description: 6 per-packet features (src MAC, dst MAC as integer codes, length, sequenceId, messageType, inter-arrival), windows of S = 32 packets, stride 2, 2-layer encoder, 2 heads, FC-256, dropout 0.2, sigmoid; packet-window label = malicious if any packet in it is from the injection source during injection. A 6 s window is ATTACK if >= 50 % of its packet-windows score >= 0.5.
3. GBT: supervised HistGradientBoosting on the 61 core + 12 context window features, closed-set, threshold 0.5.
4. ONE-CLASS: Isolation Forest, kNN distance (k = 5) and per-feature envelope (0.05/99.95 % quantiles ± 10 % range), trained on benign windows only; threshold = 99.5th percentile of training-benign scores.
5. VICTIM: symptom detector on the client's pmc state (hardware only): window ATTACK if |offset| > 110 µs, port not SLAVE, or GM not provisioned in >= 2 samples.
6. OURS-AI: conformal M-GBT_ctx and M-TF_ctx (frozen Run-12 models, commissioning on 15 min of target benign), predictions reused from their pre-registered evaluations where the split matches.
7. HYBRIDS: (a) RULE OR M-TF; (b) RULE, with ONE-CLASS(IF) novelty turning RULE-BENIGN into UNKNOWN; (c) RULE OR TS-TF.
Segment/run verdict for every window-level method: ATTACK if >= 2 windows ATTACK; else UNKNOWN if any window UNKNOWN; else BENIGN.

## Protocols
- P1 software leave-one-scenario-out (14 folds on D1). Learned methods train on 13 scenarios and are tested on the held-out one. One-class methods train on benign windows of the 13.
- P2 hardware temporal hold-out: train on S2 (+ S1 benign for one-class), test on R2.
- P3 hardware open-set: for each attack class k in {a1, a2, a3, c3}, train on S2 without class k, test on R2 class k and R2 benign.
- P4 benign look-alikes on hardware: R1 failovers and cable pulls (victim and rule only; no capture exists).
- P5 external: methods trained on all our data, tested on TS.

## Metrics
Per attack class recall (ATTACK), per benign class false-ATTACK rate, UNKNOWN rates, Wilson 95 % CIs. Primary ranking metric = worst-case score = min(min attack-class recall, 1 - max benign-class false-ATTACK rate), because a pipeline that acts automatically is only as safe as its worst class. Secondary: macro balanced accuracy, detection delay.

## Recovery options (compared by evidence grade, not re-run)
Isolate source (measured, software + hardware), standby failover via BMCA (measured, hardware R1), escalate-only (measured, control arms), holdover / servo freeze (not measured: modelled from the client's measured frequency stability, labelled MODEL), authentication-based prevention (not available on testbed: qualitative).

## Known limits stated in advance
Small hardware n; one attacker host; TS-TF is a re-implementation from the paper text, not the authors' code; software clocks not steered so VICTIM is hardware-only.
