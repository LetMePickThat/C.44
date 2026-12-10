# Rule planner ablation, variant v2

Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.

| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |
|---|---|---|---|---|---|---|---|---|---|
| mission_sky_demo | SUN | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 1598 -> 1533 (1500.00) | 0.009 -> 0.016 | 0.001 -> 0.002 | 1.21 | 1.21 |
| mission_sky_demo | EARTH | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.7 | 2010 -> 895 (1500.00) | 0.131 -> 0.102 | 0.019 -> 0.015 | 0.83 | 0.83 |
| mission_sky_demo | MOON | OK -> OK | 2.695 -> 2.695 | 1.7 -> 1.7 | 3052 -> 3054 (3000.00) | 0.001 -> 0.001 | 0.000 -> 0.000 | 1.00 | 1.00 |
| mission_target_library | T_KKV | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 166 -> 173 (400.00) | 0.803 -> 0.799 | 0.117 -> 0.116 | 0.99 | 0.99 |
| mission_target_library | T_KKV_RETRO | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 370 -> 374 (640.00) | 0.560 -> 0.536 | 0.082 -> 0.078 | 0.96 | 0.96 |
| mission_target_library | T_SHIP | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 6731 -> 6405 (6400.00) | 0.025 -> 0.013 | 0.004 -> 0.002 | 0.87 | 0.87 |
| mission_target_library | T_DEBRIS | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 77 -> 78 (240.00) | 0.191 -> 0.182 | 0.028 -> 0.027 | 0.96 | 0.96 |
| mission_target_library | T_DECOY | OK -> OK | 2.695 -> 2.695 | 2.0 -> 2.0 | 383 -> 380 (800.00) | 0.346 -> 0.321 | 0.050 -> 0.047 | 0.93 | 0.93 |
| mission_veille500 | CONE_D1 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D2 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D3 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | CONE_D4 | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 8464 -> 8486 (8000) | 0.000 -> 0.000 | 0.000 -> 0.000 | 0.99 | 0.99 |
| mission_veille500 | VEILLE_KV | OK -> OK | 2.770 -> 2.695 | 1.3 -> 1.3 | 446 -> 445 (500) | 0.416 -> 0.498 | 0.060 -> 0.072 | 1.20 | 1.20 |

| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | OK -> not OK (!!) | not OK -> OK |
|---|---|---|---|---|---|---|---|
| mission_sky_demo | 62 | NOK -> NOK | 1/1 -> 2/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
| mission_target_library | 203 | NOK -> NOK | 9/7 -> 9/4 | SHORT -> OK | ABSORBED -> ABSORBED |  | F1.energy, F3.energy, search T_KKV.shed at the peak |
| mission_veille500 | 15 | NOK -> NOK | 1/0 -> 1/0 | OK -> OK | ABSORBED -> ABSORBED |  |  |
