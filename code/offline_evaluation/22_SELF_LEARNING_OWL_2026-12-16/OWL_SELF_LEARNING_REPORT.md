# Can the AI learn from past attacks and adapt by itself? Open-world self-learning (OWL) test on all project data, 16 Dec 2026

Protocol: OWL_PROTOCOL.md (sha256 b5bde353…), fixed before running. Variants marked **post-hoc** were designed after seeing the first results.

## 1. Does such an approach exist?
Yes. In general network security it is called open-world or continual intrusion detection. It works in three stages:
1. Detect "something new".
2. Get a label for the new episode, either from an analyst or by clustering.
3. Grow the model incrementally, without forgetting old attacks.

Examples: the stage-wise unknown-DoS framework (Future Internet 2026), ACORN-IDS (continual novelty detection), MI²DAS (open-set + incremental), and the autonomous self-incremental UAV IDS.

**I found no published work that applies this to PTP / fronthaul timing.** This is a real gap.

## 2. What we built (OWL) from parts we already had
- **A – zero-day detector:** our frozen transformer M-TF. It was trained on software data only, and is commissioned on each day's first 15 minutes.
- **B – episodic memory:** every labelled past episode is stored. A new segment that resembles a stored episode gets that label, which names the attack (diagnosis).
- **C – learning:** every alarm or escalation becomes a stored episode once it is labelled.
  - O1: an analyst gives one label per new episode (simulated here from ground truth).
  - O2: fully automatic. The label is "attack" if the client's clock was harmed, otherwise "benign".
- **Fair comparator:** the rule frozen *before* it saw each attack. That is v4 for the hardware flood and v3 for software, before the engineer's fixes (D4, v6).

## 3. Results

### Hardware, in real time order (8 Dec → 15 Dec, 1,442 scored segments)
| | Rule v4 frozen (8 Dec) | A only (no learning) | OWL-O1 (analyst labels) | Rule v4 + learned OWL |
|---|---|---|---|---|
| Flood a3: segments detected (8 Dec / 15 Dec) | 0/9 / 0/12 | 9/9 / 12/12 | 9/9 / 12/12 | 8/9 (+1 escalated) / 12/12 |
| All other attack classes | 100 % | 100 % | 100 % | 100 % |
| Attacks named correctly on 15 Dec | – | – | **59 of 60** correct, 1 a1 segment unnamed (from 8 Dec memory; corrected 17 Dec from "59/59") | – |
| Benign false ATTACK (1,337 segments) | 0 | 6 | 0 (O1) / 6 (asym) | **0** |
| Benign escalations, 11.5 h overnight | 0 | **933** | **1** | 1 |
| Analyst labels needed | – | – | 20 (27 asym), 1 of them on 15 Dec | 20 |
| Code changes by an engineer | D4 needed | – | none | **none** |

**Rule v4 + learned OWL** = the rule acts; OWL acts only on attack types it has learned; OWL's zero-day alarms are escalated. With **one analyst label** it learned the flood that the frozen rule could not see. That reproduces the engineer's D4 code patch, with no new code.

### Software: 50 random arrival orders of 144 runs; every first encounter of a type is genuinely unseen (leave-one-scenario-out model)
| | Rule v3 frozen | Rule v6 (engineer-fixed) | A only | OWL-O1-asym | Rule v3 + learned OWL | Rule v3 + OWL that may downgrade rule actions (post-hoc) |
|---|---|---|---|---|---|---|
| Attack runs acted on | 0.99 | 0.99 | 0.81 | 0.98 (later encounters) | **0.999** | 0.98 |
| Silent misses | 0.010 | 0.010 | 0 | 0.018 | **0.000** | 0.000 |
| Benign harmful actions | 0.25 (BC swap) | **0** | 0.25 | 0.27 (congestion) | 0.27 | **0.05** (BC swap 1.00 → 0.13) |
| Benign escalations | 0.02 | 0.02 | 0.75 | 0.02 | 0.24 | 0.46 |
| Attacks named correctly | – | – | – | 0.80 | – | – |
| Labels per stream | 0 | 0 | 0 | 21.8 | 21.8 | 21.8 |

What learning bought:
- **Escalations:** from 75 % to 2 % of benign runs.
- **The rule's one silent miss (blackhole C1):** acted on 92 % → 99.9 %.
- **The rule's own design error (BC swap):** corrected from analyst labels, 100 % harmful → 13 %. The cost is extra escalations, and no code was changed. The engineer's v6 fix is cleaner (0 harm, 2 % escalation).

### Fully automatic learning from healing outcomes (O2, no human): it fails
- **Why:** the healer removes the symptom, and harmless attacks (flood, malformed frames) never harm the clock. So the outcome oracle labels them benign and the memory learns the wrong thing.
- **As pre-registered:**
  - The flood was detected 1/21, malformed frames 0/9, the whole-second attack 0/21.
  - Forged Sync and the fake grandmaster were still detected, 54/54, but their memory label was "attack (auto)", so none was named (0/49 named correctly).
- **The post-hoc rule "learned benign cannot veto an alarm" prevents the damage.** It does not make automatic labels useful.

## 4. Verdict
- **AI/ML measurably wins in four ways:**
  - Zero-day detection of an attack that the frozen rule does not know (the flood).
  - Learning a new attack from **one label, without code**.
  - Naming the attack on later encounters (59 of 60 a week later, 1 unnamed).
  - Cutting escalations by about 99.9 % (933 → 1 overnight).
- **It does not win alone:**
  - It keeps false alarms on a benign look-alike (software congestion, 27 %).
  - It needs a human label per new episode.
  - Fully self-labelled learning from healing outcomes does not work.
- **The most apt design is the rule + the learning layer together.** Standards rules act on what is certain. OWL finds new attacks, learns them from one confirmation, and takes over handling them next time.

## 5. Limits
- This is offline replay of collected data, and the analyst labels are simulated from ground truth.
- The hardware attack types have **software analogues** that M-TF was trained on. So "unseen on hardware" means unseen hardware data. The software leave-one-scenario-out stream is the true unseen-type test.
- One attacker host.
- The memory distance threshold (99th percentile of benign distances) was fixed in advance and not tuned.
- The asym, hybrid and downgrade variants are post-hoc.
- **Bug found and fixed before reporting:** the first hardware run processed 15 Dec before 8 Dec, because the sort ordered the day labels alphabetically. All numbers above come from the corrected chronological run.

Sources: Future Internet 18(3):145 (2026, doi 10.3390/fi18030145); ACORN-IDS arXiv:2602.07291; MI²DAS arXiv:2602.23846; Farrukh & Khan arXiv:2112.11219.
