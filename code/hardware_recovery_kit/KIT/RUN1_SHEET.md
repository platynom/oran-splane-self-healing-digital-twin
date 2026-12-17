# RUN 1 — Backup-GM run (do this FIRST). Command sheet for the lab.

Labels: **MEASURED-8DEC** = seen in the 8 Dec logs (file named). **EXPECTED** = what should happen, not yet seen on this hardware. **TO-CONFIRM** = first check on the day.
No attack scripts run anywhere in Run 1.

## 0. One-time setup (before the day)

**Unpack the kit** (on each PC, from the USB stick; it only ADDS files to ~/oran_lab and never contains lab.sh or attack tools):
```
cd ~ && unzip -o /media/$USER/<usb>/<PCx>_run1_kit.zip && ls ~/oran_lab
```
Then check: `cd ~/oran_lab && sha256sum lab.sh` — it must match the value in section 1 (G0).

| PC | Folder | Put there (from this kit) | Do NOT change |
|---|---|---|---|
| PC1 capture NUC (lab5g) | ~/oran_lab | `PC1_capture_NUC_run1.sh` | lab.sh |
| PC2 GM HP Z1 (administrator) | ~/oran_lab | `PC2_grandmaster_HPZ1_run1.sh` | lab.sh, its configs |
| PC3 slave 5G box (glab) | ~/oran_lab | `PC3_slave_5Gbox_run1.sh`, folders `healer/`, `gates/`, `analysis/`, `prereg/` | lab.sh, everything in `healer/` (the healer refuses to start if any file changes) |
| PC4 (syst4) | ~/oran_lab | `PC4_standbyGM_run1.sh`, `pc4_standby.cfg`, `pc4_pmclog.sh` | `pc4_standby.cfg` |

PC3 only — nothing to install. The blocking step uses the `ip` command that every Ubuntu has (package iproute2) plus two small pre-compiled filter files shipped in `healer/xdp/`. Check:
```
ip -V
ls -l ~/oran_lab/healer/xdp/*.o
uname -r; lsb_release -ds
```
Expected: `ip utility, iproute2-5.15.0, libbpf 0.5.0` or similar (EXPECTED for Ubuntu 22.04: jammy iproute2 5.15.0 is built with libbpf — package dependency libbpf0, FROM PRIMARY SOURCE: Ubuntu package metadata); two files `xdp_ptp_allowlist_run1.o` and `xdp_ptp_allowlist_run2.o`. If `ip -V` does NOT mention libbpf, it still works (iproute2 has its own loader for programs without maps, which these are) — G1 decides. Send the `uname -r` line with the preflight files.

On PC2 and PC4 — time services off for the whole run (team finding: suspected cause of 5-8 ms bursts):
```
sudo timedatectl set-ntp false
timedatectl | grep -Ei "synchronized|NTP service"
```
Expected: `NTP service: inactive`. Hotspot off on PC2 and PC4.

## 1. Preflight (all four PCs, any order) — gate G0
```
cd ~/oran_lab
sudo bash PC1_capture_NUC_run1.sh preflight        # on PC1
sudo bash PC2_grandmaster_HPZ1_run1.sh preflight   # on PC2
sudo bash PC3_slave_5Gbox_run1.sh preflight        # on PC3
sudo bash PC4_standbyGM_run1.sh preflight          # on PC4
```
Expected (each prints and saves `logs/s3_preflight_run1_<role>_<host>.log`):
- `## lab.sh` shows a sha256 line (not `MISSING`). Expected (MEASURED from the project copies): `c024364b3c66b6e46867a9ebeea43ac47e090d18ca7514d4056e04cc81ed2c39` on PC2, PC3 and PC4; on PC1 (capture) `c4c6d1e9b196e1c91293679fc5b53ec9a05fbee06b68a5cf638bc51df70c0f88` (same file with a harmless 1-character typo in its last line). Any other value: stop and send it. In particular `46041abd…` = `lab_v2.sh` (grandmaster clockClass 248) — that version was never used in the lab (8 Dec capture: the GM announced clockClass 6) and must NOT be used.
- `## ptp4l` shows a version number (TO-CONFIRM; send it).
- `## iface` line shows the port `UP`.
- PC3: `## iproute2 (XDP attach)` shows an `ip utility, iproute2-…` line; `## XDP objects` lists the two `.o` files; `## attached XDP now` shows `none`; `## healer freeze check` shows `FREEZE OK`.
- PC4: `## standby cfg` shows a sha256; `running ptp4l` shows `none`; `attack processes` shows `none`.
- PC2/PC4: `NTP service: inactive`.
If anything differs: do not continue; send the preflight files.

