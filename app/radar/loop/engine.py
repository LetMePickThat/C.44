#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ENGINE -- the radar in the loop advanced in time, one engine for both modes (RMPv2 step R1 f,
Documentation/radar/RMPv2_specification.md, decisions A1, T8 of the user, 7 December 2026): played (RMPv2, x1 to x100: the
player's clock calls advance(dt) every tool.loop.play_step_s of real time) and headless at full speed (sim.radar_run:
advance to the end, the radar journal written).

Radar side: it gets its inputs as functions (radar.loop.interface.RadarInputs: the detailed plan, the navigation, the
oracle) and never reads the world. Each advance(dt):
  1. the online scheduler (radar/loop/schedule.py) is advanced LOOKAHEAD_S beyond the new time, so that the common slots
     in which the echoes of the step return are known (B3);
  2. every look started before the new time is answered by the oracle (the echoes) and judged by the outcome
     (radar/loop/outcome.py: SNR, detection, false alarms, eclipse);
  3. the step's tasks, looks, echoes and detections are returned (the played mode shows them, the headless mode keeps
     them for the journal).
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field, replace
from typing import List, Optional

from radar.plan import scheduler as sch
from infra.params import P

from . import tables as lt
from .interface import Echo, Look, RadarInputs
from .plan import played as played_plan
from .confirm import CONF_LOOK_ID0, ConfirmManager, cycle_of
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
    conf_looks: List[Look] = field(default_factory=list)            # gap E: the confirmation looks (not in looks)
    conf_echoes: List[Echo] = field(default_factory=list)
    confirm: List[dict] = field(default_factory=list)               # gap E: the confirmations finished
    conf_eclipsed: List[int] = field(default_factory=lambda: [0, 0, 0, 0])   # gap E: their echoes lost in a slot
    tracks: List[dict] = field(default_factory=list)                # gap F: the live tracks at the step's end
    track_events: List[dict] = field(default_factory=list)          # gap F: opened / lost / dropped / level / mode
    track_hits: List[dict] = field(default_factory=list)            # the Ku updates' measures (display Ku plots)
    datalink: List[dict] = field(default_factory=list)              # the data link's messages (radar/loop/datalink.py)
    rv_link: List[dict] = field(default_factory=list)               # RV-3: the radar -> RV guidance feed's messages


