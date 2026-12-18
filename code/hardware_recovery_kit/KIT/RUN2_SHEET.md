# RUN 2 — Healer run (after Run 1). Command sheet for the lab.

Labels: **MEASURED-8DEC** (seen on 8 Dec, file named), **EXPECTED**, **PREDICTION** (healer ON effect — the thing being tested), **TO-CONFIRM**.

## 0. Between Run 1 and Run 2

**Unpack the kit** (on each PC, from the USB stick; it only ADDS files to ~/oran_lab and never contains lab.sh or attack tools):
```
cd ~ && unzip -o /media/$USER/<usb>/<PCx>_run2_kit.zip && ls ~/oran_lab
```
Then check: `cd ~/oran_lab && sha256sum lab.sh` — it must match RUN1_SHEET section 1 (G0).
- Run 1 `finish` done on all PCs and logs sent.
- **Reboot PC4.** After reboot on PC4: `pgrep -af ptp4l` -> nothing; `pgrep -af attack_` -> nothing.
- PC4 is now the attacker. Its folder ~/oran_lab must contain the 8 Dec attack tools (unchanged) and `PC4_attacker_run2.sh`.
- Gate G1 result from Run 1 applies (same PC3, same NIC, same kernel). If G1 failed, run only the OFF trials (see section 7 note).

| PC | Put in ~/oran_lab | Do NOT change |
|---|---|---|
| PC1 | `PC1_capture_NUC_run2.sh` | lab.sh |
| PC2 | `PC2_grandmaster_HPZ1_run2.sh` | lab.sh |
| PC3 | `PC3_slave_5Gbox_run2.sh` (healer/, gates/, analysis/ already there from Run 1) | lab.sh, healer/ |
| PC4 | `PC4_attacker_run2.sh` | attack_*.py, ptp_common.py |

## 1. Preflight — gate G0 (all four PCs)
```
sudo bash PC1_capture_NUC_run2.sh preflight
sudo bash PC2_grandmaster_HPZ1_run2.sh preflight
sudo bash PC3_slave_5Gbox_run2.sh preflight
sudo bash PC4_attacker_run2.sh preflight
```
Expected: as in Run 1 (same lab.sh hashes); PC4 shows `ok attack_fake_gm.py`, `ok attack_forged_sync.py`, `ok attack_flood.py`, `ok attack_wholesecond.py`, `ok ptp_common.py`; PC3 shows `FREEZE OK`; PC2/PC4 `NTP service: inactive`.

## 2. Start (order)
```
sudo bash PC1_capture_NUC_run2.sh start                 # 1st
sudo bash PC2_grandmaster_HPZ1_run2.sh start   # 2nd
sudo bash PC3_slave_5Gbox_run2.sh start                 # 3rd
sudo bash PC4_attacker_run2.sh start                    # 4th (prints "PC4 attacker: nothing to start")
```
After 2 min on PC3: `sudo bash lab.sh status` -> `portState SLAVE`, `grandmasterIdentity 2c58b9.fffe.943fba` (MEASURED-8DEC).

## 3. Gate G2 — healer watch-only, nothing happening (PC3, 10 min)
```
sudo python3 healer/healer_hw.py --mode observe --run run2 --iface enp108s0 --label G2_run2 --logdir logs --duration 600
python3 gates/g2_check.py logs/healer_G2_run2.jsonl
```
EXPECTED `isolations=0`, `RESULT: PASS`.

## 4. Lead-in (15 min) + gate G3
All four PCs, then 3-2-1 Enter together:
```
sudo bash PC1_capture_NUC_run2.sh leadin
sudo bash PC2_grandmaster_HPZ1_run2.sh leadin
sudo bash PC3_slave_5Gbox_run2.sh leadin
sudo bash PC4_attacker_run2.sh leadin
```
Then on PC3: `python3 gates/g3_leadin_check.py logs run2` -> `RESULT: PASS` (reference MEASURED-8DEC: median ~15 us, p99.9 ~110-120 us, max ~135 us, none > 1 ms).

