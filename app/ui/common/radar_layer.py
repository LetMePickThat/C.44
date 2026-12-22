#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR LAYER -- the radar played in the Scenario Editor's views (RMPv2 R5-min, step R5m-b2, decisions M1-M4, M8, M13,
M14 of Documentation/radar/RMPv2_specification.md section 10, the user, 9-10 December 2026).

  activate(path)  the engine process (ui/common/radar_process.py, point 1 of the display speed, user 12 December 2026:
                  in a thread the engine and the display shared the Python interpreter, the GIL): the work file's setup
                  there (sim.radar_run.prepare: the kept exact calculation at t_nav, its plan rebuilt when its cache
                  is missing or stale, M14, with its progress; then the look tables and the first engine); refused
                  with the reason when the file has no exact calculation at t_nav or the mission changed since (M2).
  the engine      runs radar.loop.player.PlayClock there: each turn one tick within a frame's wall time (tool.display.
                  sim_fps), so that a pause, a speed or a seek waits a frame at most; after each turn it sends what
                  changed, kept here (_Mirror): the instant reached, x asked / x achieved and the alert (M4), the plots
                  and their confirmation states, the beams, the rates (R5m-d), the drift (M18), the plan played.
  commands        play, pause, set_speed, seek: sent to the process, the latest of each applied at its next turn (a
                  slider dragged restarts the engine once per turn at most, M8); the messages of a turn before the
                  last seek dropped.
"""
from __future__ import annotations

import atexit
import math
import os
import queue
import threading
import time
import weakref
from typing import Optional

import numpy as np
from PyQt5.QtCore import QCoreApplication, QObject, QTimer, pyqtSignal

from infra.params import P

from .player_perf import PerfLog, Timed, new_log

FPS = int(P.get("tool.display.sim_fps"))
_LIVE = weakref.WeakSet()                           # the layers with an engine process (stopped at the exit)
_STOPPING: list = []                                # (threads ending engine processes in the background)


@atexit.register
def _stop_all() -> None:
    """At the exit of the display's process: every engine process stopped (multiprocessing waits for them)."""
    for layer in list(_LIVE):
        try:
            layer._stop_process(wait=True)
        except Exception:  # noqa: BLE001
            pass
    for th in list(_STOPPING):
        th.join(5.0)


def _finish_process(p, cmd_q, out_q) -> None:
    """An engine process asked to stop: waited for (its messages drained meanwhile, so that its queue's feeder can
    end), terminated after 2 s, its queues closed. In the background (non-blocking stop, audit 3 P8) or at the
    exit."""
    if p is not None:
        end = time.perf_counter() + 2.0
        while p.is_alive() and time.perf_counter() < end:
            try:
                out_q.get(timeout=0.05)
            except Exception:  # noqa: BLE001 -- (empty, or the queue broken: the process is waited for anyway)
                time.sleep(0.01)
        if p.is_alive():
            p.terminate()
            p.join(timeout=1.0)
        else:
            p.join(timeout=0.1)
    for qq in (cmd_q, out_q):
        if qq is not None:
            try:
                qq.cancel_join_thread()
                qq.close()
            except Exception:  # noqa: BLE001
                pass


