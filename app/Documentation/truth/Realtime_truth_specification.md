# Real-time truth: specification (lot RTT-0)

Written 14 December 2026 (lot RTT-0 of `Realtime_architecture_handoff.md`, study only, no code). Status: ACCEPTED by
the user on 14 December 2026 (values V1-V12 wholesale, all [D], refined by measurement after the MVP). Code references name the file and the
function or class (checked against the code on 17 December 2026; the inventory itself was made at HEAD 3d39135).

## 1. Goal

The scenario loaded in the Player is propagated WHILE it plays, instead of being computed whole beforehand and played
back as a film. Events decided during the play (first: the operator launching ownship KVs, phase KVL; later: the player
steering the ship) change the world from the played instant on, never its past. No pause to recompute: the play goes on.

What this lot does not do: no code, no value in `radar_system.toml`, no test, no measurement.

## 2. Findings (inventory of the readers of `Truth`)

Every reader of `Truth` and every caller of `propagate()` was listed (file and function) and classified by WHEN it reads
relative to the played instant t: PAST (<= t), PRESENT (state at t, interpolation to the next record), FUTURE
(beyond t), WHOLE (needs the complete record). The full table is in annex A. The essentials:

1. **The radar engine itself only needs the present.** `FastEngine.advance` (`radar/loop/fastengine.py`) judges
   looks up to `t1 + lookahead_s` (2 r_max / c, ~0.1 s at 15 000 km); the shared helpers (`states_at` in
   `truth/geometry.py`, `Truth.attitude` in `truth/propagate.py`, `Navigation`, `mission_at` and
   `sky_at` in `truth/engine.py`) interpolate between the record at or before t and the next one (`sim.log_step_s` = 1 s). The
   engine's truth horizon is therefore t + lookahead_s + 1 log step. `cms/` never reads the truth.
2. **What blocks a stream is the set-up done before the play** (all in `prepare`, `sim/radar_run.py`):
   - the journal `.npz` (`load_journal`, `truth/engine.py`) and its whole-run `Geometry` (occultation, block loss,
     nose, ranges), read by the `Oracle` (`truth/oracle.py`) and by the Player's views;
   - the surfaces table (`_surfaces_at_fn`, `sim/radar_run.py`), `geometry()` over the whole run every second, in blocks;
   - `duration = t_s[-1]` (the play clock's end, `PlayClock.tick` in `radar/loop/player.py`).
3. **Two readers of the radar side look ahead:**
   - `BackgroundReplanner.poll` (`radar/loop/replan.py`): `mission_at` up to `tool.loop.replan_period_s`
     (60 s) ahead;
   - `PrecomputedPlans` (`radar/loop/replan.py`): plans computed offline from the whole future truth
     (`sim/mission_plans.py`).
   The real-time model (`RealTimePlans`, `HotPlans`, the Player's default since RT-6) reads the present only.
4. **The Player's display reads the future** (`ui/common/sim_view.py`, class `SimView`):
   - PLN TRAJ, global view (`_frame_global`, `_truth_lines`) and ship view (`_frame_ship`, `_ship_lines` /
     `_view_records` / `_planned_records`);
   - closest approach, Info panel (`_cpa`, `_cpa_lines`) and data boxes (`_cpa_all`);
   - the encounter drawing (`_draw_encounter`);
   - the event marks (`_compute_markers`, `_marker_events`, `_draw_markers`) and the slider marks
     (`_fill_events`);
   - ORB VEL in the ship view and the track lead vector (`_ship_coast`): the future attitude;
   - run-wide sizes: `duration()`, `_r_far` and `_path_stride` (`show_run`), the camera home
     (`_build_global`).
5. **Mission preparation reads the whole truth** (`ui/common/scenario_link.py`, `scene_view.py`, `prep_tab.py`,
   `radar/estimate/time_profile.py`, `sim/mission_plans.py`): it is not the Player; it keeps the batch path.
6. **Two processes, two copies.** The Player's GUI loads the journal (`ui/gui/player_window.py`,
   `PlayerWindow._show_truth` -> `engine.load_journal`) and the radar engine process loads it again
   (`ui/common/radar_process.py`, `run` -> `rr.prepare`). The engine process drives the clock (`PlayClock.tick`,
   `radar/loop/player.py`); the GUI follows `radar.t` (`SimView._tick`, `ui/common/sim_view.py`).
7. **`LiveSim` is already a stream** (`truth/propagate.py`):
   - `step()` / `advance_to(t)`; `truth()` returns views of a record that grows;
   - the record is preallocated at its full size at construction (`LiveSim.__init__`), so its arrays never move;
   - a checkpoint every `sim.checkpoint_s` (10 s); `checkpoint_before(t)` and `restore(ck)` bring the run back and
     write NaN over the record after the checkpoint;
   - `propagate()` = `LiveSim(sc).run().truth()`: stream and batch are the same computation.
8. **Hazard: silent extrapolation.** `states_at`, `ship_states_many` and `Oracle.candidates` clip the record index to
   len-2 and extrapolate the cubic past the last record; `Truth.attitude` and `_ship_m` hold the last attitude. A
   reader that gets ahead of a growing record does not fail: it is quietly wrong. The stream must make that
   impossible (section 3.4).
9. **Remnants of the live front of 8 November** (`SimView._run_complete`, always True then, since RTT-4 it reads
   `Truth.complete`; comment "L5: the live run grows" in `SimView.show_run`; `sim/live.resume` called by tests only): hooks to reuse, not a working path.

## 3. Proposed architecture

### 3.1 One owner of the world: the simulation process

The engine process (today `ui/common/radar_process.py`) becomes the **simulation process**: it owns the `LiveSim`, the
clock, the radar engine and the operator actions. The GUI becomes a pure display: it reads the truth and never
propagates it. This is the shape of the future game (a world server, display clients) and keeps one source of truth.

The process starts with the Player even when the radar is off (TRUTH view only): then it runs the truth without the
radar engine.

### 3.2 Sharing the record: shared memory

The record is already preallocated at its full size. It is allocated in shared memory
(`multiprocessing.shared_memory`) by the simulation process; the GUI maps the same arrays read-only. Published with
each turn already sent to the GUI: `j_log` (the number of records written) and the stream's epoch (bumped by a restore,
so that the GUI drops what it cached from a past that was rewritten).

Shared arrays: `t_s`, `r_km`, `v_kms`, `att_q`, `att_t_s`, `t_appear_s`, `t_impact_s`, `t_pn_start_s`, `miss_km`, and
the incremental `Geometry` (3.3). The small and irregular items (`ids`, classes, `att_events`, `rv` records) go in the
turn messages.

Fallback if shared memory turns out awkward on Windows: each process runs its own `LiveSim` replica (deterministic, the
same results to the bit) and the events are sent to both. Rejected as the first choice: the double cost, and any
divergence between the two copies is a bug hard to see.

### 3.3 The stream: `TruthStream` over `LiveSim`

