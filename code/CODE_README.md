# Code bundle - entry points

`PRISM_SPlane_code.zip` holds source only (no virtual environments, caches, data or results). Descriptions below are the first line of each script's own docstring or header comment; "-" means the script has none.

`PRISM_Healer_Lab_Pack_v3_2026-12-11.zip` is the hardware recovery kit exactly as delivered to the lab (Ubuntu 22.04 version, XDP filter via iproute2); see START_HERE.md and KIT/README.md inside it.

| Folder in zip | Contents |
|---|---|
| oran_splane_selfhealing | Software testbed, ingest, discriminator, harness, stats, tests (Aug-Sep 2026) |
| 03_RECOVERY_LOOP_S-PLANE | Recovery loop code and the frozen testbed copy used for the 140-run campaign |
| 09_SESSION2_PREP_rule_v4 | Frozen rule v4 and its freeze record |
| 12_AI_LAYER_V2_work | AI layer v2 pipeline (features, splits, training/evaluation, rule repair, verification) |
| 08_HARDWARE_LAB_work | Hardware Session 1 analysis scripts |
| S2_attack_eval_code | Hardware Session 2 analysis and frozen-detector / AI replay scripts |

## 03_RECOVERY_LOOP_S-PLANE (20 Python files)

- `03_RECOVERY_LOOP_S-PLANE/code/analyse.py` - Score the recovery-loop campaign. Usage: analyse.py <cap_dir> <out_json> [rep list]
- `03_RECOVERY_LOOP_S-PLANE/code/freeze.py` - freeze.py --write : record sha256 of every file the evaluation depends on -> FROZEN_RL.json
- `03_RECOVERY_LOOP_S-PLANE/code/observer.py` - Passive outcome observer, identical in both arms. Polls each RU's PARENT_DATA_SET and
- `03_RECOVERY_LOOP_S-PLANE/code/peek.py` - -
- `03_RECOVERY_LOOP_S-PLANE/code/recovery_loop.py` - S-plane recovery loop: DETECT -> LOCALISE -> DECIDE -> ACT -> VERIFY (-> ROLLBACK).
- `03_RECOVERY_LOOP_S-PLANE/code/report.py` - Evaluate the pre-registered hypotheses from analyse.py output and write the results tables.
- `03_RECOVERY_LOOP_S-PLANE/code/run_one.py` - One recovery-loop run: run_one.py <scenario> <rep> <arm: control|loop>
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/ptp_deep_extract.py` - G.8275.1-aware deep PTP extractor.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/bg_traffic.py` - Non-PTP background/data-plane traffic to contend with PTP at a constrained link.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/decision_rule.py` - FROZEN decision rule: benign-fault vs attack on the O-RAN S-plane.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/decision_rule_v2.py` - decision_rule_v2 -- UNFROZEN DEVELOPMENT EXTENSION.  NOT a frozen artefact.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/decision_rule_v3.py` - decision_rule_v3 -- defect-fix revision of decision_rule_v2.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/evaluate_v4.py` - evaluate_v4 - corrected evaluation of the frozen rule and frozen v2.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/flood.py` - argv: iface dur [burst] [gap_ms] [src_mac]
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/inject.py` - argv: iface kind dur [src_id_hex] [burst] [gap_ms] [seconds]
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/inject_malformed.py` - argv: iface dur src_id_hex [gap_ms]
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/inject_wholesecond.py` - argv: iface dur src_id_hex [gap_ms]
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/randparams.py` - Per-replicate randomised attack/benign parameters, seeded reproducibly by rep number.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/score_v2.py` - Score one run dir with frozen v2; write decision_v2.json. Hash-gates both rules.
- `03_RECOVERY_LOOP_S-PLANE/testbed_frozen_copy/run/score_v3.py` - Score one run dir with frozen v2; write decision_v3.json. Hash-gates both rules.

## 08_HARDWARE_LAB_work (13 Python files)

