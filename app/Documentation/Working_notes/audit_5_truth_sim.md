# Audit 5 — truth/ and sim/ (Radar Mission Player, real-time truth, RV feed)

Scope: truth/{stream,propagate,fast,live_events,shared,oracle,geometry,engine,ephemeris,attitude,rv_launch,rv_pointing,cells,rcs_truth,encounter,radar_drift,scenario}.py, sim/{live,fast_preview,preview,rv_link,radar_run,datalink,mission_plans,document,run}.py.
Method: code reading, grep and git log only. No test, profiling, app or script run. Gains are estimates from the code and the parameter file (sim.step_s = 0.1 s in the test scenarios, sim.log_step_s = 1 s, sim.checkpoint_s = 10 s, sim.stream.lead_s = 10 s, lookahead_s = 600 s, chunk_s = 1 s). Items marked **[?]** are uncertain and need checking before anyone acts on them.
Already done in RT-PERF (V1/V3 batched oracle states, per-instant caching of the oracle, rv_control compiled, etc.) is not proposed again.

Legend: severity H/M/L; "bit-equal" = the remedy keeps results identical to the bit; "rounding" = equal to rounding only.

---

## 1. Correctness

### C1 (H, [?] needs a targeted check) — RV guidance on a radar track depends on thread timing (Player not reproducible, Player ≠ headless)
- sim/rv_link.py:77-90 `RvPicture.state(tid, t)` takes the newest message with `t_s <= t - LEAD_S`. Nothing records how far the radar has published. If a message is missing, the RV silently uses an older one.
- In the Player, ui/common/radar_process.py:202 gives `rv_src.supply` to the world stream. Its worker thread (truth/stream.py:451-460) is kept `lead_s` ahead of `t_play`, and `set_play(target)` is called in `StreamWorld.allow` (sim/radar_run.py:288-293) **before** the engine runs to `target`. The radar pushes its messages only afterwards (radar/loop/player.py:466-467, in `_take`). So the worker can compute truth instants `t` with `t - LEAD_S` in `(eng.t, target]` before those messages exist. It then guides on an older message. Which message it uses depends on the race between the worker thread and the engine thread.
- Headless (sim/radar_run.py:508-535) is ordered differently: `world.ensure(t_stop)` first, with the stream only `lead_min_s + log_step` ahead, then the engine, then the push. It is consistent only while every engine stretch stays under `LEAD_S - lead_min_s - log_step` = 7 s.
- The same effect makes a rebuild (live event, seek) recompute the record between the checkpoint and `t_change` with a different message set than the first computation. The record **before** the injected event can then change for RVs already in flight, which contradicts the docstring of `TruthStream.inject` (stream.py:118-124). Those instants may already have been played by the radar.
- Remedy: RvPicture keeps a `covered_to` radar instant, advanced by the caller after each engine stretch's push. The stream's advance target is capped at `covered_to + LEAD_S` while a track-sourced RV is in flight. Equivalently, `supply()` returns "not ready" and the worker waits (TRUTH LAG) instead of extrapolating a stale message. This makes the truth reproducible (bit-equal between Player, headless and reruns) and it changes RV results against today's racy ones (intended).

### C2 (M) — The display's 600 s look-ahead guides its RVs on messages up to 590 s stale and never recomputes when the feed updates
- ui/common/radar_process.py:206-209: `look = TruthStream(...)`, `look.set_target_supply(rv_src.supply, rv_src.lost)`, worker `lead_s=lookahead_s` (600 s). Truth instants up to `t_play + 600` use the last message ≤ `t - 10 s`, extrapolated at constant velocity for up to about 590 s. The record is never rebuilt when newer messages or a "drop" arrive: `lost_deadline` is read once, so an RV in the look-ahead does not self-destruct.
- Effect: the PLN TRAJ / closest-approach view of track-guided RVs diverges from the world stream. The radar is not affected.
- Remedy (display only): stop the look stream's RV guidance at the feed horizon and draw the RV ballistically or not at all after it. Or rebuild the look stream from its checkpoint when the picture of an engaged track changes, rate-limited.

