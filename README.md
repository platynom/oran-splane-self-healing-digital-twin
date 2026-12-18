# Telling Timing Attacks from Benign Faults on the O-RAN Fronthaul S-Plane

**Samsung PRISM worklet: AI-Native Self-Healing O-RAN Network using a Digital Twin**
Team: Tanmaya Kumar, Raghu Ram K, Munipalle Jaswanth Kumar · Mentors: Navin Kumar (Amrita Vishwa Vidyapeetham), Bikas Singh (NovaThink Tech)

In Open RAN the radio unit takes its time from the Precision Time Protocol (PTP) over an unauthenticated fronthaul. This project builds and tests a monitor that tells timing attacks apart from benign faults that look like them, and a recovery loop that fixes the attacks automatically. It reports what happens when acting helps, harms or does nothing, each against a matched no-action control.

New here? Start with **[docs/PROJECT_EXPLAINED.md](docs/PROJECT_EXPLAINED.md)**, the whole project in plain language. The paper is [paper/PRISM_IEEE_Paper_v2_1.pdf](paper/PRISM_IEEE_Paper_v2_1.pdf).

## Main results (paper v2.1, 17 Dec 2026)

| Where | What was measured | Result |
|---|---|---|
| Software testbed (linuxptp, 168 runs, 14 scenarios) | Frozen standards-based rule | Macro sensitivity 0.990, specificity 0.783 |
| Software testbed (140 pre-registered runs vs no-action controls) | Recovery loop | Time on a rogue or forging clock 38.5–39.0 s → median 2.0–2.5 s of 40 s |
| Hardware lab, Session 2 (5 attacks, 11.5 h overnight benign) | Frozen rule v4 | 4 of 5 attack classes detected, 0 false alarms on benign data |
| Hardware lab, Runs 1–2 (43 pre-registered trials) | Healer acting vs observing | Isolation 1–2 s after the first attack frame; unhealthy time 121–124 s → 1.1–4.4 s (forged Sync, rogue GM; 3 vs 3, one-sided p = 0.05); no action in 23 benign trials |
| Offline, leave-one-attack-out on recorded captures | Does learning help where the rule is blind? | Delay_Req flood: rule without its clause 0/180, transformer trained without any flood 180/180; no gain for forged Sync or whole-second abuse |
| Offline, 36 replays where the attacker forges the GM's address | ML-triggered holdover (healer v3) | Acted in 30/36 (rule-based healer: 0/36), but 5 false holdovers in 13.8 h benign: fails its pre-registered bound |

Samples are small and no radio unit was in the loop. Limitations are listed in Section V of the paper and in [docs/worklet/](docs/worklet/).

## Repository layout

| Path | Contents |
|---|---|
| [paper/](paper/) | IEEE conference paper v2.1: PDF, LaTeX source (IEEEtran), figures, figure scripts |
| [presentation/](presentation/) | Final review deck v11 (PPTX, PDF) |
| [figures/](figures/) | Paper figures 1–6 as PNG |
| [docs/PROJECT_EXPLAINED.md](docs/PROJECT_EXPLAINED.md) | Plain-language guide to the whole project |
| [docs/worklet/](docs/worklet/) | Worklet summary, claim audit, errata (13, 16, 17 Dec), trace from every paper number to its source file, Run 2 wire check and latency, secondary AI re-test |
| [docs/research/](docs/research/) | Catalogues of benign faults and conformance/robustness tests used to design the scenarios |
| [data/](data/) | All 19 collected datasets (`data/archives/`, Git LFS) and their index: what was collected, how, sizes, SHA-256 checksums |
| [01_CURRENT_SPlane_SelfHealing/oran_splane_selfhealing/](01_CURRENT_SPlane_SelfHealing/oran_splane_selfhealing/) | Software testbed package: ingest, PTP deep extraction, frozen rules (`run/`), harness, statistics, tests (CI) |
| [outputs/empirical_software_network_pilot_v1/](outputs/empirical_software_network_pilot_v1/) | September software-network pilot: scripts, reports and the v4 captures the tests use (all other runs are in data/archives/) |
| [code/recovery_loop_software/](code/recovery_loop_software/) | Recovery loop and the frozen testbed copy behind the 140-run campaign |
| [code/hardware_analysis/](code/hardware_analysis/) | Session 1 analysis, frozen rule v4, AI layer v2 pipeline, Session 2 evaluation |
| [code/hardware_recovery_kit/](code/hardware_recovery_kit/) | Pre-registered hardware healer kit exactly as delivered to the lab (Runs 1 and 2) |
| [code/run2_analysis/](code/run2_analysis/) | Run 2 wire check, latency, secondary AI re-test, paper and deck build scripts |
| [code/offline_evaluation/](code/offline_evaluation/) | Method benchmark, rule v6 / content shield / healer v2, self-learning memory, red-team, leave-one-attack-out and healer v3 (code, protocols, results, retrained models) |
| [archive/2026-08_ml_pipeline_withdrawn/](archive/2026-08_ml_pipeline_withdrawn/) | August 2026 ML-pipeline reports. **Withdrawn as evidence** (train/test leakage and simulation-only features); kept for transparency |
| [02_PREVIOUS_Work/](02_PREVIOUS_Work/) | Earlier generations of the worklet (RRC/PPO, KPM/FlexRIC twin) |

## Datasets

All collected datasets are in [data/archives/](data/archives/) (626 MB, Git LFS: click to download, or `git lfs pull` after cloning). See [data/README.md](data/README.md) for what each one contains, how it was collected and its checksum. In brief:
- software detection (168 runs) and recovery (140 runs) campaigns;
- the September software pilot;
- the August software-testbed telemetry and the October two-machine measurement;
- hardware Session 1 (4.19 h benign) and Session 2 (5 attacks + controls + 11.5 h overnight);
- raw logs and captures of hardware recovery Runs 1 and 2, with their analysis;
- the AI layer data, the healer pre-registration, and the frozen working inputs of the offline evaluation.

## Reproducing

- Software package tests: `cd 01_CURRENT_SPlane_SelfHealing/oran_splane_selfhealing && pip install -r requirements.txt && python -m pytest tests` (82 pass, 2 skip on Python 3.13; also run by CI).
- Paper: build `paper/main.tex` with pdflatex + bibtex (IEEEtran), or upload the folder to Overleaf.
- Offline evaluation: each folder in `code/offline_evaluation/` has its protocol (hashed before scoring), report and scripts. Paths in the scripts point to the original working directory; the inputs are `data/archives/offline_evaluation_inputs_2026-12-16.zip`.
- Every number in paper Section IV-K is mapped to its source file in [docs/worklet/PAPER_V2_1_TRACE.md](docs/worklet/PAPER_V2_1_TRACE.md).

## Integrity

Results were pre-registered and rule files hash-frozen before evaluation. Corrections are published, not hidden: see the errata in [docs/worklet/](docs/worklet/) and the withdrawn August material in [archive/](archive/).

## License

MIT (see [LICENSE](LICENSE)). Third-party standards and the public TIMESAFE captures are not redistributed here.
