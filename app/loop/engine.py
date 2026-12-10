#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ENGINE -- the radar in the loop advanced in time, one engine for both modes (RMPv2 step R1 f,
Documentation/RMPv2_specification.md, decisions A1, T8 of the user, 7 December 2026): played (RMPv2, x1 to x100: the
player's clock calls advance(dt) every tool.loop.play_step_s of real time) and headless at full speed (sim.radar_run:
advance to the end, the radar journal written).

Radar side: it gets its inputs as functions (loop.interface.RadarInputs: the detailed plan, the navigation, the
oracle) and never reads the world. Each advance(dt):
  1. the online scheduler (loop/schedule.py) is advanced LOOKAHEAD_S beyond the new time, so that the common slots
     in which the echoes of the step return are known (B3);
  2. every look started before the new time is answered by the oracle (the echoes) and judged by the outcome
     (loop/outcome.py: SNR, detection, false alarms, eclipse);
  3. the step's tasks, looks, echoes and detections are returned (the played mode shows them, the headless mode keeps
     them for the journal).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import List, Optional

from core import scheduler as sch
from core.params import P

from . import tables as lt
from .interface import Echo, Look, RadarInputs
from .outcome import Detection, Outcome, dir_key, false_alarms_per_pointing, parse_plan_ref
from .pointing import BANDS, Pointer
from .schedule import Event, OnlineScheduler

C_KMPS = 299792.458
PLAY_STEP_S = float(P.get("tool.loop.play_step_s"))
DEFAULT_SEED = int(P.get("tool.loop.seed"))


@dataclass
class Step:
    """What the radar did over [t0_s, t1_s)."""
    t0_s: float
    t1_s: float
    events: List[Event] = field(default_factory=list)
    looks: List[Look] = field(default_factory=list)
    echoes: List[Echo] = field(default_factory=list)
    detections: List[Detection] = field(default_factory=list)
    lost: List[int] = field(default_factory=lambda: [0, 0, 0, 0])   # gap A: looks lost by rotation, per face


class Engine:
    """The radar of one session: advance(dt) -> Step."""

    def __init__(self, inputs: RadarInputs, mission: dict, seed: int = DEFAULT_SEED,
                 tables_path: Optional[str] = None, t0_s: float = 0.0):
        """mission: the kept calculation's mission (its frames are resolved at the navigation instant as the
        calculation had them, core.scheduler.mission_for_replay); tables_path: the look tables' cache."""
        self.inputs = inputs
        res = inputs.plan["result"]
        self.mission = sch.mission_for_replay(mission, res)
        self.sched = OnlineScheduler(self.mission, res, seed=seed)
        self.tables = lt.load_or_build(inputs.plan, self.mission, tables_path)
        secs = {s["id"]: s for s in self.mission.get("sectors", [])}
        volume = {sid: (float(s.get("range_km", 0.0)), float(s.get("v_close_max_mps", 0.0))) for sid, s in secs.items()}
        self.outcome = Outcome(self.tables, seed, false_alarms_per_pointing(res, self.sched.scans), volume)
        if res.get("relief"):                       # (user, 10 December 2026: the relief's false alarms, the laws
            from .fastengine import FastEngine      # of the fast engine: its pointings, weights and ranges)
            fe_ = FastEngine(inputs, mission, seed=seed, tables_path=tables_path)
            fs = fe_.sched
            self.outcome.listen = {dir_key(fs.p_dir_t[p]): (float(fe_.p_fa_w[p]), float(fe_.p_listen[p]))
                                   for p in range(len(fs.p_sector)) if fe_.p_valid[p]}
        r_max = max([v[0] for v in volume.values()] + [0.0])
        self.lookahead_s = 2.0 * r_max / C_KMPS + 1e-3
        # (gap A, loop/pointing.py) the pointings of the volumes not tied to the ship follow them
        self._sid_ix = {sid: i for i, sid in enumerate(secs)}
        self.pointer = Pointer(mission, inputs.nav, list(secs), nav_many=inputs.nav_many)
        self.t = float(t0_s)
        self._pending: List[Event] = []
        self._horizon = float(t0_s)

    def advance(self, dt: float) -> Step:
        t1 = self.t + float(dt)
        h = t1 + self.lookahead_s
        if h > self._horizon:
            self._pending.extend(self.sched.advance(h))
            self._horizon = h
        now = [e for e in self._pending if e.t_s < t1]
        self._pending = [e for e in self._pending if e.t_s >= t1]
        step = Step(self.t, t1, now)
        looks = [lk for ev in now for lk in ev.looks]
        planned = [None] * len(looks)
        if looks and self.pointer.active:            # gap A: turned at their transmit instant, lost beyond the face
            looks, planned, step.lost = self._turn(looks)
        many = self.inputs.oracle_many
        answers = many(looks) if many is not None else [self.inputs.oracle(lk) for lk in looks]
        for lk, echoes, pd in zip(looks, answers, planned):
            ech, det = self.outcome.look(lk, echoes, self.sched.slots(lk.band), pd)
            step.looks.append(lk)
            step.echoes.extend(ech)
            step.detections.extend(det)
        self.t = t1
        return step

    def _turn(self, looks: List[Look]):
        """(the looks as transmitted, their planned directions, lost per face): loop.pointing.Pointer.turn."""
        import numpy as np
        ts = np.array([lk.t_s for lk in looks])
        ix = np.array([self._sid_ix.get(parse_plan_ref(lk.waveform)[0], -1) for lk in looks], np.int64)
        d0 = np.array([lk.dir_ship for lk in looks], float)
        face = np.array([lk.face for lk in looks], np.int64)
        band = np.array([BANDS.index(lk.band) for lk in looks], np.int64)
        f = np.array([lk.freq_ghz for lk in looks])
        d, cos_t, lost = self.pointer.turn(ts, ix, d0, face, band, f)
        cos0 = self.pointer.planned_cos(d0, face)
        out, planned, n_lost = [], [], [0, 0, 0, 0]
        for j, lk in enumerate(looks):
            if lost[j]:
                n_lost[lk.face] += 1
                continue
            out.append(replace(lk, dir_ship=tuple(float(x) for x in d[j]),
                               hpbw_deg=float(lk.hpbw_deg * cos0[j] / max(cos_t[j], 1e-3))))
            planned.append(lk.dir_ship)
        return out, planned, n_lost

    def run_to(self, t_end: float, step_s: float = 1.0, progress_cb=None) -> Step:
        """Headless: every step up to t_end gathered in one Step; progress_cb(t, step) after each."""
        total = Step(self.t, self.t)
        while self.t < t_end - 1e-12:
            st = self.advance(min(step_s, t_end - self.t))
            total.events.extend(st.events)
            total.looks.extend(st.looks)
            total.echoes.extend(st.echoes)
            total.detections.extend(st.detections)
            total.lost = [a + b for a, b in zip(total.lost, st.lost)]
            total.t1_s = st.t1_s
            if progress_cb is not None:
                progress_cb(self.t, st)
        return total


def tables_cache_path(plan_cache: Optional[str]) -> Optional[str]:
    return lt.cache_path(plan_cache) if plan_cache else None

