#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLAYER -- the clock -> engine adapter of the radar layer (RMPv2 R5-min, step R5m-b1, decisions M3, M4, M6, M7, M8 and
M13 of Documentation/radar/RMPv2_specification.md section 10, the user, 9-10 December 2026). No GUI: the Scenario Editor's
radar layer (R5m-b2) runs it in a worker thread and reads what it shows from it.

  RadarPlayer  the fast engine (radar/loop/fastengine.py) advanced in played steps (tool.loop.play_step_s) up to an asked
               instant, within a wall-time budget when one is given; restart(t) after a move of the slider: a new
               engine at t with an empty state (M8: its scheduler brought to t without any look judged); the
               detections kept for tool.loop.detection_persist_s of scenario time with their fading (M6, M12), placed
               at the direction and range the engine gives (the look's commanded direction and the echo's offsets in
               the face frame); per face the looks, detections and false alarms per second (M7).
  PlayClock    the clock of the layer: it asks speed x wall time, never beyond what the engine reached (T4: the clock
               slows down when the engine does not hold the pace and says so: x asked, x achieved, alert below
               tool.loop.pace_alert_frac of the asked speed, M4); the speeds of tool.loop.play_speeds (M13, x100 at most).

RT-6 (Realtime_pointing_model.md section 12, 13 December 2026): RadarPlayer.set_planner(radar/loop/replan.RealTimePlans)
(RT-6b, section 13: an update is computed off the play's path and adopted at a later instant; a play that reaches
that instant first is held there)
-- the engine advanced exactly to each check instant of the real-time model and checked there (its live updates in
place at the same instants of scenario time as headless), each played step given to its meter; a restart (seek)
adopts the live plan of the new instant at once.

MANUAL-ID (user, 14 December 2026): RadarPlayer.classify(tid, identity) applies the operator's classification of a
track at the engine's instant (radar/loop/operator.py) and records it with that instant (RadarPlayer.operator); a
restart (seek) keeps the actions of instants up to its own. MANUAL-CHAR (user, 14 December 2026):
RadarPlayer.characterise(tid, cls) the same for the operator's characterisation (class) of a track.

Data link (user, 16 December 2026, D1-D10): the messages of each played step pushed into a
radar/loop/datalink.LinkPicture (emptied by a restart, M8); RadarPlayer.datalink(t) its summary.

The wall clock is injectable (tests). Every public method of RadarPlayer takes its lock: the display thread may read
while the worker advances. Uses radar/loop/ and radar/ only (never sim/): the engine comes from a factory.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict, List, Optional, Tuple

import numpy as np

from radar.plan import optimizer as opt
from infra.params import P

from .engine import PLAY_STEP_S
from .interface import BANDS

PERSIST_S = float(P.get("tool.loop.detection_persist_s"))      # M6: a detection shown this long (scenario time)
REJECTED_PERSIST_S = float(P.get("tool.loop.rejected_persist_s"))   # a rejected plot (user, 12 December 2026)
PACE_ALERT_FRAC = float(P.get("tool.loop.pace_alert_frac"))    # M4: x achieved below this share of x asked: alert
SPEEDS: Tuple[float, ...] = tuple(float(x) for x in P.get("tool.loop.play_speeds"))   # M13
PLAYED_RR_WINDOW_S = float(P.get("tool.loop.played_rr_window_s"))   # the revisit played (user, 12 Dec 2026)
PLAYED_RR_PCT = float(P.get("tool.loop.played_rr_percentile"))     # its "worst": a percentile, not the maximum
RATE_WINDOW_S = float(P.get("tool.display.loop.rate_window_s"))     # M7: the per-face rates over the last this of scenario time
TRACK_WINDOW_S = float(P.get("tool.display.loop.track_window_s"))   # gap F: track openings / losses per minute over this
BEAM_MAX = int(P.get("tool.loop.beam_max_per_frame"))        # M20: beams of one frame at most (0: no cap)
BEAM_KEEP_S = float(P.get("tool.display.loop.beam_keep_s"))         # M20: the looks kept this long after their end (scenario time)
RECENT_LOOKS_MAX = int(P.get("tool.display.loop.recent_looks_max"))  # M18: the looks of a face whose sky noise is compared
PACE_WINDOW_S = float(P.get("tool.display.loop.pace_window_s"))     # x achieved measured over the last this of wall time
_FACE_AX = [tuple(np.array(v, float) for v in opt.face_frame(p)) for p in opt.FACE_PHI]   # (n, e_u, e_v) per face


def detection_dir(dir_ship, face: int, off_u_deg: float, off_v_deg: float) -> np.ndarray:
    """The unit direction (ship frame) of an echo at (off_u, off_v) from the look's commanded direction, in the face's
    local axes at the beam axis: the inverse of sim/oracle.Oracle.look (off = atan2(d . a, d . d_c))."""
    d_c = np.asarray(dir_ship, float)
    d_c = d_c / np.linalg.norm(d_c)
    e_u = _FACE_AX[int(face)][1]
    a_h = e_u - (e_u @ d_c) * d_c
    a_h = a_h / np.linalg.norm(a_h)
    a_v = np.cross(d_c, a_h)
    d = d_c + math.tan(math.radians(off_u_deg)) * a_h + math.tan(math.radians(off_v_deg)) * a_v
    return d / np.linalg.norm(d)


def plots_shown(plots, status: Dict[int, str], t_now: float, persist_s: float) -> List[Tuple["Plot", float]]:
    """The detections to draw at t_now with their opacity: 1 at its instant, falling linearly to 0 after persist_s
    (M6, M12; a rejected plot REJECTED_PERSIST_S); none after t_now. (RadarPlayer.plots_at, and the display's copy of
    the engine process's state, ui/common/radar_layer.py.)"""
    out = []
    for p in plots:
        age = float(t_now) - p.t_s
        # (user, 12 December 2026: the rejected ones kept as long as the others, the false alarms were too
        # brief to be seen; their state in the data block)
        keep = (min(persist_s, REJECTED_PERSIST_S) if p.job != -2 and status.get(p.job) == "rejected"
                else persist_s)    # (a rejected plot: 1 s, user 12 December 2026)
        if 0.0 <= age < keep:
            out.append((p, 1.0 - age / keep))
    return out


