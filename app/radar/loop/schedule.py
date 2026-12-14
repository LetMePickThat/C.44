#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ONLINE SCHEDULER -- the looks of each face and band, decided as the time goes (RMPv2 step R1 c,
Documentation/radar/RMPv2_specification.md, decisions B1-B3, E1, E2 of the user, 7 December 2026).

The same task classes as the scheduler of step 4.3 (radar.plan.scheduler._classes) and the same rule (greedy by priority
then deadline, no preemption, a recharge pause of busy x ratio after the longest contiguous transmission of the face:
radar.plan.scheduler._timeline, radar.plan.montecarlo._greedy), played online over the whole run instead of a window:
  - search (P1 / P4): the real dwells of the volume on the face in scan order (step 4.3 bis), frame after frame, the
    lattice shifted every frame (tool.scanorder.n_shifts); every pointing of a dwell is a Look (a multibeam dwell
    serves several pointings at once); the waveform is the plan's in the pointing's scan bin;
  - calibration (P0): released every cal_interval_s, deadline cal_max_delay_frac of it; the first release of face k
    and band b at its phase (k x cal_phase_face_frac + b x cal_phase_ku_frac, modulo 1) x the interval (user,
    9 December 2026, spec section 8): no two faces deaf together (RMP's offline scheduler keeps t = 0, one window);
  - E1 (until R3): the confirmations, initiations, track updates and burn-through are a RESERVED load: tasks drawn as
    the Monte-Carlo (Poisson arrivals at the class rate, periodic updates), which occupy the face without a Look;
  - B3 common cadence per band: the faces transmit a band in COMMON SLOTS: at a slot's start every face takes its best
    ready task, the slot lasts as long as the longest of them, and a face whose task is shorter fills the slot with
    the next ready tasks that fit; every face is deaf in the slots (the outcome checks the echo's return against them,
    R1 e); on a face flagged for the S harmonic (scheduler "harmonic_faces") the Ku tasks never overlap an S slot.
  - E2 (R1 only): the plan is the one of the kept calculation at t_nav, fixed; the pointings are fixed in the ship
    frame as the radar knows it.
With a single face the rule is exactly the offline one (test test_online_scheduler_equals_the_offline_rule).

The heat of the faces (V6.56.1, phase 2 of the cooling, user 12 December 2026): FaceThermal follows each face's loop
buffer on a fixed grid (tool.loop.thermal_step_s, the same for both engines whatever their scheduling rounds): the heat
of the transmissions started in the step (time on air x the band's peak power x (1 / PAE - 1) x (1 + pumps); the PAE of
the volume's waveform for an S search, the band's saturated PAE otherwise) + the always-on heat of the face loop - the
removal (the least of the face's cooling capacity and a quarter of the ship's rejection for the radar). Above
thermal.shed_p5_frac of the buffer the face sheds P5 (the margin reuse: its search volumes back to the RR asked, period
x g), above shed_p4_frac P4 too (its tier-4 search volumes wait: no release, resumed at the grid instant the shedding
stops, the scan where it stopped); under shed_resume_frac the shedding stops; P0-P3 never shed, an alert above 1.
"""
from __future__ import annotations

import bisect
import heapq
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from radar.plan import scanorder as so
from radar.plan import scheduler as sch
from infra.params import P

from .interface import Look

BANDS = ("S", "Ku")
THERMAL_STEP_S = float(P.get("tool.loop.thermal_step_s"))
SHED_P5 = float(P.get("thermal.shed_p5_frac"))
SHED_P4 = float(P.get("thermal.shed_p4_frac"))
SHED_RESUME = float(P.get("thermal.shed_resume_frac"))
if not 0.0 < SHED_RESUME < SHED_P5 <= SHED_P4:
    raise ValueError(f"{P.path}: thermal.shed_resume_frac < shed_p5_frac <= shed_p4_frac expected")
CAL_PHASE_FACE_FRAC = float(P.get("tool.loop.cal_phase_face_frac"))   # (spec section 8, Q2)
CAL_PHASE_KU_FRAC = float(P.get("tool.loop.cal_phase_ku_frac"))


def cal_phase_frac(face: int, band: str, face_frac: float = None, ku_frac: float = None) -> float:
    """Share of the calibration interval at which face and band release their first calibration."""
    ff = CAL_PHASE_FACE_FRAC if face_frac is None else face_frac
    kf = CAL_PHASE_KU_FRAC if ku_frac is None else ku_frac
    return (int(face) * ff + (kf if band == "Ku" else 0.0)) % 1.0


@dataclass
class Task:
    """One task released on a face and band."""
    release: float
    prio: Tuple[int, int]
    deadline: float
    duration: float
    label: str
    kind: str                                   # cal, search, confirm, init, update, burn_through
    sector: Optional[str] = None
    pointings: Tuple[Tuple[float, float], ...] = ()    # search: the (u, v) served by the dwell
    job: int = -1                               # gap E: the confirmation stage it executes (radar/loop/confirm.py)


@dataclass
class Event:
    """A task executed: its start, the face and band, and the looks it transmitted (search only until R3)."""
    t_s: float
    duration_s: float
    face: int
    band: str
    kind: str
    label: str
    prio: Tuple[int, int]
    release_s: float
    looks: List[Look] = field(default_factory=list)
    job: int = -1                               # gap E: the confirmation stage it executed
    sector: Optional[str] = None                # V6.56.1: the volume of a search (its waveform's PAE: the heat)


def plan_ref(sector: str, scan_bin: int) -> str:
    """Look.waveform of a search look: the plan's reference "<sector>:<scan bin>" (the look tables' row, R1 e; the
    plan's waveform objects carry no meaningful name)."""
    return f"{sector}:{int(scan_bin)}"


def parse_plan_ref(ref: str) -> Tuple[str, int]:
    sid, _, i = ref.rpartition(":")
    return sid, int(i)


class _Source:
    """The releases of one task class on one face, generated lazily."""

    def __init__(self, face: int, band: str, c: "sch.Klass", rng: np.random.Generator,
                 frames: Optional[List[Tuple[List[float], list]]] = None, cal_phase_s: float = 0.0):
        self.face, self.band, self.c, self.rng = face, band, c, rng
        # search: per lattice shift, (dwell times, dwell pointings as tuples, made once: R1 g)
        self.frames = [(dw, [tuple(tuple(p) for p in grp) for grp in uv] if uv else None)
                       for dw, uv in frames] if frames else frames
        self.j = 0                              # dwell counter (search) / release counter
        self.next_t = math.inf
        self.mult = 1.0                         # V6.56.1: P5 shed, the search period x g (margin reuse undone)
        self.held = False                       # V6.56.1: P4 shed, no release
        k = c.kind
        if c.s <= 0 or c.rho <= 0:
            return
        if k == "cal":
            self.next_t = float(cal_phase_s)
        elif k == "search" and frames:
            self.frame, self.idx = 0, 0
            self.next_t = float(rng.random()) * self._step()
        elif k in ("search", "update"):
            if c.count > 0:
                self.next_t = float(rng.random()) * c.period / c.count
        elif c.rate > 0:
            self.next_t = float(rng.exponential(1.0 / c.rate))

    def _step(self) -> float:
        dw = self.frames[self.frame % len(self.frames)][0]
        return self.c.period * self.mult / max(1, len(dw))

    def pop(self) -> Task:
        """The next release, and the one after it prepared."""
        c, t = self.c, self.next_t
        if c.kind == "cal":
            task = Task(t, c.prio, t + c.period * sch.CAL_MAX_DELAY_FRAC, c.s, c.label, c.kind)
            self.next_t = t + c.period
        elif c.kind == "search" and self.frames:
            dw, uv = self.frames[self.frame % len(self.frames)]
            task = Task(t, c.prio, t + c.period * self.mult, float(dw[self.idx]), c.label, c.kind, c.sector,
                        uv[self.idx] if uv else ())
            step = self._step()
            self.idx += 1
            if self.idx >= len(dw):
                self.idx, self.frame = 0, self.frame + 1
            self.next_t = t + step
        elif c.kind in ("search", "update"):
            per = c.period * self.mult
            dl = t + (per if c.kind == "search" else sch.UPDATE_JITTER_FRAC * c.period)
            task = Task(t, c.prio, dl, c.s, c.label, c.kind, c.sector)
            self.next_t = t + per / c.count
        else:
            task = Task(t, c.prio, t + 1e9, c.s, c.label, c.kind, c.sector)
            self.next_t = t + float(self.rng.exponential(1.0 / c.rate))
        self.j += 1
        return task


class _Lane:
    """One face and band: its sources, its ready queue, its contiguous transmission and pauses."""

    def __init__(self, face: int, band: str, sources: List[_Source], lim: float, ratio: float):
        self.face, self.band, self.sources = face, band, sources
        self.lim, self.ratio = lim, ratio
        self.ready: List[tuple] = []
        self.seq = 0
        self.busy_run = 0.0
        self.free_at = 0.0                      # end of the face's pause
        self.after_pause: Optional[Task] = None  # the task chosen when the pause began: it starts right after it
        self.pauses: List[Tuple[float, float]] = []
        self.harmonic = False
        self.nr = min((s.next_t for s in sources), default=math.inf)   # the next release (R1 g: kept, not searched)

    def next_release(self) -> float:
        return self.nr

    def release_until(self, t: float) -> None:
        if t < self.nr:
            return
        for s in self.sources:
            while s.next_t <= t:
                task = s.pop()
                heapq.heappush(self.ready, (task.prio, task.deadline, task.release, self.seq, task))
                self.seq += 1
        self.nr = min((s.next_t for s in self.sources), default=math.inf)

    def peek(self) -> Optional[Task]:
        if self.after_pause is not None:
            return self.after_pause
        return self.ready[0][4] if self.ready else None

    def take(self) -> Task:
        if self.after_pause is not None:
            task, self.after_pause = self.after_pause, None
            return task
        return heapq.heappop(self.ready)[4]

    def pull(self, t: float) -> bool:
        """Common cadence (B3): with nothing ready at a slot, the next search dwell of the face is brought forward
        to t when it is due within its own dwell step (the face joins the common slot instead of opening its own; its
        later releases keep their schedule, so its revisit is unchanged). True when a dwell was brought."""
        best = None
        for src in self.sources:
            c = getattr(src, "c", None)
            if c is not None and c.kind == "search" and src.frames and src.next_t - t <= src._step():
                if best is None or src.next_t < best.next_t:
                    best = src
        if best is None:
            return False
        task = best.pop()
        heapq.heappush(self.ready, (task.prio, task.deadline, task.release, self.seq, task))
        self.seq += 1
        self.nr = min((s.next_t for s in self.sources), default=math.inf)
        return True

    def has_work(self) -> bool:
        return self.after_pause is not None or bool(self.ready)


def scans_of(mission: dict, res: dict, keeps: Optional[Dict[str, tuple]] = None,
             only: Optional[Sequence[str]] = None) -> dict:
    """Per volume planned OK, its scan (the dwells' order and pointings) for each lattice shift; mission: the mission
    for the replay (radar/plan/scheduler.mission_for_replay). The costly part of a scheduler (the sky of each volume:
    about 20 s on TEST_MOON_RV_ATTACK), so a plan computed beforehand keeps them (its "scans": sim/mission_plans.py).
    RT-5: keeps {volume: (keep share, mask)} already known (the live sky's); only: these volumes only."""
    secs = {s["id"]: s for s in mission["sectors"]}
    g = res.get("global", {})
    sph = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0))
    sky = mission.get("global", {}).get("sky")
    keeps = keeps or {}
    return {r["id"]: [so.sector_scan(secs[r["id"]], r, sph, sky, shift, *(keeps.get(r["id"]) or (None, None)))
                      for shift in range(so.N_SHIFTS)]
            for r in res.get("sectors", []) if r.get("status") == "OK" and r["id"] in secs
            and (only is None or r["id"] in only)}


