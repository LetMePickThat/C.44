#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WINDOW -- Radar Suite's window (proposal accepted by the user, 10 December 2026, values 1-8 [D]; built from a blank
page, user 10 December 2026: nothing of gui/ nor of the former tools, which may not ship in the final product):
  three layers, one work file, one reading direction:
    1 SCENARIO  "In which world?"            the ship, the bodies, the flight plan, the threats      (writes the scenario)
    2 MISSION   "What must the radar do?"    the volumes, the plan computed, its profile and results (writes the mission)
    3 PLAY      "What does the radar see?"   the mission played from the radar's point of view       (writes nothing)
  the step bar on top (always visible): each layer's state (saved / modified, plan and verdict, ready / blocked),
  Ctrl+1 / 2 / 3; under it the layer's banner in its own colour (ochre / blue / anthracite): its name, one sentence of
  what is done there, its sub-tabs and its one primary action; the File menu common to the three (the work file).
Steps: G0' the shell (this file: the bar, the banners, the colours, the File menu), G1 the document in memory
(suite/document.py: the steps' states and the layers' summaries computed from it, the blocks and their links), G2 the 3D view, G3 the Scenario layer, G4 the Mission layer, G5 the Play layer, G6 harmonisation.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QShortcut,
                             QSizePolicy, QStackedWidget, QStyle, QToolButton, QVBoxLayout, QWidget)

from sim import document as sd

from .app import APP_DIR, TITLE
from .document import BLOCK, WorkDocument

SCENARIO_DIR = os.path.join(APP_DIR, "scenarios")

# the layers: key, name, question, sentence of the banner, colour, primary action, sub-tabs, step that fills it
LAYERS = (
    {"key": "scenario", "name": "SCENARIO", "question": "In which world?", "colour": "#B07D2B",
     "sentence": "Build the world: the ship, the bodies, the flight plan, the threats.",
     "primary": "Simulate the flight plan", "tabs": (), "step": "G3"},
    {"key": "mission", "name": "MISSION", "question": "What must the radar do?", "colour": "#2B5797",
     "sentence": "Define what the radar must do, then compute its plan.",
     "primary": "Compute", "tabs": ("Preparation", "Profile", "Results"), "step": "G4"},
    {"key": "play", "name": "PLAY", "question": "What does the radar see?", "colour": "#3A3F44",
     "sentence": "Play the mission from the radar's point of view, x1 to x100, truth or CMS view.",
     "primary": "Play", "tabs": (), "step": "G5", "readonly": True},
)
PLAYING_EDGE = "#C0392B"           # the Play layer's banner while the mission is played (G5)
MUTED = "#8a8a8a"
LEVEL_COLOUR = {"warn": "#E67E22", "block": "#C0392B"}     # a step's border when its state warns or blocks


def _hex_mix(c: str, w: float) -> str:
    """c lightened towards white by w (0: c, 1: white)."""
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(int(x + (255 - x) * w) for x in (r, g, b)))


def std_icon(widget: QWidget, name: Optional[str]):
    """A standard Qt icon by its QStyle name (e.g. "SP_DialogOpenButton"), or None."""
    sp = getattr(QStyle, name, None) if name else None
    return widget.style().standardIcon(sp) if sp is not None else None