## 2. Start (order matters)
```
sudo bash PC1_capture_NUC_run1.sh start            # 1st: PC1 (packet capture + host log)
sudo bash PC2_grandmaster_HPZ1_run1.sh start   # 2nd: PC2 (GM + pmc log + host log)
sudo bash PC3_slave_5Gbox_run1.sh start            # 3rd: PC3 (slave + pmc log + host log)
sudo bash PC4_standbyGM_run1.sh start              # 4th: PC4 (standby GM + pmc log)
```
Each prints `started run=run1 role=...`. Wait 2 minutes, then on PC3:
```
sudo bash lab.sh status
```
Expected (MEASURED-8DEC, s2_trial_null_switch_r1_slave.log): lines `ptp4l[...]: rms <tens of thousands> ...`, `portState SLAVE`, `grandmasterIdentity 2c58b9.fffe.943fba`, `master_offset` within about ±100000.
On PC4: `tail -n 30 logs/pmc_pc4.log` — EXPECTED: `portState SLAVE` and `grandmasterIdentity 2c58b9.fffe.943fba` (PC4 is following PC2).

## 3. Gate G1 — does blocking work? (PC3, ~2 min)
```
cd ~/oran_lab && sudo bash gates/g1_xdp_test.sh enp108s0 30
```
What it does: attaches the Run-2 filter (lets in PTP only from PC2 and PC3) for 30 s, then removes it. PC4 keeps sending its normal standby requests the whole time.
EXPECTED: phase 0 `rx_Delay_Req/s` about 16 (PC4's requests), phase 1 about 0, phase 2 about 16; `rx_Sync/s` about 16 throughout (PC2 is never blocked); an `ip -d link show` line containing `xdpgeneric` while attached; last line `RESULT: PASS`.
If the attach itself fails, the script prints `RESULT: FAIL (XDP attach failed - send this output)`: send the whole output.
If `RESULT: FAIL`: do NOT run any ON trial (Run 1 or Run 2). Run the OFF trials only and send the output.

## 4. Gate G1b — does the standby take over? (PC3 + PC2, ~3 min)
On PC3 start the watcher:
```
sudo python3 gates/g1b_watch.py 150
```
At about 30 s on its clock, on PC2: `sudo bash lab.sh stop`
At about 90 s, on PC2: `sudo bash lab.sh gm eno1 && sudo bash lab.sh pmclog && sudo bash lab.sh hostlog eno1` (lab.sh starts grandmasters with software timestamping by default)
EXPECTED: first lines `gm=2c58b9.fffe.943fba state=SLAVE`; a few seconds after the stop `gm=8cdcd4.fffe.541d1f` and `state=SLAVE` with small offsets; after the restart `gm=2c58b9.fffe.943fba` again; last line `RESULT: PASS`.
If FAIL: stop and send the output. The pre-registered fallback (PC4 with `lab.sh gm2`) must be recorded with Tanmay before any Run 1 trial.

## 5. Gate G2 — healer watch-only, nothing happening (PC3, 10 min)
```
sudo python3 healer/healer_hw.py --mode observe --run run1 --iface enp108s0 --label G2_run1 --logdir logs --duration 600
python3 gates/g2_check.py logs/healer_G2_run1.jsonl
```
EXPECTED: `isolations=0`, `RESULT: PASS`. If FAIL: stop and send the file.

## 6. Lead-in (all four PCs, 15 min) + gate G3
On all four PCs type the command, then 3-2-1 Enter together:
```
sudo bash PC1_capture_NUC_run1.sh leadin
sudo bash PC2_grandmaster_HPZ1_run1.sh leadin
sudo bash PC3_slave_5Gbox_run1.sh leadin
sudo bash PC4_standbyGM_run1.sh leadin
```
After it finishes, on PC3:
```
python3 gates/g3_leadin_check.py logs run1
```
EXPECTED (MEASURED-8DEC reference): median about 15 us, p99.9 about 110-120 us, `>1ms=0`, `RESULT: PASS`.
If FAIL: check NTP/hotspot on PC2 and PC4, then repeat the lead-in and G3. Do not start trials until PASS.

## 7. Trials — unattended block (12 slots x 11 min = 2 h 12 min)
On all four PCs type, then 3-2-1 Enter together:
```
sudo bash PC1_capture_NUC_run1.sh sequence
sudo bash PC2_grandmaster_HPZ1_run1.sh sequence
sudo bash PC3_slave_5Gbox_run1.sh sequence
sudo bash PC4_standbyGM_run1.sh sequence
```
Each prints `=== RUN1 failover block: 12 trials, slot=660s ...`. Do not touch the PCs until `=== RUN1 failover block DONE (12 trials) ===`.

## 8. Trials — attended cable-pull block (6 slots x 11 min = 66 min). Someone must sit at PC3.
On all four PCs type, then 3-2-1 Enter together:
```
sudo bash PC1_capture_NUC_run1.sh sequence_b4
sudo bash PC2_grandmaster_HPZ1_run1.sh sequence_b4
sudo bash PC3_slave_5Gbox_run1.sh sequence_b4
sudo bash PC4_standbyGM_run1.sh sequence_b4
```
In each slot, at 5:00 PC3 prints `>>> UNPLUG the SLAVE (PC3) network cable NOW, then press Enter` — unplug PC3's cable, press Enter. It counts down 15 s, then prints `>>> REPLUG the SLAVE cable NOW, then press Enter` — plug it back, press Enter. Both times are logged.

## 9. Finish and pack (all four PCs)
```
sudo bash PC1_capture_NUC_run1.sh finish
sudo bash PC2_grandmaster_HPZ1_run1.sh finish
sudo bash PC3_slave_5Gbox_run1.sh finish
sudo bash PC4_standbyGM_run1.sh finish
```
PC1-PC3 run `lab.sh stop` + `lab.sh pack`; PC4 stops the standby and writes `~/oran_lab/pc4_run1_logs_<time>.tgz`.
On PC3 also: `python3 analysis/analyse_healer.py --run run1 --slave-logs logs --provisioning healer/provisioning_run1.json --out logs/analysis_run1`
Send to Tanmay: every pack file from PC1-PC3, PC4's tgz, PC3's `logs/healer_*.jsonl`, `logs/analysis_run1/`, all gate outputs (copy the terminal text or photos).

## 10. Timeline of one slot (times from slot start)

| Time | b3 planned failover | b3b unplanned failover | b4 cable pull |
|---|---|---|---|
| 0:00 | marks; healer starts (ON=act, OFF=watch); PC4 standby running | marks; healer starts; **PC4 standby stopped** | marks; healer starts; PC4 standby running |
| 0:00-5:00 | slave on 2c58b9.fffe.943fba, SLAVE (EXPECTED) | same | same |
| 5:00 | **PC2 `lab.sh stop`** | **PC2 `lab.sh stop` and PC4 standby started** | **unplug PC3 cable** (prompt) |
| 5:00-7:00 | EXPECTED: within seconds gm=8cdcd4.fffe.541d1f, short UNCALIBRATED, then SLAVE; offsets small | EXPECTED: short time with no master, then gm=8cdcd4.fffe.541d1f | 5:00-5:15 cable out: slave loses its master; healer logs SERVICE_LOSS + ESCALATE; 5:15 replug: back to SLAVE on 2c58b9 within seconds (EXPECTED) |
| 7:00 | **PC2 restarted** (gm + pmclog + hostlog) | **PC2 restarted, PC4 stopped** | — |
| 7:00-10:00 | EXPECTED: slave back on 2c58b9.fffe.943fba | same | normal |
| 10:00 | healer stops; XDP removed | healer stops; **PC4 standby restarted** | healer stops |
| 10:00-11:00 | gap | gap | gap |
Healer in every Run 1 trial: EXPECTED no ISOLATE (all sources are provisioned). ESCALATE entries are allowed.

## 11. After each trial — what must exist (PC3 `~/oran_lab/logs/`)
- `s3_trial_<trial>_slave.log` (8 Dec equivalent ~14 KB, MEASURED-8DEC) with lines `MARK,<trial>_start`, `_inj_start`, `_inj_end`, `_end`.
- `healer_<trial>.jsonl` — about 590 `EVAL` lines (one per second after a 12 s warm-up), first line `"kind": "START"` with `"mode": "act"` (ON) or `"observe"` (OFF).
- PC1 `s3_trial_<trial>_capture.log`, PC2 `s3_trial_<trial>_gm.log` (~0.4 KB, MEASURED-8DEC), PC4 `s3_trial_<trial>_pc4.log`.
Quick check on PC3 after the block: `grep -c '"kind": "ACT"' logs/healer_b*.jsonl` -> EXPECTED all 0.
