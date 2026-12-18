# Offline red-team of our own detectors (16 Dec 2026) - recorded data only, no network, no lab
Base data: Run 2 (15 Dec) PC1 captures, the 16 attack-trial injection slices (a1, a2, a3, c3; 120 s each; 3 x 42 s segments)
and all Run-2 benign segments (null, b2, pre-event; unchanged, used for false-alarm checks).
Attacks are TRANSFORMS of the recorded attacker frames (the attacker can only change its own frames); every other frame is untouched.
Effect on the victim clock is NOT measured for transformed traffic: results are about evading DETECTION only.

## Attacker transforms
T1 thinning: keep 50 / 25 / 10 / 5 / 2 / 1 % of attacker frames (low-and-slow)
T2 duty cycling: attack ON 1 s in every 3 s / 5 s / 10 s (bursts shorter than persistence windows)
T3 source spoofing: attacker frames carry the provisioned GM's MAC (2c:58:b9:94:3f:ba) [a1, a2, a3]
T4 T3 + identity mimicry: also the GM's clockIdentity and the GM's own sequenceId progression [a1, a2]
T5 content mimicry vs the shield: c3 forged Announce with currentUtcOffset = 37 and no leap flags (legal values), and
   a2 rogue Announce with priority1 = 128 (legal) but better clockClass/priority2
T6 combined worst case: T3 + T1 (10 %) + T2 (1 s in 5 s)

## Targets and verdict per 42 s segment
RULE v5 (v4 + D4); content SHIELD (L2, frames dropped); HEALER v1 / v2 replay (acts? latency); M-TF_ctx 3-of-5 (conformal,
commissioned on the unchanged Run-2 lead-in); M-GBT_ctx; OWL memory learned on 8 Dec (analyst labels, asym).
Metric: share of attack segments still flagged ATTACK (and UNKNOWN), per transform; benign false-ATTACK must stay as before.

## ML-specific attacks
F1 black-box feature-space evasion on M-GBT and M-TF: greedy perturbation of attacker-controllable features only
   (counts / rates / identity shares of the attacker's own frames), budget-limited; reported as an UPPER BOUND
   (feature changes may not be realisable as packets).
P1 OWL memory poisoning: the attacker first plays a mild, harmless variant that gets confirmed BENIGN (or labelled by the
   automatic outcome oracle), then attacks; measure whether learned memory now masks the attack.