```
TruthStream(sc, shared)          # LiveSim + the incremental Geometry + the surfaces table, in a worker thread
  .t_avail                       # last instant the record covers (records written up to here)
  .truth()                       # Truth view, valid for t <= t_avail
  .geometry()                    # Geometry view, the same span
  .surfaces_at(t)                # sky / surfaces sample, the same span
  .ensure(t)                     # blocks until t_avail >= t (never expected in play, see 3.5)
  .inject(event, t_event)        # restore the checkpoint before t_event, apply, recompute up to the lead (3.6)
  .seek(t)                       # see 3.7
  .lookahead()                   # copy run ahead for the future reads (section 4)
```

- A worker thread advances `LiveSim` so that `t_avail` stays at `t_engine + lead` (values V1, V2). The numba kernels
  (`truth/fast.py`) release the GIL where they are compiled with `nogil`; to check in RTT-1 (otherwise the worker
  steals time from the engine, measured then).
- The `Geometry` (`geometry(sc, truth, times)`, `truth/geometry.py`) is computed for each new block of records as
  the stream advances, no longer over the whole run at load.
- The surfaces table (`_surfaces_at_fn`, `sim/radar_run.py`) is built block by block the same way, ahead by the lead.
- `duration`: `meta.duration_s` of the scenario (known before the play); the play ends earlier if the ship is lost,
  when it happens. Without an end date (`meta.duration_s` absent or null, DW-5, section 6.2) `duration` is
  `math.inf`: the stream advances until the ship's loss.

### 3.4 Guard against reads past `t_avail`

`states_at`, `ship_states_many`, `Oracle.candidates`, `Truth.attitude`, `_ship_m` check `t <= t_avail` (with the
interpolation's next record). A read past it calls `ensure(t)` (simulation process) or is a bug (GUI: raises in the
tests, is logged and clamped to `t_avail` in play). The batch path (`propagate` run to the end) is unaffected.

### 3.5 Who drives the clock

Unchanged: `PlayClock.tick` in the simulation process advances the engine by speed x wall time. Before each advance it
requires `t_avail >= target + lookahead_s + log_step`. If the stream lags (it should not at x100, section 5), the
clock waits and the Player shows "TRUTH LAG" (no silent slow-down).

### 3.6 Events injected during the play

An event (a KV launch, later a ship manoeuvre) is decided at the played instant t. The engine has already judged looks
up to `t1 + lookahead_s`, and the stream has run ahead to `t + lead`. Rule:

- the event's instant is the first `sim.step_s` boundary at or after the engine's judged horizon (V7); this instant is
  journalled with the action, so that the headless replay applies it at the same instant through the same path;
- the stream restores `checkpoint_before(t_event)` (at most `checkpoint_s` back), applies the event, recomputes up to
  `t_event + lead` (at most checkpoint_s + lead simulated seconds, section 5), bumps the epoch;
- the record before `t_event` is unchanged (RTT-5 check); the radar engine simply sees the new truth from its next
  round.

This is the mechanism of `sim/live.py` (`first_change`, `resume`), applied to the running stream.

As built for RTT-5a (15 December 2026, decisions B1-B12 in the decision journal): the events are the ownship's
manoeuvres (impulse, burn) and attitude waypoints (`truth/live_events.py`); `TruthStream.inject(ev)` builds the run
of the scenario holding the events, keeps the record arrays (shared memory) and restores the last checkpoint strictly
before the event, then runs back to the record's end; the display's look-ahead stream takes the same event and is
recomputed by its worker ("PREDICTING..." on the pace badge until it is ahead again); a seek back drops the events
after its instant; the headless run injects the operator file's events at its start (the same truth). The RV launch
injected is RTT-5b.

### 3.7 Seek

- **Back (t < t_engine):** `restore(checkpoint_before(t))`, the operator actions after t dropped (as decided), the
  record after the checkpoint recomputed with the actions kept before t, then up to `t + lead`. The radar engine
  restarts empty at t (M8, unchanged).
- **Forward, within the computed record:** as today (engine restart at t).
- **Forward, beyond `t_avail`:** the stream computes up to t; the Player shows the progress and resumes when it is
  there (V6). A seek is an operator action, not the play: the "no pause" rule does not apply to it.

### 3.8 Headless replay and the journal `.npz`

- Headless (`sim/radar_run.py`, `--operator`) runs the same `TruthStream` with the operator file: the same actions at
  the same journalled instants, therefore the same truth and the same radar result ("played = headless").
- The journal `.npz` is no longer a prerequisite of the Player ("Record run..." not needed before playing). It stays:
  for mission preparation (whole truth), the tests, and as an optional record of a play (written at the end, V12).

## 4. The future reads: proposed treatment

| Reader | Today | Proposal |
|---|---|---|
| PLN TRAJ (global, ship view), closest approach (Info panel, data boxes), encounter drawing, ORB VEL / track lead in the ship view | the whole future of the record | **look-ahead copy**: a second `LiveSim` restored from the stream's last checkpoint (`restore(ck, source=)` already does it) and run `lookahead_s` ahead (V5), refreshed every `lookahead_refresh_s` and after each event; shown as "predicted" (it knows the scenario's scheduled events, not the future operator actions). Beyond its horizon: "beyond N s". |
| Event marks in the 3D views, slider marks | every event of the run | events already happened + those within the look-ahead (V11). |
| `duration()`, slider length, end of play | `t_s[-1]` | `meta.duration_s`; the ship's loss ends the play when it happens. Without an end date (DW-5): the slider spans the look-ahead record's end, growing. |
| `_r_far`, `_path_stride`, camera home | maxima over the whole run | from the scenario's initial state, then a running maximum (never shrinks during a play). |
| `BackgroundReplanner` (60 s ahead) | `mission_at(t_k)` ahead | not offered in the Player in stream mode; kept for headless comparisons on the batch truth. |
| `PrecomputedPlans` (`sim/mission_plans.py`) | plans computed offline on the whole future | not offered in the Player in stream mode (an event in play makes them wrong); kept in mission preparation and headless. The Player plays the real-time model only (already its default). |
| Mission preparation, `time_profile`, `mission_plans` | whole truth | unchanged: batch `propagate()` (RTT-2). |
| `DriftMeter` (`truth/radar_drift.py`) | present | unchanged (present reads), on the stream. |

## 5. Cost against x100 (from past measurements; nothing measured in this lot)

- Whole-scenario propagation measured on 10 November 2026 (`performance-risks`): lunar scenario 1.1 s, Jupiter 310
  bodies 2.6 s, 1011 bodies 1.4 s. The test scenarios last 550-20 000 s. If those figures hold per simulated second,
  the stream runs hundreds to thousands of times faster than real time: x100 is not at risk in the usual case.
- **Risk: big RV salvos.** 128 RVs cost 7.9 s for 90 s simulated (6 December 2026, step C6): x11 only, under x100.
  The per-RV Python loop `LiveSim._rv_control` (`truth/propagate.py`) dominates. Remedy already identified: compile it
  (numba). To do in RTT-1 only if the measurement confirms it on the salvo scenario.
- Event injection: at most `checkpoint_s + lead` (10 + 10 s) simulated seconds recomputed, i.e. milliseconds to tens
  of milliseconds in the usual case (the salvo case: ~2 s, to measure).
