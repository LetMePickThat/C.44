# Sincerisation report (SINC)

Generated 2026-12-10 00:17 by tools/sinc/report.py from tools/sinc/results/. Test values only: the gaps measure each model against the exact calculation (the arbiter), never the radar's performance. Tolerances: radar_system.toml [tool.sinc] (D, MVP values; Sincerisation_specification.md).

## Gaps out of tolerance (for SINC-d)

| Model | Where | Gap | Note |
|---|---|---|---|
| S2 | mission_veille500.json | F1 energy_MW -21.7 % | tolerance 10 % |
| S2 | mission_veille500.json | F2 energy_MW -24.2 % | tolerance 10 % |
| S2 | mission_veille500.json | F3 energy_MW -24.2 % | tolerance 10 % |
| S2 | mission_veille500.json | F4 energy_MW -26.8 % | tolerance 10 % |
| S2 | mission_veille500.json | F1 S_time -23.4 % | tolerance 10 % |
| S2 | mission_veille500.json | F2 S_time -26.2 % | tolerance 10 % |
| S2 | mission_veille500.json | F3 S_time -26.2 % | tolerance 10 % |
| S2 | mission_veille500.json | F4 S_time -28.9 % | tolerance 10 % |

## S2 fast estimate vs exact (test missions, per face)

Variant B raw (no calibration: a mission never computed exactly) judged at +/-10 %; variant C recalibrated on the same exact run, for information. Gap = estimate / exact - 1; n/a: the exact is below the floor (1 kW, 1e-5 of time).

| Mission | B energy | B S time | B Ku time | B state | C energy | C S time | C Ku time | worst margin (B) |
|---|---|---|---|---|---|---|---|---|
| mission_example.csv | -0.1 .. -0.0 % | -1.7 .. +0.3 % | -0.1 .. -0.0 % | OK | -0.1 .. +0.1 % | -1.1 .. +1.1 % | -0.1 .. -0.0 % | +8.3 pts |
| mission_example.json | -0.9 .. +0.2 % | -6.4 .. +1.4 % | -0.2 .. -0.2 % | OK | -0.4 .. +0.6 % | -2.6 .. +3.4 % | -0.2 .. -0.2 % | +3.6 pts |
| mission_veille500.json | -26.8 .. -21.7 % | -28.9 .. -23.4 % | -4.7 .. -4.7 % | OUT | -0.4 .. +6.4 % | -0.4 .. +7.0 % | -4.7 .. -4.7 % | -18.9 pts |

## S3 fast cost of a track vs exact

30 test tracks (0 errors). Per track judged at +/-20 %; per mission and face the sum of the costs at +/-10 %. The fast cost is under a cold sky by design (DI-3e).

| Mission | Where | Level | n | both reachable | reach disagree | gap min .. max | median | OUT |
|---|---|---|---|---|---|---|---|---|
| mission_example.json | inside | L0 | 3 | 3 | 0 | +3.9 .. +7.8 % | +5.6 % | 0 |
| mission_example.json | inside | L6 | 3 | 3 | 0 | +3.9 .. +8.3 % | +7.8 % | 0 |
| mission_example.json | inside | L9 | 3 | 3 | 0 | +3.9 .. +8.3 % | +7.7 % | 0 |
| mission_example.json | outside | L0 | 7 | 7 | 0 | +3.9 .. +8.3 % | +5.6 % | 0 |
| mission_example.json | outside | L6 | 7 | 7 | 0 | +3.9 .. +8.3 % | +7.8 % | 0 |
| mission_example.json | outside | L9 | 7 | 7 | 0 | +3.9 .. +8.3 % | +7.7 % | 0 |

| Mission | Face | sum fast / sum exact | state |
|---|---|---|---|
| mission_example.json | F1 | +6.3 % | OK |
| mission_example.json | F2 | +6.9 % | OK |
| mission_example.json | F3 | +3.9 % | OK |

