# Sincerisation report (SINC)

Generated 2026-12-10 09:03 by tools/sinc/report.py from tools/sinc/results/. Test values only: the gaps measure each model against the exact calculation (the arbiter), never the radar's performance. Tolerances: radar_system.toml [tool.sinc] (D, MVP values; Sincerisation_specification.md).

**Note (14 December 2026):** this report is the state before the SINC-d corrections (model V6.54.0). The gaps D1-D8 were corrected (D3 accepted, marked 'indicative') the same day and night (V6.55.0, then V6.55.1); the figures after them are in Sincerisation_specification.md sections 8.1-8.6 (every raw S2 variant within tolerance at V6.55.1).

## Synthesis for SINC-d (10 December 2026)

**Within tolerance**: S1 the engine against the plan (search and calibration x1.000, confirmation 0.97-1.03, the tracks
of a track file +0.03 % at 330, 430 and 520 s of TEST_MOON_KKV_ATTACK); S4 the exact slice (an empty file gives the plan back
exactly, peak reserve 8 -> 7); S5 the engine's draws (false alarms within 1.6 sigma of their mean on every face, Pd of
the true echoes 0.1417 against 0.1430); S6 the look tables (C1); S2 on mission_example and TEST_MOON_VELOCITY_FRAME (raw
-11.2 .. +1.6 %, recalibrated within 7 %).

**Out of tolerance, grouped** (the user decides each in SINC-d):

