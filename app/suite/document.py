#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOCUMENT -- the work file held in memory by Radar Suite (step G1, user 10 December 2026, values 1-9 [D]): read once,
shared by the three layers, never read again from the disk when a layer changes; built on sim/document.py (the file's
format, its reading of the former files, the mission's signature, the playable check), which it does not rewrite.
  sections     "scenario" (the world), "mission" (the volumes and settings, t_nav_s), "results" (the calculations
               kept), "profile" (the mission along the flight plan); each modified or not against the file
               (a fingerprint of its JSON when read or saved)
  changed      a Qt signal after every change: the section's name, or "" for the whole document (new, open, save)
  save         the WHOLE document in one write (value 2: one window owns every section), atomic (a temporary file
               replaced); a scenario with problems is written only on the caller's check=False
  states       the three steps' states computed from memory (values 4-6): scenario saved / modified / none; the plan
               kept at t_nav (rules or exact, its verdict) or none, stale as soon as the mission or the scenario
               changed since it was computed (the signature covers both: the scenario is the mission's flight plan);
               play ready or blocked with its reason and the layer to go to (value 7); unsaved changes block the
               play (the radar plays the file on disk).
Out of G1 (value 9): undo / redo, recent files.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from core.infra import mission as cm
from loop import plan as lp
from sim import document as sd

SECTIONS = ("scenario", "mission") + sd.EXTRA_SECTIONS          # (results, profile)
MISSION_SECTIONS = ("mission",) + sd.EXTRA_SECTIONS             # what the Mission layer owns
UNTITLED = "untitled.json"                                       # the name of a document not saved yet

# a step's level, for its colour in the step bar
OK, INFO, WARN, BLOCK = "ok", "info", "warn", "block"


@dataclass
class StepState:
    text: str                       # the state as the step bar shows it
    level: str = INFO               # OK / INFO / WARN / BLOCK
    detail: str = ""                # the reason, in full (tooltip, blocked page)
    go_to: Optional[int] = None     # the layer that lifts a block (0 Scenario, 1 Mission)


def _fingerprint(value) -> str:
    return json.dumps(value, sort_keys=True, default=str)


class WorkDocument(QObject):
    changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.path: Optional[str] = None
        self.doc: sd.Document = sd.Document(cm.empty_mission(), None)
        self.notes: List[str] = []
        self._saved: Dict[str, str] = {}
        self._mark_saved()

    # ------------------------------------------------------------------------------------------------ sections
    def section(self, name: str):
        if name == "scenario":
            return self.doc.scenario
        if name == "mission":
            return self.doc.mission
        return self.doc.extras.get(name)

    def set_section(self, name: str, value) -> None:
        """A section replaced in memory (the layers' edits from G3 on); None removes an optional one."""
        if name not in SECTIONS:
            raise KeyError(name)
        if name == "scenario":
            self.doc.scenario = value
        elif name == "mission":
            if value is None:
                raise ValueError("the mission section cannot be removed")
            self.doc.mission = value
        elif value is None:
            self.doc.extras.pop(name, None)
        else:
            self.doc.extras[name] = value
        self.changed.emit(name)

    def modified(self, names=SECTIONS) -> bool:
        if isinstance(names, str):
            names = (names,)
        return any(_fingerprint(self.section(n)) != self._saved.get(n) for n in names)

    def _mark_saved(self) -> None:
        self._saved = {n: _fingerprint(self.section(n)) for n in SECTIONS}

    @property
    def name(self) -> str:
        return os.path.basename(self.path) if self.path else UNTITLED

    # ------------------------------------------------------------------------------------------------ files
    def new(self) -> None:
        """Value 3: an empty work file (an empty mission, no scenario), named at its first save."""
        self.path, self.doc, self.notes = None, sd.Document(cm.empty_mission(), None), []
        self._mark_saved()
        self.changed.emit("")

    def open(self, path: str) -> None:
        """The work file read once (sim/document.load; a former mission or scenario file converted, then shown
        modified: saving writes the work file's format). DocumentError with the reason, the document kept."""
        path = os.path.abspath(path)
        doc = sd.load(path)
        try:
            with open(path, encoding="utf-8") as fh:
                is_doc = sd.kind(json.load(fh)) == "document"
        except (OSError, ValueError):
            is_doc = False
        self.path, self.doc, self.notes = path, doc, list(doc.notes)
        self._mark_saved()
        if not is_doc:
            self._saved = {}                     # (converted: every section to be written)
        self.changed.emit("")

    def save(self, path: Optional[str] = None, check: bool = True) -> None:
        """The whole document written at path (default: its own), atomically. DocumentError when the scenario has
        problems and check is True (the caller asks, then saves with check=False); OSError on a write failure."""
        target = path or self.path
        if not target:
            raise ValueError("no file name: save as")
        path = os.path.abspath(target)
        data = sd.to_json(self.doc, check)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
        self.path = path
        self.notes = []
        self._mark_saved()
        self.changed.emit("")

    # ------------------------------------------------------------------------------------------------ states
    def working_mission(self) -> dict:
        """The mission as a calculation and the play read it (its flight plan, its instant, its kept results)."""
        return sd.working_mission(self.doc, self.path or UNTITLED)

    def kept_plan(self) -> Optional[dict]:
        """The last calculation kept at the mission's instant t_nav (None: none), whatever its signature."""
        t = sd.t_nav(self.doc) if self.doc.scenario is not None else None
        at = [e for e in sd.kept_entries(self.doc.extras.get(sd.RESULTS_KEY))
              if (e.get("t_s") is None and t is None)
              or (e.get("t_s") is not None and t is not None and abs(float(e["t_s"]) - t) <= lp.T_TOL_S)]
        return at[-1] if at else None

    def states(self) -> List[StepState]:
        return [self._scenario_state(), self._mission_state(), self._play_state()]

    def _scenario_state(self) -> StepState:
        if self.doc.scenario is None:
            return StepState("— none", INFO, "no scenario in this work file: a mission alone (static analysis)")
        if self.modified("scenario"):
            return StepState("● modified", WARN, "the scenario has unsaved changes")
        return StepState("✓", OK, "the scenario is saved")

    def _mission_state(self) -> StepState:
        dot = "● " if self.modified(MISSION_SECTIONS) else ""
        entry = self.kept_plan()
        if entry is None:
            t = f" at t = {sd.t_nav(self.doc):g} s" if self.doc.scenario is not None else ""
            return StepState(dot + "— no plan", INFO, f"no calculation kept{t}: compute the plan")
        exact = entry.get("exact") or {}
        kind = "rules" if (exact.get("planner") or {}).get("kind") == "RULES" else "exact"
        if exact.get("cancelled"):
            return StepState(dot + f"{kind} plan · cancelled", WARN, "the calculation kept was cancelled")
        if entry.get("mission_sig") != sd.mission_signature(self.working_mission()):
            return StepState(dot + f"⚠ {kind} plan stale", WARN,
                             "the mission or its scenario changed since this calculation: compute it again")
        verdict = (exact.get("verdict") or {}).get("state") or "?"
        return StepState(dot + f"✓ {kind} plan · {verdict}", OK if verdict == "OK" else WARN,
                         f"{kind} plan kept, verdict {verdict}")

    def _play_state(self) -> StepState:
        if self.doc.scenario is None:
            return StepState("⛔ blocked", BLOCK, "no scenario in this work file: build its scenario first", 0)
        entry = self.kept_plan()                    # (the suite's own words for the plan; the rest: playable_doc)
        if entry is None:
            return StepState("\u26D4 blocked", BLOCK, f"no plan kept at t_nav = {sd.t_nav(self.doc):g} s: compute it "
                             f"in Mission", 1)
        if entry.get("mission_sig") != sd.mission_signature(self.working_mission()):
            return StepState("\u26D4 blocked", BLOCK, "the mission or its scenario changed since its plan was "
                             "computed: compute it again in Mission", 1)
        try:
            _sc, _m, verdict = sd.playable_doc(self.doc, self.path or UNTITLED)
        except sd.NotPlayable as exc:
            return StepState("⛔ blocked", BLOCK, str(exc), 1)
        if self.path is None or self.modified():
            return StepState("⛔ blocked", BLOCK, "unsaved changes: the radar plays the file on disk, save it "
                             "first", None)
        if verdict != "OK":
            return StepState("▶ ready (verdict not OK)", WARN, f"the plan's verdict is {verdict or '?'}, not OK: "
                             f"the play will ask before starting")
        return StepState("▶ ready", OK, "the mission can be played")
