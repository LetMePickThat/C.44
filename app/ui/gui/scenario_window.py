#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO_WINDOW -- the scenario tool, separate from the mission preparation (user, 29 October 2026: "sortir
complètement la partie scénario de l'outil Pmiss, et en faire un outil complètement séparé pour l'instant"): one
header line (the menu of the scenario's files, "Propagate" on the right when the scenario is too large for the
automatic propagation), the scenario editor and its 3D views with the playback (ui/common/scenario_tab.py,
ui/common/sim_view.py), the file name, the validation and the propagation's state in the status bar (in the
rationalised look, as the Player since 13 December 2026: the function keys on top of the left column, the
validation and the propagation's state at its foot, the file name in the window's title, no status bar). P1 (user, 29 October
2026): the tool starts on the 3D view alone, its editor and controls shown once a file is created (its properties
asked in a dialog) or opened. The mission file the
scenario names is drawn in the ship view; "Export mission at t" writes the mission with the scenario's navigation
and sky at t, for the mission-preparation tool.
"""
from __future__ import annotations

from typing import Optional

from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QShortcut, QVBoxLayout, QWidget

from radar.rf import geometry as geo
from ui import theme
from ui.common import controls as uc
from ui.common.look import GRID_RES_DEG, HEADER_STYLE, PRIMARY_STYLE
from ui.common.scenario_tab import ScenarioTab

TITLE = "Scenario Editor"


class ScenarioWindow(QMainWindow):
    def changeEvent(self, event) -> None:
        """Back to the front: the work file re-read if another tool changed it (user, 11 November 2026)."""
        super().changeEvent(event)
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            try:
                self.scenario.check_external()
            except Exception:  # noqa: BLE001 -- a convenience: never blocks the editor
                pass

    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.grid = geo.SphereGrid(res_deg=GRID_RES_DEG)
        self.scenario = ScenarioTab(self.grid)
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        header = QFrame()
        header.setObjectName("header")
        header.setStyleSheet(HEADER_STYLE)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 8, 4)
        hl.addWidget(uc.menu_button("File", self.menu, tip="The scenario's files (Ctrl+N / O / S)", arrow=False))
        hl.addStretch(1)
        if theme.rationalised():                # File | Tools | Help in a menu bar, as the other tools (ui/theme/chrome)
            from ui.theme import chrome
            header.setVisible(False)
            chrome.install_menu_bar(self, self.menu, lambda: uc.show_about(self, TITLE),   # (on top of the left
                                    place=lambda bar: setattr(self, "_column",                # column)
                                                              chrome.keys_on_column(self.scenario._split)))
        prop = self.scenario.primary_action()
        if prop is not None:
            prop.setStyleSheet(PRIMARY_STYLE)         # (in the status bar, status_widgets)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(header)
        cl.addWidget(self.scenario, 1)
        self.setCentralWidget(central)
        holder = getattr(self, "_column", None)
        if holder is not None:
            # as the Player (user, 13 December 2026): no status bar; the validation, then the propagation's state and
            # its bar on one line, at the foot of the left column under a grey rule; no start hint (user, 13 December
            # 2026: removed, the rule just above the validation); no file name (in the window's title)
            from ui.theme import chrome
            state, bar = self.scenario.preview.status_widgets() if hasattr(self.scenario.preview, "status_widgets") \
                else (QLabel(), QLabel())
            self._hint = chrome.column_foot(holder, None, [[(self.scenario.status, 0)], [(state, 1), (bar, 0)]])
            self.scenario.file_label.setVisible(False)
            self.statusBar().hide()
        else:
            self._hint = None
            for w in self.scenario.status_widgets():
                self.statusBar().addWidget(w)
        for key, cmd in ((QKeySequence.New, "new"), (QKeySequence.Open, "open"), (QKeySequence.Save, "save"),
                         (QKeySequence("Ctrl+Shift+S"), "save_as")):
            QShortcut(key, self, activated=lambda c=cmd: getattr(self.scenario, c)())
        self.scenario.title_changed.connect(lambda name: (self.setWindowTitle(f"{TITLE} - {name}"),
                                                          self._set_pause_loaded(name),
                                                          self.statusBar().clearMessage(),
                                                          self._hint is not None and self._hint.setVisible(False)))
        if self._hint is None:
            self.statusBar().showMessage("Create a scenario (New...) or open one (Open...) from the File menu")
        if path:
            self.scenario.open_path(path)

    def _set_pause_loaded(self, name: str) -> None:
        """The pause menu told the file's name (C1: no longer parsed from the window's title)."""
        if theme.rationalised():
            from ui.theme import chrome
            chrome.set_loaded(self, name)

    def _fill_menu(self) -> None:
        """The scenario's files; before a file is created or opened, only New and Open (P1)."""
        self.menu.clear()
        for text, slot, icon in self.scenario.file_commands():
            act = self.menu.addAction(text, slot)
            ic = uc.std_icon(self, icon)
            if ic is not None:
                act.setIcon(ic)
            act.setEnabled(self.scenario.loaded or text in ("New...", "Open..."))
        self.menu.addSeparator()
        self.menu.addAction("About...", lambda: uc.show_about(self, "Scenario Editor"))

    def show_default(self) -> None:
        """At start, maximised on its screen (user, 29 October 2026): the whole screen but the task bar, the title
        bar kept."""
        from ui.theme.chrome import show_maximized
        show_maximized(self)                              # (user, 15 December 2026: the whole screen)

    def closeEvent(self, event) -> None:
        if not self.scenario._confirm_discard():          # unsaved changes (pass V3, as the mission preparation)
            event.ignore()
            return
        if hasattr(self.scenario.preview, "stop_background"):
            self.scenario.preview.stop_background()
        view = getattr(self.scenario.preview, "plotter", None)
        if view is not None:
            view.close()
        super().closeEvent(event)
