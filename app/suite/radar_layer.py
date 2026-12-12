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

  drift           M18: a thread of its own (sim/radar_drift.py) measures about once a second of wall time the attitude
                  turned since t_nav and, per face, the real sky noise against the plan's over its recent looks.

Note (M10, R5m-e): the engine and the display share the Python interpreter (GIL); the pace held in the window is to
be measured there.
"""
from __future__ import annotations

import os
import threading
import time
from typing import Optional

import numpy as np
from PyQt5.QtCore import QObject, QThread, pyqtSignal

from core.infra.params import P

from .player_perf import PerfLog, Timed

FPS = int(P.get("tool.display.sim_fps"))
DRIFT_PERIOD_S = 1.0                                # M18: the drift measured about this often (wall time)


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
            # (the mission plans at their instants; without them RULES LIGHT online: Mission_plans_specification.md)
            replanner = setup.replanner(background=True)
            self.progress.emit("drift meter (the sky of the plan)", -1.0)
            from sim import radar_drift as rd
            meter = rd.DriftMeter(setup.oracle.sc, setup.oracle.truth, float(setup.inputs.meta["t_nav_s"]),
                                  rd.plan_rx_sll_db(setup.inputs.plan["result"]))
            self.done.emit(setup, (player, meter, replanner))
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
        self.perf: Optional[PerfLog] = None         # R5m-e: where the wall time goes (suite/player_perf.py)
        self.replanner = None                       # rule planner P6: loop.replan.BackgroundReplanner (None: off)
        self.seed = 1
        self.last_replan: Optional[dict] = None     # the last swap's log entry, read by the display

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
                    if self.replanner is not None:      # (P6: the plan in progress dropped, t_nav's until the next)
                        self.replanner.reset()
                if cmd.get("play") is True and not c.playing:
                    c.play()
                elif cmd.get("play") is False:
                    c.pause()
                t0 = time.perf_counter()
                if c.playing:
                    with Timed(self.perf, "engine.tick"):
                        c.tick()
                    if self.replanner is not None:      # P6: the next plan launched / swapped in
                        with Timed(self.perf, "engine.replan"):
                            rec = self.replanner.poll(c.player, self.seed)
                        if rec is not None:
                            self.last_replan = rec
                self.t, self.achieved, self.alert = c.t, c.achieved, c.alert
            except Exception as exc:                # (shown by the layer; the thread stops)
                self.error = f"{type(exc).__name__}: {exc}"
                return
            if c.playing:
                with Timed(self.perf, "engine.sleep"):
                    time.sleep(max(0.002, frame - (time.perf_counter() - t0)))
            else:
                self._wake.wait(0.05)
                self._wake.clear()


class _DriftThread(threading.Thread):
    """M18: the drift of the world from the plan at the engine's instant, about once per DRIFT_PERIOD_S of wall time."""

    def __init__(self, meter, player, engine: "_EngineThread"):
        super().__init__(daemon=True, name="radar-drift")
        self.meter, self.player, self.engine = meter, player, engine
        self._stop = threading.Event()
        self.value = None                            # (t, attitude deg, {face: dB or None}), read by the display
        self.error: Optional[str] = None

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        last_t = None
        while not self._stop.is_set():
            t = float(self.engine.t)
            if t != last_t:
                try:
                    att = self.meter.attitude_deg(t)
                    sky = self.meter.sky_db(t, self.player.recent_looks())
                    self.value = (t, att, sky)
                    last_t = t
                except Exception as exc:             # (shown in the box; the thread stops)
                    self.error = f"{type(exc).__name__}: {exc}"
                    return
            self._stop.wait(DRIFT_PERIOD_S)


