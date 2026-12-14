#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAIN_WINDOW -- the application window (B14, user, 29 October 2026, replaces the ribbon B13): one header line, the
menu (the files of the mode shown), the choice of the working mode (the mission preparation, permanent; once a
calculation has run, the results, closable; the scenario is a separate tool since 29 October 2026,
ui/gui/scenario_window.py) and the mode's main action on the right ("Calculate"); under it the working area of the
mode (its other commands where they act: over the 3D view, on the sector list), its state in the status bar. The mission is locked while the results are open, so the results always describe
the mission on screen; closing them (after an export prompt if the result was never exported) makes it editable
again. The exact calculation (radar.plan.optimizer.run) runs on a background thread with a progress dialog and a
cooperative cancel.
"""
from __future__ import annotations

import os
import time
from typing import List, Optional

from PyQt5.QtCore import QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QMainWindow, QMenu, QMessageBox,
                             QShortcut, QStackedWidget, QTabBar, QVBoxLayout, QWidget)

from radar.rf import geometry as geo
from infra import mission as md
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from infra.params import P
from ui import theme
from ui.common import controls as uc
from ui.common.results_tab import ResultsTab
from ui.common.prep_tab import PrepTab
from ui.common.profile_tab import ProfileTab

GRID_RES_DEG = P.get("tool.display.grid_res_deg")   # direction-sphere raster of the 3D views and the fast estimate (shared by both tabs)


class OptimizeWorker(QThread):
    """radar.plan.optimizer.run() in the calculation process (ui/common/calc_process.py), followed from a background
    thread, with per-sector progress; cancel() stops it at once (user, 11 December 2026: the process and its workers
    killed, the parts already done kept on disk for a resume)."""
    progress = pyqtSignal(int, int, str)     # done, total, sector_id just finished
    finished_ok = pyqtSignal(dict)           # full run() result
    failed = pyqtSignal(str)                 # error message

    def __init__(self, mission: dict, parent=None, progress_file: Optional[str] = None,
                 checkpoint_dir: Optional[str] = None):
        super().__init__(parent)
        self.mission = mission
        self.checkpoint_dir = checkpoint_dir        # (P7: the parts done, for a resume after an interruption)
        self.progress_file = progress_file          # (the progress of the exact calculation, infra/progress.py)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        from ui.common import calc_process

        def event(kind, *args):
            if kind == "progress":
                self._on_progress(*args)
            elif kind == "stage":
                self.progress.emit(-1, -1, args[0])
        try:
            result = calc_process.server().run(self.mission, self.progress_file, self.checkpoint_dir, event,
                                               lambda: self._cancelled)
        except Exception as exc:  # noqa: BLE001 -- surface any model error to the UI instead of crashing
            self.failed.emit(f"calculation failed: {exc}")
            return
        self.finished_ok.emit(result)

    def _on_progress(self, done: int, total: int, sector_id: str) -> None:
        self.progress.emit(done, total, sector_id)


class MissionPlansWorker(QThread):
    """Every plan of the mission (sim/mission_plans.compute) in the calculation process: progress per instant,
    cancel() stops it at once (the instants done kept on disk, the next calculation resumes after them)."""
    progress = pyqtSignal(int, int, str)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, path: str, kind: str, parent=None):
        super().__init__(parent)
        self.path, self.kind = path, kind
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        from ui.common import calc_process

        def event(kind, *args):
            if kind == "progress":
                self.progress.emit(*args)
            elif kind == "stage":
                self.progress.emit(-1, -1, args[0])
        try:
            res = calc_process.server().mission_plans(self.path, self.kind, event, lambda: self._cancelled)
        except Exception as exc:  # noqa: BLE001 -- surfaced to the window
            self.failed.emit(f"mission plans failed: {exc}")
            return
        self.finished_ok.emit(res)


TITLE = "Radar Mission Preparation"
TITLE_V = f"{TITLE} - V{rm.MODEL_VERSION}"     # (user, 13 November 2026: the model version in the title, to
                                              # follow the results; each result keeps its own)
WINDOW_SIZE = tuple(int(x) for x in P.get("tool.display.window_size"))   # at start (user)
FRAME_MARGIN = (16, 48)                          # px kept for the window frame and its title bar
PREP_TAB, PROFILE_TAB, RESULTS_TAB = range(3)    # the working modes, in order (Profile: option A, 10 Nov 2026)
MODE_STYLE = theme.pick("QTabBar {qproperty-drawBase: 0} QTabBar::tab {padding: 5px 14px; border: 1px solid #c8c8c8;"
                        " background: #f6f6f6; margin-right: -1px}"
                        " QTabBar::tab:selected {background: #2b579a; color: white; border-color: #2b579a}"
                        " QTabBar::tab:hover:!selected {background: #e6e6e6}", "mode_tabs")
HEADER_STYLE = theme.pick("#header {border-bottom: 1px solid #d0d0d0}", "header")
PRIMARY_STYLE = theme.pick("QToolButton {background: #2b579a; color: white; border-radius: 3px; padding: 4px 12px;"
                           " font-weight: bold} QToolButton:disabled {background: #a0a8b8}", "primary")


class MainWindow(QMainWindow):
    def __init__(self, mission: Optional[dict] = None, path: Optional[str] = None):
        """mission: a mission to start on (with a new scenario); path: a file to open (sim/document.py)."""
        super().__init__()
        self.setWindowTitle(TITLE_V)
        self.resize(*WINDOW_SIZE)                 # fitted to the screen by show_default()
        self.grid = geo.SphereGrid(res_deg=GRID_RES_DEG)
        self.results: Optional[ResultsTab] = None
        self._worker: Optional[OptimizeWorker] = None
        self._progress_dlg = None                     # gui/calc_progress.CalcProgress while a calculation runs

        # (user, 29 October 2026) the scenario is a separate tool (scenario_tool.py, ui/gui/scenario_window.py)
        self.prep = PrepTab(mission if mission is not None else md.empty_mission(), self.grid)
        self.prep.run_requested.connect(self._run)
        self.prep.mission_plans_requested.connect(self._run_mission_plans)
        self.prep.profile_requested.connect(self._run_profile)
        self.prep.results_reopened.connect(lambda: self._reopen_results())
        self.prep.results_reopened.connect(lambda: self.profile.forget())     # (another mission: its own profile)
        self.prep.title_changed.connect(lambda _n: self._check_outdated())
        self.prep.title_changed.connect(lambda _n: self._refresh_kept())   # (5.7 F1: stale marks follow the edits)
        self.prep.title_changed.connect(lambda name: self.setWindowTitle(f"{TITLE_V} - {name}"))

        # B14: the header (menu, modes, main action), the working area of each mode, the status bar
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.modes = QTabBar()
        self.modes.setExpanding(False)
        self.modes.setStyleSheet(MODE_STYLE)
        self.work = QStackedWidget()
        self.actions_box = QHBoxLayout()
        self._modes: List[dict] = []            # per tab: its widget, status widgets, main action
        header = QFrame()
        header.setObjectName("header")
        header.setStyleSheet(HEADER_STYLE)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 8, 4)
        file_button = uc.menu_button("File", self.menu, tip="Files of the mode shown (Ctrl+N / O / S)", arrow=False)
        hl.addWidget(file_button)
        hl.addSpacing(8)
        self._keys = None
        if theme.rationalised():                # File | Tools | Help in a menu bar, as the other tools (ui/theme/chrome)
            from ui.theme import chrome
            file_button.setVisible(False)
            # (user, 13 December 2026, as the Player: on top of the left column, no longer in the header; each page
            # has its own left column, the one bar moved to the page shown: _place_keys)
            self._keys = chrome.install_menu_bar(self, self.menu, lambda: uc.show_about(self, TITLE_V),
                                                 self._open_params, place=lambda bar: None)
        hl.addWidget(self.modes)
        hl.addStretch(1)
        hl.addLayout(self.actions_box)
        # (the mission look, as the Player since 13 December 2026: no status bar, the file name in the title only)
        self._add_mode("Mission preparation", self.prep,
                       [] if theme.rationalised() else [self.prep.file_label], None)   # (Calculate in its column)
        # the mission along its linked scenario's flight plan (option A, passes T1-T3, user 10 November 2026)
        self.profile = ProfileTab(lambda: (self.prep.mission, getattr(self.prep, "_link", None), self.prep.path))
        from ui.common.selection import Selection           # (5.5 E1: one selection for the whole window, Q3)
        self.selection = Selection(self)
        self.prep.attach_selection(self.selection)
        self.profile.attach_selection(self.selection)
        self.profile.instant_picked.connect(self._on_profile_instant)
        self.profile.exact_picked.connect(self._show_kept)                 # 5.7 F1: a mark of an exact calculation
        self.profile.stored.connect(self.prep._update_title)
        self._add_mode("Profile", self.profile, [], None)
        self.modes.setTabsClosable(True)
        for index in (PREP_TAB, PROFILE_TAB):               # only the results can be closed
            for side in (QTabBar.LeftSide, QTabBar.RightSide):
                self.modes.setTabButton(index, side, None)
        self.modes.tabCloseRequested.connect(self._on_tab_close_requested)
        self.modes.currentChanged.connect(self._on_mode_changed)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(header)
        cl.addWidget(self.work, 1)
        self.setCentralWidget(central)
        self._hint = None
        if theme.rationalised():
            # as the Player (user, 13 December 2026): no status bar; no start hint at the foot of the preparation's
            # left column (user, 13 December 2026: removed; the foot had no other line, so no foot nor rule at all)
            from ui.theme import chrome
            split = self.prep.splitter
            panel = split.widget(0)
            holder = chrome.keys_on_column(split, self._keys)        # (File | Tools | Help on top of it)
            self.prep._keys_holder = holder
            self.profile._keys_holder = chrome.keys_on_column(self.profile.splitter, self._keys)
            self._place_keys()
            split.setStretchFactor(0, 0)

            def fit() -> None:                         # the column at the width it needs, the view the rest
                need = max(panel.minimumWidth(), holder.minimumSizeHint().width())
                split.setSizes([need, max(0, split.width() - need)])
            QTimer.singleShot(0, fit)
            self.statusBar().hide()
        # the usual shortcuts act on the document of the mode shown
        for key, cmd in ((QKeySequence.New, "new"), (QKeySequence.Open, "open"), (QKeySequence.Save, "save"),
                         (QKeySequence("Ctrl+Shift+S"), "save_as")):
            QShortcut(key, self, activated=lambda c=cmd: self._shortcut(c))
        self.modes.setCurrentIndex(PREP_TAB)
        self._on_mode_changed(PREP_TAB)
        if path:
            self.prep.open_path(path)                     # (a bad file: said, the mission shown kept)
        self.setWindowTitle(f"{TITLE_V} - {self.prep.file_label.text()}")
        if self._hint is not None:
            self._hint.setVisible(self.prep.path is None)

    # ------------------------------------------------------------------ B14 header, modes, menu, status bar
    def _add_mode(self, title: str, widget: QWidget, status: List[QWidget], primary: Optional[QWidget]) -> int:
        """A tab: its widget, its status widgets, its main action."""
        index = self.modes.addTab(title)
        if self.work.indexOf(widget) < 0:
            self.work.addWidget(widget)
        for w in status:
            if w.parent() is None or w.parentWidget() is not self.statusBar():
                self.statusBar().addWidget(w)
            w.setVisible(False)
        holder = None
        if primary is not None:
            primary.setStyleSheet(PRIMARY_STYLE)
            holder = QWidget()                  # shown with its mode; the button's own visibility left to its tab
            h = QHBoxLayout(holder)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(primary)
            self.actions_box.addWidget(holder)
            holder.setVisible(False)
        self._modes.append({"widget": widget, "status": status, "holder": holder})
        return index

    def _on_mode_changed(self, index: int) -> None:
        """The working area of the mode chosen, its main action and its status shown."""
        if not 0 <= index < len(self._modes):
            return
        mode = self._modes[index]
        self.work.setCurrentWidget(mode["widget"])
        self._place_keys()
        if mode["widget"] is self.profile:
            self.profile.refresh_availability()
        shown = set(map(id, mode["status"]))
        for m in self._modes:
            for w in m["status"]:
                w.setVisible(id(w) in shown)
            if m["holder"] is not None:
                m["holder"].setVisible(m is mode)

    def _place_keys(self) -> None:
        """File | Tools | Help on top of the left column of the page shown (every page has one: the preparation's
        panel, the Profile's commands, the Results' view options), so they stay reachable whatever the page."""
        if self._keys is None:
            return
        holder = getattr(self.work.currentWidget(), "_keys_holder", None)
        if holder is not None:
            from ui.theme import chrome
            chrome.keys_to(holder, self._keys)

    def _commands(self) -> list:
        """(text, slot, icon, enabled) of the menu (user, 11 November 2026: one file, the mission, whatever the mode
        shown; the results' exports with the mission's, under Export)."""
        out = [(t, f, ic, not (e and self.prep.locked)) for t, f, ic, e in self.prep.file_commands()]
        if self.results is not None:
            out += [(t, f, ic, True) for t, f, ic in self.results.file_commands()]
        return out

    def _fill_menu(self) -> None:
        self.menu.clear()
        subs = {}
        for text, slot, icon, enabled in self._commands():
            if text == "---":
                self.menu.addSeparator()
                continue
            menu = self.menu
            if "::" in text:                               # "Submenu::Command": U1, the secondary files grouped
                head, text = text.split("::", 1)
                if head not in subs:
                    acts = self.menu.actions()
                    if acts and not acts[-1].isSeparator():
                        self.menu.addSeparator()
                    subs[head] = self.menu.addMenu(head)
                menu = subs[head]
            act = menu.addAction(text, slot)
            ic = uc.std_icon(self, icon)
            if ic is not None:
                act.setIcon(ic)
            act.setEnabled(enabled)
        self.menu.addSeparator()
        self.menu.addAction("Parameters...", self._open_params)     # step 5.5 (user, 13 November 2026)
        self.menu.addAction("About...", lambda: uc.show_about(self, TITLE_V))

    def _open_params(self) -> None:
        """The parameter file (ui/common/params_window.py), modal: the values apply when the tool starts again."""
        from ui.common.params_window import ParamsWindow
        ParamsWindow(self).exec_()

    def _shortcut(self, cmd: str) -> None:
        """In the mission preparation Ctrl+N / O / S / Shift+S act on the mission file (pass V3, as the Scenario
        Editor); in the results Ctrl+S exports them."""
        current = self.work.currentWidget()
        getattr(self.prep, cmd)()                         # one file: the mission's, whatever the mode shown

    def show_default(self) -> bool:
        """Show the window at WINDOW_SIZE centred on the available area of its screen (the task bar excluded),
        never beyond it: a size that does not fit in one direction is cut to that area (e.g. 2560 x 1321 on a
        5120 x 1440 screen); fitting in neither (e.g. 1920 x 1080) the window is maximised on it. Returns True when
        the default size fits as it is."""
        scr = self.screen() if self.screen() is not None else QApplication.primaryScreen()
        if scr is None:
            self.show()
            return True
        avail = scr.availableGeometry()
        aw, ah = avail.width() - FRAME_MARGIN[0], avail.height() - FRAME_MARGIN[1]
        w, h = WINDOW_SIZE
        if w > aw and h > ah:
            self.resize(max(aw, 640), max(ah, 480))
            self.move(avail.x(), avail.y())
            self.showMaximized()
            return False
        w, h = min(w, aw), min(h, ah)
        self.resize(w, h)
        self.move(avail.x() + (aw - w) // 2, avail.y() + (ah - h) // 2)
        self.show()
        return (w, h) == WINDOW_SIZE

    # ------------------------------------------------------------------ calculation
    def calculation_running(self) -> bool:
        w = getattr(self, "_worker", None)
        return w is not None and w.isRunning()

    def _run(self, mission: dict) -> None:
        """`mission` is the frozen copy the results tab will show."""
        if self.calculation_running():                # (P6: the window is not modal any more)
            QMessageBox.information(self, "Calculation", "A calculation is already running: wait for its end "
                                    "or cancel it first.")
            return
        from radar.estimate import rules
        from ui.common.calc_progress import CalcProgress, options_text
        title = {rules.RULES: "RULES STANDARD plan", rules.LIGHT: "RULES LIGHT plan"}.get(
            rules.kind_of(mission), "REFERENCE plan (benchmark)")   # planner P4, LIGHT (spec 8)
        self._progress_dlg = CalcProgress(self, title, options_text(mission))   # P5, P6, P8
        from radar.estimate import background  # (user, 13 November 2026: the fast estimate paused while
        background.pause_estimate(True)               # the exact calculation runs, resumed at its end)
        self.prep.view._update_badge()
        # the progress (Documentation/radar/Exact_calculation_progress_specification.md, user 6 December 2026): the bar from
        # the parts of the work done, weighed by their last measured durations, read every second from the progress
        # file next to the mission (the tool's folder for a mission not saved yet)
        from infra import progress as pgr
        stem = os.path.splitext(self.prep.path)[0] if self.prep.path else os.path.join(pgr.APP_DIR, "unsaved_mission")
        pfile = f"{stem}.progress.txt"
        open(pfile, "w", encoding="utf-8").close()
        self._tracker = pgr.Tracker(pfile, {})
        self._progress_timer = QTimer(self)
        self._progress_timer.timeout.connect(self._show_progress)
        self._progress_timer.start(1000)
        # P7 (user, 7 December 2026): each part of the work saved as soon as it is done, next to the mission; a new
        # calculation of the same mission after a cancel, a crash or a closed tool resumes after the last part done
        self._worker = OptimizeWorker(mission, self, progress_file=pfile, checkpoint_dir=f"{stem}.checkpoints")
        self._worker.finished.connect(self._progress_timer.stop)
        self._worker.finished.connect(self._resume_estimate)    # (done, failed or cancelled; the window's thread)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_ok.connect(lambda result: self._on_worker_finished(mission, result))
        self._worker.failed.connect(self._on_worker_failed)
        self._progress_dlg.cancel_requested.connect(self._worker.cancel)
        self._worker.start()
        self._progress_dlg.show()

    def _run_mission_plans(self, kind: str) -> None:
        """Every plan of the mission of type kind (Mission_plans_specification.md): the work file saved first (the
        plans are computed from it), then computed in the calculation process; the summary kept in the mission."""
        if self.calculation_running():
            QMessageBox.information(self, "Calculation", "A calculation is already running: wait for its end "
                                    "or cancel it first.")
            return
        from radar.estimate import rules
        name = rules.display_name(kind)
        if self.prep.path is None or self.prep.modified:
            if QMessageBox.question(self, "Mission plans", "The mission plans are computed from the work file: save "
                                    "it first?", QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) != QMessageBox.Yes:
                return
            if not self.prep.save():
                return
        from ui.common.calc_progress import CalcProgress
        self._progress_dlg = CalcProgress(self, f"Mission plans: {name}", "the instants of the scenario where the "
                                          "plan changes, then a plan at each (instants already done reused)")
        from radar.estimate import background
        background.pause_estimate(True)
        self.prep.view._update_badge()
        self._tracker = None
        self._mp_t0 = time.perf_counter()
        self._worker = MissionPlansWorker(self.prep.path, kind, self)
        self._worker.finished.connect(self._resume_estimate)
        self._worker.progress.connect(self._on_mission_plans_progress)
        self._worker.finished_ok.connect(lambda res: self._on_mission_plans_done(kind, res))
        self._worker.failed.connect(self._on_worker_failed)
        self._progress_dlg.cancel_requested.connect(self._worker.cancel)
        self._worker.start()
        self._progress_dlg.show()

    def _on_mission_plans_progress(self, done: int, total: int, text: str) -> None:
        if not self._progress_dlg:
            return
        from infra import progress as pgr
        el = pgr.fmt_s(time.perf_counter() - self._mp_t0)
        if done < 0:
            self._mp_stage = text
            self._progress_dlg.set_progress(getattr(self, "_mp_frac", 0.0), f"{el} elapsed\n{text}")
        else:
            self._mp_frac = done / max(total, 1)
            self._progress_dlg.set_progress(self._mp_frac, f"{done} / {total} plans  ·  {el} elapsed\n"
                                            f"{getattr(self, '_mp_stage', '')}")

    def _on_mission_plans_done(self, kind: str, res: dict) -> None:
        if self._progress_dlg:
            self._progress_dlg.finish()
            self._progress_dlg = None
        self._mp_frac, self._mp_stage = 0.0, ""
        from radar.estimate import rules
        name = rules.display_name(kind)
        if res.get("cancelled") or not res.get("complete"):
            QMessageBox.information(self, "Mission plans", f"Mission plans {name} stopped. The plans already "
                                    "computed are kept on disk: the next calculation resumes after them.")
            return
        from sim import mission_plans as mps
        from ui.common import scenario_link as slink
        self.prep.mission[slink.MISSION_PLANS_KEY] = mps.with_summary(self.prep.mission, res)
        self.prep.save()
        n = len(res["instants"])
        bad = [r for r in res["instants"] if r.get("verdict") != "OK"]
        new = sum(1 for r in res["instants"] if not r.get("reused"))
        from infra import progress as pgr
        QMessageBox.information(
            self, "Mission plans", f"Mission plans {name}: {n} instants ({new} computed, {n - new} reused) in "
            f"{pgr.fmt_s(res.get('wall_s', 0.0))}.\n"
            + (f"Verdict not OK at {len(bad)} instant(s): " + ", ".join(f"{r['t_s']:g} s ({r.get('verdict')})"
                                                                       for r in bad[:8])
               if bad else "Verdict OK at every instant.")
            + "\n\nThe play uses them at their instants.")

    def _resume_estimate(self) -> None:
        """The exact calculation ended: the fast estimate resumed and the live view asked again."""
        from radar.estimate import background
        background.pause_estimate(False)
        try:
            self.prep.view.refresh_estimate()
        except Exception:  # noqa: BLE001 -- a view being closed
            pass

    def _on_worker_progress(self, done: int, total: int, sector_id: str) -> None:
        """A sector done or a mission-level stage begun: the bar shown at once (else every second)."""
        self._show_progress()

    def _show_progress(self) -> None:
        """The bar and its label from the progress file (infra/progress.Tracker): fraction of the work done, the
        parts running and their sub-step, elapsed time, time left."""
        if not self._progress_dlg or getattr(self, "_tracker", None) is None:
            return
        from infra import progress as pgr
        s = self._tracker.state()
        self._progress_dlg.set_progress(s["fraction"], f"{100 * s['fraction']:.1f} %  ·  {pgr.fmt_s(s['elapsed_s'])} "
                                        f"elapsed  ·  about {pgr.fmt_s(s['left_s'])} left\n{s['label']}")

    def _on_worker_finished(self, mission: dict, result: dict) -> None:
        if self._progress_dlg:
            self._progress_dlg.finish()
            self._progress_dlg = None
        if result.get("cancelled"):
            n_done, n_total = len(result["sectors"]), len(mission["sectors"])
            if n_done == 0:
                QMessageBox.information(self, "Calculation", "Calculation cancelled.")
                return
            answer = QMessageBox.question(
                self, "Calculation cancelled",
                f"Calculation cancelled after {n_done} of {n_total} sectors.\n"
                "Open the PARTIAL result (per-face totals will only include the computed sectors)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        else:                                    # pass R3d (M1): the fast estimate recalibrated by this exact run
            try:
                from radar.estimate import calibration
                calibration.record(mission, result)
            except Exception:  # noqa: BLE001 -- the recalibration is a convenience: never blocks the result
                pass
        self._open_results(mission, result)

    def _on_worker_failed(self, message: str) -> None:
        if self._progress_dlg:
            self._progress_dlg.finish()
            self._progress_dlg = None
        QMessageBox.critical(self, "Calculation", message)

    # ------------------------------------------------------------------ results tab
    def _reopen_results(self, index: Optional[int] = None, show: bool = False) -> None:
        """One file: a mission opened with stored exact results: its Results tab reopened (not shown) on the last
        calculation made (5.7 F1, M4), or on the one at index; on the mission it was computed for, said outdated when
        the mission was edited since (user, 13 November 2026: kept, marked stale); a former Results tab closed."""
        if self.results is not None:
            self._close_results(force=True)
        stored = self.prep.stored_result(index)
        self._refresh_kept()
        if stored is None:
            return
        if index is None:
            index = len(self.prep.stored_results()) - 1
        from ui.common import scenario_link as slink
        if self.prep.stored_result_fits() or not isinstance(stored.get("mission"), dict):
            used = slink.for_calculation(self.prep.mission)
        else:                                   # (the volumes computed, with the mission's own flight plan)
            used = dict(stored["mission"])
            if slink.FLIGHT_PLAN_KEY in self.prep.mission:
                used[slink.FLIGHT_PLAN_KEY] = self.prep.mission[slink.FLIGHT_PLAN_KEY]
        self._open_results(used, stored["exact"], reopened=True, kept_index=index)
        if show and self.results is not None:
            self.modes.setCurrentIndex(self._modes.index(next(m for m in self._modes if m["widget"] is self.results)))

    def _show_kept(self, index: int) -> None:
        """5.7 F1: another kept exact calculation (selector of the Results tab, mark of the Profile) shown."""
        self._reopen_results(int(index), show=True)

    def _delete_kept(self, index: int) -> None:
        """The kept calculation shown deleted from the mission, after a confirmation (user, 11 December 2026); the
        last one left shown, the Results closed when none is left."""
        from ui.common import kept_results
        from ui.common import scenario_link as slink
        kept = self.prep.stored_results()
        if not 0 <= int(index) < len(kept):
            return
        label = kept_results.label(kept[int(index)], slink.mission_signature(self.prep.mission))
        if QMessageBox.question(self, "Delete a calculation", f"Delete this kept calculation from the mission?\n\n"
                                f"{label}\n\nThe file changes at the next save.", QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        self.prep.delete_result(int(index))
        if self.prep.stored_results():
            self._reopen_results(None, show=True)
        else:
            self._close_results(force=True)
            self._refresh_kept()

    def _refresh_kept(self) -> None:
        """5.7 F1: the kept calculations in the Results selector and as marks on the Profile timeline."""
        from ui.common import kept_results
        from ui.common import scenario_link as slink
        section = self.prep.mission.get(slink.RESULTS_KEY)
        sig = slink.mission_signature(self.prep.mission)
        if getattr(self, "profile", None) is not None:            # (signals may come before the Profile exists)
            self.profile.set_exact_marks(kept_results.markers(section, sig))
        if self.results is not None and getattr(self.results, "kept_index", None) is not None:
            self.results.set_kept([kept_results.label(e, sig) for e in kept_results.entries(section)],
                                  self.results.kept_index)

    def _check_outdated(self) -> None:
        """The Results tab said outdated while the mission differs from the one it was computed for (user, 13 November
        2026: no lock, the result kept and marked stale; back to the computed mission: current again)."""
        if self.results is not None:
            from ui.common import scenario_link as slink
            sig = getattr(self.results, "mission_sig", None)
            self.results.set_outdated(sig is not None and sig != slink.mission_signature(self.prep.mission))

    def _open_results(self, mission: dict, result: dict, reopened: bool = False,
                      kept_index: Optional[int] = None) -> None:
        from datetime import datetime
        result.setdefault("_computed_local", datetime.now().strftime("%d %b %H:%M"))   # U3: the badge's time
        result.setdefault("_model_version", rm.MODEL_VERSION)         # (user, 13 November 2026: kept with the result)
        if not reopened and not result.get("cancelled"):
            kept_index = self.prep.store_result(mission, result)   # one file: kept in the mission (a partial one not)
        if self.results is not None:
            self._close_results(force=True)
        self.results = ResultsTab(mission, result, self.grid)
        self.results.attach_selection(self.selection)
        self.results.reopened = reopened
        self.results.kept_index = kept_index                         # 5.7 F1: its place among the kept calculations
        self.results.kept_picked.connect(self._show_kept)
        self.results.kept_delete.connect(self._delete_kept)
        from ui.common import scenario_link as slink
        self.results.mission_sig = slink.mission_signature(mission)    # (what _check_outdated compares)
        self.results.exported = not result.get("cancelled")   # (kept in the mission: closing it loses nothing)
        self.results.view.set_mission_volumes(mission)   # (the global view: the computed mission's volumes)
        self.results.report_context = self._report_context        # (5.5 C: the report's file, UTC and profile)
        link = getattr(self.prep, "_link", None)      # the linked scenario at the mission's instant (pass S2)
        if link is not None:
            self.results.view.set_scenario(link, float(mission.get("scenario_link", {}).get("t_s", 0.0)))
        if self._keys is not None:                    # (its left column, the view's options, with the keys' place)
            from ui.theme import chrome
            self.results._keys_holder = chrome.keys_on_column(self.results.splitter, self._keys)
            self._place_keys()                        # (back to the page shown when the results open hidden)
        title = "Results" + (" (partial)" if self.results.partial else "")
        index = self._add_mode(title, self.results, [], None)
        self._check_outdated()
        self._refresh_kept()
        if not reopened:                        # (user, 13 November 2026: no lock, an edit marks the result stale)
            self.modes.setCurrentIndex(index)

    def _report_context(self) -> dict:
        """The mission report's context (5.5 C): the work file, the UTC of the instant computed, the profile shown."""
        import os
        link = getattr(self.prep, "_link", None)
        t = (getattr(self.results, "mission", None) or {}).get("scenario_link", {}).get("t_s")
        utc = None
        if link is not None and t is not None:
            try:
                utc = link.utc(float(t))
            except Exception:  # noqa: BLE001
                utc = None
        return {"file": os.path.basename(self.prep.path) if self.prep.path else None, "utc": utc,
                "profile": getattr(self.profile, "prof", None)}

    def _close_results(self, force: bool = False) -> None:
        """The Results tab closed (force: without asking)."""
        for index, m in enumerate(self._modes):
            if m["widget"] is self.results:
                if force:
                    self.results.exported = True
                self._on_tab_close_requested(index)
                return

    def _run_profile(self) -> None:
        """U2: 'Calculate: flight plan' -- the Profile mode shown, its calculation started."""
        self.modes.setCurrentIndex(PROFILE_TAB)
        self.profile.compute()

    def _on_profile_instant(self, t: float) -> None:
        """A click on the profile: the mission preparation shows that instant of the flight plan."""
        view = self.prep.view
        if getattr(view, "_scn_link", None) is not None:
            view.set_instant(t, heavy=True)
            self.modes.setCurrentIndex(PREP_TAB)

    def _on_tab_close_requested(self, index: int) -> None:
        tab = self._modes[index]["widget"] if 0 <= index < len(self._modes) else None
        if tab is None or tab is not self.results:
            return
        if not tab.exported:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle("Close the results")
            box.setText("This result has not been exported. Closing the tab discards it.")
            b_export = box.addButton("Export JSON...", QMessageBox.AcceptRole)
            b_close = box.addButton("Close without export", QMessageBox.DestructiveRole)
            box.addButton(QMessageBox.Cancel)
            box.exec_()
            clicked = box.clickedButton()
            if clicked is b_export:
                tab.export_json()
                if not tab.exported:
                    return        # export dialog cancelled or failed: keep the tab
            elif clicked is not b_close:
                return
        self.modes.setCurrentIndex(PREP_TAB)
        self._place_keys()                            # (the keys out of the tab before it is deleted)
        self.work.removeWidget(tab)
        del self._modes[index]
        self.modes.removeTab(index)
        tab.view.close_views()
        tab.deleteLater()
        self.results = None
        self.prep.set_locked(False)              # (no lock since 13 November 2026: kept for an older caller)

    def changeEvent(self, event) -> None:
        """Back to the front: the work file re-read if the Scenario Editor changed it (user, 11 November 2026)."""
        super().changeEvent(event)
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            try:
                self.prep.check_external()
            except Exception:  # noqa: BLE001 -- a convenience: never blocks the tool
                pass

    def closeEvent(self, event) -> None:
        if self.calculation_running():                    # (P6: the progress window is not modal)
            QMessageBox.information(self, "Close", "A calculation is running: cancel it (its window) and wait "
                                    "for it to stop before closing.")
            event.ignore()
            return
        if not self.prep.confirm_discard():               # unsaved changes to the mission (pass V3)
            event.ignore()
            return
        self.prep.view.close_views()
        self.profile.close_worker()
        if self.results is not None:
            self.results.view.close_views()
        super().closeEvent(event)