- `08_HARDWARE_LAB_work/analyse_part6.py` - analyse_part6.py - Part 6 hardware noise floor, 15-minute stability, SW vs HW comparison,
- `08_HARDWARE_LAB_work/build_report_pdf.py` - build_report_pdf.py - Build Hardware Lab Evidence: PTP Baseline, 16 Nov 2026 PDF
- `08_HARDWARE_LAB_work/frozen/decision_rule.py` - FROZEN decision rule: benign-fault vs attack on the O-RAN S-plane.
- `08_HARDWARE_LAB_work/frozen/decision_rule_v3.py` - decision_rule_v3 -- defect-fix revision of decision_rule_v2.
- `08_HARDWARE_LAB_work/frozen/ptp_deep_extract.py` - G.8275.1-aware deep PTP extractor.
- `08_HARDWARE_LAB_work/part2_extract.py` - -
- `08_HARDWARE_LAB_work/part7_coverage.py` - -
- `08_HARDWARE_LAB_work/part9_feasibility.py` - part9_feasibility.py - Compute exact digital-twin distribution parameters from
- `08_HARDWARE_LAB_work/run_part5.py` - run_part5.py - Split baseline PCAPs into 45s segments and score every segment
- `08_HARDWARE_LAB_work/split_pcap.py` - split_pcap.py - Split capture PCAP files into consecutive non-overlapping
- `08_HARDWARE_LAB_work/verify_all.py` - verify_all.py - Part 11 self-verification checks V1-V8.
- `08_HARDWARE_LAB_work/verify_baseline.py` - -
- `08_HARDWARE_LAB_work/write_sha256sums.py` - write_sha256sums.py - Compute SHA-256 of every file under OUT and write OUT/SHA256SUMS.txt.

## 09_SESSION2_PREP_rule_v4 (2 Python files)

- `09_SESSION2_PREP_rule_v4/decision_rule.py` - FROZEN decision rule: benign-fault vs attack on the O-RAN S-plane.
- `09_SESSION2_PREP_rule_v4/decision_rule_v4.py` - decision_rule_v3 -- defect-fix revision of decision_rule_v2.

## 12_AI_LAYER_V2_work (18 Python files)

- `12_AI_LAYER_V2_work/evaluate_v8.py` - V8 Mechanical Hypothesis Evaluator: evaluates H1-H8 strictly against PREREG_V2.md Section 3.5.
- `12_AI_LAYER_V2_work/frozen/decision_rule.py` - FROZEN decision rule: benign-fault vs attack on the O-RAN S-plane.
- `12_AI_LAYER_V2_work/frozen/decision_rule_v3.py` - decision_rule_v3 -- defect-fix revision of decision_rule_v2.
- `12_AI_LAYER_V2_work/frozen/decision_rule_v4.py` - decision_rule_v3 -- defect-fix revision of decision_rule_v2.
- `12_AI_LAYER_V2_work/frozen/ptp_deep_extract.py` - G.8275.1-aware deep PTP extractor.
- `12_AI_LAYER_V2_work/inspect_results.py` - -
- `12_AI_LAYER_V2_work/ptp_features_v2.py` - Time-offset-free, identity-invariant, context-conditioned 6-s PTP window feature extractor (V2).
- `12_AI_LAYER_V2_work/render_report_pdf.py` - Render OUT/report/AI_LAYER_V2_REPORT.md to OUT/report/AI_LAYER_V2_REPORT.pdf via reportlab.
- `12_AI_LAYER_V2_work/repaired_rule.py` - Part 5 AI-synthesized rule repair wrapper around frozen decision_rule_v3.py.
- `12_AI_LAYER_V2_work/splits_v2.py` - Deterministic, leakage-free V2 splits matching PREREG_V2.md Section 3.3.
- `12_AI_LAYER_V2_work/stats_utils_v2.py` - Statistical utilities for AI Layer v2: Wilson 95% CI, exact McNemar test, 2000-resample run bootstrap.
- `12_AI_LAYER_V2_work/step2_reuse_and_rebuild.py` - Part 0 snapshot + Part 2 reuse checks (2a frozen tools, 2b PREV verification & rebuild, 2c injection_intervals).
- `12_AI_LAYER_V2_work/step4a_leakage.py` - Part 4a: Comprehensive pre-training leakage & feature-hygiene checks -> results/leakage_checks.json.
- `12_AI_LAYER_V2_work/step4b_train_eval.py` - Part 4b & 3.7: Train & evaluate M-GBT, M-TF, open-set conformal benign acceptance,
- `12_AI_LAYER_V2_work/step4c_rules.py` - Part 4c: Re-run rules v3, v4 (RAW lab context only), and base on D1, D3, D4 runs and 6s windows.
- `12_AI_LAYER_V2_work/step4d_fusion.py` - Part 4d (H7): D2 offline replay of shadow fusion policy
- `12_AI_LAYER_V2_work/step5_rule_repair.py` - Part 5 (Novelty N6, H8): Automated Rule Repair by AI.
- `12_AI_LAYER_V2_work/verify_v1_v8.py` - V1-V8 Comprehensive Independent Verification -> OUT/report/VERIFICATION.md & results/verification_v1_v8.json.

