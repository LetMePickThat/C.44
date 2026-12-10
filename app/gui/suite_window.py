#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SUITE_WINDOW -- Radar Suite, the three tools in one application (a development trial: the Scenario Editor, the
mission preparation and the Radar Mission Player stay as they are; proposal accepted by the user, 10 December 2026,
values 1-8 [D]):
  three layers, one work file, one reading direction:
    1 SCENARIO  "In which world?"            the ship, the bodies, the flight plan, the threats      (writes the scenario)
    2 MISSION   "What must the radar do?"    the volumes, the plan computed, its profile and results (writes the mission)
    3 PLAY      "What does the radar see?"   the mission played from the radar's point of view       (writes nothing)
  the step bar on top (always visible): each layer's state (saved / modified, plan and verdict, ready / blocked),
  Ctrl+1 / 2 / 3; under it the layer's banner in its own colour (ochre / blue / anthracite): its name, one sentence of
  what is done there, its sub-tabs and its one primary action; the File menu common to the three (the work file).
Steps: G0 the shell (this file: the bar, the banners, the colours, the File menu, the layers empty), G1 the Scenario
layer, G2 the Mission layer, G3 the Play layer, G4 the states, blocks and "go to" links, G5 menus and status bars.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QShortcut,
                             QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from gui import controls as uc

TITLE = "Radar Suite"
SCENARIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenarios")

# the layers: key, name, question, sentence of the banner, colour, primary action, sub-tabs, step that fills it
LAYERS = (
    {"key": "scenario", "name": "SCENARIO", "question": "In which world?", "colour": "#B07D2B",
     "sentence": "Build the world: the ship, the bodies, the flight plan, the threats.",
     "primary": "Simulate the flight plan", "tabs": (), "step": "G1"},
    {"key": "mission", "name": "MISSION", "question": "What must the radar do?", "colour": "#2B5797",
     "sentence": "Define what the radar must do, then compute its plan.",
     "primary": "Compute", "tabs": ("Preparation", "Profile", "Results"), "step": "G2"},
    {"key": "play", "name": "PLAY", "question": "What does the radar see?", "colour": "#3A3F44",
     "sentence": "Play the mission from the radar's point of view, x1 to x100, truth or CMS view.",
     "primary": "Play", "tabs": (), "step": "G3", "readonly": True},
)
PLAYING_EDGE = "#C0392B"           # the Play layer's banner while the mission is played (G3)
MUTED = "#8a8a8a"


def _hex_mix(c: str, w: float) -> str:
    """c lightened towards white by w (0: c, 1: white)."""
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(int(x + (255 - x) * w) for x in (r, g, b)))


class StepBar(QFrame):
    """The three steps, left to right, each a button with its state line; the current one in its layer's colour."""

    def __init__(self, on_pick):
        super().__init__()
        self.setObjectName("stepbar")
        self.setStyleSheet("#stepbar {background: #f4f4f4; border-bottom: 1px solid #d0d0d0}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(6)
        self.buttons: List[QToolButton] = []
        self.states: List[str] = [""] * len(LAYERS)
        for i, L in enumerate(LAYERS):
            if i:
                arrow = QLabel("──▶")
                arrow.setStyleSheet(f"color: {MUTED}")
                lay.addWidget(arrow)
            b = QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"{L['name'].title()}: {L['question']} (Ctrl+{i + 1})")
            b.clicked.connect(lambda _c=False, k=i: on_pick(k))
            lay.addWidget(b)
            self.buttons.append(b)
        lay.addStretch(1)
        self.current = 0

    def set_state(self, i: int, text: str) -> None:
        self.states[i] = text
        self._paint()

    def set_current(self, i: int) -> None:
        self.current = i
        self._paint()

    def _paint(self) -> None:
        for i, (b, L) in enumerate(zip(self.buttons, LAYERS)):
            on = i == self.current
            c = L["colour"]
            b.setText(f"{i + 1}  {L['name']}" + (f"   {self.states[i]}" if self.states[i] else ""))
            b.setStyleSheet(
                f"QToolButton {{padding: 5px 14px; border-radius: 4px; font-weight: {'bold' if on else 'normal'};"
                f" color: {'white' if on else c}; background: {c if on else _hex_mix(c, 0.88)};"
                f" border: 1px solid {c}}}")


