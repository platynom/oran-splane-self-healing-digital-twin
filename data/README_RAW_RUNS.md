# Raw logs and captures of the hardware recovery trials (copied unchanged from the lab transfers)

| File | Run | PC (role) | Contents |
|---|---|---|---|
| pc3_run1_only.zip | Run 1, 14 Dec | PC3 (client + healer) | healer jsonl, pmc and ptp4l logs, events, pre-registered analysis |
| pc2_run1_only.zip | Run 1 | PC2 (grandmaster) | ptp4l and pmc logs, events |
| backupgm_attack_run2.zip | Run 1 (misleading file name) | PC4 (standby GM) | ptp4l logs showing PC4 taking the GM role |
| capture_attack_run2.zip | Run 1 (misleading file name) | PC1 (capture) | events only, no packets: the capture was started on a non-existent interface |
| pc1_run2_only.zip | Run 2, 15 Dec | PC1 (capture) | 6 pcaps (238 MB unpacked) from lead-in to end, events |
| pc2_run2_only.zip | Run 2 | PC2 (grandmaster) | ptp4l and pmc logs, events |
| pc3_run2_only.zip | Run 2 | PC3 (client + healer) | healer jsonl, pmc and ptp4l logs, events, pre-registered analysis |
| pc4_run2_only.zip | Run 2 | PC4 (attacker) | attack launch logs per trial |

- Two other transfers, gm_attack_run2.zip and slave_attack_run2.zip, arrived truncated (no central directory). They are not included. Their content is complete in the pc*_run2_only.zip files.
- Host clocks were not synchronized. Every machine's marks are on its own clock.
- The derived analysis is in ../data_hw_recovery_runs_analysis_2026-12-16.zip.
