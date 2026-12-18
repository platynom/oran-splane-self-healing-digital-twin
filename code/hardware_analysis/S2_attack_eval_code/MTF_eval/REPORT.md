# M-TF evaluation on 8 December hardware data

## Environment

CPU inference in the original Run 11 environment reused by Run 12.

- Python 3.14.2
- scikit-learn 1.8.0
- PyTorch 2.10.0+cpu
- NumPy 2.4.1
- pandas 2.3.3
- PyArrow 26.0.0
- SciPy 1.17.0
- joblib 1.5.3

Run 12 PROGRESS.md identifies the interpreter. Run 11 PROGRESS.md and its requirements_frozen.txt record the package pins.

Validated saved SHA-256 values for all 8 frozen replay inputs and references.

## Reproduction gate

**PASS.** All 18 summary rows and all three commissioning-sensitivity lines match exactly after normalizing line endings. The only source adjustment was the model directory.

### ai_summary.csv

~~~csv
model,cal,mode,benign_segs,benign_ATTACK_rate,benign_UNKNOWN_rate,a1_forged_sync,a2_fake_gm,a3_flood,c2_malformed,c3_wholesecond
M-GBT_ctx,S-HW (as trained),pred_a05,5635,0.0,1.0,1.00/0.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_ctx,S-HW (as trained),pred_a10,5635,0.0,1.0,0.00/1.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_ctx,S-HW (as trained),pred_argmax,5635,0.0026619343389529724,0.0,1.00/0.00,1.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
M-GBT_ctx,S-HW-COMM (lead-in recalibrated),pred_a05,5635,0.0,0.38686779059449866,1.00/0.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_ctx,S-HW-COMM (lead-in recalibrated),pred_a10,5635,0.0,0.4880212954747116,0.00/1.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_ctx,S-HW-COMM (lead-in recalibrated),pred_argmax,5635,0.0026619343389529724,0.0,1.00/0.00,1.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
M-GBT_noctx,S-HW (as trained),pred_a05,5635,0.0,1.0,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_noctx,S-HW (as trained),pred_a10,5635,0.0,1.0,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_noctx,S-HW (as trained),pred_argmax,5635,0.0,0.0,0.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
M-GBT_noctx,S-HW-COMM (lead-in recalibrated),pred_a05,5635,0.0,0.38331854480922806,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_noctx,S-HW-COMM (lead-in recalibrated),pred_a10,5635,0.0,0.48535936113575867,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-GBT_noctx,S-HW-COMM (lead-in recalibrated),pred_argmax,5635,0.0,0.0,0.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
M-ID,S-HW (as trained),pred_a05,5635,0.0,1.0,1.00/0.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-ID,S-HW (as trained),pred_a10,5635,0.0,1.0,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-ID,S-HW (as trained),pred_argmax,5635,0.0,0.0,0.00/0.00,1.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
M-ID,S-HW-COMM (lead-in recalibrated),pred_a05,5635,0.0,0.385980479148181,1.00/0.00,1.00/0.00,0.00/1.00,0.00/1.00,0.00/1.00
M-ID,S-HW-COMM (lead-in recalibrated),pred_a10,5635,0.0,0.4889086069210293,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00,0.00/1.00
M-ID,S-HW-COMM (lead-in recalibrated),pred_argmax,5635,0.0,0.0,0.00/0.00,1.00/0.00,0.00/0.00,0.00/0.00,0.00/0.00
~~~

### comm_sensitivity.txt

~~~text
lead-in 15 min | benign segs 1127 UNKNOWN 0.39 ATTACK 0.000 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A0.00/U1.00', 'c2_malformed': 'A0.00/U1.00', 'c3_wholesecond': 'A0.00/U1.00'}
lead-in + 2 h overnight | benign segs 959 UNKNOWN 0.27 ATTACK 0.000 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A0.00/U1.00', 'c2_malformed': 'A0.00/U1.00', 'c3_wholesecond': 'A0.00/U1.00'}
lead-in + 6 h overnight | benign segs 623 UNKNOWN 0.23 ATTACK 0.000 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A0.00/U1.00', 'c2_malformed': 'A0.00/U1.00', 'c3_wholesecond': 'A0.00/U1.00'}
~~~

## Transformer replay

