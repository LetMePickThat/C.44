#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLAYER_WINDOW -- the Radar Mission Player (RMPv2 R5-min; user, 10 December 2026: "une interface dédiée, qui charge un
fichier mission préparé dans le scenario editor puis le RMP, et permet de le jouer du point de vue radar"; one
application for everything is a V2 matter).

  open      a work file prepared in the Scenario Editor, then computed in the mission preparation: refused with the
            reason when it has no scenario, no exact calculation kept at the mission's instant t_nav, a cancelled one,
            or one of a mission changed since; a verdict other than OK is said and played only on the user's yes.
  shown     the run of the flight plan (truth.engine journal: the Truth the radar's oracle answers from, not the
            editor's approximate preview), its mission's volumes, the ship view at start; the 3D view of the editor
            (gui/sim_view.SimView), nothing editable.
  played    the radar layer (ui/common/radar_layer.py): its plan rebuilt in the background when its cache is missing or
            stale (progress at the foot of the left column), then the clock drives the engine, x1 to x100, x asked / x achieved.
  output    the display only: the work file is never written.
  live      RTT-3/4 (Realtime_truth_specification.md, user 15 December 2026): with sim.stream.in_player (the default)
            no journal: the engine process propagates the truth as the play goes and shares its look-ahead record
            (sim.stream.lookahead_s ahead); the view shows that record, its growth taken every
            sim.stream.display_refresh_ms (SimView.grow_run); the real-time model only.
  model     RT-6 (Realtime_pointing_model.md section 12, 13 December 2026): Tools > Radar model chooses what the radar
            plays: the real-time model (the default, tool.display.rt.player_model), the mission plans (greyed without
            a current set), RULES LIGHT online; a choice restarts the radar on the open file at the instant shown.
"""
from __future__ import annotations

import os
from typing import Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QActionGroup, QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu,
                             QMessageBox, QShortcut, QSplitter, QVBoxLayout, QWidget)

from radar.rf import geometry as geo
from ui import theme
from ui.common import controls as uc
from ui.common.look import GRID_RES_DEG, HEADER_STYLE
from ui.theme import chrome

TITLE = "Radar Mission Player"
MODELS = (("realtime", "Real-time model"), ("mission_plans", "Mission plans"), ("light_online", "RULES LIGHT online"))
SCENARIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scenarios")


class PlayerWindow(QMainWindow):
    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.path: Optional[str] = None
        self._build_view()
        self._build_panels()
        header = self._build_menus()
        split = self._build_columns()
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(header)
        cl.addWidget(split, 1)
        self.setCentralWidget(central)
        self._build_foot()
        QShortcut(QKeySequence.Open, self, activated=self.open)
        self.view.set_controls_visible(False)            # (the 3D view alone until a mission is opened)
        if path:
            self.open_path(path)

    # ------------------------------------------------------------------------------------------------ build
    def _build_view(self) -> None:
        """The 3D view (SimView, nothing edited), its view keys at start, the shared record's growth timer (RTT-4)."""
        from ui.common.sim_view import SimView
        self.view = SimView(geo.SphereGrid(res_deg=GRID_RES_DEG), get_path=lambda: self.path)
        self.view.node.enabled = False                  # (nothing edited here)
        from ui.common.sim_view import VIEW_KEYS_AT_START
        self.view.set_view_keys(VIEW_KEYS_AT_START)     # (VIEW-TOGGLES, user 14 December 2026: TAC DISP alone at start)
        self.view.radar.failed.connect(self._radar_failed)
        from truth.stream import stream_settings
        self._grow = QTimer(self)                           # RTT-4: the shared record's growth taken
        self._grow.setInterval(int(round(stream_settings()["display_refresh_ms"])))
        self._grow.timeout.connect(self._grow_truth)
        self._grow_key = None

    def _build_panels(self) -> None:
        """The launch cells above RADAR STATUS, Info and OWNSHIP MANOEUVRES in a middle column (self.mid), the live
        events panel wired to the view and the radar."""
        from ui.common.cells_panel import CellsPanel
        self.cells = CellsPanel()                           # the launch cells, above RADAR STATUS (user, 13 December 2026)
        right = self.view.info_panel.layout()
        right.insertWidget(right.indexOf(self.view.status_box.box), self.cells.box)
        self.cells.cellClicked.connect(lambda c: self.view.show_info_of(lambda: self.cells.info_text(c)))
        from ui.common.live_events_panel import LiveEventsPanel, ViewNodeHost
        self.live = LiveEventsPanel(lambda: self.view.t, lambda: self.view.scenario_duration(), self,   # RTT-5a (B11)
                                    host=ViewNodeHost(self.view),                  # (RTT-5a2: the manoeuvre node)
                                    sc=lambda: self.view.sc, selected=lambda: self.view.selected,   # (DW-4 L1)
                                    tracks=lambda: self.view.live_track_ids(),     # (RV-5: the dialog's radar group)
                                    truth_on=lambda: bool(self.view.view_keys["truth"]))   # (RV-0.4)
        # U5 (user, 15 December 2026): Info and OWNSHIP MANOEUVRES in a column of their own, where ALARMS was
        right.removeWidget(self.view.info_box)
        right.setStretchFactor(self.view.status_box.box, 1)   # (the launch cells whole above, RADAR STATUS the rest)
        self.mid = QWidget()
        mv = QVBoxLayout(self.mid)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(0)
        mv.addWidget(self.view.info_box, 1)
        mv.addWidget(self.live.box, 0)
        self.live.add_requested.connect(self.view.radar.add_live_event)
        self.live.cancel_requested.connect(self.view.radar.cancel_live_event)
        self.view.live_line_picked.connect(self.live.select_key)   # (U6: a mark clicked, its line selected)
        self.view.launch_requested.connect(self.live.open_launch)  # (DW-4 L1: "Launch RV at <object>")
        self.view.launch_track_requested.connect(self.live.open_launch_tracks)   # (RV-5: "Launch RV at T0xx")
        self.view.radar.live_events_changed.connect(self._live_changed)
        self.view.radar.event_refused.connect(lambda msg: QMessageBox.warning(self, TITLE, msg))

    def _build_menus(self) -> QFrame:
        """File (self.menu), Tools > Radar model (RT-6) and "Add ownship manoeuvre...": in the menu bar of the pause
        menu (rationalised look), else in the header's File button. Returns the header (hidden in the rationalised
        look)."""
        self.menu = QMenu(self)
        act = self.menu.addAction("Open mission...", self.open)
        ic = uc.std_icon(self, "SP_DialogOpenButton")
        if ic is not None:
            act.setIcon(ic)
        self.menu.addSeparator()
        from radar.loop.replan import PLAYER_MODEL
        from truth.stream import stream_settings
        live_truth = bool(stream_settings()["in_player"])     # (V8: the live truth plays the real-time model only)
        self.model = "realtime" if live_truth else PLAYER_MODEL   # RT-6, [D] #48: the model the radar plays
        self.model_menu = QMenu("Radar model", self)
        grp = QActionGroup(self)
        grp.setExclusive(True)
        self._model_acts = {}
        for key, text in (tuple(m for m in MODELS if m[0] == "realtime") if live_truth else MODELS):
            a = self.model_menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(key == self.model)
            grp.addAction(a)
            a.triggered.connect(lambda _c=False, k=key: self.set_model(k))
            self._model_acts[key] = a
        self.menu.addAction("About...", lambda: uc.show_about(self, TITLE))
        header = QFrame()
        header.setObjectName("header")
        header.setStyleSheet(HEADER_STYLE)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 8, 4)
        hl.addWidget(uc.menu_button("File", self.menu, tip="Open a prepared work file (Ctrl+O)", arrow=False))
        self.file_label = QLabel()
        hl.addWidget(self.file_label)
        hl.addStretch(1)
        if theme.rationalised():                # File | Tools | Help in a menu bar, as the other tools (ui/theme/chrome:
            header.setVisible(False)            # shown in the pause menu); the file's name in the title
            chrome.install_menu_bar(self, self.menu, lambda: uc.show_about(self, TITLE),   # (on top of the left
                                    place=lambda bar: setattr(self, "_keys", bar))            # column)
        tools = next((a.menu() for a in (getattr(self, "_keys", None).actions() if getattr(self, "_keys", None)
                                         is not None else []) if a.menu() is not None
                      and a.text().replace("&", "") == "Tools"), None)
        if tools is not None:                   # (RT-6: Tools > Radar model; File in the classic look)
            tools.addSeparator()
            tools.addMenu(self.model_menu)
        else:
            self.menu.insertMenu(self.menu.actions()[-1], self.model_menu)
        self._live_act = (tools if tools is not None else self.menu).addAction(   # RTT-5a (B9)
            "Add ownship manoeuvre...", lambda: self.live.open_dialog())
        self._live_act.setEnabled(False)
        return header

    def _build_columns(self) -> QSplitter:
        """The left column (options, then Info / OWNSHIP MANOEUVRES), the view, the right column (tactical
        information) in one splitter, their widths fitted to the screen now and at each HMI SIZE. Returns it."""
        split = QSplitter(Qt.Horizontal)
        # left: the system's and the UI's setting, then Info and OWNSHIP MANOEUVRES (U4-U5, user 15 December 2026:
        # ALARMS removed, ui/common/alarms_panel.py kept unused, Info and OWNSHIP MANOEUVRES where it was), the two
        # columns starting at the top (File / Tools / Help in the pause menu, Esc: user 13 December 2026)
        left = QWidget()
        ll = QHBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        if theme.rationalised():                         # (the options column alone, the rule between the columns
            col = QWidget()                              #  from the top: user 13 Dec 2026)
            cv = QVBoxLayout(col)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(0)
            cv.addWidget(self.view.side_panel, 1)
            self._column = col
            ll.addWidget(col)
        else:
            ll.addWidget(self.view.side_panel)
        ll.addWidget(chrome.rule(vertical=True))
        acol = QWidget()
        av = QVBoxLayout(acol)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(0)
        av.addWidget(self.mid, 1)
        ll.addWidget(acol)
        self._left = left
        split.addWidget(left)
        split.addWidget(self.view)
        split.addWidget(self.view.info_panel)            # right: the tactical information (user, 13 December 2026)
        for i in range(split.count()):
            split.setStretchFactor(i, 1 if split.widget(i) is self.view else 0)
        split.setChildrenCollapsible(False)              # (no column dragged to nothing: Rationalised_UI_spec 13.1)
        self._split = split
        self._info_least = self.view.info_panel.minimumWidth()   # (the right column's own least width, sim_view)
        if theme.rationalised():
            chrome.rule_handles(split, self.view)        # (the rules meet the dividing lines: user 13 Dec 2026)
        self._fit_columns()                              # now: the least widths fit the screen before the window shows
        QTimer.singleShot(0, self._fit_columns)
        if theme.rationalised():                         # (again at each HMI SIZE: at once, after the columns' own least
            theme.on_hmi(split, lambda _s: (self._fit_columns(),          # widths, so the window never outgrows its
                                            QTimer.singleShot(0, self._fit_columns)))   # screen; then once laid out)
        return split

    def _build_foot(self) -> None:
        """The radar's state and its progress: at the foot of the left column (rationalised look), else in the status
        bar."""
        holder = getattr(self, "_column", None)
        if holder is not None:
            # the radar's state and its progress at the foot of the left column, no status bar, no start hint, no
            # file name (in the title), a grey rule above (user, 13 December 2026); the state cut to the column,
            # never widening it
            state, bar = self.view.status_widgets()
            chrome.column_foot(holder, None, [[(state, 1), (bar, 0)]])
            self.statusBar().hide()
        else:                                            # (the classic look: the former status bar)
            for w in self.view.status_widgets():
                self.statusBar().addWidget(w)
            self.statusBar().showMessage("Open a prepared mission (File > Open mission...)")

    # ------------------------------------------------------------------------------------------------ files
    def open(self) -> None:
        start = os.path.dirname(self.path) if self.path else SCENARIO_DIR
        path, _f = QFileDialog.getOpenFileName(self, "Open mission", start, "Work files (*.json)")
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        """The work file checked, its flight plan's run shown in the global view, its radar prepared then played."""
        from sim import document
        path = os.path.abspath(path)
        try:
            sc, mission, state = document.playable(path)
        except document.NotPlayable as exc:
            QMessageBox.warning(self, TITLE, f"{os.path.basename(path)} cannot be played:\n\n{exc}")
            return
        if "mission_plans" in self._model_acts:
            self._model_acts["mission_plans"].setEnabled(state != document.NO_PLANS)
        if state not in ("OK", document.NO_PLANS):
            ans = QMessageBox.question(
                self, TITLE, f"The mission plans of {os.path.basename(path)} have the verdict "
                f"{state or 'unknown'}, not OK.\n\nPlay it anyway?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
        self._stop_radar()
        self.path = path
        self.file_label.setText(os.path.basename(path))
        self.setWindowTitle(f"{TITLE} - {os.path.basename(path)}")
        chrome.set_loaded(self, os.path.basename(path))   # (the pause menu: PAUSED - <file>)
        self.statusBar().clearMessage()
        self.view.set_controls_visible(True)
        self.view.show_info_of(None)                 # (a cell of the former scenario: gone)
        self.cells.set_scenario(sc)
        self.view.set_mission(mission)
        self.view.set_view("global")                 # (the Player starts in the global view: user, 13 December 2026)
        self._show_truth(sc)
        self.view.start_radar(path, model=self.model)

    def set_model(self, model: str) -> None:
        """RT-6: the model the radar plays; the radar restarted on the open file at the instant shown."""
        self.model = model
        for k, a in self._model_acts.items():
            a.setChecked(k == model)
        if self.path:
            self._stop_radar()
            from truth.stream import stream_settings
            if stream_settings()["in_player"]:          # (RTT-4: the new process's record followed once ready)
                self._follow_stream()
            self.view.start_radar(self.path, model=model)

    def _stop_radar(self) -> None:
        """The radar stopped before a new start (another file, another model): the live manoeuvres off (offered
        again once the new radar is ready) and the former run's lines cleared from OWNSHIP MANOEUVRES."""
        self.view.stop_radar()
        self._live_enabled(False)
        self.live.set_lines([])

    @staticmethod
    def _connect_once(signal, slot) -> None:
        """slot connected to signal once (a connection left by a former call taken away first)."""
        PlayerWindow._disconnect(signal, slot)
        signal.connect(slot)

    @staticmethod
    def _disconnect(signal, slot) -> None:
        try:
            signal.disconnect(slot)
        except TypeError:                               # (not connected)
            pass

    def _follow_stream(self) -> None:
        """RTT-4: the live record shown once the radar is ready (_show_stream), its growth followed then."""
        self._grow.stop()
        self._connect_once(self.view.radar.ready, self._show_stream)

    def _show_truth(self, sc: dict) -> None:
        """The flight plan's run (the Truth the radar plays against) when it is already on disk; else it is computed
        by the radar's setup, and shown when the radar is ready. RTT-4: the truth propagated live (sim.stream.
        in_player): the engine process's shared record, shown when the radar is ready."""
        from sim import document
        from truth import engine
        from truth.stream import stream_settings
        if stream_settings()["in_player"]:
            self._follow_stream()
            return
        self._grow.stop()
        npz = engine.journal_paths(document.flight_plan_path(sc))[0]
        if not os.path.exists(npz):
            self._connect_once(self.view.radar.ready, self._show_truth_later)   # (once, however many opens)
            return
        sc_run, truth, g, _nav, _meta = engine.load_journal(npz)
        self.view.t = 0.0
        self.view._view_cams = {}                    # (another scenario: every view at its default place again,
        self.view._reframe_next = True               # user 13 December 2026)
        self.view.show_run(sc_run, truth, g, label="flight plan run")
        self.view.set_valid(True)

    def _show_stream(self) -> None:
        """RTT-4: the live record shown once the radar is ready, then followed as it grows."""
        self._disconnect(self.view.radar.ready, self._show_stream)
        got = self.view.radar.truth_views()
        if got is None:
            return
        h, truth, g = got
        sc = self.view.radar.setup.sc
        self.view.t = float(self.view.radar.t)
        self.view._view_cams = {}
        self.view._reframe_next = True
        self.view.show_run(sc, truth, g, label="truth (live)")
        self.view.set_valid(True)
        self._grow_key = (h["j_log"], h["epoch"], h["geo_n"], h["gen"], self.view.radar.lists_seq)
        self._grow.start()
        self._live_enabled(True)                     # (RTT-5a: the ownship's manoeuvres on a truth played live)
        self.live.set_lines(self.view.radar.live_lines)   # (RTT-5a3: the scenario's own from the start)

    def _grow_truth(self) -> None:
        """RTT-4: the shared record's views renewed when it grew, was rewritten (seek back) or its lists changed
        (timed as view.grow: 22 December 2026, the part of the display's time no section covered)."""
        from ui.common.player_perf import Timed
        with Timed(getattr(self.view.radar, "perf", None), "view.grow"):
            self._grow_truth_now()

    def _grow_truth_now(self) -> None:
        rd = self.view.radar
        if rd.shared is None or self.view.truth is None:
            self._grow.stop()
            self._live_enabled(False)
            return
        self.live.refresh()                          # (RTT-5a: played / still to come at the instant shown)
        self._cells_now()                            # (DW-4 L8: the cells at the instant played)
        h = rd.shared.header()
        key = (h["j_log"], h["epoch"], h["geo_n"], h["gen"], rd.lists_seq)   # (DW-2: a new generation too)
        if key == self._grow_key:
            return
        self._grow_key = key
        _h, truth, g = rd.truth_views()
        self.view.grow_run(truth, g, key=("epoch", int(h["epoch"])))   # (the epoch read above: a seek's rewrite)

    def _cells_now(self) -> None:
        """DW-4 L8 (user, 16 December 2026): the launch cells at the instant shown, after the ownship's launches up
        to it (the scenario run: its scripted launches and those added live; a seek back gives the rounds back)."""
        from truth import cells as cl
        sc = self.view.sc
        if sc is not None:
            self.cells.set_cells(cl.state_at(sc, float(self.view.t)))

    def _live_enabled(self, on: bool) -> None:
        """RTT-5a: the ownship's live manoeuvres offered (the truth played live, the radar ready) or not."""
        self.live.set_enabled(on)
        self._live_act.setEnabled(on)
        self.view.launch_offered = on                # (DW-4 L1: the truth object's "Launch RV at <object>")
        if not on and self.view.node.target is not None:   # (RTT-5a2: no draft node left on another run)
            self.view.edit_manoeuvre(None)
        self.view.node.enabled = on
        self.view.live_marks = on                       # (U6 / U7: the manoeuvres to come and LOCKED on the path)

    def _live_changed(self) -> None:
        """RTT-5a: the live events in force and the scenario holding them (the view's marks and attitudes)."""
        rd = self.view.radar
        self.live.set_lines(rd.live_lines)           # (RTT-5a3: the scenario's manoeuvres and the live ones)
        if rd.live_sc is not None and self.view.sc is not None:
            self.view.sc = rd.live_sc                # (taken by the next growth of the record: it follows each event)

    def _show_truth_later(self) -> None:
        """The journal path (sim.stream.in_player false): the flight plan's run, computed by the radar's setup, shown
        once the radar is ready."""
        self._disconnect(self.view.radar.ready, self._show_truth_later)
        from sim import run as srun
        if self.path:
            self._show_truth(srun.load_scenario(self.path))

    def _radar_failed(self, msg: str) -> None:
        QMessageBox.warning(self, TITLE, f"The radar could not be prepared:\n\n{msg}")

    # ------------------------------------------------------------------------------------------------ window
    def _room(self) -> int:
        """px: the columns' room: the splitter's width, never more than its screen's available width (the window
        fits its screen); the screen's whole width in full screen; before the window shows, that width itself."""
        h = self.windowHandle()
        scr = (h.screen() if h is not None else None) or QApplication.primaryScreen()
        w = self._split.width()
        if scr is None:
            return w
        area = scr.geometry() if self.isFullScreen() else scr.availableGeometry()
        return min(w, area.width()) if self.isVisible() else area.width()

    def _fit_columns(self) -> None:
        """The columns' widths (Rationalised_UI_spec.md sections 13 and 13.1; U6-U7, user 15 December 2026). Wide
        enough (the 32:9 screen): the options, then Info / OWNSHIP MANOEUVRES at Info's width, the launch cells' column
        at the width they need, the 3D view the rest. Narrower (a 16:10 screen, display scaling): the 3D view gives way
        first, down to its least width (its plotter's); then the Info column and the right column, in proportion to
        what each can give, down to their least widths; then, at the very least, those three in proportion to their
        least widths. The options column keeps its keys' width. Every column keeps a width (none collapsed) and the
        least widths are set to the sizes given, so the window always fits its screen."""
        split = self._split
        total = self._room()
        opts = self.view.side_width()
        mid_w = self.view.info_width()                   # (U6: Info's own width)
        side = opts + mid_w + 1
        info = self.cells.decided_width() + 8            # (U7: the launch cells at their decided side)
        floor = self.view.plotter.minimumWidth()
        if total - side - info >= floor:                 # a wide screen
            self.mid.setMinimumWidth(mid_w)
            self.view.setMinimumWidth(floor)
            self.view.info_panel.setMinimumWidth(min(self._info_least, info))
            split.setSizes([side, total - side - info, info])
            return
        room = max(0, total - split.handleWidth() * (split.count() - 1) - opts - 1)
        want = [mid_w, floor, info]                      # Info, the 3D view, the right column
        least = [max(1, min(mid_w, self._info_least)), floor, max(1, min(info, self.cells.least_width() + 8))]
        give = [want[0] - least[0], 0, want[2] - least[2]]
        excess = sum(want) - room
        if 0 < excess <= sum(give):                      # Info and the right column give way in proportion
            cut0 = round(excess * give[0] / sum(give))
            sizes = [want[0] - cut0, floor, want[2] - (excess - cut0)]
        elif excess <= 0:
            sizes = [want[0], room - want[0] - want[2], want[2]]
        else:                                            # below every least width: the three in proportion to them
            k = room / float(sum(least))
            sizes = [max(1, int(x * k)) for x in least]
        self.mid.setMinimumWidth(sizes[0])
        self.view.setMinimumWidth(min(floor, sizes[1]))
        self.view.info_panel.setMinimumWidth(min(self._info_least, sizes[2]))
        split.setSizes([opts + 1 + sizes[0], sizes[1], sizes[2]])

    def show_default(self) -> None:
        from ui.theme.chrome import show_maximized
        show_maximized(self)                              # (user, 15 December 2026: the whole screen)
        h = self.windowHandle()                          # (moved to another screen: the columns fitted to it)
        if h is not None:
            h.screenChanged.connect(lambda _s: QTimer.singleShot(0, self._fit_columns))

    def closeEvent(self, event) -> None:
        self._grow.stop()
        self.view.stop_background()
        self.view.plotter.close()
        super().closeEvent(event)
