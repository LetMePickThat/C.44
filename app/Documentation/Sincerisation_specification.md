# Sincerisation pass (SINC): every model against the exact calculation

Framed with the user on 10 December 2026 (SINC-a, accepted as proposed, with the three additions on tightening the
tolerances later); work in autonomy up to SINC-d (user, 10 December 2026: frequent saves of the results, each
pushed; docs, notes and Progress.html updated at each commit). Origin: Decision_journal 25 (user, 9 December 2026:
"one large pass after R1, to make sure everything runs as expected").

The exact calculation is the arbiter. Test values only: a gap measures the fidelity of a model, never the radar's
performance.

## 1. Models compared

| # | Model | Against | Already measured | To do |
|---|---|---|---|---|
| S1 | real-time engine (`loop/fastengine`) | the exact plan: transmit time share per face, band and class | search x1.000, calibration x1.000, confirmation 0.97-1.03 | tracking classes; tracks of a track file outside the volumes |
| S2 | fast estimate (`cost_estimate.live_allocation`) | exact, per face and per volume | recalibrated -5.4 to +0.3 % energy, -7.5 to +1.4 % S time | the 9 test missions, sky noise, lunar clutter, jammers |
| S3 | fast cost of a track (`cost_estimate.fast_track_cost`) | exact update (`tracking._track_update` via `trackfile.track_cost`) | 1.00-1.21 x exact, cold sky | warm sky, clutter, jammer; tracks outside the volumes; levels L0-L9; ranges |
| S4 | exact slice (`core/exact_slice`) | itself and the plan | - | empty track file = the plan; peak reserve (DI-4j) |
| S5 | engine statistics | Monte-Carlo of step 5.4 on the same plan | - | cumulative Pd, false-alarm rate per face, confirmation probability |
| S6 | look tables (`loop/tables`) | full model | test C1 (0.5 dB) | run again only |

## 2. Witness cases

| Case | Why |
|---|---|
| the 9 test missions | exact frozen in tests/snapshots (V6.54.0); sky, clutter, jammers, frames, target library |
| KKV test | the MVP scenario; exact at t_nav redone headless (tools/sinc/exact_workfile.py) |
| MOONTEST_VELOCITY | lunar clutter and speed: the hardest case of the fast estimate |
| 3 exact slices on KKV test (t_nav, mid, end of the engagement) | real tracks outside the volumes in a moving geometry |

Track files of the measurements: written from the Truth of KKV test at the chosen instants, with a measurement noise
at the level's accuracies, face and origin volume from the geometry; a measurement tool like the test track files,
never read by the radar as Truth, never a performance reference.

## 3. Tolerances (`radar_system.toml [tool.sinc]`, all D, MVP values)

| Quantity | Key | Value |
|---|---|---|
| energy, S time, Ku time per face (S1, S2) | `face_tol_pct` | 10 % (T6) |
| the same per volume (S2), for information | `volume_tol_pct` | 15 % |
| fast cost of one track (S3) | `track_tol_pct` | 20 % |
| sum of the fast track costs per face (S3) | `track_face_tol_pct` | 10 % |
| verdict state (fast vs exact) | - | no OK / ALERT / NOK change on a face constraint; each change listed |
| cumulative Pd, confirmation probability (S5) | `prob_tol_abs` | 0.03 absolute |
| false-alarm rate per face (S5) | `fa_tol_sigma`, `fa_tol_pct` | within 3 sigma of the draws, else 10 % |
| slice with an empty track file (S4) | `slice_identity_rtol` | 1e-9 |

**Tightening later** (user, 10 December 2026): (1) the tolerances live in the parameter file (edit, run again, no
code change); (2) the report gives the measured gap and the margin, not only in / out; (3) for each model, its
floor (what limits its precision) and the price of tightening it:

| Model | Floor | To tighten |
|---|---|---|
| engine vs plan | almost none (x1.000) | easy |
| fast estimate | its approximations (analytic positions, recalibration per face) | finer recalibration or a more exact path; slower live preview |
| fast track cost | memo grid (1 deg, 2 % range, 25 % filter state, rounded up) | finer grid: less error, more computation on a first visit |
| look tables | table resolution (C1 0.5 dB) | finer tables: memory, preparation time |
| statistics vs Monte-Carlo | number of draws (error / 2 = draws x 4) | longer runs |
| any model | the exact calculation itself (the arbiter) | impossible beyond it |

## 4. Deliverables

Scripts under `tools/sinc/` (`common.py` tolerances, step counter, atomic result files; one script per model, each
resumes where it stopped), results under `tools/sinc/results/` (committed and pushed after each step), the report
`Documentation/Sincerisation_report.md` (one table per model: measured, tolerance, state; a summary of the gaps out of
tolerance for SINC-d).

## 5. Cut

| Task | Content |
|---|---|
| SINC-b | S1 engine vs plan (tracking, tracks of a file) and S6 |
| SINC-c | S2 fast estimate, S3 track cost, S4 slice |
| SINC-c2 | S5 engine statistics vs Monte-Carlo |
| SINC-d | review of the gaps with the user, then corrections, recalibration or acceptance [D], each in the decision journal |

Out of SINC: the engine's real tracking (initiation, losses: R3; SINC-b compares only the load of the track
classes), the absolute correctness of the exact calculation, the played speed of the MVP (R5m-e).

## 6. Progress

| Step | State |
|---|---|
| SINC-a | done 10 Dec 2026 (this file, `[tool.sinc]`, journal 29) |
| SINC-b | done 10 Dec 2026: S1 (s1_engine.py: class loads over 600 s, tracks of Truth-geometry track files at 330, 430, 520 s with the plan of t_nav, A2) and S6 (C1 test of R1 h); KKV test exact at t_nav redone headless (14.5 min) |
| SINC-c | done 10 Dec 2026: S2 (9 test missions + MOONTEST_VELOCITY, exact redone 14.9 min), S3 (324 test tracks), S4 (2 missions) |
| SINC-c2 | done 10 Dec 2026: S5 (false alarms per face, Pd of the true echoes; cumulative Pd and confirmation probability wait for R3) |
| SINC-d | waiting for the user: the seven findings D1-D7 of Sincerisation_report.md (synthesis) |