### C3 (M) — `Oracle.scoring` grows without bound in the Player
- truth/oracle.py:78, 145: every echo appends `(look_id, idx, body_id)`. Only the headless run writes it (sim/radar_run.py:688); the Player never reads or clears it (grep: no other consumer).
- Order of size: about 100 B per tuple. At 1 000 echoes per simulated second it grows about 360 MB per simulated hour. Played at x10–x100 this is a real leak in an endless play.
- Remedy: `Oracle(..., keep_scoring=False)` from radar_process, or a ring buffer. Bit-equal (the scoring has no effect on echoes or draws).

### C4 (M) — Memory grows without bound in an endless play (DW-5), and twice over (world and look streams)
- truth/propagate.py:1703-1704: a checkpoint every 10 s is appended forever (`self.checkpoints`). Each one holds 21 copied state arrays, about 40 floats per row, plus deep-copied flyer events and RNG states: about 0.35 MB per checkpoint at 1 000 rows, about 125 MB/h per stream.
- propagate.py:1487-1504 and stream.py:248-258: record and geometry arrays double without limit. The geometry stores about 25 fields per object per instant: about 0.2 KB per object per instant, about 0.7 GB/h at 1 000 objects, per stream.
- truth/shared.py:111-113: each doubling makes a new shared generation; three generations are alive at once during the swap.
- sim/rv_link.py:66 keeps every RV feed message for ever; radar_run.py:378 `StreamSurfaces.table` keeps one entry per record; stream.py:295/305 `cuts` grow on every seek.
- Remedy: thin old checkpoints (for example keep every 10th beyond 10 min; a seek there restores an older one and recomputes: bit-equal, just slower). Cap the display look-ahead record's past (it needs only `[t_play - trail, t_play + 600]`). Prune RvPicture messages older than `t_play - LEAD_S - margin` (bit-equal while `t` stays monotonic; a seek resets the picture). Decide on an hour/memory budget for endless plays (see memory "performance-risks").

### C5 (L-M) — `_AHEAD_SAID` with `AHEAD_MODE = "clamp"` in the display: repeated warnings, a set that keeps growing, a key that can be reused
- truth/propagate.py:447-457 keys "said once" by `id(truth.t_s)`. The display sets clamp mode (ui/common/radar_layer.py:402) and builds a new Truth view (new `t_s` slice) on each `truth_views()` call (radar_layer.py:447). So the warning is not "once per run" but once per view; the set grows; and recycled `id()`s can silence a real warning.
- Remedy: key by the shared record's base name and generation, or keep a module flag reset per play. Bit-equal.

### C6 (L) — Exception handling
- truth/stream.py:461: the worker stores `BaseException` in `self.error` and the thread ends. It is re-raised only in `StreamWorld.allow` (radar_run.py:294). The **look** worker's error (radar_process.py:209) is never checked; I found no reader of `look_w.error` **[?]**. A crash in the display's look-ahead then just freezes PLN TRAJ silently. Remedy: poll `look_w.error` in the turn loop and show it.
- sim/radar_run.py:412 and sim/mission_plans.py:372: `except Exception: pass` on cache reads (acceptable: they recompute; maybe log the reason).

### C7 (L, design flag) — Live launch on a truth body
- ui/common/launch_dialog.py:19-20 / truth/scenario.py:271-283: the live launch dialog still offers "the truth bodies (a plain name)" as targets. Such an RV is guided on the exact truth state (propagate.py:701-704, `rv_tgt` → truth row). This matches the RV-1/RV-5 spec ("targets of every source"), but in the game the operator gets perfect information. Confirm it is wanted (debug only?). Radar side is clean: no truth id reaches radar/loop/ (grep).

### C8 (L) — Smaller consistency points
- truth/stream.py:430: `StreamWorker.ensure` reads `stream.t_avail` without the lock while `_rebuild` may swap `self.sim`. Benign: `self.sim` is assigned only after `restore`.
- RvPicture is mutated from the engine thread (under `player._lock`) and read from the worker thread with no lock (rv_link.py:55-90). It is safe in CPython today (`insort`/`bisect` are single C calls) but fragile; a lock or copy-on-write list would make it explicit.
- propagate.py:1652 / 1385: `act.tobytes() + pn_on.tobytes()` builds the glue key every step. Fine, but `_glue = None` is also needed when `rv_ext` changes, which happens only at rebuild, so this is OK.

