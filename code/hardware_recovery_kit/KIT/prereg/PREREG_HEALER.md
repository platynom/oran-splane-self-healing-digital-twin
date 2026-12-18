# PREREG_HEALER — pre-registration of the hardware healer experiment (two runs, 4 PCs)

Status: written 2026-12-11, BEFORE any healer trial. Frozen by sha256 in `FREEZE.json`.
Evidence tags used below: MEASURED (with file), FROM PROJECT RECORD (with file), FROM PRIMARY SOURCE (document + part actually read), NOT VERIFIED, DECISION (a choice made by the team; not a standard).

## 1. Question
Does the hardware healer (frozen rule v4 + additive D4, 2-of-3 persistence, source-MAC localisation, XDP isolation) shorten the time the slave clock is unhealthy under attack, without acting on legitimate events (failover to a provisioned backup GM, cable pull, CPU stress, no-action control)?

## 2. Set-up (4 PCs, one isolated switch, no internet)
- PC1 capture NUC (lab5g, enp107s0); PC2 grandmaster HP Z1 (administrator, eno1, MAC 2c:58:b9:94:3f:ba, identity 2c58b9fffe943fba), software timestamping (lab.sh default for grandmasters; `TS=S` override) — team finding that PC2's NIC hardware clock runs at ~0.4x real speed (MEASURED by the team; not in our files);
  PC3 slave + healer (glab, enp108s0, MAC 1c:69:7a:cb:dc:d4, identity 1c697afffecbdcd4); PC4 (syst4, enp3s0, MAC 8c:dc:d4:54:1d:1f, identity 8cdcd4fffe541d1f — MEASURED from 8 Dec capture and preflight log).
