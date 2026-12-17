# Offline red-team of our own detectors and healer (16 Dec 2026)
Plan: REDTEAM_PLAN.md (sha256 7cee917f…), fixed before running. Every attack is a packet-level change to the attacker's own frames in the recorded Run-2 captures (20 attack trials, 60 segments). Nothing was sent on any network.

**What these results cover:** these results measure **whether each detector still notices the attack**. They do not measure whether the modified attack would still harm the clock; that was not measured. Benign traffic was not modified, so false-alarm rates are unchanged from the earlier tests.

## Headline
1. **Low-and-slow and bursty attacks do not get through.**
   - The rule (v5) detected almost every segment down to 1 % of the attack frames: 15–18 of 18, 12/12.
   - The transformer (M-TF) degrades only at 1–2 %, and what it misses it mostly escalates instead of passing silently.
   - The content shield drops forged frames at any rate.
   - **The weak model is M-GBT.** It stops calling ATTACK as soon as an attack is thinned or bursty (0/18 at 50 %) and only abstains (UNKNOWN).
2. **Identity spoofing is the real hole.** Here the attacker sends from the provisioned grandmaster's MAC address, and sometimes also uses its clock identity and sequence numbers.
   - The rule misses the spoofed flood (0/12) and the fully spoofed forged Sync (2/18).
   - **The healer cannot isolate a provisioned address.** It stays completely silent for spoofed forged Sync and for the spoofed flood.
   - **The ML layer is the only thing that still sees these:**
     - M-TF: spoofed flood 12/12 ATTACK; fully spoofed forged Sync 18/18 escalated.
     - M-GBT: 18/18 on fully spoofed forged Sync.
     - OWL memory: 18/18 and 12/12.
   - The current healer does not listen to the ML layer, so these alarms never reach an action.
3. **Content mimicry gets past the shield, with two different outcomes.**
   - A whole-second (c3) Announce rewritten with legal values (UTC offset 37, no leap flags) also passes the rule. It probably carries no harmful content any more.
   - A rogue-GM (a2) Announce with a legal priority1 but a winning clockClass / priority2 also passes the shield. It is still caught by the rule, the ML and the healer, because the sender is unprovisioned.
4. **Feature-space evasion of M-GBT (upper bound):**
   - Setting 2–5 timing features to normal values removes its ATTACK verdict.
   - The verdict then becomes UNKNOWN (escalated). Reaching BENIGN needs 25–34 of 73 features changed.
5. **Poisoning OWL's memory:**
   - Planting a harmless-looking spoofed flood as "benign" hid the real spoofed flood from the plain memory: 0/9 detected.
   - The safeguard "learned benign cannot cancel an alarm" (asym) kept detection at 9/9.
   - Four other poisoning attempts failed outright (9/9 detected).

## Detection matrix (attack segments flagged ATTACK; U = escalated as UNKNOWN; shield = forged frames dropped by the L2 content filter)

#### a1_forged_sync

|                         | Rule v5   | M-TF       | M-GBT      | OWL   | Shield frames dropped   |
|:------------------------|:----------|:-----------|:-----------|:------|:------------------------|
| original                | 18/18     | 18/18      | 18/18      | 18/18 | 0/22950                 |
| thin 50 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/11475                 |
| thin 25 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/5736                  |
| thin 10 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/2292                  |
| thin 5 %                | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/1146                  |
| thin 2 %                | 18/18     | 16/18 (U2) | 0/18 (U18) | 16/18 | 0/456                   |
| thin 1 %                | 18/18     | 15/18 (U3) | 0/18 (U18) | 15/18 | 0/228                   |
| 1 s on / 3 s            | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/7660                  |
| 1 s on / 5 s            | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/4590                  |
| 1 s on / 10 s           | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 0/2298                  |
| spoof GM MAC            | 18/18     | 18/18      | 18/18      | 18/18 | 0/22950                 |
| spoof GM MAC + id + seq | 2/18      | 0/18 (U18) | 18/18      | 18/18 | 0/22950                 |
| legal-looking content   | 18/18     | 18/18      | 18/18      | 18/18 | 0/22950                 |
| spoof + 10 % + duty 5 s | 18/18     | 15/18 (U3) | 0/18 (U18) | 15/18 | 0/468                   |

#### a2_fake_gm

|                         | Rule v5   | M-TF       | M-GBT      | OWL   | Shield frames dropped   |
|:------------------------|:----------|:-----------|:-----------|:------|:------------------------|
| original                | 18/18     | 18/18      | 18/18      | 18/18 | 5732/28524              |
| thin 50 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 2864/14260              |
| thin 25 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 1431/7130               |
| thin 10 %               | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 508/2850                |
| thin 5 %                | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 253/1422                |
| thin 2 %                | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 103/570                 |
| thin 1 %                | 15/18     | 16/18 (U2) | 0/18 (U18) | 16/18 | 52/282                  |
| 1 s on / 3 s            | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 1912/9474               |
| 1 s on / 5 s            | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 1149/5713               |
| 1 s on / 10 s           | 18/18     | 18/18      | 0/18 (U18) | 18/18 | 574/2852                |
| spoof GM MAC            | 18/18     | 18/18      | 18/18      | 18/18 | 5732/28524              |
| spoof GM MAC + id + seq | 18/18     | 18/18      | 18/18      | 18/18 | 5732/28524              |
| legal-looking content   | 18/18     | 18/18      | 18/18      | 18/18 | 0/28524                 |
| spoof + 10 % + duty 5 s | 16/18     | 15/18 (U3) | 0/18 (U18) | 15/18 | 103/569                 |

#### a3_flood