class _Mirror:
    """The display's copy of what the engine process sent: the readers of radar.loop.player.RadarPlayer on it."""

    def __init__(self):
        from collections import deque
        from .radar_process import TrackDecoder
        self._trk = TrackDecoder()                   # (RT-PERF P2: the tracks rebuilt from the array and slow fields)
        self.plots = deque()
        self.status: dict = {}
        self.conf = deque()
        self.beams = deque()                         # (last end, base, d, rng, face, t0, t1) per turn
        self.rates, self.latency, self.played, self.thermal = None, {}, {}, {}
        self.load: dict = {}                         # RADAR STATUS: the load measured on what is played
        self.tracks: list = []                       # gap F: the live tracks (radar.loop.track snapshot rows)
        self.trk_ev: list = []
        self.link = None                             # data link: (tracks received, last message's instant)
        self.uplink: dict = {}                       # uplink: link number -> the friendly object's last message

    def take(self, data: dict) -> None:
        from radar.loop.player import BEAM_KEEP_S, PERSIST_S
        exp = data.get("export")
        if exp:
            self.plots.extend(exp["plots"])
            self.conf.extend(exp["conf"])
            self.status.update(exp["status"])
            if exp.get("tracks") is not None:
                self.tracks = self._trk.decode(exp["tracks"])
            if len(self.status) > 200000:
                self.status = dict(list(self.status.items())[-100000:])
        b = data.get("beams")
        if isinstance(b, dict):                      # (RT-PERF P3: a few numbers per look, expanded when drawn)
            self.beams.append((float(np.max(b["t1"])), np.asarray(b["face"], np.int64), b["du"], b["dv"],
                               np.asarray(b["kind"], np.int64), np.asarray(b["sub"], np.int64), b["uv"], b["rng"],
                               b["t0"], b["t1"]))
        elif b is not None:                          # (the polygons themselves: the former format)
            self.beams.append((float(np.max(b[5])),) + tuple(b))
        if "box" in data:
            self.rates, self.latency, self.played, self.thermal = data["box"][:4]
            self.load = data["box"][4] if len(data["box"]) > 4 else {}
        if "trk_ev" in data:
            self.trk_ev = data["trk_ev"]
        if "link" in data:
            self.link = data["link"]
        if "uplink" in data:
            self.uplink = data["uplink"]
        t = float(data["t"])
        while self.plots and self.plots[0].t_s < t - PERSIST_S:
            self.plots.popleft()
        while self.conf and self.conf[0][0] < t - BEAM_KEEP_S:
            self.conf.popleft()
        while self.beams and self.beams[0][0] < t - BEAM_KEEP_S:
            self.beams.popleft()

    def plots_at(self, t_now: float):
        from radar.loop.player import PERSIST_S, plots_shown
        return plots_shown(self.plots, self.status, t_now, PERSIST_S)

    def plot_status(self, p) -> str:
        from radar.loop.player import KU_PLOT
        if p.job == KU_PLOT:
            from ui.common.track_names import track_name
            return f"update of {track_name(p.track)}"
        return "confirmed" if p.job == -2 else str(self.status.get(p.job, "pending"))

    def confirmed(self, p) -> bool:
        from radar.loop.player import KU_PLOT
        return p.job in (-2, KU_PLOT) or self.status.get(p.job) == "confirmed"

    def beams_between(self, t_a: float, t_b: float):
        """radar.loop.player.RadarPlayer.beams_between on the beams sent (each look once, the latest BEAM_MAX)."""
        from radar.loop.beams import SIDES, polygons
        from radar.loop.player import BEAM_MAX
        t_a, t_b = float(t_a), float(t_b)
        parts, pars = [], []
        for e in self.beams:
            t_last = e[0]
            if t_last < t_a:
                continue
            t0, t1 = e[-2], e[-1]
            sel = (t0 <= t_b) & ((t1 > t_a) if t_b > t_a else (t1 >= t_a))
            if not sel.any():
                continue
            if len(e) == 10:                         # (P3: face, du, dv, kind, sub, uv, range, t0, t1)
                pars.append(tuple(x[sel] for x in e[1:9]))
            else:                                    # (base, d, range, face, t0, t1)
                _t, base, d, rng, face, t0, _t1 = e
                parts.append((base[sel], d[sel], rng[sel], face[sel], t0[sel]))
        if pars and parts:                           # (both formats: the numbers expanded here, as the engine did)
            for face, du, dv, kind, sub, uv, rng, t0 in pars:
                base, d = polygons(face, du, dv, kind, sub, uv)
                parts.append((base.astype(np.float32), d.astype(np.float32), rng, face, t0))
            pars = []
        if pars:
            face, du, dv, kind, sub, uv, rng, t0 = (np.concatenate([p[i] for p in pars]) for i in range(8))
            if BEAM_MAX and len(rng) > BEAM_MAX:
                keep = np.argsort(t0, kind="stable")[-BEAM_MAX:]
                face, du, dv, kind, sub, uv, rng = face[keep], du[keep], dv[keep], kind[keep], sub[keep], uv[keep], \
                    rng[keep]
            base, d = polygons(face, du, dv, kind, sub, uv)
            # (the engine sent float32 polygons before P3: the same picture, the same floats)
            return base.astype(np.float32).astype(float), d.astype(np.float32).astype(float), rng, face
        if not parts:
            z = np.zeros((0, SIDES, 3))
            return z, z.copy(), np.zeros(0), np.zeros(0, np.int64)
        base, d, rng, face, t0 = (np.concatenate([p[i] for p in parts]) for i in range(5))
        if BEAM_MAX and len(rng) > BEAM_MAX:
            keep = np.argsort(t0, kind="stable")[-BEAM_MAX:]
            base, d, rng, face = base[keep], d[keep], rng[keep], face[keep]
        return base.astype(float), d.astype(float), rng, face

    def conf_beams_between(self, t_a: float, t_b: float):
        from radar.loop.player import conf_cones, conf_selected
        return conf_cones(conf_selected(self.conf, t_a, t_b))

    def conf_looks_between(self, t_a: float, t_b: float):
        from radar.loop.player import conf_looks_of
        return conf_looks_of(self.conf, t_a, t_b)


