# S3 HEALER KIT (2026-12-11) — read this first

**lab.sh:** the lab uses the unchanged project `lab.sh` (sha256 c024364b…; copy in `reference/` with the generated `gm.cfg` and `slave.cfg`, for reading only — do not copy it onto the PCs). It already writes `step_threshold 0.1` and starts grandmasters with software timestamping; the slave config sets no `clock_class_threshold` (linuxptp default 248). Nothing in this kit edits lab.sh, configs or attack tools.

## What this experiment proves, in plain words
On 8 Dec we showed attacks really hurt the slave clock and that our rule detects them. Now we show the **healer** fixes it on real hardware, and that it leaves legitimate events alone.
The healer runs on the slave (PC3). Every second it looks at the last 6 s of timing messages and asks the frozen rule "is this an attack?". If it says yes twice in 3 checks, it finds which machine sent the bad messages:
- unknown machine -> **blocks** it at PC3's network card (attaches a small XDP filter with the built-in `ip` command that admits PTP only from the provisioned machines), then checks within 20 s that the slave is back on the real grandmaster (if not, it undoes the block and raises an alarm);
- messages wearing a known machine's address -> **does not block** (that could cut off real time), only raises an alarm;
- normal -> does nothing.
Every test is done with the healer ON (may act) and OFF (only watches). ON vs OFF is the proof.

## Two runs on the same 4 PCs (only PC4's job changes)
| | Run 1 (FIRST) — backup-GM run | Run 2 — healer run |
|---|---|---|
| PC4 | standby grandmaster (`pc4_standby.cfg`): copies PC2's time, takes over if PC2 stops | attacker (8 Dec tools, unchanged) |
| Trials | b3 planned failover, b3b unplanned failover (ON x3, OFF x3 each, unattended); b4 cable pull (ON x3, OFF x3, attended) | a1 ON3/OFF3, a2 ON3/OFF3, a3 ON3/OFF1, c3 ON3/OFF1, null ON3, b2 ON2 |
| Gates | G0, G1, G1b, G2, G3 | G0, G2, G3 (G1 carried over) |
| Time | ~4 h 25 min (gates+lead-in ~60 min, 2 h 12 min unattended, 66 min attended) | ~5 h 20 min (gates+lead-in ~45 min, 4 h 35 min unattended) |
| Sheet | `RUN1_SHEET.md` | `RUN2_SHEET.md` |
PC4 is rebooted between the runs.

## Files
- `perpc_run1/`, `perpc_run2/` — one runner per PC per run (role, port and trial order baked in). Same logic as the 8 Dec runner: 11-min slots (5 min normal, 2 min event, 3 min recovery, 1 min gap), one 3-2-1 Enter per block, absolute-time anchoring.
- `healer/` — `healer_hw.py`, `decision_rule_v5.py` (frozen v4 + flood check D4), `frozen/` (v4, base rule, extractor — byte-identical to the frozen copies), provisioning and context files, `freeze_healer.json` (the healer refuses to start if any of these changed).
- `pc4_standby.cfg`, `pc4_pmclog.sh` — PC4 standby (Run 1).
- `gates/` — G1 (`g1_xdp_test.sh`), G1b (`g1b_watch.py`), G2 (`g2_check.py`), G3 (`g3_leadin_check.py`).
- `analysis/analyse_healer.py` — the pre-registered analysis (frozen before any trial).
- `healer/xdp/` — the XDP filter: source `xdp_ptp_allowlist.c`, generator `build_xdp.py`, generated headers and the two compiled objects (`_run1.o` admits PC2+PC4+PC3, `_run2.o` admits PC2+PC3). No package install needed on PC3 (Ubuntu 22.04 has no xdp-tools package; iproute2 loads the object).
- `prereg/PREREG_HEALER.md` (includes the AI addendum v3 verbatim), `ORDER_FROZEN.csv`, `FREEZE.json`, `MANIFEST_*.csv`, `SOURCES.md`, `VERIFICATION.md`.

## Rules on the day
- Never edit lab.sh, configs, attack tools or anything in `healer/`. Never change a clock by hand (PC4's standby ptp4l steering PC4's clock is intended). No internet on the lab switch.
- After pressing Enter, do not touch the PCs except the cable-pull prompts on PC3.
- If anything differs from the sheet: do not improvise; note the time, photograph the screen, tell Tanmay.
