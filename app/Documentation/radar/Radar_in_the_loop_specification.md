# Radar in the loop (roadmap step 6.4): specification for the implementer

State: framing of 6 December 2026 (the user's decisions below); each sub-step is framed with the user before it is
coded, then coded in small tasks, each ended by a commit and a push, with this file's tracker (section 5) kept up to
date so that a new session resumes at the first task not done.

**7 December 2026 (the user): the sub-steps 6.4-2 to 6.4-6 are absorbed into RMPv2** (`RMPv2_specification.md`): one engine, designed for real time, with a played mode (RMPv2) and a headless mode (the radar journal of this file); Q1, Q3 and Q6 revised there (section 2.1); 6.4-1 below stays the base.

**Status (14 December 2026)**: the plan the play uses is no longer the kept exact calculation of I1 / I6. Since
11 December 2026 (`Mission_plans_specification.md`) `sim.radar_run.prepare` plays the current mission plans of the
work file or, without them, a RULES LIGHT plan of t = 0 re-planned online; since 13 December 2026 the Player plays the
real-time model by default (`Realtime_pointing_model.md`, `tool.display.rt.player_model` = `realtime`).
`radar/loop/plan.select`, `compare` and `rebuild` are kept (tested in `tests/test_loop.py`) but the run no longer calls
them. The identity check of I7 no longer refuses a run (user, 11 December 2026: the version lock removed): a rebuilt
plan that differs is played and carries its differences under `differs`. The interface and journal versions moved on
since (today `INTERFACE_VERSION` 5, `radar/loop/journal.JOURNAL_VERSION` 6).

## 1. Purpose, inputs, outputs

**Purpose**: the radar executes, in time, the plan of the mission preparation (Pmiss) against the reality of a
scenario: what it would really have detected, confirmed and tracked, to be compared later with the Pmiss predictions
(6.6, 6.7).

**Inputs**:
- radar side (what the radar knows): the Pmiss plan (waveforms, frequencies, priorities, flight tables), the
  navigation messages and the sky drawn from the scenario (`truth/engine.py`, step 6.3); the radar never reads where the
  objects are (interface of step 3.0);
- Truth side (hidden from the radar, used only to decide the outcome of each look): per object its range, Doppler,
  face, scan angle, occultation and masking by the structure (`truth/geometry.py`), its RCS at the transmitted
  frequency and polarisation with its fluctuation (`truth/rcs_truth.py`, the SER calculator tables), the jammers.

**Outputs**: a radar journal per run: the looks executed (instant, face, direction, waveform, frequency), the
detections (true and false), the confirmations, the tracks (creation, updates, losses); shown in the 3D view (beams,
detections, tracks).

**Reused**: the scheduler (4.3), the scan order (4.3 bis), the re-pointing (4.5), the Monte-Carlo of 5.4 (exact
detection decision, false alarms, drawn confirmation, timelines per face), the track model (3.3), the navigation and
the sky (6.3).

## 2. Decisions (the user, 6 December 2026)

| Point | Decision |
|---|---|
| Q1 mode | **deferred run**: the run is launched, it writes a radar journal, the journal is played back afterwards (as "Record run"); a live mode in the editor later |
| Q2 fidelity | **look by look** (every dwell), with fast tables (the performance risk 1 of the project: the fast models of 6.5 are built with 6.4, not after) |
| Q3 plan | the Pmiss plan computed at the instant `t_nav_s`, **held fixed for the whole run**, only the frequency reselected; replanning in flight in 6.5 |
| Q4 order | search and detection (S band) first, then Ku confirmation, then tracking, each usable on its own |
| Q5 friendly objects | **detected like the others** (physics); the tactical data links flag them as known |
| Q6 run time | **no target for the exact mode**; a light approximate mode, real time, later (outside 6.4) |

### 2.1 Interface (sub-step 6.4-1, the user, 6 December 2026)

| Point | Decision |
|---|---|
| I1 plan | the exact calculation **kept with the mission** at the instant `t_nav_s` (`ui/common/kept_results.py`); the run is refused, with a message proposing the calculation, when there is none or when the mission changed since (its signature) |
| I2 navigation | the radar points with the scenario's navigation stream (`engine.Navigation`, 100 Hz), noisy when `meta.nav_errors` is set, exact otherwise |
| I3 instants | the states at the instant of a look interpolated between the Truth records (`states_at`, Hermite; a few metres at worst during an RV burn, beams of kilometres); the attitudes by SLERP with the pointing jitter |
| I4 code | new package `radar/loop/` (radar in the loop), apart from `radar/` (the radar model) and `sim/` (the world); Truth and its oracle stay in `sim/` (since the reorganisation of 12-13 December 2026: the package is `radar/loop/` inside `radar/`, Truth and its oracle are in `truth/`, the run driver stays in `sim/`) |
| I5 identities | **never given to the radar**: the oracle answers a look with measurable echoes only (range, Doppler, SNR, angle offsets in the beam); the association echo -> object is written by Truth in a separate scoring file (6.6). **The radar does no classification (identity)**, only attempts at radar characterisation (class from its measurements), completed at CMS level by a behavioural characterisation (outside the radar) |
| I6 detailed plan | the kept calculation holds the results, not the plan of each scan bin (`_plan`, Python objects; the one the Monte-Carlo of 5.4 reads): the run **rebuilds** it at its start, the same exact calculation with `keep_plans` on the kept mission at its instant `t_s` (navigation and sky of the scenario there), checks that its results are identical to the kept ones (the same plan), and caches it on disk next to the mission; 1.5 to 9 min at the first run, nothing after (the user, 6 December 2026) |
| I6 b diagnostics | the rebuild skips the operator's diagnostics, which the plan never depends on: the saturation table (with its critique) and the redundancies (`radar.plan.optimizer.run(..., diagnostics=False)`); the identity check leaves them out on both sides (`radar.loop.plan.without_diagnostics`: those keys, the verdict's redundancy advice, the warnings of the saturation table and of its critique, 'saturation:' and 'saturation critique:'). They are never computed during a run either (user, 6 December 2026: on TEST_MOON_RV_ATTACK the saturation table alone took more than 15 min) |
| I7 values | `INTERFACE_VERSION` = 1, raised whenever a field changes; next to the mission file: the radar journal `<mission>.radar.npz`, the scoring file `<mission>.scoring.npz`, the plan cache `<mission>.plan_<signature>_<t_s>.pkl` (regenerable, excluded locally from git; since 11 December 2026 `<mission>.plan_<signature 16>_<t_s>[_<kind>].pkl`, the kind for RULES and LIGHT plans, `radar/loop/plan.cache_path`); identity of the rebuilt plan: per volume the same choices (waveform, frequency, beam spacing), the same verdict states, the loads equal within 1e-9 relative, else the run is refused (the user, 6 December 2026; no longer refused since 11 December 2026, see the status above) |
| O1-O4 oracle | O1: a body within `sim.oracle.beam_cone_hpbw` = 3 HPBW of the beam axis gives an echo (main lobe and first side lobes, weighed by the antenna gain in 6.4-3), none beyond; O2: no echo from a body hidden by a celestial body; O3: a body masked by the ship's structure keeps its echo, its loss in the SNR (6.4-3); O4: no echo from a body not there (not appeared, gone, impact) (the user, 6 December 2026) |

