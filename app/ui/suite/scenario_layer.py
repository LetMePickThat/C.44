#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO_LAYER -- the Scenario layer of Radar Suite: the Scenario Editor, finished and kept as it is
(ui/suite/scenario_tab.py with its 3D view and playback ui/suite/sim_view.py, moved from ui/gui/ on 10 December 2026: "the
scenario editor was finished, take its code into the suite"), bound to the suite's document held in memory
(ui/suite/document.py) instead of its own file:
  in      the document's scenario (open, new, saved under another name): shown in the editor, its file the work file
  out     every edit of the editor (_update_title, called after each one) written into the document's scenario
          section (the steps' states follow); the files (New, Open, Save, Save as) are the suite's, never the editor's
  kept    its menu's own commands (properties, export of the mission at t, record a run, open a run), its status
          widgets, its primary action (the real computation of the flight plan: SimView.run_journal)
  none    a work file without scenario: the editor's 3D view alone (P1); File > New creates one, its properties
          asked first
  layout  the suite's rule for every layer (user, 11 December 2026): its work on the left (Elements), the 3D view,
          on the right its information over the "3D view" options (the editor's Info column, moved right of the
          view); the columns' widths the suite's, the same in every layer (columns(), set_columns())
"""
from __future__ import annotations

import copy
import json
import os
from typing import Callable, Optional, Tuple

from .scenario_tab import ScenarioTab, new_scenario


def _same(a, b) -> bool:
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


class ScenarioLayer(ScenarioTab):
    """The Scenario Editor's tab bound to a ui/suite/document.WorkDocument."""

    FILE_COMMANDS = ("New...", "Open...", "Save", "Save as...")        # (the suite's File menu does these)

    def __init__(self, wd, grid):
        self.wd = wd
        self._binding = True                         # (no write-back while the editor builds itself)
        super().__init__(grid)
        self.file_label.setParent(self)              # (the suite shows the file's name: never a window of its own)
        self.file_label.hide()
        self.on_columns: Optional[Callable[[Tuple[int, int]], None]] = None   # (the suite: a need or a drag)
        if self.side_col is not None:                # the information column right of the 3D view
            self._split.insertWidget(2, self.side_col)
            for i in range(self._split.count()):
                self._split.setStretchFactor(i, 1 if self._split.widget(i) is self.preview else 0)
        self._split.setChildrenCollapsible(False)
        self._split.splitterMoved.connect(lambda *_a: self.on_columns and self.on_columns(self.columns()))
        self._binding = False
        self.reload()

    # ------------------------------------------------------------------------------------------------ the columns
    def column_need(self) -> Tuple[int, int]:
        """px (left, right): the forms at their natural width, the Info rows whole."""
        right = self.preview.side_width() if self.side_col is not None else 0
        return self._column_need(), right

    def columns(self) -> Tuple[int, int]:
        s = self._split.sizes()
        return s[0], (s[2] if len(s) > 2 else 0)

    def set_columns(self, left: int, right: int) -> None:
        total = sum(self._split.sizes()) or self._split.width()
        if self.side_col is None:
            self._split.setSizes([left, max(total - left, 1)])
        else:
            self._split.setSizes([left, max(total - left - right, 1), right])

    def _fit_columns(self) -> None:
        """(the editor's, at start and when a file opens) the suite told the columns' need; alone, applied."""
        if self.on_columns is not None:
            self.on_columns(None)
        else:
            self.set_columns(*self.column_need())
        self._fit_form()

    def _widen_column(self) -> None:
        """(the editor's, when a form needs more) the suite told: it widens the left column of every layer."""
        if self.loaded and self.on_columns is not None and self._column_need() > self.columns()[0]:
            self.on_columns(None)

    def _set_loaded(self, on: bool) -> None:
        """The editor's P1 shows its file-name label with the file: in the suite it stays hidden (user, 10 December
        2026: it opened as a small window of its own, having no parent)."""
        super()._set_loaded(on)
        self.file_label.hide()

    # ------------------------------------------------------------------------------------------------ in
    def reload(self) -> None:
        """The document's scenario shown (a new one loaded; the same one after a save: only its file and state)."""
        sc = self.wd.doc.scenario
        if sc is None:
            self._binding = True
            self.path, self.modified = self.wd.path, False
            self._set_loaded(False)
            self._binding = False
            return
        if self.loaded and _same(sc, self.sc):
            self.path = self.wd.path
            self.modified = self.wd.modified("scenario")
            self._disk_mtime = os.path.getmtime(self.path) if self.path and os.path.exists(self.path) else None
            ScenarioTab._update_title(self)
            return
        self._binding = True
        try:
            self._set_scenario(copy.deepcopy(sc), self.wd.path)
            self.modified = self.wd.modified("scenario")
            ScenarioTab._update_title(self)
        finally:
            self._binding = False

    # ------------------------------------------------------------------------------------------------ out
    def _update_title(self) -> None:
        """After every edit of the editor: its scenario into the document (then its own title line)."""
        super()._update_title()
        if self._binding or not self.loaded:
            return
        if not _same(self.sc, self.wd.doc.scenario):
            self._binding = True
            try:
                self.wd.set_section("scenario", copy.deepcopy(self.sc))
            finally:
                self._binding = False

    # ------------------------------------------------------------------------------------------------ the suite's files
    def own_commands(self) -> list:
        """The editor's menu commands but the files (the suite's): properties, mission at t, record / open a run."""
        return [c for c in self.file_commands() if c[0] not in self.FILE_COMMANDS]

    def new(self) -> None:                           # (the editor's own file commands are never used in the suite)
        raise RuntimeError("the suite's File menu creates the work file")

    open = save = save_as = new

    def check_external(self) -> None:
        """The suite holds the document in memory: nothing is read again from the disk."""

    def close_layer(self) -> None:
        """The window closes: the playback, the preview and the real computation stopped, the 3D view closed."""
        if hasattr(self.preview, "stop_background"):
            self.preview.stop_background()
        view = getattr(self.preview, "plotter", None)
        if view is not None:
            view.close()


def primary_slot(layer: ScenarioLayer) -> Optional[object]:
    """The layer's primary action: the real computation of the flight plan (the editor's 'Record run')."""
    return getattr(layer.preview, "run_journal", None)
