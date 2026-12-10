# Rule planner ablation, variant v4

Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.

| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |
|---|---|---|---|---|---|---|---|---|---|
| mission_sky_demo | SUN | OK -> OK | 2.845 -> 2.695 | 1.5 -> 1.4 | 1598 -> 1534 (1500.00) | 0.009 -> 0.016 | 0.001 -> 0.002 | 1.20 | 1.20 |
| mission_sky_demo | EARTH | OK -> OK | 2.695 -> 2.695 | 1.4 -> 1.4 | 2010 -> 2013 (1500.00) | 0.131 -> 0.127 | 0.019 -> 0.019 | 0.98 | 0.98 |
| mission_sky_demo | MOON | OK -> OK | 2.695 -> 2.695 | 1.7 -> 1.7 | 3052 -> 3054 (3000.00) | 0.001 -> 0.001 | 0.000 -> 0.000 | 1.00 | 1.00 |

| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | OK -> not OK (!!) | not OK -> OK |
|---|---|---|---|---|---|---|---|
| mission_sky_demo | 62 | NOK -> NOK | 1/1 -> 1/1 | OK -> OK | ABSORBED -> ABSORBED |  |  |