def menu_word(text: str, menu: QMenu, tip: str = "") -> QToolButton:
    """A menu-bar-like word ("File") that opens its menu at once."""
    b = QToolButton()
    b.setText(text)
    b.setAutoRaise(True)
    b.setToolTip(tip)
    b.setMenu(menu)
    b.setPopupMode(QToolButton.InstantPopup)
    b.setStyleSheet("QToolButton {padding: 0 6px} QToolButton::menu-indicator {image: none}")
    return b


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
        self.levels: List[str] = [""] * len(LAYERS)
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

    def set_state(self, i: int, text: str, level: str = "", detail: str = "") -> None:
        """A step's state line, its level (its border's colour: WARN orange, BLOCK red) and its reason (tooltip)."""
        self.states[i], self.levels[i] = text, level
        L = LAYERS[i]
        self.buttons[i].setToolTip(f"{L['name'].title()}: {L['question']} (Ctrl+{i + 1})"
                                   + (f"\n{detail}" if detail else ""))
        self._paint()

    def set_current(self, i: int) -> None:
        self.current = i
        self._paint()

    def _paint(self) -> None:
        for i, (b, L) in enumerate(zip(self.buttons, LAYERS)):
            on = i == self.current
            c = L["colour"]
            edge = LEVEL_COLOUR.get(self.levels[i], c)
            b.setText(f"{i + 1}  {L['name']}" + (f"   {self.states[i]}" if self.states[i] else ""))
            b.setStyleSheet(
                f"QToolButton {{padding: 5px 14px; border-radius: 4px; font-weight: {'bold' if on else 'normal'};"
                f" color: {'white' if on else c}; background: {c if on else _hex_mix(c, 0.88)};"
                f" border: {2 if edge != c else 1}px solid {edge}}}")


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
        self.tabs_box = QHBoxLayout()                       # (the layer's sub-tabs, filled from G3 on)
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


class LayerPage(QWidget):
    """A layer's work area until its tools come (G3-G5): what the document holds for this layer, and for a blocked
    layer its reason and the "go to" link that lifts it (G1 value 7)."""

    def __init__(self, L: dict, go_to):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)          # (a plain QWidget paints its background only so)
        self.setStyleSheet(f"#page {{background: {_hex_mix(L['colour'], 0.94)}}}")
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        self.summary = QLabel()
        self.summary.setAlignment(Qt.AlignCenter)
        self.summary.setStyleSheet("font-size: 12pt")
        lay.addWidget(self.summary)
        self.reason = QLabel()
        self.reason.setAlignment(Qt.AlignCenter)
        self.reason.setWordWrap(True)
        self.reason.setStyleSheet(f"color: {LEVEL_COLOUR['block']}; font-size: 12pt")
        lay.addWidget(self.reason)
        row = QHBoxLayout()
        row.addStretch(1)
        self.go = QToolButton()
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.setStyleSheet("QToolButton {padding: 6px 16px; font-weight: bold}")
        self.go.clicked.connect(lambda: go_to(self._target))
        row.addWidget(self.go)
        row.addStretch(1)
        lay.addLayout(row)
        later = QLabel(f"Its tools arrive with step {L['step']}.")
        later.setAlignment(Qt.AlignCenter)
        later.setStyleSheet(f"color: {MUTED}")
        lay.addSpacing(18)
        lay.addWidget(later)
        lay.addStretch(1)
        self._target = 0

    def show_state(self, summary: str, state=None) -> None:
        """The summary; a blocked state's reason and its link (state.go_to: the layer to go to)."""
        self.summary.setText(summary)
        blocked = state is not None and state.level == BLOCK
        self.reason.setVisible(blocked)
        self.reason.setText(f"⛔ {state.detail}" if blocked else "")
        target = state.go_to if blocked else None
        self.go.setVisible(target is not None)
        if target is not None:
            self._target = target
            self.go.setText(f"Go to {LAYERS[target]['name'].title()} › "
                            + ("Compute" if target == 1 else "build the scenario"))


class ScenarioPage(QWidget):
    """The Scenario layer's place: the Scenario Editor bound to the document (suite/scenario_layer.py), built at the
    layer's first entry (G0 value 7); nothing above it (user, 10 December 2026: the line "no scenario..." and its
    "Create a scenario" doubled the File menu: File > New creates the scenario)."""

    def __init__(self, L: dict):
        super().__init__()
        self.L = L
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.layer = None

    def ensure_layer(self, wd):
        if self.layer is None:
            from core.rf import geometry as geo
            from core.infra.params import P
            from .scenario_layer import ScenarioLayer
            self.layer = ScenarioLayer(wd, geo.SphereGrid(res_deg=P.get("tool.display.grid_res_deg")))
            self.layout().addWidget(self.layer, 1)
        return self.layer

    def show_state(self, summary: str, state=None) -> None:
        """(the editor shows the scenario itself)"""


