# Fix C2 -- rendering: SymbolLayer merge, look accessor, render dispatcher, symbol-set fallback (17 Dec 2026)

Second pass on the first fix pass (audit_3 / fix_C / fix_B / fix_Z). Nothing committed, no git write. Line endings kept
(CRLF: view3d, scene_view, sky, camera_util, vtk_font, theme/__init__, tests/test_sim.py; LF: sim_view). pyflakes clean on
every edited file. radar_system.toml NOT touched (no new key). truth/ and sim/ not touched.

## Done

(a) One SymbolLayer for every 3D view
- ui/common/view3d.py:630 class SymbolLayer rewritten: corners(q) hook (default billboard x plotter._ui_scale; SimView passes
  its _sym_corners = near-camera pull + full-projection copies), items= shared registry (SimView: its _dyn, so _hide_unused
  and the tests' v._dyn[...] lookups keep working, entries [n, mesh, actor, q]), on_new(actor, mesh) (SimView:
  _near_camera_precision), hide_others (SceneView True as before; SimView False: unused hidden at the frame end), returns
  the rows without a symbol file, .shown (names drawn by the last set), place() skips hidden actors, set_visible(True)
  re-places an actor shown again (it was not placed while hidden), clear() (Tools > Symbol set), optional dots fallback.
- ui/common/sim_view.py: _symbols (5757) now a SymbolLayer per tag (""/"trk_"/"link_"), same actor names
  DYN+"sym_<tag><file>"; _place_symbols (5792) and reload_symbols (5752) through the layers; _reset_dynamic (5290) makes
  _sym_layers anew (was _sym_pts). Missing files: white dots as before (size v3.FALLBACK_DOT_PX = 8, the former literal).
- ui/common/scene_view.py:634 SceneView's layer with dot_size; _draw_scenario passes the identity colours for the dots.

(b) Explicit look accessor (no runtime mutation of view3d)
- ui/theme/__init__.py:135 look_applied(); apply() sets _look_applied = True (158) instead of writing v3.GRID_PACKED,
  UiSize.COMPACT, PAIR_BOX, OPTION_MARGIN.
- ui/common/view3d.py:189 mission_look(), :198 option_margin() (CLASSIC_OPTION_MARGIN = 5 at :49); row, pair, options_grid,
  UiSize.widget read them when the widget is built. The four globals are gone (no reader left: rg ui/ tests/ tools/).
- sim_view.py:~1957 `v3.UiSize.COMPACT and theme.rationalised()` -> `v3.mission_look()` (same truth table).
  Same behaviour as before: the look is "mission" only once theme.apply ran in the rationalised look (tests that never
  call apply keep the classic layout, as before).

(c) One render dispatcher per plotter
- ui/common/camera_util.py:89 RenderHub / :145 render_hub(plotter): one StartEvent observer on the window and one on the
  main renderer; callbacks run in registration order (window stage first), a failing callback reported with its traceback
  and the others still run; request() = merged render (plotter.update(): Qt merges one event-loop turn), now() = render at
  once. Weak references (no new cycle).
- Moved onto it: view3d Labels/InfoBox/LineLabels (_before_render :~445, removal by dispose or GC kept), Sky.sync
  (sky.py:144), lock_pivot recentre (camera_util.py:358, window stage), vtk_font walk (vtk_font.py:158, window stage, first,
  as before), SimView _clip / _fps_tick / _perf_render(True) (sim_view ~1914-1923).
- Every render of SimView and SceneView goes through the hub: sim_view _render -> hub.request(); its 6 plotter.render()
  -> hub.now(), except the box-selection mouse move (sim_view ~7318) -> hub.request() (one render per repaint instead of one
  per mouse move: same picture). scene_view: 8 plotter.render() -> self._hub.now() (+ sim.plotter at :1407);
  InfoBox.set_lines -> hub.now().
- Left as separate observers (file not mine): ui/common/view_notice.py:85 and :166 (renderer StartEvent) -- to move onto
  render_hub(plotter).add(...) by whoever owns it. SimView's ren_win EndEvent (perf) kept (not a before-render callback).

