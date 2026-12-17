# VERIFICATION — what was checked offline before delivery (2026-12-11)

Everything here ran in the build workspace on recorded 8 Dec data (development data, not evidence) or with stubbed lab tools. Nothing ran on the lab PCs. Evidence files are in `verification/`.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Frozen files byte-identical: decision_rule.py c362e110…, decision_rule_v4.py 41a1c978…, ptp_deep_extract.py 3e0fa9e9… | PASS (healer and v5 refuse to run otherwise; unit tests 1-2) | `healer/freeze_healer.json`, `unit_tests.txt` |
| 2 | Unit tests: hash refusal (healer, v5), provisioned MAC never isolated (GM, slave, PC4-in-run1), 2-of-3 persistence, BENIGN no action / UNKNOWN escalate, observe never acts, exact `ip link … xdpgeneric object …/off` commands and rollback, rolled-back MAC not re-isolated, one attach for several sources, XDP objects contain no maps/data sections, "+" sign parsing, exact Mann-Whitney (3 vs 3 separation p = 0.05) | 11/11 PASS | `unit_tests.txt` |
| 3 | D4 development check (complete 6 s windows) | a3 57/57; benign 0/8,111 (18 pre, 3 null, b2, lead-in, 69 overnight); a1/a2/c2/c3 0/228 | `dev_check_d4.txt` |
| 4 | Healer replay (actions mocked) over every 8 Dec slice, Run-2 provisioning | a1, a2, a3: ACT on 8c:dc:d4:54:1d:1f only, 3/3 each, ~2.75 s after the first attack frame (capture slice +309.0 s; first attack frame +306.25 s). c2, c3: ESCALATE, no ACT, 3/3. null 3, b2 1, lead-in 1, overnight 69 slices (40,572 evaluations): 0 ACT. | `replay_check.csv`, `replay_check_summary.txt` |
| 5 | Same replay, Run-1 provisioning (PC4 provisioned) on null, b2, lead-in, overnight, a1, a2 | 0 ACT anywhere; a1/a2 -> ESCALATE only (PC4 is a provisioned source in Run 1) | same |
| 6 | Overnight escalation | 1 escalation in 69 slices, at 2026-12-09 02:52:30 UTC: SERVICE_LOSS 2.56 s + A_intercept, caused by a capture-side gap (the slave kept receiving 16 Sync/s, MEASURED); no action | same |
| 7 | Live capture path: healer on a raw socket (loopback), 8 Dec a1 capture replayed in real time from 36 s before the attack | BENIGN before the attack; ATTACK and ACT on 8c:dc:d4:54:1d:1f 2.75 s after the first attack frame; VERIFY ok (stubbed pmc); XDP attach/detach calls correct | `live_lo_test_healer.jsonl`, `tests/live_lo_test.py` |
| 8 | Runner dry-run, all 8 per-PC files | slots exactly 660 s apart; Run 1: 12 + 6 trials (2 h 12 min + 66 min); Run 2: 25 trials (4 h 35 min); PC4/PC2 actions as specified | `dry_PC3_run2_sequence.txt`, `dry_PC4_run1_sequence.txt` |
| 9 | Runner real-mode timing test, 4 roles concurrently, short slots, stubbed tools | same mark on all PCs within 0.23 s (Run 2) / 0.44 s (Run 1, includes the b4 Enter prompts); attack/stress/GM stop-restart/standby start-stop at the right phase; healer ON may attach XDP (only on an ISOLATE decision); every slot end runs a no-op safety detach; OFF never attaches | `timing_run*.out`, `timing_run*_calls.log` |
| 9b | Same timing test with the REAL project lab.sh (c024364b…) on all PCs instead of a stub | marks written by lab.sh into events.csv on every PC, aligned within 0.03 s at injection start; `lab.sh status` snapshots parsed (portState/grandmasterIdentity); exit 0 | `timing_run2_reallabsh.out`, `timing_run2_reallabsh_pc3_events.csv` |
| 10 | analyse_healer.py on 8 Dec trials (all treated as OFF) | primary unhealthy s: a1 119.9-125.3, a2 120.9-121.3, c3 7.8-65.5, a3/c2/null 0.0; pre-windows 0.0 everywhere | `RESULTS_dec8.md`, `trials_dec8.csv` |
| 11 | Gate G3 script on the 8 Dec lead-in | PASS (582 samples, median 14.5 us, p99.9 118.7 us, max 118.7 us) | run during build |
| 12 | XDP filter logic: the same C source (`xdp_ptp_allowlist.c`) compiled for userspace and run on every frame of the 8 Dec slices | Run-2 list: 604,961/604,961 unprovisioned-source PTP frames DROP, 780,937/780,937 provisioned PTP frames PASS; Run-1 list: 1,385,898/1,385,898 PASS; 0 mismatches | `xdp_logic_test.txt` |
| 13 | XDP objects (clang 18, `-O2 -target bpf`) | sections `xdp` and `license` (plus symbol tables); no maps, .rodata, .data or BTF (MAC addresses compiled in as immediates); disassembly shows the 0x8100 / 0x88f7 checks and DROP(1)/PASS(2) returns. Loading into a kernel NOT possible offline -> G1 | `xdp_objdump.txt` |

## Defects found and fixed during the build
1. Slave snapshot loop could overshoot a phase boundary by up to 20 s (also present in the 8 Dec runner, where it produced the +0.9 s / +2.3 s late PC3 marks). Fixed: the loop now sleeps only until the boundary.
2. Healer stop waited a fixed 3 s; now waits up to 5 s for exit and continues as soon as the healer has stopped.
3. D4 originally had no minimum count (one stray Delay_Req could fire it); a floor of 10 frames (the same structural floor v3/v4 use for malformed frames) was added before freezing. The development check was re-run with the final code.
4. The loopback test sees every frame twice; a test-only flag `--skip-outgoing` exists for that test and is never used by the runner.
5. PC3 runs Ubuntu 22.04 (lab report); the 24.04 xdp-tools packages cannot install there and 22.04 has no xdp-tools package. The block is now a small XDP program loaded with iproute2 (PREREG, CHANGE RECORD).

## Not verified offline (checked on the day by gates)
- XDP stopping ptp4l on PC3's NIC/kernel -> G1.  PC4 standby behaviour and the slave accepting clockClass 248 -> G1b (the team's lab.sh must not set clock_class_threshold below 248; linuxptp default is 248).  Baseline quality without 5-8 ms bursts -> G3.
- lab.sh: the project copy (sha256 c024364b…; capture copy c4c6d1e9…) was read in full; every subcommand the runner calls exists (capture, gm, slave, pmclog, hostlog, mark, status, stop, pack); grandmasters default to software timestamping (`TS=S` override, exported by the PC2 runner); slave.cfg sets no clock_class_threshold (default 248). Which copy is on each PC is checked by the G0 hash on the day.
- PC3 kernel (`uname -r`) and iproute2 version -> G0. Generic XDP exists since Linux 4.12, so Ubuntu 22.04 kernels (5.15 GA, 6.x HWE) have it, but loading on PC3 is only proven by G1.
