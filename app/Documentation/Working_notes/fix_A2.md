# Fix A2 -- UI shell, second pass (code run this time) -- 17 December 2026

No git operation. Line endings kept (every file LF, as before). Nothing under truth/ or sim/ touched; no C2 / D2 / F2
file edited (patches below). Every run under the shared lock (scratchpad/run.lock), one at a time.

## 1. Done

| Task | What | Files |
|---|---|---|
| (a) Polish | The Polish-time work moved out of the event filter into `chrome.polish(widget)` (message box made plain, key legends in capitals + standard size, tab / menu bar / header caps, group-box and section titles in capitals), done once per widget (property `legends_polished`: a style sheet set later re-polishes through the style, the former Polish event came once; sizes set by the code since are kept as before). Shared paint/show part in `_legend(obj, et)`. `Legends(parent, polish=True)`: True (default, today's call in theme.apply) handles the Polish event by calling polish() -> behaviour unchanged until the C2 patch below is merged; `polish=False` once the proxy style calls polish(); then the app-wide filter no longer sees Polish. | ui/theme/chrome.py (end of file) |
| (b) dialog base | `widgets.PlainEventDialog(QDialog)`: applied(str, float, dict) signal, non-modal, delete on close, chrome.plain_dialog, title label inside (`self.lay`), `instant_row(t_max, t_now)` (self.now / self.t), `finish()` (note, self.status in caution colour, Apply / Discard -> self._apply / reject). LaunchDialog and AddEventDialog derive from it; same widgets, same creation order (tab order), same texts and attributes | ui/common/widgets.py, launch_dialog.py, live_events_panel.py |
| (c) workers | OptimizeWorker + MissionPlansWorker -> one `CalcWorker(call, what, parent)`; call(server, event, cancelled); error text "calculation failed: ..." / "mission plans failed: ..." as before; same signals | ui/common/main_window.py |
| (d) PlayerWindow.__init__ | now 20 lines: `_build_view`, `_build_panels`, `_build_menus` (returns the header), `_build_columns` (returns the splitter), central widget, `_build_foot`, shortcut. Code moved verbatim, same order | ui/gui/player_window.py |
| (e) dead lock | repo-wide grep (py, legacy/ and Documentation/ excluded): removed PrepTab.locked, lbl_locked banner (never shown), _edit_widgets (never read), _delete_sector_unlocked (Del key -> _delete_sector), every `self.locked` test (13 sites); PrepTab.file_commands() now (text, slot, icon) like the results', main_window._commands adapted | ui/common/prep_tab.py, ui/common/main_window.py |

## 2. Runs (all under the lock; durations = pytest's own, wall includes collection)

1. Named fast tests, one run (-n 0): test_launch_dialog x5, test_cells x3, test_physics::test_every_parameter_is_read_by_the_code,
   test_physics::test_gui_modules_import, test_segments::test_common_never_imports_an_app: **10 passed, 1 failed, 9.9 s**
   (wall 11.7 s). Output: scratchpad/pytest_a2.txt.
   - FAILED test_every_parameter_is_read_by_the_code: unread datalink.uplink_level / uplink_period_s / uplink_sigma_r_km /
     uplink_sigma_v_kms, rv.lost_selfdestruct_s. **Pre-existing, not from the fix passes**: the same test on a HEAD export
     (git archive into the scratchpad, deleted after) fails with the same 5 keys (22 s; scratchpad/pytest_head_params.txt).
     Cause: those keys are read only by sim/datalink.py and sim/rv_link.py, imported lazily (sim/radar_run.py,
     ui/common/radar_process.py functions); the RV commits did not add them to the test. Fix (tests/test_physics.py, not
     mine; next to the other imports of the test):
     ```
     import sim.datalink  # noqa: F401                              # datalink.uplink_* (imported lazily by radar_process)
     import sim.rv_link  # noqa: F401                               # rv.lost_selfdestruct_s (imported lazily)
     ```
     (not run with the patch).
2. Extra named tests (MainWindow / dialog): test_sim::test_main_window_fits_the_screen, test_sim::test_shared_selection,
   test_launch_dialog::test_launch_entry_in_a_truth_objects_right_click: **3 passed, 4.6 s** (wall 105 s, test_sim collection).
3. Offscreen smoke, scratchpad/smoke_a2.py (step counter, progress file): builds PlayerWindow, opens
   scenarios/TEST_MOON_BASIC.json with start_radar stubbed (nothing played; open accepted, no warning, title
   "Radar Mission Player - TEST_MOON_BASIC.json"), ScenarioWindow, MainWindow (empty mission), LaunchDialog, AddEventDialog,
   a QMessageBox; no error. Times: boot 0.45 s, Player 0.8-0.9 s, open 0.01 s, Scenario Editor 0.4 s, Mission Prep 0.36 s,
   total 2.2 s.
   - Look comparison of (a): mode "filter" (code as merged now) vs mode "style" (the C2 patch below applied by
     monkeypatching in the script): 1019 widgets (font capitalisation, fixed sizes, texts, group titles, plain_box, window
     flags): **identical**, also after set_hmi_scale(1.25).
   - Environment limits: a plain PyQt5 QMessageBox.show() segfaults offscreen on this PC (checked with a 6-line script, no
     project code), and windows holding VTK views are not shown: those are polished (ensurePolished) not shown; the two
     live dialogs are shown.
   - **Side effect, repaired**: set_hmi_scale stores HMI SIZE in QSettings ("C44", "Radar HMI"); one HMI run left it at 1.0.
     The user's value was 1.1 (proved: 1.1 reproduces the pause-menu size of the first runs, 420x82 vs 376x80 at 1.0);
     restored to 1.1, the script now restores the value it found.

## 3. Patches for files I do not own

1. ui/theme/__init__.py (C2), to finish (a):
   in `_style()`, class Style:
   ```
        def polish(self, arg):
            out = super().polish(arg)              # (the QWidget, QApplication and QPalette overloads)
            if isinstance(arg, QWidget):
                from . import chrome
                chrome.polish(arg)                 # the look set at polish time (no longer in the app-wide filter)
            return out
   ```
   (+ `QWidget` in that function's `from PyQt5.QtWidgets import`), and in `apply()`:
   `app._legends = chrome.Legends(app, polish=False)`. Checked equal on 1019 widgets (section 2.3).
   Also: QSS class "caution_banner" (line ~47) had its only user in prep_tab.lbl_locked, now removed: can go.
2. tests/test_physics.py: the two imports of section 2.1.
3. tools/sinc/exact_workfile.py:2 docstring names "OptimizeWorker": now main_window.CalcWorker.

## 4. On-screen checks
- All tools: key legends in capitals and at the standard size, group / section titles in capitals, tab bars and table
  heads in capitals, message boxes plain (no icon, no title bar, grey frame, drag by body), at start and after HMI SIZE
  changes; repeat after the C2 patch (a).
- Player: launch dialog and "Add ownship manoeuvre" dialog look and behave as before (title inside, now / instant,
  note, caution status, Apply / Discard, Place on path); Tools > Radar model; foot state; everything of fix_A section 5.
- Mission Preparation: File menu entries all enabled as before (New, Open, Save, Save as, Mission Settings, Radar
  configuration Import / Export); Del key and right-click on a sector; Calculate (exact) and Mission plans: progress,
  cancel, failure message text.
