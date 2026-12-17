---
name: realtime-truth-and-kv-launch
description: "User 14 Dec 2026: truth must be propagated in real time (game architecture); KV launched from the Player on radar tracks, PN on the radar track; TRUTH view is a debug view"
metadata:
  node_type: memory
  type: project
  originSessionId: d14ff9fe-d3f6-4b20-869b-a2ce0f2b0421
  modified: 2026-12-14T22:13:21.037Z
---

User, 14 December 2026, when asking for KV launches on command from the Player:
- Everything is played in real time: no pause to recompute the truth. The software architecture must change toward the game: the TRUTH situation is propagated in real time (no precomputed whole-scenario truth).
- TRUTH view = a debugging view. The operator acts only on tracks, in TAC DISP and RADAR DATA (same right-click menu in both).
- KV guidance (model c): PN on the *radar* track; ownship never knows other units' truth state, so it cannot pass it to its RVs.
- Accepted decisions: ownship launches only, 1 or 2 KV per command, at the played instant; cells consumed (menu greyed without cells); radar engine keeps running with the new truth; operator action "launch" journalled (v9), replayed headless, dropped by a seek before it; scenario file on disk unchanged.
- Work split into small lots, committed and pushed often (see [[unstable-network]]).

RTT-0 done 14 Dec 2026: `Documentation/truth/Realtime_truth_specification.md`; values V1-V12 accepted wholesale [D]: the engine process becomes the simulation process (owner of truth, clock, radar, operator actions; GUI display only), record in shared memory, lead 10 s / min 2 s ("TRUTH LAG"), checkpoints 10 s all kept, injected event at the first sim step after the engine's judged horizon (journalled), forward seek beyond the computed truth computes with a progress, look-ahead copy 600 s refreshed 10 s for PLN TRAJ / CPA / encounter, Player real-time radar model only, journal .npz optional. RTT-1a done 15 Dec 2026 (V6.59.1, a67a729): RV guidance and thrust steps compiled, worst 10 s window x100-x116 with 128-150 RVs. RTT-1 done 15 Dec 2026 (truth/stream.py, truth/shared.py, StreamSurfaces, Truth.readable guard; chunk_s 1 s kept, geometry prep per stream). RTT-2/3/4 done autonomously 15 Dec 2026 (user's call): RTT-2 batch path unchanged; RTT-3 sim/radar_run.StreamWorld, prepare/run(stream=True), PlayClock.limit, Player engine process on the stream (sim.stream.in_player true [D]), played on the stream = on the journal to its float32 geometry rounding; RTT-4 display = a second stream 600 s ahead shared in memory (SimView.grow_run / t_known, TRUTH LAG), on-screen check by the user pending. Found: RT-6 froze the Player above x10 (_grid_next, fixed e95822a). RTT-5 split by the user 15 Dec 2026: RTT-5a ownship manoeuvres live (propulsive or attitude; B1-B12 accepted, B3, B7 option c no acceleration bound), coded 15 Dec (truth/live_events.py, TruthStream.inject/cancel, engine commands, operator file v3, radar journal v9, Player panel OWNSHIP MANOEUVRES), 6 named tests passed, on-screen check by the user; then RTT-5a2 (3D node in the Player; N1-N8 + U1-U9 accepted 15 Dec, N1-N8 coded), THRUST-COUPLED (separate lot: thrust along the ship's engine axis, a model change), RTT-5b (RV launch injected, target a scenario object on a test path), then KVL.

State 17 Dec 2026: RTT-0..RTT-5b done (RTT-4 and the RTT-5a lots checked on screen 16 Dec; RTT-5b realised by the dynamic world DW-1..DW-5, endless play included); KVL-1..4 dropped, folded into the lots RV-0..RV-9 (RVs launched on targets of every source: truth, radar tracks, manual tracks later; Realtime_truth_specification.md 6.1), RV-0 framed and RV-1..RV-5 done 17 Dec 2026 (33a55c3), next RV-6; THRUST-COUPLED still to do. The data link (DL, UL, UL-CORR / KEEP / LEVEL, ORT-H) is in place and is what RV-3 consumes. RV-3 fixed in two passes on 17 Dec (V6.68.1, V6.68.2): TrackManager buffers the recent track states before engagement, the display look-ahead gets the supplier, RvPicture stores dated messages and selects the latest usable at t - lead_s, RvSource reads only the ownship's launch log (no truth target state or truth-based cut-off), and headless live events are injected when reached. Verified on TEST_MOON_MASS_RAID at 30 s and 75 s and headless (4 RVs guided on a track); the user's on-screen check is pending.

**Why:** the tool is heading to the game; precomputed truth and truth-fed guidance do not fit it.
**How to apply:** design real-time truth (stepper + history) before the KV launch; never use truth ids in operator-side guidance ([[radar-no-identity]]).