(d) Missing symbol set at import
- view3d.py:57-64: the ValueError is gone; when tool.display.symbol_set is not a folder of assets/symbols (or no set at
  all) one logging warning is emitted at import and every symbol path is None -> plain markers (SimView white dots / track
  dots in identity colour as before; SceneView now dots in identity colour, was nothing). set_symbol_set still refuses an
  unknown name (menu only lists existing sets).

## Tests (named fast, one run at a time under run.lock)

Run 1 (17 named tests, 145 s wall incl. collection; call durations): PASSED test_physics::test_gui_modules_import 0.02,
test_segments::test_common_never_imports_an_app 0.34, test_sim::test_multitracks 5.46, ::test_grouping_toggle 5.56,
::test_tactical_display_mode 4.87, ::test_labels_behind_the_camera_blank 0.32, ::test_labels_in_double_precision 0.04,
::test_event_marks_follow_the_classification 0.28, ::test_box_selection_of_tracks 0.04,
::test_track_trails_smoothed_and_decimated 0.04, ::test_scenario_tab_layout 0.66,
::test_tac_disp_shows_the_friendly_objects_received_through_the_link 3.40,
::test_tac_disp_link_objects_are_selectable_and_show_their_message_in_info 3.40,
test_stream::test_view_follows_a_live_record 5.72.
FAILED (3):
- test_physics::test_every_parameter_is_read_by_the_code (6.1 s): unread datalink.uplink_level / uplink_period_s /
  uplink_sigma_r_km / uplink_sigma_v_kms, rv.lost_selfdestruct_s. Read only by sim/datalink.py and sim/rv_link.py, which the
  test never imports (keys added 16-17 Dec, after its last pass 15 Dec). NOT caused by the audit fixes. Fix (tests/
  test_physics.py, not my file): add `import sim.datalink  # noqa: F401` and `import sim.rv_link  # noqa: F401` to the
  test's import list.
- test_sim::test_sim_view_offscreen (7.0 s): line 1726, no "K starts terminal guidance (PN)" event: truth.t_pn_start_s is
  not finite for K (sim_view._fill_events unchanged vs HEAD) -> truth/ side, report only. The rest of the test checked:
  scratchpad copy with that assert reduced to "K appears" passes to the end (turntable, flush_turn, sky, planets, ...).
- test_sim::test_manoeuvre_node (13.2 s): its _Click stub lacked GetShiftKey/GetControlKey read by sim_view._on_click since
  B1 (already in HEAD). FIXED in tests/test_sim.py:1023 (stub returns 0).
Run 2: test_sim::test_manoeuvre_node 5.71 s, ::test_main_window_fits_the_screen 1.41 s, ::test_shared_selection 3.54 s:
all PASSED (wall 524 s: mostly waiting for the lock).
Offscreen check script C:/Users/MAIN_PC/AppData/Local/Temp/claude/s/097936239521/scratchpad/fixC2_check.py (output fixC2_check_out.txt): render hub order (window, then renderer in
registration order), failing callback reported and others run, remove, Labels dispose and GC remove their callback;
SymbolLayer defaults (billboard corners equal), hide/show re-place, count change, hide_others, shared registry cleared by
the owner, dots fallback; set missing -> symbol paths None; look accessor (pair boxed / not); subprocess import with a
missing set: one warning, no crash. ALL OK.
Note: VTK's StartEvent does not fire on a never-shown offscreen QtInteractor (pv.Plotter(off_screen) used in the check).

## On-screen checks (user)
- Player and Scenario Editor: truth symbols, track symbols (TAC DISP), link symbols, multitracks: same as before; turn
  and zoom: symbols stay facing the camera at TAC DISP SIZE; TAC DISP SIZE change; Tools > Symbol set switch.
- Mission Preparation with a linked scenario: symbols, names and data box as before; toggle the scenario objects off,
  rotate, on again: symbols at the right size and facing (they are now re-placed when shown).
- Options panels in the three tools: rationalised look unchanged (no pair box, packed columns, "UI SIZE" strip, keys flush);
  with --classic-ui / RADAR_THEME=classic: classic layout unchanged.
- Box selection (left drag): rectangle follows the mouse smoothly (one render per repaint now).
- Every 3D text still Lucida Console; FPS counter, clipping (near objects), stars follow the camera, pivot lock.
- Optional: rename assets/symbols/<set> temporarily: apps start, a warning in the console, dots instead of symbols.
