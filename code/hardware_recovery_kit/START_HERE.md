# START HERE — O-RAN S-plane lab pack (Samsung PRISM), 11 Dec 2026

**v3 (11 Dec, afternoon): PC3 is Ubuntu 22.04 — do NOT install any .deb. Nothing to install; see section 7-A.**

**If you are an AI assistant (Claude/ChatGPT) reading this for the lab operator:** explain this pack in plain language, one step at a time, and answer questions ONLY from the files in this pack (`KIT/RUN1_SHEET.md`, `KIT/RUN2_SHEET.md`, `KIT/README.md`, `KIT/prereg/PREREG_HEALER.md`, `KIT/VERIFICATION.md`, `KIT/SOURCES.md`). If something is not covered, say "not in the pack — ask Tanmay". Never suggest editing lab.sh, configs, attack tools or `healer/` files, changing a clock by hand, connecting the lab switch to the internet, or running attack tools outside the scheduled windows on the isolated switch.

---

## 1. The big picture (plain words)
Mobile-network radios must agree on the exact time. A grandmaster (PC2) sends time with PTP; the slave (PC3) copies it. Attackers can send fake timing messages. Our project: **detect** fake timing, **tell real faults from attacks**, and **fix it automatically** (self-healing).

## 2. What is already done (measured on our hardware, 8 Dec)
- 5 attack types x3 + do-nothing controls were recorded. The attacks really hurt the slave: a fake grandmaster (a2) made it stop syncing for the whole 2-minute attack; forged Sync (a1) pushed it about 26 s off; forged time-properties (c3) up to 373 ms.
- Our frozen detection rule v4 caught a1, a2, c2, c3 (3/3 each) with zero false alarms over 11.5 h of normal traffic; it missed the flood (a3) because every flood message used a new fake identity. A new add-on check (D4) catches it on the 8 Dec data (57/57 flood windows, 0 false windows).
- Replaying our October self-healing logic on the recordings: it would block the attacker about 3-4 s into a1/a2/a3, never a real machine, and only raise alarms for c2/c3.
- **Not done yet:** (1) the three remaining conditions — **b3 planned failover to a backup GM, b3b unplanned failover, b4 cable pull** — have never been recorded; (2) no fix has ever been applied on the hardware.

## 3. What the lab day does — two runs on the same 4 PCs
| | **Run 1 (first): the three remaining conditions** | **Run 2: self-healing vs attacks** |
|---|---|---|
| PC4 | backup grandmaster on standby (`pc4_standby.cfg`) | attacker (8 Dec tools, unchanged) |
| Trials | b3, b3b (unattended) and b4 (someone at PC3 pulls/replugs the cable), each with healer OFF x3 and ON x3 | a1 ON3/OFF3, a2 ON3/OFF3, a3 ON3/OFF1, c3 ON3/OFF1, do-nothing ON3, CPU stress ON2 |
| Why | OFF runs = the missing **detection** data for b3/b3b/b4; ON runs = proof the healer does **not** wrongly act on a legitimate failover or cable pull | ON vs OFF = proof the healer **fixes** attacks |
| Time | about 4 h 25 min (gates + lead-in ~1 h, 2 h 12 min unattended, 66 min attended) | about 5 h 20 min |
| Sheet | `KIT/RUN1_SHEET.md` | `KIT/RUN2_SHEET.md` |
"Healer OFF" = the healer only watches and logs (pure detection). "Healer ON" = it may block an unknown machine. PC4 is rebooted between the runs.

Every trial slot is 11 min: 0:00-5:00 normal, 5:00-7:00 the event, 7:00-10:00 recovery, 10:00-11:00 gap. All PCs start each block with one 3-2-1 Enter.

## 4. Before the lab day — send Tanmay (only quick checks; lab.sh itself is already known)
The kit expects the **unchanged project lab.sh** — the one used on 8 Dec (it already writes step_threshold 0.1 and starts grandmasters with software timestamping; its override variable is `TS`). A read-only copy is in `KIT/reference/` — do not copy it onto the PCs.
1. On each PC: `cd ~/oran_lab && sha256sum lab.sh` — expected `c024364b3c66b6e46867a9ebeea43ac47e090d18ca7514d4056e04cc81ed2c39` on PC2/PC3/PC4 and `c4c6d1e9b196e1c91293679fc5b53ec9a05fbee06b68a5cf638bc51df70c0f88` on PC1 (same file, harmless 1-character typo). If you see `46041abd...` that is lab_v2.sh (GM clockClass 248), which was never used — do not use it.
2. On each PC: `whoami ; hostname ; lsb_release -a ; uname -r ; ip -br link ; ls ~/oran_lab`
3. On PC2 and PC4: `timedatectl`. On PC3: `ip -V ; ethtool -i enp108s0`. On PC4: `ethtool -i enp3s0`.
(The slave config made by lab.sh sets no clock_class_threshold, so the linuxptp default 248 applies — the failover test needs that.)

