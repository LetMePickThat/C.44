# Fix B2 -- ui/common/sim_view.py split into ui/common/simview/ (18 December 2026)

Nothing committed, no git write. truth/ and sim/ not touched (sim.datalink / sim.rv_link only imported by a test).
Line endings kept: sim_view.py and the new modules LF; view_notice.py, tests/test_sim.py, tests/test_physics.py CRLF.
pyflakes clean on sim_view.py, ui/common/simview/, view_notice.py.

## Method
The split is mechanical (generator: scratchpad b2_split.py, run on the pre-split copy b2_sim_view_orig.py): each
top-level statement / SimView method moved as is, its imports computed from the names it uses (AST), cycle check on the
module-level modules. Then __init__ split by hand into 9 named builders (statement order unchanged).
Identity check (scratchpad b2_check.py, under the lock): the pre-split copy and the new module imported side by side;
every one of the 364 former module names present in ui.common.sim_view except 28 bare imports (stdlib, Qt classes,
truth/radar module aliases, SKY_AGE_WARN_S, BEAM_KEEP_S: no reader outside, see API); every value equal; the bytecode of
every function and every SimView method equal (nested code compared recursively), except the expected: __init__
(builders), _add_waiting (ViewNotice plotter=), new _init_state / _build_* methods. The only other bytecode difference
was CPython 3.13's call form for a name now bound by "from ... import" (LOAD_ATTR + PUSH_NULL instead of method call):
same semantics.