---

## 2. Performance

### P1 (H for Singer-heavy scenarios, bit-equal) — The Singer update is a Python loop per row per step
- propagate.py:1692-1695: `for i in self.sing`, one RNG call plus numpy per row per 0.1 s step. 1 000 Singer rows → 10 000 calls per simulated second, about 10–20 ms per simulated second; at x100 that is about 1–2 wall seconds per wall second, on **both** streams.
- Remedy: keep one Generator per row (seeding unchanged) but pre-draw blocks (`g.standard_normal((K, 3))`), consume them in order, and do the recurrence `f*a + s*sqrt(1-f²)*z` vectorised over rows (same element-wise IEEE operations). Bit-equal **if** one `standard_normal((K,3))` gives the same sequence as K calls of `standard_normal(3)`. That holds for numpy's Generator (sequential ziggurat fill) **[?] verify with a one-line test**. The checkpoint must then store the buffer offset together with the generator state.

### P2 (M-H, bit-equal) — Replaying Singer rows on a rebuild: O(k) Python per new row, under the worker lock
- propagate.py:1596-1604: a row added live (DW-1 object or group with Singer) replays `ck["k"]` steps one by one. At t = 3 600 s with dt 0.1 s that is 36 000 iterations per row, about 0.1 s per row; a live group of 50 decoys stalls about 5 s in **each** stream (world and look) while holding `worker.lock`.
- Remedy: same block draw as P1, and the recurrence in a small numba loop (same float operations, bit-equal), or the vectorised form across the new rows.

### P3 (M-H, bit-equal) — `engine.sky_at` builds a full per-object geometry (and `geometry_prep`) of every object for one instant
- truth/engine.py:134 `geo.geometry(sc, truth, [t])` with no `prep`. This runs `geometry_prep` (one `rm.target_for_sector` per object, RCS files, tumble draws: geometry.py:424-447) and every per-object field (RCS tables, blockage, occultation, body angles) only to use the **bodies** and the SOJ jammers.
- Called by `mission_at` (each real-time re-plan check: radar_run.py:452, RealTimePlans) and by `DriftMeter.sky_db` / `__init__` (radar_drift.py:42, 63; the `_Drift` thread of radar_process). With 1 000 objects this is tens of ms per call **[?] magnitude**.
- Remedy: compute the bodies' part on `{**sc, "objects": [], "groups": []}` with `_ship_only(truth)` (as `LazyGeometry._shadow_now` already does, geometry.py:770), and the jammers' direction and range for the SOJ rows only. Bit-equal: the bodies' fields are computed per instant from the ship row alone (geometry.py:532-558).

### P4 (M, bit-equal) — Geometry of the waypoint flyers: one Python call per flyer per instant, with an O(n) `index`
- geometry.py:586-589 and 665-669 (`_body_mats`) call `truth.attitude(oid, t)` per (flyer, instant). `Truth.attitude` does `self.att_ids.index(oid)` (propagate.py:520, linear), a `searchsorted`, a SLERP and `quat_to_matrix`: O(n_fly²) per instant. 1 000 flyers → about 20+ ms per record per stream.
- The oracle (oracle.py:273) pays the same `index` per echo.
- Remedy: (a) cache `{id: col}` on Truth (bit-equal); (b) vectorise through `_recorded_quats` on the flyers' columns (they are recorded in `att_q`). The element-wise SLERP there is the same formula as `att.slerp`, but `lin`/`sl` are computed for every element and `np.where` picks one. The values match `att.slerp` for the selected branch, but `sin(th)` in numpy vs `math` may differ in the last bit **[?]**: rounding, test it.

### P5 (M, bit-equal) — `LiveSim._record`: a Python loop over the waypoint flyers per record
- propagate.py:1516-1518: `flyers[i].quat()` → `frames.matrix_to_quat` per flyer per record, while the RVs already go through `fast.quats_of` (one call).
- Remedy: `fast.quats_of(self.fleet.M, ...)` on the fleet's matrices (the docstring of `quats_of` states the same operations as `matrix_to_quat`). Bit-equal if that is true **[?] check frames.matrix_to_quat**.