class Engine:
    """The radar of one session: advance(dt) -> Step."""

    def __init__(self, inputs: RadarInputs, mission: dict, seed: int = DEFAULT_SEED,
                 tables_path: Optional[str] = None, t0_s: float = 0.0):
        """mission: the kept calculation's mission (its frames are resolved at the navigation instant as the
        calculation had them, radar.plan.scheduler.mission_for_replay); tables_path: the look tables' cache."""
        self.inputs = inputs
        plan = played_plan(inputs.plan)          # (the margin reuse played, R1: user 12 December 2026)
        res = plan["result"]
        self.mission = sch.mission_for_replay(mission, res)
        self.sched = OnlineScheduler(self.mission, res, seed=seed, scans=inputs.plan.get("scans"))
        self.tables = lt.load_or_build(plan, self.mission, reuse_tables_path(tables_path, plan, inputs.plan))
        secs = {s["id"]: s for s in self.mission.get("sectors", [])}
        volume = {sid: (float(s.get("range_km", 0.0)), float(s.get("v_close_max_mps", 0.0))) for sid, s in secs.items()}
        self.outcome = Outcome(self.tables, seed, false_alarms_per_pointing(res, self.sched.scans), volume)
        self.outcome.plans = self.sched.plans       # (the range ambiguity model: the looks' waveforms)
        if res.get("relief"):                       # (user, 10 December 2026: the relief's false alarms, the laws
            from .fastengine import FastEngine      # of the fast engine: its pointings, weights and ranges)
            fe_ = FastEngine(inputs, mission, seed=seed, tables_path=tables_path)
            fs = fe_.sched
            self.outcome.listen = {dir_key(fs.p_dir_t[p]): (float(fe_.p_fa_w[p]), float(fe_.p_listen[p]))
                                   for p in range(len(fs.p_sector)) if fe_.p_valid[p]}
        # (user, 12 December 2026) no range cell beyond a body's surface (radar/loop/ground.py)
        from .ground import GroundGate, sector_guards
        self.ground = GroundGate(getattr(inputs, "surfaces_at", None))
        if self.ground.active:
            guards = sector_guards(self.mission)
            self.outcome.gate = lambda t, d, sid: self.ground.one(t, d, guards.get(sid, 0.0))
        r_max = max([v[0] for v in volume.values()] + [0.0])
        self.lookahead_s = 2.0 * r_max / C_KMPS + 1e-3
        if self.outcome.listen:
            r_max = max([r_max] + [v[1] for v in self.outcome.listen.values() if math.isfinite(v[1])])
        self.outcome.stray_keep_s = 2.0 * (2.0 * r_max / C_KMPS) + 0.25    # (strays kept for the looks still to judge)
        # (gap A, radar/loop/pointing.py) the pointings of the volumes not tied to the ship follow them
        self._sid_ix = {sid: i for i, sid in enumerate(secs)}
        self.pointer = Pointer(mission, inputs.nav, list(secs), nav_many=inputs.nav_many)
        self.t = float(t0_s)
        # (gap E, user 10 December 2026) the confirmations, by manager cycles: the reference rule of
        # radar.loop.fastengine.FastEngine without its scheduling ahead (one cycle at a time)
        self.cm = ConfirmManager(res, self.mission, self.tables, self.outcome, self.sched.plans, inputs, seed)
        self.cm.eclipsed = lambda band, t_rx: self.outcome.eclipsed(t_rx, self.sched.slots(band))   # (B3)
        self.q = self.cm.q
        self._listen_r = {sid: v[0] for sid, v in volume.items()}
        self.k_c = cycle_of(float(t0_s), self.q)
        if self.k_c > 0:
            self.sched.advance(self.k_c * self.q)
        self._items: List[tuple] = []                  # (key, cycle, kind, payload)
        self._lid = 0
        self._conf_lid = CONF_LOOK_ID0
        self._step = Step(self.t, self.t)

    def _next_conf_id(self) -> int:
        self._conf_lid += 1
        return self._conf_lid - 1

    def start_at(self, t: float, after=None) -> None:
        """radar.loop.fastengine.FastEngine.start_at."""
        k = cycle_of(float(t), self.q)
        if k > self.k_c:
            self.sched.advance(k * self.q)
            self.k_c = k
        self.t = float(t)
        self._step = Step(self.t, self.t)
        if after is not None:
            self._lid = max(self._lid, int(getattr(after, "_lid", 0)))
            self._conf_lid = max(self._conf_lid, int(getattr(after, "_conf_lid", CONF_LOOK_ID0)))
            # (user, 12 December 2026: the confirmation numbers started again at 0 at each change of plan, a plot
            # then showed the state of an older confirmation of the same number: they follow the old engine's; the
            # confirmed plots remembered (E15) are the radar's own memory, kept across the change)
            old_cm = getattr(after, "cm", None)
            if old_cm is not None and getattr(self, "cm", None) is not None:
                self.cm._jid = max(self.cm._jid, int(old_cm._jid))
                self.cm.known = list(old_cm.known) + list(self.cm.known)
                self.cm.tm.adopt(old_cm.tm, k)              # (gap F) the tracks are the radar's, kept

    def _cycle(self) -> None:
        """One manager cycle: the scheduler to its end, the looks decided in it judged in the order of their decision
        instants, the tasks born of them injected at its end."""
        k = self.k_c + 1
        evs = self.sched.advance(k * self.q)
        st = self._step
        st.events.extend(evs)
        looks, durs = [], []
        for ev in evs:
            if ev.job >= 0:
                d = self.cm.stage_decision_s(ev.job, ev.t_s)
                self._items.append(((d, ev.t_s, BANDS.index(ev.band), ev.face, 0), cycle_of(d, self.q), "conf",
                                    (ev.job, ev.t_s)))
            for q, lk in enumerate(ev.looks):
                looks.append((lk, q))
                durs.append(ev.duration_s)
        planned = [None] * len(looks)
        lks = [lk for lk, _q in looks]
        if lks and self.pointer.active:              # gap A: turned at their transmit instant, lost beyond the face
            lks2, planned, lost, kept = self._turn(lks)
            st.lost = [a + b for a, b in zip(st.lost, lost)]
            looks = [(lk2, looks[j][1]) for lk2, j in zip(lks2, kept)]
            durs = [durs[j] for j in kept]
        for (lk, q), pd, dur in zip(looks, planned, durs):
            sid, i = parse_plan_ref(lk.waveform)
            r_l = self._listen_r.get(sid, 0.0)
            lw = self.outcome.listen.get(dir_key(lk.dir_ship if pd is None else pd)) if self.outcome.listen else None
            if lw is not None and math.isfinite(lw[1]):
                r_l = lw[1]
            d = self.cm.decision_s(sid, lk.t_s, r_l)
            self._items.append(((d, lk.t_s, BANDS.index(lk.band), lk.face, q), cycle_of(d, self.q), "look",
                                (lk, pd, dur, sid, i, r_l)))
        now = sorted((x for x in self._items if x[1] <= k), key=lambda x: x[0])
        self._items = [x for x in self._items if x[1] > k]
        inject = False
        for key, _c, kind, pl in now:
            if kind == "conf":
                inject |= self.cm.judge_stage(pl[0], pl[1], self._next_conf_id, self.inputs.oracle) is not None
                continue
            lk, pd, dur, sid, i, r_l = pl
            lk = replace(lk, look_id=self._lid)
            self._lid += 1
            ech, det = self.outcome.look(lk, self.inputs.oracle(lk), self.sched.slots(lk.band), pd, r_l)
            st.looks.append(lk)
            st.echoes.extend(ech)
            st.detections.extend(det)
            for dt_ in det:
                inject |= self.cm.detect(dt_, lk, sid, i, key[0], dur) is not None
        self.k_c = k
        if inject or self.cm.due(k):
            for task in self.cm.flush(k):
                self.sched.inject(*task)

    def advance(self, dt: float) -> Step:
        t1 = self.t + float(dt)
        k_end = cycle_of(t1 + self.lookahead_s, self.q)
        while self.k_c < k_end:
            self._cycle()
        st, self._step = self._step, Step(t1, t1)
        st.t0_s, st.t1_s = self.t, t1
        st.conf_looks, st.conf_echoes, st.confirm, ecl = self.cm.drain()
        st.conf_eclipsed = [int(x) for x in ecl]
        st.tracks, st.track_events = self.cm.tm.snapshot(t1), self.cm.tm.drain()
        st.track_hits = self.cm.tm.drain_hits()
        st.datalink = self.cm.tm.drain_link()
        st.rv_link = self.cm.tm.drain_rv()
        self.t = t1
        return st

    def _turn(self, looks: List[Look]):
        """(the looks as transmitted, their planned directions, lost per face): radar.loop.pointing.Pointer.turn."""
        import numpy as np
        ts = np.array([lk.t_s for lk in looks])
        ix = np.array([self._sid_ix.get(parse_plan_ref(lk.waveform)[0], -1) for lk in looks], np.int64)
        d0 = np.array([lk.dir_ship for lk in looks], float)
        face = np.array([lk.face for lk in looks], np.int64)
        band = np.array([BANDS.index(lk.band) for lk in looks], np.int64)
        f = np.array([lk.freq_ghz for lk in looks])
        d, cos_t, lost = self.pointer.turn(ts, ix, d0, face, band, f)
        cos0 = self.pointer.planned_cos(d0, face)
        out, planned, n_lost, kept = [], [], [0, 0, 0, 0], []
        for j, lk in enumerate(looks):
            if lost[j]:
                n_lost[lk.face] += 1
                continue
            out.append(replace(lk, dir_ship=tuple(float(x) for x in d[j]),
                               hpbw_deg=float(lk.hpbw_deg * cos0[j] / max(cos_t[j], 1e-3))))
            planned.append(lk.dir_ship)
            kept.append(j)
        return out, planned, n_lost, kept

    def run_to(self, t_end: float, step_s: float = 1.0, progress_cb=None) -> Step:
        """Headless: every step up to t_end gathered in one Step; progress_cb(t, step) after each."""
        total = Step(self.t, self.t)
        while self.t < t_end - 1e-12:
            st = self.advance(min(step_s, t_end - self.t))
            total.events.extend(st.events)
            total.looks.extend(st.looks)
            total.echoes.extend(st.echoes)
            total.detections.extend(st.detections)
            total.conf_looks.extend(st.conf_looks)
            total.conf_echoes.extend(st.conf_echoes)
            total.confirm.extend(st.confirm)
            total.conf_eclipsed = [a + b for a, b in zip(total.conf_eclipsed, st.conf_eclipsed)]
            total.lost = [a + b for a, b in zip(total.lost, st.lost)]
            total.track_events.extend(st.track_events)
            total.track_hits.extend(st.track_hits)
            total.datalink.extend(st.datalink)
            total.rv_link.extend(st.rv_link)
            total.tracks = st.tracks
            total.t1_s = st.t1_s
            if progress_cb is not None:
                progress_cb(self.t, st)
        return total


def reuse_tables_path(path: Optional[str], plan: dict, base: dict) -> Optional[str]:
    """The look tables' cache of the plan played: the plan's own path, or next to it when the margin reuse changed it
    (its thresholds: the Pfa / g)."""
    if not path or plan is base:
        return path
    root, ext = os.path.splitext(path)
    return f"{root}.reuse{ext}"


def tables_cache_path(plan_cache: Optional[str]) -> Optional[str]:
    return lt.cache_path(plan_cache) if plan_cache else None

