#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK LOG -- the track events of a played run kept in a text file (user, 18 December 2026: tracks drop and reopen,
the identity is lost; the run left no trace of why). A measurement tool, no effect on what is played or drawn.

The engine process (ui/common/radar_process.py) gives every track snapshot the Player exports (the live tracks at the
tick's last step) to TrackLog.update; the events are the differences between two snapshots, so a track that opens and
ends within one tick is not seen. Written to <work file>.track_events.txt (overwritten at each opening of the player),
one line per event, columns separated by " | ":
  t_s | track | event | level | mode | identity | why | job | updates
events: opened (a number not seen before), re-acquired (a number seen before, back), lost (gone, still kept by the
tracker in its coast list: why = the loss cause), dropped (gone and not kept: out of the domain, merged, CMS cut-off,
an ORT), identity (the CMS's or the operator's identity changed: "old -> new"), reset (the play went back in time:
a seek or a restart, the memory of the log starts again).
Switched with the Player's perf log (tool.display.perf_log): off, nothing is written. Read by tools/track_loss_diag.py.
"""
from __future__ import annotations

from typing import Dict, Iterable, Optional

from infra.params import P

ENABLED = bool(P.get("tool.display.perf_log"))


class TrackLog:
    def __init__(self, path: str):
        self._f = open(path, "w", encoding="utf-8")
        self._f.write("# Radar Mission Player: track events (ui/common/track_log.py)\n")
        self._f.write("# t_s | track | event | level | mode | identity | why | job | updates\n")
        self._live: Dict[int, dict] = {}              # the tracks of the last snapshot
        self._seen: set = set()                       # every number seen since the last reset
        self._t = float("-inf")

    def _line(self, t: float, tid: int, ev: str, d: Optional[dict], why: str = "") -> None:
        d = d or {}
        self._f.write(f"{t:10.3f} | {tid} | {ev} | {d.get('level', '')} | {d.get('mode', '')} | "
                      f"{d.get('identity', '')} | {why} | {d.get('job', '')} | {d.get('updates', '')}\n")

    def update(self, t: float, tracks: Iterable[dict], coast: Optional[dict] = None) -> None:
        """tracks: the snapshot rows (TrackManager.snapshot); coast: the tracker's lost tracks still kept
        (tid -> Track with .why)."""
        t = float(t)
        if t < self._t - 1e-9:
            self._f.write(f"{t:10.3f} | - | reset | | | | the play went back in time (from {self._t:.3f}) | |\n")
            self._live.clear()
            self._seen.clear()
        self._t = t
        now = {int(d["track"]): d for d in tracks}
        for tid, d in sorted(now.items()):
            old = self._live.get(tid)
            if old is None:
                self._line(t, tid, "re-acquired" if tid in self._seen else "opened", d)
                self._seen.add(tid)
            elif str(old.get("identity")) != str(d.get("identity")):
                self._line(t, tid, "identity", d, f"{old.get('identity')} -> {d.get('identity')}")
        for tid, old in sorted(self._live.items()):
            if tid not in now:
                tr = (coast or {}).get(tid)
                if tr is not None:
                    self._line(t, tid, "lost", old, str(getattr(tr, "why", "")))
                else:
                    self._line(t, tid, "dropped", old)
        self._live = now
        self._f.flush()

    def close(self) -> None:
        try:
            self._f.close()
        except Exception:
            pass


def new_log(path: Optional[str]) -> Optional[TrackLog]:
    return TrackLog(path) if (ENABLED and path) else None
