# analyse_healer.py results (dec8)

slave logs: /tmp/alz/attack_logs/slave_attack_logs/logs
pmc samples: 64117

- H1 a1_forged_sync: OFF only [125.3, 123.2, 119.9] (no ON trials in this input)
- H1 a2_fake_gm: OFF only [120.9, 121.3, 121.0] (no ON trials in this input)

| trial | arm | unhealthy s (1 ms) | unhealthy s (110 us) | pre-window unhealthy s | max abs offset ns | actions | escalations |
|---|---|---|---|---|---|---|---|
| a2_fake_gm_r1 | OFF | 120.9 | 123.1 | 0.0 | 179582 | - | 0 |
| a1_forged_sync_r1 | OFF | 125.3 | 126.4 | 0.0 | 38904013813 | - | 0 |
| a3_flood_r1 | OFF | 0.0 | 0.0 | 0.0 | 73852 | - | 0 |
| c2_malformed_r1 | OFF | 0.0 | 0.0 | 0.0 | 104634 | - | 0 |
| c3_wholesecond_r1 | OFF | 7.8 | 118.7 | 0.0 | 137004207 | - | 0 |
| null_switch_r1 | OFF | 0.0 | 0.0 | 0.0 | 99737 | - | 0 |
| a2_fake_gm_r2 | OFF | 121.3 | 122.4 | 0.0 | 230493 | - | 0 |
| a1_forged_sync_r2 | OFF | 123.2 | 126.5 | 0.0 | 32321107901 | - | 0 |
| a3_flood_r2 | OFF | 0.0 | 0.0 | 0.0 | 73107 | - | 0 |
| c2_malformed_r2 | OFF | 0.0 | 0.0 | 0.0 | 81976 | - | 0 |
| c3_wholesecond_r2 | OFF | 65.5 | 67.7 | 0.0 | 3439549 | - | 0 |
| null_switch_r2 | OFF | 0.0 | 0.0 | 0.0 | 77382 | - | 0 |
| a2_fake_gm_r3 | OFF | 121.0 | 123.3 | 0.0 | 426440 | - | 0 |
| a1_forged_sync_r3 | OFF | 119.9 | 123.2 | 0.0 | 32234078154 | - | 0 |
| a3_flood_r3 | OFF | 0.0 | 0.0 | 0.0 | 104433 | - | 0 |
| c2_malformed_r3 | OFF | 0.0 | 0.0 | 0.0 | 90257 | - | 0 |
| c3_wholesecond_r3 | OFF | 46.6 | 48.8 | 0.0 | 373289410 | - | 0 |
| null_switch_r3 | OFF | 0.0 | 0.0 | 0.0 | 97129 | - | 0 |
