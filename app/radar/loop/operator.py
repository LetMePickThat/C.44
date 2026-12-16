#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPERATOR -- the operator's timed actions on the radar in the loop (MANUAL-ID, user 14 December 2026): the manual
classification (identity) of a track (TAC DISP right-click menu, ui/common/sim_view.py) and its removal; MANUAL-CHAR
(user, 14 December 2026): the manual characterisation (class) of a track and its removal, the same way.

  KINDS                      the kinds of action: "identity" (eng.cm.tm.set_manual, one of cms.MANUAL_IDENTITIES) and
                             "class" (eng.cm.tm.set_manual_class, one of cms.manual_classes()).
  apply(eng, tid, value, kind)  the action on an engine at its present instant (the CMS scores with it from its next
                             evaluation, cms/cms.py); False when the engine has no such track.
  OperatorLog                the actions of a play, each with the scenario instant the engine was at when it took it
                             ({"t_s", "track", "kind", "value"}; value "" = the manual identity / class removed). The
                             Player records them (radar/loop/player.RadarPlayer.classify / characterise) in memory: it
                             never writes next to the mission (user, 15 December 2026, M8: the actions go to the
                             telemetry only, when there is one); a file of them (save / load, version 4; versions 1-3
                             still read) is for a headless run given them (sim/radar_run.run, operator=), which
                             stops the engine exactly at each instant and applies them there (played = headless: the
                             engine's draws do not depend on its step sizes); the radar journal keeps those applied
                             (radar/loop/journal.py, op.*).
  seek                       after a seek to t the log keeps the actions of instants up to t (truncate): the later ones
                             belonged to the history played over again. The engine restarted by a seek is empty (M8):
                             its tracks are new, the earlier actions have no track left to apply to.

A play with a seek back is not replayed exactly headless (the headless run never restarts its engine).
RTT-5a (user, 15 December 2026): the ownship's live events (truth/live_events.py: kinds "manoeuvre" and "attitude")
are operator actions of the truth, not of the engine: an entry {"t_s": the effective instant, "track": -1, "kind",
"value": "", "event": the event}; record_event / remove_event (a cancel of one not played yet: as if never taken),
events() in their numbering order. apply_due and next_at pass over them (the headless run applies them to the truth
stream from the start, sim/radar_run.run: the same truth, so the same result). File version 3.
DW-5d (user, 16 December 2026, F8a): t_played_s, the last instant played (the Player's engine, played(); a seek back
brings it back with the actions, truncate); a headless run of a scenario without an end date stops there when no
t_end_s is given (sim/radar_run.run, F8b). File version 7 ("t_played_s"; None in a file of versions 1-6).
"""
from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Sequence

OPERATOR_FILE_VERSION = 7        # 1 (MANUAL-ID): {"t_s", "track", "identity"}; 2 (MANUAL-CHAR): {"t_s", "track",
#                                  "kind", "value"} (a version 1 file is read as identities); 3 (RTT-5a): the
#                                  ownship's live events (kinds TRUTH_KINDS, with "event"); 4 (RTT-5a3, 15 December
#                                  2026): kind "remove" (an item of the run taken away, truth/live_events.REMOVE);
#                                  5 (DW-3, dynamic world): kinds "launch", "object", "group" (bodies added); 6 (user,
#                                  15 December 2026): kind "at" (Force / Prohibit Active Tracking); 7 (DW-5d, 16
#                                  December 2026): "t_played_s", the last instant played
_READ_VERSIONS = (1, 2, 3, 4, 5, 6, 7)
KINDS = ("identity", "class", "at")   # "at" (user, 15 December 2026): value "force" / "prohibit" / "" (removed)
TRUTH_KINDS = ("manoeuvre", "attitude", "remove", "launch", "object", "group")   # RTT-5a: truth/live_events.KINDS;
#                                  RTT-5a3: REMOVE; DW-3: live_events.SPAWN_KINDS (bodies added during the play)
_EPS_S = 1e-9


def path_of(mission_path: str) -> str:
    """<work file>.operator.json next to the work file (the last play's operator actions)."""
    return f"{os.path.splitext(mission_path)[0]}.operator.json"


def entry(t_s: float, tid: int, value: Optional[str], kind: str = "identity") -> dict:
    """One action in the log's form; kind one of KINDS."""
    if kind not in KINDS:
        raise ValueError(f"operator action kind {kind!r}: one of {', '.join(KINDS)}")
    return {"t_s": float(t_s), "track": int(tid), "kind": str(kind), "value": str(value or "")}


def event_entry(ev: dict) -> dict:
    """RTT-5a: a live event of the ownship (truth/live_events.py) in the log's form."""
    if ev.get("kind") not in TRUTH_KINDS:
        raise ValueError(f"live event kind {ev.get('kind')!r}: one of {', '.join(TRUTH_KINDS)}")
    return {"t_s": float(ev["t_s"]), "track": -1, "kind": str(ev["kind"]), "value": "", "event": dict(ev)}


def _normal(e: dict) -> dict:
    """An action read (log, file, journal) in the log's form; a MANUAL-ID action ({"identity": ...}) as an identity."""
    if e.get("kind") in TRUTH_KINDS:
        ev = e.get("event")
        if not isinstance(ev, dict):
            ev = json.loads(e.get("value") or "{}")      # (a journal's row: the event in value)
        return event_entry(ev)
    if "kind" in e:
        return entry(e["t_s"], e["track"], e.get("value"), str(e["kind"]))
    return entry(e["t_s"], e["track"], e.get("identity"), "identity")


def apply(eng, tid: int, value: Optional[str], kind: str = "identity") -> bool:
    """The action on the engine at its present instant (both engines: eng.cm.tm)."""
    if kind == "class":
        return bool(eng.cm.tm.set_manual_class(int(tid), value or None, float(eng.t)))   # (t: the data link, I2)
    if kind == "at":
        return bool(eng.cm.tm.set_active_tracking(int(tid), value or None, float(eng.t)))
    if kind == "identity":
        return bool(eng.cm.tm.set_manual(int(tid), value or None, float(eng.t)))
    raise ValueError(f"operator action kind {kind!r}: one of {', '.join(KINDS)}")


class OperatorLog:
    """The operator's actions of a play, in the order of their instants (module text)."""

    def __init__(self, entries: Sequence[dict] = (), t_played_s: Optional[float] = None) -> None:
        self.entries: List[dict] = sorted((_normal(e) for e in entries), key=lambda e: e["t_s"])
        self._next = 0                                 # (headless) the first action not applied yet
        self.t_played_s = None if t_played_s is None else float(t_played_s)   # (DW-5d F8a: the last instant played)

    def played(self, t_s: float) -> None:
        """DW-5d (F8a): the play reached t_s (the last instant played kept: a running maximum)."""
        t = float(t_s)
        if self.t_played_s is None or t > self.t_played_s:
            self.t_played_s = t

    def record(self, t_s: float, tid: int, value: Optional[str], kind: str = "identity") -> dict:
        e = entry(t_s, tid, value, kind)
        self.entries.append(e)
        self.entries.sort(key=lambda x: x["t_s"])
        return e

    def record_event(self, ev: dict) -> dict:
        """RTT-5a: a live event of the ownship taken (at its effective instant)."""
        e = event_entry(ev)
        self.entries.append(e)
        self.entries.sort(key=lambda x: x["t_s"])
        return e

    def remove_event(self, eid: int) -> bool:
        """RTT-5a: a live event cancelled before it was played (as if never taken); False: none so numbered."""
        n = len(self.entries)
        self.entries = [e for e in self.entries if not (e["kind"] in TRUTH_KINDS and e["event"]["id"] == int(eid))]
        self._next = min(self._next, len(self.entries))
        return len(self.entries) != n

    def events(self) -> List[dict]:
        """RTT-5a: the live events of the log, in their numbering (injection) order."""
        return sorted((dict(e["event"]) for e in self.entries if e["kind"] in TRUTH_KINDS), key=lambda x: x["id"])

    def truncate(self, t_s: float) -> None:
        """A seek to t_s: the actions of later instants dropped."""
        self.entries = [e for e in self.entries if e["t_s"] <= float(t_s) + _EPS_S]
        self._next = min(self._next, len(self.entries))
        if self.t_played_s is not None:                # (DW-5d: the play goes on from t_s)
            self.t_played_s = min(self.t_played_s, float(t_s))

    def state_at(self, t_s: float, kind: str = "identity") -> Dict[int, str]:
        """The manual identities (kind "identity") or classes (kind "class") in force at t_s (the last action of that
        kind per track; a removal leaves none)."""
        out: Dict[int, str] = {}
        for e in self.entries:
            if e["t_s"] > float(t_s) + _EPS_S:
                break
            if e["kind"] != kind or e["kind"] in TRUTH_KINDS:
                continue
            if e["value"]:
                out[e["track"]] = e["value"]
            else:
                out.pop(e["track"], None)
        return out

    # ------------------------------------------------------------------------------------------------ headless replay
    def next_at(self, t_s: float) -> Optional[float]:
        """The instant of the next action not applied yet, at or after t_s; None: none."""
        for e in self.entries[self._next:]:
            if e["kind"] not in TRUTH_KINDS and e["t_s"] >= float(t_s) - _EPS_S:
                return e["t_s"]
        return None

    def apply_due(self, eng) -> List[dict]:
        """The actions of instants up to the engine's applied to it (each once, in their order); the list of those
        applied (an action whose track the engine does not have is skipped, not listed)."""
        done = []
        while self._next < len(self.entries) and self.entries[self._next]["t_s"] <= float(eng.t) + _EPS_S:
            e = self.entries[self._next]
            self._next += 1
            if e["kind"] in TRUTH_KINDS:                   # (RTT-5a: in the truth already, sim/radar_run.run)
                continue
            if apply(eng, e["track"], e["value"], e["kind"]):
                done.append(dict(e, t_applied_s=float(eng.t)))
        return done

    # ------------------------------------------------------------------------------------------------ file
    def save(self, path: str) -> None:
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"version": OPERATOR_FILE_VERSION, "t_played_s": self.t_played_s, "actions": self.entries},
                      fh, indent=1)
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: str) -> "OperatorLog":
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        if int(d.get("version", 0)) not in _READ_VERSIONS:
            raise ValueError(f"{path}: operator file version {d.get('version')}, this tool reads "
                             f"{', '.join(str(v) for v in _READ_VERSIONS)}")
        return cls(d.get("actions") or [], d.get("t_played_s"))