### P6 (M, display only) — The 600 s look-ahead stream computes the full radar geometry
- radar_process.py:206 `TruthStream(world.sc, with_geometry=True)`: every field (RCS from tables, blockage, el/az, body angles, occultation) for every object for 600 s ahead. The display reads RCS/aspect/masked/occultation only at the current record (sim_view.py:5916, 6359-6391, 7661-7679); the future part needs only range / dir_ship / exists.
- Remedy: a "kinematic" geometry mode for the look stream (range, range rate, dir_ship, exists, ship_m), with the radar fields taken from the world stream's geometry or computed on demand at the current record (as `LazyGeometry`). Display only, so no radar result changes.

### P7 (M, [?] to measure, bit-equal) — The stream geometry is computed one instant per call
- `sim.stream.chunk_s` = 1 s = 1 record, so `GeometryStream.update` → `geometry()` runs for one instant per call. The fixed cost per call (about 30 `np.full`, block loop, `truth()` rebuild with `rv_record()` Python per RV, `t_log[:j].copy()`: propagate.py:1724-1730) is paid about 100 times per wall second per stream at x100.
- Remedy: a larger chunk for the look worker (it is 600 s ahead; `StreamWorker(chunk_s=...)` already exists). Inside `geometry()`, replace the per-instant `states_at` / `ship_at.array_state` (geometry.py:532-539) with one `states_at_many` / `array_state_many` per block: bit-equal by RT-PERF V1's construction. Also have `GeometryStream.update` take the Truth views without `rv_record()` (a light `Truth` for geometry). Bit-equal.