## Module map (ui/common/simview/, lines)
| module | responsibilities | lines |
|---|---|---|
| ui/common/sim_view.py | module docstring, imports, re-exports + __all__ (the API), class SimView(14 mixins, QWidget): signals, __init__ -> _init_state, _build_view_keys, _build_options, _build_ui_size, _build_plotter, _build_view_panel, _build_playback_bar, _build_info_panels, _init_editor_state; own_name, _colour_rows, show_run / grow_run (+ _record_stamp, _appended, _grow, _rec_key), stop_background, view modes and profiles (set_view .. file_commands), _rebuild / _kept_actors / _clear_keeping, _reset_dynamic, _poly, _surface, _front_renderer, _labels, _hide_unused, _render, _draw_frame(_now), UI scale, notices (_add_waiting, _notice_poll, notice_busy), _frame_global / _frame_ship, the three context menus (_classify_menu, _classify_menu_many, _target_menu: kept here because tests/test_launch_dialog.py patches sim_view.QMenu) | 1603 |
| constants.py | every module constant (toml reads, colours, sizes, bodies' tables, selection keys); APP_DIR now 4 dirnames (same app/ path) | 291 |
| util.py | VTK/pyvista helpers (_pairs, _set_user_matrix, _near_camera_precision, _set_points, _polylines, groups), panel widgets (_value_box, _view_button_style, _row/_pair/_title), _Labels, symbol_path, _span_text, _rgb/_ident_rgb, _path_stride, _rows_at, _shade_periods, _LRU, _log_once, _dispose | 247 |
| celestial.py | body colours (+ disk cache, globals _COLOR_DISK/_PIX_POOL stay with their functions), map prefetch, textures, meshes, rotation matrices, atmosphere, Sun halo / limb | 457 |
| volume_mesh.py | worker-side volume meshing, rim corners, piece limits, lines' sources, _ground_view / _ground_moved | 189 |
| screen_lines.py | _occluded, _cam_axes, _coast_reuse, _dashes, _pairs_seq, _arrowheads | 146 |
| workers.py | _WORKERS + atexit stop, _PreviewWorker, NON_PHYSICAL_* keys, _physics, _renaming | 120 |
| texts.py | _class_tag, AT_ENTRIES, operator_menu_entries(_many), track_mode_name, selected_tracks, _manual_tag, _char_text, track_name re-import, shown_ship_name, celestial_info, _kv/_dist_text/_rcs_text/_aspect_text, body_info_lines, _vec_lines | 152 |
| editor.py (EditorMixin) | set_scenario, rename, preview / node-drag fleet, propagate(_loaded), node_edited, journal run / open, calc process, manoeuvre edits | 286 |
| playback.py (PlaybackMixin) | time bounds, controls visible / valid, set_time, slider, step, play, speeds, pace, tick, time label | 282 |
| radar_view.py (RadarViewMixin) | start / stop radar, display reset / jump / seek, status, plan marks, notices, data link, view keys, RADAR STATUS box, hold refresh, failure | 331 |
| radar_draw.py (RadarDrawMixin) | ship points, detections, tracks, uplink, track symbols / clusters / trails, plot data, beams, cones, confirmation looks, domain of interest | 514 |
| celestial_layer.py (CelestialLayerMixin) | build / place bodies, orbits, planet marks, bodies at t, PART/FULL styling, wires, sky, ship-view bodies | 719 |
| camera_ctl.py (CameraMixin) | clipping, log depth, FPS counter and perf render, zoom bounds, _on_camera, centre / follow, ship home, recentre | 365 |
| markers.py (MarkersMixin) | event markers, slider marks (_fill_events), live marks, marker / path groups | 242 |
| paths_rings.py (PathsRingsMixin) | range projection, screen lines, truth / coast / ship / planned paths, range rings | 454 |
| symbols.py (SymbolsMixin) | shapes, multitracks, symbols (SymbolLayer), scaled symbols, selection | 389 |
| data_boxes.py (DataBoxesMixin) | box placement and texts, CPA of all, live track / RV values | 278 |
| volume_layer.py (VolumeLayerMixin) | ship model, faces, mission / achieved, volumes placement, lines and meshes in the background, profiles poll, _draw_volumes | 541 |
| picking.py (PickingMixin) | click / pick / body under, right click, box selection, launch targets, classify / active tracking / characterise / define target | 374 |
| encounter.py (EncounterMixin) | target glyphs and marks, encounter planes, node marks | 129 |
| info_text.py (InfoMixin) | Info texts (multitrack, track, link, body, ship), CPA, orbits, widths | 400 |
Total 8511 lines (was 7952 in one file: + headers / imports / docstrings).

## API kept
from ui.common.sim_view import X works for every name imported anywhere (SimView, OWNSHIP, CENTRAL, DYN, VOL, MT_SEL,
VIEW_*, BODY_SEL, BODY_PARENT, IDENTITY_COLORS, shown_ship_name, track_name, _Labels, _renaming, ...); every module-level
name tests read as sv.X (operator_menu_entries*, AT_ENTRIES, sgeo, _rgb, _phobos_mesh, _class_tag, _char_text, ...) is
the same object. FPS_SHOWN is the same list (ui/theme/chrome.py mutates it). Monkeypatch targets: sv.sgeo attributes
(module object shared, works); svw.QMenu (test_launch_dialog) works because the three menus stay in sim_view.py.
SimView's public / private method names unchanged (mixins), so maneuver_node's v._poly etc. and SimView.method(fake, ...)
calls in tests work. Not re-exported (no reader): bare imports atexit, copy, json, math, os, sys, lru_cache, time,
OrderedDict, timedelta, vtk_to_numpy, QThread, QFileDialog, QMessageBox, QFont, QFontMetrics, frames, rhold, opt, att,
enc, eph, fast, preview, Path, cache_path, SKY_AGE_WARN_S, BEAM_KEEP_S; _PIX_POOL / _COLOR_DISK (rebound globals, live
in simview.celestial).

## Other tasks
(b) ui/common/view_notice.py: ViewNotice(renderer, font_px, plotter=None): with plotter, _place registered through
cu.render_hub(plotter).add (renderer stage); without, its former renderer observer (no other caller). add_axes_marker:
fit registered through render_hub(plotter).add. SimView._add_waiting passes plotter=self.plotter.
(c) tests/test_physics.py::test_every_parameter_is_read_by_the_code: import sim.datalink and sim.rv_link added (after
truth.propagate): the test passes.
(extra) tests/test_sim.py: the two fake clicks (_C) of test_tree_and_view_selection and
test_manoeuvre_mark_selects_everywhere given GetShiftKey / GetControlKey (0): they failed BEFORE the split too (checked
on the pre-split file: AttributeError, B1 box selection reads the modifiers), now pass.

## Runs (one at a time, under run.lock; wall times include waiting for the lock)
1. b2_check (identity) after stage 1, 2, 3: final 39 items, all expected (see Method); ~2 s each.
2. pytest stage 2 (37 named tests, 67 s): 34 passed, 3 failed: test_tree_and_view_selection and
   test_manoeuvre_mark_selects_everywhere (pre-existing, fixed in the test fakes), test_sim_view_offscreen (truth side).
3. pytest final (38 named: the 36 test_* of test_sim / test_launch_dialog / test_stream / test_track / test_physics
   using SimView, + test_physics::test_gui_modules_import, test_segments::test_common_never_imports_an_app,
   test_segments::test_no_former_module_path, test_sim::test_manoeuvre_node, ::test_main_window_fits_the_screen,
   ::test_shared_selection, test_launch_dialog::test_launch_dialog_values_targets_and_rounds,
   ::test_launch_key_in_ownship_manoeuvres, test_track::test_force_and_prohibit_active_tracking; 127 s wall, ~100 s
   calls): all passed except test_sim.py::test_sim_view_offscreen (test_sim.py:1744, no "terminal guidance" event:
   truth side, t_pn_start_s not finite; NOT fixed, truth/ is the user's).
4. test_sim_view_offscreen rest: a temporary copy (tests/_tmp_b2_offscreen.py, deleted) without the PN clause:
   passed (ship / orbital views, recentre, info, background calc, journal replay all exercised), 17 s.
5. Smoke b2_smoke.py (offscreen, step counter, ~21 s): Player use (SimView as player_window builds it, TEST_MOON_BASIC
   propagated and shown, global / ship / orbital views at mid run, ownship selected, no radar), Scenario Editor use
   (ScenarioTab.open_path, preview drawn, step, ship view), Mission Preparation use (SimView read_only as scene_view
   builds it, show_run + set_mission + centre OWNSHIP, two instants); one frame rendered each. Same script run on the
   pre-split file (swapped in under the lock, restored, cmp checked): actor sets, visibility of every named actor,
   _dyn keys, Info text, events, camera, t: IDENTICAL in all 8 states (only unnamed 2D actors differ by address). No
   pixels offscreen (Qt offscreen: ReadPixels refused). "sim_view volume lines: CancelledError" logged at close in both.

## Not mine / to apply by their owners
- tools/gen_param_trace.py:42 UI_READERS: ("ui/common/sim_view.py", "shown_ship_name") -> ("ui/common/simview/texts.py",
  "shown_ship_name") (hand-kept documentation of the reader; :43 ownship.code was already stale: nothing reads it there).
- tests/test_physics.py pyflakes: undefined name 'sky' at :698 (pre-existing, not touched).

## On-screen checks for the user
Real window, the three apps: Player (open TEST_MOON_BASIC, play, TAC DISP / RADAR DATA, right-click a track menu,
box selection with Shift), Scenario Editor (open, drag a manoeuvre node: preview fleet), Mission Preparation global
view (volumes, labels). WAITING FOR MISSION FILE notice centred and the axes marker bottom left after a window resize
(view_notice now through the render hub).