## S2_attack_eval_code (20 Python files)

- `S2_attack_eval_code/MTF_eval/evaluate_mtf.py` - -
- `S2_attack_eval_code/build_report.py` - attack-frame volume per class from pcap (non-legit sources/kinds), whole attack window = inj+post-bleed
- `S2_attack_eval_code/evaluate.py` - victim features: log-scale offsets
- `S2_attack_eval_code/features.py` - -
- `S2_attack_eval_code/frozen_AI_replay/ai_helpers.py` - -
- `S2_attack_eval_code/frozen_AI_replay/build_windows.py` - -
- `S2_attack_eval_code/frozen_AI_replay/comm_sens.py` - -
- `S2_attack_eval_code/frozen_AI_replay/one.py` - -
- `S2_attack_eval_code/frozen_AI_replay/ptp_features_v2.py` - Time-offset-free, identity-invariant, context-conditioned 6-s PTP window feature extractor (V2).
- `S2_attack_eval_code/frozen_AI_replay/replay_loop.py` - Offline replay of the recovery loop's DETECT->LOCALISE->DECIDE logic on recorded hardware captures.
- `S2_attack_eval_code/frozen_AI_replay/run_rules.py` - -
- `S2_attack_eval_code/frozen_AI_replay/score_ai.py` - -
- `S2_attack_eval_code/frozen_AI_replay/slice.py` - -
- `S2_attack_eval_code/impact2.py` - global benign envelope: pre-periods of all runs (rel 10..299) + whole null runs
- `S2_attack_eval_code/manifest.py` - -
- `S2_attack_eval_code/overnight.py` - -
- `S2_attack_eval_code/parse_pmc.py` - -
- `S2_attack_eval_code/pcap_feat.py` - per-second x (src_mac, msgtype) counts + per-packet records for non-GM sources
- `S2_attack_eval_code/pcap_trials.py` - -
- `S2_attack_eval_code/slave_impact.py` - -

## oran_splane_selfhealing (70 Python files)