def track_stats_of(tracks, events, span_s: float) -> Dict[str, float]:
    """Gap F: tracks held (TWS / Ku) and openings / losses / drops per minute over the window (the player and the
    display's copy alike)."""
    span = min(TRACK_WINDOW_S, max(span_s, 0.0))
    k = 60.0 / span if span > 1e-9 else 0.0
    n = {"opened": 0, "lost": 0, "dropped": 0}
    for _t, e in events:
        if e in n:
            n[e] += 1
    return {"tracks": float(len(tracks)), "tws": float(sum(1 for t in tracks if t.get("mode") == "tws")),
            "ku": float(sum(1 for t in tracks if t.get("mode") == "ku")),
            "opened_per_min": n["opened"] * k, "lost_per_min": n["lost"] * k, "dropped_per_min": n["dropped"] * k}


def conf_selected(conf_looks, t_a: float, t_b: float) -> list:
    """The confirmation looks (RadarPlayer._conf_looks rows) transmitting in (t_a, t_b] (t_a == t_b: at t_b)."""
    ta, tb = float(t_a), float(t_b)
    return [x for x in conf_looks if x[0] <= tb and ((x[0] + x[6] > ta) if tb > ta else (x[0] + x[6] >= ta))]


def conf_cones(sel: list):
    """The beams of confirmation looks (rows of conf_selected) up to their plots (radar.loop.beams.confirmation_cones)."""
    from . import beams as bm
    if not sel:
        return bm.confirmation_cones(np.zeros(0, np.int64), np.zeros((0, 3)), np.zeros(0), np.zeros(0))
    return bm.confirmation_cones(np.array([x[4] for x in sel]), np.array([x[1] for x in sel], float),
                                 np.array([x[5] for x in sel]), np.array([x[2] for x in sel]))


def conf_looks_of(conf_looks, t_a: float, t_b: float) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """The confirmation looks transmitted in (t_a, t_b] (paused: within 0.05 s before t_b): directions, ranges km,
    bands."""
    lo = float(t_a) if t_b > t_a else float(t_b) - 0.05
    sel = [x for x in conf_looks if lo < x[0] <= float(t_b)]
    if not sel:
        return np.zeros((0, 3)), np.zeros(0), []
    return (np.array([x[1] for x in sel], float), np.array([x[2] for x in sel], float), [x[3] for x in sel])


KU_PLOT = -3                          # a Plot's job for a Ku track update (user, 13 December 2026)


@dataclass(frozen=True)
class Plot:
    """A detection as the radar layer draws it: instant, face, band, measured range and range rate, direction and
    position in the ship frame (km). false_alarm: for the counters of M7 only, never for the drawing (the radar
    cannot tell them apart, M6)."""
    t_s: float
    face: int
    band: str
    range_km: float
    range_rate_mps: float
    dir_ship: Tuple[float, float, float]
    pos_ship_km: Tuple[float, float, float]
    false_alarm: bool
    job: int = -1                     # gap E: its confirmation (radar/loop/confirm.py; -2: a confirmed plot seen again)
    snr_db: float = float("nan")      # the detection's SNR (true echo) or excess of the statistic (false alarm)
    track: int = -1                   # a Ku plot: the track it updated (job KU_PLOT)


