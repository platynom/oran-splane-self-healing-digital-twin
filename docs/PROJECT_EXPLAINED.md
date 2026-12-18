# The project in plain language

Samsung PRISM worklet "AI-Native Self-Healing O-RAN Network using a Digital Twin". This guide explains, without jargon, what the problem is, what we built, how we tested it, what we found, what the IEEE paper says, and what is in the submission. Every number here is from the paper (v2.1, 17 Dec 2026) or its source files.

## 1. The problem

A mobile network's radio towers must all agree on the time, to within about a millionth of a second. If one tower's clock drifts, its radio signals collide with its neighbours' and calls drop.

In a modern "Open RAN" network the tower is split into two boxes connected by an Ethernet cable (the "fronthaul"). The radio box gets its time over that cable from a master clock, using a protocol called PTP (Precision Time Protocol). The master is the "grandmaster". The timing traffic is called the S-plane, the synchronization plane.

PTP has no password or signature. Any device plugged into that network can pretend to be a better master clock, send fake time messages, or flood the network. That is the attack side.

The hard part is the other side. Innocent things look exactly like attacks: a master clock is replaced during maintenance, a cable is pulled, the network gets congested, the master's CPU is overloaded. The right response is completely different. For an attack you cut the attacker off; for a fault you ride it out or switch to a backup clock. A monitor that cuts things off on every hiccup causes outages itself.

So the question of the whole project is: when timing goes wrong, is it an attack or an innocent fault, and can the system fix it automatically without making things worse?

## 2. What we built

1. **A decision rule (the "judge").** A fixed checklist derived from the PTP standards (IEEE 1588 and ITU-T G.8275.1) plus what the operator already knows: which devices are supposed to be masters, which addresses they use, what values they should send. It gives one of three answers: ATTACK, BENIGN, or UNKNOWN ("I'm not sure, ask a human"). The rule is frozen: its file is fingerprinted (hashed) before every test, so we could not quietly tune it to the test.
2. **A recovery loop (the "healer").** When the rule says ATTACK and names a source, the healer blocks that source with a kernel-level packet filter (XDP), then checks that the radio side is back on the right master clock, and rolls the block back if the check fails. If the answer is UNKNOWN, it escalates to a human instead of acting. A separate channel handles the clock simply disappearing (failover to a standby clock).
3. **Learned detectors (the AI layer).** Two machine-learning models trained on labelled examples: gradient-boosted trees (M-GBT) and a transformer that reads sequences of packets (M-TF). Both use conformal prediction, so they too can say "unsure" instead of guessing. Before use, they are "commissioned": calibrated on 15 minutes of the real network's normal traffic.
4. **Later additions, tested only on recordings** (Section III-E of the paper):
   - rule v6, which accepts a planned replacement of the boundary clock during a maintenance window;
   - a content shield that drops packets carrying illegal values, even from trusted addresses;
   - healer v2: faster, stricter checking, and it releases the block automatically;
   - healer v3: also acts on AI alarms, by putting the radio into holdover (running on its own clock) instead of blocking anyone;
   - a self-learning memory that remembers past attacks from a single analyst label.

## 3. How we tested it, in order

**August: a false start, and why it matters.** The first machine-learning pipeline gave excellent numbers. An audit then found that its "unseen" test data duplicated training files, and that many features only worked on simulated data. We withdrew those results publicly in the repository. This is why everything afterwards was pre-registered: hypotheses and pass/fail thresholds were written and fingerprinted before running.

**September: software testbed, detection (168 runs).** Six real PTP clock programs (linuxptp) ran in an isolated virtual network on one machine: two masters, one boundary clock, three radio-side clients. We injected 14 scenarios (8 attacks and 6 innocent look-alikes), 12 times each. The rule caught attacks with a sensitivity of 0.990 and cleared innocent events with a specificity of 0.783. The weak spot was a planned boundary-clock replacement, which the rule called an attack every time (fixed later by rule v6).

**October: software testbed, recovery (140 runs).** Each run had a twin "do nothing" control. Without the healer, the radio clients sat on a rogue or forging clock for 38.5–39.0 of 40 seconds; with it, a median of 2.0–2.5 seconds. One pre-registered "do no harm" test failed: the healer made one wrong failover during a real 16.5-second outage, and we report it.

**November 16: hardware lab, Session 1 (normal traffic only).** Four real PCs:
- PC2 is the master clock;
- PC3 is the "radio" client, the victim;
- PC4 is the attacker, and also the standby master in Run 1;
- PC1 records every packet.

We recorded 4.19 hours of normal traffic to learn what normal looks like on real hardware.

**December 8: hardware Session 2 (attacks).** Five attacks, each repeated with no-attack controls:
- a1, forged Sync (fake time messages);
- a2, rogue grandmaster (a fake, better-looking master);
- a3, a flood of Delay_Req messages;
- c2, malformed packets;
- c3, whole-second abuse (fake UTC-offset/leap-second values).

We also ran an innocent CPU-stress test and recorded 11.5 hours of overnight normal traffic. Measured harm ranged from none (malformed packets) through a median offset of 25.8–25.9 seconds (forged Sync) to the client being fully taken over (rogue grandmaster). The frozen rule (v4) detected four of the five attacks with no false alarm on any normal data. It missed the flood, so a flood check (D4) was added afterwards.

**The AI layer on hardware.** The models were excellent on attack types they had been trained on and failed on types they had not seen. For example, they caught 0% of malformed and whole-second attacks when those were held out of training. Abstention turns many of those failures into "unsure" instead of a wrong answer.