class FaceThermal:
    """The heat of each face's loop during the play and its shedding level (0 none, 1 P5, 2 P4 too), on the fixed grid
    k x THERMAL_STEP_S (module docstring). Both schedulers feed it the same events and read the same levels."""

    def __init__(self, res: dict):
        cool = rm.face_cooling()
        self.buffer_j = float(cool["buffer_j"])
        self.q_out_w = float(min(cool["capacity_w"], rm.SHIP_HEAT_REJECTION_W / 4.0))
        self.base_w = float(rm.non_tx_power_w() - rm.DBF_CONTROL_W) * (1.0 + rm.PUMP_FRAC)
        self.step = THERMAL_STEP_S
        self.k = 0                                   # grid instants done: the state is at k x step
        self.e = np.zeros(4)                         # heat stored above the cold state (J)
        self.level = np.zeros(4, np.int64)
        self.transitions: List[Tuple[float, int, int, int, float]] = []   # (t, face, old, new, fill)
        self._pae = {str(r["id"]): float(r["wf"]["pae"]) for r in res.get("sectors", [])
                     if r.get("status") == "OK" and isinstance(r.get("wf"), dict) and r["wf"].get("pae")}
        self._pend = (np.zeros(0), np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0))   # t, band, face, J

    def rate_w(self, band: str, kind: str, sector: Optional[str]) -> float:
        """Heat of the face while the task transmits (W): peak power x (1 / PAE - 1), the pumps added."""
        b = rm.BANDS[band]
        pae = self._pae.get(str(sector), b.pae_sat) if (band == "S" and kind == "search") else b.pae_sat
        return float(b.p_pk_total_w * (1.0 / pae - 1.0) * (1.0 + rm.PUMP_FRAC))

    def next_grid(self) -> float:
        return (self.k + 1) * self.step

    def add(self, t: np.ndarray, band: np.ndarray, face: np.ndarray, heat_j: np.ndarray) -> None:
        if len(t):
            p = self._pend
            self._pend = (np.concatenate([p[0], t]), np.concatenate([p[1], band]), np.concatenate([p[2], face]),
                          np.concatenate([p[3], heat_j]))

    def update(self) -> bool:
        """The state at the next grid instant (the tasks started before it); True when a level changed."""
        g = self.next_grid()
        t, band, face, q = self._pend
        sel = t < g
        if sel.any():
            o = np.lexsort((q[sel], face[sel], band[sel], t[sel]))     # a canonical order: the same sums
            heat = np.bincount(face[sel][o], weights=q[sel][o], minlength=4)[:4]
            self._pend = (t[~sel], band[~sel], face[~sel], q[~sel])
        else:
            heat = np.zeros(4)
        self.e = np.maximum(0.0, self.e + heat + (self.base_w - self.q_out_w) * self.step)
        self.k += 1
        changed = False
        for f in range(4):
            fill = self.e[f] / self.buffer_j
            lv = int(self.level[f])
            new = 2 if fill >= SHED_P4 else (max(lv, 1) if fill >= SHED_P5 else lv)
            if fill < SHED_RESUME:
                new = 0
            if new != lv:
                self.transitions.append((g, f, lv, new, float(fill)))
                self.level[f] = new
                changed = True
        return changed

    def status(self) -> Dict[int, Tuple[float, int, bool]]:
        """Per face: (buffer filled 0..1+, shedding level, alert above the buffer)."""
        return {f: (float(self.e[f] / self.buffer_j), int(self.level[f]), bool(self.e[f] > self.buffer_j))
                for f in range(4)}

    def snapshot(self) -> tuple:
        return (self.k, self.e.copy(), self.level.copy(), len(self.transitions), tuple(a.copy() for a in self._pend))

    def restore(self, snap: tuple) -> None:
        self.k, e, lv, n, pend = snap
        self.e, self.level = e.copy(), lv.copy()
        del self.transitions[n:]
        self._pend = tuple(a.copy() for a in pend)