| # | Model | Finding | Where |
|---|---|---|---|
| D1 | fast estimate (raw) | under-estimates S time and energy by 10-29 % on most missions with several volumes; recalibration on an exact run brings them within 8 % | veille500 (-22..-29 % uniform), synthetic_mix, frames, environment, redundancy_demo |
| D2 | fast estimate | sky noise: S time -64 .. +16 % per face, recalibration does not hold (-86 .. +51 %) | sky_demo |
| D3 | fast estimate | a saturated mission: the estimate fills every face to the load ceiling (1.6 MW each), the exact spends what each face needs (0.73-1.67 MW) | target_library (NOK) |
| D4 | fast track cost | the self-protection jammer and the clutter are ignored: -31 .. -100 % per face, 12 tracks unreachable for the exact and reachable for the fast cost | environment |
| D5 | fast track cost | sky noise ignored (cold sky by design, DI-3e): -32 .. -44 % for tracks in the Sun / Earth / Moon volumes | sky_demo |
| D6 | track cost (exact) | short range: the exact cost is not monotonic (200 km x8.5 the cost at 300 km, mission_example S02 L6), the fast cost misses it (x0.12); at 100 km -38 % | mission_example S02 |
| D7 | exact plan (arbiter) | the tracking budget counts the false alarms of a RELIEVED volume again (S02 of TEST_MOON_KKV_ATTACK: 2.46 per revisit on top of S01's 2.41): the confirmation load of the false alarms twice; the engine draws S01's only | TEST_MOON_KKV_ATTACK |

**SINC-d analysis** (10 December 2026, autonomy; measurements tools/sinc/d_findings.py, results D1 / D45 / D6; detail
and recommendations in Sincerisation_specification.md section 7, each fix the user's call):

| # | Cause found | Recommended |
|---|---|---|
| D1 | the exact's step 5.2 eclipse coupling (rho = S slot share) is missing from the fast estimate's instant profiles: with it each volume within -0.1 .. +4 % (plain -3 .. -25 %) | eclipse rho in the instant profiles (model change); S2 with an absolute floor too (tool) |
| D2 | the same coupling (EARTH: spacing 1.9 -> 1.4, then within 0.1 %), not the sky noise | D1's fix |
| D3 | the estimate is the rule without the exact's re-planning R3c: range 94 % at the revisits asked against 80 % and revisits x1.2-2.3; DEGRADED against NOK | accept for the MVP, 'indicative' shown; S2 judges a saturated mission by its verdict |
| D4 | the self-protection jammer is the only missing term of the fast track cost (and the 12 reachability disagreements); the clutter has no effect here, E_EARTH's gap is sky noise | jammer in the fast track cost (free) |
| D5 | sky noise only (T_sys 380-520 K): without it within -5 .. +12 % | T_sys of the direction in the fast track cost (0.07 s per new direction) |
| D6 | the fast cost's filter state on a range rounded UP (not prudent); with the state at its own range +0.4 .. +7.2 % everywhere; the exact's spikes are level thresholds (a marginal level 16 x dearer than L9) | state at the track's range; serve the cheapest tenable level >= asked (decision 23 revisited) |
| D7 | budget() prices a relieved volume's false alarms over its whole extent | scale its false alarms by its own planned positions (arbiter change, N3) |

## Gaps out of tolerance (for SINC-d)

| Model | Where | Gap | Note |
|---|---|---|---|
| S2 | ../../scenarios/TEST_MOON_VELOCITY_FRAME.json | F4 S_time -11.2 % | tolerance 10 % |
| S2 | mission_environment.json | F2 energy_MW -18.1 % | tolerance 10 % |
| S2 | mission_environment.json | F2 S_time -19.8 % | tolerance 10 % |
| S2 | mission_frames.json | F2 S_time -21.5 % | tolerance 10 % |
| S2 | mission_frames.json | F1 Ku_time -10.7 % | tolerance 10 % |
| S2 | mission_redundancy_demo.json | F4 S_time -25.8 % | tolerance 10 % |
| S2 | mission_redundancy_demo.json | F1 Ku_time +20.6 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F3 energy_MW +12.3 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F4 energy_MW -36.1 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F1 S_time +16.1 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F2 S_time -12.4 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F3 S_time +16.3 % | tolerance 10 % |
| S2 | mission_sky_demo.json | F4 S_time -64.4 % | tolerance 10 % |
| S2 | mission_synthetic_mix.json | F2 energy_MW -10.2 % | tolerance 10 % |
| S2 | mission_synthetic_mix.json | F4 energy_MW -11.4 % | tolerance 10 % |
| S2 | mission_synthetic_mix.json | F2 S_time -12.4 % | tolerance 10 % |
| S2 | mission_synthetic_mix.json | F4 S_time -21.9 % | tolerance 10 % |
| S2 | mission_target_library.json | F2 energy_MW +120.6 % | tolerance 10 % |
| S2 | mission_target_library.json | F4 energy_MW +63.5 % | tolerance 10 % |
| S2 | mission_target_library.json | F2 S_time +135.6 % | tolerance 10 % |
| S2 | mission_target_library.json | F4 S_time +69.3 % | tolerance 10 % |
| S2 | mission_target_library.json | F2 Ku_time -10.8 % | tolerance 10 % |
| S2 | mission_target_library.json | F3 Ku_time -22.4 % | tolerance 10 % |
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
| S5 / exact | TEST_MOON_KKV_ATTACK, tracking budget | false alarms -50 % vs budget | relieved volume S02 counted again in the exact plan's budget |

## S1 real-time engine vs plan

Engine (radar/loop/fastengine scheduler) against the plan's rho on TEST_MOON_KKV_ATTACK over 600 s; judged per class at +/-10 % when rho >= 0.0001.

| Face | Band | Class | plan rho | engine | gap | state |
|---|---|---|---|---|---|---|
| F1 | S | calibration S | 0.00003 | 0.00003 | +0.0 % | info |
| F1 | S | search S01 | 0.00509 | 0.00509 | +0.0 % | OK |
| F1 | S | confirmation S01 | 0.00009 | 0.00009 | -2.8 % | info |
| F1 | Ku | calibration Ku | 0.00017 | 0.00017 | +0.0 % | OK |
| F2 | S | calibration S | 0.00003 | 0.00003 | +0.0 % | info |
| F2 | S | search S01 | 0.00509 | 0.00509 | -0.0 % | OK |
| F2 | S | confirmation S01 | 0.00009 | 0.00009 | -0.2 % | info |
| F2 | Ku | calibration Ku | 0.00017 | 0.00017 | +0.0 % | OK |
| F3 | S | calibration S | 0.00003 | 0.00003 | +0.0 % | info |
| F3 | S | search S01 | 0.00509 | 0.00509 | +0.0 % | OK |
| F3 | S | confirmation S01 | 0.00009 | 0.00010 | +3.3 % | info |
| F3 | Ku | calibration Ku | 0.00017 | 0.00017 | +0.0 % | OK |
| F4 | S | calibration S | 0.00003 | 0.00003 | +0.0 % | info |
| F4 | S | search S01 | 0.00509 | 0.00509 | -0.0 % | OK |
| F4 | S | confirmation S01 | 0.00009 | 0.00009 | -0.4 % | info |
| F4 | Ku | calibration Ku | 0.00017 | 0.00017 | +0.0 % | OK |

Tracks of a track file (Truth geometry at t = 330 s, 6 tracks; slice verdict OK): admitted 6, track classes in the scheduler 6.

| Face | Track class | rho | engine | gap | state |
|---|---|---|---|---|---|
| F1 | track OBJ-1 L4 | 2.24e-07 | 2.24e-07 | -0.4 % | info |
| F1 | track OBJ-1/KKV#0 L6 | 1.73e-04 | 1.73e-04 | +0.0 % | OK |
| F1 | track OBJ-1/KKV#1 L6 | 1.73e-04 | 1.73e-04 | +0.0 % | OK |
| F1 | track OBJ-1/KKV#2 L6 | 1.74e-04 | 1.74e-04 | +0.0 % | OK |
| F1 | track OBJ-1/KKV#3 L6 | 1.73e-04 | 1.73e-04 | +0.0 % | OK |
| F1 | track OBJ-1/KKV#4 L6 | 1.74e-04 | 1.74e-04 | +0.0 % | OK |

Tracks of a track file (Truth geometry at t = 430 s, 6 tracks; slice verdict OK): admitted 6, track classes in the scheduler 6.

| Face | Track class | rho | engine | gap | state |
|---|---|---|---|---|---|
| F1 | track OBJ-1 L4 | 1.12e-07 | 1.12e-07 | -0.4 % | info |
| F1 | track OBJ-1/KKV#0 L6 | 1.13e-05 | 1.13e-05 | +0.0 % | info |
| F1 | track OBJ-1/KKV#1 L6 | 1.13e-05 | 1.13e-05 | +0.0 % | info |
| F1 | track OBJ-1/KKV#2 L6 | 1.13e-05 | 1.13e-05 | +0.0 % | info |
| F1 | track OBJ-1/KKV#3 L6 | 1.13e-05 | 1.13e-05 | +0.0 % | info |
| F1 | track OBJ-1/KKV#4 L6 | 1.15e-05 | 1.15e-05 | +0.0 % | info |

Tracks of a track file (Truth geometry at t = 520 s, 6 tracks; slice verdict OK): admitted 6, track classes in the scheduler 6.

| Face | Track class | rho | engine | gap | state |
|---|---|---|---|---|---|
| F1 | track OBJ-1 L4 | 5.17e-08 | 5.15e-08 | -0.4 % | info |
| F1 | track OBJ-1/KKV#0 L7 | 1.93e-08 | 1.93e-08 | -0.1 % | info |
| F1 | track OBJ-1/KKV#1 L7 | 1.97e-08 | 1.97e-08 | -0.1 % | info |
| F1 | track OBJ-1/KKV#2 L7 | 2.02e-08 | 2.02e-08 | -0.1 % | info |
| F1 | track OBJ-1/KKV#3 L7 | 1.95e-08 | 1.95e-08 | -0.1 % | info |
| F1 | track OBJ-1/KKV#4 L7 | 2.07e-08 | 2.07e-08 | +0.1 % | info |

## S2 fast estimate vs exact (test missions, per face)

Variant B raw (no calibration: a mission never computed exactly) judged at +/-10 %; variant C recalibrated on the same exact run, for information. Gap = estimate / exact - 1; n/a: the exact is below the floor (1 kW, 1e-5 of time).

| Mission | B energy | B S time | B Ku time | B state | C energy | C S time | C Ku time | worst margin (B) |
|---|---|---|---|---|---|---|---|---|
| ../../scenarios/TEST_MOON_VELOCITY_FRAME.json | -8.5 .. -0.3 % | -11.2 .. +1.6 % | -6.7 .. +1.5 % | OUT | -5.4 .. +0.3 % | -7.0 .. +2.0 % | -6.7 .. +1.5 % | -1.2 pts |
| mission_environment.json | -18.1 .. +3.3 % | -19.8 .. +4.3 % | -4.8 .. +1.8 % | OUT | -2.0 .. +7.8 % | -3.5 .. +8.8 % | -4.8 .. +1.8 % | -9.8 pts |
| mission_example.csv | -0.1 .. -0.0 % | -1.7 .. +0.3 % | -0.1 .. -0.0 % | OK | -0.1 .. +0.1 % | -1.1 .. +1.1 % | -0.1 .. -0.0 % | +8.3 pts |
| mission_example.json | -0.9 .. +0.2 % | -6.4 .. +1.4 % | -0.2 .. -0.2 % | OK | -0.4 .. +0.6 % | -2.6 .. +3.4 % | -0.2 .. -0.2 % | +3.6 pts |
| mission_frames.json | -7.7 .. +0.3 % | -21.5 .. +5.3 % | -10.7 .. -4.1 % | OUT | -11.2 .. +11.2 % | -32.4 .. +45.3 % | -10.7 .. -4.1 % | -11.5 pts |
| mission_redundancy_demo.json | -2.4 .. +2.0 % | -25.8 .. +4.2 % | -0.2 .. +20.6 % | OUT | -1.0 .. +1.4 % | -11.4 .. +1.2 % | -0.2 .. +20.6 % | -15.8 pts |
| mission_sky_demo.json | -36.1 .. +12.3 % | -64.4 .. +16.3 % | -6.5 .. -0.0 % | OUT | -47.9 .. +39.8 % | -85.9 .. +51.3 % | -6.5 .. -0.0 % | -54.4 pts |
| mission_synthetic_mix.json | -11.4 .. -0.1 % | -21.9 .. -4.0 % | -2.9 .. -0.1 % | OUT | -2.2 .. +6.0 % | -2.6 .. +11.8 % | -2.9 .. -0.1 % | -11.9 pts |
| mission_target_library.json | -4.0 .. +120.6 % | -3.7 .. +135.6 % | -22.4 .. -7.4 % | OUT | -4.0 .. +120.6 % | -4.2 .. +135.2 % | -22.4 .. -7.4 % | -125.6 pts |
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

## S4 exact slice consistency

| Mission | empty file = plan | differences | peak reserve (DI-4j) |
|---|---|---|---|
| mission_example.json | OK | 0 | n/a |
| mission_synthetic_mix.json | OK | 0 | KV: [8.0] -> [7.0] OK |

## S5 engine statistics vs Monte-Carlo

TEST_MOON_KKV_ATTACK over 600 s, seed 1. False alarms per face: the engine's count against the mean of its own draws (the plan's false alarms per pointing x looks) and against the tracking budget's false_alarms_per_rr_face / revisit.

| Face | count | mean of the draws | sigma | budget mean | draws vs budget | state |
|---|---|---|---|---|---|---|
| F1 | 700 | 723.5 | -0.87 | 1461.2 | -50.5 % | OK |
| F2 | 764 | 723.5 | +1.51 | 1461.2 | -50.5 % | OK |
| F3 | 762 | 723.5 | +1.43 | 1461.2 | -50.5 % | OK |
| F4 | 708 | 723.5 | -0.58 | 1461.2 | -50.5 % | OK |

True echoes: 11703, detected 1658 (fraction 0.1417), mean Pd of their SNR 0.1430, difference -0.0014 (standard error 0.0032), OK. Eclipsed echoes count as not detected in the fraction (a small bias down).

Not compared yet: cumulative Pd and confirmation probability (the engine's confirmation and tracking chain comes with R3).

Draws vs budget -50 %: on TEST_MOON_KKV_ATTACK S02 is RELIEVED (its positions scanned by S01) and the tracking budget of the exact plan still counts its false alarms (S01 2.41 + S02 2.46 per revisit of 2 s per face), the engine draws those of S01 only (2.41 / 2 s x 600 s = 723 = the mean of its draws): the exact plan counts the false alarms of a relieved volume twice (confirmation load of the false alarms overestimated in the arbiter).

## S6 look tables vs full model

tests/test_loop.py::test_look_tables_snr_within_tolerance (C1: the SNR of the look tables against the full model montecarlo.bin_model within tool.loop.snr_table_tol_db = 0.5 dB) passed on 9 December 2026 in R1 h (tests/test_loop.py, 18 passed, model V6.54.0); not run again in SINC (no code change of the tables since). State: OK.

