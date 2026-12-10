#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLAYER_WINDOW -- the Radar Mission Player (RMPv2 R5-min; user, 10 December 2026: "une interface dédiée, qui charge un
fichier mission préparé dans le scenario editor puis le RMP, et permet de le jouer du point de vue radar"; one
application for everything is a V2 matter).

  open      a work file prepared in the Scenario Editor, then computed in the mission preparation: refused with the
            reason when it has no scenario, no exact calculation kept at the mission's instant t_nav, a cancelled one,
            or one of a mission changed since; a verdict other than OK is said and played only on the user's yes.
  shown     the run of the flight plan (sim.engine journal: the Truth the radar's oracle answers from, not the
            editor's approximate preview), its mission's volumes, the ship view at start; the 3D view of the editor
            (gui/sim_view.SimView), nothing editable.
  played    the radar layer (gui/radar_layer.py): its plan rebuilt in the background when its cache is missing or
            stale (progress in the status bar), then the clock drives the engine, x1 to x100, x asked / x achieved.
  output    the display only: the work file is never written.
"""
from __future__ import annotations

import os
from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QShortcut,
                             QSplitter, QVBoxLayout, QWidget)

from core.rf import geometry as geo
from gui import controls as uc
from gui.main_window import GRID_RES_DEG, HEADER_STYLE

TITLE = "Radar Mission Player"
SCENARIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenarios")


class PlayerError(Exception):
    pass


def check_work_file(path: str):
    """(scenario, mission, verdict state) of a work file the player can play; PlayerError with the reason else."""
    from loop import plan as lp
    from sim import document
    try:
        doc = document.load(path)
    except document.DocumentError as exc:
        raise PlayerError(str(exc)) from None
    if doc.scenario is None:
        raise PlayerError("no scenario in this file: prepare it in the Scenario Editor first")
    try:
        mission = document.working_mission(doc, path)
        t_nav = float(mission[document.LINK_KEY]["t_s"])
        entry = lp.select(document.kept_entries(mission.get(document.RESULTS_KEY)), t_nav,
                          document.mission_signature(mission))
    except lp.PlanError as exc:
        raise PlayerError(str(exc)) from None
    except (KeyError, TypeError, ValueError) as exc:
        raise PlayerError(f"no mission linked to the scenario at an instant ({exc}): export it from the Scenario "
                          f"Editor, then run its exact calculation in the mission preparation") from None
    exact = entry["exact"]
    if exact.get("cancelled"):
        raise PlayerError("the exact calculation kept was cancelled: run it again in the mission preparation")
    state = (exact.get("verdict") or {}).get("state")
    return doc.scenario, mission, state


class PlayerWindow(QMainWindow):
    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.path: Optional[str] = None
        from gui.sim_view import SimView
        self.view = SimView(geo.SphereGrid(res_deg=GRID_RES_DEG), get_path=lambda: self.path)
        self.view.node.enabled = False                  # (nothing edited here)
        self.view.radar.failed.connect(self._radar_failed)
        self.menu = QMenu(self)
        act = self.menu.addAction("Open mission...", self.open)
        ic = uc.std_icon(self, "SP_DialogOpenButton")
        if ic is not None:
            act.setIcon(ic)
        self.menu.addSeparator()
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
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.view.side_panel)
        split.addWidget(self.view)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(header)
        cl.addWidget(split, 1)
        self.setCentralWidget(central)
        for w in self.view.status_widgets():
            self.statusBar().addWidget(w)
        QShortcut(QKeySequence.Open, self, activated=self.open)
        self.view.set_controls_visible(False)            # (the 3D view alone until a mission is opened)
        self.statusBar().showMessage("Open a prepared mission (File > Open mission...)")
        if path:
            self.open_path(path)

    # ------------------------------------------------------------------------------------------------ files
    def open(self) -> None:
        start = os.path.dirname(self.path) if self.path else SCENARIO_DIR
        path, _f = QFileDialog.getOpenFileName(self, "Open mission", start, "Work files (*.json)")
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        """The work file checked, its flight plan's run shown in the ship view, its radar prepared then played."""
        path = os.path.abspath(path)
        try:
            sc, mission, state = check_work_file(path)
        except PlayerError as exc:
            QMessageBox.warning(self, TITLE, f"{os.path.basename(path)} cannot be played:\n\n{exc}")
            return
        if state != "OK":
            ans = QMessageBox.question(
                self, TITLE, f"The exact calculation kept for {os.path.basename(path)} has the verdict "
                f"{state or 'unknown'}, not OK.\n\nPlay it anyway?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
        self.view.stop_radar()
        self.path = path
        self.file_label.setText(os.path.basename(path))
        self.setWindowTitle(f"{TITLE} - {os.path.basename(path)}")
        self.statusBar().clearMessage()
        self.view.set_controls_visible(True)
        self.view.set_mission(mission)
        self.view.set_view("ship")
        self._show_truth(sc)
        self.view.start_radar(path)

    def _show_truth(self, sc: dict) -> None:
        """The flight plan's run (the Truth the radar plays against) when it is already on disk; else it is computed
        by the radar's setup, and shown when the radar is ready."""
        from sim import document, engine
        npz = engine.journal_paths(document.flight_plan_path(sc))[0]
        if not os.path.exists(npz):
            self.view.radar.ready.connect(self._show_truth_later)
            return
        sc_run, truth, g, _nav, _meta = engine.load_journal(npz)
        self.view.t = 0.0
        self.view._reframe_next = True
        self.view.show_run(sc_run, truth, g, label="flight plan run")
        self.view.set_valid(True)

    def _show_truth_later(self) -> None:
        try:
            self.view.radar.ready.disconnect(self._show_truth_later)
        except TypeError:
            pass
        from sim import run as srun
        if self.path:
            self._show_truth(srun.load_scenario(self.path))

    def _radar_failed(self, msg: str) -> None:
        QMessageBox.warning(self, TITLE, f"The radar could not be prepared:\n\n{msg}")

    # ------------------------------------------------------------------------------------------------ window
    def show_default(self) -> None:
        self.showMaximized()

    def closeEvent(self, event) -> None:
        self.view.stop_background()
        self.view.plotter.close()
        super().closeEvent(event)
