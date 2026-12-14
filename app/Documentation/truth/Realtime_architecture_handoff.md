# Real-time architecture: hand-off document

Written 14 December 2026 (main session, for the agent taking up the work). Status: NOTHING of the real-time
architecture is coded yet; this document gathers the user's decisions, what exists in the code, the planned lots and
the open points. Read `../../../CLAUDE.md` (working rules) first; this document does not replace it.

## 1. Goal (user, 14 December 2026)

The tool is heading toward the game. Everything is played in real time, with no pause to recompute anything. Today
the truth (the scenario's world: positions, velocities, attitudes of every body) is computed in advance for the whole
scenario, then played back. The user asks for a change of the software architecture so that the TRUTH situation is
propagated in real time while the scenario plays, and accepts events decided during the play (first use: the
operator launching ownship RVs from the Player, section 6).

Decisions of the user that frame the work:

- Real time only: no pause while the truth is recomputed; the play goes on.
- The TRUTH view of the Player is a debugging view. The operator acts only on radar tracks, in the TAC DISP and
  RADAR DATA views (the same right-click menu in both).
- The ownship never knows the truth state of the other units; anything the ownship passes to its own RVs comes from
  its radar tracks (user's model "c"), never from the truth.
- Work in small lots, each committed and pushed (the network drops often).

Standing rules that apply (memory and CLAUDE.md):

- Played = headless: what is played in the Player is a function of the engine's state; every operator action is
  journalled and replayed headless at the same instant with the same result.
- The radar has no identity: truth ids never reach `radar/loop/`.
- No constant buried in code: every value in `radar_system.toml` (value / unit / status / source / date); ask the user
  for every value, complete proposals that can be accepted wholesale.
- Ask before any test; fast tier, named tests, one run at a time; never launch run_all or stage runs (the user starts
  them from the GUI).
- Real-time target (memory "realtime-vision"): play the test scenarios in the Player up to x100 real time.

## 2. What already exists (verified in the code, 14 December 2026)

A step-by-step propagator ALREADY EXISTS, from the live architecture of 8 November 2026 (fork RADARv6_RS, steps
L1-L3, merged as aa86f67; memory "live-architecture": L2-L3 are unused by the UI):

| Piece | Where | What it does |
|---|---|---|
| `LiveSim` | `truth/propagate.py:569` | the scenario simulated step by step: `step()` (`:1355`), `advance_to(t)` (`:1416`), `run()` (`:1423`), `truth()` (`:1428`, the record so far, views that grow) |
| `propagate(sc)` | `truth/propagate.py:1479` | = `LiveSim` run to the end ("the same results to the bit", docstring `:573`) |
| checkpoints | `truth/propagate.py` (`checkpoint_before` `:1276`, `restore` `:1281`) | state of every row, RNG states, flyers, fleet: back to a checkpoint and on with the same results as in one stretch; `restore(ck, source=)` takes over the past of another run (an edited scenario) |
| live edits | `sim/live.py` (`first_change` `:137`, `affected_rows` `:193`, `resume` `:247`) | the first instant an edit touches (launches compared RV by RV) and the run of the edited scenario taken up from the last checkpoint before it, its past kept |
| record | `Truth` (`truth/propagate.py:404`) | t_s, r_km, v_kms (n_log, n_rows, 3), attitudes att_q, RV records, appearance / impact times; recorded every `sim.log_step_s` (1 s, toml `:1332`), integration step `sim.step_s` 0.1 s (toml `[sim]`) |

So the first lots are mostly wiring and contracts, not a new propagator: `LiveSim` + checkpoints + `sim/live.py`
already give "advance", "restore for a seek" and "an edit from instant t keeps the past".

Who calls `propagate()` today (whole scenario before the play):

- `sim/run.py:49` (the real computation, "Record run...", separate process; writes the journal `.npz`);
- `ui/common/sim_view.py:525` (the views);
- `sim/document.py:158`, `ui/common/scenario_tab.py:1065` (a short propagation for `engine.mission_at`);
- `tools/rmpv2_fidelity/b1e_live_cost.py:30`;
- imported by `sim/preview.py`, `sim/live.py`, `ui/common/maneuver_node.py`.

How the radar is fed today: `sim/radar_run.py` loads the journal (`truth/engine.py:266 load_journal` -> scenario,
`Truth`, geometry), builds the `Oracle` (`truth/oracle.py:68`, the world's answer to each look), the `Navigation`
(`truth/engine.py:65`), the surfaces (`sim/radar_run.py:164`) and the mission at an instant (`engine.mission_at`,
`truth/engine.py:190`); `ui/common/radar_process.py` and `radar/loop/` (FastEngine, player, drift meter
`truth/radar_drift.py`) read `setup.oracle.truth`. All of them assume a complete `Truth`.

Not to confuse: the scenario PREVIEW (`sim/preview.py`, `sim/fast_preview.py`) is an approximate fast propagation
used while editing; it is not the truth.

## 3. Planned lots (accepted by the user, 14 December 2026)

Phase RTT (real-time truth). The lot RTT-0 (study) was started on 14 December 2026 and stopped before writing
anything; it is to redo. Its scope can stay on the software (data flow, contracts, costs).

| Lot | Content | Check |
|---|---|---|
| RTT-0 | Study, no code: inventory of every reader of `Truth` (file:line) and WHEN it reads (past, present, or future of the played instant); interface of a truth stream (state at t, history so far, advance, inject an event at t, snapshot / restore for a seek); what replaces the future reads; cost per simulated second against x100; values to decide. Output: `Documentation/truth/Realtime_truth_specification.md` | the user reviews the document and the values |
| RTT-1 | The stream on top of `LiveSim` (advance in a worker, history, checkpoints at a fixed interval) beside the batch path | stream == batch on the test scenarios (to the bit, as `LiveSim` already claims) |
| RTT-2 | The current `Truth` served by the stream run to the end (compatibility): every existing caller unchanged | the existing tests unchanged |
| RTT-3 | The radar engine fed from the stream (Oracle, Navigation, surfaces, mission_at read what exists at t) | played = headless |
| RTT-4 | The Player's views fed from the stream, seek included (restore from a checkpoint) | on screen (user) |
| RTT-5 | An event injected into the running stream at the played instant (`sim/live.py` style: affects only from t) | the truth before t unchanged |

Phase KVL (ownship RV launch on command from the Player), after RTT-5, game level:

| Lot | Content |
|---|---|
| KVL-1 | How the ownship's radar track data reach its RVs (model "c" of the user: from the radar tracks only, never the truth); to frame with the user, values asked one by one |
| KVL-2 | Right-click on a track (TAC DISP and RADAR DATA): "Launch 1 KV" / "Launch 2 KV", greyed without enough launch cells |
| KVL-3 | Operator action "launch" (instant, track, number) in the operator file and the radar journal (v9), headless replay at the same instant, dropped by a seek before it |
| KVL-4 | Launch cells panel updated, documentation |

KVL decisions already accepted (14 December 2026): ownship launches only; 1 or 2 KV per command; at the played
instant, play running or paused; each KV takes a launch cell as the prepared launches do; the radar engine keeps
running and simply sees the new bodies from their launch instant; the mission plans are not recomputed (the
real-time radar model adapts); the scenario file on disk is not changed (the launches made in play live in the
operator actions file).

## 4. Points to settle in RTT-0 (known so far)

- Future reads. Some readers look past the played instant: e.g. the planned trajectories shown in the views
  (PLN TRAJ), "closest approach in ... s" in the Info panel, impact times, the mission plans precomputed at the
  scenario change instants (`sim/mission_plans.py`; memory "mission-plans"), the surfaces built in blocks ahead
  (`sim/radar_run.py:164`). For each: keep it as a look-ahead computed on a copy of the stream, show only the past,
  or drop it. To decide with the user.
- Who drives the clock: the Player's play loop (`radar/loop/player.py`) advances the radar engine; the truth stream
  must be ahead of it, in a worker thread, by a margin (value to decide).
- Seek: the radar engine restarts empty at a seek (M8); the truth restores its last checkpoint before the instant.
  Checkpoint interval and memory of the history: values to decide.
- Headless replay: injected events are operator actions (journalled); the headless run must apply them at the same
  instant through the same path (`radar/loop/operator.py`, `sim/radar_run.py --operator`).
- The journal `.npz` written by "Record run..." (`sim/run.py`) is today the radar's entry point. In real time it may
  become optional (a record of the play) rather than a prerequisite.
- Numba: the truth's fast paths (`truth/fast.py`, `_rk4_compiled`) must stay compiled in the stream; after a change in
  `truth/fast.py`, `sim/fast_preview.py` or `truth/propagate.py`, delete `app/**/__pycache__/*.nbi/*.nbc` (CLAUDE.md
  rule 22).
- Cost: measure (on the user's call) the stream's cost per simulated second on the test scenarios against x100; the
  `LiveSim` docstrings and `tools/rmpv2_fidelity/b1e_live_cost.py` are the starting points.

## 5. State of the repository at hand-off

- Last commits: `1542b5f` (manual characterisation), `f08f880` (V6.59.0 compute limits in the waveform choice),
  `ab47573` (Player view keys, manual classification).
- MODEL_VERSION 6.59.0. The N3 on 6.59.0 and the refreeze of the snapshots are still to do (user's call), then the
  test scenarios' mission plans to recompute.
- Working note: `Documentation/Working_notes/realtime-truth-and-kv-launch.md` (the user's decisions above).
- Related documents: `Documentation/truth/RV_flight_specification.md`, `Documentation/radar/Realtime_pointing_model.md`
  (the real-time radar model), `Documentation/radar/RMPv2_specification.md` (the Player), the working notes
  `live-architecture.md`, `realtime-vision.md`, `mission-plans.md`.