class RadarPlayer:
    """The fast engine played up to an asked instant; engine_factory(): a FastEngine at t = 0 (its scheduler not
    advanced yet)."""

    _dl_up = True                                        # (DATALINK UP) the ship transmits its tracks
    _dl_down = True                                      # (DATALINK DWN) the ship receives the friendly objects' messages
    _rv_src = None                                       # (RV-3) the world's radar -> RV feed source (sim/rv_link.py)

    def __init__(self, engine_factory: Callable[[], object], t0_s: float = 0.0, step_s: float = PLAY_STEP_S,
                 persist_s: float = PERSIST_S, wall: Callable[[], float] = time.perf_counter):
        self._factory = engine_factory
        self.step_s = float(step_s)
        self.persist_s = float(persist_s)
        self._wall = wall
        self._lock = threading.RLock()
        self.restart(t0_s)

    # ------------------------------------------------------------------------------------------------- state
    @property
    def t(self) -> float:
        with self._lock:
            return float(self._eng.t)

    def restart(self, t0_s: float) -> None:
        """M8: a new engine at t0_s with an empty state (no detection kept, no track): its scheduler brought to t0_s,
        the looks before t0_s never judged."""
        with self._lock:
            eng = self._factory()
            t0 = max(0.0, float(t0_s))
            from .operator import OperatorLog
            if getattr(self, "operator", None) is None:
                self.operator = OperatorLog()            # (MANUAL-ID: the play's operator actions)
            else:
                self.operator.truncate(t0)               # (a seek: the actions of later instants dropped)
            if t0 > 0.0:
                eng.start_at(t0)                        # (the tasks started before t0 dropped: no look judged)
            self._eng = eng
            self._bound_engine(eng)
            self._trk_due = None                             # (RT-PERF P1: a step's tracks not built yet: its t1)
            eng.cm.tm.link_up = self._dl_up                  # (DATALINK UP kept over a restart)
            self._gen = getattr(self, "_gen", 0) + 1         # (a tick under way stops at its next step)
            self._plots: Deque[Plot] = deque()
            self._counts: Deque[Tuple[float, np.ndarray]] = deque()   # (t1 of a step, [looks, dets, fa] x 4 faces)
            self._recent: Deque[tuple] = deque()   # (t1, face, band, pointing, direction as transmitted) of the
            #                                        looks of a step
            self._looks: Deque[tuple] = deque()   # M20: (last end, start, end, pointing, rank in the dwell, (u, v) as
            #                                       transmitted or None) of a step's looks
            self._shapes = None                                         # M20: radar.loop.beams.BeamShapes, at first use
            # gap E: the status of each confirmation (confirmed / rejected), the confirmation looks (t, direction,
            # range km), the latencies (t, face, latency, required)
            self._status: Dict[int, str] = {}
            self._conf_looks: Deque[tuple] = deque()
            self._lat: Deque[tuple] = deque()
            # gap F: the live tracks at the last step (ship frame), the track events (t, event) of the window
            self._tracks: List[dict] = []
            self._trk_ev: Deque[Tuple[float, str]] = deque()
            from .datalink import LinkPicture, UplinkPicture   # (data link: the tracks the friendly objects receive; uplink)
            self._link = LinkPicture()
            self._uplink = UplinkPicture()
            if getattr(self, "_ul_src", None) is not None:
                self._ul_src.reset(t0 - 1e-6)
            if getattr(self, "_rv_src", None) is not None:   # (RV-3: the play restarts, the feed held is stale)
                self._rv_src.reset(t0)                   # (audit 5 C1: it covers the new start instant)
            # the revisit played (user, 12 December 2026): per scan position its last search look, the intervals
            # (t, sector index array, interval array) of each step, the plan's sector ids
            self._rev: Deque[tuple] = deque()
            self._rev_new_plan()
            from .live_load import LiveLoad          # RADAR STATUS: the load measured on what is played (user 13 Dec)
            self._load = LiveLoad(RATE_WINDOW_S)
            self.t_start = t0
            if getattr(self, "_out", None) is not None:
                self.start_export()                     # (the export of the new run from its start)
            pl = getattr(self, "planner", None)
            if pl is not None:                          # (RT-6: the live plan of the new instant adopted at once)
                pl.reset()
                pl.check(self._eng, float(self._eng.t), apply=self._hot_apply)

    @staticmethod
    def _bound_engine(eng) -> None:
        """RT-PERF P1 and the endless play (17 December 2026): the engine's steps carry no tracks (the last step of a
        tick builds them, _flush_tracks); its scheduler records no recharge pause, forgets the executed injected tasks'
        labels and drops the slots no query reaches any more (radar/loop/fastsched.py). Nothing the radar decides
        changes (the same looks, echoes, detections, tracks)."""
        if hasattr(eng, "step_tracks"):
            eng.step_tracks = False
        s = getattr(eng, "sched", None)
        if s is not None and hasattr(s, "bounded"):
            s.record_pauses = False
            s.bounded = True

    def _flush_tracks(self) -> None:
        """RT-PERF P1 (17 December 2026): the live tracks of the last step taken (TrackManager.snapshot at its end,
        built here and not at every step: the same rows -- nothing touched the tracker since that step), kept and
        exported. Called before anything else changes the engine after a step (a check of the planner, a hot update,
        the end of a tick); the lock held."""
        t1 = getattr(self, "_trk_due", None)
        if t1 is None:
            return
        self._trk_due = None
        self._tracks = list(self._eng.cm.tm.snapshot(t1))
        out = getattr(self, "_out", None)
        if out is not None:
            out["tracks"] = self._tracks

    def judged_horizon(self) -> float:
        """RTT-5a (V7): the last instant of the truth the engine has judged: its scheduler is final up to the cycle
        k_c (k_c x q), the echoes of those looks read the truth up to lookahead_s later. A live event of the truth
        takes effect at the first sim.step_s boundary at or after this (truth/live_events.effective_t)."""
        with self._lock:
            eng = self._eng
            k, q = getattr(eng, "k_c", None), getattr(eng, "q", None)
            base = float(k) * float(q) if k is not None and q else float(eng.t)
            return max(float(eng.t), base) + float(getattr(eng, "lookahead_s", 0.0))

    def classify(self, tid: int, identity: Optional[str]) -> bool:
        """MANUAL-ID (user, 14 December 2026): the operator's classification of track tid (one of
        cms.MANUAL_IDENTITIES; None / "": removed) applied at the engine's instant and recorded with it; the tracks
        shown (and exported) refreshed at once. False when the engine has no such track (nothing recorded)."""
        return self._operate(tid, identity, "identity")

    def characterise(self, tid: int, cls: Optional[str]) -> bool:
        """MANUAL-CHAR (user, 14 December 2026): the operator's characterisation of track tid (one of
        cms.manual_classes(); None / "": removed) applied at the engine's instant and recorded with it, as classify."""
        return self._operate(tid, cls, "class")

    def active_tracking(self, tid: int, value: Optional[str]) -> bool:
        """(User, 15 December 2026) Force ("force") or Prohibit ("prohibit") the active tracking of track tid (None /
        "": removed), applied at the engine's instant and recorded with it, as classify."""
        return self._operate(tid, value, "at")

    def _operate(self, tid: int, value: Optional[str], kind: str) -> bool:
        """An operator action (radar/loop/operator.py KINDS) applied at the engine's instant and recorded with it; the
        tracks shown (and exported) refreshed at once. False when the engine has no such track (nothing recorded)."""
        from .operator import apply
        with self._lock:
            eng = self._eng
            if not apply(eng, tid, value, kind):
                return False
            self.operator.record(float(eng.t), int(tid), value, kind)
            self._trk_due = None                         # (the step's tracks superseded by these)
            self._tracks = list(eng.cm.tm.snapshot(float(eng.t)))
            if getattr(self, "_out", None) is not None:
                self._out["tracks"] = self._tracks
            return True

    def plan_result(self) -> Optional[dict]:
        """The result of the plan played now (the start plan or the last swapped in): its achieved figures shown
        on the volumes (user, 12 December 2026)."""
        with self._lock:
            return (getattr(self._eng.inputs, "plan", None) or {}).get("result")

    def swap_plan(self, plan: dict, seed: int) -> float:
        """Rule-based planner P6: the engine swapped for one on plan at the instant reached (radar/loop/replan.swap_engine);
        the detections and counters kept, the looks of the old plan (beams, recent pointings) dropped: their
        pointings are the old plan's. The instant of the swap."""
        from .replan import swap_engine
        with self._lock:
            self._flush_tracks()
            t = float(self._eng.t)
            self._eng = swap_engine(self._eng, plan, t, seed)
            self._bound_engine(self._eng)
            self._looks.clear()
            self._recent.clear()
            self._shapes = None
            self.plan_t_s = float(plan["t_s"])
            self._rev_new_plan()                    # (the positions are the new plan's: measured again from here)
            return t

    def hot_update(self, plan: dict, mission_resolved: Optional[dict] = None, rows_of=None,
                   handover: Optional[bool] = None, prepared: Optional[dict] = None) -> dict:
        """RT-5 (Realtime_pointing_model.md section 11, 13 December 2026): the engine takes plan IN PLACE
        (FastEngine.hot_update), no restart: the looks shown (beams, recent pointings) kept -- the pointings are
        appended, their indices stay valid --, the revisit's memory of positions measured again from here. The
        engine's report."""
        with self._lock:
            self._flush_tracks()
            rep = self._eng.hot_update(plan, mission_resolved, rows_of, handover, prepared)
            self._shapes = None
            p_t = plan.get("t_s")                     # (a plan of no instant, "t_s": None: the engine's present)
            self.plan_t_s = float(self._eng.t if p_t is None else p_t)
            self._rev_new_plan()
            return rep

    def set_planner(self, planner) -> None:
        """RT-6 (Realtime_pointing_model.md section 12, 13 December 2026): the real-time model's planner
        (radar/loop/replan.RealTimePlans): from now on the engine is advanced exactly to each of its check instants and
        checked there (its updates at the same instants of scenario time as headless), each played step given to its
        meter; the live plan of the present instant adopted at once."""
        with self._lock:
            self.planner = planner
            if planner is not None:
                planner.check(self._eng, float(self._eng.t), apply=self._hot_apply)

    def _hot_apply(self, plan: dict, mission_resolved=None, rows_of=None, handover=None, prepared=None) -> dict:
        return self.hot_update(plan, mission_resolved, rows_of, handover, prepared)

    def _rev_new_plan(self) -> None:
        """The revisit's memory of positions for the plan played now (its sector ids kept with the intervals)."""
        sch_ = getattr(self._eng, "sched", None)
        if sch_ is not None and hasattr(sch_, "revisit_keys"):
            # (a key per place of the scan: the lattice shifts of one scan share it; per pointing the scan came
            # back to every N_SHIFTS scans, three times the revisit)
            self._rev_key, self._rev_sec = sch_.revisit_keys()
        else:
            self._rev_key, self._rev_sec = np.zeros(0, np.int64), np.zeros(0, np.int64)
        self._rev_last = np.full(len(self._rev_sec), np.nan)
        self._rev_sids = list(getattr(sch_, "sector_ids", []) or [])

    # ------------------------------------------------------------------------------------------------- advance
    def advance_to(self, t_target: float, budget_s: Optional[float] = None) -> float:
        """Played steps up to t_target, stopped early when budget_s of wall time is spent (the clock then slows
        down); the instant reached (kept by the operator log as the last instant played, DW-5d F8a)."""
        t = self._advance_to(t_target, budget_s)
        op = getattr(self, "operator", None)
        if op is not None:
            op.played(t)
        return t

    def _advance_to(self, t_target: float, budget_s: Optional[float] = None) -> float:
        # the lock taken step by step, not for the whole budget (display speed, user 12 December 2026): the display's
        # reads (plots, beams, counters) waited up to a whole tick, 350 ms at x100; a step is whole under the lock,
        # a plan swapped between two steps is followed (self._eng read again), a restart ends the tick
        start = self._wall()
        gen = self._gen
        while True:
            pl = getattr(self, "planner", None)
            if pl is not None and hasattr(pl, "ready"):      # (RT-6b: an update due and not computed: waited for
                left = None if budget_s is None else max(0.0, budget_s - (self._wall() - start))   # outside the
                if not pl.ready(float(self._eng.t), left):   # lock; the play holds at its adoption instant)
                    break
            with self._lock:
                if self._gen != gen:
                    return float(self._eng.t)
                eng = self._eng
                pl = getattr(self, "planner", None)
                dt = min(self.step_s, float(t_target) - eng.t)
                if pl is not None:                      # (RT-6: checked exactly at its instants)
                    t_c = pl.next_check(eng.t)
                    if t_c <= eng.t + 1e-9:
                        if hasattr(pl, "ready") and not pl.ready(float(eng.t), 0.0):
                            continue                     # (an update just asked and already due: waited for above)
                        self._flush_tracks()             # (P1: the last step's tracks before the check)
                        pl.check(eng, float(t_c), apply=self._hot_apply)
                        if self._gen != gen:
                            return float(self._eng.t)
                        eng = self._eng
                        t_c = pl.next_check(eng.t)
                        if t_c <= eng.t + 1e-9:
                            continue                     # (RT-6b: an update to adopt at this same instant)
                    dt = min(dt, t_c - eng.t)
                if eng.t >= float(t_target) - 1e-12:
                    break
                if self._rv_src is not None:            # (RV-3: the engaged tracks pushed before the step's
                    eng.cm.tm.set_rv_engaged(self._rv_src.engaged(float(eng.t)))   # possible emissions)
                st = eng.advance(dt)
                self._take(st)
                if budget_s is not None and self._wall() - start >= budget_s:
                    break
            time.sleep(0)                               # (a display waiting for the lock takes it here)
        with self._lock:
            if self._gen == gen:
                self._flush_tracks()                     # (P1: the tracks of the tick's last step)
            self._prune(self._eng.t)
            return float(self._eng.t)

    # ------------------------------------------------------------------------------------------------- export
    def start_export(self) -> None:
        """From now on, what the steps add (plots, confirmation looks, confirmation states) also kept for
        drain_export: the engine process sends it to the display (ui/common/radar_process.py)."""
        with self._lock:
            self._out = {"plots": [], "conf": [], "status": {}, "tracks": None}

    def drain_export(self) -> dict:
        """What the steps added since the last drain (start_export first); "tracks": the live tracks when they
        changed (gap F), else None."""
        with self._lock:
            out, self._out = self._out, {"plots": [], "conf": [], "status": {}, "tracks": None}
            return out

    def beams_started(self, t_a: float, t_b: float, n_max: int = BEAM_MAX, params: bool = False):
        """The search looks starting in (t_a, t_b] as beams (the latest n_max; 0: all), with their start and end:
        (base, directions, range km, face, t0, t1) in the format of beams_between; each look once over a play
        cut into consecutive spans (the engine process sends them, the display selects its frame's). params
        (RT-PERF P3, 17 December 2026): each beam as its few numbers instead, (face, du, dv, outline kind,
        sub-aperture rank, (u, v) (n, 2), range km, t0, t1) (radar.loop.beams.polygons expands them: the same
        polygons), the range stopped at a surface as here."""
        from . import beams as bm
        with self._lock:
            if self._shapes is None:
                self._shapes = bm.BeamShapes(self._eng)
            ta, tb = float(t_a), float(t_b)
            ps, qs, t0s, t1s, uvs = [], [], [], [], []
            for t_last, t0, t1, p, q, uv in self._looks:
                if t_last <= ta:
                    continue
                sel = (t0 > ta) & (t0 <= tb)
                if sel.any():
                    ps.append(p[sel])
                    qs.append(q[sel])
                    t0s.append(t0[sel])
                    t1s.append(t1[sel])
                    uvs.append(uv[sel] if uv is not None else self._eng.sched.p_uv[p[sel]])
            if not ps:
                z = np.zeros(0)
                if params:
                    zi = np.zeros(0, np.int64)
                    return zi, z, z, zi, zi, np.zeros((0, 2)), z, z, z
                return (*self._shapes.shapes(np.zeros(0, np.int64), np.zeros(0, np.int64)), z, z)
            p, q, t0, t1, uv = (np.concatenate(ps), np.concatenate(qs), np.concatenate(t0s), np.concatenate(t1s),
                                np.concatenate(uvs))
            if n_max and len(p) > n_max:
                keep = np.argsort(t0, kind="stable")[-int(n_max):]
                p, q, uv, t0, t1 = p[keep], q[keep], uv[keep], t0[keep], t1[keep]
            face, du, dv, kind, sub, uv, rng = self._shapes.params(p, q, uv)
            gr = getattr(self._eng, "ground", None)
            d = None
            if not params or (gr is not None and gr.active and len(rng)):
                base, d = bm.polygons(face, du, dv, kind, sub, uv)
            if gr is not None and gr.active and len(rng):    # (drawn to the surface the look stops at, radar/loop/ground.py)
                axis = d.mean(axis=1)
                axis /= np.maximum(np.linalg.norm(axis, axis=1), 1e-12)[:, None]
                guard = self._eng.p_guard[p] if hasattr(self._eng, "p_guard") else 0.0
                rng = np.minimum(rng, gr.ranges(t0, axis, guard))
            if params:
                return face, du, dv, kind, sub, uv, rng, t0, t1
            return base, d, rng, face, t0, t1

    def _take(self, st) -> None:
        c = np.zeros((7, 4))           # looks, detections, false alarms, lost, confirmed, rejected, conf. eclipsed
        c[6] = np.asarray(getattr(st, "conf_eclipsed", np.zeros(4)), float)[:4]
        c[3] = np.asarray(getattr(st, "lost", np.zeros(4)), float)[:4]       # gap A: lost by rotation
        out = getattr(self, "_out", None)
        for r in getattr(st, "confirm", ()):          # gap E
            self._status[int(r["job"])] = r["status"]
            if out is not None:
                out["status"][int(r["job"])] = r["status"]
            c[4 if r["status"] == "confirmed" else 5, int(r["face"])] += 1
            self._lat.append((float(r["t_end_s"]), int(r["face"]), float(r["latency_s"]), float(r["required_s"])))
        if len(self._status) > 200000:
            self._status = dict(list(self._status.items())[-100000:])
        for h in getattr(st, "track_hits", ()):        # the Ku updates as Ku plots (user, 13 December 2026)
            u = np.asarray(h["dir_ship"], float)
            self._plots.append(Plot(float(h["t_s"]), int(h["face"]), "Ku", float(h["range_km"]),
                                    float(h["range_rate_mps"]), tuple(float(x) for x in u),
                                    tuple(float(x) for x in u * float(h["range_km"])), False, KU_PLOT,
                                    float(h["snr_db"]), int(h["track"])))
            if out is not None:
                out["plots"].append(self._plots[-1])
        trs = getattr(st, "tracks", None)                 # gap F: the live tracks, the track events
        if trs is not None:
            self._tracks = list(trs)
            self._trk_due = None
            if out is not None:
                out["tracks"] = self._tracks
        elif not getattr(self._eng, "step_tracks", True):  # (RT-PERF P1: built by _flush_tracks, if this step is
            self._trk_due = float(st.t1_s)                 #  the last before anything else changes the engine)
        for e in getattr(st, "track_events", ()):
            self._trk_ev.append((float(e["t_s"]), str(e["event"])))
        self._link.push(getattr(st, "datalink", ()))     # (data link D2)
        if getattr(self, "_rv_src", None) is not None:   # (RV-3: the radar -> RV feed, consumed by the truth ahead)
            self._rv_src.push(getattr(st, "rv_link", ()))
            self._rv_src.publish(float(st.t1_s))         # (audit 5 C1: the feed covers this instant, the truth
                                                         #  computes up to it + LEAD_S at most while it gates)
        if getattr(self, "_ul_src", None) is not None:   # (uplink U2: the friendly objects' own positions)
            ul = self._ul_src.messages_to(float(st.t1_s))
            if self._dl_down:                        # (DATALINK DWN off: sent, never received)
                self._uplink.push(ul)
                tm = getattr(getattr(self._eng, "cm", None), "tm", None)
                if tm is not None:                   # (UL-CORR: the tracker correlates them with its tracks)
                    tm.push_uplink(ul)
        vol = getattr(getattr(self._eng, "outcome", None), "volume", {})
        info = getattr(getattr(self._eng, "cm", None), "look_info", {})
        for lk in getattr(st, "conf_looks", ()):
            sid = str(lk.waveform).rpartition(":")[0]
            r_km, dur = info.pop(int(lk.look_id), (float(vol.get(sid, (1000.0,))[0]), 0.0))
            # (t, direction, range of the plot confirmed, band, face, -3 dB width, duration)
            self._conf_looks.append((float(lk.t_s), lk.dir_ship, float(r_km), lk.band, int(lk.face),
                                     float(lk.hpbw_deg), float(dur)))
            if out is not None:
                out["conf"].append(self._conf_looks[-1])
        if st.n_looks:
            faces = np.asarray(st.ev["face"])[st.lk_e]
            c[0] = np.bincount(faces, minlength=4)[:4]
            dirs = np.asarray(st.dirs, float)                                # (gap A: as transmitted)
            self._recent.append((float(st.t1_s), faces.astype(np.int64), np.asarray(st.ev["band"])[st.lk_e].astype(
                np.int64), np.asarray(st.lk_p, np.int64), dirs))
            ts = np.asarray(st.ev["t_s"], float)[st.lk_e]
            te = ts + np.asarray(st.ev["duration_s"], float)[st.lk_e]
            lk_p = np.asarray(st.lk_p, np.int64)
            from .pointing import uv_on_face
            uv = uv_on_face(dirs, faces) if st.lk_dir is not None else None
            self._looks.append((float(te.max()), ts, te, lk_p, lk_p - np.asarray(st.ev["p0"], np.int64)[st.lk_e],
                                uv))
            self._take_revisits(float(st.t1_s), lk_p, ts)
        if st.detections:
            lid = np.asarray(st.lk_id, np.int64)      # (RT-PERF P9: the look ids increase within a step: searched)
            asc = len(lid) < 2 or bool((lid[1:] > lid[:-1]).all())
            where = None if asc else {int(x): j for j, x in enumerate(lid.tolist())}
            for d in st.detections:
                fa = d.echo_index < 0
                c[2 if fa else 1, int(d.face)] += 1
                lk = st.look_object(int(np.searchsorted(lid, int(d.look_id))) if where is None else where[int(d.look_id)])
                dm = getattr(d, "dir_meas", None)          # (user 13 Dec 2026: the measured direction, never Truth's)
                u = np.asarray(dm, float) if dm is not None else detection_dir(lk.dir_ship, d.face, d.off_u_deg,
                                                                                 d.off_v_deg)
                self._plots.append(Plot(float(d.t_s), int(d.face), d.band, float(d.range_km),
                                        float(d.range_rate_mps), tuple(float(x) for x in u),
                                        tuple(float(x) for x in u * d.range_km), bool(fa), int(getattr(d, "job", -1)),
                                        float(d.snr_db)))
                if out is not None:
                    out["plots"].append(self._plots[-1])
        self._counts.append((float(st.t1_s), c))
        ev = getattr(st, "sched_ev", None)              # (the tasks the scheduler executed: searches, confirmations,
        if ev is None:                                    # Ku updates; st.ev holds the judged search looks only)
            ev = getattr(st, "ev", None)
        if ev is not None:
            try:
                self._load.take(self._eng, float(st.t1_s), ev)
            except Exception as exc:  # noqa: BLE001 -- (a measure never stops the play; said once per run in the log)
                if not getattr(self, "_load_said", False):
                    self._load_said = True
                    logging.getLogger(__name__).warning("RADAR STATUS load not measured: %s: %s",
                                                        type(exc).__name__, exc)
        pl = getattr(self, "planner", None)
        if pl is not None:                              # (RT-6: the margin reuse's meter)
            pl.take(self._eng, st)
        sch_ = getattr(self._eng, "sched", None)
        if ev and getattr(sch_, "bounded", False) and "job" in ev:   # (endless play: the executed injected tasks'
            jobs = np.asarray(ev["job"], np.int64)                    #  labels read by the meters above: forgotten)
            if len(jobs):
                sch_.forget_jobs(jobs[jobs >= 0].tolist())

    def _take_revisits(self, t1: float, lk_p: np.ndarray, ts: np.ndarray) -> None:
        """The intervals between two search looks on the same scan position within this step's looks."""
        last, key = self._rev_last, self._rev_key
        ok = (lk_p >= 0) & (lk_p < len(key))
        if not ok.any():
            return
        p, t = key[lk_p[ok]], ts[ok]
        k_ok = p >= 0
        p, t = p[k_ok], t[k_ok]
        if not len(p):
            return
        o = np.lexsort((t, p))
        p, t = p[o], t[o]
        same = np.zeros(len(p), bool)
        same[1:] = p[1:] == p[:-1]
        prev = last[p].copy()
        prev[same] = t[np.flatnonzero(same) - 1]
        end = np.ones(len(p), bool)
        end[:-1] = ~same[1:]
        last[p[end]] = t[end]
        dt = t - prev
        m = np.isfinite(dt) & (dt > 0.0)
        if m.any():
            sec = self._rev_sec[p[m]]
            self._rev.append((t1, [self._rev_sids[i] if 0 <= i < len(self._rev_sids) else "?" for i in sec.tolist()],
                              dt[m]))

    def played_rr(self) -> Dict[str, Tuple[float, float, int]]:
        """Per volume id (median, percentile PLAYED_RR_PCT, number) of the intervals between two search looks on the same scan
        position over the last PLAYED_RR_WINDOW_S of scenario time (user, 12 December 2026)."""
        with self._lock:
            by: Dict[str, List[np.ndarray]] = {}
            for _t, sids, dt in self._rev:
                for s in set(sids):
                    by.setdefault(s, []).append(dt[np.asarray(sids) == s])
        out = {}
        for s, parts in by.items():
            a = np.concatenate(parts)
            out[s] = (float(np.median(a)), float(np.percentile(a, PLAYED_RR_PCT)), int(len(a)))
        return out

    def _prune(self, t_now: float) -> None:
        while self._rev and self._rev[0][0] <= t_now - PLAYED_RR_WINDOW_S:
            self._rev.popleft()
        while self._plots and self._plots[0].t_s < t_now - self.persist_s:
            self._plots.popleft()
        while self._counts and self._counts[0][0] <= t_now - RATE_WINDOW_S + 1e-9:   # (float drift of the steps' t1)
            self._counts.popleft()
        while self._recent and self._recent[0][0] <= t_now - RATE_WINDOW_S:
            self._recent.popleft()
        while self._looks and self._looks[0][0] < t_now - BEAM_KEEP_S:
            self._looks.popleft()
        while self._conf_looks and self._conf_looks[0][0] < t_now - BEAM_KEEP_S:
            self._conf_looks.popleft()
        while self._trk_ev and self._trk_ev[0][0] < t_now - TRACK_WINDOW_S:
            self._trk_ev.popleft()
        while self._lat and self._lat[0][0] <= t_now - RATE_WINDOW_S:
            self._lat.popleft()

    # ------------------------------------------------------------------------------------------------- reading
    def plots_at(self, t_now: float) -> List[Tuple[Plot, float]]:
        """The detections to draw at t_now, each with its opacity: 1 at its instant, falling linearly to 0 after
        persist_s (M6, M12); none after t_now (the clock may lag the engine by a step)."""
        with self._lock:
            return plots_shown(self._plots, self._status, t_now, self.persist_s)

    def plot_status(self, p: Plot) -> str:
        """Gap E: "confirmed", "rejected" or "pending" (what the radar knows of the plot)."""
        if p.job == -2:
            return "confirmed"
        if p.job == KU_PLOT:
            return f"update of T{p.track}"
        return str(self._status.get(p.job, "pending"))

    def confirmed(self, p: Plot) -> bool:
        """Gap E: the plot's confirmation succeeded (or it is a confirmed plot seen again)."""
        return p.job in (-2, KU_PLOT) or self._status.get(p.job) == "confirmed"

    def conf_beams_between(self, t_a: float, t_b: float):
        """The confirmation looks transmitting in (t_a, t_b] (their real duration; t_a == t_b: at t_b) as beams up to
        the plot they confirm (radar.loop.beams.confirmation_cones: the format of beams_between)."""
        with self._lock:
            sel = conf_selected(self._conf_looks, t_a, t_b)
        return conf_cones(sel)

    def conf_looks_between(self, t_a: float, t_b: float) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Gap E: the confirmation looks transmitted in (t_a, t_b] (paused: within BEAM_KEEP_S before t_b): their
        directions (n, 3) in the ship frame, their volume's range km (n,), band."""
        with self._lock:
            return conf_looks_of(self._conf_looks, t_a, t_b)

    def thermal(self) -> Dict[int, Tuple[float, int, bool]]:
        """V6.56.1: per face (loop buffer filled 0..1+, shedding level 0 / 1 P5 / 2 P4, alert) at the scheduler's
        last grid instant; {} without a scheduler."""
        with self._lock:
            th = getattr(getattr(self._eng, "sched", None), "thermal", None)
            return th.status() if th is not None else {}

    def latency(self) -> Dict[int, Tuple[float, float]]:
        """Gap E: per face, the 95 % confirmation latency over the last RATE_WINDOW_S and the required one (the
        shortest of its volumes')."""
        with self._lock:
            out = {}
            for f in range(4):
                v = [x[2] for x in self._lat if x[1] == f]
                if v:
                    out[f] = (float(np.quantile(v, 0.95)), min(x[3] for x in self._lat if x[1] == f))
            return out

    def rates(self) -> Dict[int, Dict[str, float]]:
        """M7: per face the looks, detections and false alarms per second over the last RATE_WINDOW_S of scenario
        time played (or since the start, when shorter)."""
        with self._lock:
            t = float(self._eng.t)
            span = min(RATE_WINDOW_S, t - self.t_start)
            tot = sum((c for _t, c in self._counts), np.zeros((7, 4)))
            k = 1.0 / span if span > 1e-9 else 0.0
            return {f: {"looks_per_s": float(tot[0, f] * k), "detections_per_s": float(tot[1, f] * k),
                        "false_alarms_per_s": float(tot[2, f] * k), "lost_per_s": float(tot[3, f] * k),
                        "confirmed_per_s": float(tot[4, f] * k), "rejected_per_s": float(tot[5, f] * k),
                        "conf_eclipsed_per_s": float(tot[6, f] * k)}
                    for f in range(4)}


    def live_load(self) -> Dict[int, Dict[str, float]]:
        """RADAR STATUS (user, 13 December 2026): per face the transmit time per band, the processing, memory and
        transport loads measured on the tasks executed over the last RATE_WINDOW_S (radar/loop/live_load.py)."""
        with self._lock:
            return self._load.status(float(self._eng.t), self.t_start)

    def tracks(self) -> List[dict]:
        """Gap F: the live tracks at the last step (radar.loop.track.TrackManager.snapshot rows, ship frame)."""
        with self._lock:
            return list(self._tracks)

    def datalink(self, t: Optional[float] = None) -> Tuple[int, Optional[float]]:
        """(Data link) (tracks a friendly object holds, sent instant of the last message received) at t (default: the
        engine's instant)."""
        with self._lock:
            return self._link.summary(float(self._eng.t) if t is None else float(t))

    def set_datalink(self, up: bool, down: bool) -> None:
        """(DATALINK UP / DWN, user 16 December 2026) up: the ship transmits its tracks to the friendly objects (off: no
        message; on again: every live track sent, the receivers starting from nothing). down: the ship receives the
        friendly objects' messages (off: none kept, the associations of the tracks end at the next CMS cycle). Kept
        over restarts and plan swaps."""
        with self._lock:
            up, down = bool(up), bool(down)
            tm = self._eng.cm.tm
            if up and not self._dl_up:
                self._link.reset()                   # (what the receivers held is stale: they start again)
            self._dl_up, self._dl_down = up, down
            tm.set_link_up(up, float(self._eng.t))
            if not down:
                self._uplink.reset()
                tm.ul.reset()

    def set_uplink(self, source) -> None:
        """(Uplink) The world's source of the friendly objects' messages (sim/datalink.UplinkSource: messages_to(t),
        reset(t0)); None: no uplink. The play's instant is not touched."""
        with self._lock:
            self._ul_src = source
            if source is not None:
                source.reset(float(self._eng.t) - 1e-6)

    def set_rv_source(self, source) -> None:
        """(RV-3) The world's radar -> RV guidance feed (sim/rv_link.RvSource: the engaged tracks at t, the picture
        the truth consumes ahead, reset at a restart or a seek); None: no feed. The play's instant is not
        touched."""
        with self._lock:
            self._rv_src = source
            if source is not None:
                source.reset(float(self._eng.t))   # (audit 2 L3: the feed covers the engine's instant, not 0)

    def prime_rv_feed(self, tids) -> None:
        """(RV-3) Push the buffered states of tracks about to be engaged by a live launch injected into the
        truth's look-ahead before the next engine step."""
        with self._lock:
            if self._rv_src is not None:
                for tid in tids:
                    self._rv_src.push(self._eng.cm.tm.rv_history(int(tid)))

    def uplink(self, t: Optional[float] = None) -> Tuple[int, Optional[float]]:
        """(Uplink) (friendly objects held, sent instant of the last message received) at t (default: the engine's)."""
        with self._lock:
            return self._uplink.summary(float(self._eng.t) if t is None else float(t))

    def uplink_picture(self, t: Optional[float] = None) -> Dict[int, dict]:
        """(Uplink) The latest state of each friendly object received by t (link number -> message)."""
        with self._lock:
            return self._uplink.at(float(self._eng.t) if t is None else float(t))

    def track_stats(self) -> Dict[str, float]:
        """Gap F: the tracks held (TWS / Ku), the openings and losses per minute over the last RATE_WINDOW_S."""
        with self._lock:
            return track_stats_of(self._tracks, self._trk_ev, float(self._eng.t) - self.t_start)

    def beams_between(self, t_a: float, t_b: float, n_max: int = BEAM_MAX):
        """M20: the search beams to draw in a frame covering (t_a, t_b] of scenario time: every look whose real
        transmission [t, t + dwell] meets it (a look shorter than a frame is thus drawn in one frame), or, when
        t_a == t_b (paused), the looks transmitting at t_b; at most n_max of the latest (0: all). (base (n, sides,
        3) metres from the aperture station in the ship frame, unit directions (n, sides, 3), range km (n,), face
        (n,)): radar.loop.beams.BeamShapes.shapes."""
        from . import beams as bm
        with self._lock:
            if self._shapes is None:
                self._shapes = bm.BeamShapes(self._eng)
            t_a, t_b = float(t_a), float(t_b)
            ps, qs, ts, uvs = [], [], [], []
            for t_last, t0, t1, p, q, uv in self._looks:
                if t_last < t_a:
                    continue
                sel = (t0 <= t_b) & ((t1 > t_a) if t_b > t_a else (t1 >= t_a))
                if sel.any():
                    ps.append(p[sel])
                    qs.append(q[sel])
                    ts.append(t0[sel])
                    uvs.append(uv[sel] if uv is not None else self._eng.sched.p_uv[p[sel]])
            if not ps:
                return self._shapes.shapes(np.zeros(0, np.int64), np.zeros(0, np.int64))
            p, q, t0, uv = np.concatenate(ps), np.concatenate(qs), np.concatenate(ts), np.concatenate(uvs)
            if n_max and len(p) > n_max:
                keep = np.argsort(t0, kind="stable")[-int(n_max):]
                p, q, uv, t0 = p[keep], q[keep], uv[keep], t0[keep]
            base, d, rng, face = self._shapes.shapes(p, q, uv)
            gr = getattr(self._eng, "ground", None)
            if gr is not None and gr.active and len(rng):    # (drawn to the surface the look stops at, radar/loop/ground.py)
                axis = d.mean(axis=1)
                axis /= np.maximum(np.linalg.norm(axis, axis=1), 1e-12)[:, None]
                guard = self._eng.p_guard[p] if hasattr(self._eng, "p_guard") else 0.0
                rng = np.minimum(rng, gr.ranges(t0, axis, guard))
            return base, d, rng, face

    def recent_looks(self, n_max: int = RECENT_LOOKS_MAX) -> Dict[int, List[Tuple[tuple, str, float]]]:
        """M18: per face, up to n_max distinct pointings looked at over the last RATE_WINDOW_S of scenario time
        (spread evenly over them): (direction in the ship frame, band, frequency GHz). The radar's own knowledge."""
        with self._lock:
            s = self._eng.sched
            out: Dict[int, List[Tuple[tuple, str, float]]] = {}
            if not self._recent:
                return out
            faces = np.concatenate([f for _t, f, _b, _p, _d in self._recent])
            bands = np.concatenate([b for _t, _f, b, _p, _d in self._recent])
            pts = np.concatenate([p for _t, _f, _b, p, _d in self._recent])
            dirs = np.concatenate([d for _t, _f, _b, _p, d in self._recent])    # (gap A: as transmitted)
            for face in range(4):
                sel = np.flatnonzero(faces == face)
                ps, first = np.unique(pts[sel], return_index=True)
                rows = sel[first]
                if len(ps) > n_max:
                    k = np.linspace(0, len(ps) - 1, n_max).round().astype(int)
                    ps, rows = ps[k], rows[k]
                out[face] = [(tuple(float(x) for x in dirs[r]), BANDS[int(bands[r])], float(s.p_freq[int(p)]))
                             for p, r in zip(ps, rows)]
            return out