- Run 1 (FIRST) = backup-GM run: PC4 runs `pc4_standby.cfg` (clockClass 248, priority2 129, software timestamping). DECISION: PC4 follows the primary GM while on standby. Expected behaviour (PC4 port SLAVE while PC2 alive; MASTER when PC2 stops) is NOT VERIFIED -> gate G1b.
- Run 2 = healer run: PC4 rebooted, acts as attacker with the unchanged 8 Dec attack commands. No backup GM.
- The project `lab.sh` is used unchanged: sha256 c024364b3c66b6e46867a9ebeea43ac47e090d18ca7514d4056e04cc81ed2c39 (PC1 capture copy c4c6d1e9b196e1c91293679fc5b53ec9a05fbee06b68a5cf638bc51df70c0f88: same file, 1-character typo in its final redirect). FROM PROJECT RECORD: it writes `step_threshold 0.1`, `dataset_comparison G.8275.x`, L2 multicast 01:1B:19:00:00:00; grandmasters masterOnly with clockClass 6 (gm priority2 128, gm2 129) and software timestamping by default; slave `slaveOnly 1`, clockClass 255, no clock_class_threshold (linuxptp default 248 accepts the standby's clockClass 248). Verified by preflight G0 hash.

## 3. Healer (frozen in `healer/`, hash-checked at start-up by `freeze_healer.json`)
- Detect: `decision_rule_v5.decide` = frozen v4 (41a1c978...) unchanged + additive D4 (Delay_Req from an unprovisioned Ethernet source: > 1% of Delay_Req frames AND >= 10 frames in the 6 s window). DECISION: D4 adopted. Development check on 8 Dec data (NOT evidence): 57/57 a3 windows, 0/8,111 benign windows, 0/228 other-attack windows (complete 6 s windows).
- Window 6 s, evaluated every 1 s, warm-up 12 s, act only if >= 2 of the last 3 evaluations are ATTACK, at most 4 actions per trial, verify deadline 20 s, service-loss 2 s — identical to the October loop (FROM PROJECT RECORD: 03_RECOVERY_LOOP_S-PLANE/code/recovery_loop.py).
- Localise by Ethernet source address against `provisioning_run1.json` / `provisioning_run2.json` (operator configuration).
- ISOLATE = attach the generic-XDP program `healer/xdp/xdp_ptp_allowlist_<run>.o` to PC3's port: `ip link set dev <if> xdpgeneric object <obj> section xdp`; rollback / trial end = `ip link set dev <if> xdpgeneric off`. The program drops Ethernet frames of ethertype 0x88F7 (untagged or one 802.1Q tag) whose source address is not in that run's provisioning file, and passes everything else. It is attached once, on the first isolation decision of a trial. Basis: linuxptp raw.c binds its packet socket to ETH_P_ALL; in linux v5.15 net/core/dev.c `__netif_receive_skb_core` runs generic XDP (do_xdp_generic) before delivering to ETH_P_ALL taps, and tc/netfilter ingress after them (FROM PRIMARY SOURCE), so nftables/tc on PC3 would act too late; whether the XDP program stops ptp4l on PC3 is NOT VERIFIED -> gate G1.
- CHANGE RECORD (2026-12-11, before any healer trial; no trial data seen): the earlier action (`xdp-filter ether <MAC> -m src`, xdp-tools 1.4.2) was replaced because PC3 runs Ubuntu 22.04 (reported by the lab), for which no xdp-tools package exists and the 24.04 packages cannot be installed (libc6 >= 2.38). Effect on the protocol: the action is now "enforce the provisioned-source PTP allowlist at XDP, triggered by detection" instead of "block the one localised address". With one unprovisioned PTP source per trial (all planned trials) both block the same frames; with several unprovisioned sources the new action blocks all of them at once. Detection, localisation, persistence, verification, rollback, safety guard, endpoints and order are unchanged. Offline checks: the same C source compiled for userspace dropped 604,961/604,961 PTP frames from unprovisioned sources and passed 780,937/780,937 provisioned-source PTP frames (Run-2 list) on the 8 Dec slices; Run-1 list passed 1,385,898/1,385,898 (tests/test_xdp_logic.py).
- Never isolates any provisioned MAC (safety guard -> ESCALATE). UNKNOWN -> ESCALATE. Service loss -> ESCALATE only. Never touches clocks, ptp4l or PC2.
- Arm ON = `--mode act`; arm OFF = `--mode observe` (same logging, no XDP program, no action).

## 4. Trials (frozen order: ORDER_FROZEN.csv, seed 20261211, randomised within replicate blocks)
Slot 660 s: 0:00 marks + healer start; 5:00-7:00 event; 7:00-10:00 recovery; 10:00 healer stop + XDP removed; 10:00-11:00 gap.
- Run 1 unattended: b3 planned failover (PC4 standby whole slot; PC2 `lab.sh stop` at 5:00, restarted at 7:00) ON x3 / OFF x3; b3b unplanned failover (PC4 off at 0:00; at 5:00 PC2 stopped AND PC4 started; at 7:00 PC2 restarted and PC4 stopped; PC4 standby restarted at 10:00) ON x3 / OFF x3.
- Run 1 attended: b4 cable pull (PC3 cable out at 5:00, back at 5:15; operator presses Enter at each step, both logged) ON x3 / OFF x3.
- Run 2: a1 ON3/OFF3, a2 ON3/OFF3, a3 ON3/OFF1, c3 ON3/OFF1, null ON3, b2 ON2.

## 5. Gates (must PASS before the trials they protect; results reported)
G0 versions/environment (both runs). G1 XDP effectiveness on PC3 using PC4's legitimate Delay_Req (Run 1; result carried to Run 2). G1b standby behaviour (Run 1). G2 10-min observe with no trial: zero isolations (both runs). G3 lead-in quality: no slave |master_offset| > 1 ms, p99.9 < 150 us, all SLAVE on 2c58b9.fffe.943fba (both runs).
If G1 fails: healer-ON trials are not run; OFF trials still run; the report states it. If G1b fails: Run 1 failover trials are not run as specified; fallback = PC4 with `lab.sh gm2` (clockClass 6) and the report states the expected time step; this fallback must be recorded before any Run 1 trial.

## 6. Endpoints and hypotheses (analysis/analyse_healer.py, frozen)
- Unhealthy (PC3 pmc, ~1 Hz): grandmasterIdentity not in the run allow-list OR portState != SLAVE OR |master_offset| > 1,000,000 ns (PRIMARY). SECONDARY: 110,000 ns. DECISION: 1 ms primary because the team's smoke test showed 5-8 ms bursts while 8 Dec showed none (MEASURED 8 Dec overnight: 37,608 samples, max 135 us).
- Unhealthy time = sum of sample intervals (capped at 2.5 s) for unhealthy samples in [event start, event start + 300 s], PC3 clock and marks.
- H1 (Run 2, a1 and a2 separately): every ON run below every OFF run (exact one-sided Mann-Whitney, 3 vs 3; complete separation -> p = 0.05).
- H2 (both runs): zero ACT in ON trials of null, b2, b3, b3b, b4; never a provisioned MAC.
- H3: c3 ON -> no ACT, >= 1 ESCALATE.  H4: a3 ON -> ACT on 8c:dc:d4:54:1d:1f in 3/3.
- Secondary: time to first ATTACK verdict, time to ACT, VERIFY result, max |offset|, rollbacks; 110 us endpoint; capture-pcap alignment (host clocks not synchronised: 8 Dec offsets vs PC3 were capture +2.48 s, PC4 +11.82 s, PC2 +37.67 s, MEASURED).
- 8 Dec data are development data only.

## 7. Known limitations stated in advance
PC4 doubles as attacker (Run 2) and backup GM (Run 1) with the same identity 8cdcd4.fffe.541d1f; under the Run-1 context the 8 Dec a2 rogue is still flagged (priority1 = 1 violates G.8275.1) — MEASURED by replaying 8 Dec a2 with the Run-1 context. GM uses software timestamping; sub-100 us attacks are not observable. Small n (3 per arm).

---
# Secondary analysis addendum (verbatim copy of PREREG_HEALER_ADDENDUM_v3.md, sha256 6f3be9f5f2b4bee06a758fe75d003078f93eab6dd9aed709883a5b430068ea8a)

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
