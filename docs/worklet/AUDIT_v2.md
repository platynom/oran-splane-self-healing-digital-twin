# Claim and metric audit for paper v2 and deck v11 (16 Dec 2026)

Scope: every claim and number added or changed between paper v1 and v2, plus re-checks of v1 claims that the hardware runs could contradict. Method: recompute from raw logs or captures where possible, and check literature claims against the publisher or arXiv page.

## 1. New measurements made for this audit
| Check | Source | Result |
|---|---|---|
| Injected condition on the wire, Run 2 | PC1 pcaps (238 MB), wire_check.py | All 20 attack trials: condition present for 120 s at the launched rate. All 5 benign trials: absent. |
| Reaction latency | PC3 healer logs, latency.py (single clock) | First frame → isolation decision 1.0–2.0 s. Decision → XDP attached 20–29 ms (a1, a2), 100–157 ms (a3). |
| Observe-arm detection | PC3 healer logs | 8/8 OFF attack trials alarmed 1.1–2.1 s after the mark. |
| Benign false alarms | PC3 healer logs | Run 1: 11,223 evaluations, 0 ATTACK, 0 actions (193 UNKNOWN/NO_EVIDENCE → escalations for failover and cable pull). Run 2: 9,294 benign-time evaluations, 0 non-benign. |
| Pre-registered secondary AI analysis | FREEZE_v3 inputs (28/28 hashes match), reproduction gate PASS | v4 OR M-TF: 60/60 attack and 0/210 benign segments flagged. M-GBT: 6/28 CPU-stress segments falsely ATTACK. |
| Cause of a3 OFF unhealthy 15.5 s | PC3 ptp4l log | Port FAULTY for 16 s after "timed out while polling for tx timestamp", 42 s into the flood. The only such fault in Run 2; with n = 1 it is not attributable. |

## 2. Corrections made (v1 or earlier wording → v2)
1. The abstract said the forged-Sync attack "drove the victim offset to 25.8–25.9 s". That range is the median; the maximum was 32.2–38.9 s. v2 states the median explicitly.
2. "Verified recovery" (title, conclusion): the hardware VERIFY step checks a provisioned parent and GM with port SLAVE or UNCALIBRATED. It accepted 4/9 isolations while UNCALIBRATED. v2 says "control-matched recovery" and states what VERIFY checks. The architecture text "synchronized state" was corrected the same way.
3. TIMESAFE sentence: "such attacks can make a radio unit crash" → "a spoofing attack can make a production-ready O-RAN base station fail within about two seconds, after which manual intervention was needed" (wording checked against the ACM TOPS author version).
4. Health metric: the 1 ms and 110 µs thresholds are now stated as our choices from measured benign data (max 135 µs over 37,608 samples), not standard limits. G.8271.1 is stated as not assessable.
5. Statistics: p = 0.05 is the floor for 3 vs 3. No multiplicity correction was pre-registered, and with Bonferroni over two attacks neither result reaches 0.05. Stated.
6. Isolation does not prevent the first hit: with the healer ON, forged Sync still reached 0.38–0.62 s offset in 2/3 trials. Stated.
7. c3 ON was unhealthy for longer than OFF, but no action was taken in either arm. v2 states that the difference reflects attack-onset variability, not the healer.
8. The offline-replay figure "≈2.75 s from first frame to isolation" (v1, deck v10) is replaced by the live single-clock measurement of 1.0–2.0 s to the decision.
9. Related work: added Moussa et al. (IEEE TSG 9(5):3954–3965, 2018, doi 10.1109/TSG.2016.2644618) and Borges Hink et al. (ISRCS 2014, doi 10.1109/ISRCS.2014.6900095). Both were verified on publisher or index pages.
10. Comparison: added an explicit statement that we did not benchmark against TIMESAFE's monitor, PTPsec, PRTESLA-C or Moussa et al. No "best" or "better" claim is made, and none exists anywhere in v2 (checked by grep).
11. Paper "What we did not do" has been rewritten as "Limitations and what we did not do". The hardware trials are no longer listed as future work.

## 3. Claims re-checked and kept
- 168-run and 140-run software numbers, Session 1 and Session 2 numbers, and AI-layer numbers: unchanged from v1, which had been checked against the source files on 11–13 Dec.
- TIMESAFE "over 97.5 % accuracy": matches the TIMESAFE abstract.

## 4. Open items (not fixable offline)
- Run 1 has no capture, so its wire check and AI re-test are impossible.
- n = 3 per arm. More repeats need lab time.
- No benchmark against other defences on the same testbed.
- Healer design gaps: no automatic release after isolation, and VERIFY does not check servo lock.
- Author list, affiliations and emails are still to be confirmed by the team.