**December 14–15: hardware recovery trials (Runs 1 and 2, 43 pre-registered trials).** Each attack ran with the healer acting and with it only watching:
- The healer cut the attacker off 1–2 seconds after its first packet.
- For forged Sync and the rogue master, it cut the client's unhealthy time from 121–124 seconds to 1.1–4.4 seconds (three trials per arm; one-sided p = 0.05, the smallest possible with 3 vs 3).
- It took no action in 23 innocent trials (clock failovers, cable pulls, CPU stress, no-change runs).
- For the whole-second attack, sent from the real master's own address, it correctly raised an alarm but could not help, because blocking that address would cut off the real master too.
- We checked in the recordings that every attack actually happened as intended, and measured reaction times on a single clock.

**December 16–17: offline analysis of the recordings (no new lab runs).**
- *Method comparison.* On attack types a method had never seen, the rule was the best single method. Learned-only detectors failed most unseen types.
- *Improvements, replayed.* The shield dropped 0 of 7.5 million legitimate packets and every malformed, whole-second and rogue-master packet. Healer v2 reacted in 0.2–1.0 seconds and released the block 30 seconds after the attack stopped.
- *Red-team.* We modified the attacker's recorded packets in 14 ways: thinned to 1%, sent in bursts, sent from the real master's address, given legal-looking values.
  - Thinning and bursts barely fooled the rule.
  - Using the master's address hid the flood (0/12) and forged Sync (2/18) from the rule, but not from the transformer and the memory.
  - The gradient-boosted model gave up on any thinned attack.
- *The fair test of "does AI help?" (leave-one-attack-out).* For each attack we removed from the rule the check written for it, and retrained the AI without that attack. A control arm retrained it with nothing removed.
  - Flood: the rule without its flood check missed 180 of 180 segments; the AI trained without any flood caught 180 of 180.
  - Forged Sync and whole-second attacks: the AI added nothing. The rule still caught forged Sync through a more general check, and neither caught whole-second abuse.
  - Pooled: 0.78 versus 0.58 (statistically significant), but almost all of the gain is the flood.
- *AI-triggered healing (healer v3).* In 36 replays where the attacker uses the real master's address (where the rule-based healer never acts), v3 put the client into holdover in 30. All 6 misses were whole-second variants. The price was 5 false holdovers in 13.8 hours of normal traffic, about 9 a day. That fails the target we set beforehand (at most 1 a day).
- *Self-learning memory.* After one analyst label, the memory learned the flood (0/21 → 20/21 segments) with no code change. A week later it named 59 of 60 attack segments correctly. Labels taken automatically from the healing outcome did not work.
- *What nothing caught.* A master clock that slowly lies about its own time, or a device in the path adding delay, fooled every layer: rule, AI and memory.
- *Clock-impact model.* Our simulation of the radio's clock software failed its accuracy check (56% against the 80% required), so we report no simulated clock damage.

## 4. The honest bottom line

- **Proven on real hardware:** a standards-based rule plus an automatic healer cuts the time a victim spends on a malicious clock from about two minutes to a few seconds, for the two attacks that use their own address, with no wrong action on 23 innocent events.
- **Proven offline:** AI adds real value in two places. It detects a rate-based attack nobody wrote a rule for, and it can trigger a safe holdover when the attacker hides behind the real master's address, which the rule-based healer cannot handle.
- **Not proven:** that AI alone beats the rule (it does not); that AI-triggered healing is ready (it raises too many false holdovers); anything about real radios (none were in the loop). Samples are small.
- **The design our data supports:** the rule acts, AI is a second opinion, and a memory turns one analyst label into a new detection.

## 5. What the IEEE paper contains (v2.1, 12 pages, 13 references)

- **Abstract:** the problem, the method, the main numbers, who it is for.
- **I Introduction:** why timing matters and why the S-plane is fragile; related work and the gaps; our contributions; the paper's layout.
- **II System Architecture and Model:** the threat and fault model, the software testbed, the four-PC hardware lab, the monitoring and recovery design.
- **III Design and Development:** the PTP measurements used, the decision rule and its equations, persistence and the recovery algorithm, the learned detectors, the changes evaluated offline, and the test protocol.
- **IV Results and Discussion:**
  - software detection and recovery;
  - hardware Sessions 1 and 2, with the rules and AI on hardware data;
  - the AI layer, including the corrected TIMESAFE transfer test;
  - hardware recovery trials and the secondary AI re-test;
  - the offline evaluation, with the red-team table and Fig. 6;
  - discussion and comparison with other defences.
- **V Conclusion:** outcomes, challenges we hit (the withdrawn pipeline, broken scripts, unsynchronized lab clocks, a missing capture), and what we did not do.

## 6. What we are submitting

The package `19_PRISM_SUBMISSION_v2_2026-12-16` (77 files, 554 MB):

| Folder | Contents |
|---|---|
| 01_IEEE_draft | Paper PDF and the Overleaf LaTeX project |
| 02_Figures | All six figures as PNG |
| 03_PPT | Final review deck (PPTX, PDF); covers software and hardware, not the offline analysis |
| 04_Data | Every collected dataset plus raw logs and captures of the hardware runs |
| 05_Code | Testbed, recovery loop, rules, AI layer, hardware healer kit, analysis scripts |
| 06_Worklet | Summary, audit, errata, and a trace from every new number to its source file |
| 07_Offline_Evaluation | Code, results and retrained models of the offline analysis |
| MANIFEST.csv, VERIFY_REPORT.md | Checksums of every file and the integrity check |

The same material is in the public GitHub repository [platynom/oran-splane-self-healing-digital-twin](https://github.com/platynom/oran-splane-self-healing-digital-twin), with every dataset in `data/archives/` (Git LFS).