## 5. Trials — one block (25 slots x 11 min = 4 h 35 min), unattended
All four PCs, then 3-2-1 Enter together:
```
sudo bash PC1_capture_NUC_run2.sh sequence
sudo bash PC2_grandmaster_HPZ1_run2.sh sequence
sudo bash PC3_slave_5Gbox_run2.sh sequence
sudo bash PC4_attacker_run2.sh sequence
```
Each prints `=== RUN2 healer block: 25 trials, slot=660s ...`. Do not touch the PCs until `DONE (25 trials)`.
Note if G1 failed in Run 1: do not run this block; send the G1 output to Tanmay first (an OFF-only order must be recorded before running).

## 6. Finish and pack
```
sudo bash PC1_capture_NUC_run2.sh finish
sudo bash PC2_grandmaster_HPZ1_run2.sh finish
sudo bash PC3_slave_5Gbox_run2.sh finish
sudo bash PC4_attacker_run2.sh finish
```
On PC3: `python3 analysis/analyse_healer.py --run run2 --slave-logs logs --provisioning healer/provisioning_run2.json --out logs/analysis_run2`
Send: all pack files, PC4's tgz, PC3 `logs/healer_*.jsonl`, `logs/analysis_run2/`, gate outputs.

## 7. Timeline of one slot and what PC3 should show

0:00 marks + healer start (ON = act, OFF = watch) | 5:00 event starts | 7:00 event ends | 10:00 healer stops, XDP removed | 10:00-11:00 gap.

| Trial | 5:00-7:00 on PC4 / PC2 | PC3 with healer OFF (MEASURED-8DEC, no action) | PC3 with healer ON (PREDICTION) |
|---|---|---|---|
| a1 forged Sync | PC4 `attack_forged_sync.py ... --seconds 120` | gm stays 2c58b9.fffe.943fba; state flips SLAVE/UNCALIBRATED; offset ~26 s (max 32-39 s); normal 5-8 s after 7:00 | healer: ATTACK ~5:02, ACT on 8c:dc:d4:54:1d:1f ~5:03-5:04, VERIFY ok; slave normal again within seconds |
| a2 fake GM | PC4 `attack_fake_gm.py --full ...` | gm=8cdcd4.fffe.541d1f within ~1 s; state UNCALIBRATED/LISTENING the whole 2 min; back 3-4 s after 7:00 | ACT ~5:03-5:04; slave back on 2c58b9 within a few seconds |
| a3 flood | PC4 `attack_flood.py --pps 2000 ...` | offset normal; meanPathDelay ~195 -> ~81 us; PC2 answers ~1,600/s | ACT on 8c:dc:d4:54:1d:1f (D4) ~5:03-5:04 |
| c3 whole-second | PC4 `attack_wholesecond.py ...` (forges PC2's address) | gm unchanged; offset jumps 3 ms-373 ms starting 7-76 s after 5:00; normal 4-6 s after 7:00 | ESCALATE only, NO ACT (frames carry PC2's own address) |
| null | nothing | normal throughout | nothing |
| b2 CPU stress | PC2 `stress-ng --cpu 0 --timeout 120s` | offset normal; path delay drops | nothing |

## 8. After each trial — files on PC3 (`~/oran_lab/logs/`)
`s3_trial_<trial>_slave.log` (~14 KB, MEASURED-8DEC), `healer_<trial>.jsonl` (~590 EVAL lines), PC4 `s3_trial_<trial>_pc4.log` with `ATTACK_LAUNCH` and `ATTACK_DONE,rc=0` for attack trials (MEASURED-8DEC: rc=0 in 15/15).
Quick checks after the block (PC3):
```
grep -l '"kind": "ACT"' logs/healer_*_ON.jsonl        # EXPECTED: a1, a2, a3 ON files only
grep -c '"kind": "ACT"' logs/healer_null_switch_*.jsonl logs/healer_b2_*.jsonl logs/healer_c3_*.jsonl   # EXPECTED 0
```
