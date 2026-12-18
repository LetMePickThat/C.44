# Fix Z -- integration of fixes A, B, C, D, F (17 December 2026)

Nothing was run (no test, no app, no import of the project): only `python -m py_compile` (66 changed / new .py files:
all compile) and `python -m pyflakes` compared with HEAD (no new warning from the integration; the only "new" one is
radar/plan/optimizer.py "redefinition of unused 'redundancy'", Fix F's known false positive, its line number moved).
No git write. Line endings kept per file (edits written with each file's own EOL; radar_system.toml CRLF kept).
Nothing under truth/ or sim/ was touched.

## 1. radar_system.toml

Format: [tool.display] itself holds bare `key = value   # comment` entries, so the A, C and D-display keys were written
in that form (comment = the report's source text + [unit, status, date]); [tool.display.sim] (new), [tool.display.rt]
and [tool.loop] use the { value, unit, status, source, date } form of their neighbours, the reports' lines verbatim.

Added (57 keys), removed (1):
- [tool.display], after status_lag_warn_s (Fix A): perf_log = true, live_draft_lead_s = 60.0
- [tool.display], at the end of the table, before the identity colours comment (Fix C, 29): mouse_click_drag_px,
  mouse_turn_tick_ms, mouse_turn_rest_px, pmiss_play_speeds, pmiss_play_heavy_s, pmiss_play_tick_ms, pmiss_scenario_pick,
  pmiss_scenario_arc_deg, view_ui_scales, view_symbol_px, view_resize_min_px, view_angle_deg, sim_node_ring_f,
  sim_node_handle_f, sim_node_mark_f, sim_node_pull_f, sim_node_pick_pad_px, sim_node_back_cos, sim_node_back_dim,
  sim_node_back_size, sim_node_tick_ms, sim_node_box_right_f, sim_node_box_up_f, sim_node_icon_sign, sky_star_size_px,
  sky_size_classes, sky_faint, status_trend_s, status_trend_points
- [tool.display], same place (Fix D, 2): radar_box_period_s, radar_drift_period_s
- [tool.display.sim] NEW section, before the Volume hold block (Fix B, 11): alert_color, plot_size_px,
  confirmed_size_px, track_size_px, volume_grey, plan_mark_color, conf_look_color, radar_box_period_s, played_refresh_s,
  min_idle_ms, path_stride_regrow
- [tool.display.rt], after library_positions_span (Fix F): library_mem_max = 64; radar/rt/library.py now reads it
  (MEM_MAX_LIBRARIES = int(P.get(_T + "library_mem_max")), the "module constant until then" sentence dropped).
- [tool.loop], after played_rr_window_s (Fix D, 7): rate_window_s, track_window_s, beam_keep_s, recent_looks_max,
  pace_window_s, track_vr_open_sigma_kmps, cal_processing_cost
- REMOVED: [tool.display] sim_auto_max_cells (no reader left; still named in Decision_journal / radar-roadmap history
  and in the generated Documentation/reference/Parameter_traceability.md, refreshed by tools/gen_param_trace.py).

Duplicates / existing keys: none (checked with tomllib before writing). Note: tool.display.radar_box_period_s (Fix D,
engine process send period) and tool.display.sim.radar_box_period_s (Fix B, RADAR STATUS refresh in sim_view) are two
different keys, both 0.25 s, both read.

Values vs the former code literals (git diff): all equal, except
- **tool.display.mouse_turn_tick_ms = 16 (former TURN_TICK_MS = 8)**: the one change Fix C was asked to make (audit P1).
- tool.display.sim.path_stride_regrow = 1.25: new value (no former literal; the stride was recomputed every refresh).

**Stamp warning (user decision before the commit):** [tool.loop] is inside infra.params.values_stamp (only meta.,
ownship., datalink., tool.cli., tool.display. are skipped). Adding the 7 Fix D keys there changes the values stamp, so
every cache keyed on it (cost profiles, recalibrations, time profiles, flight plans, stored mission plans) is seen as
stale and recomputed. The file's convention so far ([tool.display.rt], plan_reuse, track_cost) was to keep new keys
under tool.display precisely to avoid this. Placed as Fix D asked; to avoid the stamp change, move the 7 keys to a
tool.display sub-section and change their 3 readers (radar/loop/player.py, track.py, live_load.py). Every toml edit also
invalidates the cached test cases (testbench fingerprint, ~70 min).

## 2. Static key check

scratchpad check_keys.py (ast + tomllib, no import): every P.get / P.meta / P.section key literal (and NAME + "literal"
with a module-level string constant) in the 65 changed / new .py files: 325 keys checked, 0 missing.
Built dynamically, not checked (all pre-existing lines): radar/plan/scheduler.py:41-47 (_S / _TS prefixes not plain
constants), ui/common/sim_view.py:219 f"tool.display.radar_{k}", :359 P.section(f"tool.display.view_{mode}"),
:374 f"sim.planets.{k}"; tests/test_sim.py:1223, 1356, 1357, 2617, 3167, 3202.
tests/test_physics.py::test_every_parameter_is_read_by_the_code now also imports ui.common.live_events_panel,
ui.common.radar_process and radar.loop.live_load (they read live_draft_lead_s, radar_box/drift_period_s and
cal_processing_cost at import and nothing else in the test imported them); the other new keys are read by modules the
test already imports (sim_view -> view3d -> camera_util / sky, player_perf; main_window -> prep_tab -> scene_view;
radar_schematic, maneuver_node, radar.loop.player / track, the VolumeLibrary built).

## 3. Cross-owner patches

Applied as given:
- Fix A 4.1 radar_layer: imports new_log; self.perf = new_log(...) (None when perf_log is off). PerfLog kept (annotation).
- Fix A 4.2 radar_process: `from ui.common.player_perf import ENABLED as PERF_ON, Timed`; `ev = _Events() if PERF_ON
  else None` (Timed(None, ...) is a no-op), rows taken only when ev exists, engine.sleep added only when ev exists.
- Fix A 4.3 tests/test_physics.py: live_events_panel import (+ radar_process, live_load, see section 2).
- Fix A 4.4 main.py: duplicate functions removed, imports install_error_dialog / prefer_high_performance_gpu /
  set_app_id from ui/common/app_boot.py, set_app_id(APP_ID). ADAPTED: ERROR_LOG not re-exported (no reader anywhere,
  and pyflakes ignores noqa).
- Fix A 4.5 scenario_tool.py: imports from app_boot, local set_app_id deleted, set_app_id(APP_ID).
- Fix A 4.6 ui/gui/scenario_window.py: look.py import; keys_on_column without bar; C1: title_changed also calls a new
  ScenarioWindow._set_pause_loaded(name) -> chrome.set_loaded(self, name) (the editor never goes back to "no file").
- Fix A 4.7 view3d.py / profile_tab.py: no font argument; the ignored _fm parameters of controls.std_key_size /
  sub_key_w removed (no other caller with an argument; legacy/ not checked, frozen).
- Fix A 4.8 prep_tab.set_locked deleted (no caller anywhere); module docstring updated. Left: the rest of the former
  lock (self.locked always False, lbl_locked, _edit_widgets and the "if self.locked" tests): dead, for a later pass.
- Fix A 4.9 Documentation/game_ui/Cells_panel.md section 7 and Cells_panel_handoff.md: set_cells(inv) named,
  set_state / set_count said removed.
- Fix B 1 tests/test_sim.py::test_scenario_tab_layout: the two bt_prop asserts replaced by `not hasattr(tab.preview,
  "bt_prop")`.
- Fix B 2 tests/test_sim.py::test_tactical_display_mode: sym_trk_multi_pending_RV.png, sym_trk_frame_hostile.png,
  mt_n_trk_pending, sym_trk_pending_RV.png (the link and truth symbol names elsewhere unchanged: tags "link_" / none).
- Fix B 3 test_track_trails_smoothed_and_decimated: states_at_many patched as given (the test never read h["grid"]).
- Fix B 4 (optional) player_window._grow_truth: grow_run(truth, g, key=("epoch", int(h["epoch"]))) with the header
  already read there.
- Fix B 5 / Fix C dispose: view3d InfoBox.dispose (RemoveViewProp in try), LineLabels.dispose (clear() in try, items
  dropped on failure), Labels.dispose (actor None guarded) tolerate actors already removed / a closed plotter.
- Fix C sim_view: _box_anchor on cu.camera_basis / cu.world_per_px (same formula, display only); scene_view no longer
  imported by sim_view: cu.set_default_camera, PLAY_HEAVY_S read in sim_view from tool.display.pmiss_play_heavy_s;
  tests/test_sim.py::test_sim_view_offscreen uses camera_util.flush_turn. OPTION_MARGIN: ADAPTED, the module-level
  copy line (OPTION_COLUMNS, PAIR_NAME, PAIR_PAD, OPTION_MARGIN) deleted: nothing in sim_view or elsewhere read those
  copies (view3d reads its own globals at use).
- Fix C track_name: new ui/common/track_names.py (SHIP_CODE, track_name, same code); sim_view imports track_name from
  it (tests/test_launch_dialog.py still imports it from sim_view); radar_schematic, radar_layer and live_events_panel
  import it from track_names.
- Fix C tokens: ui/theme/tokens.py VIEW_MUTED, VIEW_TEXT, BAR_TRACK, RF_S, RF_KU, SKY_LINE (same hex values), and
  view3d TEXT_COLOR / MUTED_COLOR, scene_view FACE_OUTLINE_COLOR, radar_schematic C_TRACK / C_RF_S / C_RF_KU,
  sky LINE_COLOR now point at them; tokens docstring adjusted (it said the 3D views' colours were not there).
- Fix D 7.2 player_window: with sim.stream in_player the model menu lists only "Real-time model" and self.model =
  "realtime"; open_path enables "mission_plans" only if present.
- Fix D 7.3 sim_view._tick_now: radar.pump() (when the radar has one) before reading radar.t at the frame start.
  The resume read (toggle_play) not pumped.
- Fix D 7.5 radar/plan/scheduler.py PRIO_CONFIRM = (2, 0) used at both literals; radar/loop/confirm.py PRIO =
  sch.PRIO_CONFIRM (sch already imported there).
- Fix D 7.6: checked, player.py calls self._rv_src.push (lines 518, 766), never picture.push.

Not applied: Fix D section 4 ReuseMeter plan_gen fix (user decision; a model change). Fix C M2 / M6 and Fix A's
deferred refactors (report only in their reports).

For the user (not mine):
- Documentation/project/Roadmap.md: `gui/scenario_tab` -> ui/common/scenario_tab.py (Fix F; updated at commit time).
- Fix A open questions: perf_log default (true kept = today's behaviour; the audit proposed false); Mission
  Preparation pause menu "loaded" from the start (C1).
- Fix F: radar/loop pyflakes leftovers (fastengine PLAY_STEP_S / pp, schedule.py:339-340, track.py:624) and
  radar_model.py dead constants (E_BUF_TRM_J, STAGGER_* with toml keys of no effect).

## 4. radar_model.py

MODEL_VERSION 6.68.2 -> 6.69.0; header line "Radar Performance Model - V6.69.0" (it still said V6.68.1); change log
block "Changes V6.68.2 -> V6.69.0 (Player audit fixes, user 17 December 2026)" on top of the log next to
MODEL_VERSION: (1) live manoeuvres / attitude events fire the real-time model's ship trigger (headless side pending in
sim/radar_run.py); (2) failed ground-gate sky sample retried and logged, not cached; (3) world RV target supply set
before its worker starts; plus the line that the rest leaves results unchanged by construction, not yet verified by
tests. Decision_journal / Roadmap / MVP_progress not updated (rule 15, at commit time).

## 5. Patches left for the user in truth/ and sim/ (verbatim from the reports)

### Fix D 7.1 sim/radar_run.py: headless replay of C2 (needed for played = headless after a live event)
In `go()`, right after `world.stream.inject(ev)` / `world._view()`:
```python
            if rt is not None and hasattr(rt, "set_change_instants"):   # (C2: the live command known to the trigger "ship")
                rt.set_change_instants(lr.ship_change_instants(world.stream.sc))
```
(`rt` and `lr` are assigned later in the same function, before the first call of `go`: closures read them at call
time.) (?) To verify: the headless main loop calls `rt.next_check` after `go` returns at the event's instant, so the
check falls at the same instant as in the Player (which knows the instant from the injection on).

### Fix D 7.4 truth/stream.py, optional: public retake
```python
    def retake(self, t_change: float) -> None:
        """The run taken up again from the last checkpoint strictly before t_change with the same live events (the
        RVs' target supplier answers again from there: the display's look-ahead, audit 5 C2); epoch bumped."""
        self._rebuild(list(self.events), float(t_change))
```
(radar_process._retake already prefers `look.retake` when it exists.)

### Fix F section 4: truth/attitude.py
"truth/attitude.py:251/270 docstrings still name the dead `fleet_step` (truth/fast.py:414) -- truth owner."

### Fix B "not done": "Truth/engine.Navigation.state all-row states_at: outside this file."

## 6. Named fast tests proposed (union; durations from tests/.test_durations.json, s; not run)

Who: A, B, C, D, F = the reports; Z = also covers an integration patch.

| test | who | s |
|---|---|---|
| tests/test_launch_dialog.py::test_launch_dialog_values_targets_and_rounds | A | 0.279 |
| tests/test_launch_dialog.py::test_launch_key_in_ownship_manoeuvres | A | 0.414 |
| tests/test_launch_dialog.py::test_launch_dialog_track_targets_grouped | A,Z | 1.208 |
| tests/test_launch_dialog.py::test_launch_track_entry_in_tracks_right_click | A | 0.007 |
| tests/test_launch_dialog.py::test_open_launch_tracks_functional | A,Z | 0.239 |
| tests/test_cells.py::test_panel_follows_the_cells_at_the_instant | A | 0.072 |
| tests/test_cells.py::test_launch_preparation_holds_its_places | A | 0.246 |
| tests/test_cells.py::test_cells_panel_shrinks_to_a_short_column | A | 0.163 |
| tests/test_sim.py::test_sim_view_offscreen | A,B,C,Z | 8.653 |
| tests/test_sim.py::test_tac_disp_link_objects_are_selectable_and_show_their_message_in_info | A |  |
| tests/test_sim.py::test_multitracks | A,C | 3.803 |
| tests/test_sim.py::test_scenario_tab_layout | A,B,Z | 1.014 |
| tests/test_sim.py::test_main_window_fits_the_screen | A | 0.235 |
| tests/test_sim.py::test_shared_selection | A | 2.518 |
| tests/test_physics.py::test_every_parameter_is_read_by_the_code | A,C,F,Z | 4.531 |
| tests/test_physics.py::test_gui_modules_import | A,C | 0.936 |
| tests/test_segments.py::test_common_never_imports_an_app | A,F,Z | 0.830 |
| tests/test_segments.py::test_no_former_module_path | F | 3.353 |
| tests/test_stream.py::test_view_follows_a_live_record | B | 4.879 |
| tests/test_sim.py::test_track_trails_smoothed_and_decimated | B,Z | 0.875 |
| tests/test_sim.py::test_tactical_display_mode | B,C,Z | 4.233 |
| tests/test_sim.py::test_manoeuvre_node | C | 0.891 |
| tests/test_sim.py::test_labels_behind_the_camera_blank | C | 0.266 |
| tests/test_sim.py::test_labels_in_double_precision | C | 0.086 |
| tests/test_sim.py::test_event_marks_follow_the_classification | C | 0.385 |
| tests/test_sim.py::test_box_selection_of_tracks | C | 0.814 |
| tests/test_sim.py::test_tac_disp_shows_the_friendly_objects_received_through_the_link | Z |  |
| tests/test_confirm.py::test_confirmation_echoes_eclipsed_by_the_slots | D,Z | 0.883 |
| tests/test_confirm.py::test_false_alarms_rejected_and_play_equals_headless | D,Z | 1.650 |
| tests/test_loop.py::test_fast_scheduler_equals_the_online_scheduler | D | 2.336 |
| tests/test_loop.py::test_player_export_to_display | D | 34.319 |
| tests/test_loop.py::test_player_clock_to_engine_adapter | D | 1.667 |
| tests/test_loop.py::test_player_search_beams | D | 65.636 |
| tests/test_track.py::test_rv_feed_messages_played_equal_headless | D | 39.532 |
| tests/test_track.py::test_rv_feed_history_covers_the_truth_lead | D | 52.491 |
| tests/test_track.py::test_rv_feed_drop_on_track_end | D | 36.746 |
| tests/test_rt.py::test_rt5_hot_update_is_played_as_headless_and_equals_a_restart_in_content | D | 23.826 |
| tests/test_rt.py::test_rt6_a_scan_laid_again_is_turned_from_the_present_attitude | D | 24.559 |
| tests/test_pointing.py::test_pointer_turns_an_inertial_volume_and_loses_beyond_the_face | D | 0.001 |
| tests/test_rt.py::test_rt5_handover_gives_lost_looks_to_the_face_that_sees_them | D | 3.285 |
| tests/test_track.py::test_hand_over_between_faces | D | 1.744 |
| tests/test_rules.py::test_rules_plan_and_engine_swap | D | 9.634 |
| tests/test_rt.py::test_rt6_player_checks_at_the_same_instants_as_headless | D (slow) | 234.658 |
| tests/test_rt.py::test_rt6_check_grid_rate_cap_and_ship_events | D | 0.009 |
| tests/test_rt.py::test_rt6_ship_change_instants | D | 0.002 |
| tests/test_track.py::test_datalink_dwn_off_drops_the_uplink_and_the_associations | D | 3.432 |
| tests/test_physics.py::test_optimiser_solve_path_is_bit_identical_to_solve | F | 0.734 |
| tests/test_physics.py::test_fingerprints_of_the_recalibration_and_the_cost_profile | F | 0.008 |
| tests/test_physics.py::test_mission_report_page | F | 0.025 |
| tests/test_physics.py::test_redundancy_uses_the_plans_given | F | 0.004 |
| tests/test_physics.py::test_optimiser_keeps_the_cheapest_spacing | F | 3.599 |
| tests/test_rt.py::test_rt6_fa_by_bin_and_the_margin_reuse | F | 6.916 |
| tests/test_sinc_corrections.py::test_eclipse_rounded_up | F | 0.001 |

Total 588.6 s with the slow tests/test_rt.py::test_rt6_player_checks_at_the_same_instants_as_headless (234.7 s, Fix D
marks it slow), 354.0 s without it; two tests have no recorded duration (test_tac_disp_*: new since the last timing,
a few seconds each). Not covered by any test: PlayerWindow / PauseMenu, the Scenario Editor's set_loaded, the model
menu (7.2), the pump at the frame start (7.3), Fix D's codecs / C1 / C3 / retake / P10, app_boot entry points.
The toml edit and the radar/ edits invalidate every cached testbench case (~70 min, rule 17).

## 7. On-screen checks (union)

Player:
- Start: WAITING FOR MISSION FILE box; open a mission: box hidden, Esc shows "PAUSED - <FILE>".
- Left column: options, 1 px grey rule, Info / OWNSHIP MANOEUVRES from the top; foot with the state, its bar, a grey
  rule above, the state elided, never widening the column.
- Info box while playing: values update every frame, selected object's icon beside its name; nothing selected: grey
  placeholder; switch object / nothing / launch cell several times: no stale grey or icon; HMI SIZE with a selection.
- Playback slider marks at the same places, balloons, click-to-mark; resize and HMI SIZE: marks follow.
- VLS cells: K / K+ codes same size; HMI SIZE changes. OWNSHIP MANOEUVRES list height follows HMI SIZE (110 px at 100 %).
- Tools > Radar model: only "Real-time model" listed (live truth on); choosing it during a play restarts the radar:
  the list empties, Add / Launch grey until ready, then the scenario's manoeuvres come back.
- Launch dialog: launch from it or elsewhere while open: "Rounds left" and the RVs' top follow; right-click a track >
  "Launch RV at T0xx" with the dialog open: that track selected in it.
- Keys (all tools): standard key sizes unchanged at start and after HMI SIZE; message boxes drag by their body; title
  bars dark.
- Perf log: <work file>.player_perf.txt written with perf_log = true; absent with false (engine rows too).
- TEST_MOON_MASS_RAID x10 live: paths grow smoothly, no hitch every 0.5 s; closest approach right while playing; seek
  back / step / pause-resume: trails and beams restart cleanly; stop then restart radar: RADAR STATUS idle, no stale
  hold lines; follow a target: no double ring redraw; data boxes do not overlap nor jump; track and truth symbols both
  visible with TRUTH + RADAR DATA; Saturn rings in the ship view; global PART -> FULL: planets textured again;
  multitrack counts for truth and tracks independent.
- Radar data freshness: plots / tracks / beams no older than before (pump at the frame start).
- RADAR STATUS on a 125 / 150 % display: crisp frames and legends; sparklines span 60 s; colours unchanged (tokens).
- Right-drag rotation (Player and Mission Preparation): glide smooth at 16 ms, no stutter or lag at the end; FPS.
- Planet dots in the global view: shown, right colours / size, follow the camera, hidden when none.
- Every 3D-view text still Lucida Console after toggling views, UI size, mission reloads.
- Volume labels placed as before; symbols unchanged after a symbol-set switch.
- Live manoeuvre added during a play: a re-plan check at its instant (V6.69.0 change 1).
Scenario Editor:
- Pause menu: WAITING before a file, "PAUSED - <NAME>" after New / Open (now told by set_loaded, no longer parsed).
- Edit a manoeuvre, drag the node (hold a handle, drag the ring): values and path follow, release redraws at once;
  preview refresh; "Record run..." / "Open run..."; real computation start and cancel.
- Starts from scenario_tool.py / its .bat (app_boot imports), taskbar icon.
Mission Preparation:
- Starts from main.py / its .bat; Esc box title "PAUSED - <FILE>" (no V6.68.x), hidden at start.
- Results / Profile pages keep their left column; busy dialogs paint; Ctrl+N/O/S; Timeline window opened twice: the
  second at once; range gauge, played-only volumes refresh, volume outlines after many rebuilds, no stderr errors
  except logged ones; face outline colour unchanged.
