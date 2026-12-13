#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MISSION_LAYER -- the Mission layer of Radar Suite (step G4, user 11 December 2026: "go mission", the finished tool's
code reused as for the Scenario layer): the mission preparation (ui/suite/main_window.py with its tabs Preparation
ui/suite/prep_tab.py, Profile ui/suite/profile_tab.py and Results ui/suite/results_tab.py, its calculation worker and progress
window, moved from ui/gui/) bound to the suite's document held in memory (ui/suite/document.py) instead of its own file:
  in      the document's mission, its kept calculations and profile, its scenario as the flight plan (open, new,
          saved under another name: the preparation loaded again; the scenario edited in the Scenario layer: the
          flight plan taken again when the layer is entered, as the tool did when the Scenario Editor saved)
  out     every edit of the preparation (its title line, emitted after each one: a calculation kept, a profile
          stored included) written into the document's sections mission / results / profile (the steps' states
          follow); the files (New, Open, Save, Save as) are the suite's
  layout  the suite's rule for every layer (user, 11 December 2026): its work on the left (watch volumes, alerts), the
          3D view, on the right its information (live load, diagnosis) over the "3D view" options (moved from the top
          of the left column); the columns' widths the suite's, the same in every layer (columns(), set_columns())
  kept    its sub-tabs (the layer's banner drives them), its primary action "Calculate" with its menu (rules, exact,
          profile) moved into the banner, its own menu commands (mission settings, radar configuration, exports of
          the results, parameters), its status bar, its calculation running in the background
"""
from __future__ import annotations

import copy
import json
import os
from typing import Callable, List, Optional, Tuple

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QMainWindow, QScrollArea, QShortcut, QSplitter

from infra import mission as cm

from .main_window import PREP_TAB, PROFILE_TAB, MainWindow
from . import scenario_link as slink

FILE_COMMANDS = ("New", "New...", "Open...", "Save", "Save as...")      # (the suite's File menu does these)
OWN = ("mission", "results", "profile")                                # the document's sections this layer writes


def _js(x) -> str:
    return json.dumps(x, sort_keys=True, default=str)


def _norm(name: str, value):
    """A section as compared: the mission's instant t_nav_s 0 when absent (the preparation always writes it)."""
    if name == "mission" and isinstance(value, dict):
        value = dict(value)
        value["t_nav_s"] = float(value.get("t_nav_s") or 0.0)
    return _js(value)


