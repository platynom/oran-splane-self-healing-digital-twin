# Healer preregistration addendum v3

supersedes v2 (sha256 a0fffbbf50a509566883e6b11f9e9d5fba7fc8a6600c899a2db15698547047c6); recorded before any trial; reason: run order changed (Run 1 = backup-GM run, Run 2 = attack/healer run), contexts renamed by role, PC4 listed as an emulated GM without GPS, M-GBT seed determinism disclosed.

## Secondary offline analysis

After both healer runs, evaluate Run 12 M-TF_ctx and M-GBT_ctx, rotation 0 and seeds 0–4, on the new run PCAPs. This analysis has no effect on healer actions. Calibrate each run using only its own initial 15-minute lead-in. Use alpha 0.05 and the frozen feature, inference, and calibration code listed in `FREEZE_v3.json`. The 8 December 2026 data is development data and may not be used to choose any setting.

## 1. Segments

Use the segments built by `build_windows.py`: up to seven 6-second windows per segment, scored only when there are at least five windows. This matches the 8 December reference scorer. For each model seed, call a segment ATTACK if at least two windows are ATTACK. Otherwise call it UNKNOWN if at least one window is UNKNOWN, and BENIGN otherwise.

## 2. Frozen analysis files

`FREEZE_v3.json` records SHA-256 for both scoring scripts, the window builder, feature extraction and calibration helpers, the frozen packet extractor and v4 detector, their project-local Python imports, every M-TF_ctx and M-GBT_ctx model and calibrator used, and both context files.

## 3. Endpoints and fusion

Report the attack-segment ATTACK rate per class. Report benign-segment ATTACK and UNKNOWN rates separately for Run 1 (backup-GM run): b3, b3b, b4, and pre-event windows. For Run 2 (attack/healer run), report them separately for null, b2, and pre-event windows.

The v4 verdict for each eligible segment is `decision_rule_v4.decide_v2` on that segment's nominal 42-second interval of frames from the same run, with that run's frozen v4 context file. M-TF_ctx calls a segment ATTACK for fusion when at least three of its five seed-level segment verdicts are ATTACK. Report the per-seed results as well.

M-GBT_ctx seeds 0-4 produce identical predictions (verified: max |p| difference 0.0 on the 8 Dec windows; identical calibrator sha256 cca336e9...). M-GBT_ctx is reported as ONE model; seed-level results are not independent. M-TF_ctx seeds differ and the 3-of-5 rule applies to M-TF_ctx only.

Disclosure only: on all 8,525 8 December windows, the maximum absolute predict_proba difference across the five M-ID seeds was 0.0 across both probability columns. The five M-ID calibrators share SHA-256 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0. M-ID is outside the prespecified comparison.

Report the following fixed comparisons without tuning.

- (a) v4 alone.
- (b) v4 ATTACK OR M-TF_ctx ATTACK.
- (c) v4 ATTACK OR M-TF_ctx ATTACK on both the current segment and the immediately previous segment of the same run.

## 4. Run contexts

| Run | Frozen v4 context | GM allowlist | Provisioned backup GM | Emulated GM identities for v4 |
| --- | --- | --- | --- | --- |
| Run 1: backup-GM run (first) | `context_run1_backupgm_v3.json` | `2c58b9fffe943fba`, `8cdcd4fffe541d1f` | `8cdcd4fffe541d1f` | `2c58b9fffe943fba`, `8cdcd4fffe541d1f` |
| Run 2: attack/healer run | `context_run2_attack_v3.json` | `2c58b9fffe943fba` | None | `2c58b9fffe943fba` |

In Run 1, PC4 is the emulated backup GM without GPS. For AI feature extraction and scoring, copy the run's context in memory and set `emulated_gm_identities = []`, as in the 8 December analysis. The run allowlist and provisioned backup stay the same for both consumers.

## Before the first trial

This addendum must be copied verbatim into the main healer preregistration (S3_HEALER_KIT) and its sha256 listed in that kit's FREEZE.json before the first trial.