Row alignment verified for 8,525 6-second windows and the (8525, 64, 23) sequence array. After the frozen null-switch filter, 8,321 windows remained. The lead-in supplied 147 commissioning windows.
Used 61 core columns and 12 context columns. Conformal k=5, alpha 0.05 and 0.10, unchanged thresholds, CPU inference only, seeds 0–4.
Kept the supplied segment IDs. Windows per evaluated segment: {5: 15, 7: 1157}. The original builder retains final segments with five or six windows. The 42-second nominal window and those short tails were kept for parity.
Output contains 70,320 segment verdicts. Summary counts pool the five seeds exactly as the reference scorer does.

## Results

Attack-class cells are ATTACK share / UNKNOWN share. Benign counts are pooled seed-segment verdicts.

| model | cal | mode | benign_segs | benign_ATTACK_rate | benign_UNKNOWN_rate | a1_forged_sync | a2_fake_gm | a3_flood | c2_malformed | c3_wholesecond |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M-TF_ctx | S-HW (as trained) | pred_a05 | 5635 | 0.5577639751552795 | 0.4422360248447205 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_ctx | S-HW (as trained) | pred_a10 | 5635 | 0.5577639751552795 | 0.4422360248447205 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_ctx | S-HW (as trained) | pred_argmax | 5635 | 0.6195208518189884 | 0.0 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_ctx | S-HW-COMM (lead-in recalibrated) | pred_a05 | 5635 | 0.022005323868677908 | 0.7320319432120674 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_ctx | S-HW-COMM (lead-in recalibrated) | pred_a10 | 5635 | 0.03691215616681455 | 0.7570541259982254 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_ctx | S-HW-COMM (lead-in recalibrated) | pred_argmax | 5635 | 0.6195208518189884 | 0.0 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW (as trained) | pred_a05 | 5635 | 1.0 | 0.0 | 1.00/0.00 | 1.00/0.00 | 0.67/0.33 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW (as trained) | pred_a10 | 5635 | 1.0 | 0.0 | 1.00/0.00 | 1.00/0.00 | 0.56/0.44 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW (as trained) | pred_argmax | 5635 | 1.0 | 0.0 | 1.00/0.00 | 1.00/0.00 | 0.58/0.00 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW-COMM (lead-in recalibrated) | pred_a05 | 5635 | 0.05235137533274179 | 0.9476486246672582 | 1.00/0.00 | 1.00/0.00 | 0.67/0.33 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW-COMM (lead-in recalibrated) | pred_a10 | 5635 | 0.0878438331854481 | 0.9121561668145519 | 1.00/0.00 | 1.00/0.00 | 0.56/0.44 | 1.00/0.00 | 1.00/0.00 |
| M-TF_noctx | S-HW-COMM (lead-in recalibrated) | pred_argmax | 5635 | 1.0 | 0.0 | 1.00/0.00 | 1.00/0.00 | 0.58/0.00 | 1.00/0.00 | 1.00/0.00 |

### mtf_comm_sensitivity.txt

~~~text
lead-in 15 min | benign segs 1127 UNKNOWN 0.73 ATTACK 0.022 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A1.00/U0.00', 'c2_malformed': 'A1.00/U0.00', 'c3_wholesecond': 'A1.00/U0.00'}
lead-in + 2 h overnight | benign segs 959 UNKNOWN 0.70 ATTACK 0.011 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A1.00/U0.00', 'c2_malformed': 'A1.00/U0.00', 'c3_wholesecond': 'A1.00/U0.00'}
lead-in + 6 h overnight | benign segs 623 UNKNOWN 0.66 ATTACK 0.029 | {'a1_forged_sync': 'A1.00/U0.00', 'a2_fake_gm': 'A1.00/U0.00', 'a3_flood': 'A1.00/U0.00', 'c2_malformed': 'A1.00/U0.00', 'c3_wholesecond': 'A1.00/U0.00'}
~~~

## Three independent segment checks

Fixed random seed 20261211, M-TF_ctx seed 0, lead-in recalibrated, alpha 0.05. Counts below were recomputed from the saved prediction vectors independently of the aggregation function.

