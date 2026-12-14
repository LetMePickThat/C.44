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
| S1 | real-time engine (`radar/loop/fastengine`) | the exact plan: transmit time share per face, band and class | search x1.000, calibration x1.000, confirmation 0.97-1.03 | tracking classes; tracks of a track file outside the volumes |
| S2 | fast estimate (`cost_estimate.live_allocation`) | exact, per face and per volume | recalibrated -5.4 to +0.3 % energy, -7.5 to +1.4 % S time | the 9 test missions, sky noise, lunar clutter, jammers |
| S3 | fast cost of a track (`cost_estimate.fast_track_cost`) | exact update (`tracking._track_update` via `trackfile.track_cost`) | 1.00-1.21 x exact, cold sky | warm sky, clutter, jammer; tracks outside the volumes; levels L0-L9; ranges |
| S4 | exact slice (`radar/track/exact_slice`) | itself and the plan | - | empty track file = the plan; peak reserve (DI-4j) |
| S5 | engine statistics | Monte-Carlo of step 5.4 on the same plan | - | cumulative Pd, false-alarm rate per face, confirmation probability |
| S6 | look tables (`radar/loop/tables`) | full model | test C1 (0.5 dB) | run again only |

## 2. Witness cases

| Case | Why |
|---|---|
| the 9 test missions | exact frozen in tests/snapshots (V6.54.0); sky, clutter, jammers, frames, target library |
| TEST_MOON_RV_ATTACK | the MVP scenario; exact at t_nav redone headless (tools/sinc/exact_workfile.py) |
| TEST_MOON_VELOCITY_FRAME | lunar clutter and speed: the hardest case of the fast estimate |
| 3 exact slices on TEST_MOON_RV_ATTACK (t_nav, mid, end of the engagement) | real tracks outside the volumes in a moving geometry |

Track files of the measurements: written from the Truth of TEST_MOON_RV_ATTACK at the chosen instants, with a measurement noise
at the level's accuracies, face and origin volume from the geometry; a measurement tool like the test track files,
never read by the radar as Truth, never a performance reference.

## 3. Tolerances (`radar_system.toml [tool.sinc]`, all D, MVP values)

| Quantity | Key | Value |
|---|---|---|
| energy, S time, Ku time per face (S1, S2) | `face_tol_pct` | 10 % (T6) |
| absolute floor of S2 (added at SINC-d C3): a face out only when beyond `face_tol_pct` AND beyond this share of the face resource | `face_abs_floor` | 0.01 |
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
| fast track cost | memo grid (1 deg, 2 % range, 25 % filter state, rounded up; since SINC-d, 8.2: 0.5 deg and 1 % range rounded up, 1 % filter state rounded DOWN, T_sys 0.1 dB up per 1 deg direction cell, `radar_system.toml [tool.display.track_cost]`) | finer grid: less error, more computation on a first visit |
| look tables | table resolution (C1 0.5 dB) | finer tables: memory, preparation time |
| statistics vs Monte-Carlo | number of draws (error / 2 = draws x 4) | longer runs |
| any model | the exact calculation itself (the arbiter) | impossible beyond it |

## 4. Deliverables

Scripts under `tools/sinc/` (`common.py` tolerances, step counter, atomic result files; the measurement scripts, each
resuming where it stopped: `s1_engine.py` S1 and S5, `s2_fast_estimate.py` S2, `s3_track_cost.py` S3, `s4_slice.py`
S4; S6 recorded from the test `tests/test_loop.py::test_look_tables_snr_within_tolerance` (C1), no script;
`exact_workfile.py` the exact of a work file at its t_nav, `d_findings.py` the SINC-d measurements), results under
`tools/sinc/results/` (committed and pushed after each step), the report `Documentation/fidelity/Sincerisation_report.md`
written by `report.py` (one table per model: measured, tolerance, state; a summary of the gaps out of tolerance for
SINC-d).