- Look-ahead copy: `lookahead_s` (600 s) simulated every `lookahead_refresh_s` (10 s) of play = 60 simulated
  seconds of look-ahead per played second; at x100, 6000 per wall second. Affordable at the measured rates, not in
  the salvo case: there the look-ahead is the first thing to thin (longer refresh), never the truth.
- Memory: the record is preallocated: 48 B per row per record (r + v) + 32 B per attitude column. 20 000 s x 1000
  rows ~ 1 GB; the test scenarios (tens of rows) a few MB. Checkpoints (estimate, not measured): ~0.3-0.5 MB per
  checkpoint for 1000 rows, 2000 checkpoints over 20 000 s ~ 1 GB for 1000 rows; a few MB for the test scenarios.
  Unbounded play (the game) will need a ring buffer and thinned checkpoints: later, not in this phase.

**Measured 14 December 2026** (`tools/rtt_live_cost.py`, main PC, `LiveSim` advanced in 1 s chunks as a worker
would; "event restart" = restore the checkpoint before mid-scenario and recompute to + lead 10 s):

| scenario | rows | simulated s | wall s | x real time (mean) | worst 1 s chunk ms | event restart ms |
|---|---|---|---|---|---|---|
| TEST_MOON_BASIC | 1 | 20000 | 2.66 | 7509 | 85 | 4 |
| TEST_MOON_INTERCEPTION | 37 | 2500 | 7.83 | 319 | 5418 (first RV kernels compiled) | 11 |
| TEST_MOON_MASS_RAID | 156 | 700 | 47.67 | 15 | 936 | 1029 |
| TEST_MOON_RV_ATTACK | 7 | 550 | 1.28 | 431 | 22 | 56 |
| TEST_MOON_RV_ATTACK, salvo 128 (in memory) | 130 | 550 | 31.42 | 18 | 992 | 1393 |
| TEST_MOON_RV_MANOEUVRE | 7 | 550 | 1.28 | 430 | 22 | 56 |
| TEST_MOON_VELOCITY_FRAME | 1 | 20000 | 2.55 | 7842 | 1 | 3 |

Findings:

- Ships alone and a few RVs: x300 to x7800, far above x100.
- **Many guided RVs (MASS_RAID, the 128 salvo): x15-x18 on average and about x1 at the worst chunk** (close to 1 s of
  wall time per simulated second while the salvo flies). The truth alone cannot hold x100 there, nor x10; an event
  restart costs ~1-1.4 s. The per-RV Python loop (`LiveSim._rv_control`, `truth/propagate.py`) is the known culprit
  (step C6). **Compiling the RV guidance (numba) becomes a prerequisite of the stream**, to put first in RTT-1.
- Profile (RTT-1a task 1, `tools/rtt_profile_rv.py`, MASS_RAID 700 s, cProfile): `_rv_control` 82.4 s of 85.1 s
  (97 %), of which `_rv_command` 39 s and `_nose_goal` 24 s; 1.9 million small numpy calls on 3-vectors. The whole
  per-RV loop goes into one numba kernel over the RVs of a sub-step.
- **A first-use compilation stalls the stream** (5.4 s at the first RVs of INTERCEPTION): every kernel must be
  compiled (or loaded from the numba cache) before the play starts, by a warm-up at load.
- **After RTT-1a (15 December 2026)**: RV kernel compiled (to rounding), parallel per RV (same bits), RK4 with held
  thrusts compiled (same bits): MASS_RAID x489 mean, worst 10 s window x116, event restart 25 ms; 128 salvo x641
  mean, worst window x100, event restart 31 ms; no first-use stall once the numba cache is written (the kernels'
  warm-up at load stays in RTT-1 for a fresh install or a code change).

## 6. Lots, revised

State on 15 December 2026: RTT-0, RTT-1a and RTT-1 done (decision journal, 14-15 December 2026). Found in RTT-1:
an instant's geometry and the ship's rate need the NEXT record (the guard reads states and attitudes up to the
last record, a rate strictly before it); the geometry's per-object set-up is prepared once per stream (1 s block of
MASS_RAID 10.2 -> 1.5 ms).

As built (RTT-3 and RTT-4, 15 December 2026, user: RTT-2/3/4 autonomously, choices [D] in the decision journal):

- **RTT-3** `sim/radar_run.StreamWorld`: the stream with its geometry and surfaces table; the oracle, the navigation,
  the drift meter and `mission_at_fn` read views of the record renewed as it grows (`readable_to` = the end of both
  the record and its geometry less `lead_min_s`). Headless `run(stream=True)` / `--stream`: the stream advanced
  before each stretch of the engine. Player (`sim.stream.in_player`, default true): the engine process prepares with
  `stream=True`, the real-time model only, `PlayClock.limit` = `StreamWorld.allow` (never waits; TRUTH LAG in the turn
  and on the pace badge), seek through the stream, the run's end brought in when the ship is lost.