class LayerBanner(QFrame):
    """A layer's banner: its name in large, its sentence, its sub-tabs, its one primary action (read-only mark for
    Play), in its colour."""

    def __init__(self, L: dict):
        super().__init__()
        self.L = L
        self.setObjectName("banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(14)
        name = QLabel(L["name"])
        name.setStyleSheet("color: white; font-size: 18pt; font-weight: bold; letter-spacing: 2px")
        lay.addWidget(name)
        text = QLabel(L["sentence"] + ("   \U0001F512 read-only" if L.get("readonly") else ""))
        text.setStyleSheet("color: white")
        lay.addWidget(text)
        self.tabs_box = QHBoxLayout()                       # (the layer's sub-tabs, filled from G1 on)
        self.tabs_box.setSpacing(4)
        lay.addLayout(self.tabs_box)
        self.tab_buttons: List[QToolButton] = []
        for t in L["tabs"]:
            b = QToolButton()
            b.setText(t)
            b.setEnabled(False)
            b.setToolTip(f"with {L['step']}")
            b.setStyleSheet("QToolButton {color: white; background: transparent; border: 1px solid white;"
                            " border-radius: 3px; padding: 3px 10px} QToolButton:disabled {color: #d0d0d0;"
                            " border-color: #d0d0d0}")
            self.tabs_box.addWidget(b)
            self.tab_buttons.append(b)
        lay.addStretch(1)
        self.primary = QToolButton()
        self.primary.setText(L["primary"])
        self.primary.setEnabled(False)
        self.primary.setToolTip(f"with {L['step']}")
        self.primary.setStyleSheet(
            f"QToolButton {{background: white; color: {L['colour']}; font-weight: bold; border-radius: 3px;"
            f" padding: 5px 14px}} QToolButton:disabled {{background: {_hex_mix(L['colour'], 0.55)}; color: white}}")
        lay.addWidget(self.primary)
        self.set_playing(False)

    def set_playing(self, on: bool) -> None:
        edge = f"border-bottom: 3px solid {PLAYING_EDGE};" if on else "border-bottom: 1px solid #00000033;"
        self.setStyleSheet(f"#banner {{background: {self.L['colour']}; {edge}}}")


class SuiteWindow(QMainWindow):
    """Radar Suite: the step bar, the banner and work area of the current layer, the File menu, the status bar."""

    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.path: Optional[str] = None
        self.modified = False
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        header = QFrame()
        header.setObjectName("header")
        header.setStyleSheet("#header {border-bottom: 1px solid #d0d0d0}")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 8, 4)
        hl.addWidget(uc.menu_button("File", self.menu, tip="The work file (Ctrl+N / O / S)", arrow=False))
        self.file_label = QLabel("no work file")
        self.file_label.setStyleSheet(f"color: {MUTED}")
        hl.addWidget(self.file_label)
        hl.addStretch(1)
        self.steps = StepBar(self.show_layer)
        self.banners = QStackedWidget()
        self.pages = QStackedWidget()
        self.layers: Dict[str, dict] = {}
        for L in LAYERS:
            ban = LayerBanner(L)
            self.banners.addWidget(ban)
            page = QLabel(f"{L['name'].title()} layer: its tools arrive with step {L['step']}.\n\n{L['question']}")
            page.setAlignment(Qt.AlignCenter)
            page.setStyleSheet(f"color: {MUTED}; font-size: 13pt; background: {_hex_mix(L['colour'], 0.94)}")
            self.pages.addWidget(page)
            self.layers[L["key"]] = {"banner": ban, "page": page, "status": []}
        self.banners.setSizePolicy(self.banners.sizePolicy().horizontalPolicy(),
                                   self.banners.sizePolicy().Fixed)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        for w in (header, self.steps):
            cl.addWidget(w)
        cl.addWidget(self.banners)
        cl.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        for i in range(len(LAYERS)):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda k=i: self.show_layer(k))
        QShortcut(QKeySequence.Open, self, activated=self.open)
        self._title()
        self._refresh_states()
        self.show_layer(0)
        if path:
            self.open_path(path)

    # ------------------------------------------------------------------------------------------------ layers
    def show_layer(self, i: int) -> None:
        self.banners.setCurrentIndex(i)
        self.banners.setFixedHeight(self.banners.currentWidget().sizeHint().height())
        self.pages.setCurrentIndex(i)
        self.steps.set_current(i)
        self.statusBar().showMessage(f"{LAYERS[i]['name'].title()}: {LAYERS[i]['question']}")

    def current_layer(self) -> int:
        return self.pages.currentIndex()

    # ------------------------------------------------------------------------------------------------ states
    def _refresh_states(self) -> None:
        """Each step's state from the work file (G0: read only; G4 adds stale and blocked from the edits)."""
        if self.path is None:
            for i in range(3):
                self.steps.set_state(i, "")
            return
        from gui.player_window import PlayerError, check_work_file
        from sim import document
        try:
            doc = document.load(self.path)
            has_sc = doc.scenario is not None
        except document.DocumentError:
            has_sc = False
        self.steps.set_state(0, ("● modified" if self.modified else "✓") if has_sc else "— none")
        try:
            _sc, _m, state = check_work_file(self.path)
            self.steps.set_state(1, f"✓ exact plan · {state or '?'}")
            self.steps.set_state(2, "▶ ready" if state == "OK" else "▶ ready (verdict not OK)")
        except PlayerError as exc:
            self.steps.set_state(1, "— no plan")
            self.steps.set_state(2, "⛔ blocked")
            self.steps.buttons[2].setToolTip(f"Play: blocked -- {exc}")

    # ------------------------------------------------------------------------------------------------ files
    def _fill_menu(self) -> None:
        self.menu.clear()
        for text, slot, icon, on in (("New...", None, "SP_FileIcon", False),
                                     ("Open...", self.open, "SP_DialogOpenButton", True),
                                     ("Save", None, "SP_DialogSaveButton", False),
                                     ("Save as...", None, None, False)):
            act = self.menu.addAction(text, slot) if slot else self.menu.addAction(text)
            ic = uc.std_icon(self, icon)
            if ic is not None:
                act.setIcon(ic)
            act.setEnabled(on)
            if not on:
                act.setToolTip("with G1")
        self.menu.addSeparator()
        self.menu.addAction("About...", lambda: uc.show_about(self, TITLE))

    def open(self) -> None:
        start = os.path.dirname(self.path) if self.path else SCENARIO_DIR
        path, _f = QFileDialog.getOpenFileName(self, "Open work file", start, "Work files (*.json)")
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        """G0: the work file named and its steps' states read; its layers are filled from G1 on."""
        self.path = os.path.abspath(path)
        self.modified = False
        self._title()
        self._refresh_states()

    def _title(self) -> None:
        name = os.path.basename(self.path) if self.path else None
        self.file_label.setText((name + ("  ● modified" if self.modified else "")) if name else "no work file")
        self.file_label.setStyleSheet("" if name else f"color: {MUTED}")
        self.setWindowTitle(f"{TITLE} - {name}" if name else TITLE)

    def show_default(self) -> None:
        self.showMaximized()