- overnight_56__full#seg0 (overnight, full): BENIGN / UNKNOWN / UNKNOWN / BENIGN / BENIGN / BENIGN / BENIGN. ATTACK=0, UNKNOWN=2. Recomputed UNKNOWN, CSV UNKNOWN.
- overnight_06__full#seg7 (overnight, full): BENIGN / BENIGN / UNKNOWN / BENIGN / BENIGN / BENIGN / BENIGN. ATTACK=0, UNKNOWN=1. Recomputed UNKNOWN, CSV UNKNOWN.
- overnight_00__full#seg2 (overnight, full): BENIGN / BENIGN / BENIGN / BENIGN / BENIGN / BENIGN / BENIGN. ATTACK=0, UNKNOWN=0. Recomputed BENIGN, CSV BENIGN.

## Not done

None.

## Original-file verification

All 107 original inputs retained their file size and modification time.

## Model and calibrator SHA-256

- M-GBT_ctx_rot0_seed0.joblib: 695a82ed415e61e2b1e8aa70c46c1e0e6361187dbe41baf1a445e66e6bbc8a00
- M-GBT_ctx_rot0_seed0_cal.joblib: cca336e98770561f79b5fda089d911fefff429259c940b7be7bd870d4664f4c2
- M-GBT_ctx_rot0_seed1.joblib: 1144f6c4fd7921a6902b9ed845b959410bc3bfda7e5a47c89a0e2fa23ee6e865
- M-GBT_ctx_rot0_seed1_cal.joblib: cca336e98770561f79b5fda089d911fefff429259c940b7be7bd870d4664f4c2
- M-GBT_ctx_rot0_seed2.joblib: 8d26fc2768d613be76f9016dd9893b29c2740f2eee04d07386122cff335550e4
- M-GBT_ctx_rot0_seed2_cal.joblib: cca336e98770561f79b5fda089d911fefff429259c940b7be7bd870d4664f4c2
- M-GBT_ctx_rot0_seed3.joblib: c2a6a93836faf700c97cf9a03bd8c759367d1931806e32ecc72935e967337e8c
- M-GBT_ctx_rot0_seed3_cal.joblib: cca336e98770561f79b5fda089d911fefff429259c940b7be7bd870d4664f4c2
- M-GBT_ctx_rot0_seed4.joblib: cf799e03f7a41b4c1da15b047c88dfbac6da1832f0166763d01326c349ec0b0f
- M-GBT_ctx_rot0_seed4_cal.joblib: cca336e98770561f79b5fda089d911fefff429259c940b7be7bd870d4664f4c2
- M-GBT_noctx_rot0_seed0.joblib: 6a6bfa541e1ee476efdc8151ea8a8fbbd354bdc134bb797975d0c2e59e22ef70
- M-GBT_noctx_rot0_seed0_cal.joblib: a723442b7764db13216e0f74dd9a503eea5fe7fe11e75886d5e1a13711e41ace
- M-GBT_noctx_rot0_seed1.joblib: 16a3f3519c8d5a4ba48480f07cdd95979718530f071e2dcd87748eab2aad396d
- M-GBT_noctx_rot0_seed1_cal.joblib: a723442b7764db13216e0f74dd9a503eea5fe7fe11e75886d5e1a13711e41ace
- M-GBT_noctx_rot0_seed2.joblib: d954c120a2b61deb0c93806a95584162fbbefc8d13ac6262717b75184c7d9434
- M-GBT_noctx_rot0_seed2_cal.joblib: a723442b7764db13216e0f74dd9a503eea5fe7fe11e75886d5e1a13711e41ace
- M-GBT_noctx_rot0_seed3.joblib: a3237868171914ff799217c66c32f2eeceb5e57b212814549ae6c1075239e60a
- M-GBT_noctx_rot0_seed3_cal.joblib: a723442b7764db13216e0f74dd9a503eea5fe7fe11e75886d5e1a13711e41ace
- M-GBT_noctx_rot0_seed4.joblib: 16c61f50186385cefcb38c9db72543d3207648952f14df4d86abd7402557db00
- M-GBT_noctx_rot0_seed4_cal.joblib: a723442b7764db13216e0f74dd9a503eea5fe7fe11e75886d5e1a13711e41ace
- M-ID_rot0_seed0.joblib: c771088a57c31f11b71ba4c1b121a9042c7f3929ce3b092d1f187f43dbad3d05
- M-ID_rot0_seed0_cal.joblib: 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0
- M-ID_rot0_seed1.joblib: df2cc0da618f8848339a0ff7855af86ae2d66bd0f854d712c75ddbb1ed54e16c
- M-ID_rot0_seed1_cal.joblib: 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0
- M-ID_rot0_seed2.joblib: 582fa5dd6b1202e551914f65484358193870046f00c3f18b55e95df4c74ffab6
- M-ID_rot0_seed2_cal.joblib: 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0
- M-ID_rot0_seed3.joblib: c95db03548953a3b2ef0a326a9d4cf6728a1f5cbeb2c629d02535e1b261d928f
- M-ID_rot0_seed3_cal.joblib: 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0
- M-ID_rot0_seed4.joblib: 9cc316bdf21857b638f645642c63fc3be10886c15c9ce079e73d5d667b3fc9ee
- M-ID_rot0_seed4_cal.joblib: 2b17f0c848e42b6292775c91786ad2625d877a4520f02a1b046f9d0e393680d0
- M-TF_ctx_rot0_seed0.pt: c24f6a96b469a5f278d951b00e172fe2df44538336bbd29559ffdeb224210e78
- M-TF_ctx_rot0_seed0_cal.joblib: fbefe4cff7ff6e43dc8556a87bea57b5028a0ac44f789f32eee2bb2060ab475a
- M-TF_ctx_rot0_seed1.pt: 218258effdcbedf9130d96bc8e581928e1b4aeceff25f233e44d279b16e35eef
- M-TF_ctx_rot0_seed1_cal.joblib: e9d9ee4609163edf3a47ad1e064b136a833a980ea7a8b453c1559b0224f4416a
- M-TF_ctx_rot0_seed2.pt: aca534795c16c3cd19bf3361e92e16be1680b52b51f35aab58b6bcc6aee41d98
- M-TF_ctx_rot0_seed2_cal.joblib: 16e0629b33bcec2644cc0cb3c0d9fda80cd4feac25ecc9cd0baa4a80256ac6e3
- M-TF_ctx_rot0_seed3.pt: e7e829f10ecfa0d18591d063acf06c1096c56197476c5fc0863097a1b131e2bc
- M-TF_ctx_rot0_seed3_cal.joblib: 29e312a01c5de0b4f0caad94275e2cee8a8ccc8eb3da51ef661bf4e57210c893
- M-TF_ctx_rot0_seed4.pt: 6ccbbba4093432fb3c4a534c328599902800d9e7baed6f8e6fd6fb0fd5d8b610
- M-TF_ctx_rot0_seed4_cal.joblib: e07d070a013fe7514a9317d8043aa421cbaacab6e98656d0542c45fd64e4d5fa
- M-TF_noctx_rot0_seed0.pt: c093c39eca9018620722a6408cf286594dfdbc595cf9aaf3cd70a45600ec9083
- M-TF_noctx_rot0_seed0_cal.joblib: 58bbd4cebff15a16da10a0100cab6e58ff46577914f383daf9fda4abf29ce6f9
- M-TF_noctx_rot0_seed1.pt: b3483720f07d928622d22763531dc0ea990c1df61e4adab8f112cf8a3663e0b8
- M-TF_noctx_rot0_seed1_cal.joblib: 42489904a0c1f7ab0077d673f63377e1cc955a2f3e2f3d799058833fd4857f1b
- M-TF_noctx_rot0_seed2.pt: c170a7134d386ba9668a77a36f10f1cd860a4d04da9ba9bac489fa83fd498691
- M-TF_noctx_rot0_seed2_cal.joblib: fb0460283d1a6971bd9780fb7bd5d5f94c3235d5d315b614964f538662198811
- M-TF_noctx_rot0_seed3.pt: 91c8200cfb6fcb0e278c3d3fca0edca7895089f16a160d223a2e4b948305442e
- M-TF_noctx_rot0_seed3_cal.joblib: 4f8f815532433aecded447c6762d96043864a2e11b3d49ad08dc8cb018c6dd39
- M-TF_noctx_rot0_seed4.pt: c18ae2c982008c0f62b0c551f7980afbd19fcf6a160a67d57d73b83eb2d15a73
- M-TF_noctx_rot0_seed4_cal.joblib: 9f474cc59c7c49d0873152fbdb9f41ccba6dea853e1195bc03d886ce845789f0