### P8 (M, bit-equal) — RV target supplier called up to 4 times per instant
- Per step with track-sourced RVs: `_rv_control` (propagate.py:1087) at t, `_rk4_compiled` (1392) at t0 = t (same instant), `_pn_update` (1439, 1441) at t1 and at t0 (= the previous step's t1). Each call is Python (`RvSource.supply` → `bisect` with a key lambda → numpy). Without numba, `_accel` calls it once per RK stage (1309).
- Remedy: memoise `(kid, t) → state` inside one `step()` (and carry t1 over to the next step's t0). Bit-equal while the picture does not change mid-step (true once C1 is fixed).

### P9 (M) — The look-ahead and world streams propagate the same truth twice
- Both streams integrate every row (world: +10 s, look: +600 s). They differ only by RV feed consumption (C1/C2) and by events. For scenarios without track-guided RVs the world stream repeats work the look stream has done. A larger redesign: serve the world from the look stream's record when it is "final" (no feed dependence). Not bit-equal by default (the two records are produced separately), so **[?]**. Record only.

### P10 (L-M, bit-equal) — Rebuild overheads
- stream.py:156: `LiveSim(sc, third=old.third)` builds a full new run: `row_specs` (`rm.target_for_sector` per row, propagate.py:567), flyers, Fleet, the initial `_spawn` / `_record` into new arrays, and an initial `checkpoint()` (812). All of it is thrown away by `restore`. Then `geo.prep = None` reruns `geometry_prep`. Two streams per live event.
- Remedy: cache `target_for_sector` by (class, overrides) (an `lru_cache` like oracle.py:53-66), skip the initial checkpoint/record when a restore follows (a constructor flag). Bit-equal.

### P11 (L, bit-equal) — `UplinkSource.messages_to`, called every turn
- sim/datalink.py:116-118: `truth.ids.index(o)` per sender (O(n_senders × n_rows)) and `own_report` per sender on **every** call. Per period instant, `states_at` is run 3 times (`_exists(t)`, `_exists(t - period)`, then `states_at(t)`; lines 124-126), and `_exists(t - period)` repeats the previous iteration's `here`.
- Remedy: a `{id: row}` dict cached on `truth.ids` identity; reuse `here` as the next `before`; one `states_at_many` over the instants of the call. Bit-equal (`states_at_many` is batch-invariant).

### P12 (L) — Smaller items
- oracle.py:102-104 `_record`: `np.interp(t, ts, np.arange(len(ts)))` allocates O(n_records) per instant (the record grows in an endless play). Replace it with `searchsorted` plus a nearest choice; keep `rint`'s half-to-even on ties for bit-equality. Also in sim_view.py:3482.
- propagate.py:921: `mine = np.array([r.launch ... for r in self.rows])` per ownship RV spawn: O(n_rows) Python per RV (salvos of 16). Precompute an `own_rv` mask at init. Bit-equal.
- propagate.py:1554: `checkpoint_before` rebuilds `ts` from the list on every call. Trivial.
- truth/rcs_truth.py:160 `table` `lru_cache(maxsize=16)`: thrashes if a scenario uses more than 16 RCS models **[?]**.
- radar_drift.py:58: `rm.t_sys_with_rise` called per direction in a list comprehension.

### Numba review (truth/fast.py, sim/fast_preview.py)
- Every kernel uses `cache=True, nogil=True` (fast.py:46-52), fast_preview reuses `_jit`, and `warm_up()` (stream.py:343-356) runs the serial and parallel variants. No object-mode fallback seen (`njit` only), and no Python objects inside kernels.
- Allocation in hot kernels: `gravity`/`gravity_par` allocate `a` (fast.py:169, 183) at each of the 4 RK stages per step; `slew`/`_expm`/`_cross`/`nose_goal` allocate small arrays per call (per RV, per flyer, per sub-step). Passing a preallocated `out` to `gravity` inside `rk4_step` would remove 4 allocations per step (bit-equal). The small 3-vectors could become scalar tuples (bit-equal if the operation order is kept; L gain).
- `rk4_step` calls `gravity_par` (parallel=True) from a non-parallel njit function. This works, but the parallel dispatcher runs once per stage (4 thread-pool entries per step). A `prange` over rows inside a dedicated `rk4_step_par` would enter the pool once **[?] gain to measure**.
- Integer dtypes: `np.array(list, int)` (propagate.py:698, 746, 738, 766) is int32 on Windows with numpy < 2. Kernels then compile int32 specialisations next to int64 ones (`rows_act` from `flatnonzero`). This is not a recompile per call (each site is consistent), but `warm_up` covers them only because the warm-up scenario follows the same paths **[?]**. Use `np.int64` explicitly.

---

## 3. Obsolete / dead code (caller evidence by grep, legacy/ excluded)

| Item | Where | Callers | Status |
|---|---|---|---|
| `sim/live.py` (first_change, affected_rows, resume: L3 editor edits) | whole module | tests/test_sim.py only | **test-only** (the stream's `_rebuild` + live_events replaced it; memory "L2-L3 unused by the UI") |
| `mission_plans.instant_at`, `mission_plans.next_after` | sim/mission_plans.py:543, 550 | none (the radar_run/replan `next_after` belong to other classes) | **dead everywhere** |
| `live_events.first_t` | truth/live_events.py:340 | none | **dead everywhere** |
| `LiveSim.rv_compiled = False` path (per-RV numpy loop) | propagate.py:1101-1158 | toggled only in tests/test_sim.py | test-only reference |
| Numpy fallbacks when `sim.use_numba` false (Body.accel, ThirdBodies.accel, _accel's numpy PN, Flyer.step numpy, _pn_update numpy, _impacts numpy) | propagate.py:218-256, 1260-1327, 1446-1484; attitude.py:412-430 | only when numba is missing; the parameter is locked true | reference/fallback (keep or move to tests) |
| `stream.checkpoint_t` | stream.py:191 | tests only | test-only |
| `shared.probe` | shared.py:235 | tests only | test-only (by design: task 7 test) |
| `ephemeris.satellite_icrf_km` (outside body_icrf_km), `rcs_truth.Table.sigma_m2` direct use, `rv_launch.max_resultant_mps2` | | tests only (sigma_m2 also used internally) | test-only API |
| `Setup.replanner` branches `PrecomputedPlans` / `BackgroundReplanner`, `light_online` | radar_run.py:86-97 | Player: unreachable while `sim.stream.in_player` = true (radar_process.py:161-164 forces "realtime"); used by headless `--model plans/light`, Mission Preparation and the in_player=false fallback | **used only by headless / fallback** |
| Journal path (`engine.load_journal`, `srun.run`, `_surfaces_at_fn`) | radar_run.py:153-158, 342-361 | headless without `--stream`, mission_plans.World, Scenario Editor (sim_view, scenario_link), player_window | **pre-real-time path, used by headless / Editor / Mission Preparation** |
| `sim/preview.py`, `sim/fast_preview.py`, `fast.pn_step`, `propagate.preview_path` / `view_third_bodies` / `coast`, `geometry.LazyGeometry` | | Scenario Editor (sim_view, scenario_link, maneuver_node) | Editor-only |
| `truth/encounter.py` | | sim_view (both apps) + tests | live |
| The Player's model menu "Mission plans / RULES LIGHT online" | ui/gui/player_window.py:41 | ignored with in_player = true (only a notice) | UI leftover (outside scope) |
| KVL leftovers | grep "KVL" in scope | none found | clean |

Stale documentation (L):
- stream.py:27 "Task 1 of RTT-1: in the caller's thread, no worker yet (task 3), no shared memory yet (task 7)" is false now.
- propagate.py:58 and rv_link.py:8, 56: "World.set_target_supply" (there is no class World; it is LiveSim / TruthStream).
- propagate.py:189 "(2, 3) positions" (it is (n_bodies, 3)).

---

## 4. Constants buried in code (rule 13: system values belong in radar_system.toml)

| Constant | File:line | Nature | Severity |
|---|---|---|---|
| `ROWS = 16`, `STACK = 4`, `BOOSTED = 2`, `DEFAULT_K_PLUS_ROWS = 8`, `PACK_COLS, PACK_ROWS = 4, 2` | truth/cells.py:26-33 | ship VLS design (user decisions of 16 Dec 2026) | **M** — system values, should be in a [ship.vls] section |
| `THIRD_BODY_STEP_S = 60.0` | propagate.py:115 | numerical model (ephemeris grid; changes results) | M |
| `BURN_SUBSTEPS = 20` | propagate.py:104 | node preview resolution | L (tool) |
| `_PLANET_J2` (Mars..Neptune) | ephemeris.py:258 | physical data next to [sim.planets], which already has j2: **duplicate source that disagrees** (code Jupiter 1.4696e-2 vs toml 0.014736; Mars 1.956e-3 vs 1.96045e-3; Saturn 1.6291e-2 vs 0.016298). Only Jupiter is used (Io/Europa apsis sense, ephemeris.py:281). Read P.get('sim.planets.jupiter')['j2']: changes the moons' phase to rounding, probably not the chosen sense | M |
| `T2050 = 0.5` (moons' pole epoch) | scenario.py:130 | model epoch | L |
| `h = 30.0` s (bodies' velocity central difference) | engine.py:142 | numerical | L |
| `PREVIEW_STEP_S, BURN_STEP_S, FINE_STEP_S, PN_SHARE, HALF, RECORD_MIN_S, TIDE_MIN_KM` | sim/preview.py:45-52 | Editor tool settings marked (D) | L (tool.editor) |
| `PREFILTER_MARGIN 1.2, PREFILTER_ABS_DEG 0.5, PREFILTER_POS_KM 1.0, PREP_CHUNK` | oracle.py:47-50 | speed only (exact test follows) | L |
| `GEO_CHUNK 256`, `SHADOW_SAMPLES 120` | geometry.py:253, 699 | memory/speed | L |
| `_KEEP_GENS = 2` | shared.py:30 | infra | L |
| Seeds (`SEED_*`, 400000/500000/600000) | several | stream identifiers | OK (not system values) |

---

## 5. Suggested order (highest value per effort)
1. C1, together with P8: feed horizon gating (correctness and determinism of RV guidance; makes reruns bit-equal).
2. C3: stop the scoring growth in the Player (one line, bit-equal).
3. P1 + P2: Singer block draws and vectorised update (bit-equal after a one-line RNG sequence check).
4. P3: sky_at on bodies only (bit-equal).
5. C4: checkpoint thinning and look-ahead record cap for endless plays.
6. P6/P7: look-stream geometry lighter and in larger chunks (display only / bit-equal).
7. P4/P5: flyer attitudes vectorised (index dict first, bit-equal).
8. cells.py constants into the toml; `_PLANET_J2` replaced by [sim.planets].j2 (the two disagree).