## 3. Sub-steps

| Sub-step | Content |
|---|---|
| 6.4-1 | versioned radar / simulator interface: what the radar receives at each instant, what Truth keeps to itself |
| 6.4-2 | execution of the plan in time: the sequence of looks of each face (instant, direction, waveform, frequency) |
| 6.4-3 | outcome of a look: the objects in the beam, their SNR (Truth RCS at the transmitted frequency, with fluctuation), the detection draw, the false alarms |
| 6.4-4 | Ku confirmation and track initiation |
| 6.4-5 | tracking: updates, losses, multiple tracks |
| 6.4-6 | radar journal and minimal 3D display (beams, detections, tracks) |

Points to frame in the sub-steps (referrals already noted in the roadmap, phase 6): the fluctuation law of the truth
RCS (the cell spreads sdV / sdH of the tables), the identities and the tactical data links, the margin for the error
of the RCS calculator (planning only), the dense scene (masking, polluted CFAR), the in-flight rules (margin reuse,
overload, tracking saturation: 6.5), the validity of the flight tables outside the prepared situation (6.5).

## 4. Conventions

As the rest of the project: values in `radar_system.toml` (value, unit, status, source, date), each asked of the user;
documentation before code; tests asked before they are run; English in the code and the documents.

## 5. Tracker