- `oran_splane_selfhealing/benchmark/__init__.py` - Benchmark harness.
- `oran_splane_selfhealing/benchmark/run.py` - -
- `oran_splane_selfhealing/discriminator/__init__.py` - H0-vs-H1 discriminator.
- `oran_splane_selfhealing/discriminator/model.py` - -
- `oran_splane_selfhealing/discriminator/openset.py` - -
- `oran_splane_selfhealing/evasion/__init__.py` - Realizable detector-evasion research components.
- `oran_splane_selfhealing/evasion/harness.py` - -
- `oran_splane_selfhealing/evasion/victim_transformer.py` - -
- `oran_splane_selfhealing/faults/__init__.py` - Fault and attack injectors with deterministic labels.
- `oran_splane_selfhealing/faults/injectors.py` - -
- `oran_splane_selfhealing/fronthaul_sim/__init__.py` - Pure-Python O-RAN fronthaul S-plane timing simulator.
- `oran_splane_selfhealing/fronthaul_sim/simulator.py` - -
- `oran_splane_selfhealing/harness/__init__.py` - netem/linuxptp realism harness (Tier 2). See netem_harness.sh.
- `oran_splane_selfhealing/harness/run_netem_scenarios.py` - -
- `oran_splane_selfhealing/healing/__init__.py` - Governed self-healing control loop.
- `oran_splane_selfhealing/healing/loop.py` - -
- `oran_splane_selfhealing/ingest/__init__.py` - Real-data ingestion adapters (Tier 2).
- `oran_splane_selfhealing/ingest/linuxptp_ingest.py` - -
- `oran_splane_selfhealing/ingest/pcap_ingest.py` - -
- `oran_splane_selfhealing/ingest/ptp_wire.py` - -
- `oran_splane_selfhealing/ingest/schema.py` - -
- `oran_splane_selfhealing/ingest/sync_status.py` - -
- `oran_splane_selfhealing/scripts/analyze_live_validation.py` - -
- `oran_splane_selfhealing/scripts/analyze_problem_localization.py` - Localize S-plane problems from the curated 2026-08-30 dataset bundle.
- `oran_splane_selfhealing/scripts/audit_state.py` - -
- `oran_splane_selfhealing/scripts/build_project_walkthrough.py` - -*- coding: utf-8 -*-
- `oran_splane_selfhealing/scripts/build_results_workbook.py` - -
- `oran_splane_selfhealing/scripts/build_technical_report.py` - -*- coding: utf-8 -*-
- `oran_splane_selfhealing/scripts/calibrate_real.py` - -
- `oran_splane_selfhealing/scripts/live_collect.py` - -
- `oran_splane_selfhealing/scripts/live_loop.py` - -
- `oran_splane_selfhealing/scripts/make_synthetic_pcap.py` - -
- `oran_splane_selfhealing/scripts/prepare_timesafe_sessions.py` - -
- `oran_splane_selfhealing/scripts/run_all.py` - -
- `oran_splane_selfhealing/scripts/run_evasion_phase0.py` - -
- `oran_splane_selfhealing/scripts/run_evasion_replay_pilot.py` - -
- `oran_splane_selfhealing/scripts/run_ml_vs_rule_comparison.py` - -
- `oran_splane_selfhealing/scripts/run_tier2.py` - -
- `oran_splane_selfhealing/stats/__init__.py` - Statistical hardening (Tier 2): multi-seed confidence intervals and
- `oran_splane_selfhealing/stats/gnss_eval.py` - -
- `oran_splane_selfhealing/stats/multiseed.py` - -
- `oran_splane_selfhealing/stats/multisource_eval.py` - -
- `oran_splane_selfhealing/stats/openset_eval.py` - -
- `oran_splane_selfhealing/stats/persistence_eval.py` - -
- `oran_splane_selfhealing/stats/twin_validation.py` - -
- `oran_splane_selfhealing/telemetry/__init__.py` - Telemetry feature extraction.
- `oran_splane_selfhealing/telemetry/features.py` - -
- `oran_splane_selfhealing/tests/conftest.py` - Shared test configuration for the evasion module.
- `oran_splane_selfhealing/tests/test_bmca_features.py` - -
- `oran_splane_selfhealing/tests/test_calibrate_real.py` - -
- `oran_splane_selfhealing/tests/test_dataset.py` - -
- `oran_splane_selfhealing/tests/test_dos_attack.py` - -
- `oran_splane_selfhealing/tests/test_empirical_software_pilot.py` - -
- `oran_splane_selfhealing/tests/test_evasion_harness.py` - -
- `oran_splane_selfhealing/tests/test_evasion_victim.py` - -
- `oran_splane_selfhealing/tests/test_gnss_timesource.py` - -
- `oran_splane_selfhealing/tests/test_healing.py` - -
- `oran_splane_selfhealing/tests/test_ingest_tier2.py` - -
- `oran_splane_selfhealing/tests/test_live_detection_causality.py` - S9: falsifiable checks that the frozen detector is usable live.
- `oran_splane_selfhealing/tests/test_live_validation.py` - -
- `oran_splane_selfhealing/tests/test_missing_data_safety.py` - -
- `oran_splane_selfhealing/tests/test_multisource.py` - -
- `oran_splane_selfhealing/tests/test_openset.py` - -
- `oran_splane_selfhealing/tests/test_persistence_eval.py` - -
- `oran_splane_selfhealing/tests/test_simulator.py` - -
- `oran_splane_selfhealing/tests/test_stats_tier2.py` - -
- `oran_splane_selfhealing/tests/test_streaming_discriminator_v1.py` - -
- `oran_splane_selfhealing/tools/ptp_deep_extract.py` - G.8275.1-aware deep PTP extractor.
- `oran_splane_selfhealing/twin/__init__.py` - Digital twin forecasts for candidate recovery actions.
- `oran_splane_selfhealing/twin/model.py` - -
