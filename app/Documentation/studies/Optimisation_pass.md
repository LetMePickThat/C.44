# Optimisation pass (started 22 December 2026)

Global review of the code for speed (user, 22 December 2026), then its application "1 to 6, autonomously, stopping
at a major decision point". This file is the progress tracker: a new session resumes at the first unchecked line.

Rules of the pass:
- a step of sections 1 to 5 leaves every result equal to the bit (or says "rounding" and why); no MODEL_VERSION bump;
- a new switch is a parameter of radar_system.toml, status [D], to validate by the user;
- section 6 (model simplifications) changes results: nothing is coded before the user's decision on values;
- the measures below are made on test scenarios with tools/rt_play_probe.py: they rank costs, they are not radar
  performance. The pace ("x held") of two runs of the same code differs by tens of percent on a laptop (thermal
  state, other programs): only CPU seconds per thread and counts are compared.

## Findings of the review (summary)

Engine process, TEST_MOON_MASS_RAID at x10 (engine_profile.txt of 20 December, player_perf.txt, probe of 22 December):
- the engine thread is saturated (engine.tick 904 ms per second, engine.round 813);
- the process burnt 14 cores for 0.8 core of work: OpenMP threads of numba spinning after each short parallel call;
- TrackManager._nearest / _gate / _predict: every S detection (false alarms too) tests every track with 6 x 6
  matrices built in Python (15.7 % of the thread);
- observable_face computes the structure blockage per detection and per Ku update (4.6 %);
- Navigation.many for one instant: about a hundred small numpy calls, the attitude computed and not read (6 %);
- TrackManager.snapshot of every track at every tick (60 ms per second), for the display and the log only;
- play start: the engine and the start plan built twice (the display's seek at "ready").
Display: 45 % of the frames are exact repeats; view.plots 61 % of a frame (texts rebuilt each frame); pyvistaqt's
5 Hz auto-render left on; 19 ms per frame outside every timed section.
Planner (exact calculation): Ku budget recomputed at every assembly; sky / environment cache per process with a
strict key; miss_chain_pds drawn for every scan group and read for one; track-state bisections of 60 steps around an
iterated Riccati; doppler_residual keyed on phase_var.

## Tracker

State on 22 December 2026: sections 1 to 4 and part of 5 coded, NOT committed (the working tree also holds the
uncommitted work of 20 December, V6.72.0 / V6.73.0, in the same files). Nothing of the display was seen on screen.

### 1. Threads of the engine process (done)
- [x] 1a. Truth streams on the serial kernels (sim.stream.parallel_kernels false [D], LiveSim.par_min_rows,
      truth/stream.py): the same bits (the kernels' own statement), no wake of the pool a thousand times a second.
- [x] 1b. The drift thread on one numba thread (ui/common/radar_process._Drift.run, numba.set_num_threads(1), a
      per-thread setting): each direction's sky sum is its own, the same bits.
- [x] 1c. tool.process.omp_wait_policy [D], empty by default (infra/params.py sets OMP_WAIT_POLICY when given):
      PASSIVE ends the spinning but costs about 0.1 ms per short parallel call; the Player no longer needs it; its
      effect on the exact calculation is not measured.
- Cause found: numba's parallel kernels run on OpenMP here, whose threads spin after each parallel call.
- Probe, TEST_MOON_MASS_RAID at x10, 32 logical cores: before, 102 threads with CPU, 882 s of process CPU for 62 s of
  play (engine thread 51 s); after 1a + 1b, 9 threads, 45 s for 43 s of play (engine thread 37 s). The engine
  thread's CPU per scenario second fell from 0.28 to 0.19 s (2a included; one run each, a busy laptop).

### 2. Engine thread, equal to the bit
- [x] 2a. TrackManager._gate_far: a sure-miss test in plain floats before the 6 x 6 prediction of a gate (bounds:
      position x + dt v, sigmas from the trace of the position covariance at t; slacks GATE_PRE_*). _gate's answers
      unchanged: 200 000 random cases drawn near the gates' edges, none different, 78 % of the misses caught there.
- [x] 2b. Navigation.states / RadarInputs.nav_states_many: the tracker's ship state without the attitude.
- [ ] 2c. Track snapshot per tick: NOT done. Each tick's snapshot is at a new instant (the states are predicted to
      it), so it cannot be skipped to the bit; a cheaper snapshot (no 6 x 6 prediction) would be equal to rounding
      only. To decide.
- [x] 2d. ConfirmManager._rcs_s: mean losses kept per beam model; TrackManager._ku_wf kept per volume.
- [x] 2e. No 1 ms sleep after a turn that used its whole frame (ui/common/radar_process.run).
- Not done, noted: a scalar path for geometry.ship_states_many / ship_m_many (numpy's power and trigonometry on
  arrays are not those of scalars: rounding); observable_face's blockage per call (its cheap tests already come
  first; a mask table is a model change).

### 3. Play start
- [x] 3a. A seek to the engine's own instant while nothing was played nor changed is not carried out
      (ui/common/radar_process.run, "untouched"): the display's seek at "ready" rebuilt the engine and computed the
      start plan a second time. tools/rt_play_probe.py --seek: answered in 0.1 s (the start plan it no longer
      recomputes took 24 to 46 s in the runs of the day).
- [ ] 3b. Mission document loaded three times, warm_up with every kernel cached, the update process started at the
      first request only: not done.