| Task | Content | Files | State |
|---|---|---|---|
| 0 | framing of 6.4 (Q1-Q6), this specification, roadmap | this file, `project/Roadmap.md` | **done** 6 Dec 2026 |
| 6.4-1 a | decisions I1-I6 written here | this file | **done** 6 Dec 2026 |
| 6.4-1 b | package `radar/loop/`: interface types (a look asked, an echo answered, the radar's inputs), `INTERFACE_VERSION`; `radar/loop/` never imports the world (`sim/`, now also `truth/`), checked by a test | `radar/loop/__init__.py`, `radar/loop/interface.py`, tests `test_loop_never_imports_the_world`, `test_interface_types` (`tests/test_loop.py`) | **done** 6 Dec 2026 (tests passed) |
| 6.4-1 c | the detailed plan: rebuilt from the kept calculation at `t_s`, identity check, disk cache; refusal messages (no calculation, mission changed) | `radar/loop/plan.py` (`select`, `compare`, `rebuild`, `cache_path`), `radar_system.toml` (`[tool.loop] plan_identity_rtol`), test `test_plan_select_compare_rebuild` | **done** 6 Dec 2026 (test passed; the identity on a real mission checked in 6.4-1 f) |
| 6.4-1 d | the oracle (Truth side): a look -> the echoes (range, Doppler, angle offsets, RCS at the transmitted frequency and polarisation; the SNR in 6.4-3), states interpolated at the look instant, attitudes with the jitter; the scoring rows apart | `truth/oracle.py` (`Oracle.look`, scoring rows), `radar_system.toml` (`[sim.oracle] beam_cone_hpbw`), test `test_oracle_echoes` | **done** 6 Dec 2026 (test passed after a fix: the range rate from the apertures' speed, with the ship's rotation, as the geometry) |
| 6.4-1 e | the run driver (world side: navigation stream and oracle handed to the radar as functions) and the journals (radar journal, scoring file) with their versions, empty of looks for now | `sim/document.py` (`working_mission`, `mission_signature`, `kept_entries`, `flight_plan_path`, moved from ui/gui/), `sim/radar_run.py` (`prepare`, `run`, scoring file, `python -m sim.radar_run <work file>`), `radar/loop/journal.py`; run files excluded locally from git; test `test_journals_and_driver` | **done** 6 Dec 2026 (test passed) |
| 6.4-1 f | tests of 6.4-1, then `test_sim.py` with the user's OK; identity check on a real mission: `python -m sim.radar_run "scenarios/TEST_MOON_RV_ATTACK.json"` (TEST_MOON_RV_ATTACK committed 7 Dec 2026 with its exact calculation kept, t_nav 330 s; the rebuild takes about 30 min, progress in `scenarios/TEST_MOON_RV_ATTACK.progress.txt`, resumable) | `tests/test_loop.py`, `radar/loop/plan.py` (`SATURATION_WARNING_PREFIXES`) | **done** 7 Dec 2026 (`project/MVP_progress.toml`): test_loop.py 6 passed; **identity on TEST_MOON_RV_ATTACK checked 7 Dec 2026** (second machine, rebuild 1666 s, '[radar run] written: ...radar.npz, ...scoring.npz') after a fix: the first run was refused ('/warnings: 18 items rebuilt, 19 kept'), the warning 'saturation critique: ...' of the table's critique was not left out (only 'saturation:'); the 06:33 run on the main PC was abandoned; test_progress.py and test_sim.py to run again with the user's OK (since run in the N3s) |