_OLD_READERS: list = []                             # RTT-4: shared records of past plays whose blocks an array of
                                                    # this process still views (closed again at each deactivate)


def _release_old_readers() -> None:
    """(Audit 3, 17 December 2026) The shared records of past plays closed: a block an array of this process still
    views stays mapped (truth.shared: closing it raises BufferError, kept for a later try); a reader whose blocks
    are all closed is dropped."""
    keep = []
    for rd in _OLD_READERS:
        try:
            rd.close()
        except Exception:  # noqa: BLE001 -- (a reader that cannot close now: tried again at the next deactivate)
            keep.append(rd)
            continue
        if getattr(rd, "_stale", None):
            keep.append(rd)
    _OLD_READERS[:] = keep


class RadarLayer(QObject):
    """The radar layer of a SimView: its engine process and the commands of the view's clock."""
    status = pyqtSignal(str, float)                 # (text, fraction; < 0: no fraction)
    ready = pyqtSignal()
    failed = pyqtSignal(str)
    notice = pyqtSignal(str)                        # said once loaded (no mission plans: RULES LIGHT online)
    live_events_changed = pyqtSignal()              # RTT-5a: the ownship's live events in force changed
    event_refused = pyqtSignal(str)                 # RTT-5a: a live event or a cancel refused (the reason)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup = None                           # (the process's: duration_s, seed, notice, replan period, plan_set)
        self.player = None                          # (_Mirror once ready)
        self._proc = None
        self._cmd_q = self._out_q = None
        self._ready = False
        self._error: Optional[str] = None
        self._seq = 0
        self._t = 0.0
        self._pace = (None, None, False)
        self._plan = None
        self._replan = None
        self._drift = (None, None)
        self.perf: Optional[PerfLog] = None
        self.shared = None                          # RTT-4: truth.shared.SharedReader of the display's record
        self.truth_lists: dict = {}                 # (its attitude events and RV records, from the turns)
        self.lists_seq = 0
        self.turns = 0                              # the engine's turns taken since the start (performance: PlaybackMixin)
        self.truth_lag = False
        self.t_end: Optional[float] = None          # (the run's end brought in: ship lost)
        self.live_events: list = []                 # RTT-5a: the ownship's live events in force (truth/live_events.py)
        self.live_sc: Optional[dict] = None         # ... and the scenario holding them (None: none yet)
        self.live_lines: list = []                  # RTT-5a3: the lines of OWNSHIP MANOEUVRES (truth/live_events.LINE)
        self.horizon = 0.0                          # RTT-5a2: the engine's judged horizon (V7), at the last turn
        self._timer = QTimer(self)                  # (the messages read between two frames too)
        self._timer.setInterval(15)
        self._timer.timeout.connect(self._pump)

    # ------------------------------------------------------------------------------------------------- messages
    def _pump(self) -> None:
        """Every message the process sent since the last call (timed as view.pump: 22 December 2026, the part of
        the display's time no section covered)."""
        from ui.common.player_perf import Timed
        with Timed(self.perf, "view.pump"):
            self._pump_now()

    def _pump_now(self) -> None:
        q = self._out_q
        if q is None:
            return
        for _ in range(10000):
            try:
                m = q.get_nowait()
            except queue.Empty:
                break
            except (EOFError, OSError):
                break
            kind = m[0]
            if kind == "turn":
                data = m[1]
                for name, w, c in data.get("perf", ()):
                    if self.perf is not None:
                        self.perf.add(name, w, c)
                if "live_events" in data:           # (RTT-5a: before the seek filter, never lost)
                    self.live_events, self.live_sc = list(data["live_events"]), data.get("sc")
                    self.live_lines = list(data.get("lines", self.live_lines))
                    self.live_events_changed.emit()
                if "event_refused" in data:
                    self.event_refused.emit(str(data["event_refused"]))
                if data["seq"] != self._seq or self.player is None:
                    continue                        # (a turn before the last seek)
                self._t = float(data["t"])
                self.turns += 1                     # (the view draws a frame again only after a new turn)
                self._pace = (data["speed"], data["achieved"], data["alert"])
                if "plan_result" in data:
                    self._plan = data["plan_result"]
                if "replan" in data:
                    self._replan = data["replan"]
                if "drift" in data:
                    self._drift = data["drift"]
                if "truth_lists" in data:           # RTT-4
                    self.truth_lists = data["truth_lists"]
                    self.lists_seq += 1
                self.truth_lag = bool(data.get("truth_lag", False))
                self.horizon = float(data.get("horizon", data["t"]))   # (RTT-5a2: the engine's judged horizon)
                if "t_end" in data:
                    self.t_end = float(data["t_end"])
                self.player.take(data)
            elif kind == "progress":
                self.status.emit(m[1], m[2])
            elif kind == "ready":                  # (out of the frame that read it)
                QTimer.singleShot(0, lambda info=m[1]: self._on_ready(info))
            elif kind == "failed":
                msg = m[1]
                self._stop_process()
                QTimer.singleShot(0, lambda: self._on_failed(msg))
                return
            elif kind == "error":
                self._error = m[1]
            elif kind == "exit":
                self._ready = False

    # ------------------------------------------------------------------------------------------------- state
    @property
    def preparing(self) -> bool:
        return self._proc is not None and not self._ready and self._error is None

    @property
    def active(self) -> bool:
        return self._ready and self._error is None and self._proc is not None and self._proc.is_alive()

    @property
    def t(self) -> float:
        """The instant of the last turn taken (no side effect: the messages are taken by pump(), on the layer's timer
        or when the view asks, between two frames: audit 3 P8)."""
        return float(self._t)

    def pump(self) -> None:
        """Every message the engine process sent since the last call, taken now (the view's frame start, if it wants
        the freshest turn; the layer's timer does it every 15 ms otherwise)."""
        self._pump()

    @property
    def duration_s(self) -> float:
        if self.setup is None:
            return 0.0
        d = self.setup.duration_s                    # (DW-5b: None without an end date)
        return math.inf if d is None else float(d)

    def pace(self):
        """(x asked, x achieved or None, alert) for the badge (M4)."""
        if not self._ready:
            return None, None, False
        return self._pace

    def error(self) -> Optional[str]:
        return self._error

    def _on(self) -> bool:
        return self.player is not None and self.active

    def plots_at(self, t_s: float):
        """M6, M12: the detections to draw at t_s with their opacity ([] when the radar does not run)."""
        return self.player.plots_at(t_s) if self._on() else []

    def beams_between(self, t_a: float, t_b: float):
        """M20: the search beams of a frame covering (t_a, t_b] (radar.loop.player.RadarPlayer.beams_between), None when
        the radar does not run."""
        return self.player.beams_between(t_a, t_b) if self._on() else None

    def conf_looks_between(self, t_a: float, t_b: float):
        """Gap E: the confirmation looks of a frame covering (t_a, t_b] (directions, ranges, bands), empty when the
        radar does not run."""
        if not self._on():
            return np.zeros((0, 3)), np.zeros(0), []
        return self.player.conf_looks_between(t_a, t_b)

    def conf_beams_between(self, t_a: float, t_b: float):
        """The confirmation beams of a frame, up to their plots; None when the radar does not run."""
        return self.player.conf_beams_between(t_a, t_b) if self._on() else None

    def plot_status(self, p) -> str:
        """Gap E: the plot's state as the radar knows it."""
        return self.player.plot_status(p) if self._on() else "pending"

    def confirmed(self, p) -> bool:
        """Gap E: the plot p confirmed; False when the radar does not run."""
        return bool(self.player.confirmed(p)) if self._on() else False

    def latency(self):
        """Gap E: per face (confirmation latency 95 %, required) s; {} when the radar does not run."""
        return dict(self.player.latency or {}) if self._on() else {}

    def rates(self):
        """M7, M17: per face looks / detections / false alarms per second (None when the radar does not run)."""
        return self.player.rates if self._on() else None

    def thermal(self):
        """V6.56.1: per face (buffer filled, shedding level, alert); {} when the radar does not run."""
        return dict(getattr(self.player, "thermal", None) or {}) if self._on() else {}

    def live_load(self) -> dict:
        """RADAR STATUS: per face the measured transmit time per band, processing, memory and transport loads;
        {} when the radar does not run."""
        return dict(getattr(self.player, "load", None) or {}) if self._on() else {}

    def tracks(self) -> list:
        """Gap F: the live tracks (radar.loop.track snapshot rows, ship frame); [] when the radar does not run."""
        return list(getattr(self.player, "tracks", None) or []) if self._on() else []

    def datalink(self):
        """(Data link, user 16 December 2026) (tracks a friendly object holds, sent instant of the last message
        received); None when the radar does not run."""
        return getattr(self.player, "link", None) if self._on() else None

    def uplink(self) -> dict:
        """(Uplink, user 16 December 2026) The friendly objects' last messages received (link number -> message:
        position and velocity in ICRF at its sent instant); {} when the radar does not run."""
        return dict(getattr(self.player, "uplink", None) or {}) if self._on() else {}

    def track_stats(self) -> dict:
        """Gap F: tracks held (TWS / Ku), openings / losses / drops per minute; {} when the radar does not run."""
        if not self._on():
            return {}
        from radar.loop.player import TRACK_WINDOW_S, track_stats_of
        ev = list(getattr(self.player, "trk_ev", None) or [])
        span = (ev[-1][0] - ev[0][0]) if len(ev) > 1 else TRACK_WINDOW_S
        return track_stats_of(self.tracks(), ev, max(span, TRACK_WINDOW_S))

    def played_rr(self):
        """Per volume id (median, worst, number) of the revisit played; {} when the radar does not run."""
        return dict(self.player.played or {}) if self._on() else {}

    def plan_result(self):
        """The result of the plan played now, None when the radar does not run."""
        return self._plan if self._on() else None

    def replan(self):
        """Rule planner P6: (period s or 0 when off, the last swap's log entry or None)."""
        if self.setup is None:
            return 0.0, None
        return float(self.setup.replan_period_s or 0.0), self._replan

    def model(self) -> str:
        """RT-6: the model the radar plays ("realtime", "mission_plans", "light_online"; "" before ready)."""
        return str(getattr(self.setup, "model", "") or "") if self.setup is not None else ""

    def drift(self):
        """M18: (t, attitude deg since t_nav, {face: sky gap dB or None}), or None not measured yet; its error, if any."""
        if not self._ready:
            return None, None
        return self._drift

    # ------------------------------------------------------------------------------------------------- life
    def activate(self, path: str, t0_s: float = 0.0, speed: float = 1.0, model: Optional[str] = None) -> None:
        """The engine process on the work file at path; ready() then the engine runs (paused) at t0_s. model (RT-6):
        the model played (sim.radar_run.MODELS; None: tool.display.rt.player_model)."""
        import multiprocessing as mp
        from ui.common import radar_process
        self.deactivate()
        self.perf = new_log(os.path.splitext(path)[0] + ".player_perf.txt")    # R5m-e (None: tool.display.perf_log off)
        ctx = mp.get_context("spawn")
        self._cmd_q, self._out_q = ctx.Queue(), ctx.Queue()
        self._seq = 0
        self._t = float(t0_s)
        self._error = None
        self._proc = ctx.Process(target=radar_process.main_entry, name="radar-engine",
                                 args=(os.path.abspath(path), float(t0_s), float(speed), FPS, self._cmd_q,
                                       self._out_q, os.getpid(), model), daemon=False)
        self.status.emit("radar: preparing the mission plans", -1.0)
        self._proc.start()
        _LIVE.add(self)
        self._timer.start()
        app = QCoreApplication.instance()
        if app is not None and not getattr(self, "_quit_hooked", False):
            app.aboutToQuit.connect(self._stop_on_quit)
            self._quit_hooked = True

    def _on_failed(self, msg: str) -> None:
        self.status.emit(f"radar: {msg}", -1.0)
        self.failed.emit(msg)

    def _on_ready(self, info: dict) -> None:
        if self._proc is None:                      # (deactivated meanwhile)
            return
        from types import SimpleNamespace
        self.setup = SimpleNamespace(**info)        # (the process's setup as the display reads it)
        if info.get("truth") is not None:           # RTT-4: the truth propagated in the engine process, shared
            from truth import propagate as prop
            from truth.shared import SharedReader
            prop.AHEAD_MODE = "clamp"               # (a display read past the record: bounded, said once)
            self.shared = SharedReader(info["truth"])
            self.truth_lists = dict(info.get("truth_lists") or {})
            self.lists_seq += 1
        self.live_lines = list(info.get("lines") or [])   # (RTT-5a3: the scenario's manoeuvres from the start)
        self.player = _Mirror()
        self._t = float(info["t"])
        self._pace = (info["speed"], None, False)
        self._ready = True
        self.status.emit("radar: ready", 1.0)
        self.ready.emit()
        if info.get("notice"):                      # decision 6: said once the mission is loaded
            self.notice.emit(info["notice"])

    def _stop_on_quit(self) -> None:
        self._stop_process(wait=True)

    def _stop_process(self, wait: bool = False) -> None:
        """The engine process asked to stop; waited for (2 s, then terminated) in a thread of its own unless wait
        (the exit): the display never freezes on it (audit 3 P8)."""
        self._timer.stop()
        p, cq, oq = self._proc, self._cmd_q, self._out_q
        self._proc = None
        self._cmd_q = self._out_q = None
        self._ready = False
        if p is not None:
            try:
                cq.put(("stop",))
            except Exception:  # noqa: BLE001
                pass
        if p is None and cq is None and oq is None:
            return
        if wait:
            _finish_process(p, cq, oq)
            return
        th = threading.Thread(target=_finish_process, args=(p, cq, oq), name="radar-stop", daemon=True)
        _STOPPING[:] = [x for x in _STOPPING if x.is_alive()] + [th]
        th.start()

    def truth_views(self):
        """RTT-4: (header, Truth, Geometry) of the display's shared record now (its lists from the turns); None
        without one."""
        import dataclasses
        rd = self.shared
        if rd is None:
            return None
        h = rd.header()
        tr = dataclasses.replace(rd.truth(), att_events=list(self.truth_lists.get("att_events", [])),
                                 rv=dict(self.truth_lists.get("rv", {})))
        return h, tr, rd.geometry()

    def deactivate(self) -> None:
        self._stop_process()
        if self.shared is not None:                 # (its blocks closed, those a view still holds kept mapped and
            _OLD_READERS.append(self.shared)        #  closed at a later deactivate)
            self.shared = None
        _release_old_readers()
        self.truth_lists, self.truth_lag, self.t_end = {}, False, None
        self.live_events, self.live_sc = [], None
        self.live_lines = []
        self.horizon = 0.0
        self.setup = self.player = None
        self._plan = self._replan = None
        self._drift = (None, None)

    # ------------------------------------------------------------------------------------------------- commands
    def _send(self, *msg) -> None:
        if self._proc is not None and self._cmd_q is not None:
            self._cmd_q.put(msg)

    def play(self) -> None:
        self._send("play")

    def pause(self) -> None:
        self._send("pause")

    def set_speed(self, x: float) -> None:
        self._send("speed", float(x))

    def set_datalink(self, up: bool, down: bool) -> None:
        """(DATALINK UP / DWN, user 16 December 2026) The ship's transmission and reception on or off
        (radar/loop/player.RadarPlayer.set_datalink)."""
        self._send("datalink", bool(up), bool(down))

    def classify(self, tid: int, identity: Optional[str]) -> None:
        """MANUAL-ID (user, 14 December 2026): the operator's classification of track tid (cms.MANUAL_IDENTITIES;
        None / "": removed), applied by the engine at its instant (radar/loop/player.RadarPlayer.classify)."""
        self._send("classify", int(tid), str(identity or ""))

    def characterise(self, tid: int, cls: Optional[str]) -> None:
        """MANUAL-CHAR (user, 14 December 2026): the operator's characterisation of track tid (cms.manual_classes();
        None / "": removed), applied by the engine at its instant (radar/loop/player.RadarPlayer.characterise)."""
        self._send("characterise", int(tid), str(cls or ""))

    def active_tracking(self, tid: int, value: Optional[str]) -> None:
        """(User, 15 December 2026) Force / Prohibit Active Tracking of track tid ("force" / "prohibit"; None / "":
        removed), applied by the engine at its instant (radar/loop/player.RadarPlayer.active_tracking)."""
        self._send("active_tracking", int(tid), str(value or ""))

    def add_live_event(self, kind: str, t_asked_s: float, item: dict) -> None:
        """RTT-5a: a manoeuvre ("manoeuvre") or an attitude waypoint ("attitude") of the ownship added at t_asked_s at
        the earliest (the engine sets its effective instant: ui/common/radar_process.py)."""
        self._send("live_event", str(kind), float(t_asked_s), dict(item))

    def cancel_live_event(self, key: str) -> None:
        """RTT-5a3: a line of OWNSHIP MANOEUVRES taken away (truth/live_events.LINE key: a scenario item or a live
        one, still to come or a burn under way)."""
        self._send("remove_line", str(key))

    def seek(self, t_s: float) -> None:
        if self._proc is None:
            return
        self._seq += 1
        self._send("seek", float(t_s), self._seq)
        self._t = float(t_s)                        # (shown at once; the engine confirms at its next turn)
        if self.player is not None:
            self.player = _Mirror()                 # (the plots and beams of the run before dropped)