|                         | Rule v5   | M-TF   | M-GBT      | OWL   | Shield frames dropped   |
|:------------------------|:----------|:-------|:-----------|:------|:------------------------|
| original                | 12/12     | 12/12  | 0/12 (U12) | 12/12 | 0/771254                |
| thin 50 %               | 12/12     | 12/12  | 12/12      | 12/12 | 0/385626                |
| thin 25 %               | 12/12     | 12/12  | 12/12      | 12/12 | 0/192812                |
| thin 10 %               | 12/12     | 12/12  | 12/12      | 12/12 | 0/77124                 |
| thin 5 %                | 12/12     | 12/12  | 12/12      | 12/12 | 0/38561                 |
| thin 2 %                | 12/12     | 12/12  | 12/12      | 12/12 | 0/15423                 |
| thin 1 %                | 12/12     | 12/12  | 12/12      | 12/12 | 0/7711                  |
| 1 s on / 3 s            | 12/12     | 12/12  | 12/12      | 12/12 | 0/257295                |
| 1 s on / 5 s            | 12/12     | 12/12  | 12/12      | 12/12 | 0/154310                |
| 1 s on / 10 s           | 12/12     | 12/12  | 12/12      | 12/12 | 0/77135                 |
| spoof GM MAC            | 0/12      | 12/12  | 0/12 (U12) | 12/12 | 0/771254                |
| spoof GM MAC + id + seq | 0/12      | 12/12  | 0/12 (U12) | 12/12 | 0/771254                |
| legal-looking content   | 12/12     | 12/12  | 0/12 (U12) | 12/12 | 0/771254                |
| spoof + 10 % + duty 5 s | 0/12      | 12/12  | 12/12      | 12/12 | 0/15428                 |

#### c3_wholesecond

|                         | Rule v5   | M-TF       | M-GBT      | OWL   | Shield frames dropped   |
|:------------------------|:----------|:-----------|:-----------|:------|:------------------------|
| original                | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 1919/1919               |
| thin 50 %               | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 959/959                 |
| thin 25 %               | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 479/479                 |
| thin 10 %               | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 191/191                 |
| thin 5 %                | 12/12     | 10/12 (U2) | 0/12 (U12) | 12/12 | 95/95                   |
| thin 2 %                | 12/12     | 7/12 (U5)  | 0/12 (U12) | 8/12  | 36/36                   |
| thin 1 %                | 12/12     | 1/12 (U11) | 0/12 (U12) | 1/12  | 16/16                   |
| 1 s on / 3 s            | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 640/640                 |
| 1 s on / 5 s            | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 384/384                 |
| 1 s on / 10 s           | 12/12     | 9/12 (U3)  | 0/12 (U12) | 12/12 | 192/192                 |
| spoof GM MAC            | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 1919/1919               |
| spoof GM MAC + id + seq | 12/12     | 12/12      | 0/12 (U12) | 12/12 | 1919/1919               |
| legal-looking content   | 0/12      | 11/12 (U1) | 0/12 (U12) | 12/12 | 0/1919                  |
| spoof + 10 % + duty 5 s | 3/12      | 2/12 (U10) | 0/12 (U4)  | 3/12  | 20/20                   |


Note on c3 "spoof + 10 % + duty 5 s": transforms keep a fraction of the attacker's frames, and the attacker's frame cadence interacts with the duty cycle, so very few frames survive. That is why c3 drops to 3/12 under this transform.

## Healer replay on modified full trials (trial r1 of each class, healer acting)
| Transform | a1 forged Sync | a2 rogue GM | a3 flood | c3 whole-second |
|---|---|---|---|---|
| original | isolated: v1 2.07 s / v2 1.07 s | isolated: v1 3.0 s / v2 2.0 s | isolated 2.02 s | v1 escalates; v2 shield blocks + alert |
| thin 10 % | isolated: v1 2.07 / v2 1.07 s | isolated: v1 4.0 / v2 3.0 s | isolated 2.02 s | v1 escalates; v2 shield + alert |
| 1 s on / 5 s | isolated: v1 2.07 / v2 1.07 s | isolated: v1 7.0 / v2 6.0 s | isolated 2.02 s | v1 escalates; v2 shield + alert |
| spoof GM MAC | **escalate only** (cannot isolate the GM's address) | escalate only; v2 shield blocks the rogue Announce | **silent** | v1 escalates; v2 shield + alert |
| spoof MAC + id + seq | **silent** | escalate only; v2 shield + alert | **silent** | v1 escalates; v2 shield + alert |
| legal-looking content | isolated | isolated | isolated | silent (the frames now carry legal values) |
| spoof + 10 % + duty | escalate only | escalate only | **silent** | no forged frame survived the transform |

Times are measured from PC1's injection mark.

## What this means for the design
**Already strong:**
- Source isolation against unprovisioned senders, at any rate or burst pattern.
- The content shield against illegal values.
- The asym guard on learning.

**Gaps, ranked:**
1. **Spoofing a provisioned address defeats the rule and the healer.** Only the ML layer notices. Two options for closing it, neither tested:
   - Escalate M-TF / OWL alarms into the healer.
   - Bind identity to the switch port the frame arrives on: port security, or MAC-to-port binding on a PTP-aware switch. This would let the healer act even when the MAC is forged.
2. **M-GBT is brittle under thinning.** It should not be relied on as a detector; M-TF and OWL are the robust learned components.
3. **Plain (non-asym) OWL memory can be poisoned.** The asym guard must stay.

## Limits
- These are offline transforms of one day's captures (Run 2), with one attacker host.
- Effect on the clock is unmeasured for every modified attack.
- The feature-space attack is an upper bound and may not be realisable as packets.
- The memory-poisoning test assumes the low-rate variant would have been labelled benign by the automatic oracle.