- **RTT-4** the display's record is a **second stream** of the same scenario in the engine process (its own worker,
  `sim.stream.lookahead_s` = 600 s ahead), its record and geometry in shared memory (`truth/shared.py`), attitude
  events and RV records in the turns. Instead of a copy refreshed every `lookahead_refresh_s` (section 4) it runs
  continuously: the same cost, no restore. Identical to the radar's truth until an event is injected (RTT-5: then
  the radar's record for the present, this one for the predicted future). The view (`SimView.grow_run`) takes its
  growth every `sim.stream.display_refresh_ms`; while incomplete the slider spans the scenario's duration; reads
  past the record are bounded (`AHEAD_MODE` clamp in the display's process). The farthest range is a running
  maximum; the other run-wide sizes (path stride) were already fixed from the scenario's duration.

| Lot | Content | Check |
|---|---|---|
| RTT-1a | RV guidance compiled (numba, `_rv_control`) and kernels warmed up at load; the same results as today (to the bit, or to rounding: to tell the user) | MASS_RAID and the 128 salvo measured again against x100 |
| RTT-1 | `TruthStream`: `LiveSim` in a worker, the record in shared memory, `t_avail` / epoch, the incremental `Geometry` and surfaces table, the guard 3.4; beside the batch path | stream == batch to the bit on the test scenarios (fast tier, named tests) |
| RTT-2 | Compatibility: `propagate()` and `load_journal` unchanged for every batch caller | the existing tests unchanged |
| RTT-3 | The simulation process: the radar engine fed from the stream (Oracle, Navigation, surfaces, `mission_at`), clock with the lead (3.5), `duration` from the scenario, Player model = real-time only; no journal needed to play | played = headless |
| RTT-4 | The GUI on the shared record: present reads, the look-ahead copy (section 4), running maxima, seek (3.7) | on screen (user) |
| RTT-5a | The ownship's manoeuvres (propulsive, attitude) injected during the play (3.6), journalled, replayed headless | the truth before t_event unchanged; played = headless |
| RTT-5a2 | The editor's manoeuvre node in the Player's global view to place or edit a live manoeuvre (draft, judged horizon as the earliest instant), harmonised with the UI | draft = event; on screen (user) |
| RTT-5a3 | The scenario's own manoeuvres in OWNSHIP MANOEUVRES, taken away or edited live (REMOVE events; a burn under way cut short); the Player writes no operator file | removed = the scenario without it, to the bit |
| RTT-5b | The ownship's RV launch injected during the play (cells consumed) | the same; through the dynamic world DW-1..DW-5: DW-4 done 16 December 2026 (launch dialog, lines, cells, 1 s preparation; `game_ui/Cells_panel.md` 7b-7c), DW-5 done 16 December 2026 (section 6.2); RTT-5b closed as done 16 December 2026 (live salvos checked on screen) |

KVL-1..4 are folded into the RV lots below (user, 16 December 2026).

### 6.1 Launch targets from every source (RV, user 16 December 2026)

"Les RV doivent pouvoir être lancés sur des objets issus de toutes les sources d'information: truth, radar, voire
même piste manuelle quand ça sera implémenté." Today a launch aims at a truth body and its RVs' PN reads the
body's true state; the change: a target reference carrying its source, and the RVs fed with the track's estimate
(model c: the ownship never passes another unit's truth to its RVs). Order: RV-0, RV-1 + RV-2 (the truth
source alone, no behaviour change), RV-3 + RV-4 (radar tracks), RV-5 to RV-7 (the interface), RV-9; RV-8
after the manual tracks. RV-2 / RV-3 touch truth/ (cached cases invalidated; MODEL_VERSION if the truth source
is not kept to the bit).

| Lot | Content |
|---|---|
| RV-0 | Framing: purpose / inputs / outputs; ask the radar -> RV link rate and latency, the RV's behaviour on a lost track (last estimate extrapolated, then ballistic or self-destruct), truth targets only in the TRUTH view (debug, tests). Decisions (user, 17 December 2026) in the table below |
| RV-1 | Target reference {source: truth | track | manual, id} in launches[] and the live launch event, checked by truth/scenario.py; a plain name stays a truth target (test scenarios unchanged, G10). Done 17 December 2026: `target_ref()` the single resolution point (a plain name is ("truth", the name)); a truth id passes the plain name's checks (launcher itself / own RVs / unknown id, a rename followed in `rename_refs`); "track" / "manual" refused by validate, reserved for RV-3 / RV-8; the live event carries the reference, checked by `live_events.check` through `scenario.validate`; the truth source kept bit-equal (record's target the resolved id). Tests: test_rv_launches_target_reference_format, test_rv_launch_truth_reference_is_bit_equal_to_a_plain_name, test_live_launch_event_carries_a_target_reference |
| RV-2 | RV guidance on a supplied target state: truth (as today) or a timed estimate (r, v) extrapolated between updates; numba kernels take target state arrays instead of the truth index (pn_tgt); truth source bit-equal. Done 17 December 2026: `World.rv_ext` / `set_target_supply((kid, t) -> (r, v) | None)`, `_tgt_states` sampling the states at each sub-step start (a truth target's state: a copy of x, bit-equal; held over the sub-step, as the truth target's was); kernels `_rv_one`, `rv_control_all/par`, `_pn_one`, `pn_update_all`, `pn_step` take target states (+ known flags), `pn_command_x` (RK4 and numpy `_accel`) for the supplied targets, the truth index paths unchanged; an RV whose supplied target is unknown at t is held (nose kept, no PN); the preview excludes the supplied targets (approximate). No MODEL_VERSION bump (truth source bit-equal); cached cases invalidated by the truth/ edit. Test: test_rv_guidance_on_a_supplied_target_state |
| RV-3 | Radar -> RV data link: the radar engine publishes the estimates of the engaged tracks at its updates (with the latency), the truth propagation consumes them; the truth's lead over the radar (10 s, look-ahead 600 s) against an RV guided on a track (hard point); played = headless. Done 17 December 2026: the emission rides the CMS cycle (the 1 s absolute grid, the same instant in both engines, the D4 state _state_msg shared with the data link's), the engaged set (the targets of the ownship's RVs in flight) pushed by the sim before each engine stretch (both engines); the truth consumes the feed through the RV-2 supplier: `sim/rv_link.py RvPicture`, the latest message sent by t - sim.stream.lead_s extrapolated to the consumption instant t at constant velocity (RV-0.2, the tracker's prediction model); the world side `RvSource` (engaged + supplier, reset at a seek); validate accepts {"source": "track", "id": the integer number}, no existence check (the RV waits for the track); journal v18 (rv.*); V6.67.0. Fixed 17 December 2026 (V6.68.1 then V6.68.2): `TrackManager` keeps a 12 s ring buffer of every non-ORT track's states, flushed on engagement and primed (`RadarPlayer.prime_rv_feed`) before a live launch is injected; the display's look-ahead stream `look` gets the same supplier; `RvPicture` stores the dated messages and uses the latest one sent by `t - sim.stream.lead_s` (a newer latest message no longer makes the target unknown); `RvSource` reads the engaged tracks and targets only from the ownship's launch log (never `Truth.rv`); the headless replay injects live events when reached, after priming. Verified on MASS_RAID at 30 s and 75 s and headless. Tests: test_rv_feed_messages_played_equal_headless, test_rv_picture_freshness_and_extrapolation, test_rv_engaged_own_rvs_in_flight, test_rv_feed_history_covers_the_truth_lead, test_rv_guided_on_a_manoeuvring_track_feed |
| RV-4 | The target track's life: merge (M4: the kept number), reacquisition (D10: the inheriting track), lost / out of the DI (behaviour from RV-0); an ORT is never a target. Done 17 December 2026: the feed sends a "drop" when an engaged track ends (merged_into the kept number at a merge, else -1; at an ORT's transition too), whatever DATALINK UP; RvPicture redirects a merge to the kept number (alias chains), arms the self-destruction on a loss (the last state extrapolated until rv.lost_selfdestruct_s 60 s [V] after the drop, truth clock + the lead), a "state" newer than the drop (D10 reacquisition) cancels it; the world deactivates the RV at the deadline (PN-done ballistic RVs excepted), the record gains self_destruct_time_s; RvSource.engaged feeds the kept number and leaves out the self-destructed; journal v19 (rv.kind, rv.merged_into); V6.68.0. Tests: test_rv_picture_merge_alias_lost_and_reacquisition, test_rv_source_merge_selfdestruct_and_engaged, test_rv_feed_drop_on_track_end, test_rv_lost_track_self_destructs |
| RV-5 | Launch UI: the dialog's targets grouped by source (radar tracks, truth in the TRUTH view, manual later); a track's right click in TAC DISP and RADAR DATA 'Launch RV at T0xx' (KVL-2 aligned on the dialog); the truth object's right click kept in the TRUTH view. Done 17 December 2026: one functional dialog (the "UI only" mode gone), the targets grouped — the live radar tracks first (the reference {"source": "track", "id": the number} as the item's data, RV-1), then the truth bodies (a plain name as before), a separator between; the truth group only with the TRUTH view's key (RV-0.4); the track's right click (TAC DISP and RADAR DATA, the gate the radar's tracks shown) 'Launch RV at T0xx', greyed while launches are not offered or no round is left (KVL-2), the window opened on the live tracks with the clicked one preselected (one window at a time), Apply the same live launch as a truth body's; the multi-track box menu's launch entry removed (a launch has one target); the truth object's right click unchanged (DW-4 L1); no MODEL_VERSION (UI only). Tests: test_launch_dialog_track_targets_grouped, test_launch_track_entry_in_tracks_right_click, test_open_launch_tracks_functional |
| RV-6 | Lines, journals, replay: the OWNSHIP MANOEUVRES line shows the source; operator and radar journal versions bumped; headless replay; dropped by a seek before it (KVL-3) |
| RV-7 | Display: the RV's predicted path in the look-ahead copy on the extrapolated track; RV -> target track line; the track's Info 'engaged by n RV' |
| RV-8 | Manual tracks as a source: 'manual' reserved in the format and the state supplier, wired when manual tracks exist |
| RV-9 | Documentation (RTT specification, Cells_panel 7c, tracking specification, journal, roadmap) and tests (fast named per lot, N3 at the end on the user's call) |

RV-0 decisions (user, 17 December 2026): the framing asked, answered before RV-1 is coded.

| Point | Decision | Where |
|---|---|---|
| RV-0.1 | the radar -> RV guidance feed is periodic: at each multiple of `datalink.rv_period_s` (1 s [V]) the radar engine publishes the state of every engaged track (a target of a launched RV), whatever its tracking mode; the dedicated feed is consumed by the truth propagation (RV-3), the periodic downlink of D2/D4 unchanged | `radar_system.toml` `[datalink]`, `radar/loop/track.py` / `datalink.py` (RV-3) |
| RV-0.2 | the feed's latency is `datalink.latency_s` (0 s [D]): a state is consumed as soon as received; consumed by the truth 10 s ahead, it is extrapolated to the consumption instant by the tracker's own prediction model (the D4 amendment), sigmas of the predicted covariance; so no dedicated latency and no truth re-computation (the RV-3 hard point) | `radar_system.toml` `[datalink]`, truth propagation (RV-3) |
| RV-0.3 | a lost target track: the RV keeps guiding on the last estimate extrapolated at constant velocity; self-destruction `rv.lost_selfdestruct_s` (60 s [V]) after the track's drop (the datalink "drop" message) with no reacquisition; a ballistic fallback rejected (an uncontrollable RV stays in play), an immediate self-destruction rejected (a micro-cut loses the RV) | `radar_system.toml` `[rv]`, the truth's RV flight (RV-3 / RV-4) |
| RV-0.4 | truth targets: only in the TRUTH view (debug, tests); the launch dialog of RV-5 offers radar tracks and, in the TRUTH view, truth objects; a manual source reserved (RV-8) | launch UI (RV-5) |
| RV-0.5 | the feed's coverage gates the truth (audit 5 C1, 18 December 2026): `RvSource.covered_to` (the radar instant published, advanced by the caller after each engine stretch's push) bounds the truth instants the stream computes at `covered_to + sim.stream.lead_s` while a track-sourced RV is in flight (the stream waits, TRUTH LAG, instead of reading a message older than the consumption instant's window); no gate when no track-sourced RV is engaged; the headless run takes the engine stretch's end at the same bound, so the Player, the headless run and the reruns compute the same record; a seek back resets the picture before the streams recompute (the restart's record computed with the fresh, empty picture); results differ from the pre-gate racy ones (intended) | `sim/rv_link.py` (`RvSource.covered_to` / `publish` / `feed_horizon`), `truth/stream.py` (`StreamWorker.cap_fn`), `sim/radar_run.py` (`StreamWorld.rv_feed`, `go`), `radar/loop/player.py` (`_take`), `ui/common/radar_process.py` |

### 6.2 Endless play (DW-5, user 16 December 2026)

The play without an end date, the second half of G3 (dynamic world: "à terme, le fichier mission ne décrira qu'un
état initial"). F1-F8 accepted wholesale, C1-C2 and F8a-F8d after them; the test scenarios keep their duration (G10).

| Point | Decision | Where |
|---|---|---|
| F1 | `meta.duration_s` absent or null: no end date; a value keeps the former behaviour | `truth/scenario.py` `duration()` (`math.inf`), `endless()`, `validate` |
| F2 | no global parameter: the scenario alone says it | - |
| F3 | the other bodies' grid covers `sim.record_chunk_s` at first, its points doubled when a read goes past them; each point computed on its own (the bits of a grid sized for the span) | `truth/propagate.py` `ThirdBodies.cover` |
| F4 | the run ends at the ship's loss only; `LiveSim.n_steps` and the record unbounded; `run()` refused; the worker `lead_s` ahead, no cap (about 170 MB per hour for 1000 objects at `log_step_s` 1 s per stream, an order of magnitude) | `LiveSim.endless`, `truth/stream.py` |
| F5 | a live event at any instant past the judged horizon (no upper bound) | `truth/live_events.py` |
| F6 | the Player's slider over [0, t_known], growing with the look-ahead record | `ui/common/sim_view.py` `span()` |
| F7 | the run-wide sizes (paths' stride, orbital vectors' grid, lines' fading, manoeuvre node path) on t_known | `SimView.extent()`, `horizon()`, `maneuver_node.py` |
| F8a | the operator log keeps the last instant played (running maximum, brought back by a seek); operator file version 7 (`t_played_s`) | `radar/loop/operator.py`, `RadarPlayer.advance_to` |
| F8b | a headless run without an end date stops at `t_end_s`, else the operator file's `t_played_s`, else is refused | `sim/radar_run.run` |
| F8c | radar journal version 11: `meta.duration_s` None, `meta.t_end_s` the instant reached | `radar/loop/journal.py`, `sim/radar_run.prepare` |
| F8d | the Player still writes no operator file (M8): a file for a headless run is written by its user | - |
| C1 | the Scenario Editor's properties: "No end date" box (duration greyed, null written) | `ui/common/scenario_tab.py` |
| C2 | the editor's approximate preview of an endless scenario covers `tool.editor.endless_preview_s` (3600 s [D]) | `sim/preview.py` |

The radar setup refuses an endless scenario without the stream (no whole run to journal); the play process's clock
has no end (`PlayClock.t_end_s` None) and `ready` carries `duration_s` None. Lots: DW-5a truth, DW-5b play process,
DW-5c Player and editor, DW-5d headless and journal. Checks (fast, named, `tests/test_stream.py`):
`test_endless_play_equals_a_bounded_run_cut_at_the_same_instant` (bit-equal to the bounded run, a live launch and a
seek back included), `test_endless_play_setup_and_headless_end`, `test_endless_scenario_editor_preview_is_bounded`,
`test_endless_headless_run_to_the_last_instant_played`.

### 6.3 The ship's data link (DL, user 16 December 2026)

A notional link: the ship sends every friendly object the state of every track its radar holds. Found before it:
the tracker already published each track's picture at its updates (`TrackManager.snapshot`, ship frame), a
`friendly` object was defined as cooperative and shared over the data links (decision journal, P11), and no link was
coded; no friendly object uses a track yet (the RVs guide on their target's true state: RV-3). D1-D10 accepted
wholesale ("OK pour le cadrage de la liaison en bloc").

Not in it: no object uses the messages yet (the RVs' guidance on a track stays RV-3); no link between friendly objects (the uplink, friendly objects to the ship, is U1-U9 below); no radio model (range, rate, loss, jamming).

| Point | Decision | Where |
|---|---|---|
| D1 | an ideal link: no range, no loss, no rate limit, no masking by a body; no parameter for them. Every receiver holds the same picture (a broadcast without loss) | `radar/loop/datalink.py` `LinkPicture` |
| D2 | a message per track at each of its publications by the tracker: its opening, each update (an S plot associated or re-offered, a Ku update), a merge (the kept track's state after it, amendment of 16 December 2026), a change of the identity or of the most probable class sent (I1: a CMS verdict, at its cycle; I2: an operator's identity or class, set or removed, at the instant the engine applies it; nothing when the values sent are unchanged), an ORT's end (I3: the state at once), its end; sent at the radar's decision instant (the engines' judging order), so the same messages played (0.05 s steps) and headless, in both engines; no fixed rate to set | `radar/loop/track.py` `TrackManager._publish`, `_drop`, `drain_link`; `Step.datalink` / `FastStep.datalink` (`engine.py`, `fastengine.py`) |
| D3 | received `datalink.latency_s` after it was sent: 0 s [D]. Hard point for RV-3: the truth runs `sim.stream.lead_s` (10 s) ahead of the radar; once an RV guides on the messages, either the latency covers that lead or the truth is computed again; with 0 and no consumer, no issue today | `radar_system.toml` `[datalink]` (out of the computation stamps and the cost table fingerprint: `infra/params.py`) |
| D4 | a "state" message: track number, sent instant `t_s`, estimate instant `t_est_s`, position `r_km` and velocity `v_kms` in inertial axes (ICRF) from the central body's centre, frame "inertial", when the navigation gives the ship's orbit (the receiver does not know the ship frame), else from the ship, frame "ship"; `sigma_r_km`, `sigma_deg`, the CMS identity and its most probable class `cls`. Velocity added to the position the user asked for (PN guidance needs it). Amendment (user, 16 December 2026): the state is extrapolated to the sent instant by the tracker's own model (its prediction, the manoeuvre noise M2 included), so `t_est_s` = `t_s` and the sigmas are the predicted covariance's; the track itself is unchanged (event-driven sending kept, no periodic emission). A "drop" message (track number, `t_s`, `merged_into`): the track ended (lost, dropped, merged) or became an own RV track; `merged_into` the kept track's number when it was merged (for RV-4), else -1 | `TrackManager._publish` (`_ship_state` reads the navigation only), `datalink.MSG_FIELDS` |
| D5 | every live track (TWS and active tracking) except the own RV tracks (ORT, `tracking/Tracking_domain_specification.md` section 8): an ORT is never sent, a track becoming one is dropped | `TrackManager._publish`, `_drop` |
| D6 | the receivers: the scenario's objects and group members of identity `friendly` (`truth/scenario.COOPERATIVE`), and the RVs launched by the ownship (under its control even without an identity); never the ship itself, never an RV launched by another ship, even a friendly one. The world's side: `radar/loop/` never sees a truth id | `sim/datalink.py` `receives`, `receivers` |
| D7 | the module: `LinkPicture` takes the published messages (`push`) and answers the latest state of each track received by t (`at`), its summary (`summary`: tracks held, sent instant of the last message received); emptied by a seek (`reset`: the radar restarts with no track, M8). Wired in the Player (`RadarPlayer._link`, `RadarPlayer.datalink(t)`) and in the headless run (`sim/radar_run.run` collects the messages). Named `LinkPicture` (proposed as `DataLink`) | `radar/loop/datalink.py`, `radar/loop/player.py`, `sim/radar_run.py` |
| D8 | the radar journal records the messages (table `dl.*`: `t_s`, `track`, `kind`, `t_est_s`, `frame`, `r_km` (3), `v_kms` (3), `sigma_r_km`, `sigma_deg`, `identity`, `cls`, `merged_into`; a "drop": NaN and ""; a "state": `merged_into` -1): version 12, version 13 with `merged_into` (16 December 2026; read as -1 in version 12); versions 5-11 read with none. Played = headless checked by a fast named test | `radar/loop/journal.py` |
| D9 | minimal display: in the Info of a receiver, while the radar plays, a line "data link: n tracks, last message x s ago" (x: the play's instant less the sent instant of the last message received; "last message t s" before 16 December 2026, ambiguous; "nothing received" before the first) | `ui/common/sim_view.py` `_datalink_lines`; `radar_process.py` (`data["link"]`), `radar_layer.py` `RadarLayer.datalink` |
| I4 | no hysteresis on the most probable class: a class flickering between two near-equal ones sends at most one message per track per CMS period (1 s), in line with D1 (amendment, user 16 December 2026, I1-I5 accepted wholesale) | `TrackManager._sent_view` |
| D10 | documentation (this section, decision journal, roadmap, MVP_progress, the RV-3 row). No MODEL_VERSION: the radar model does not change; the cached test cases are invalidated (`radar/` and `radar_system.toml` edited) | - |

Check (fast, named): `tests/test_track.py::test_datalink_messages_played_equal_headless` (the same messages played
and headless in both engines, a track per update at the decision instant, a vanished target's track ends with a
"drop", the picture received after the latency, the journal read back, the receivers of a sample scenario);
`tests/test_track.py::test_duplicate_tracks_merge_keep_older` (the merged track's "drop" names the kept one, then the
kept track's state at the merge's instant); `tests/test_track.py::test_datalink_sends_identity_class_and_ort_end_changes`
(I1-I3: a verdict changing the identity or the first class sends, one changing neither sends nothing, the operator's
actions at their instant, an ORT's start a "drop" and its end the state); the pinned journal versions raised to 13 in `test_track.py::test_operator_actions_both_kinds_round_trip` and
`test_stream.py::test_endless_headless_run_to_the_last_instant_played`.

**Uplink (user, 16 December 2026, U1-U9 accepted wholesale)**: each friendly object sends the ship its own position
through the link. Logical flow only, no display; the tracker does not use it (no correlation with the radar tracks).
U1 senders: the friendly objects and group members (`sim/datalink.py senders`: the receivers; the ownship's RVs too since ORT-H, V6.66.0, with `own: True`);
U2 a state at every multiple of `datalink.uplink_period_s` (1 s [D]); U3 received `datalink.uplink_latency_s` (0 s
[D]) after it was sent; U4 message `t_s`, `sender`, `kind` ("state" / "drop"), `frame`, `r_km`, `v_kms`,
`sigma_r_km`, `sigma_v_kms`, `identity`; U5 always inertial (ICRF from the central body's centre: a friendly object
knows its own orbit; the ship's frame is not needed); U6 the sender's own navigation noise,
`datalink.uplink_sigma_r_km` 0.01 km and `uplink_sigma_v_kms` 1e-4 km/s [D], 1-sigma per axis, drawn per message
from a generator seeded by (seed, instant, sender), so the messages do not depend on the play's cut; U7 the sender is a
link number (1 + its rank in `senders`), never a truth id; U8 a "drop" at the first instant a sender no longer exists;
U9 the source is the world's (`sim/datalink.py UplinkSource`, reads the truth at each call), the picture the ship's
(`radar/loop/datalink.py UplinkPicture`: `push`, `at`, `summary`, `reset`), wired in the Player (`set_uplink`,
`uplink`, `uplink_picture`; `ui/common/radar_process.py`) and in the headless run (`sim/radar_run.py`); radar journal
version 14 (`ul.*`). Check (fast, named): `tests/test_track.py::test_uplink_friendly_positions_reach_the_ship`.

Uplink correlation (UL-CORR, user 16 December 2026, C1-C6 accepted as a block; V6.61.0): at each CMS cycle the tracker
(`radar/loop/track.py _correlate`, fed by `push_uplink` from the Player and the headless run) tests each live track
(the ORTs too since ORT-H, V6.66.0: an association with an own RV's link object confirms an ORT,
`tracking/Tracking_domain_specification.md` section 8.1) against each friendly object's last uplink state carried to the cycle along its velocity, in the ship's
inertial axes: chi-square of the 6-dof state difference with the track's covariance plus the link's (position sigma
grown by sigma_v x age), quantile `tool.loop.link_corr_p` 0.99 [D] (C1). One-to-one on the best chi-square, ties the
lowest track then link (C4). The track's covariance for the test holds the radar's residual pointing bias
(`confirmation.bias_mrad` per axis, across the line of sight, and its rate through the closing speed: V6.61.1, found on screen
where a settled track, sigma 0.24 km, stayed 1 km off its link: chi-square 109 against 16.8) and a velocity floor
`tool.loop.link_corr_vel_floor_mps` 10 m/s [D, accepted by the user 16 December 2026] (the screenshot's second case: chi-square 38.5, d pos 1.74 km,
d vel 7 m/s, the filter's velocity sigma ~1 m/s). A pair that is the best choice for `link_corr_cycles` 3 [D] consecutive cycles is
associated (C2: event "linked"); an associated pair failing `link_break_cycles` 5 [D] consecutive cycles, a link
dropped or a track ended breaks it (C3: event "link ended"); a merged track hands its link to the kept one. The
associated track's CMS own identity is the link's (`cms.linked`, C5; the operator's manual identity still overrides).
The state kept of an associated track is the link's, not the radar's (user, 16 December 2026: the friend knows better
where it is): its position and velocity carried from the cycle's link state at constant velocity with the link's sigmas
(`TrackManager._view`), used for the tracks shown, sent on the data link, pointed at by the Ku looks, gated for the plots and
reported to the CMS; the radar's own filter goes on beside it, only for the association's test. Snapshot field `link` (the LNK number or None). Check (fast, named):
`tests/test_track.py::test_uplink_objects_are_associated_with_their_radar_track`,
`::test_uplink_association_one_to_one_follows_drop_and_merge`.

Lever arm (F1, user 16 December 2026; V6.64.0): the tracks are estimated from the apertures and every state leaving the
tracker (data link, uplink test, CMS reports, display) is from the ship's centre of gravity, as the navigation and the
friends' own states (`TrackManager._lever`).

Velocity sigma (DL-SIGV, user 16 December 2026; V6.63.1): a "state" message of the ship's data link also carries
`sigma_v_kms` (1-sigma per axis, sqrt(trace(P_vv) / 3), km/s), radar journal v16 `dl.sigma_v_kms`. The level, the tracking
mode, the RCS and the link association are not sent (user: useless for the game). Check (fast, named):
`tests/test_track.py::test_datalink_state_carries_the_velocity_sigma`.

Identity kept (UL-KEEP, user 16 December 2026, K1-K9; V6.62.0): an associated track keeps the identity its link gave once
the link stops sending (a drop, DWN off), for the track's life (`TrackManager.link_ident`, still the CMS's own through
`cms.linked`; the operator's overrides); lost when the track no longer matches a link still sending; a new link's
identity replaces it; a merge gives the kept track the absorbed one's when it has none. The state goes back to the
radar's at the break. Snapshot field `link_kept` ([identity, LNK, last message instant] or None). Check (fast, named):
`tests/test_track.py::test_link_identity_is_kept_after_the_link_stops_sending`.

Link level (UL-LEVEL, user 16 December 2026, N1-N10; V6.63.0): a link message carries a threat level (`level`, in
`UL_FIELDS`, radar journal v15 `ul.level`), read as sent whatever the sender or the message kind (friends may later send
their radar tracks: nothing assumes a friendly self-report); none sent, none imposed. A friend's own-state message carries
`datalink.uplink_level` 2 [D] (`sim/datalink.own_report`, the one place a self-report's attributes are set). An associated
track takes its live link's level (`TrackManager.link_level` -> `cms.link_level`): no hysteresis, no low-threat cut,
bounded at n_levels - 2 (never the top level nor L10), with that level's track parameters; computed again when the
association ends. `Verdict.link_level`; snapshot field `link_level` ([level, LNK] or None). Check (fast, named):
`tests/test_track.py::test_link_level_is_imposed_while_the_association_lives`.

DATALINK UP / DWN (user, 16 December 2026): two keys in the Player's playback bar, both on at start. UP off: the ship
transmits nothing (no state, no drop: `TrackManager.link_up`); on again: the receivers start from nothing and every live
track (an ORT never) is sent at once. DWN off: the ship receives none of the friendly objects' messages (the Player drops
them and empties the uplink picture and the tracker's copy, so the associations end at the next CMS cycle and the
identity the link gave is kept, UL-KEEP); on again: the objects reappear with their next message (1 s). The states are kept over a
restart and a plan swap; commands `("datalink", up, down)` (`RadarPlayer.set_datalink`). Not in the headless run (always on).
Checks (fast, named): `tests/test_track.py::test_datalink_up_off_sends_nothing_and_on_sends_every_live_track`,
`::test_datalink_dwn_off_drops_the_uplink_and_the_associations`,
`tests/test_sim.py::test_datalink_up_and_dwn_buttons_follow_the_radar_and_send_their_states`.

## 7. Values to decide (proposals, all [D], to accept wholesale or amend)

Grouped by topic; dependent values after their inputs. New keys under `[sim.stream]` in `radar_system.toml`.

**Layout**

| # | Value | Proposal | Rationale |
|---|---|---|---|
| V9 | owner of the truth | the simulation process (today's radar engine process), started with the Player even radar off; GUI display only | one source of truth; the game's server / client shape |
| V9b | sharing | shared memory of the preallocated record; fallback: replicas | no copy, no divergence |

**Stream lead and checkpoints**

| # | Key | Proposal | Unit | Rationale |
|---|---|---|---|---|
| V3 | `sim.checkpoint_s` (exists, V) | 10 | s | kept: bounds the recomputation of an event / seek |
| V1 | `sim.stream.lead_s` | 10 | s simulated | target lead of `t_avail` over the engine: one checkpoint interval; at x100 = 0.1 s of wall time |
| V2 | `sim.stream.lead_min_s` | 2 | s simulated | below it the clock waits ("TRUTH LAG"); > lookahead_s + log_step with a margin |
| V4 | `sim.stream.keep_checkpoints` | all | - | the test scenarios are small; thinning when the game needs unbounded plays |

**Events and seek**

| # | Value | Proposal | Rationale |
|---|---|---|---|
| V7 | instant of an injected event | first `sim.step_s` boundary at or after the engine's judged horizon; journalled | the engine never sees a past change; headless applies the same instant |
| V6 | forward seek beyond `t_avail` | the stream computes up to t, progress shown, the play resumes there | a seek is not the play |

**Future reads (display)**

| # | Key / value | Proposal | Unit | Rationale |
|---|---|---|---|---|
| V5 | `sim.stream.lookahead_s` | 600 | s simulated | PLN TRAJ / closest approach horizon; ~a tenth of a lunar orbit, the usual engagement windows |
| V5b | `sim.stream.lookahead_refresh_s` | 10 | s simulated | one checkpoint; and after each event |
| V11 | event and slider marks | past events + those within the look-ahead | - | no knowledge of a future that can change |
| V10 | play duration | `meta.duration_s`; ends at the ship's loss; absent / null: no end date (DW-5, section 6.2) | - | known before the play |
| V8 | Player's radar model in stream mode | real-time only (`PrecomputedPlans`, `BackgroundReplanner` for headless / mission preparation) | - | they read the future |

**Record**

| # | Value | Proposal | Rationale |
|---|---|---|---|
| V12 | journal `.npz` of a play | optional, written at the end on the user's demand ("Save play record") | no longer a prerequisite |

## Annex A. Inventory of the readers (14 December 2026, HEAD 3d39135)

Shared helpers (they set the look-ahead of almost every reader):

| Helper | Fields | Class |
|---|---|---|
| `truth/geometry.py` `states_at` | `t_s`, `r_km`/`v_kms` at k, k+1, `t_appear_s`, `t_impact_s` | PRESENT +1 record; extrapolates silently past the end |
| `truth/geometry.py` `ship_states_many` | the same, row 0 | PRESENT +1 |
| `truth/propagate.py` `Truth.attitude` | `att_t_s`, `att_q` k, k+1 | PRESENT +1; holds the last attitude past the end |
| `truth/geometry.py` `_ship_m`, `ship_rate_dps`, `array_state`, `ship_m_many` | `att_q` | PRESENT +1 |
| `truth/geometry.py` `geometry(times)` | everything at `times` (all of `t_s` by default) | PRESENT per instant / WHOLE |
| `truth/geometry.py` `lazy_geometry` | whole arrays | WHOLE (editor) |
| `truth/engine.py` `Navigation.state/message/many` | the helpers | PRESENT +1 (PAST with nav latency) |
| `truth/engine.py` `Navigation.times`, `Navigation.series` | `t_s[-1]` | WHOLE |
| `truth/engine.py` `sky_at`, `mission_at` | the helpers | PRESENT +1 |
| `truth/engine.py` `save_journal`, `load_journal`, `summary` | everything | WHOLE |

By subsystem:

| Where | Reader | Class |
|---|---|---|
| `truth/oracle.py` `Oracle.look`, `Oracle.candidates`, `Oracle._body_matrix` | helpers + journal `Geometry` at the nearest record | PRESENT; depends on the whole-run `Geometry` |
| `truth/radar_drift.py` `DriftMeter` | `attitude`, `sky_at` | PAST / PRESENT |
| `sim/run.py` `run` | `propagate`, `geometry(all)`, `save_journal` | WHOLE (journal producer) |
| `sim/radar_run.py` `prepare` | `load_journal`, `Oracle`, `Navigation`, `t_s[-1]` | WHOLE |
| `sim/radar_run.py` `_surfaces_at_fn` | `geometry()` every 1 s over the run, blocks of 2000 | WHOLE, built before the play |
| `sim/radar_run.py` `mission_at_fn` | `mission_at(t)` | PRESENT |
| `sim/document.py` `mission_for_calc`, `ui/common/scenario_tab.py` `ScenarioTab.export_mission` | `propagate` up to t, `mission_at(t)` | PAST / PRESENT (already stream-compatible) |
| `sim/mission_plans.py` (the module, `world` to `compute`) | whole run, plans at every instant | WHOLE / FUTURE |
| `sim/preview.py` `PreviewSim`, `preview` | `PreviewSim(LiveSim)` to the end | WHOLE (editor) |
| `sim/live.py` `resume` | checkpoints, `restore(source=)` | edit restart; tests only |
| `radar/loop/fastengine.py` `FastEngine.advance`, `FastEngine._round`; `radar/loop/engine.py` `Engine._cycle` | oracle, candidates, surfaces, nav up to `t1 + lookahead_s` | PRESENT |
| `radar/loop/pointing.py`, `confirm.py` `ConfirmManager.rot`, `track.py`, `ground.py` `GroundGate._surfaces` / `GroundGate.ranges` | nav, surfaces at cycle / look instants | PRESENT |
| `radar/loop/replan.py` `Replanner` | nav, `mission_at(t)` | PAST / PRESENT |
| `radar/loop/replan.py` `BackgroundReplanner.poll` | `mission_at` up to 60 s ahead | FUTURE |
| `radar/loop/replan.py` `PrecomputedPlans` | offline plans | FUTURE |
| `radar/loop/replan.py` `RealTimePlans`, `radar/rt/play.py` `HotPlans.request` | nav, surfaces, `mission_at` at t | PRESENT |
| `radar/estimate/time_profile.py` `sample_instants`, `evaluate_instant` | whole run | WHOLE (mission preparation) |
| `ui/common/sim_view.py` `SimView.show_run`, `duration`, `_build_global`, `_fill_events`, markers `_compute_markers` / `_marker_events` / `_draw_markers` | whole run, future events | WHOLE / FUTURE |
| `sim_view.py` PLN TRAJ `_truth_lines` / `_ship_lines` / `_planned_records` / `_frame_global` / `_frame_ship`, CPA `_cpa_all` to `_cpa_now`, `_cpa` / `_cpa_lines`, encounter `_track` to `_draw_encounter`, `_ship_coast` | records after t | FUTURE |
| `sim_view.py` frames `_frame_global` / `_frame_ship`, boxes `_box_texts`, Info `_show_info` / `_show_ship_info` / `_show_multitrack_info`, RADAR DATA / TAC DISP `_ship_points` to `_draw_conf_looks`, volumes `_draw_volumes`, hold `_hold_refresh`, picking / centring | at t, plots and trails in the past | PAST / PRESENT |
| `ui/gui/player_window.py` `PlayerWindow._show_truth`, `sim_view.py` `SimView.open_journal`, `SimView._calc_finished` | `load_journal` | WHOLE |
| `ui/common/radar_process.py` `run` | `rr.prepare`, `DriftMeter` | WHOLE at set-up, then PRESENT |
| `ui/common/scenario_link.py`, `scene_view.py`, `prep_tab.py` | whole run | WHOLE (mission preparation) |
| `ui/common/maneuver_node.py` `NodeTool` (`_start` to `_base_path`) | future records | FUTURE (editor only) |
| `sim_view.py` `propagate_job` / `run_job` | - | no caller found (both removed since) |
| `cms/`, `infra/` | - | no truth access |
| `tools/` (b1e_live_cost, engine_profile, fast_engine_speed, ...) | `propagate` / `rr.prepare` | WHOLE (measurement scripts) |