def reuse_g(res: dict) -> Dict[str, float]:
    """The margin reuse factor g played per search volume (radar.loop.plan.played marks it), 1 without reuse."""
    return {str(r["id"]): float(r.get("_reuse_g", 1.0) or 1.0) for r in res.get("sectors", [])}


class OnlineScheduler:
    """The looks of every face and band from the plan, advanced in time: advance(t_until) -> the events started
    before t_until, in time order; slots(band): the common slots so far (start, end)."""

    def __init__(self, mission: dict, res: dict, seed: int = 1, scans: Optional[dict] = None,
                 faces: Sequence[int] = (0, 1, 2, 3), cal_phase: Optional[Tuple[float, float]] = None,
                 live_confirm: bool = True):
        """cal_phase: (face, Ku) shares of the calibration interval of the first releases (None: the toml's,
        tool.loop.cal_phase_face_frac / cal_phase_ku_frac; (0, 0): every calibration at t = 0, as the offline rule).
        live_confirm (gap E, user 10 December 2026): the confirmations are real tasks injected by the engine
        (inject), the plan's reserved confirmation load is not drawn; False: the reserved load (the offline rule)."""
        self.mission, self.res = mission, res
        secs = {s["id"]: s for s in mission["sectors"]}
        g = res.get("global", {})
        if scans is None:
            scans = scans_of(mission, res)
        self.scans = scans                      # per sector, one scan per lattice shift (the false alarms, R1 e)
        self.plans = {r["id"]: r.get("_plan") for r in res.get("sectors", []) if r.get("_plan")}
        harm = set((res.get("scheduler") or {}).get("harmonic_faces", []))
        trk = res.get("tracking", {})
        self.lanes: Dict[str, List[_Lane]] = {b: [] for b in BANDS}
        for k in faces:
            classes = sch._classes(k, mission, res, {sid: v[0] for sid, v in scans.items()})
            for bi, b in enumerate(BANDS):
                srcs = []
                for ci, c in enumerate(classes[b]):
                    if live_confirm and c.kind == "confirm":
                        continue
                    rng = np.random.default_rng([int(seed), int(k), bi, ci])
                    fr = None
                    if c.kind == "search" and c.sector in scans:
                        fr = [(v[k]["dwell_times_s"], v[k]["dwell_uv"]) for v in scans[c.sector] if k in v]
                    ph = 0.0
                    if c.kind == "cal" and c.period:
                        ph = cal_phase_frac(k, b, *(cal_phase or (None, None))) * float(c.period)
                    srcs.append(_Source(k, b, c, rng, fr or None, ph))
                lim, ratio = sch._contiguous(k, b, trk)
                lane = _Lane(k, b, srcs, lim, ratio)
                lane.harmonic = (b == "Ku" and k in harm)
                self.lanes[b].append(lane)
        self.t = {b: 0.0 for b in BANDS}
        self._slots: Dict[str, List[Tuple[float, float]]] = {b: [] for b in BANDS}
        self.look_id = 0
        self.align = True                       # B3: idle faces bring their next dwell into the common slot
        self._geo: Dict[tuple, list] = {}
        self._frames = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]
        self.thermal = FaceThermal(res)               # V6.56.1
        self._g = reuse_g(res)

    # ----------------------------------------------------------------------------------------------- the looks
    def _looks(self, task: Task, t: float, face: int, band: str) -> List[Look]:
        if task.kind != "search" or not task.pointings or task.sector not in self.plans:
            return []
        key = (task.sector, face, task.pointings)
        geo = self._geo.get(key)
        if geo is None:                          # the pointings of a dwell: computed once (R1 g)
            p = self.plans[task.sector]
            f = float(p["freq_ghz"])
            pat = rm._pattern(f)
            hp0 = math.degrees(pat.tx.hpbw * rm.lambda_m(f) / rm.ARRAY_ENVELOPE_M)
            n, eu, ev = self._frames[face]
            geo = []
            for (u, v) in task.pointings:
                w = math.sqrt(max(0.0, 1.0 - u * u - v * v))
                d = u * eu + v * ev + w * n
                d = d / np.linalg.norm(d)
                theta = math.degrees(math.asin(min(1.0, math.hypot(u, v))))
                i = min(int(theta // mo.THETA_BIN_DEG), len(p["wf"]) - 1)
                while i > 0 and p["wf"][i] is None:  # a pointing at the scan limit: the last planned bin
                    i -= 1
                geo.append(((float(d[0]), float(d[1]), float(d[2])), f, plan_ref(task.sector, i),
                            hp0 / max(w, 1e-3)))
            self._geo[key] = geo
        out = []
        tf, fc = float(t), int(face)
        for d, f, ref, hp in geo:
            out.append(Look(look_id=self.look_id, t_s=tf, face=fc, band=band, dir_ship=d, freq_ghz=f, pol="V",
                            waveform=ref, hpbw_deg=hp))
            self.look_id += 1
        return out

    # ----------------------------------------------------------------------------------------------- one band
    def _blocked(self, lane: _Lane, t: float, dur: float) -> Optional[float]:
        """Ku task on a harmonic face: the end of the S slot it would overlap, else None."""
        if not lane.harmonic:
            return None
        sl = self._slots["S"]                    # sorted, never overlapping: the first slot ending after t
        k = bisect.bisect_right(sl, (t, math.inf))
        if k > 0 and sl[k - 1][1] > t:
            k -= 1
        if k < len(sl) and sl[k][0] < t + dur and sl[k][1] > t:
            return sl[k][1]
        return None

    def _advance_band(self, band: str, t_until: float, out: List[Event]) -> None:
        lanes = self.lanes[band]                 # (gap E: a lane without sources may get injected tasks)
        slots = self._slots[band]
        looks_of = self._looks
        harm = any(ln.harmonic for ln in lanes)
        t = self.t[band]
        while True:
            starts = []                          # the lanes that transmit in this slot
            for ln in lanes:
                if t >= ln.nr:
                    ln.release_until(t)
                head = ln.after_pause if ln.after_pause is not None else (ln.ready[0][4] if ln.ready else None)
                if head is None:
                    ln.busy_run = 0.0            # idle: the contiguous transmission ends
                    continue

                if ln.free_at > t:
                    continue
                if ln.busy_run > 0 and ln.busy_run + head.duration > ln.lim:
                    pause = ln.busy_run * ln.ratio   # (the offline rule: the task chosen runs right after it)
                    ln.after_pause = ln.take()
                    ln.pauses.append((t, pause))
                    ln.free_at = t + pause
                    ln.busy_run = 0.0
                    continue
                if harm and ln.harmonic and self._blocked(ln, t, head.duration) is not None:
                    continue
                starts.append((ln, head))
            if not starts:
                nxt = min([ln.nr for ln in lanes] + [ln.free_at for ln in lanes if ln.free_at > t]
                          + [b for ln in lanes if ln.harmonic and ln.has_work()
                             for b in [self._blocked(ln, t, ln.peek().duration)] if b is not None]
                          + [math.inf])
                if not math.isfinite(nxt) or nxt >= t_until:
                    self.t[band] = max(t, min(nxt, t_until)) if math.isfinite(nxt) else t_until
                    return
                t = nxt
                continue
            if t >= t_until:
                self.t[band] = t
                return
            if self.align:                       # B3: the idle faces join the common slot with their next dwell
                busy = {id(ln) for ln, _h in starts}
                for ln in lanes:
                    if (id(ln) not in busy and ln.free_at <= t and ln.after_pause is None and not ln.ready
                            and not (ln.harmonic and band == "Ku") and ln.pull(t)):
                        head = ln.ready[0][4]
                        if not (ln.busy_run > 0 and ln.busy_run + head.duration > ln.lim):
                            starts.append((ln, head))
            length = max(h.duration for _ln, h in starts)
            for ln, task in starts:
                used = 0.0
                face, lim = ln.face, ln.lim
                while True:
                    ln.take()
                    ts = t + used
                    out.append(Event(ts, task.duration, face, band, task.kind, task.label, task.prio,
                                     task.release, looks_of(task, ts, face, band), task.job, task.sector))
                    used += task.duration
                    ln.busy_run += task.duration
                    if t + used >= ln.nr:
                        ln.release_until(t + used)   # tasks released inside the slot may fill it
                    task = ln.after_pause if ln.after_pause is not None else (ln.ready[0][4] if ln.ready else None)
                    if (task is None or used + task.duration > length + 1e-15 or ln.busy_run + task.duration > lim
                            or (ln.harmonic and self._blocked(ln, t + used, task.duration) is not None)):
                        break
            slots.append((t, t + length))
            t += length

    def advance(self, t_until: float) -> List[Event]:
        """Every task started before t_until (S first: the harmonic faces' Ku looks avoid its slots); the faces' heat
        followed at each grid instant passed, the shedding applied from it (V6.56.1)."""
        out: List[Event] = []
        th = self.thermal
        t_until = float(t_until)
        while True:
            g = th.next_grid()
            last = g > t_until
            part: List[Event] = []
            for b in BANDS:
                self._advance_band(b, t_until if last else g, part)
            if part:
                th.add(np.array([e.t_s for e in part]), np.array([BANDS.index(e.band) for e in part], np.int64),
                       np.array([e.face for e in part], np.int64),
                       np.array([e.duration_s * th.rate_w(e.band, e.kind, e.sector) for e in part]))
            out.extend(part)
            if last:
                break
            if th.update():
                self._shed(g)
        out.sort(key=lambda e: (e.t_s, e.band, e.face))
        return out

    def _shed(self, t: float) -> None:
        """The faces' shedding levels applied to their search sources at the grid instant t (V6.56.1)."""
        lv = self.thermal.level
        for b in BANDS:
            for ln in self.lanes[b]:
                for src in ln.sources:
                    c = src.c
                    if c.kind != "search":
                        continue
                    level = int(lv[ln.face])
                    src.mult = self._g.get(str(c.sector), 1.0) if level >= 1 else 1.0
                    held = level >= 2 and int(c.prio[0]) == 4
                    if held and not src.held and math.isfinite(src.next_t):   # (an idle source stays idle)
                        src.held, src.next_t = True, math.inf
                    elif src.held and not held:
                        src.held, src.next_t = False, float(t)
                ln.nr = min((s_.next_t for s_ in ln.sources), default=math.inf)

    def slots(self, band: str) -> List[Tuple[float, float]]:
        return self._slots[band]

    def inject(self, face: int, band: str, release: float, prio: Tuple[int, int], deadline: float, duration: float,
               label: str, job: int) -> None:
        """Gap E: a task born of an event (a confirmation stage) put in the ready queue of its face and band; the
        engine calls it at a manager cycle the scheduler has just reached (release = that instant)."""
        lane = next(ln for ln in self.lanes[band] if ln.face == int(face))
        task = Task(float(release), tuple(prio), float(deadline), float(duration), label, "confirm", None, (), int(job))
        heapq.heappush(lane.ready, (task.prio, task.deadline, task.release, lane.seq, task))
        lane.seq += 1

    def pauses(self) -> Dict[Tuple[int, str], List[Tuple[float, float]]]:
        return {(ln.face, b): ln.pauses for b in BANDS for ln in self.lanes[b]}
