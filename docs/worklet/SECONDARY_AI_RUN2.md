# Pre-registered secondary AI analysis on Run 2 captures (15 Dec 2026), run 16 Dec 2026

Protocol: PREREG_HEALER_ADDENDUM_v3.md (sha256 6f3be9f5…) with FREEZE_v3.json, recorded 11 Dec before any trial. The analysis has no effect on healer actions.
Run 1 cannot be scored because PC1 recorded no packets in Run 1. This is a permanent gap.

## Integrity
- All 28 frozen inputs used here match FREEZE_v3.json: scripts, v4, extractor, training classes, 10 models, 10 calibrators and the Run-2 context.
- Environment differs from the 8 Dec one: Python 3.13.18, torch 2.10.0+cu128 run on CPU, scikit-learn 1.8.0. The 8 Dec run used Python 3.14.2 with torch 2.10.0+cpu.
- **Reproduction gate PASS** in this environment. The frozen evaluate_mtf.py (path-adjusted only) reproduced ai_summary.csv (18 rows), comm_sensitivity.txt, mtf_summary.csv and mtf_comm_sensitivity.txt byte-identically (after line-ending normalisation) on the 8 Dec data.
- M-GBT_ctx seeds 0–4: max |p| difference 0.0 on the Run 2 windows. Reported as one model, as pre-registered.

## Slicing (decided before any Run-2 model output was seen)
- The lead-in is PC1 marks leadin_run2_start..end: 15 min, 147 commissioning windows.
- Attack trial __pre = trial start + 0..300 s. __inj = first injected frame on the wire (wire_check.json) + 0..120 s.
- Benign trials (null ×3, b2 ×2) are scored on __full.
- OFF repeats are renamed r4–r6 so the frozen build_windows.py runs unmodified.
- Result: 1,850 evaluated windows and 270 segments.

## Results (S-HW-COMM, alpha 0.05, segment rule ≥2 ATTACK windows)
| Group | Truth | Segments | v4 ATTACK | M-TF_ctx 3-of-5 ATTACK | M-GBT_ctx ATTACK / UNKNOWN | (b) v4 OR M-TF | (c) two consecutive |
|---|---|---|---|---|---|---|---|
| a1 forged Sync | attack | 18 | 1.00 | 1.00 | 1.00 / 0.00 | 1.00 | 0.67* |
| a2 rogue GM | attack | 18 | 1.00 | 1.00 | 1.00 / 0.00 | 1.00 | 0.67* |
| a3 Delay_Req flood | attack | 12 | 0.00 | 1.00 | 0.00 / 1.00 | 1.00 | 0.67* |
| c3 whole-second | attack | 12 | 1.00 | 1.00 | 0.00 / 1.00 | 1.00 | 0.67* |
| null switch | benign | 42 | 0.00 | 0.00 | 0.00 / 0.14 | 0.00 | 0.00 |
| b2 CPU stress on GM | benign | 28 | 0.00 | 0.00 | **0.21** / 0.11 | 0.00 | 0.00 |
| pre-event | benign | 140 | 0.00 | 0.00 | 0.00 / 0.16 | 0.00 | 0.00 |

\* Each injection slice has 3 segments. Rule (c) needs the previous segment of the same slice, so the first segment can never fire. 0.67 therefore means every eligible segment fired.

Findings:
- v4 alone: 0 false ATTACK on 210 benign segments. It detects a1, a2 and c3 in every segment and misses the flood in every segment, as on 8 Dec (v4 has no D4).
- M-TF_ctx (3-of-5): every attack segment of all four classes is ATTACK; 0/210 benign segments are ATTACK.
  - The seeds still disagree. All five agree on only 31.9 % of segments.
  - Pooled over seeds, the benign result is 0.57 % ATTACK and 65.7 % UNKNOWN. Seeds 1, 3 and 4 abstain on 95–100 % of benign segments.
- M-GBT_ctx: **6/28 b2 segments ATTACK.** All six fall inside the two 120 s CPU-stress windows (segments 7–9 of each trial). This is a false alarm on a benign look-alike that v4 and M-TF did not raise. M-GBT abstains (UNKNOWN) on all flood and whole-second segments, as on 8 Dec.
- Fusion (b), v4 OR M-TF_ctx: 60/60 attack segments ATTACK and 0/210 benign segments ATTACK. With n = 210 the 95 % Wilson upper bound on the benign false-ATTACK rate is 1.8 %.
- Uncalibrated ("as trained") models are not usable. M-TF_ctx returns ATTACK on 55.8 % of benign seed-segments. M-GBT_ctx abstains on 97 % of benign segments.

## Limitations
- One run, one testbed, the same attacker host and the same four attack tools as the development data (8 Dec). This is a re-test on new captures, not an open-set test.
- The segments are not independent: consecutive segments come from the same trial.
