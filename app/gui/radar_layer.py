#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR LAYER -- the radar played in the Scenario Editor's views (RMPv2 R5-min, step R5m-b2, decisions M1-M4, M8, M13,
M14 of Documentation/RMPv2_specification.md section 10, the user, 9-10 December 2026).

  activate(path)  the work file's setup in a worker thread (sim.radar_run.prepare: the kept exact calculation at t_nav,
                  its plan rebuilt when its cache is missing or stale, M14, with its progress; then the look tables and
                  the first engine); refused with the reason when the file has no exact calculation at t_nav or the
                  mission changed since (M2).
  the engine      a thread of its own (M3) runs loop.player.PlayClock: each turn one tick within a frame's wall time
                  (tool.display.sim_fps), so that a pause, a speed or a seek waits a frame at most; the display reads
                  the instant reached, x asked / x achieved and the alert (M4), the plots and rates (R5m-d).
  commands        play, pause, set_speed, seek: the latest of each kept and applied at the engine's next turn (a slider
                  dragged restarts the engine once per turn at most, M8).

Note (M10, R5m-e): the engine and the display share the Python interpreter (GIL); the pace held in the window is to
be measured there.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

from PyQt5.QtCore import QObject, QThread, pyqtSignal

from core.params import P

FPS = int(P.get("tool.display.sim_fps"))


class _SetupWorker(QThread):
    """sim.radar_run.prepare and the first engine, off the display's thread."""
    progress = pyqtSignal(str, float)
    done = pyqtSignal(object, object)               # (setup, player)
    failed = pyqtSignal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self) -> None:
        try:
            from loop.engine import tables_cache_path
            from loop.fastengine import FastEngine
            from loop.player import RadarPlayer
            from sim import radar_run as rr
            setup = rr.prepare(self.path, progress_cb=lambda s, f: self.progress.emit(str(s), float(f)),
                               stage_cb=lambda s: self.progress.emit(str(s), -1.0))
            tp = tables_cache_path(setup.plan_cache)
            self.progress.emit("look tables and engine", -1.0)
            player = RadarPlayer(lambda: FastEngine(setup.inputs, setup.mission, seed=setup.seed, tables_path=tp))
            self.done.emit(setup, player)
        except Exception as exc:                    # (RadarRunError, PlanError and any other: shown, never raised)
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class _EngineThread(threading.Thread):
    """The play clock's turns: the latest commands applied, then one tick within a frame's wall time."""

    def __init__(self, clock):
        super().__init__(daemon=True, name="radar-engine")
        self.clock = clock
        self._lock = threading.Lock()
        self._cmd: dict = {}
        self._wake = threading.Event()
        self._stop = False
        self.t = clock.t                            # what the display reads (plain values, set after each turn)
        self.achieved: Optional[float] = None
        self.alert = False
        self.error: Optional[str] = None

    def command(self, **kw) -> None:
        with self._lock:
            self._cmd.update(kw)
        self._wake.set()

    def stop(self) -> None:
        self._stop = True
        self._wake.set()

    def run(self) -> None:
        frame = 1.0 / max(FPS, 1)
        c = self.clock
        while not self._stop:
            with self._lock:
                cmd, self._cmd = self._cmd, {}
            try:
                if "speed" in cmd:
                    c.set_speed(cmd["speed"])
                if "seek" in cmd:
                    c.seek(cmd["seek"])
                if cmd.get("play") is True and not c.playing:
                    c.play()
                elif cmd.get("play") is False:
                    c.pause()
                t0 = time.perf_counter()
                if c.playing:
                    c.tick()
                self.t, self.achieved, self.alert = c.t, c.achieved, c.alert
            except Exception as exc:                # (shown by the layer; the thread stops)
                self.error = f"{type(exc).__name__}: {exc}"
                return
            if c.playing:
                time.sleep(max(0.002, frame - (time.perf_counter() - t0)))
            else:
                self._wake.wait(0.05)
                self._wake.clear()


class RadarLayer(QObject):
    """The radar layer of a SimView: its setup, its engine thread and the commands of the view's clock."""
    status = pyqtSignal(str, float)                 # (text, fraction; < 0: no fraction)
    ready = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup = None
        self.player = None
        self._worker: Optional[_SetupWorker] = None
        self._engine: Optional[_EngineThread] = None

    # ------------------------------------------------------------------------------------------------- state
    @property
    def preparing(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    @property
    def active(self) -> bool:
        return self._engine is not None and self._engine.is_alive()

    @property
    def t(self) -> float:
        return float(self._engine.t) if self._engine is not None else 0.0

    @property
    def duration_s(self) -> float:
        return float(self.setup.duration_s) if self.setup is not None else 0.0

    def pace(self):
        """(x asked, x achieved or None, alert) for the badge (M4)."""
        if self._engine is None:
            return None, None, False
        return self._engine.clock.speed, self._engine.achieved, bool(self._engine.alert)

    def error(self) -> Optional[str]:
        return self._engine.error if self._engine is not None else None

    # ------------------------------------------------------------------------------------------------- life
    def activate(self, path: str, t0_s: float = 0.0, speed: float = 1.0) -> None:
        """The setup of the work file at path, in the background; ready() then the engine runs (paused) at t0_s."""
        self.deactivate()
        self._t0, self._speed0 = float(t0_s), float(speed)
        self._worker = _SetupWorker(path, self)
        self._worker.progress.connect(lambda s, f: self.status.emit(s, f))
        self._worker.done.connect(self._on_ready)
        self._worker.failed.connect(self._on_failed)
        self.status.emit("radar: preparing the plan of the kept exact calculation", -1.0)
        self._worker.start()

    def _on_ready(self, setup, player) -> None:
        from loop.player import PlayClock
        self.setup, self.player = setup, player
        if self._t0 > 0.0:
            player.restart(min(self._t0, setup.duration_s))
        clock = PlayClock(player, speed=self._speed0, t_end_s=setup.duration_s, budget_s=0.8 / max(FPS, 1))
        self._engine = _EngineThread(clock)
        self._engine.start()
        self.status.emit("radar: ready", 1.0)
        self.ready.emit()

    def _on_failed(self, msg: str) -> None:
        self.status.emit(f"radar: {msg}", -1.0)
        self.failed.emit(msg)

    def deactivate(self) -> None:
        if self._engine is not None:
            self._engine.stop()
            self._engine.join(timeout=2.0)
            self._engine = None
        if self._worker is not None:
            try:
                self._worker.done.disconnect()
                self._worker.failed.disconnect()
            except TypeError:
                pass
            self._worker = None                     # (a setup still running ends on its own, its result dropped)
        self.setup = self.player = None

    # ------------------------------------------------------------------------------------------------- commands
    def play(self) -> None:
        if self._engine is not None:
            self._engine.command(play=True)

    def pause(self) -> None:
        if self._engine is not None:
            self._engine.command(play=False)

    def set_speed(self, x: float) -> None:
        if self._engine is not None:
            self._engine.command(speed=float(x))

    def seek(self, t_s: float) -> None:
        if self._engine is not None:
            self._engine.command(seek=float(t_s))
            self._engine.t = float(t_s)             # (shown at once; the engine confirms at its next turn)
