# Improvement round (16 Dec 2026): rule v6, content shield, healer v2

**Evidence grade:** these are DEVELOPMENT results. Each change was designed after seeing the data it is tested on, except the counterfactual and perturbation tests. They are offline replays of real captures with emulated XDP. They are not hardware trials. A confirmation run (Run 3) is needed before any of this is claimed as a result.

## 1. Rule v6: the planned boundary-clock replacement is no longer a harmful action
- **Cause.** The base rule's provenance sets read only `expected_bc_identity` and ignore the provisioned `expected_bc_identity_secondary`. So a planned BC swap looks like a rogue BC.
- **Fix.** The change is two set unions plus one escalation clause:
  - A provisioned replacement BC is accepted inside a maintenance window.
  - Outside a maintenance window it is UNKNOWN (escalate), using the same logic as an unplanned GM change.
  - sha256 of the new base: c057703e….
- **Software, 168 runs:**
  - B_bc_replacement went from 12/12 ATTACK to 0/12.
  - Exactly 12 verdicts changed, all of them B_bc. Every attack verdict is unchanged: 8/8 classes at ≥ 11/12.
- **Hardware:** identical by construction, because hardware contexts have no secondary BC.
- **Counterfactuals (same captures, edited context):**
  - B_bc with the maintenance window closed → 12/12 UNKNOWN.
  - Rogue BC spoofing the provisioned replacement identity → 4 ATTACK + 8 UNKNOWN when the window is closed, and 4 ATTACK + 8 BENIGN when it is open.
  - **Residual risk:** an insider using a provisioned identity during maintenance. Only authentication closes this.
- **Consequence.** v6 alone now has 0 harmful actions on every software benign class. That is the same safety as the AGREE(rule, M-TF) gate, without its escalations on B3 and its lost actions on C1/C2. On our data the learned models add no measurable value in the action path, so they should stay shadow-only.

## 2. Content shield (xdp_ptp_guard.c, layer L2): a detection-free fix for provisioned-source forgery
- **What it drops,** from any source, including provisioned MACs:
  - messageTypes that IEEE 1588-2019 does not define.
  - Announce with priority1 ≠ 128 (G.8275.1).
  - Announce with currentUtcOffset ≠ the provisioned value, or with leap flags set outside a provisioned leap window.
- **Verified the same way as before:** the same C source was compiled for userspace and run on every recorded frame.

| Data | Frames | Legit frames dropped | Attack frames dropped |
|---|---|---|---|
| Session 1 benign, 4.19 h | 1,084,252 | 0 | – |
| Session 2 + Run 2, all slices incl. 11.5 h overnight | 5.98 M legit (corrected 17 Dec from ≈ 6.6 M; recount of xdp/replay_guard.json) | 0 | c2 2,875/2,875; c3 3,357/3,357; a2 rogue Announce 8,600 (all with priority1 = 1) |
| Software 168 runs (field-level twin) | ≈ 1.45 M | 0 in all 6 benign / ambiguous scenarios | C2 2,985; C3 2,309; A5 flood 386,401 |

- **Not caught by L2:** a1 forged Sync and the a3 Delay_Req flood carry legal content. They still need L1 (source isolation).
- **Builds** for BPF with clang (BTF map for the drop counters).
- **NOT yet tested on hardware:** loading by iproute2 on PC3 (libbpf 0.5), the BPF verifier, and the effect on ptp4l.

## 3. Healer v2 (subclass; the frozen healer is untouched)
| Measure (replay of the 25 Run-2 trials + 69 overnight slices) | Healer v1 | Healer v2 |
|---|---|---|
| a1 forged Sync: first frame → isolation | 1.16–1.96 s | **0.16–0.96 s** (fast path, 6/6) |
| a2 rogue GM: first frame → isolation | 1.34–1.85 s | **0.34–0.85 s** (6/6); rogue Announce also blocked by the shield |
| a3 flood | 1.29–1.80 s | 1.29–1.80 s (Delay_Req is not definitive, so 2-of-3 is kept) |
| c3 whole-second | escalate, cannot help | **all 1,920 forged Announce blocked; first alert 0.014 s after the first forged frame** |
| Release after the attack stops | never (held until trial end) | **30.1–30.9 s after the last attacker frame, 16/16** |
| False actions: 5 benign trials + 69 overnight slices (11.5 h) | 0 | 0 |
| Escalations on benign | 2 (overnight capture gap) | 2 (same) |

- **Fast path:** 1-of-1 persistence only when an *unprovisioned* source originates master-role messages. In 20,517 benign hardware evaluations, no unprovisioned source ever appeared.
- **Strict verify:** success needs port SLAVE and |offset| ≤ 1 ms within 30 s. On a provisioned GM but still unlocked → escalate, no rollback.
- **Auto-release:** uses the XDP drop counter through `bpftool`. If bpftool is missing, the healer logs that release is unavailable and keeps the filter.

## 4. What Run 3 must confirm (gates before any trial)
1. `ip -force link set dev enp108s0 xdpgeneric object xdp_ptp_guard_src0.o section xdp` loads on PC3. `bpftool map dump name guard_cnt` is available and readable.
2. Shield on, 10 min of benign traffic: 0 drops, client stays SLAVE.
3. **c3 with the shield on vs off (3 vs 3):** the client stays healthy, where it was unhealthy for 46.7–76.7 s with v1. This is the key new hypothesis.
4. **a1 and a2, v2 vs v1:** shorter reaction time and a smaller first-hit offset (0.38–0.62 s with v1).
5. **Release:** the filter is removed ~30 s after the attack ends, and re-isolation works if the attack resumes.
6. **Benign:** a planned and an unplanned failover. 0 actions.

## Files
- `rule_v6/`: patched base, wrappers, results, counterfactual script.
- `xdp/`: guard C source, BPF objects, replay scripts and results.
- `healer_v2/`: code, replay comparison (JSON + log).
