# Data added in bundle v2 (16 Dec 2026)

- raw_hw_recovery_runs/: unchanged raw transfers of Runs 1 and 2 (see README_RAW_RUNS.md inside).
- data_hw_recovery_runs_analysis_2026-12-16.zip:
  - run1_preregistered_analysis/, run2_preregistered_analysis/: per-trial outputs of the hashed analyse_healer.py (trials_run*.csv, RESULTS_run*.md).
  - run2_wire_and_latency/: injected condition counted on the wire per trial (wire_check.json) and healer reaction times on PC3's clock (latency_pc3clock.csv), with a report.
  - run2_secondary_ai/: pre-registered M-TF / M-GBT / v4 re-test on the Run 2 captures. Contains windows, per-segment verdicts, the fusion table and a report.
  - reproduction_gate_8dec/: the frozen evaluation reproduced byte for byte on the 8 Dec data in the analysis environment, run before scoring Run 2.
All earlier datasets are unchanged copies from the 13 Dec bundle (DATA_README.md).

## Added for paper v2.1 (17 Dec 2026) - referenced, not copied
The offline evaluations in paper v2.1 Sec. III-E and IV-K use only the datasets above. Their code and outputs are kept once, in 07_Offline_Evaluation/ of this bundle (moved there on 17 Dec, contents unchanged):
- 20_APPROACH_BENCHMARK_2026-12-16: method comparison (protocol sha256 071e8361...).
- 21_IMPROVEMENTS_2026-12-16: rule v6, content shield, healer v2 replays.
- 22_SELF_LEARNING_OWL_2026-12-16: self-learning memory (protocol sha256 b5bde353...).
- 23_REDTEAM_OFFLINE_2026-12-16: red-team transformations and scores (plan sha256 7cee917f...).
- 24_OFFLINE_HYBRID_HEALING_2026-12-16: leave-one-attack-out, healer v3, port binding and insider transformations, servo model (protocol sha256 d055919c...), including the retrained models.

## Added 18 Dec 2026 - earlier software datasets (not used for the paper's numbers)
software_pilots_2026-08_10/ holds the three earlier software datasets that are also in the GitHub repository (data/archives), so that the Drive package and the repository contain the same data:
- data_software_testbed_aug_and_b6_2026-08_10.zip (Aug-Oct 2026): real software-testbed telemetry and captures (netem baseline, PDV, loss, holdover, fail-closed runs) and the B6 two-machine drift measurement of 2 Oct.
- data_software_pilot_runs_2026-09.zip (Sep 2026): software-network pilot run folders (v3-v5, S11, S14, S15 incl. the aborted S15 attempt, smoke runs, two-path and two-segment spikes).
- data_software_pilot_s13_s14_2026-09.zip (Sep 2026): pilot S13/S14 packet-level datasets (CSV/XLSX).
The withdrawn August 2026 ML-pipeline datasets are not included anywhere.
