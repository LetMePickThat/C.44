#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK LOG -- the track events of a played run kept in a text file (user, 18 December 2026: tracks drop and reopen,
the identity is lost; the run left no trace of why). A measurement tool, no effect on what is played or drawn.

The engine process (ui/common/radar_process.py) gives the tracker's own events of every step (Player._take: opened,
re-acquired, lost, dropped, with the cause the tracker states) to TrackLog.push, and every track snapshot the Player
exports (the live tracks at the tick's last step) to TrackLog.update, which writes them with the nearest neighbour.
Written to <work file>.track_events.txt (overwritten at each opening of the player), one line per event, columns
separated by " | ":
  t_s | track | event | level | mode | identity | why | job | updates | nearest | d_km | d_sigma
events: opened, re-acquired (a number back from the coast list), lost (kept in the coast list: why = the loss cause),
dropped (why = "merged into Tn", out of the domain, the CMS's cut-off, ...), identity (the CMS's or the operator's
identity changed: "old -> new", from the snapshots), reset (the play went back in time: a seek or a restart).
nearest / d_km / d_sigma: the nearest other live track, its distance in km and in transverse sigmas of this track
(range x angular sigma), from the last snapshot before the event for an end (lost, dropped), from the snapshot
after it for an opening; "-" when this track is not in that snapshot (it opened and ended within one tick). The
snapshot is up to one tick (about 0.1 s) away from the event: the distances are approximate.
Switched with the Player's perf log (tool.display.perf_log): off, nothing is written. Read by tools/track_loss_diag.py.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, Optional

import numpy as np

from infra.params import P

ENABLED = bool(P.get("tool.display.perf_log"))


class TrackLog:
    def __init__(self, path: str):
        self._f = open(path, "w", encoding="utf-8")
        self._f.write("# Radar Mission Player: track events (ui/common/track_log.py)\n")
        self._f.write("# t_s | track | event | level | mode | identity | why | job | updates | nearest | d_km | d_sigma\n")
        self._live: Dict[int, dict] = {}              # the tracks of the last snapshot
        self._pend: list = []                         # the tracker's events not written yet
        self._t = float("-inf")

    def push(self, e: dict) -> None:
        """One tracker event (TrackManager.events row) of a step; written by the next update."""
        if str(e.get("event")) in ("opened", "re-acquired", "lost", "dropped"):
            self._pend.append(dict(e))

    @staticmethod
    def _nearest(tid: int, d: Optional[dict], others: Dict[int, dict]):
        if d is None:
            return "-", "-", "-"
        r = np.asarray(d["r_km"], float)
        best = None
        for k, o in others.items():
            if k != tid:
                dk = float(np.linalg.norm(np.asarray(o["r_km"], float) - r))
                if best is None or dk < best[0]:
                    best = (dk, k)
        if best is None:
            return "-", "-", "-"
        sig = max(float(np.linalg.norm(r)) * math.radians(float(d.get("sigma_deg", 0.0))), 1e-9)
        return str(best[1]), f"{best[0]:.3f}", f"{best[0] / sig:.2f}"

    def _line(self, t: float, tid: int, ev: str, d: Optional[dict], why: str = "", nn=("-", "-", "-"),
              extra: Optional[dict] = None) -> None:
        d = d or extra or {}
        self._f.write(f"{t:10.3f} | {tid} | {ev} | {d.get('level', '')} | {d.get('mode', '')} | "
                      f"{d.get('identity', '')} | {why} | {d.get('job', '')} | {d.get('updates', '')} | "
                      f"{nn[0]} | {nn[1]} | {nn[2]}\n")

    def update(self, t: float, tracks: Iterable[dict], coast: Optional[dict] = None) -> None:
        """tracks: the snapshot rows (TrackManager.snapshot)."""
        t = float(t)
        if t < self._t - 1e-9:
            self._f.write(f"{t:10.3f} | - | reset | | | | the play went back in time (from {self._t:.3f}) | | | | |\n")
            self._live.clear()
            self._pend.clear()
        self._t = t
        now = {int(d["track"]): d for d in tracks}
        for e in self._pend:
            tid, ev, te = int(e["track"]), str(e["event"]), float(e["t_s"])
            why = str(e.get("why", ""))
            if e.get("merged_into") not in (None, -1) and "merged" not in why:
                why = f"{why} (merged into T{e['merged_into']})".strip()
            if ev in ("lost", "dropped"):
                d = self._live.get(tid)
                self._line(te, tid, ev, d, why, self._nearest(tid, d, self._live), extra=e)
            else:
                d = now.get(tid)
                self._line(te, tid, ev, d, why, self._nearest(tid, d, now), extra=e)
        self._pend.clear()
        for tid, d in sorted(now.items()):
            old = self._live.get(tid)
            if old is not None and str(old.get("identity")) != str(d.get("identity")):
                self._line(t, tid, "identity", d, f"{old.get('identity')} -> {d.get('identity')}")
        self._live = now
        self._f.flush()

    def close(self) -> None:
        try:
            self._f.close()
        except Exception:
            pass


def new_log(path: Optional[str]) -> Optional[TrackLog]:
    return TrackLog(path) if (ENABLED and path) else None