Status (14 December 2026): `report.py` still writes `Documentation/Sincerisation_report.md` (the folder before the
documentation was sorted into theme folders), and `s1_engine.py` takes its plan from `sim.radar_run.prepare`, which no
longer plays the exact kept at t_nav (no plan of base: the mission plans, else RULES LIGHT online from t = 0): both to
adapt before either is run again.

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
| SINC-b | done 10 Dec 2026: S1 (s1_engine.py: class loads over 600 s, tracks of Truth-geometry track files at 330, 430, 520 s with the plan of t_nav, A2) and S6 (C1 test of R1 h); TEST_MOON_RV_ATTACK exact at t_nav redone headless (14.5 min) |
| SINC-c | done 10 Dec 2026: S2 (9 test missions + TEST_MOON_VELOCITY_FRAME, exact redone 14.9 min), S3 (324 test tracks), S4 (2 missions) |
| SINC-c2 | done 10 Dec 2026: S5 (false alarms per face, Pd of the true echoes; cumulative Pd and confirmation probability wait for R3) |
| SINC-d | findings D1-D8 (section 7), corrections coded and refrozen V6.55.0 then V6.55.1 (section 8; every raw S2 variant within tolerance, 8.6); **CLOSED by the user, 14 December 2026** |

## 7. SINC-d: findings D1-D7 (autonomous analysis, recommendations for the user)

Each finding: cause found, recommendation, what was done. A model change (MODEL_VERSION, N3) is only proposed: the
user decides it and the N3 runs with his OK. Resume at the first row not done.