class MissionLayer(MainWindow):
    """The mission preparation's window, as a widget of the suite, bound to a ui/suite/document.WorkDocument."""

    def __init__(self, wd, on_modes: Optional[Callable[[], None]] = None):
        self.wd = wd
        self._binding = True
        self._on_modes = None
        super().__init__(cm.empty_mission(), None)
        self.setWindowFlags(Qt.Widget)                           # (inside the suite's window)
        self.centralWidget().layout().itemAt(0).widget().hide()   # its header: the suite's banner and menu instead
        self.statusBar().hide()                                   # (only its file's name: the suite shows it)
        for sc in self.findChildren(QShortcut):                   # (its Ctrl+N / O / S: the suite's)
            sc.setEnabled(False)
        self.prep.title_changed.connect(lambda _n: self._push())
        self.profile.stored.connect(self._push)
        self.modes.currentChanged.connect(lambda _i: self._modes_changed())
        self._on_modes = on_modes
        self.on_columns: Optional[Callable] = None            # (the suite: a need or a drag)
        self._arrange()
        self._binding = False
        self.reload()

    # ------------------------------------------------------------------------------------------------ the columns
    def _arrange(self) -> None:
        """The "3D view" options under the live load, on the right of the view, as in every layer."""
        p, view = self.prep, self.prep.view
        self._outer = p._panel.parentWidget()
        self._inner = next(sp for sp in view.findChildren(QSplitter)
                           if sp.count() == 2 and view.diagnosis is not None
                           and view.diagnosis.parentWidget() is sp.widget(1))
        right = self._inner.widget(1)
        right.layout().addWidget(view.view_panel())
        view.diagnosis.setMinimumHeight(120)                       # (the faces' bars whole: the diagnosis gives way)
        scroll = QScrollArea()                                     # (taller than the screen: it scrolls, the bars
        scroll.setWidgetResizable(True)                            # whole, the window's height not forced)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._inner.replaceWidget(1, scroll)
        scroll.setWidget(right)
        scroll.setMinimumWidth(right.minimumSizeHint().width() + scroll.verticalScrollBar().sizeHint().width())
        self._inner.setChildrenCollapsible(False)
        right.show()                                               # (replaceWidget leaves both hidden)
        scroll.show()
        self._inner.setStretchFactor(0, 1)
        self._inner.setStretchFactor(1, 0)
        self._right = right
        inner = p._panel.widget()
        p._panel.setMinimumWidth(inner.minimumSizeHint().width() + p._panel.verticalScrollBar().sizeHint().width()
                                 + 2 * p._panel.frameWidth())
        for sp in (self._outer, self._inner):
            sp.splitterMoved.connect(lambda *_a: self.on_columns and self.on_columns(self.columns()))

    def column_need(self) -> Tuple[int, int]:
        """px (left, right): the panel's narrowest, the right column's (the options box whole)."""
        right = self._right
        bar = self._inner.widget(1).verticalScrollBar().sizeHint().width()
        return self.prep._panel.minimumWidth(), max(right.minimumSizeHint().width(), right.sizeHint().width()) + bar

    def columns(self) -> Tuple[int, int]:
        return self._outer.sizes()[0], self._inner.sizes()[1]

    def set_columns(self, left: int, right: int) -> None:
        total = sum(self._outer.sizes()) or self._outer.width()
        self._outer.setSizes([left, max(total - left, 1)])
        inner = sum(self._inner.sizes()) or self._inner.width()
        self._inner.setSizes([max(inner - right, 1), right])

    # ------------------------------------------------------------------------------------------------ in
    def _matches(self) -> bool:
        """The preparation holds the document's mission sections and scenario (only its file may differ)."""
        secs = self.prep._sections()
        if any(_norm(n, secs.get(n)) != _norm(n, self.wd.section(n)) for n in OWN):
            return False
        fp = self.prep.mission.get(slink.FLIGHT_PLAN_KEY) or {}
        return _js(fp.get("scenario")) == _js(self.wd.doc.scenario)

    def reload(self) -> None:
        """The document shown: another one (new, open) loaded; the same after a save: its file and state only."""
        p = self.prep
        self._binding = True
        try:
            if not self._matches():
                p._load(self.wd.working_mission(), self.wd.path, saved=True)
            p.path = self.wd.path
            p._scenario_dirty = False
            p._disk_mtime = os.path.getmtime(p.path) if p.path and os.path.exists(p.path) else None
            p._saved_sig = None if self.wd.modified(OWN) else p._signature()
            p._update_title()
        finally:
            self._binding = False

    def sync_scenario(self) -> None:
        """The scenario edited in the Scenario layer since: the preparation's flight plan taken again (its run
        recomputed if needed, as when the Scenario Editor saved the work file), the mission's own edits kept."""
        sc = self.wd.doc.scenario
        p = self.prep
        fp = p.mission.get(slink.FLIGHT_PLAN_KEY) or {}
        if _js(sc) == _js(fp.get("scenario")):
            return
        self._binding = True
        try:
            if sc is None:
                p.mission.pop(slink.FLIGHT_PLAN_KEY, None)
            else:
                p.mission[slink.FLIGHT_PLAN_KEY] = {"scenario": copy.deepcopy(sc), "source": self.wd.name}
                p.mission.setdefault(slink.LINK_KEY, {"t_s": 0.0})
            p._relink()
            p._saved_sig = None if self.wd.modified(OWN) else p._signature()
            p._update_title()
            p.lbl_scn_alerts.setText("flight plan taken again: the scenario was changed in the Scenario layer")
            p._schedule_refresh()
        finally:
            self._binding = False

    # ------------------------------------------------------------------------------------------------ out
    def _push(self) -> None:
        """After an edit of the preparation: its sections into the document (only those that changed)."""
        if self._binding:
            return
        secs = self.prep._sections()
        for name in OWN:
            if _norm(name, secs.get(name)) != _norm(name, self.wd.section(name)):
                self.wd.set_section(name, copy.deepcopy(secs.get(name)))
        if secs.get("scenario") is not None and _js(secs["scenario"]) != _js(self.wd.doc.scenario):
            self.wd.set_section("scenario", copy.deepcopy(secs["scenario"]))   # (a scenario imported here)

    # ------------------------------------------------------------------------------------------------ the suite's frame
    def own_commands(self) -> list:
        """(text, slot, icon, enabled) of the preparation's menu but the files (the suite's), then Parameters."""
        out = [c for c in self._commands() if c[0] not in FILE_COMMANDS]
        while out and out[0][0] == "---":
            out.pop(0)
        out.append(("---", None, None, True))
        out.append(("Parameters...", self._open_params, "SP_FileDialogDetailedView", True))
        return out

    def sub_tabs(self) -> List[Optional[int]]:
        """The mode index of Preparation, Profile and Results (None: no Results tab open)."""
        res = next((i for i, m in enumerate(self._modes) if m["widget"] is self.results), None) \
            if self.results is not None else None
        return [PREP_TAB, PROFILE_TAB, res]

    def calc_button(self):
        return self.prep.b_run

    def _modes_changed(self) -> None:
        if self._on_modes is not None:
            self._on_modes()

    def _add_mode(self, *a, **k) -> int:
        i = super()._add_mode(*a, **k)
        if getattr(self, "_on_modes", None) is not None:
            self._modes_changed()
        return i

    def _on_tab_close_requested(self, index: int) -> None:
        super()._on_tab_close_requested(index)
        self._modes_changed()

    def changeEvent(self, event) -> None:
        """The suite holds the document in memory: nothing read again from the disk on activation."""
        QMainWindow.changeEvent(self, event)

    def close_layer(self) -> None:
        """The window closes: the views and the profile's worker stopped (the suite asked about the changes)."""
        self.prep.view.close_views()
        self.profile.close_worker()
        if self.results is not None:
            self.results.view.close_views()


def primary_slot(layer):
    return layer.prep.b_run.click