class MissionPage(QWidget):
    """The Mission layer's place: the mission preparation bound to the document (suite/mission_layer.py), built at
    the layer's first entry (G4, user 11 December 2026: the finished tool's code reused)."""

    def __init__(self, L: dict):
        super().__init__()
        self.L = L
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.layer = None

    def ensure_layer(self, wd, on_modes):
        if self.layer is None:
            from .mission_layer import MissionLayer
            self.layer = MissionLayer(wd, on_modes)
            self.layout().addWidget(self.layer, 1)
        return self.layer

    def show_state(self, summary: str, state=None) -> None:
        """(the preparation shows the mission itself)"""


class SuiteWindow(QMainWindow):
    """Radar Suite: the step bar, the banner and work area of the current layer, the File menu, the status bar; the
    work file held in memory (suite/document.WorkDocument, G1)."""

    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.wd = WorkDocument()
        self.wd.changed.connect(self._on_changed)
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        header = QFrame()
        header.setObjectName("header")
        header.setStyleSheet("#header {border-bottom: 1px solid #d0d0d0}")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 8, 4)
        hl.addWidget(menu_word("File", self.menu, tip="The work file (Ctrl+N / O / S, Ctrl+Shift+S)"))
        self.file_label = QLabel()
        hl.addWidget(self.file_label)
        hl.addStretch(1)
        self.steps = StepBar(self.show_layer)
        self.banners = QStackedWidget()
        self.pages = QStackedWidget()
        self.layer_pages: list = []
        self._cols = None                    # (left, right) px: the columns of every layer (user, 11 December 2026)
        for L in LAYERS:
            self.banners.addWidget(LayerBanner(L))
            page = ScenarioPage(L) if L["key"] == "scenario" else MissionPage(L) if L["key"] == "mission" \
                else LayerPage(L, self.show_layer)
            self.pages.addWidget(page)
            self.layer_pages.append(page)
        self.banners.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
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
        for key, slot in ((QKeySequence.New, self.new), (QKeySequence.Open, self.open), (QKeySequence.Save, self.save),
                          (QKeySequence("Ctrl+Shift+S"), self.save_as)):
            QShortcut(key, self, activated=slot)
        self.show_layer(0)
        self._refresh()
        if path:
            self.open_path(path)

    # ------------------------------------------------------------------------------------------------ layers
    def show_layer(self, i: int) -> None:
        from . import camera_sync
        pages = getattr(self, "pages", None)
        angles = camera_sync.get_angles(self._layer_view(pages.currentIndex())) if pages is not None else None
        built = [getattr(p, "layer", None) is not None for p in self.layer_pages]
        if i == 0 and self.layer_pages[0].layer is None:         # (the editor built at the first entry)
            from .scenario_layer import primary_slot
            lay = self.layer_pages[0].ensure_layer(self.wd)
            self._scenario_status = [w for w in lay.status_widgets() if w is not lay.file_label]
            for w in self._scenario_status:
                self.statusBar().addWidget(w)
            prim = self.banners.widget(0).primary
            slot = primary_slot(lay)
            prim.setEnabled(slot is not None)
            prim.setToolTip("The real computation of the flight plan (sim.run, the journal written next to the work "
                            "file): save the work file first")
            if slot is not None:
                prim.clicked.connect(lambda: slot())
            self._refresh()
        if i == 1:
            self._enter_mission()
        self.banners.setCurrentIndex(i)
        self.banners.setFixedHeight(self.banners.currentWidget().sizeHint().height())
        self.pages.setCurrentIndex(i)
        self.steps.set_current(i)
        own = getattr(self, "_scenario_status", [])
        for w in own:                                             # (each layer's own status widgets)
            w.setVisible(i == 0)
        if i == 0 and own:
            self.statusBar().clearMessage()                       # (a message would hide the editor's widgets)
        else:
            self.statusBar().showMessage(f"{LAYERS[i]['name'].title()}: {LAYERS[i]['question']}")
        lay = self.layer_pages[i].layer if i < 2 else None
        if lay is not None and not built[i]:                      # (a layer just built: its columns the suite's)
            lay.on_columns = self._on_columns
            self._on_columns(None)
        QTimer.singleShot(0, lambda: self._layer_shown(i, angles))

    # ------------------------------------------------------------------------------------------------ one look
    def _layer_view(self, i: int):
        """The 3D view of layer i (None: not built, or none)."""
        lay = self.layer_pages[i].layer if 0 <= i < 2 else None
        if lay is None:
            return None
        return lay.preview if i == 0 else lay.prep.view

    def _layer_shown(self, i: int, angles) -> None:
        """User, 11 December 2026: the same columns and the same angles of view in every layer; only what is drawn
        changes (suite/camera_sync.py)."""
        from . import camera_sync
        lay = self.layer_pages[i].layer if i < 2 else None
        if lay is None:
            return
        if self._cols is not None:
            lay.set_columns(*self._cols)
        camera_sync.set_angles(self._layer_view(i), angles)

    def _on_columns(self, cols) -> None:
        """A layer's columns: dragged by the user (cols: (left, right)), kept for every layer; None: a layer's need
        grew, the columns widened for every layer to the widest need."""
        if cols is not None:
            self._cols = tuple(int(c) for c in cols)
            return
        need = [lay.column_need() for lay in (p.layer for p in self.layer_pages[:2]) if lay is not None]
        if not need:
            return
        cur = self._cols or (0, 0)
        self._cols = (max([cur[0]] + [n[0] for n in need]), max([cur[1]] + [n[1] for n in need]))
        cur_i = self.pages.currentIndex()
        lay = self.layer_pages[cur_i].layer if cur_i < 2 else None
        if lay is not None:
            lay.set_columns(*self._cols)

    def _enter_mission(self) -> None:
        """The Mission layer: built at its first entry (its banner's sub-tabs and "Compute" driving the preparation's
        tabs and Calculate, with its menu of kinds); at each entry its flight plan follows the scenario's edits."""
        page = self.layer_pages[1]
        if page.layer is None:
            lay = page.ensure_layer(self.wd, self._mission_tabs)
            lay.prep.confirm_discard = self.confirm_discard     # (its import asks the suite: one file, written whole)
            lay.prep.save = self.save
            lay.prep.save_as = self.save_as
            banner = self.banners.widget(1)
            for k, b in enumerate(banner.tab_buttons):
                b.setCheckable(True)
                b.setToolTip("")
                b.clicked.connect(lambda _c=False, k=k: self._mission_tab(k))
            prim = banner.primary
            run = lay.calc_button()
            prim.setEnabled(True)
            prim.setToolTip(run.toolTip())
            prim.setMenu(run.menu())
            prim.setPopupMode(QToolButton.MenuButtonPopup)
            prim.clicked.connect(run.click)
            self._mission_tabs()
        else:
            page.layer.sync_scenario()

    def _mission_tab(self, k: int) -> None:
        lay = self.layer_pages[1].layer
        idx = lay.sub_tabs()[k]
        if idx is not None:
            lay.modes.setCurrentIndex(idx)
        self._mission_tabs()

    def _mission_tabs(self) -> None:
        """The banner's sub-tabs as the preparation's modes: the one shown checked, Results only with a result."""
        lay = self.layer_pages[1].layer
        if lay is None:
            return
        cur = lay.modes.currentIndex()
        for b, idx in zip(self.banners.widget(1).tab_buttons, lay.sub_tabs()):
            b.setEnabled(idx is not None)
            b.setChecked(idx is not None and idx == cur)
        self.banners.widget(1).primary.setVisible(cur == lay.sub_tabs()[0])

    def current_layer(self) -> int:
        return self.pages.currentIndex()

    # ------------------------------------------------------------------------------------------------ states
    def _on_changed(self, name: str) -> None:
        """A change of the document: the states; the whole document (new, open, save): the layers reload it (the
        scenario layer's own edits come back here as "scenario": nothing to reload)."""
        self._refresh()
        if name == "":
            for page in self.layer_pages[:2]:
                if page.layer is not None:
                    page.layer.reload()

    def _refresh(self) -> None:
        """After every change of the document: the title, the steps' states and the layers' pages (computed from
        memory, G1 values 4-7)."""
        self._title()
        states = self.wd.states()
        for i, st in enumerate(states):
            self.steps.set_state(i, st.text, st.level, st.detail)
        doc = self.wd.doc
        sc = doc.scenario
        s0 = ""
        if sc is not None:
            meta = sc.get("meta") or {}
            s0 = (f"Scenario <b>{meta.get('name') or self.wd.name}</b>: {len(sc.get('objects') or [])} object(s), "
                  f"{len(sc.get('groups') or [])} group(s), {float(meta.get('duration_s', 0)):g} s, central body "
                  f"{(sc.get('central_body') or {}).get('name', '?') if isinstance(sc.get('central_body'), dict) else sc.get('central_body', '?')}")
        kept = len(sd.kept_entries(doc.extras.get(sd.RESULTS_KEY)))
        t = f", t_nav = {sd.t_nav(doc):g} s" if sc is not None else ""
        s1 = (f"Mission: {len(doc.mission.get('sectors') or [])} volume(s){t}, {kept} calculation(s) kept"
              f"<br>{states[1].detail}")
        s2 = states[2].detail if states[2].level != BLOCK else "The mission cannot be played yet."
        self.layer_pages[0].show_state(s0, None)
        self.layer_pages[1].show_state(s1, None)
        self.layer_pages[2].show_state(s2, states[2])

    def _title(self) -> None:
        mod = self.wd.modified()
        name = self.wd.name + (" *" if mod else "")
        self.file_label.setText(name)
        self.file_label.setStyleSheet(f"color: {MUTED}" if self.wd.path is None and not mod else "")
        self.setWindowTitle(f"{TITLE} - {name}")

    # ------------------------------------------------------------------------------------------------ files
    def _fill_menu(self) -> None:
        self.menu.clear()
        for text, slot, icon, key in (("New", self.new, "SP_FileIcon", QKeySequence.New),
                                      ("Open...", self.open, "SP_DialogOpenButton", QKeySequence.Open),
                                      ("Save", self.save, "SP_DialogSaveButton", QKeySequence.Save),
                                      ("Save as...", self.save_as, None, QKeySequence("Ctrl+Shift+S"))):
            act = self.menu.addAction(text, slot)
            act.setShortcut(QKeySequence(key))
            act.setShortcutContext(Qt.WidgetShortcut)        # (shown only: the window's shortcuts act)
            ic = std_icon(self, icon)
            if ic is not None:
                act.setIcon(ic)
        lay = self.layer_pages[0].layer
        if lay is not None:                                   # the Scenario layer's own commands, in its sub-menu
            sub = self.menu.addMenu("Scenario")
            sub.setEnabled(bool(lay.loaded))
            for text, slot, icon in lay.own_commands():
                act = sub.addAction(text, slot)
                ic = std_icon(self, icon)
                if ic is not None:
                    act.setIcon(ic)
        mis = self.layer_pages[1].layer
        if mis is not None:                                   # the Mission layer's own commands, in its sub-menu
            sub = self.menu.addMenu("Mission")
            heads = {}
            for text, slot, icon, enabled in mis.own_commands():
                if text == "---":
                    sub.addSeparator()
                    continue
                menu = sub
                if "::" in text:                              # "Submenu::Command"
                    head, text = text.split("::", 1)
                    if head not in heads:
                        heads[head] = sub.addMenu(head)
                    menu = heads[head]
                act = menu.addAction(text, slot)
                act.setEnabled(enabled)
                ic = std_icon(self, icon)
                if ic is not None:
                    act.setIcon(ic)
        self.menu.addSeparator()
        self.menu.addAction("About...", self._about)

    def _about(self) -> None:
        """File > About: the suite's name and the attributions (textures, sky, 3D models) of its 3D views."""
        from .controls import show_about
        show_about(self, TITLE)

    def confirm_discard(self) -> bool:
        """G1 value 8: one question for the whole document before it is replaced or the window closed."""
        if not self.wd.modified():
            return True
        box = QMessageBox(QMessageBox.Question, TITLE, f"Save the changes to {self.wd.name}?",
                          QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, self)
        box.setDefaultButton(QMessageBox.Save)
        box.button(QMessageBox.Discard).setText("Don't save")
        answer = box.exec_()
        if answer == QMessageBox.Discard:
            return True
        if answer == QMessageBox.Save:
            return self.save()
        return False

    def new(self) -> None:
        """A new work file with its scenario, its properties asked first as in the Scenario Editor (Cancel: nothing
        changes); named at its first save."""
        if not self.confirm_discard():
            return
        self.show_layer(0)
        lay = self.layer_pages[0].layer
        from .scenario_tab import new_scenario
        sc = new_scenario()
        if not lay.edit_properties(sc, "New scenario"):
            return
        self.wd.new()
        self.wd.set_section("scenario", sc)           # (never saved: shown modified, closing asks)
        lay.reload()
        self.statusBar().showMessage("New work file: named at its first save")

    def open(self) -> None:
        if not self.confirm_discard():
            return
        start = os.path.dirname(self.wd.path) if self.wd.path else SCENARIO_DIR
        path, _f = QFileDialog.getOpenFileName(self, "Open work file", start,
                                               "Work files (*.json);;Former missions (*.json *.csv)")
        if path:
            self.open_path(path, ask=False)

    def open_path(self, path: str, ask: bool = True) -> bool:
        """The work file read once into memory (a former mission or scenario file converted, shown modified)."""
        if ask and not self.confirm_discard():
            return False
        try:
            self.wd.open(path)
        except sd.DocumentError as exc:
            QMessageBox.warning(self, TITLE, f"{os.path.basename(path)} cannot be opened:\n\n{exc}")
            return False
        if self.wd.notes:
            self.statusBar().showMessage("; ".join(self.wd.notes))
        return True

    def save(self) -> bool:
        return self.save_as() if self.wd.path is None else self._write(self.wd.path)

    def save_as(self) -> bool:
        start = self.wd.path or os.path.join(SCENARIO_DIR, sd_name(self.wd))
        path, _f = QFileDialog.getSaveFileName(self, "Save the work file as", start, "Work files (*.json)")
        if not path:
            return False
        return self._write(path if path.lower().endswith(".json") else path + ".json")

    def _write(self, path: str) -> bool:
        """The whole document written; a scenario with problems only on the user's yes."""
        try:
            try:
                self.wd.save(path)
            except sd.DocumentError as exc:
                ans = QMessageBox.question(self, TITLE, f"{exc}\n\nSave anyway?", QMessageBox.Yes | QMessageBox.No,
                                           QMessageBox.No)
                if ans != QMessageBox.Yes:
                    return False
                self.wd.save(path, check=False)
        except OSError as exc:
            QMessageBox.critical(self, TITLE, f"{path}: {exc}")
            return False
        self.statusBar().showMessage(f"Saved: {path}")
        mis = self.layer_pages[1].layer               # (the mission plans list read again from the file saved)
        if mis is not None and hasattr(mis.prep, "refresh_plans"):
            mis.prep.refresh_plans()
        return True

    def closeEvent(self, event) -> None:
        mis = self.layer_pages[1].layer
        if mis is not None and mis.calculation_running():
            QMessageBox.information(self, "Close", "A calculation is running: cancel it (its window) and wait for it "
                                    "to stop before closing.")
            event.ignore()
            return
        if not self.confirm_discard():
            event.ignore()
            return
        for page in self.layer_pages[:2]:
            if page.layer is not None:
                page.layer.close_layer()
        super().closeEvent(event)

    def show_default(self) -> None:
        self.showMaximized()


def sd_name(wd: WorkDocument) -> str:
    """The proposed file name of a document never saved: its scenario's name, else "untitled.json"."""
    import re
    name = ((wd.doc.scenario or {}).get("meta") or {}).get("name") or ""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    return (name or "untitled") + ".json"
