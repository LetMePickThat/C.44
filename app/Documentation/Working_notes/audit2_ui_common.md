# Audit pass 2 — ui/common/ (read-only), 18 December 2026

Scope: app/ui/common/*.py and ui/common/simview/ (25.6k lines). Method: code reading, grep, git diff / log only; nothing run.
Depth: read in full radar_process.py, radar_layer.py, main_window.py, camera_util.py (hub + turntable), simview/{workers,editor,
radar_view,playback,data_boxes}.py, calc_process.py, params_window.py; read in part sim_view.py (770-1530), view3d.py (380-1000),
radar_draw.py (150-515), prep_tab / scene_view / results_tab / timeline_window / profile_tab / scenario_link (lifecycle spots by grep).
NOT read (so not covered): radar_schematic.py, controls.py (except busy), cells_panel, sky, picking, symbols, paths_rings, volume_layer,
celestial*, info_text, maneuver_node, live_events_panel logic, launch_dialog, most of prep_tab / scene_view / results_tab bodies.
Delta vs previous pass: `git diff afcdba4..HEAD -- ui/` is empty (2543995 touched nothing in ui/); the only change since is the uncommitted
radar_process.py diff (section 3).

## 1. Leftovers of the previous pass (fix_A2 / B2 / C2 / Z)

| item | status |
|---|---|
| prep_tab `self.locked`, `lbl_locked`, `_edit_widgets`, `_delete_sector_unlocked` | GONE (grep: no hit in ui/) |
| QSS class `caution_banner` (theme) | GONE (no hit in ui/) |
| tests/test_physics imports of sim.datalink / sim.rv_link | applied by fix B2 (not re-checked here: tests out of scope) |
| tools/gen_param_trace.py UI_READERS path | fixed (`ui/common/simview/texts.py`) |
| main_window "OptimizeWorker/MissionPlansWorker" | gone, `CalcWorker` only; tools/sinc/exact_workfile.py docstring not checked |
| view_notice observer on renderer | moved to the hub (view_notice.py:~87) but see N2 below (actors lost on `plotter.clear()`) |
| stale `gui/...` paths in comments | STILL PRESENT: main_window.py:91 (`gui/calc_progress.CalcProgress`), scene_view.py:626 and :648 (`gui/scenario_link.ScenarioLink`) → `ui/common/...` (L) |
| deferred: Polish event moved into `Style.polish` (theme patch) | not in ui/common; not checked |
| open question perf_log default true / C1 pause menu "loaded" | decided 18 Dec (kept); see N14 for a side effect |
| test_sim_view_offscreen (truth side) | not re-run, out of scope |

## 2. New findings (severity H/M/L; [?] = not verified by running)

### Crash / lost-work class

**N1 (H [?]) Closing a Results tab, the Timeline window, or the whole window while a QThread child runs aborts the process.**
- main_window.py:597-623 `_on_tab_close_requested` does `tab.view.close_views(); tab.deleteLater()` with no check of the tab's workers.
  results_tab.py:531 `VerifyWorker(self.mission, a, self)` and :545 `MonteCarloWorker(self.mission, self)` are QThreads parented to the tab;
  timeline_window.py:278 `ReplayWorker(..., self)` (a ~1.5 min replay in a ProcessPoolExecutor) is parented to the window;
  prep_tab.py:2146 `RedundancyWorker(..., self)` is parented to PrepTab and is never waited for (main_window.closeEvent:635-648 only checks
  `calculation_running()` = CalcWorker, and calls `profile.close_worker()`).
- Scenario: start Monte-Carlo (minutes), close the Results tab (or the app) → the QThread is destroyed while running →
  "QThread: Destroyed while thread is still running" → qFatal abort (also on app exit with a redundancy check in flight).
  Monte-Carlo cancellation is cooperative at its next progress call only; VerifyWorker/ReplayWorker/RedundancyWorker have no cancel at all.
- Remedy: in `_on_tab_close_requested`/`closeEvent` refuse (message like the CalcWorker one) or cancel+`wait()` every worker of the tab
  (`tab.busy()` helper); parent the workers to nothing and keep them in a module set like `_PreviewWorker` (`_WORKERS`) so a destroyed owner
  can never destroy a running thread. Same for ReplayWorker (window closed during replay).

**N2 (H [?]) Player: an engine-process failure after "ready" can be silent (UI "preparing" / stale pace badge forever).**
- radar_process.py:586-588 catches exceptions only around the command / tick block; everything from line 589 to 657 (data building, `drain_export`,
  `beams_started`, `player.rates()`…, `retake_look`, `_truth_lists`) is outside that try. The deliberate
  `raise RuntimeError("look-ahead stream: ...")` at :610 (audit-5 C6's check) is in that unprotected zone → it leaves `run()` through
  `finally`, `main_entry` puts `("exit",)` and `os._exit(0)`. No `("error", text)` is ever sent.
- radar_layer.py:310-311 handles "exit" only by `_ready=False`; `_error` stays None, `_proc` stays set →
  `preparing` (radar_layer.py:316) becomes True again (proc not None, not ready, no error), `active` False, `error()` None.
  sim_view `_show_pace` (playback.py:162-168) is only called when `active`, so the badge freezes; playback silently continues truth-only.
- Remedy: widen the `try` to the whole body of the loop (or wrap `run()` in `main_entry` with `except BaseException as e: send("error", ...)`
  before the finally); in `_pump` on "exit" with `_error is None` set `_error = "the radar process ended"`.

**N3 (M) `MainWindow._run` can leave the fast estimate paused forever.** main_window.py:311 `background.pause_estimate(True)` and :312 run
before `open(pfile, "w")` at :319 and before the worker starts. If `open` raises (read-only mission folder, locked file) the exception escapes the slot:
estimate stays paused, `_progress_dlg` stays shown, no worker. Remedy: do the file open first / try-finally calling `_resume_estimate()`. Same ordering risk in `_run_mission_plans` (`prep.save()` is before; ok).

**N4 (M) scenario_link.py:~170-180 `loop.exec_()` waits on `proc.finished` only.** If `sim.run` cannot start (bad `sys.executable`, AV block) QProcess emits
`errorOccurred(FailedToStart)` and never `finished` → nested event loop never exits, UI frozen behind a modal progress dialog (cancel → `proc.kill` does nothing on an unstarted process). Remedy: connect `errorOccurred` to `loop.quit`, then treat as failure. Same in simview/editor.py `run_journal` (status stuck at "starting..."; milder: no nested loop).

### Display correctness

**N5 (M [?]) ViewNotice actors are removed by `plotter.clear()`.** sim_view.py:1352-1358 builds the notice once (`_add_waiting`, from `_build_plotter`);
view_notice.py adds its 5 actors with `renderer.AddViewProp`. `_rebuild` → `_clear_keeping`/`p.clear()` (sim_view.py:1153-1175; pyvista `Renderer.clear()` ends with `RemoveAllViewProps`,
and the keep path removes every prop not in `kept`) drops them. `_rebuild` re-creates the FPS counter ("the clear took it away", :1101) but not the notice. After the first scenario
is shown, `notice_busy(True)` (radar_view.py:35, a second open / Tools > Radar model change, player_window.py:264/276) sets state on actors that are no longer in the renderer: no
"loading" notice. Remedy: re-add `notice._actors` in `_rebuild` (or `_add_waiting()` anew, disposing the old hub callback), or put them in a layer not touched by clear. [?] depends on whether the user's on-screen check of 13 Dec only covered the first load.

**N6 (M [?]) radar_draw.py:329-331 trail history reset every frame when a track estimate is newer than the shown instant.** `h["t"][-1] > t_now + 1e-6` clears all histories. The code just above (:158-172) says "the engine's step may end before or after" the shown instant, i.e. `t_s > t_now` can be normal (paused / scrubbed back / radar.t read before the display's t). Then TRK TRLS never accumulate. Verify with a play at x1 with trails on; remedy: reset only on `t_now < previous t_now - eps` (a real backward jump; `_radar_jumped` already does it on seek) rather than comparing estimate times.

**N7 (L) `radar_draw._draw_track_trails` keeps updating `_trk_hist` (attitude + rows per new estimate per track per frame, :336-348) even when TRK TRLS is off** (the `cb_trails` test is at :363, after the work). Remedy: return early (and clear hist) when off.

**N8 (L) data_boxes.py:173-205 `_cpa_all` cost is O(remaining records × objects) per record step**, because the cache key is `(_rec_key(), k0)`: it is recomputed whenever k0 moves (each record at x100) and, on a live record, whenever `grow_run` changes `_rec_key` (every 500 ms). On a 1e5-s scenario (1 s log step) with ~1000 objects that is 1e8 elements per recompute, run from `_box_texts` each frame when full data boxes are shown. Remedy: one reverse running-argmin per record growth (suffix minimum of `range_km`), then O(N) per frame. [?] magnitude.

**N9 (L) view3d.SymbolLayer._dots (view3d.py:707-722) builds a new PolyData + actor every call** (every frame while a symbol set is missing / unresolved rows exist): `add_mesh(name=...)` replaces the actor. Remedy: update points/colours in place when the count is unchanged, like `set` does for billboards. Only in the "missing symbol file" path.

**N10 (L) simview `_surface` cache key uses `id(faces)` (sim_view.py:946,956).** `id()` reuse after the array is freed could make a different topology look identical. In practice the faces come from `_cone_topo` (kept) and `_di_unit` (kept), so harmless today; remedy: key on a tuple of (n, k) or a version counter. Same pattern: prep_tab `_redundancy: Dict[int, Finding]` keyed by `id(sector dict)` (prep_tab.py:205, 2113, 2146): a mission replaced by Open/Undo can alias freed ids until the next check (L).

### Leaks / unbounded growth

**N11 (M [?]) SimView registers VTK observers with strong references to `self` and never removes them** (no `RemoveObserver` anywhere in ui/common):
sim_view.py:526 `AddObserver("LeftButtonPressEvent", self._on_click)`, :530-531 (`_on_box_move`, `_on_box_release`), :552 (`EndEvent` lambda), :555 (camera `ModifiedEvent` lambda → `self._on_camera`),
scene_view.py:637 (camera `ModifiedEvent` → `self._scn_place`), :1759 (`_on_label_press`), maneuver_node.py:432. The C++ object holds the Python callable which holds the view which holds the plotter: a cycle the Python GC cannot see through VTK, so a closed Player / Scenario Editor / Results view (and its meshes, textures, 50 body actors) may never be freed. The previous pass fixed the renderer-StartEvent observers via the hub; these remain. Remedy: wrap callbacks in a weak-method proxy (like `_before_render`) or remove the tags in `stop_background()` / `close_views()`. Low impact for one long-lived Player; real for repeated Open in the Scenario Editor / Results tabs.

**N12 (L) main_window.py:321, 327, 362: each calculation creates a new `QTimer(self)` and `CalcWorker(..., self)` that are never `deleteLater()`'d** (parent = window). Slow accumulation per run, plus finished QThreads kept. Remedy: `worker.finished.connect(worker.deleteLater)`; reuse one timer.

**N13 (L) radar_layer._Mirror.status** (radar_layer.py:107-108): trimmed only above 200 000 entries with literals 200000 / 100000 (rule 13: constants in code, [D]-display only, but not in radar_system.toml). `self.status` holds one entry per job id for the whole play (`plots_shown` needs it only for the plots still persisting). Remedy: drop statuses of plots older than PERSIST_S together with `plots` (they are already popped from `plots` at :126-127), keep the cap as a toml key.

**N14 (L) player_perf.PerfLog writes `<work file>.player_perf.txt` next to the mission, unbounded** (≈25 sections × 1 line per wall second ≈ 7 MB/h; truncated only at the next `activate`). It contradicts the stated M8 rule ("the Player never writes next to the mission", radar_process.py docstring) and is why git status shows 8 untracked `scenarios/*.player_perf.txt`. The user kept `perf_log = true` on 18 Dec (decision), so: at least write under `cache_path("ui", ...)` or add a size cap / `.git/info/exclude` entry (rule 7: local exclusions go there).

### Smaller / hygiene

- **N15 (L)** params_window.py:206 `open(path, "w")` writes radar_system.toml in place (non-atomic: a crash mid-write truncates the central parameter file), from the text read when the dialog opened (:35: an external edit / git pull meanwhile is silently overwritten). Remedy: re-read and compare before saving; write temp + `os.replace`. Also Esc on the dialog calls `reject()` (no `closeEvent`) so unsaved edits are dropped without the Save/Discard question (:225-243).
- **N16 (L)** simview/constants.py:31 `SPEEDS = (1, 10, 100, 1000, 10000, 100000)` hard-coded while the RMP's list is `tool.display.pmiss_play_speeds` and the radar's `tool.loop.play_speeds` (rule 13). Also hard-coded display values in function bodies: camera_util.set_default_camera (r = 5.5, 24°, -58°, 0.12, clipping 0.05/50), view3d BILLBOARD etc. These are display tuning ([D]), same class as the 57 keys moved on 17 Dec, so only the speeds are a real inconsistency.
- **N17 (L)** main_window.py:98-99 and 100-102: `results_reopened` lambdas reference `self.profile` created later (:135) — safe only because signals fire after __init__; fragile ordering. `FRAME_MARGIN = (16, 48)` literal (display).
- **N18 (L)** editor.py `_stop_calc` `proc.waitForFinished(2000)` blocks the GUI thread up to 2 s after `kill()` (a killed process normally finishes at once; fine but a hung child freezes the editor). `_PreviewWorker.stop()` `wait()` (workers.py:46) blocks until the current preview ends (0.4 s+) at window close.
- **N19 (L)** radar_layer._pump :301-302: `QTimer.singleShot(0, lambda info=m[1]: self._on_ready(info))` — a "ready" posted by an old process can run after `deactivate(); activate()` of a new one in the same event-loop turn (only `_proc is None` is tested), applying the old process's info to the new run. Tag the message with the process / generation. (window of one event-loop turn; L)
- **N20 (L)** `_Drift` thread (radar_process.py:203-229) reads `player.recent_looks()` and `clock.t` from a second thread while the engine thread mutates the player; no lock visible from here. Check `recent_looks` is copy-safe [?]. Also after one exception the thread ends for good (drift box then shows the error forever; fine, said).
- **N21 (L)** radar_process.py:339-340: `world.start_worker()` starts the stream worker **before** `world.worker.cap_fn = rv_src.feed_horizon` is assigned (a small race: the first chunk may be computed without the gate). With `covered_to = 0` and no engaged RV at that instant the gate would return None anyway, so benign today; but for `t0_s > 0` plus RVs engaged at the start (a seek-resume of a saved state) order them: set `cap_fn` before `start()` (StreamWorker is constructed inside `start_worker`, so pass it as a parameter).

## 3. Review of the uncommitted diff (ui/common/radar_process.py)

Two hunks:
1. `world.worker.cap_fn = rv_src.feed_horizon` after `world.start_worker()` — see N21 (ordering, benign). Matches truth/stream.py's new `StreamWorker.cap_fn` and `target` property. The headless side (sim/radar_run.py) uses `world.rv_feed` instead; the Player does **not** set `world.rv_feed`, so `StreamWorld.ensure()` is never gated in the Player — only the worker thread is. OK as long as nothing in the Player calls `ensure()` (grep: `allow()` is used). Consistency note only.
2. Seek: `clock.seek(...)` moved BEFORE `world.seek` / `look_w.seek` / `ship_events()` (stale feed picture reset first, then the streams recomputed), and the `else:` branch added for `world is None`. Logic is right for audit-5 C1. Points to check:
   - `clock.seek` is called with the unclamped target while `world.seek(min(seek, duration))` clamps: pre-existing, but now the clock's seek runs against a world still at the old position; `clock.limit = world.allow` is only consulted at the next `tick()`, after `world.seek`, so no read of the stale world between them. [?] confirm PlayClock.seek does not call `limit`.
   - `rv_dirty[0] = None` and `trk_enc.reset()` stay after the world seek: a feed message pushed by `clock.seek`'s engine restart (none: restart empties) cannot set rv_dirty in between. OK.
   - `RvSource.reset(t0)` now also sets `covered_to = t0` (rv_link.py diff) and `RadarPlayer.restart` passes it: after a seek BACK, `covered_to` drops and `feed_horizon()` caps the truth at `t0 + LEAD_S` while a track-sourced RV is engaged → the world stream is held (TRUTH LAG) until the radar re-publishes: intended; after a seek FORWARD with an engaged RV the truth waits for the engine to reach it (it restarts empty, RV engaged? `engaged(covered_to)` reads the launch log of the ownship, so True) — the radar must therefore re-acquire the track before the truth moves: by design per docstring ("a seek forward: nothing new to publish before the engine reaches it again").
   - Not in the diff but exposed by it: **N2** (an exception in the unprotected data-building zone kills the process without a message) is more likely now that `cap_fn` runs `rv_src.engaged()` (reads `world.stream.sc` under no lock) in the worker thread; keep that call exception-safe.
   - `feed_horizon` is evaluated from the worker thread on every `target` read (`engaged(covered_to)` → `_track_launches` scans the launch log): cost per worker loop iteration, fine; thread-safety relies on `stream.sc` being replaced atomically on inject [?].
No other change in the diff touches ui/common.

## 4. Positive checks (no finding)
- RenderHub (camera_util.py:89-151): weakref'd, failing callbacks isolated, removal idempotent; labels use `weakref.finalize` correctly. No Qt thread-affinity violation found: every worker (`CalcWorker`, `_PreviewWorker`, `ProfileWorker`, `RedundancyWorker`, `MonteCarloWorker`, `VerifyWorker`, `ReplayWorker`) only emits signals; GUI work stays in slots (queued connections, receivers are GUI-thread QObjects). `_finish_process` thread touches queues and processes only.
- RadarLayer._Mirror, TrackEncoder/Decoder consistency on seek (encoder reset in the engine, new `_Mirror()` in `seek`, stale-seq turns dropped).
- Dynamic actor names (`DYN + ...`) are bounded (identity / class / band / file), `_cone_topo` capped at 64, `_ORBIT` caches keyed per body, lru caches bounded by the asset set, `_trk_hist` trimmed by DUR.

## 5. Suggested order
1. N2 (silent engine death) and N1 (QThread destroyed while running): both are one-screen fixes with user-visible crashes.
2. N5, N6 (check on screen), N4, N3.
3. N11 (observer cycles), N14 / N15 hygiene; the rest as a batch.
