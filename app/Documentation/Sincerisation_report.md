# Sincerisation report (SINC)

Generated 2026-12-10 00:22 by tools/sinc/report.py from tools/sinc/results/. Test values only: the gaps measure each model against the exact calculation (the arbiter), never the radar's performance. Tolerances: radar_system.toml [tool.sinc] (D, MVP values; Sincerisation_specification.md).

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
| S3 | mission_environment.json F2 | sum of track costs -65.9 % | tolerance 10 % |
| S3 | mission_environment.json F3 | sum of track costs -99.9 % | tolerance 10 % |
| S3 | mission_environment.json F4 | sum of track costs -31.1 % | tolerance 10 % |
| S3 | mission_sky_demo.json F2 | sum of track costs -20.6 % | tolerance 10 % |
| S3 | reachability | 12 tracks reachable by one model only | no Ku look holds the track at its level (range, jammer, clut |
| S3 | per track | 67 of 324 tracks beyond +/-20 % | see the table |

## S2 fast estimate vs exact (test missions, per face)

Variant B raw (no calibration: a mission never computed exactly) judged at +/-10 %; variant C recalibrated on the same exact run, for information. Gap = estimate / exact - 1; n/a: the exact is below the floor (1 kW, 1e-5 of time).

| Mission | B energy | B S time | B Ku time | B state | C energy | C S time | C Ku time | worst margin (B) |
|---|---|---|---|---|---|---|---|---|
| mission_example.csv | -0.1 .. -0.0 % | -1.7 .. +0.3 % | -0.1 .. -0.0 % | OK | -0.1 .. +0.1 % | -1.1 .. +1.1 % | -0.1 .. -0.0 % | +8.3 pts |
| mission_example.json | -0.9 .. +0.2 % | -6.4 .. +1.4 % | -0.2 .. -0.2 % | OK | -0.4 .. +0.6 % | -2.6 .. +3.4 % | -0.2 .. -0.2 % | +3.6 pts |
| mission_veille500.json | -26.8 .. -21.7 % | -28.9 .. -23.4 % | -4.7 .. -4.7 % | OUT | -0.4 .. +6.4 % | -0.4 .. +7.0 % | -4.7 .. -4.7 % | -18.9 pts |

## S3 fast cost of a track vs exact

324 test tracks (0 errors). Per track judged at +/-20 %; per mission and face the sum of the costs at +/-10 %. The fast cost is under a cold sky by design (DI-3e).

| Mission | Where | Level | n | both reachable | reach disagree | gap min .. max | median | OUT |
|---|---|---|---|---|---|---|---|---|
| mission_environment.json | inside | L0 | 9 | 8 | 1 | -100.0 .. +12.8 % | -21.5 % | 5 |
| mission_environment.json | inside | L6 | 9 | 8 | 1 | -100.0 .. +15.8 % | +5.3 % | 4 |
| mission_environment.json | inside | L9 | 9 | 8 | 1 | -100.0 .. +9.2 % | -24.3 % | 5 |
| mission_environment.json | outside | L0 | 27 | 24 | 3 | -100.0 .. +12.8 % | +4.0 % | 6 |
| mission_environment.json | outside | L6 | 27 | 24 | 3 | -100.0 .. +9.4 % | +4.0 % | 6 |
| mission_environment.json | outside | L9 | 27 | 24 | 3 | -100.0 .. +9.2 % | +4.0 % | 6 |
| mission_example.json | inside | L0 | 9 | 9 | 0 | -38.2 .. +7.9 % | +3.9 % | 1 |
| mission_example.json | inside | L6 | 9 | 9 | 0 | -38.2 .. +8.3 % | +3.9 % | 1 |
| mission_example.json | inside | L9 | 9 | 9 | 0 | +0.5 .. +8.3 % | +7.3 % | 0 |
| mission_example.json | outside | L0 | 27 | 27 | 0 | -39.8 .. +8.4 % | +4.3 % | 3 |
| mission_example.json | outside | L6 | 27 | 27 | 0 | -39.8 .. +8.4 % | +4.3 % | 3 |
| mission_example.json | outside | L9 | 27 | 27 | 0 | +0.5 .. +8.3 % | +6.1 % | 0 |
| mission_sky_demo.json | inside | L0 | 9 | 9 | 0 | -44.3 .. +6.7 % | -37.4 % | 6 |
| mission_sky_demo.json | inside | L6 | 9 | 9 | 0 | -42.8 .. +6.6 % | -38.1 % | 6 |
| mission_sky_demo.json | inside | L9 | 9 | 9 | 0 | -42.8 .. +8.6 % | -32.2 % | 6 |
| mission_sky_demo.json | outside | L0 | 27 | 27 | 0 | -40.3 .. +10.2 % | +5.3 % | 3 |
| mission_sky_demo.json | outside | L6 | 27 | 27 | 0 | -40.3 .. +9.3 % | +5.3 % | 3 |
| mission_sky_demo.json | outside | L9 | 27 | 27 | 0 | -34.0 .. +9.2 % | +6.6 % | 3 |

| Mission | Face | sum fast / sum exact | state |
|---|---|---|---|
| mission_environment.json | F1 | +8.5 % | OK |
| mission_environment.json | F2 | -65.9 % | OUT |
| mission_environment.json | F3 | -99.9 % | OUT |
| mission_environment.json | F4 | -31.1 % | OUT |
| mission_example.json | F1 | +6.5 % | OK |
| mission_example.json | F2 | +6.9 % | OK |
| mission_example.json | F3 | +6.5 % | OK |
| mission_example.json | F4 | +6.9 % | OK |
| mission_sky_demo.json | F1 | +7.6 % | OK |
| mission_sky_demo.json | F2 | -20.6 % | OUT |
| mission_sky_demo.json | F3 | -3.3 % | OK |
| mission_sky_demo.json | F4 | -3.3 % | OK |

Worst tracks out of tolerance:

| Track | face | theta | exact why | gap |
|---|---|---|---|---|
| mission_environment.json|E_KKV_SPJ|az+25|r0.2|L0 | F2 | 25 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+25|r0.2|L6 | F2 | 25 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+90|r0.2|L0 | F3 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+90|r0.2|L6 | F3 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+180|r0.2|L0 | F4 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+180|r0.2|L6 | F4 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+0|r0.2|L0 | F2 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+0|r0.2|L6 | F2 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+90|r0.6|L0 | F3 | 10 deg |  | -100.0 % |
| mission_environment.json|E_KKV_SPJ|az+90|r0.6|L6 | F3 | 10 deg |  | -100.0 % |