class PlayClock:
    """The radar layer's clock (M4, T4): tick() asks the engine speed x the wall time since the last tick and keeps
    the instant the engine reached; x achieved over the last PACE_WINDOW_S of wall time."""

    def __init__(self, player: RadarPlayer, speed: float = 1.0, t_end_s: Optional[float] = None,
                 wall: Callable[[], float] = time.perf_counter, budget_s: Optional[float] = None):
        self.player = player
        self.t_end_s = t_end_s
        self._wall = wall
        self.budget_s = budget_s
        self.limit: Optional[Callable[[float], float]] = None   # RTT-3: target -> the instant the truth allows
        self.t = player.t
        self.playing = False
        self._last = 0.0
        self._pace: Deque[Tuple[float, float]] = deque()      # (wall dt, scenario dt) of the last ticks
        self.speed = SPEEDS[0]
        self.set_speed(speed)

    def set_speed(self, x: float) -> float:
        """The speed asked, among tool.loop.play_speeds (the nearest at or below x; x100 at most, M4)."""
        ok = [s for s in SPEEDS if s <= float(x) + 1e-9]
        self.speed = ok[-1] if ok else SPEEDS[0]
        self._pace.clear()
        return self.speed

    def play(self) -> None:
        self.playing = True
        self._last = self._wall()
        self._pace.clear()

    def pause(self) -> None:
        self.playing = False

    def seek(self, t_s: float) -> None:
        """M8: the slider moved: the engine restarts at t_s with an empty state."""
        self.player.restart(t_s)
        self.t = self.player.t
        self._last = self._wall()
        self._pace.clear()

    def tick(self) -> float:
        """One frame: the engine advanced toward t + speed x (wall time since the last tick); the instant shown."""
        if not self.playing:
            return self.t
        now = self._wall()
        dw = max(0.0, now - self._last)
        self._last = now
        target = self.t + self.speed * dw
        if self.t_end_s is not None:
            target = min(target, float(self.t_end_s))
        if self.limit is not None:                          # (RTT-3: the truth stream's lead; TRUTH LAG when short)
            target = max(self.t, min(target, float(self.limit(target))))
        t_new = self.player.advance_to(target, self.budget_s)
        self._pace.append((dw, t_new - self.t))
        self.t = t_new
        while len(self._pace) > 1 and sum(w for w, _s in self._pace) - self._pace[0][0] >= PACE_WINDOW_S:
            self._pace.popleft()
        if self.t_end_s is not None and self.t >= float(self.t_end_s) - 1e-12:
            self.playing = False
        return self.t

    @property
    def achieved(self) -> Optional[float]:
        """x achieved (scenario time / wall time) over the last ticks; None before two ticks."""
        w = sum(x for x, _s in self._pace)
        return sum(s for _w, s in self._pace) / w if w > 1e-9 else None

    @property
    def alert(self) -> bool:
        """M4: x achieved below pace_alert_frac of x asked (the badge turns orange)."""
        a = self.achieved
        return a is not None and a < PACE_ALERT_FRAC * self.speed
