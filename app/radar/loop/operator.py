#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPERATOR -- the operator's timed actions on the radar in the loop (MANUAL-ID, user 14 December 2026): the manual
classification of a track (TAC DISP right-click menu, ui/common/sim_view.py) and its removal.

  apply(eng, tid, identity)  the action on an engine at its present instant (eng.cm.tm.set_manual: the CMS scores
                             with it from its next evaluation, cms/cms.py); False when the engine has no such track.
  OperatorLog                the actions of a play, each with the scenario instant the engine was at when it took it
                             ({"t_s", "track", "identity"}; identity "" = the manual classification removed). The
                             Player records them (radar/loop/player.RadarPlayer.classify) and saves them next to the
                             work file (path_of: <work file>.operator.json); a headless run given them (sim/radar_run.run,
                             operator=) stops the engine exactly at each instant and applies them there (played =
                             headless: the engine's draws do not depend on its step sizes); the radar journal keeps
                             those applied (radar/loop/journal.py, op.*).
  seek                       after a seek to t the log keeps the actions of instants up to t (truncate): the later ones
                             belonged to the history played over again. The engine restarted by a seek is empty (M8):
                             its tracks are new, the earlier classifications have no track left to apply to.

A play with a seek back is not replayed exactly headless (the headless run never restarts its engine).
"""
from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Sequence

OPERATOR_FILE_VERSION = 1
_EPS_S = 1e-9


def path_of(mission_path: str) -> str:
    """<work file>.operator.json next to the work file (the last play's operator actions)."""
    return f"{os.path.splitext(mission_path)[0]}.operator.json"


def apply(eng, tid: int, identity: Optional[str]) -> bool:
    """The action on the engine at its present instant (both engines: eng.cm.tm)."""
    return bool(eng.cm.tm.set_manual(int(tid), identity or None))


class OperatorLog:
    """The operator's actions of a play, in the order of their instants (module text)."""

    def __init__(self, entries: Sequence[dict] = ()) -> None:
        self.entries: List[dict] = sorted(({"t_s": float(e["t_s"]), "track": int(e["track"]),
                                            "identity": str(e.get("identity") or "")} for e in entries),
                                          key=lambda e: e["t_s"])
        self._next = 0                                 # (headless) the first action not applied yet

    def record(self, t_s: float, tid: int, identity: Optional[str]) -> dict:
        e = {"t_s": float(t_s), "track": int(tid), "identity": str(identity or "")}
        self.entries.append(e)
        self.entries.sort(key=lambda x: x["t_s"])
        return e

    def truncate(self, t_s: float) -> None:
        """A seek to t_s: the actions of later instants dropped."""
        self.entries = [e for e in self.entries if e["t_s"] <= float(t_s) + _EPS_S]
        self._next = min(self._next, len(self.entries))

    def state_at(self, t_s: float) -> Dict[int, str]:
        """The manual identities in force at t_s (the last action per track; a removal leaves none)."""
        out: Dict[int, str] = {}
        for e in self.entries:
            if e["t_s"] > float(t_s) + _EPS_S:
                break
            if e["identity"]:
                out[e["track"]] = e["identity"]
            else:
                out.pop(e["track"], None)
        return out

    # ------------------------------------------------------------------------------------------------ headless replay
    def next_at(self, t_s: float) -> Optional[float]:
        """The instant of the next action not applied yet, at or after t_s; None: none."""
        for e in self.entries[self._next:]:
            if e["t_s"] >= float(t_s) - _EPS_S:
                return e["t_s"]
        return None

    def apply_due(self, eng) -> List[dict]:
        """The actions of instants up to the engine's applied to it (each once); the list of those applied (an action
        whose track the engine does not have is skipped, not listed)."""
        done = []
        while self._next < len(self.entries) and self.entries[self._next]["t_s"] <= float(eng.t) + _EPS_S:
            e = self.entries[self._next]
            self._next += 1
            if apply(eng, e["track"], e["identity"]):
                done.append(dict(e, t_applied_s=float(eng.t)))
        return done

    # ------------------------------------------------------------------------------------------------ file
    def save(self, path: str) -> None:
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"version": OPERATOR_FILE_VERSION, "actions": self.entries}, fh, indent=1)
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: str) -> "OperatorLog":
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        if int(d.get("version", 0)) != OPERATOR_FILE_VERSION:
            raise ValueError(f"{path}: operator file version {d.get('version')}, this tool reads {OPERATOR_FILE_VERSION}")
        return cls(d.get("actions") or [])