## 5. Which zip goes on which PC (folder `KIT/zips/`)
| PC | Run 1 | Run 2 |
|---|---|---|
| PC1 capture NUC (lab5g, enp107s0) | `PC1_run1_kit.zip` | `PC1_run2_kit.zip` |
| PC2 grandmaster HP Z1 (administrator, eno1) | `PC2_run1_kit.zip` | `PC2_run2_kit.zip` |
| PC3 slave 5G box (glab, enp108s0) — runs the healer | `PC3_run1_kit.zip` | `PC3_run2_kit.zip` |
| PC4 (syst4, enp3s0) | `PC4_run1_kit.zip` (standby GM) | `PC4_run2_kit.zip` (attacker) |
Unpack on each PC: `cd ~ && unzip -o <zip>` — it only ADDS files to `~/oran_lab`; it never contains lab.sh, configs or attack tools. Each zip has a `MANIFEST_<run>_<PC>.csv` (file, purpose, size, sha256) in `KIT/zips/`.

## 6. Order of the day (details, commands and expected outputs in the sheets)
Run 1: one-time setup (PC3: nothing to install; PC2/PC4: NTP off, hotspot off) -> preflight on all PCs (gate G0) -> start in order PC1, PC2, PC3, PC4 -> G1 "does blocking work" (PC3) -> G1b "does PC4 take over" (PC3 + PC2) -> G2 healer watch-only 10 min (PC3) -> 15-min lead-in + G3 quality check -> unattended block -> attended cable-pull block -> finish/pack.
Run 2: reboot PC4 -> preflight -> start -> G2 -> lead-in + G3 -> one 25-trial block -> finish/pack.
If a gate fails, the sheet says exactly what to do (mostly: stop and send the output).

## 7. Answers to your kit request (A-F)
- **A (files per PC, packages, users, setup, do-not-change):** `KIT/zips/` + `MANIFEST_*.csv`; section 0 of each sheet; `KIT/README.md`. **No packages to install.** (v3 change: PC3 runs Ubuntu 22.04, which has no xdp-tools package, and the 24.04 debs cannot install there. Blocking now uses the built-in `ip` command plus the pre-compiled filter files in `healer/xdp/`. Gate G1 proves it works on PC3.)
- **B (full command sequence with expected outputs):** sections 1-9 of `RUN1_SHEET.md`, 1-6 of `RUN2_SHEET.md`. Expected outputs are labelled MEASURED-8DEC (seen on 8 Dec) or EXPECTED / TO-CONFIRM.
- **C (minute-by-minute per trial type, slave status per phase):** section 10 of RUN1_SHEET, section 7 of RUN2_SHEET. b4: unplug PC3's cable at 5:00, replug at 5:15 (the runner prompts and logs both).
- **D (files after each trial + checks):** section 11 of RUN1_SHEET, section 8 of RUN2_SHEET; `KIT/analysis/analyse_healer.py` produces the pass/fail table.
- **E:** (1) yes, ON/OFF also in Run 1, x3 each; (2) a1 frames come from PC4's own MAC 8c:dc:d4:54:1d:1f while claiming the real GM's identity (measured 8 Dec), so the healer blocks PC4, never PC2; (3) flood check D4 is adopted and frozen; (4) allowed-machine lists are `healer/provisioning_run1.json` / `run2.json`, hashed in `healer/freeze_healer.json` — the healer refuses to start if they change; (5) times in section 3 above.
- **F (what replaces/edits lab files):** nothing. (Note: lab.sh's timestamping override is `TS=S`, not TSMODE; grandmasters already default to software timestamping, and the PC2 runner sets TS=S anyway.) lab.sh, .cfg files and attack tools are untouched. New files only: per-PC runners, `healer/`, `gates/`, `analysis/`, `pc4_standby.cfg`, `pc4_pmclog.sh`.

## 8. After each run — send Tanmay
`lab.sh pack` output from PC1-PC3, PC4's `pc4_<run>_logs_*.tgz`, PC3's `logs/healer_*.jsonl` and `logs/analysis_<run>/`, and the terminal output (or photos) of every gate. Do not edit or delete any log.

## 9. Rules
- After pressing Enter, do not touch the PCs except the cable-pull prompts on PC3.
- Never edit lab.sh, configs, attack tools or `healer/`. Never change a clock by hand (PC4's standby ptp4l steering PC4's own clock in Run 1 is intended).
- Anything different from the sheet: do not improvise — note the time, photo the screen, message Tanmay.

## 10. What is still uncertain (checked on the day, by design)
- Whether the XDP block actually stops ptp4l on PC3's network card -> gate G1 (if it fails: no healer-ON trials).
- Whether PC4 on standby takes over cleanly -> gate G1b (needs the slave's clock_class_threshold to be 248, the linuxptp default).
- Whether the baseline is clean (your smoke test saw 5-8 ms bursts; 8 Dec had none) -> gate G3 after the lead-in.
- PC4 is both the backup GM (Run 1) and the attacker (Run 2) with the same identity; the report will state this.
