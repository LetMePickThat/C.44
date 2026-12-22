#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLAYER PERF -- where the wall time of the Radar Mission Player goes (RMPv2 R5-min, step R5m-e: x100 asked, x30-x50
held and jerky in the window, the user, 10 December 2026). A measurement tool, no effect on what is played or drawn.

Every section timed reports its wall time and the CPU time of its own thread (time.thread_time): wall - CPU is the
time the thread waited (the GIL held by the other thread, the OS). Once a second of wall time, one line per section is
written to <work file>.player_perf.txt (overwritten at each opening of the player):
  engine.tick      the engine thread's tick (radar.loop.player.PlayClock.tick within its budget of 0.8 / fps)
  engine.sleep     the engine thread asleep between two ticks (its share of the frame left to the display)
  view.frame       the display's frame (_tick: set_time, every drawing, the volumes), then its parts
  view.ship        the ship / orbital view's objects (_frame_ship or _frame_global)
  view.plots       the detections (M6, M12)
  view.beams       the search beams (M20)
  view.selection, view.encounter, view.hide, view.boxes, view.info, view.update   the rest of the frame's drawing
  view.set_time    the whole of set_time (the slider and every drawing above); view.volumes the volumes after it;
  view.pace_box    the pace badge and the counters / drift box (M4, M17, M18)
  view.render      the VTK render of the window (GPU commands issued and waited for), from its start / end events
  view.gap         the event loop between two frames (Qt, the mouse, the paint)
  view.pump        the engine's messages read (RadarLayer._pump, between two frames too); view.grow the shared truth
                   record's growth taken (the Player's window, every display_refresh_ms)
  view.repeat      a frame not drawn again (no new turn of the engine, the same instant: repeat_frame_max_s)
with the frames per second, x asked, x achieved and the scenario time advanced per wall second.

Switched by tool.display.perf_log (radar_system.toml): off, new_log() gives None, every Timed section is then a no-op
and nothing is written (the engine process should then not collect its rows either: ENABLED).
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Dict, List, Optional

from infra.params import P

ENABLED = bool(P.get("tool.display.perf_log"))   # the Player's perf log written (a measurement tool)


def new_log(path: Optional[str]) -> Optional["PerfLog"]:
    """The play's perf log (path: the file written), or None when tool.display.perf_log is off."""
    return PerfLog(path) if ENABLED else None


class PerfLog:
    """Thread-safe accumulators of (wall, CPU) per section, written once a second of wall time."""

    def __init__(self, path: Optional[str]):
        self.path = path
        self._lock = threading.Lock()
        self._acc: Dict[str, List[float]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0])   # n, wall, cpu, max wall
        self._t0 = time.perf_counter()
        self._last = self._t0
        self._frames = 0
        self._sim0: Optional[float] = None
        self._open = False
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("# Radar Mission Player: wall time per section, once a second (ui/common/player_perf.py)\n"
                            "# columns: wall s | section | calls | wall ms per s | CPU ms per s | wait ms per s "
                            "(wall - CPU) | max wall ms of one call\n")
                self._open = True
            except OSError:
                self._open = False

    def add(self, name: str, wall_s: float, cpu_s: float) -> None:
        with self._lock:
            a = self._acc[name]
            a[0] += 1
            a[1] += wall_s
            a[2] += cpu_s
            a[3] = max(a[3], wall_s)

    def frame(self, t_sim: float, asked: Optional[float], achieved: Optional[float]) -> None:
        """One frame of the display; once a second of wall time, the line of each section."""
        now = time.perf_counter()
        with self._lock:
            self._frames += 1
            if self._sim0 is None:
                self._sim0 = t_sim
            span = now - self._last
            if span < 1.0:
                return
            acc, self._acc = self._acc, defaultdict(lambda: [0, 0.0, 0.0, 0.0])
            frames, self._frames = self._frames, 0
            sim0, self._sim0 = self._sim0, t_sim
            self._last = now
        if not self._open:
            return
        w = now - self._t0
        lines = [f"{w:8.1f} | ---- | fps {frames / span:5.1f} | x asked {asked if asked is not None else '-'} | "
                 f"x achieved {'-' if achieved is None else f'{achieved:.1f}'} | scenario s per wall s "
                 f"{(t_sim - sim0) / span:.1f}"]
        for name in sorted(acc):
            n, wall, cpu, mx = acc[name]
            lines.append(f"{w:8.1f} | {name:<13} | {n:5d} | {1000 * wall / span:7.1f} | {1000 * cpu / span:7.1f} | "
                         f"{1000 * (wall - cpu) / span:7.1f} | {1000 * mx:7.1f}")
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except OSError:
            pass


class Timed:
    """with Timed(log, "view.beams"): ... -- the section's wall and thread CPU time added to log (None: nothing)."""
    __slots__ = ("log", "name", "w", "c")

    def __init__(self, log: Optional[PerfLog], name: str):
        self.log, self.name = log, name

    def __enter__(self):
        if self.log is not None:
            self.w, self.c = time.perf_counter(), time.thread_time()
        return self

    def __exit__(self, *exc):
        if self.log is not None:
            self.log.add(self.name, time.perf_counter() - self.w, time.thread_time() - self.c)
        return False
