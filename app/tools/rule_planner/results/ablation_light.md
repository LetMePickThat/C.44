# Rule planner ablation, variant light

Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.

| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |
|---|---|---|---|---|---|---|---|---|---|
| mission_environment | E_EARTH | OK -> OK | 2.670 -> 2.660 | 1.9 -> 1.4 | 18131 -> 19710 (21000.00) | 0.182 -> 0.285 | 0.026 -> 0.041 | 1.57 | 1.57 |
| mission_environment | E_KKV_SPJ | OK -> OK | 2.815 -> 2.765 | 1.3 -> 2.0 | 507 -> 462 (500.00) | 0.328 -> 0.603 | 0.048 -> 0.088 | 1.84 | 1.84 |
| mission_environment | E_JAMMED | OK -> OK | 2.845 -> 2.720 | 1.4 -> 1.4 | 3002 -> 3288 (3000.00) | 0.073 -> 0.077 | 0.011 -> 0.011 | 1.06 | 1.06 |
| mission_example | S01 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.4 | 6105 -> 8219 (5000) | 0.002 -> 0.003 | 0.000 -> 0.000 | 1.29 | 1.28 |
| mission_example | S02 | OK -> OK | 2.845 -> 2.695 | 1.5 -> 2.0 | 573 -> 638 (500) | 0.006 -> 0.008 | 0.001 -> 0.001 | 1.35 | 1.36 |
| mission_example | S03 | OK -> OK | 2.845 -> 2.695 | 1.7 -> 1.4 | 8211 -> 9706 (8000) | 0.006 -> 0.006 | 0.001 -> 0.001 | 1.12 | 1.12 |
| mission_frames | PROT | OK -> OK | 2.695 -> 2.695 | 1.5 -> 2.0 | 338 -> 327 (300.00) | 0.000 -> 0.001 | 0.000 -> 0.000 | 1.29 | 1.33 |
| mission_frames | DEEP | OK -> OK | 2.770 -> 2.695 | 1.5 -> 1.4 | 3167 -> 3192 (3000.00) | 0.223 -> 0.228 | 0.032 -> 0.033 | 1.02 | 1.02 |
| mission_frames | ORBIT | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 2032 -> 2048 (2000.00) | 0.012 -> 0.012 | 0.002 -> 0.002 | 0.99 | 0.99 |
| mission_frames | HORIZON | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.4 | 2164 -> 2372 (2000.00) | 0.005 -> 0.007 | 0.001 -> 0.001 | 1.16 | 1.16 |
| mission_frames | AXIS | OK -> OK | 2.845 -> 2.695 | 1.7 -> 1.4 | 2060 -> 2416 (2000.00) | 0.009 -> 0.006 | 0.001 -> 0.001 | 1.06 | 1.06 |
| mission_redundancy_demo | A1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 1.4 | 2070 -> 4725 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.33 | 1.30 |
| mission_redundancy_demo | B1_TRIM | OK -> OK | 2.770 -> 2.695 | 2.0 -> 1.4 | 2066 -> 4933 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.35 | 1.32 |
| mission_redundancy_demo | A2_VEILLE | OK -> OK | 2.770 -> 2.695 | 1.4 -> 1.4 | 3178 -> 4616 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.02 | 1.03 |
| mission_redundancy_demo | B2_AUTOPROT | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 298 -> 354 (20.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_redundancy_demo | A3_HIBAND | OK -> OK | 2.860 -> 2.860 | 2.0 -> 1.4 | 3405 -> 6662 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.36 | 1.37 |
| mission_redundancy_demo | B3_EDGE | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.4 | 2182 -> 2917 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 2.33 | 2.38 |
| mission_redundancy_demo | A4_SEARCH | OK -> OK | 2.770 -> 2.695 | 2.0 -> 1.4 | 2143 -> 4933 (2000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.40 | 1.37 |
| mission_redundancy_demo | B4_FINE | OK -> OK | 2.770 -> 2.700 | 1.9 -> 1.4 | 2261 -> 5121 (1500.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.45 | 1.37 |
| mission_redundancy_demo | A5_SHORT | OK -> OK | 2.770 -> 2.695 | 2.0 -> 2.0 | 536 -> 519 (500.00) | 0.007 -> 0.007 | 0.001 -> 0.001 | 1.01 | 1.01 |
| mission_redundancy_demo | B5_LONG | RELIEVED -> RELIEVED | 2.845 -> 2.695 | 2.0 -> 1.4 | 3239 -> 5162 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | - | - |
| mission_sky_demo | SUN | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 1598 -> 1623 (1500.00) | 0.009 -> 0.011 | 0.001 -> 0.002 | 1.18 | 1.18 |
| mission_sky_demo | EARTH | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 2010 -> 1705 (1500.00) | 0.131 -> 0.124 | 0.019 -> 0.018 | 0.95 | 0.95 |
| mission_sky_demo | MOON | OK -> OK | 2.695 -> 2.695 | 1.7 -> 1.4 | 3052 -> 3245 (3000.00) | 0.001 -> 0.001 | 0.000 -> 0.000 | 1.15 | 1.15 |
| mission_synthetic_mix | FWD | OK -> OK | 2.695 -> 2.695 | 1.6 -> 1.4 | 6494 -> 10281 (6000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.06 | 1.06 |
| mission_synthetic_mix | KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 2.0 | 521 -> 412 (500.00) | 0.188 -> 0.441 | 0.027 -> 0.064 | 2.35 | 2.36 |
| mission_synthetic_mix | SHIPW | OK -> OK | 2.770 -> 2.695 | 1.9 -> 1.4 | 3059 -> 8127 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.08 | 1.07 |
| mission_target_library | T_KKV | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 166 -> 341 (500.00) | 0.803 -> 1.177 | 0.117 -> 0.171 | 1.48 | 1.48 |
| mission_target_library | T_KKV_RETRO | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 370 -> 602 (800.00) | 0.560 -> 0.639 | 0.082 -> 0.093 | 1.14 | 1.14 |
| mission_target_library | T_SHIP | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 6731 -> 8800 (8000.00) | 0.025 -> 0.023 | 0.004 -> 0.003 | 1.55 | 1.55 |
| mission_target_library | T_DEBRIS | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 77 -> 164 (300.00) | 0.191 -> 0.435 | 0.028 -> 0.063 | 2.28 | 2.28 |
| mission_target_library | T_DECOY | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.4 | 383 -> 953 (1000.00) | 0.346 -> 0.665 | 0.050 -> 0.097 | 1.96 | 1.96 |
| mission_veille500 | CONE_D1 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 11159 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.14 | 1.14 |
| mission_veille500 | CONE_D2 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 11159 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.14 | 1.14 |
| mission_veille500 | CONE_D3 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 11159 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.14 | 1.14 |
| mission_veille500 | CONE_D4 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 11159 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 1.14 | 1.14 |
| mission_veille500 | VEILLE_KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 2.0 | 446 -> 340 (500) | 0.416 -> 0.591 | 0.060 -> 0.086 | 1.42 | 1.42 |
| TEST_MOON_KKV_ATTACK | S01 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 530 -> 530 (500.00) | 0.035 -> 0.035 | 0.005 -> 0.005 | 1.00 | 1.00 |
| TEST_MOON_KKV_ATTACK | S02 | RELIEVED -> RELIEVED | 2.695 -> 2.695 | 2.0 -> 1.4 | 3493 -> 5813 (3000.00) | 0.000 -> 0.000 | 0.000 -> 0.000 | - | - |
| TEST_MOON_VELOCITY_FRAME | SP | OK -> OK | 2.845 -> 2.695 | 1.3 -> 2.0 | 828 -> 702 (800.00) | 0.046 -> 0.064 | 0.007 -> 0.009 | 1.40 | 1.40 |
| TEST_MOON_VELOCITY_FRAME | S01 | OK -> OK | 2.845 -> 2.695 | 1.8 -> 1.4 | 15105 -> 15577 (15000.00) | 0.050 -> 0.058 | 0.007 -> 0.008 | 1.16 | 1.16 |
| TEST_MOON_VELOCITY_FRAME | S02 | OK -> OK | 2.695 -> 2.695 | 2.0 -> 1.4 | 9038 -> 11312 (8000.00) | 0.003 -> 0.005 | 0.000 -> 0.001 | 1.42 | 1.42 |
| TEST_MOON_VELOCITY_FRAME | S03 | OK -> OK | 2.845 -> 2.695 | 1.4 -> 1.4 | 4887 -> 5132 (4000.00) | 0.000 -> 0.001 | 0.000 -> 0.000 | 461.57 | 454.69 |

| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | OK -> not OK (!!) | not OK -> OK |
|---|---|---|---|---|---|---|---|
| mission_environment | 121 | NOK -> NOK | 3/0 -> 4/0 | OK -> OK | ABSORBED -> ABSORBED | !! E_KKV_SPJ.range |  |
| mission_example | 12 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_frames | 47 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_redundancy_demo | 16 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_sky_demo | 27 | NOK -> NOK | 1/1 -> 1/1 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_synthetic_mix | 41 | OK -> NOK | 0/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED | !! KV.range |  |
| mission_target_library | 107 | NOK -> NOK | 9/7 -> 11/7 | SHORT -> SHORT | ABSORBED -> ABSORBED | !! F4.energy, T_DEBRIS.revisit, T_DECOY.revisit, T_KKV.revisit, T_KKV_RETRO.revisit, T_SHIP.revisit, ship.energy |  |
| mission_veille500 | 7 | NOK -> NOK | 1/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| TEST_MOON_KKV_ATTACK | 107 | OK -> OK | 0/0 -> 0/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| TEST_MOON_VELOCITY_FRAME | 72 | OK -> NOK | 0/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED | !! SP.range |  |
