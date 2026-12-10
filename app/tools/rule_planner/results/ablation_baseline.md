# Rule planner ablation, variant baseline

Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.

| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |
|---|---|---|---|---|---|---|---|---|---|
| mission_environment | E_EARTH | OK -> OK | 2.670 -> 2.820 | 1.9 -> 1.7 | 18131 -> 19448 (21000.00) | 0.182 -> 0.227 | 0.026 -> 0.033 | 1.25 | 1.25 |
| mission_environment | E_KKV_SPJ | OK -> OK | 2.815 -> 2.820 | 1.3 -> 1.4 | 507 -> 526 (500.00) | 0.328 -> 0.323 | 0.048 -> 0.047 | 0.98 | 0.98 |
| mission_environment | E_JAMMED | OK -> OK | 2.845 -> 2.840 | 1.4 -> 1.4 | 3002 -> 3116 (3000.00) | 0.073 -> 0.073 | 0.011 -> 0.011 | 0.99 | 0.99 |
| mission_example | S01 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 6105 -> 6105 (5000) | 0.002 -> 0.002 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_example | S02 | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 573 -> 576 (500) | 0.006 -> 0.006 | 0.001 -> 0.001 | 1.02 | 1.02 |
| mission_example | S03 | OK -> OK | 2.845 -> 2.695 | 1.7 -> 1.7 | 8211 -> 8000 (8000) | 0.006 -> 0.006 | 0.001 -> 0.001 | 1.01 | 1.01 |
| mission_frames | PROT | OK -> OK | 2.695 -> 2.695 | 1.5 -> 1.4 | 338 -> 350 (300.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.01 | 1.00 |
| mission_frames | DEEP | OK -> OK | 2.770 -> 2.695 | 1.5 -> 1.7 | 3167 -> 3191 (3000.00) | 0.223 -> 0.237 | 0.032 -> 0.035 | 1.07 | 1.07 |
| mission_frames | ORBIT | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 2032 -> 2032 (2000.00) | 0.012 -> 0.013 | 0.002 -> 0.002 | 1.01 | 1.01 |
| mission_frames | HORIZON | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 2164 -> 2187 (2000.00) | 0.005 -> 0.006 | 0.001 -> 0.001 | 1.20 | 1.20 |
| mission_frames | AXIS | OK -> OK | 2.845 -> 2.695 | 1.7 -> 1.7 | 2060 -> 2020 (2000.00) | 0.009 -> 0.007 | 0.001 -> 0.001 | 1.04 | 1.04 |
| mission_redundancy_demo | A1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2070 -> 2004 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_redundancy_demo | B1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2066 -> 2000 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_redundancy_demo | A2_VEILLE | OK -> OK | 2.770 -> 2.695 | 1.4 -> 1.4 | 3178 -> 3087 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.02 | 1.02 |
| mission_redundancy_demo | B2_AUTOPROT | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 298 -> 302 (20.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.02 | 1.50 |
| mission_redundancy_demo | A3_HIBAND | OK -> OK | 2.860 -> 2.860 | 2.0 -> 2.0 | 3405 -> 3405 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_redundancy_demo | B3_EDGE | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 2182 -> 2182 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_redundancy_demo | A4_SEARCH | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 2143 -> 2129 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.98 | 0.98 |
| mission_redundancy_demo | B4_FINE | OK -> OK | 2.770 -> 2.700 | 1.9 -> 2.0 | 2261 -> 2185 (1500.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.06 | 1.09 |
| mission_redundancy_demo | A5_SHORT | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 536 -> 518 (500.00) | 0.007 -> 0.007 | 0.001 -> 0.001 | 1.01 | 1.01 |
| mission_redundancy_demo | B5_LONG | RELIEVED -> RELIEVED | 2.845 -> 2.695 | 2.0 -> 2.0 | 3239 -> 3154 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | - | - |
| mission_sky_demo | SUN | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 1598 -> 1533 (1500.00) | 0.009 -> 0.016 | 0.001 -> 0.002 | 1.21 | 1.21 |
| mission_sky_demo | EARTH | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.7 | 2010 -> 895 (1500.00) | 0.131 -> 0.102 | 0.019 -> 0.015 | 0.83 | 0.83 |
| mission_sky_demo | MOON | OK -> OK | 2.695 -> 2.695 | 1.7 -> 1.7 | 3052 -> 3054 (3000.00) | 0.001 -> 0.001 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_synthetic_mix | FWD | OK -> OK | 2.695 -> 2.695 | 1.6 -> 1.7 | 6494 -> 6568 (6000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.02 | 1.02 |
| mission_synthetic_mix | KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 521 -> 500 (500.00) | 0.188 -> 0.281 | 0.027 -> 0.041 | 1.50 | 1.50 |
| mission_synthetic_mix | SHIPW | OK -> OK | 2.770 -> 2.695 | 1.9 -> 1.7 | 3059 -> 3526 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.01 | 0.99 |
| mission_target_library | T_KKV | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.4 | 166 -> 305 (400.00) | 0.803 -> 1.791 | 0.117 -> 0.260 | 2.30 | 2.30 |
| mission_target_library | T_KKV_RETRO | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 370 -> 455 (731.52) | 0.560 -> 0.639 | 0.082 -> 0.093 | 1.14 | 1.14 |
| mission_target_library | T_SHIP | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 6731 -> 6402 (6400.00) | 0.025 -> 0.012 | 0.004 -> 0.002 | 0.80 | 0.80 |
| mission_target_library | T_DEBRIS | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 77 -> 98 (274.32) | 0.191 -> 0.218 | 0.028 -> 0.032 | 1.14 | 1.14 |
| mission_target_library | T_DECOY | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 383 -> 511 (914.40) | 0.346 -> 0.592 | 0.050 -> 0.086 | 1.71 | 1.71 |
| mission_veille500 | CONE_D1 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D2 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D3 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D4 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | VEILLE_KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 446 -> 431 (500) | 0.416 -> 0.490 | 0.060 -> 0.071 | 1.18 | 1.18 |

| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | OK -> not OK (!!) | not OK -> OK |
|---|---|---|---|---|---|---|---|
| mission_environment | 391 | NOK -> NOK | 3/0 -> 3/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_example | 36 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_frames | 88 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_redundancy_demo | 90 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_sky_demo | 94 | NOK -> NOK | 1/1 -> 2/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_synthetic_mix | 103 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_target_library | 316 | NOK -> NOK | 9/7 -> 14/6 | SHORT -> SHORT | ABSORBED -> ABSORBED | !! F4.energy, T_DEBRIS.revisit, T_DECOY.revisit, T_KKV.revisit, T_KKV_RETRO.revisit, T_SHIP.revisit, ship.energy |  |
| mission_veille500 | 13 | NOK -> NOK | 1/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
