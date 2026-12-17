# Datasets

Every dataset collected in this worklet, attached to the GitHub release [`prism-final-2026-12-17`](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/tag/prism-final-2026-12-17). Files are too large for git (two exceed GitHub's 100 MB per-file limit), so they are release assets. Each zip was CRC-tested and hashed before upload; verify a download with `sha256sum`.

## Software testbed (linuxptp, isolated virtual network)

| File | Collected | Contents | Paper | Size | SHA-256 |
|---|---|---|---|---:|---|
| [data_software_testbed_aug_and_b6_2026-08_10.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_software_testbed_aug_and_b6_2026-08_10.zip) | Aug–Oct 2026 | Real software-testbed telemetry and captures (netem baseline, PDV, loss, holdover, fail-closed runs) with our deep PTP extractions, and the B6 two-machine drift measurement of 2 Oct. Simulator-only columns are inert constants (see its datasheet). | — | 0.8 MB | `697ba5472f4c2bc11b343e4acbd159aa14b1cad38eae05603063484fdefabbd6` |
| [data_software_pilot_runs_2026-09.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_software_pilot_runs_2026-09.zip) | Sep 2026 | Software-network pilot: all run folders (v3–v5, S11, S14, S15 incl. the aborted S15 attempt, smoke runs, two-path and two-segment spikes). Scripts and reports are in outputs/empirical_software_network_pilot_v1/ of this repo. | — | 7.0 MB | `4995db3afda08b2a7470c751c80d6387b25f507468a4c843ab0196602e666e81` |
| [data_software_pilot_s13_s14_2026-09.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_software_pilot_s13_s14_2026-09.zip) | Sep 2026 | Pilot S13/S14 packet-level datasets (CSV/XLSX), kept out of git for size. | — | 78.9 MB | `7c7dda559e7101d6132f74fdc83457791041b826e21efe6c212757db66e7ee57` |
| [data_software_detection_168runs.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_software_detection_168runs.zip) | Sep 2026 | 168-run detection campaign (14 scenarios × 12 runs): campaign archive, EVALUATION_V4.json, audit report. | IV-A | 16.1 MB | `ccafc488fb640be0a98d7ba3d1597b393ad7f3a064f24ca5fab933c34237e09c` |
| [data_software_recovery_140runs.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_software_recovery_140runs.zip) | Oct 2026 | 140-run pre-registered recovery campaign: pre-registration, design, results, frozen testbed copy. | IV-B | 29.2 MB | `e436f73cf3085bb0fdb2886b87cdd02b90cd54ad9411a9caef89b0b3e7916f41` |

## Hardware lab (four PCs: PC1 capture, PC2 grandmaster, PC3 client, PC4 attacker / standby GM)

| File | Collected | Contents | Paper | Size | SHA-256 |
|---|---|---|---|---:|---|
| [data_hw_session1_baseline_2026-11-16.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_hw_session1_baseline_2026-11-16.zip) | 16 Nov 2026 | Session 1: 4.19 h benign baseline — raw captures and logs, results, report. | IV-C | 106.8 MB | `c4b00c66f0640c394a17c781bff43d4895e2ea05f68787a5fc77747a30e2afa8` |
| [data_hw_session2_attacks_2026-12-08.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_hw_session2_attacks_2026-12-08.zip) | 8 Dec 2026 | Session 2: five attacks (a1 forged Sync, a2 rogue GM, a3 Delay_Req flood, c2 malformed, c3 whole-second), CPU-stress and null controls, 11.5 h overnight benign; logs from all four PCs plus the 11 Dec evaluation. | IV-D–F | 106.6 MB | `43dbec11033abcdaf36b6395199db9f1b096ad15077cd5acadba67460ca2caa1` |
| [data_healer_prereg_2026-12-11.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_healer_prereg_2026-12-11.zip) | 11 Dec 2026 | Healer pre-registration, addenda, contexts and freeze records for the recovery trials. | IV-I | 0.0 MB | `020ba6e47a974174c64493714c96d8ca8a338df9d46602cb29e3281be707102f` |
| [raw_hw_recovery_pc3_run1_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc3_run1_only.zip) | 14 Dec 2026 | Run 1, PC3 (client + healer): healer jsonl, pmc/ptp4l logs, events, pre-registered analysis. | IV-I | 3.6 MB | `748bd08a636979c449b3fd5d26a58f05075317a8a42c2f897b1eb40e7bc58b22` |
| [raw_hw_recovery_pc2_run1_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc2_run1_only.zip) | 14 Dec 2026 | Run 1, PC2 (grandmaster): ptp4l and pmc logs, events. | IV-I | 0.6 MB | `a9eed924b934931c5e53759d22b28d82701937a3b246d6b7d6e256a57bf656fa` |
| [raw_hw_recovery_backupgm_attack_run2.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_backupgm_attack_run2.zip) | 14 Dec 2026 | Run 1 despite its name: PC4 as standby GM taking over. | IV-I | 1.3 MB | `bc6ff60bf964e85f58d49e2b3fa0593ae9f861048f7c2b78bb55878c85b5e132` |
| [raw_hw_recovery_capture_attack_run2.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_capture_attack_run2.zip) | 14 Dec 2026 | Run 1 despite its name: PC1 events only (capture was started on a non-existent interface). | IV-I | 0.1 MB | `30698644de899fb23aadc8fd14ad57b3ae8c76d69c7665f3211615c8fabd5f5c` |
| [raw_hw_recovery_pc1_run2_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc1_run2_only.zip) | 15 Dec 2026 | Run 2, PC1: six packet captures (238 MB unpacked) from lead-in to end, events. | IV-I, IV-J, IV-K | 46.7 MB | `3df7c5e7158383a86a898c39cf3679f900a7f3e40d107251febfd43dcc032ebb` |
| [raw_hw_recovery_pc2_run2_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc2_run2_only.zip) | 15 Dec 2026 | Run 2, PC2 (grandmaster): ptp4l and pmc logs, events. | IV-I | 1.0 MB | `26a898cb86856228e4bc7463ab6743429c5b7e7dd53079a9d6e4c66aa79b6b3f` |
| [raw_hw_recovery_pc3_run2_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc3_run2_only.zip) | 15 Dec 2026 | Run 2, PC3 (client + healer): healer jsonl, pmc/ptp4l logs, events, pre-registered analysis. | IV-I | 2.4 MB | `bdfcf58517c94adea705773df590df5e08fa48437cfd2e472d6b5abc5c6cd84d` |
| [raw_hw_recovery_pc4_run2_only.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/raw_hw_recovery_pc4_run2_only.zip) | 15 Dec 2026 | Run 2, PC4 (attacker): attack launch logs per trial. | IV-I | 0.0 MB | `f76a8bd137307493c45b19ceba8d951410b8a48ad69c01679ea19c26514f3641` |
| [data_hw_recovery_runs_analysis_2026-12-16.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_hw_recovery_runs_analysis_2026-12-16.zip) | 16 Dec 2026 | Derived analysis of Runs 1–2: wire check, latency, secondary AI re-test, reproduction gate. | IV-I, IV-J | 19.1 MB | `309c0af0848acd180a59d2eae4e0c09e87119071be57f5d4b673e92e57635914` |

## AI layer and offline evaluation

| File | Collected | Contents | Paper | Size | SHA-256 |
|---|---|---|---|---:|---|
| [data_ai_layer_v2.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/data_ai_layer_v2.zip) | 22 Nov 2026 | AI layer v2: pre-registration, feature tables, results, report. | IV-G | 17.5 MB | `68c0809a36a746731e43a03023989a58a7e3f11982dcf6c8ca6f9e1cfe0e654d` |
| [offline_evaluation_inputs_2026-12-16.zip](https://github.com/platynom/oran-splane-self-healing-digital-twin/releases/download/prism-final-2026-12-17/offline_evaluation_inputs_2026-12-16.zip) | 16 Dec 2026 | Frozen working inputs of the offline evaluation (window/segment features, commissioned models, deep CSVs of the Run 2 trials, memory, red-team results). Code and outputs are in code/offline_evaluation/. | IV-K | 188.4 MB | `bef50877bf67254c71cdfef0ce839f9409a799596ac4198eb1be992983c25acb` |

## Notes

- Hardware host clocks were not synchronized; every machine's marks are on its own clock.
- Two Run 2 transfers (gm_attack_run2.zip, slave_attack_run2.zip) arrived truncated and are not included; their content is complete in the pc*_run2_only files.
- Transformed red-team captures (~5 GB) are not stored; `code/offline_evaluation/23_REDTEAM_OFFLINE_2026-12-16/transforms.py` regenerates them from the Run 2 captures.

## Deliberately not published

- **Public TIMESAFE captures** (used for the transfer test): third-party data, obtain it from its authors.
- **August 2026 ML-pipeline datasets** (`dataset/illegitimate`, `outputs/manual_dataset_combined`): withdrawn. Our own audit classified part of them as containing fabricated (simulated, realistic-looking) values; they are not evidence.
- **Pre-session USB capture of 5 Dec** and the 11 Dec analysis-input copies: not used in the paper.

Original data notes from the submission package: [DATA_README_original.md](DATA_README_original.md), [DATA_README_ADDENDUM_v2.md](DATA_README_ADDENDUM_v2.md), [README_RAW_RUNS.md](README_RAW_RUNS.md).