| # | State | Cause | Recommendation | Done |
|---|---|---|---|---|
| D1 | analysed | the exact run's second pass (step 5.2, `optimizer._couplings`) re-plans every volume with the eclipse of the common S slots (`_eclipse_rho` = the S slot share, 0.2-6 % on the test missions): an echo lost whole in a slot asks more energy per look, most for few looks (an RV at 25 km/s, RR 20 s: +33 %), and may change the lattice spacing. The fast estimate's instant profile (`cost_profile.compute_instant`) is the plan without couplings (`instant_key` drops the `_` keys). Measured per volume (d_findings.py d1): plain -3 .. -25 %, with the exact's coupling keys -0.1 .. +4 % on veille500, synthetic_mix, frames, environment (one outlier HORIZON F1 +17 %: relief). redundancy_demo: rho 0.2 %, no effect; its gaps are on loads of 0.02-0.06 % of the face time (relative tolerance meaningless there) | (1) **model change, user's call**: the fast estimate prices its instant profiles with an eclipse rho (the estimate's own S slot share, max over the faces of the S time, rounded UP on a step, e.g. 1 %, 1-2 passes; the last exact run's rho when known), `_eclipse_rho` in the instant key; cost: one profile per volume and rho step (3-5 s, background); MODEL_VERSION, N3; expected: raw S2 within ~4 % on these missions. (2) tool, no model change: S2 judged with an absolute floor too (out only when beyond face_tol_pct AND beyond e.g. 1 % of the face resource: new [tool.sinc] key, D) | measured; nothing coded |
| D2 | analysed | same cause as D1: sky_demo's gap is the EARTH volume (exact / estimate 1.32, 1.32, 1.12, 2.61 per face; SUN and MOON within 1-6 %): with the exact's rho 1.9 % the plan goes from spacing 1.9 to 1.4 HPBW and gives the exact per face within 0.1 % (4.664 / 1.680 MJ against 4.657 / 1.678). Not the sky noise itself. The recalibration does not hold because the recalibrated profile keeps spacing 1.9 (another split between faces) | D1 (1) fixes it; re-measure S2 on sky_demo after | measured; nothing coded |
| D3 | analysed | target_library is saturated (exact verdict NOK: every range NOK, 'ship power served' 0.18-0.34, re-planned at 80 % of the range with revisits x1.2-2.3). The estimate is the allocation rule without the exact's pass R3c (re-planning at rho x R): it assumes cost ~ R^4, cuts every volume to the same level (0.78 = 94 % of the range, revisits as asked) and spreads the overload over the face overlaps (every face at the 1.6 MW ceiling), status DEGRADED. The per-face energies are not comparable (different degraded plans); the real difference is the verdict, DEGRADED instead of NOK, and the severity (94 % vs 80 % of range, revisits) | for the MVP accept [D]: a DEGRADED / NOT_TENABLE live estimate says 'indicative: run the exact calculation' (GUI text, no model change); S2 judges a saturated mission by its verdict and binding faces, not by face energy (tool). Later (refinement): the estimate re-prices a cut volume on its instant profile at rho x R (as R3c), at a profile per rho step | measured; nothing coded |
| D4 | analysed | d_findings.py d45 (the 79 S3 tracks out of tolerance or reachable by one model only, the exact cost with each environment term dropped in turn): on E_RV_SPJ the self-protection jammer is the ONLY term (without it the fast cost is within -6 .. +8 %, the rest is D6); it also makes the 12 reachability disagreements (the jammer's burn-through fails at 1.0 x range: unreachable for the exact). On E_EARTH the gap (-20 .. -53 %) is the sky noise of the Earth (T_sys 522 K), NOT the clutter: dropping the clutter changes nothing on these tracks. The spectrum exclusions change nothing here | **model change, user's call** (revises DI-3e / DI-4f [D] 'cold sky, no clutter nor jammer'): fast_track_cost takes the origin volume's jammer (env.spj_density_w_hz of the virtual volume, the exclusions, the deception verification rate): free in time (constant per volume, in the memo key). Clutter kept out (no effect measured; to re-measure on a clutter-limited case, e.g. lunar clutter of TEST_MOON_VELOCITY_FRAME) | measured; nothing coded |
| D5 | analysed | same decomposition: on sky_demo EARTH / MOON (T_sys 380-420 K) and environment E_EARTH, the sky noise is the only term: without it the fast cost is within -5 .. +12 % (-32 .. -53 % with it) | **model change, user's call**, with D4: fast_track_cost takes the T_sys of the track's direction as the exact (optimizer.sector_sky on the track's virtual volume: 0.07 s per new direction, 0.5 s the first) rounded UP on a step (e.g. 0.25 dB) in the memo key; cost: one look per T_sys step | measured; nothing coded |
| D6 | analysed | d_findings.py d6 (S02 of mission_example, RV, 100-500 km by 25-50 km, L0 / L6 / L9): (a) the fast cost's filter state is shared on a range rounded UP by 1.25 (TRACK_STATE_RANGE_STEP): NOT prudent, a longer range means smaller angular errors and an easier level (L0 asked: served L7 below 175 km, L6 200-350 km, L5 from 400 km); fast -89 .. +847 % near those thresholds; with the state at the track's own range the fast cost is within +0.4 .. +7.2 % at every range and level. (b) the exact's 'non-monotonic' cost is the level threshold: where a level just becomes tenable its steady state is marginal and dear (200 km: L6 served at 9.2e-5, 16 x the L9 cost 5.6e-6 at the same place; 400 km: L5 at 1.3e-3) | (a) **model change, user's call**: the filter state at the track's own range (TRACK_STATE_RANGE_STEP -> no sharing), or rounded DOWN; the memo keeps the look; cost to measure (a TrackState per new range). (b) **decision 23 to revisit (user)**: an infeasible or marginal level served at the CHEAPEST tenable level at or above it (not the first one), which removes the spikes in both models; affects the exact slice (N3) | measured; nothing coded |
| D7 | analysed | tracking.budget (radar/track/tracking.py, the loop over res["sectors"]) budgets a RELIEVED volume over its whole extent (user, 11 November 2026: "the relief takes the search, not the targets", right for the true targets) and sector_budget counts its false alarms from those positions (fa_g = positions x cells x Pfa): on TEST_MOON_RV_ATTACK S02 (relieved in full by S01, 0 own position) 2.46 false alarms per revisit and face on top of S01's 2.41, which already come from the positions S01 scans over S02. A false alarm is born of a look actually made: the relieving volume's | **model change of the arbiter, user's call (N3)**: in budget(), per face k, a false-alarm scale = the volume's own planned positions / the positions of its whole extent (0 for RELIEVED, 1 when not relieved), passed to sector_budget, which scales fa_g by it; the true detections (new_targets_per_rr), the tracks and the AT brackets stay over the whole extent. Expected on TEST_MOON_RV_ATTACK: the confirmation load of the false alarms halved, S5 'draws vs budget' -50 % -> ~0 %. Check the live estimate's confirmation of a relieved volume the same way | measured; nothing coded |

Scratch measurements of SINC-d: tools/sinc/d_findings.py (one sub-command per finding), results in
tools/sinc/results/D*.json.

## 8. SINC-d corrections (user, 10 December 2026: "apply every recommendation, D1 to D7, with frequent saves")

Model V6.54.0 -> V6.55.0. Each step committed and pushed; resume at the first step not done. The N3 (full battery)
and the refreeze only with the user's OK.

| Step | Content | State |
|---|---|---|
| C7 | tracking.budget: a relieved volume's false alarms scaled by its own planned positions per face | coded: tracking.fa_scale (budget, from the mission's _relief), the fast estimate's confirmation of a volume relieved in part scaled by its own share |
| C456 | fast_track_cost: jammer (SPJ density, exclusions, deception), T_sys of the direction (rounded up 0.25 dB), filter state at the track's own range | coded: jammer, T_sys (memo per 1 deg direction), filter state on a range rounded DOWN by 1.02 (own range: +1.3 .. +13.3 %, step 1.05: +28.7 %; measured D6_after) |
| C6b | decision 23 revisited: a track served at the cheapest tenable level at or above its level (exact track_cost and fast cost) | coded: trackfile._cost_at_level, every tenable level at or above tried, the cheapest kept; S02 exact now monotonic (200 km 1.98e-6, was 9.17e-5) |
| C12 | fast estimate: eclipse rho in the instant profiles (rho step 1 %, the last exact run's rho when known, else the estimate's own S slot share) | coded: cost_profile.eclipse_q ([tool.cost_profile] eclipse_rho_step 0.01, D), _eclipse_rho in the instant key, _live_allocation second pass at its own S slot share, calibration.measure / record / view_calibration with the exact's scheduler.slots.S (cost_estimate.ECLIPSE_KEY) |
| C3 | live views: a DEGRADED / NOT_TENABLE fast estimate marked 'indicative: run the exact calculation'; S2 judges a saturated mission by its verdict; S2 absolute floor [tool.sinc] | coded: scene_view load status '... - indicative' and its tooltip; S2 compare() with face_abs_floor 0.01 (D) and judge_verdict for a saturated mission |
| CV | MODEL_VERSION 6.55.0, change log, parameter file entries, journal, re-measure S2 / S3 / S5 with the d_findings tools, then propose the N3 | done except the N3, the refreeze and the TEST_MOON_RV_ATTACK exact redone (the user's OK); all three done the same night (8.3, 8.4) |

### 8.1 Measured after the corrections (10 December 2026, against the V6.54.0 exact snapshots)

| Model | Before | After |
|---|---|---|
| S3 fast track cost (324 tracks, S3_after) | 67 out of +/-20 %, 12 reachability disagreements, -100 .. +16 % | 0 out, 0 disagreement, -12 .. +16 %; sums per face +8 .. +14 % (prudent, above the 10 % sum tolerance) |
| D6 S02 100-500 km (D6_after) | exact spikes (200 km 9.2e-5), fast -89 .. +847 % | exact monotonic, fast +1 .. +13 % |
| S2 raw, veille500 | -29 .. -22 % | -4.3 .. +4.0 % |
| S2 raw, sky_demo | -64 .. +16 % | -10.7 .. +14.7 % (energy -4.0 .. +2.7 %) |
| S2 raw, synthetic_mix | -22 .. -0.1 % | -11.8 .. +5.7 % |
| S2 recalibrated, environment | -3.5 .. +8.8 % | -2.2 .. +3.4 % |
| S2 raw, environment | -19.8 .. +4.3 % | -32.7 .. +1.5 % (F1, E_EARTH: D8) |
| S2 recalibrated, sky_demo / frames | -86 .. +51 % / -32 .. +45 % | -41 .. +15 % / -26 .. +42 % (S time; D8 suspected) |

**New finding D8 (for the user)**: the exact optimiser ranks a volume's lattice spacings first on its share of
positions short of range rounded to 1 % (short_tol), then on cost. A volume structurally short of range (E_EARTH of
mission_environment: 12-18 % short, the ground) picks its spacing on the noise of that share: at 2.8 GHz with an eclipse
of 0.05 it keeps 1.8 HPBW (45 MJ per revisit), at 2.84 GHz 1.4 HPBW (66 MJ). A tiny change (frequency, eclipse) moves
the plan by 30 %, in the exact and in the fast estimate's instant profiles alike. Options: rank on a coarser band of
the short share (e.g. 5 %), or on the cost among plans within the tolerance; a change of the arbiter (N3).
The redone exact of TEST_MOON_RV_ATTACK (S5, D7 effect), the N3 and the refreeze wait for the user.

### 8.2 Open points corrected (user, 10 December 2026 night)

| Point | Correction | Measured |
|---|---|---|
| D8 spacing ranked on a noisy short-of-range share | optimizer `short_rank`: when the least short plan of a volume is above short_tol, plans within `short_rank_band` (0.05, radar_system.toml) of it rank equal, the cost choosing | to measure in the N3 and the S2 after refreeze |
| Fast track cost face sums +8 .. +14 % | grid finer: scan angle 0.5 deg, range 1.01, filter state 1.01 (down), T_sys 0.1 dB | S3_after2: 324 tracks +0.4 .. +8.4 %, face sums +3 .. +6 %, 0 out, 0 disagreement |

Next: TEST_MOON_RV_ATTACK exact redone (S5, D7 effect), then the N3; refreeze only with the user's OK.

### 8.3 Fidelity of the models, before / after SINC-d (10 December 2026 night)

Against the V6.54.0 exact snapshots (S2 before D8: the S2 after D8 comes after the refreeze). Test values only.

| Model | Tolerance | Before SINC-d | After SINC-d | State |
|---|---|---|---|---|
| S1 engine vs plan (TEST_MOON_RV_ATTACK) | +/-10 % | search / calibration x1.000, tracks +0.03 % | unchanged (not touched) | OK |
| S2 raw, veille500 | +/-10 % | -29 .. -22 % | -4.3 .. +4.0 % | OK |
| S2 raw, sky_demo | +/-10 % | -64 .. +16 % | -10.7 .. +14.7 % (energy -4 .. +3 %) | OK (floor) |
| S2 raw, synthetic_mix | +/-10 % | -22 .. -0.1 % | -11.8 .. +5.7 % | OK (floor) |
| S2 raw, frames | +/-10 % | -21.5 .. +5.3 % | -31.7 .. +23.9 % (small S times) | OK (floor) |
| S2 raw, redundancy_demo | +/-10 % | -25.8 .. +20.6 % | -25.5 .. +20.6 % (small times) | OK (floor) |
| S2 raw, environment | +/-10 % | -19.8 .. +4.3 % | -32.7 .. +1.8 % (F1, D8 before its fix) | OUT (2) |
| S2 raw, example | +/-10 % | -6.4 .. +1.4 % | -5.5 .. +2.3 % | OK |
| S2 raw, target_library (saturated) | verdict | DEGRADED vs NOK, +136 % | same figures, verdict judged | OK (verdict) |
| S2 recalibrated, environment / veille500 / example | info | within 9 % | within 6 % | OK |
| S2 recalibrated, sky_demo | info | -86 .. +51 % | -41 .. +15 % | OUT (2) |
| S2 recalibrated, frames / redundancy_demo | info | -32 .. +45 % / -11 .. +21 % | -26 .. +42 % / -47 .. +13 % (small times) | OK (floor) |
| S3 fast track cost, per track (324) | +/-20 % | 67 out, -100 .. +16 % | 0 out, +0.4 .. +8.4 % | OK |
| S3 reachability | 0 | 12 disagreements | 0 | OK |
| S3 sums per face | +/-10 % | -99.9 .. +8.5 % | +3.0 .. +5.9 % | OK |
| D6 S02 100-500 km | monotonic | exact spikes, fast -89 .. +847 % | exact monotonic, fast +1 .. +13 % (old grid) | OK |
| S4 exact slice | exact | empty file gives the plan back | unchanged | OK |
| S5 engine draws / D7 budget | 1.6 sigma / -50 % | false alarms -50 % vs budget (S01 9.6 + S02 9.8 per revisit) | TEST_MOON_RV_ATTACK exact V6.55.0 (11.7 min, OK): S02 RELIEVED counts 0, S01 9.6 alone, the engine's draws; confirmation -6 % per face | OK (S5 draws to re-run after the refreeze) |
| S6 look tables | exact | OK | unchanged | OK |

### 8.4 After the refreeze V6.55.0 (10 December 2026 night)

N3 (49.2 min): 446 passed, 6 snapshot cases differing as intended, 1 stale test fixed (it read the raw mission file);
refrozen, reference V6.55.0 archived, test_snapshots and test_reference pass. S2 against the V6.55.0 exact (S2_V6550):
environment raw -13.8 .. +2.4 % energy, S -15.7 % on F1 (1 out; was -30 %), recalibrated within 4 %; sky_demo raw
energy -13.4 .. +13.7 %, S -16.8 .. +25.0 % (2 out; within 15 % against V6.54.0), recalibrated 2 out unchanged;
veille500 within 7 %; synthetic_mix, frames, redundancy_demo, example within tolerance (floor counted); target_library
judged by its verdict (OK). Open: why sky_demo raw moved with D8 (the estimate and the exact may pick different
spacings on a small eclipse difference).

### 8.5 Analysis of the two S2 gaps after V6.55.0 (10 December 2026 night)

Both gaps come from ONE volume each, and from the D8 band, not from the eclipse (rho 0.0477 / 0.05 and 0.019 / 0.02
give the same spacing tables).

- **mission_environment F1 (-14 %), E_EARTH (exact / estimate 1.29)**: short shares 13.9-20.5 % at every spacing
  (the ground: structural). The exact ranks its band against the least short share over ALL frequencies it evaluated;
  the instant profile sees one frequency only, so its band is wider. At the exact's own frequency (2.67 GHz) the
  profile keeps 1.9 HPBW (18.5 %, 39 MJ), the exact 1.7 HPBW (15.7 %, 48 MJ). Even with the exact's frequency
  (recalibrated variant) the profile would differ; at the table frequency 2.8 GHz the profile keeps 2.0 HPBW (41 MJ).
- **mission_sky_demo F3 -13 % / F4 +14 %, EARTH**: short shares jump with spacing and frequency (0.5 .. 14.9 %, the
  lattice against the Earth's edge: aliasing, not structure). At the exact's 2.695 GHz the least share is 0.5 %
  (<= short_tol, no band): 1.4 HPBW as before D8. At the table's 2.8 GHz the least share is 1.1 % (> short_tol): the
  band opens (up to 6.1 %) and the cheapest, 1.7 HPBW, wins, another split between F3 and F4.

Proposed (model change, N3 and refreeze; the user decides):
- P1: open the D8 band only for a volume short by structure: least short share above a threshold (e.g. 5 %, new
  parameter short_struct_min), not just above short_tol (1 %). Fixes sky_demo (back to its pre-D8 plan); no effect
  on E_EARTH.
- P2: make the band local to each frequency: a plan is acceptable when within short_rank_band of the least share of
  ITS frequency, and its frequency's least share within short_rank_band of the overall least; the cost then chooses
  among the acceptable plans. The instant profile at the exact's frequency then keeps the exact's spacing (the
  recalibrated estimate exact on E_EARTH); the raw estimate keeps the gap of the table frequency (2.8 against 2.67 GHz:
  0.340 against 0.325 MJ/s on that volume, about 4 %).
- Not proposed: the raw estimate running the exact's frequency search per volume (the cost of the exact).

### 8.6 After P1 / P2, refrozen V6.55.1 (10 December 2026 night)

P1 and P2 coded in the optimiser's ranking (`radar_system.toml [tool.optimizer]` `short_struct_min` 0.05 and
`short_rank_band` 0.05, both D). S2 against the V6.55.1 exact (S2_V6551): **every raw variant within tolerance (0 face out)**: environment -2.8 ..
+3.2 % (E_EARTH exact / estimate 1.29 -> 1.05; was -14 %), sky_demo -10.7 .. +14.7 % S time, energy -4.0 .. +2.7 %
(OK, floor), veille500 within 4.3 %, synthetic_mix, frames, redundancy_demo, example within tolerance (floor counted),
target_library judged by its verdict (OK). Recalibrated (information): sky_demo 2 faces out (-23 .. +11 % energy,
-41 .. +15 % S time: EARTH F4 1.23, the aliasing of the lattice on the Earth's edge at the table frequency), the
others within tolerance.