### 4. Display, no visible change intended (NOT seen on screen)
- [x] 4a. A frame equal to the last (no new turn of the engine, the same instant) is not drawn again, for at most
      tool.display.sim.repeat_frame_max_s (0.25 s [D]; 0: as before). Section view.repeat in player_perf.txt.
- [x] 4b. pyvistaqt's own render timer off (tool.display.sim.auto_render_hz 0 [D]; 5: as before), sim_view and
      scene_view.
- [x] 4c. Sections view.pump and view.grow timed.
- [ ] 4d. view.plots (texts rebuilt each frame), track trails: not done; needs the split of the section first and
      the screen.

### 5. Exact calculation, equal to the bit
- [x] 5b. tracking._track_update(chain=False) for the scan groups other than the main one: the miss chain
      (montecarlo.miss_chain_pds, its own generator) was drawn for every group and range and read for one.
- [x] 5c. environment.doppler_residual: the spectrum through the filter kept apart from phase_var (_doppler_rho);
      864 cases against the committed function, none different.
- Check of 5b + 5c: mission_synthetic_mix computed exactly (workers 1) with and without the pass: every value of
  the result equal.
- [ ] 5a. Ku budget memo across assemblies: DROPPED (see 7). The key must hold every input of _ku_freq_task (hidden ones
      included: sky, parameters, the result's waveform fields); a wrong key gives a silently wrong plan, and its
      check is the full pass of the test cases (the user's call).
- [ ] 5d. Sky / environment cache (per process, strict key, cleared whole at 64 entries): NOT done, same reason.

### Tests of the day
- Named fast tests passed (17): test_confirm x3, test_stream x4, test_pointing x1, test_loop x2, test_rv_strategy x1,
  test_physics::test_doppler_residual_of_the_clutter, test_track x5.
- Failing, NOT from this pass (shown by running the committed code and the 20 December work alone in a separate
  checkout): test_track::test_target_tracked_within_its_sigmas_and_engines_equal, ::test_datalink_messages_played_
  equal_headless, ::test_ship_turn_keeps_track_and_velocity: a second track opened at 21.95 s; they pass on the
  committed code (172e029) and fail with the uncommitted work of 20 December alone, at the same instants.
  test_physics::test_every_parameter_is_read_by_the_code fails on the committed code already (six keys read by no
  module), plus threat.hold_down_s of the 20 December work.
- The full suite was not run; every cached case is invalidated (radar/, infra/, radar_system.toml).

### 6. Model simplifications (user, 22 December 2026: "work alone with the recommended values, measure the difference with the current model at the end")
Each candidate's ceiling was measured before any coding. None pays: no model simplification is active, the
difference with the current model is nil.

| Candidate | Measure | Decision |
|---|---|---|
| Third bodies by a threshold on their differential attraction | coded (sim.third_body_min_accel_mps2, sim.third_body_extent_km); at 1e-9 m/s2 the Moon scenarios keep the Earth and the Sun of 51 bodies; seven TEST_MOON scenarios 3 % (157 rows) to 22 % (one row) faster; positions moved by 0.001 to 1 mm, two guided RVs of 157 by 184 and 113 mm (one correction pulse decided the other way, miss distances equal to 3e-7 m) | left OFF (0): the gain does not pay the frozen truth values to take again |
| Fine step for the turning RV only | the cut steps are 17 % of the RK4 calls of TEST_MOON_MASS_RAID (8197 for 7000 steps), the RK4 itself 15 % of the propagation | not coded |
| 1 s step for coasting rows | the RK4 is 15 to 20 % of the propagation; the truth thread runs 6 % of the time in play at x10 | not coded |
| Sky sub-sampling, far side lobes on the block grid, limb integral | sky.rise_k 4.8 %, sector_sky 6.6 % of the exact calculation of mission_sky_demo | not coded |
| Clutter on its own grid | clutter_over_signal 0.5 % of the same | not coded |
| Confirmation clusters, oracle cone, tolerances | ConfirmManager.detect 6.6 %, Oracle.candidates 3.8 % of the engine thread (TEST_MOON_MASS_RAID, 0 to 325 s) | not coded |

Where the time is, by the same measures (the propagation: _rv_control 69 % with launched RVs, _thrust_attitude
57 % with thrusting groups; the engine thread: Oracle.look 17 %, of which the RCS table 8.6 %; ReuseMeter.loads
8.8 %; Pointer.turn 8.3 %): implementation, not model.

### 7. Found while measuring section 6 (equal to the bit)
- [x] 7a. Each (volume, frequency) task of the Ku budget and of the frequency evaluation always sent to the same
      worker process (optimizer.submit_sticky, tool.optimizer.sticky_workers 16 [D]; 0: the shared pool as before).
      A pool gave each task to any free worker, whose Ku look spaces (tracking._SPACES) were built for other
      volumes: 8 to 12 s cold against 0.5 to 1 s warm, at every assembly. mission_synthetic_mix, exact, workers 1:
      165 s -> 111 s, the Ku budget 85 s -> 33 s; 7957 values of the result compared with the tree without this pass,
      none different. Cost: up to sticky_workers more processes (created as needed: 9 here), their memory not measured.
- [x] 7b. ReuseMeter.loads(volumes=False) for the re-plan check of every tick, which reads the faces' totals only.
- 5a re-measured: the Ku budget asked again with the very same inputs is 9 tasks of 54 (6 s of 141 s): the memo
  is not worth its risk; dropped.
- cProfile misleads on this code (allocation._lp shown at 227 s, in truth 0.0 s over 27 calls): wall timers only.
