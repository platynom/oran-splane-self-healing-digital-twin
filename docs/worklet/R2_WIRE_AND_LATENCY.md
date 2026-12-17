# Run 2 (15 Dec 2026): on-the-wire check and healer reaction latency

Inputs: pc1_run2_only.zip (6 pcaps from PC1 eno1, 238 MB, plus PC1 events.csv) and pc3_run2_only.zip (healer jsonl, PC3 events.csv).
Scripts: wire_check.py (output wire_check.json) and latency.py (output latency_pc3clock.csv).

## A. Was the injected condition present on the wire? (PC1 clock, window = PC1 inj_start..inj_end ±30 s)
| Class | Trials | Attacker frames per trial (src 8c:dc:d4:54:1d:1f) | Expected from launch args | First to last frame |
|---|---|---|---|---|
| a1 forged Sync/Follow_Up (claims GM clockIdentity) | 6 (3 ON, 3 OFF) | 1914 Sync + 1914 Follow_Up, all with GM clockIdentity 2c58b9fffe943fba | 16/s × 120 s = 1920 | 120.0 s |
| a2 fake GM (Announce priority1 = 1) | 6 | 956–957 Announce + 1901 Sync + 1901 Follow_Up | about 8 Announce/s | 120.0 s |
| a3 Delay_Req flood | 4 (3 ON, 1 OFF) | 192,825–193,099 Delay_Req | about 1,607/s | 120.1 s |
| c3 whole-second (spoofs the GM MAC) | 4 (3 ON, 1 OFF) | 480 Announce from the GM MAC with currentUtcOffset 0, leap61 = 1, ptpTimescale = 1 | 4/s × 120 s = 480 | 119.9 s |
| b2 CPU stress, null switch | 5 | 0 attacker frames, 0 forged Announce | 0 | — |

- In every attack trial the condition was present for 120 s. In every benign trial it was absent.
- The genuine GM Announce (offset 37, leap61 0, ptpTimescale 0 as sent by this GM) continued alongside the forged ones in c3.
- PC1's first attacker frame arrives 0.2–7.2 s after PC1's own inj_start mark. The offset varies because the PC1 and PC4 schedulers mark on their own unsynchronised clocks. It is not an attacker delay, so latency is not computed across machines.

## B. Healer reaction latency (single clock: PC3)
The healer evaluates once per second (6 s window). "First alarm" is the first evaluation that names the attacker. The attacker's first frame therefore reached PC3 in the 1 s interval before that evaluation.

| Class (ON arm, n = 3 each) | First alarm → ACT | First attacker frame → ACT (bound) | ACT → XDP attached |
|---|---|---|---|
| a1 | 1.0 s (3/3) | 1.0–2.0 s | 25–29 ms |
| a2 | 1.0 s (3/3) | 1.0–2.0 s | 20–28 ms |
| a3 | 1.0 s (3/3) | 1.0–2.0 s | 100–157 ms |
| c3 | ESCALATE at the second alarm, no ACT (no isolatable source: the frames carry the GM's own MAC) | — | — |

- The 1.0 s step is the 2-of-3 persistence rule at a 1 s period. It is configured, not emergent.
- Observe-mode (OFF) arms raised the same alarm 1.1–2.1 s after the PC3 mark in all 8 OFF attack trials, with 126 non-benign evaluations each. Detection is therefore the same in both arms; only enforcement differs.
- Benign trials (b2 ×2, null switch ×3) had 0 non-benign evaluations.

## C. Defects and limitations found by this check
1. VERIFY reports ok = true when the GM identity is back. In 4/9 ACTs the port was still UNCALIBRATED at that moment (a1 r1–r3, a2 r1). VERIFY therefore confirms the GM identity, not servo lock. The recovery outcome claimed in the paper comes from the slave-side metric on PC2, so it is not affected. The wording must say "GM identity restored", not "verified locked".
2. After isolation the healer no longer sees the attacker's frames: XDP drops them before the AF_PACKET tap, which leaves 7–8 non-benign evaluations instead of 126. The healer cannot tell when an attack stops. The XDP rule stays in place until the trial ends (detach "trial end"). There is no automatic release.
3. Run 1 has no PC1 capture, so the wire check covers Run 2 only.
