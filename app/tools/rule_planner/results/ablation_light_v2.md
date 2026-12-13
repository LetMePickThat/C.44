# Rule planner ablation, variant light_v2

Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.

| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |
|---|---|---|---|---|---|---|---|---|---|
| mission_environment | E_EARTH | OK -> OK | 2.670 -> 2.660 | 1.9 -> 2.0 | 18131 -> 17865 (21000.00) | 0.182 -> 0.170 | 0.026 -> 0.025 | 0.93 | 0.93 |
| mission_environment | E_KKV_SPJ | OK -> OK | 2.815 -> 2.820 | 1.3 -> 1.4 | 507 -> 547 (500.00) | 0.328 -> 0.272 | 0.048 -> 0.040 | 0.83 | 0.83 |
| mission_environment | E_JAMMED | OK -> OK | 2.845 -> 2.840 | 1.4 -> 1.4 | 3002 -> 3360 (3000.00) | 0.073 -> 0.070 | 0.011 -> 0.010 | 0.96 | 0.96 |
| mission_example | S01 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 6105 -> 6107 (5000) | 0.002 -> 0.002 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_example | S02 | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 573 -> 576 (500) | 0.006 -> 0.006 | 0.001 -> 0.001 | 1.02 | 1.02 |
| mission_example | S03 | OK -> OK | 2.845 -> 2.695 | 1.7 -> 1.4 | 8211 -> 9706 (8000) | 0.006 -> 0.006 | 0.001 -> 0.001 | 1.08 | 1.08 |
| mission_frames | PROT | OK -> OK | 2.695 -> 2.695 | 1.5 -> 1.4 | 338 -> 300 (300.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.93 | 0.92 |
| mission_frames | DEEP | OK -> OK | 2.770 -> 2.695 | 1.5 -> 1.4 | 3167 -> 3192 (3000.00) | 0.223 -> 0.228 | 0.032 -> 0.033 | 1.02 | 1.02 |
| mission_frames | ORBIT | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 2032 -> 2048 (2000.00) | 0.012 -> 0.012 | 0.002 -> 0.002 | 0.99 | 0.99 |
| mission_frames | HORIZON | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.3 | 2164 -> 2161 (2000.00) | 0.005 -> 0.005 | 0.001 -> 0.001 | 0.92 | 0.92 |
| mission_frames | AXIS | OK -> OK | 2.845 -> 2.695 | 1.7 -> 2.0 | 2060 -> 2053 (2000.00) | 0.009 -> 0.008 | 0.001 -> 0.001 | 1.07 | 1.07 |
| mission_redundancy_demo | A1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2070 -> 2835 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_redundancy_demo | B1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2066 -> 2829 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_redundancy_demo | A2_VEILLE | OK -> OK | 2.770 -> 2.695 | 1.4 -> 1.4 | 3178 -> 3885 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.02 | 1.02 |
| mission_redundancy_demo | B2_AUTOPROT | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 298 -> 298 (20.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_redundancy_demo | A3_HIBAND | OK -> OK | 2.860 -> 2.860 | 2.0 -> 2.0 | 3405 -> 5091 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.01 |
| mission_redundancy_demo | B3_EDGE | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 2182 -> 2777 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.03 |
| mission_redundancy_demo | A4_SEARCH | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2143 -> 3011 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.98 | 0.98 |
| mission_redundancy_demo | B4_FINE | OK -> OK | 2.770 -> 2.700 | 1.9 -> 2.0 | 2261 -> 3091 (1500.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.06 | 1.09 |
| mission_redundancy_demo | A5_SHORT | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 536 -> 519 (500.00) | 0.007 -> 0.007 | 0.001 -> 0.001 | 1.01 | 1.01 |
| mission_redundancy_demo | B5_LONG | RELIEVED -> RELIEVED | 2.845 -> 2.695 | 2.0 -> 2.0 | 3239 -> 3965 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | - | - |
| mission_sky_demo | SUN | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 1598 -> 1623 (1500.00) | 0.009 -> 0.011 | 0.001 -> 0.002 | 1.18 | 1.18 |
| mission_sky_demo | EARTH | OK -> OK | 2.695 -> 2.695 | 1.4 -> 2.0 | 2010 -> 638 (1500.00) | 0.131 -> 0.092 | 0.019 -> 0.013 | 0.76 | 0.76 |
| mission_sky_demo | MOON | OK -> OK | 2.695 -> 2.695 | 1.7 -> 1.4 | 3052 -> 3245 (3000.00) | 0.001 -> 0.001 | 0.000 -> 0.000 | 1.15 | 1.15 |
| mission_synthetic_mix | FWD | OK -> OK | 2.695 -> 2.695 | 1.6 -> 1.4 | 6494 -> 7925 (6000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.98 |
| mission_synthetic_mix | KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 521 -> 517 (500.00) | 0.188 -> 0.243 | 0.027 -> 0.035 | 1.29 | 1.29 |
| mission_synthetic_mix | SHIPW | OK -> OK | 2.770 -> 2.695 | 1.9 -> 2.0 | 3059 -> 5666 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_target_library | T_KKV | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.3 | 166 -> 505 (500.00) | 0.803 -> 0.677 | 0.117 -> 0.098 | 0.90 | 0.90 |
| mission_target_library | T_KKV_RETRO | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.3 | 370 -> 857 (800.00) | 0.560 -> 0.971 | 0.082 -> 0.141 | 1.73 | 1.73 |
| mission_target_library | T_SHIP | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 6731 -> 8800 (8000.00) | 0.025 -> 0.023 | 0.004 -> 0.003 | 1.55 | 1.55 |
| mission_target_library | T_DEBRIS | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 77 -> 164 (300.00) | 0.191 -> 0.435 | 0.028 -> 0.063 | 2.28 | 2.28 |
| mission_target_library | T_DECOY | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.3 | 383 -> 980 (1000.00) | 0.346 -> 0.648 | 0.050 -> 0.094 | 1.92 | 1.92 |
| mission_veille500 | CONE_D1 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8603 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.97 | 0.97 |
| mission_veille500 | CONE_D2 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8603 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.97 | 0.97 |
| mission_veille500 | CONE_D3 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8603 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.97 | 0.97 |
| mission_veille500 | CONE_D4 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8603 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.97 | 0.97 |
| mission_veille500 | VEILLE_KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 446 -> 457 (500) | 0.416 -> 0.395 | 0.060 -> 0.057 | 0.95 | 0.95 |
| TEST_MOON_KKV_ATTACK | S01 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 530 -> 530 (500.00) | 0.035 -> 0.035 | 0.005 -> 0.005 | 1.00 | 1.00 |
| TEST_MOON_KKV_ATTACK | S02 | RELIEVED -> RELIEVED | 2.695 -> 2.695 | 2.0 -> 2.0 | 3493 -> 4389 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | - | - |
| TEST_MOON_VELOCITY_FRAME | SP | OK -> OK | 2.845 -> 2.695 | 1.3 -> 1.3 | 828 -> 811 (800.00) | 0.046 -> 0.046 | 0.007 -> 0.007 | 1.01 | 1.01 |
| TEST_MOON_VELOCITY_FRAME | S01 | OK -> OK | 2.845 -> 2.695 | 1.8 -> 2.0 | 15105 -> 16048 (15000.00) | 0.050 -> 0.051 | 0.007 -> 0.007 | 1.02 | 1.02 |
| TEST_MOON_VELOCITY_FRAME | S02 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 9038 -> 10100 (8000.00) | 0.003 -> 0.004 | 0.000 -> 0.001 | 1.16 | 1.16 |
| TEST_MOON_VELOCITY_FRAME | S03 | OK -> OK | 2.845 -> 2.695 | 1.4 -> 1.4 | 4887 -> 4681 (4000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 8.25 | 8.25 |

| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | OK -> not OK (!!) | not OK -> OK |
|---|---|---|---|---|---|---|---|
| mission_environment | 129 | NOK -> NOK | 3/0 -> 3/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_example | 15 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_frames | 52 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_redundancy_demo | 13 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_sky_demo | 29 | NOK -> NOK | 1/1 -> 2/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_synthetic_mix | 43 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_target_library | 111 | NOK -> NOK | 9/7 -> 6/6 | SHORT -> SHORT | ABSORBED -> ABSORBED | !! T_DEBRIS.revisit, T_DECOY.revisit, T_KKV_RETRO.revisit, T_SHIP.revisit, ship.energy | F1.energy, T_KKV.range, T_KKV_RETRO.range, search T_KKV.shed at the peak, search T_KKV.ship power served |
| mission_veille500 | 8 | NOK -> NOK | 1/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| TEST_MOON_KKV_ATTACK | 164 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| TEST_MOON_VELOCITY_FRAME | 67 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
