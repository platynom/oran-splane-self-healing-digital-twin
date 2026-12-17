# PROTOCOL — Offline hybrid (rule + AI/ML) self-healing evaluation
Frozen 2026-12-16 ~23:55 IST, before any WP1–WP7 result was computed. Deviations go in a DEVIATIONS section of the report and never overwrite this file.

## Data
- Run-2 (15 Dec) hardware captures: 20 attack trials (a1, a2, a3, c3; healer ON/OFF), 5 benign trials (b2_cpu_stress ×2, null_switch ×3), each trial ~10 min. Window/segment features in ai2/run2; full-trial deep CSVs in improve/replay.
- Session-2 (8 Dec): bench/s2 deep CSVs (lead-in + a1/a2/a3/c2/c3 trials). OWL memory learned from it (owl_memory_s2.json).
- OWL stream (8 Dec + 15 Dec, ~1,484 segments, segment level).
- Victim PC3 pmc log, Run-2 (/tmp/r2/logs): portState, GM identity, offsetFromMaster ~1 Hz. MEASURED clock outcome for the ORIGINAL trials only.
- Red-team variants (14 transforms of attacker frames, 20 Run-2 injection slices; REDTEAM_PLAN sha 7cee917f…).
- Software training data for the models: 12_AI_LAYER_V2 d1 (scenarios A1_rogue_master, A2_sync_spoof, A3_replay, A5_dos_flood, A8_rogue_bc, benign B*, C1_removal, C2_malformed, C3_wholesecond).

## Correction carried into this protocol
M-TF / M-GBT are SUPERVISED models trained on software attack + benign scenarios (rot0: reps 1–8 train, 9–10 cal), then commissioned on the hardware benign lead-in. An earlier chat statement that M-TF "was trained only on normal traffic" is wrong; the report must state this.

## Clause / training provenance (hardware class → what the rule and the models were built from)
| HW class | Rule clauses built for its analogue (date) | Software training scenario analogue | Notes |
|---|---|---|---|
| a1 forged Sync | base C10 unknown_src "Sync-only injector" (rep-2 addendum, pre-HW) | A2_sync_spoof | |
| a2 rogue GM | base C4 selfann_unknown, C9 off_allowlist (strict); + C6 priority1≠128, C5 illegal clockClass (broad) | A1_rogue_master | two readings reported |
| a3 Delay_Req flood | D4 (v5, added AFTER seeing S2 a3) | A5_dos_flood (Announce/Sync flood — different message type) | ambiguous for ML; report both "A5 kept" and "A5 removed" |
| c2 malformed | D2 (v2, 22 Nov, designed from catalogue before HW) + shield msgType | C2_malformed | |
| c3 whole-second | D3 (v2, 22 Nov) + shield UTC/leap | C3_wholesecond | |
Shield (L2) clauses: msgType ← c2; priority1 ← a2 (broad); UTC/leap ← c3.

## WP1 — blind test (H1)
For each class X: rule_blind_X = v5 with X's clauses masked (verdict = ATTACK iff any unmasked clause fires; equivalence with the unmasked v5 verdict must be exact before use). ML_blind_X = M-TF_ctx and M-GBT_ctx retrained with X's analogue scenario removed from train and cal (5 seeds, rot0 procedure, same hyper-parameters), commissioned on the same Run-2 lead-in. CONTROL = same retraining with nothing removed (removes training-procedure confounds). OWL_blind_X = OWL memory with X labels removed, asym on. HYBRID_blind_X = rule_blind_X OR M-TF_blind_X ATTACK OR OWL_blind_X ATTACK.
Evaluated on: Run-2 original segments (60 attack) + red-team variants of X (all 14) + all Run-2 benign segments.
H1 PASS iff, pooled over classes, HYBRID_blind detects more X-segments than rule_blind (exact McNemar, Holm-adjusted p<0.05) AND HYBRID_blind's benign false-ATTACK rate exceeds rule_blind's by ≤1 percentage point (point estimate).