class RadarLayer(QObject):
    """The radar layer of a SimView: its setup, its engine thread and the commands of the view's clock."""
    status = pyqtSignal(str, float)                 # (text, fraction; < 0: no fraction)
    ready = pyqtSignal()
    failed = pyqtSignal(str)
    notice = pyqtSignal(str)                        # said once loaded (no mission plans: RULES LIGHT online)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup = None
        self.player = None
        self._worker: Optional[_SetupWorker] = None
        self._engine: Optional[_EngineThread] = None
        self._drift: Optional[_DriftThread] = None
        self.perf: Optional[PerfLog] = None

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

    def plots_at(self, t_s: float):
        """M6, M12: the detections to draw at t_s with their opacity ([] when the radar does not run)."""
        return self.player.plots_at(t_s) if self.player is not None and self.active else []

    def beams_between(self, t_a: float, t_b: float):
        """M20: the search beams of a frame covering (t_a, t_b] (loop.player.RadarPlayer.beams_between), None when
        the radar does not run."""
        return self.player.beams_between(t_a, t_b) if self.player is not None and self.active else None

    def conf_looks_between(self, t_a: float, t_b: float):
        """Gap E: the confirmation looks of a frame covering (t_a, t_b] (loop.player.RadarPlayer.conf_looks_between:
        directions, ranges, bands), empty when the radar does not run (the method was missing here: the Player
        stopped on it with the beams shown, user 11 December 2026)."""
        if self.player is None or not self.active:
            return np.zeros((0, 3)), np.zeros(0), []
        return self.player.conf_looks_between(t_a, t_b)

    def conf_beams_between(self, t_a: float, t_b: float):
        """The confirmation beams of a frame, up to their plots (loop.player.RadarPlayer.conf_beams_between); None
        when the radar does not run."""
        return self.player.conf_beams_between(t_a, t_b) if self.player is not None and self.active else None

    def plot_status(self, p) -> str:
        """Gap E: the plot's state as the radar knows it (loop.player.RadarPlayer.plot_status)."""
        return self.player.plot_status(p) if self.player is not None and self.active else "pending"

    def confirmed(self, p) -> bool:
        """Gap E: the plot p confirmed (loop.player.RadarPlayer.confirmed); False when the radar does not run."""
        return bool(self.player.confirmed(p)) if self.player is not None and self.active else False

    def latency(self):
        """Gap E: per face (confirmation latency 95 %, required) s (loop.player.RadarPlayer.latency); {} when the
        radar does not run."""
        return self.player.latency() if self.player is not None and self.active else {}

    def rates(self):
        """M7, M17: per face looks / detections / false alarms per second (None when the radar does not run)."""
        return self.player.rates() if self.player is not None and self.active else None

    def played_rr(self):
        """Per volume id (median, worst, number) of the revisit played; {} when the radar does not run."""
        return self.player.played_rr() if self.player is not None and self.active else {}

    def plan_result(self):
        """The result of the plan played now, None when the radar does not run."""
        return self.player.plan_result() if self.player is not None and self.active else None

    def replan(self):
        """Rule planner P6: (period s or 0 when off, the last swap's log entry or None)."""
        if self._engine is None or self._engine.replanner is None:
            return 0.0, None
        return self._engine.replanner.grid.period, self._engine.last_replan

    def drift(self):
        """M18: (t, attitude deg since t_nav, {face: sky gap dB or None}), or None not measured yet; its error, if any."""
        if self._drift is None:
            return None, None
        return self._drift.value, self._drift.error

    # ------------------------------------------------------------------------------------------------- life
    def activate(self, path: str, t0_s: float = 0.0, speed: float = 1.0) -> None:
        """The setup of the work file at path, in the background; ready() then the engine runs (paused) at t0_s."""
        self.deactivate()
        self._t0, self._speed0 = float(t0_s), float(speed)
        self.perf = PerfLog(os.path.splitext(path)[0] + ".player_perf.txt")    # R5m-e
        self._worker = _SetupWorker(path, self)
        self._worker.progress.connect(lambda s, f: self.status.emit(s, f))
        self._worker.done.connect(self._on_ready)
        self._worker.failed.connect(self._on_failed)
        self.status.emit("radar: preparing the mission plans", -1.0)
        self._worker.start()

    def _on_ready(self, setup, made) -> None:
        from loop.player import PlayClock
        player, meter, replanner = made
        self.setup, self.player = setup, player
        if self._t0 > 0.0:
            player.restart(min(self._t0, setup.duration_s))
        clock = PlayClock(player, speed=self._speed0, t_end_s=setup.duration_s, budget_s=0.8 / max(FPS, 1))
        self._engine = _EngineThread(clock)
        self._engine.perf = self.perf
        self._engine.replanner, self._engine.seed = replanner, setup.seed
        self._engine.start()
        self._drift = _DriftThread(meter, player, self._engine)
        self._drift.start()
        self.status.emit("radar: ready", 1.0)
        self.ready.emit()
        if setup.notice:                            # decision 6: said once the mission is loaded
            self.notice.emit(setup.notice)

    def _on_failed(self, msg: str) -> None:
        self.status.emit(f"radar: {msg}", -1.0)
        self.failed.emit(msg)

    def deactivate(self) -> None:
        if self._drift is not None:
            self._drift.stop()
            self._drift = None
        if self._engine is not None:
            self._engine.stop()
            self._engine.join(timeout=2.0)
            if self._engine.replanner is not None:
                self._engine.replanner.close()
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