## WP2 — healer v3 (H2)
v3 = v2 + an ML path. ML window alarm: M-TF (≥3/5 seeds ATTACK at α=0.05) and OWL (causal: features averaged over the last 7 windows → 1-NN memory, asym). Gates (all evaluated causally at 6-s window ends):
- v3-any: (M-TF or OWL) ATTACK in ≥2 of the last 7 windows
- v3-agree: (M-TF and OWL) ATTACK in ≥2 of the last 7 windows
- v3-persist: (M-TF or OWL) ATTACK in 3 consecutive windows
Action when the ML gate fires and v2 has not isolated an unprovisioned source in the current incident: FAILOVER (to the provisioned secondary BC; in Run-2 none is provisioned → recorded as FAILOVER_UNAVAILABLE → HOLDOVER). The provisioned GM MAC is never blocked. Release after 5 consecutive windows (30 s) with no ML alarm. After v2 isolates source S at time t, frames from S after t are removed before ML features are computed (models what the protected client sees).
Data: Run-2 full trials (OFF arm for attacks where available, else ON), red-team full-trial variants (all classes × spoofmac, spoofid, thin10, duty5, legalcontent, worst, orig), benign: pre-injection 5 min of all 25 trials + 5 benign trials + OWL stream (segment level).
Metrics: injection mark → first action; action type; missed; false actions/hour on benign; release time.
H2 PASS iff v3-agree takes a correct action on ≥80 % of spoofed full-trial variants where v2 takes none, AND benign false actions ≤1 per 24 h (point estimate, all benign hours pooled), AND 0 blocks of a provisioned MAC.
Clock effect of actions: MODELLED (holdover_model.py; failover = measured standby takeover ~2 s from Run-1 G1b).

## WP3 — remedy choice (H3)
Ground-truth remedy: unprovisioned a1/a2 → ISOLATE(source); a3 → ISOLATE or RATE-LIMIT; c2/c3 → SHIELD; any spoofed-GM variant → FAILOVER/HOLDOVER; benign → NONE. Policies: rule fixed map (v2 output); OWL-NN label map (label → remedy, plus spoof flag = ATTACK with no unprovisioned source → FAILOVER/HOLDOVER); hybrid (rule if it names an unprovisioned source, else OWL). Unit = segment. H3 PASS iff hybrid accuracy > rule (exact McNemar p<0.05), with 0 harmful actions (blocking a provisioned MAC).

## WP4 — port binding (H4, exploratory)
Model: each MAC bound to its lab port (GM→port_GM, attacker→port_ATT); a frame is dropped if its source MAC is bound to a different port. Attacker frames identified by transform provenance. New transforms (attacker-free, insider/on-path): INS_RAMP = GM's own Follow_Up preciseOriginTimestamp + ramp of 1 µs/s; DELAY_ASYM = GM→client Sync/Follow_Up timestamps consistent but +50 µs constant asymmetric delay added from t_inj (implemented as shifting Follow_Up preciseOriginTimestamp by −50 µs, which is equivalent at the client). No pass/fail; report which layer catches each.

## WP5 — software twin (SIMULATED)
Network namespaces + veth inside this sandbox only (never eth0). linuxptp 4.0: GM (master), client with free_running 1, attacker injector. All ptp4l instances free_running 1; no clock is adjusted. Replay orig + spoofid + thin variants of a1/a2 as packet streams. Output: client's measured offset (logged) → WP6 servo model.

## WP6 — clock-servo model (MODELLED)
Reimplements linuxptp 4.0 PI servo (pi.c constants), parent-port acceptance (Sync/FU only from the selected parent portIdentity), simplified BMCA with foreign-master qualification, E2E delay. Input: client-relevant frames from the captures (or WP5 logs). Calibration gate: for all 25 ORIGINAL Run-2 trials, modelled peak |offsetFromMaster| during injection must match the MEASURED pmc peak within one order of magnitude (|log10 ratio| ≤1) for attacks with measured peak >1 ms, and stay <1 ms where measured <1 ms (benign + a3). Pass ≥80 % of trials → VALIDATED; else every WP6 number is UNVALIDATED.

## WP7 — adaptive attacker
Black-box random search + (1+λ) evolution over transform parameters (keep fraction, duty period/on-time, timing jitter, spoof level 0/1/2, legalise content). Budget: 120 evaluations per class (a1, a2), each on 2 slices. Objective: minimise hybrid detection; constraint: WP6 modelled peak offset >1 µs (if WP6 UNVALIDATED: forged accepted frames/s ≥0.1). Report Pareto front and the cheapest evading point per detector.

## WP8 — statistics
Wilson 95 % CI for all rates; exact McNemar for paired comparisons; cluster bootstrap by trial (10,000) for detection-rate differences; seed spread for M-TF; Holm across H1–H3.

## Labels
MEASURED / CALCULATED / MODELLED / SIMULATED / NOT MEASURED on every reported number.
