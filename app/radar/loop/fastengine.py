#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAST ENGINE -- the radar in the loop on arrays (RMPv2 step R1 g, Documentation/radar/RMPv2_specification.md section 9,
decisions N1-N7 of the user, 9 December 2026). The same advance(dt) / run_to(t_end) as radar.loop.engine.Engine (kept as
the reference, N3), the same modes (played, headless):
  1. the fast scheduler (radar/loop/fastsched.py: the Python scheduler's rule compiled, identical events) is advanced
     LOOKAHEAD_S beyond the new time;
  2. the looks of the step stay arrays (pointing index, look id, instant); the oracle's pre-filter on arrays
     (RadarInputs.oracle_candidates) keeps the looks that may have an echo; only those become Look objects and are
     answered by the exact oracle, in the same order as the Python engine (identical echoes and RCS draws);
  3. outcome: each echo judged as radar.loop.outcome.Outcome.look does, its draws from the outcome's generator (seed, 6403);
     the false alarms drawn for every look at once, their count from their own generator (seed, 6404), their values
     from another (seed, 6405): the draws do not depend on the step sizes (played = headless). Without false alarms
     the detections are the Python engine's exactly; with them, the same laws (N2, statistical test).
Gap E (user, 10 December 2026): the confirmations are real tasks (radar/loop/confirm.py); the looks are judged by
manager cycles in the order of their decision instants (FastEngine). A Step keeps the looks as arrays; .looks / .events build the objects only when asked (the headless journal, N5).
RT-5 (Realtime_pointing_model.md section 11, 13 December 2026): FastEngine.hot_update(plan) takes a new plan in place,
no restart (the scheduler's sources adopted with their revisit phases, the tables from the volumes' kept rows, the
work in flight kept), and the per-look face handover (gap A3) when asked.
"""
from __future__ import annotations

import heapq
import math
from typing import Dict, List, Optional

import numpy as np

from radar.rf import radar_model as rm
from radar.plan import scheduler as sch

from . import tables as lt
from .engine import C_KMPS, DEFAULT_SEED, PLAY_STEP_S  # noqa: F401  (PLAY_STEP_S re-exported for the callers)
from .engine import reuse_tables_path
from .plan import played as played_plan
from .fastsched import BANDS, FastScheduler
from .interface import Echo, Look, RadarInputs
from .outcome import AMB_ON, Detection, Outcome, false_alarms_per_pointing, listen_weights
from .confirm import CONF_LOOK_ID0, ConfirmManager, cycle_of
from .pointing import Pointer


def opt_range_min(sec: dict) -> float:
    from radar.plan import optimizer as opt
    return opt.range_min_km(sec)


from infra.params import P as _P  # noqa: E402

SCHED_CHUNK_S = float(_P.get("tool.loop.sched_chunk_s"))   # gap E (E16): the scheduler run this far ahead


def _cat(parts: List[np.ndarray], dtype) -> np.ndarray:
    return np.concatenate(parts) if parts else np.zeros(0, dtype)


EV_KEYS = ("t_s", "duration_s", "release_s", "face", "band", "src", "p0", "n_looks", "look_id0", "job")
_EV_F = ("t_s", "duration_s", "release_s")


def _ev_cat(evs: List[Dict[str, np.ndarray]]) -> Dict[str, np.ndarray]:
    evs = [e for e in evs if e and len(e.get("t_s", ()))]
    return {k: _cat([e[k] for e in evs], np.float64 if k in _EV_F else np.int64) for k in EV_KEYS} if evs else {}


class FastStep:
    """What the radar did over [t0_s, t1_s): the looks judged in the step as arrays (ev: one row per look, its event's
    fields; lk_e its row), the scheduler's events (sched_ev), the echoes and detections as objects; gap E: the
    confirmation looks and the finished confirmations."""

    def __init__(self, t0_s: float, t1_s: float, sched: FastScheduler, ev: Optional[Dict[str, np.ndarray]] = None,
                 lk_p: Optional[np.ndarray] = None, lk_id: Optional[np.ndarray] = None,
                 lk_e: Optional[np.ndarray] = None, lk_dir: Optional[np.ndarray] = None,
                 lk_hpbw: Optional[np.ndarray] = None, lost: Optional[np.ndarray] = None,
                 sched_ev: Optional[Dict[str, np.ndarray]] = None):
        self.t0_s, self.t1_s, self._s = t0_s, t1_s, sched
        # (gap A, radar/loop/pointing.py) the direction and beam width each look was really transmitted with (None: the
        # planned ones, every volume tied to the ship); per face, the looks lost by rotation (not transmitted)
        self.lk_dir = lk_dir
        self.lk_hpbw = lk_hpbw
        self.lost = lost if lost is not None else np.zeros(4, np.int64)
        self.handed = np.zeros(4, np.int64)              # (RT-5, gap A3) per receiving face, the looks handed over
        self.ev = ev if ev is not None else {}
        self.sched_ev = sched_ev if sched_ev is not None else self.ev
        self.lk_p = lk_p if lk_p is not None else np.zeros(0, np.int64)        # pointing index of each look
        self.lk_id = lk_id if lk_id is not None else np.zeros(0, np.int64)
        self.lk_e = lk_e if lk_e is not None else np.zeros(0, np.int64)        # its row in ev
        self.echoes: List[Echo] = []
        self.detections: List[Detection] = []
        self.conf_looks: List[Look] = []                 # gap E: the confirmation looks transmitted
        self.conf_echoes: List[Echo] = []
        self.confirm: List[dict] = []                     # gap E: the confirmations finished in the step
        self.conf_eclipsed = np.zeros(4, np.int64)        # gap E: confirmation echoes lost in a slot, per face
        self.tracks: List[dict] = []                      # gap F: the live tracks at the step's end (ship frame)
        self.track_events: List[dict] = []                # gap F: opened / lost / dropped / level / mode
        self.track_hits: List[dict] = []                  # the Ku updates' measures (the display's Ku plots)
        self.datalink: List[dict] = []                    # the data link's messages (radar/loop/datalink.py)
        self.rv_link: List[dict] = []                     # RV-3: the radar -> RV guidance feed's messages
        self._looks: Optional[List[Look]] = None

    @property
    def n_looks(self) -> int:
        return int(len(self.lk_p))

    @property
    def lk_t(self) -> np.ndarray:
        return self.ev["t_s"][self.lk_e] if len(self.lk_e) else np.zeros(0)

    @property
    def dirs(self) -> np.ndarray:
        """(n, 3) the directions the looks were transmitted with, ship frame."""
        if self.lk_dir is not None:
            return self.lk_dir
        return self._s.p_dir[self.lk_p] if len(self.lk_p) else np.zeros((0, 3))

    @property
    def hpbws(self) -> np.ndarray:
        if self.lk_hpbw is not None:
            return self.lk_hpbw
        return self._s.p_hpbw[self.lk_p] if len(self.lk_p) else np.zeros(0)

    def look_object(self, j: int) -> Look:
        s, p, e = self._s, int(self.lk_p[j]), int(self.lk_e[j])
        if self.lk_dir is not None:
            dr, hp = tuple(float(x) for x in self.lk_dir[j]), float(self.lk_hpbw[j])
        else:
            dr, hp = s.p_dir_t[p], float(s.p_hpbw[p])
        return Look.trusted(look_id=int(self.lk_id[j]), t_s=float(self.ev["t_s"][e]), face=int(self.ev["face"][e]),
                            band=BANDS[int(self.ev["band"][e])], dir_ship=dr, freq_ghz=float(s.p_freq[p]),
                            pol="V", waveform=s.p_ref[p], hpbw_deg=hp)

    @property
    def looks(self) -> List[Look]:
        """The search looks (gap E: the confirmation looks apart, conf_looks)."""
        if self._looks is None:
            self._looks = [self.look_object(j) for j in range(self.n_looks)]
        return self._looks

    @property
    def events(self):
        return self._s.events_as_objects(self.sched_ev) if self.sched_ev else []

    @staticmethod
    def merge(steps: List["FastStep"], sched: FastScheduler) -> "FastStep":
        """One Step of consecutive steps (headless run_to)."""
        if not steps:
            return FastStep(0.0, 0.0, sched)
        off, lk_e = 0, []
        for st in steps:
            lk_e.append(st.lk_e + off)
            off += len(st.ev["t_s"]) if st.ev else 0
        turned = any(st.lk_dir is not None for st in steps)
        out = FastStep(steps[0].t0_s, steps[-1].t1_s, sched, _ev_cat([st.ev for st in steps]),
                       _cat([st.lk_p for st in steps], np.int64),
                       _cat([st.lk_id for st in steps], np.int64), _cat(lk_e, np.int64),
                       np.concatenate([st.dirs for st in steps]) if turned else None,
                       np.concatenate([st.hpbws for st in steps]) if turned else None,
                       sum((st.lost for st in steps), np.zeros(4, np.int64)),
                       _ev_cat([st.sched_ev for st in steps]))
        out.handed = sum((st.handed for st in steps), np.zeros(4, np.int64))
        for st in steps:
            out.echoes.extend(st.echoes)
            out.detections.extend(st.detections)
            out.conf_looks.extend(st.conf_looks)
            out.conf_echoes.extend(st.conf_echoes)
            out.confirm.extend(st.confirm)
            out.conf_eclipsed = out.conf_eclipsed + st.conf_eclipsed
            out.track_events.extend(st.track_events)
            out.track_hits.extend(st.track_hits)
            out.datalink.extend(st.datalink)
            out.rv_link.extend(st.rv_link)
        out.tracks = steps[-1].tracks
        return out


_LK_KEYS = ("t", "p", "face", "band", "q", "dur", "rel", "d", "ci", "hp")


def prepare_update(plan: dict, mission_resolved: Optional[dict] = None, rows_of=None,
                   seed: int = DEFAULT_SEED) -> dict:
    """RT-6b (Realtime_pointing_model.md section 13): the part of FastEngine.hot_update that reads nothing of the
    running engine, so it can be computed off the play's critical path (another thread or process): the plan as
    played, its mission resolved, the new scheduler flattened from it (never advanced) and the look tables. seed:
    the engine's."""
    import time as _time
    tm: Dict[str, float] = {}
    w = _time.perf_counter()
    base = {k: v for k, v in plan.items() if k != "mission"}
    pp = played_plan(base)
    res = pp["result"]
    mis = plan.get("mission") or {"global": {}, "sectors": []}
    mission = mission_resolved if mission_resolved is not None else sch.mission_for_replay(mis, res)
    tm["resolve"] = _time.perf_counter() - w
    w = _time.perf_counter()
    new = FastScheduler(mission, res, seed=int(seed), scans=base.get("scans"), heap_cap=1, ev_cap=16, sl_cap=16)
    tm["flatten"] = _time.perf_counter() - w
    w = _time.perf_counter()
    tables = lt.build(pp, mission, rows_of)
    tm["tables"] = _time.perf_counter() - w
    return {"seed": int(seed), "pp": pp, "res": res, "mission": mission, "new": new, "tables": tables, "times": tm}


class FastEngine:
    """The radar of one session on arrays: advance(dt) -> FastStep (radar.loop.engine.Engine's interface).

    Gap E (user, 10 December 2026): the looks are judged in the order of their decision instants (the end of their
    listening window), by manager cycles (tool.loop.rm_cycle_s); the scheduler is run SCHED_CHUNK_S ahead and, when a
    detection (or a confirmation stage) must enter the queue at a cycle inside that block, brought back to its state at
    the block's start (FastScheduler.snapshot / restore) and advanced to that cycle, where the task is injected. The
    judged looks are the same whatever the display step (played = headless)."""

    def __init__(self, inputs: RadarInputs, mission: dict, seed: int = DEFAULT_SEED,
                 tables_path: Optional[str] = None, t0_s: float = 0.0):
        self.inputs = inputs
        self.seed = int(seed)
        self._handed_n = np.zeros(4, np.int64)
        plan = played_plan(inputs.plan)          # (the margin reuse played, R1: user 12 December 2026)
        res = plan["result"]
        self.mission = sch.mission_for_replay(mission, res)
        self.sched = FastScheduler(self.mission, res, seed=seed, scans=inputs.plan.get("scans"))   # (mission plans:
        # their scans computed beforehand, sim/mission_plans.py; else computed here)
        self.tables = lt.load_or_build(plan, self.mission, reuse_tables_path(tables_path, plan, inputs.plan))
        secs = {s["id"]: s for s in self.mission.get("sectors", [])}
        volume = {sid: (float(s.get("range_km", 0.0)), float(s.get("v_close_max_mps", 0.0))) for sid, s in secs.items()}
        fa = false_alarms_per_pointing(res, self.sched.scans)
        self.outcome = Outcome(self.tables, seed, fa, volume)                # (its generator: the echoes' draws)
        self.outcome.plans = self.sched.plans       # (the range ambiguity model: the looks' waveforms)
        self.outcome.collect_new = True
        self.rng_fa_n = np.random.default_rng([int(seed), 6404])
        self.rng_fa_d = np.random.default_rng([int(seed), 6405])
        r_max = max([v[0] for v in volume.values()] + [0.0])
        self.lookahead_s = 2.0 * r_max / C_KMPS + 1e-3
        self.t = float(t0_s)
        # (gap A) the pointings of the volumes not tied to the ship follow them with the navigation
        s = self.sched
        self.pointer = Pointer(mission, inputs.nav, s.sector_ids, nav_many=inputs.nav_many)
        self.p_dvol = None                                    # (RT-5) per pointing its direction in its volume's frame
        # (gap E) the confirmations; the decision instant of each pointing's look: t + its listening window + the
        # plan's processing
        self.cm = ConfirmManager(res, self.mission, self.tables, self.outcome, s.plans, inputs, seed)
        self.cm.eclipsed = lambda band, t_rx: self._eclipsed(band, t_rx)    # (the search's rule, B3)
        self.q = self.cm.q
        from .ground import GroundGate
        self.ground = GroundGate(getattr(inputs, "surfaces_at", None))
        self._secs_all = secs
        self._derive(res, secs, volume, fa)
        self.handover = False                                 # (RT-5, [D] #40) gap A3 off unless a hot plan asks
        self.chunk_k = max(1, int(round(SCHED_CHUNK_S / self.q)))
        self.k_c = cycle_of(float(t0_s), self.q)              # the scheduler is final up to this cycle
        if self.k_c > 0:
            self.sched.advance(self.k_c * self.q)
        self._pend = {k: np.zeros(0, np.int64 if k in ("p", "face", "band", "q", "ci") else float) for k in _LK_KEYS}
        self._pend_dir = np.zeros((0, 3))
        self._pconf: List[tuple] = []                         # (d, t, band, face, run, dur, rel, ci)
        self._lid = 0                                         # look ids in the judging order
        self._conf_lid = CONF_LOOK_ID0
        self._out: Dict[str, list] = self._new_out()
        self._slot_arr = {b: None for b in BANDS}
        # (RT-PERF P1, 17 December 2026) each step's tracks (TrackManager.snapshot at its end) built in the step: the
        # headless run and the tests read them; the Player sets this False and builds the snapshot of the last step
        # of a tick only (RadarPlayer._flush_tracks: the same rows, nothing of the radar changed by a snapshot)
        self.step_tracks = True

    def _derive(self, res: dict, secs: Dict[str, dict], volume: Dict[str, tuple], fa: Dict[tuple, float],
                live: Optional[np.ndarray] = None) -> None:
        """The per-pointing arrays the looks read (at the start, and again at a hot update, RT-5): each pointing's
        table valid in its bin, its false alarms per look (its (sector, face)'s, weighted by its range extent when it
        listens for a volume its volume relieves), the range its false alarms are drawn to and its surface guard,
        its planned scan angle's cosine, its decision delay and listening window. live (RT-5): the pointings the
        scans play now (the relief weights normalised over them); None: every pointing. A live plan's volume (RT-6,
        user 13 December 2026: the false alarms per bin of the live plan) gives each of its pointings the false alarms
        per pointing of its own scan bin (res["_fa_by_bin"], radar/rt/play.fa_by_bin) instead of its face's mean."""
        s = self.sched
        n_p = len(s.p_sector)
        by_bin = {str(k): np.asarray(v, float) for k, v in (res.get("_fa_by_bin") or {}).items()}
        sec = np.asarray(s.p_sector, np.int64)
        self.p_face = np.asarray(s.p_face, np.int64).copy()
        self.p_valid = np.zeros(n_p, bool)
        self.p_fa = np.zeros(n_p)
        for si, sid in enumerate(s.sector_ids):
            st = self.tables.sectors.get(sid)
            if st is None:
                continue
            idx = np.flatnonzero(sec == si)
            if not len(idx):
                continue
            b = s.p_bin[idx]
            ok = b < len(st.valid)
            ok[ok] = st.valid[b[ok]]
            idx = idx[ok]
            self.p_valid[idx] = True
            per_bin = by_bin.get(sid)
            if per_bin is not None and len(per_bin):     # (RT-6: a live volume's pointing, its own bin's value)
                self.p_fa[idx] = per_bin[np.minimum(s.p_bin[idx], len(per_bin) - 1)]
                continue
            for k in np.unique(self.p_face[idx]).tolist():
                sel = idx[self.p_face[idx] == k]
                self.p_fa[sel] = float(fa.get((sid, int(k)), 0.0))
        # (user, 10 December 2026) a pointing that also listens for the volumes its volume relieves tests the range
        # cells out to their range: its share of the (sector, face)'s false alarms grows with its range extent
        # (cells linear in R - R_min, the same Pfa per cell), their total kept (the plan's, which counts them)
        ok_w = self.p_valid if live is None else self.p_valid & live
        w_l, self.p_listen = listen_weights(res, s, {sid: v[0] for sid, v in volume.items()},
                                            {sid: float(opt_range_min(sec_)) for sid, sec_ in secs.items()},
                                            ok_w, self.p_face)
        self.p_fa *= w_l
        self.p_fa_w = w_l
        # (user, 12 December 2026) no range cell beyond a body's surface (radar/loop/ground.py): per pointing, the range
        # its false alarms are drawn to (its volume's, or the farthest it listens to) and its volume's surface guard
        from .ground import sector_guards
        guards = sector_guards(self.mission)
        self.p_rmax = np.zeros(n_p)
        self.p_guard = np.zeros(n_p)
        self.p_rtt = np.full(n_p, 0.0)
        self.p_rl = np.full(n_p, 0.0)              # (range ambiguity) the range each pointing's look processes
        fin = np.isfinite(self.p_listen)
        for si, sid in enumerate(s.sector_ids):
            idx = np.flatnonzero(sec == si)
            if not len(idx):
                continue
            st = self.tables.sectors.get(sid)
            if sid in volume:
                r0 = np.full(len(idx), float(volume[sid][0]))
            elif st is not None:
                b = np.minimum(s.p_bin[idx], len(st.r_bin_km) - 1)
                r0 = np.asarray(st.r_bin_km, float)[b]
            else:
                r0 = np.zeros(len(idx))
            f_ = fin[idx]
            self.p_rmax[idx] = np.where(f_, np.maximum(r0, np.where(f_, self.p_listen[idx], 0.0)), r0)
            self.p_guard[idx] = guards.get(sid, 0.0)
            r_l = np.where(f_, self.p_listen[idx], volume.get(sid, (0.0,))[0])
            self.p_rtt[idx] = 0.0 + (2.0 * r_l / C_KMPS + self.cm.proc_s.get(sid, 0.0))   # (ConfirmManager.decision_s)
            self.p_rl[idx] = r_l
        self.p_w = 2.0 * self.p_rl / C_KMPS        # its listening window (s)
        self.p_cos0 = np.ones(n_p)
        if self.pointer.active:
            ok = self.p_face >= 0
            self.p_cos0[ok] = self.pointer.planned_cos(s.p_dir[ok], self.p_face[ok])
        self.outcome.stray_keep_s = 2.0 * float(self.p_w.max(initial=0.0)) + 0.25

    # ------------------------------------------------------------------------------------------------- the rounds
    @staticmethod
    def _new_out() -> Dict[str, list]:
        return {k: [] for k in ("t", "p", "face", "band", "q", "dur", "rel", "lid", "dir", "hp", "ev", "lost",
                                "handed", "echoes", "dets")}

    def _next_conf_id(self) -> int:
        self._conf_lid += 1
        return self._conf_lid - 1

    def start_at(self, t: float, after=None) -> None:
        """Start at t (a seek, a plan swapped): the tasks started before t's manager cycle dropped, no look judged;
        after: an engine whose look ids this one follows (unique over the run)."""
        k = cycle_of(float(t), self.q)
        if k > self.k_c:
            self.sched.advance(k * self.q)
            self.k_c = k
        self.t = float(t)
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

    def hot_update(self, plan: dict, mission_resolved: Optional[dict] = None, rows_of=None,
                   handover: Optional[bool] = None, prepared: Optional[dict] = None) -> dict:
        """RT-5 (Realtime_pointing_model.md section 11, 13 December 2026): the plan swapped IN PLACE, no restart. plan:
        the detailed plan (format of radar/loop/replan.swap_engine: "result", "t_s", "mission" the unresolved mission
        of its instant, "scans" when the caller computed them); mission_resolved ([D] #47, user #38): its mission
        resolved by the caller (frames, spectrum, relief codes), else scheduler.mission_for_replay; rows_of: sector
        result -> its volume's kept look-table rows (tables.build); handover: the per-look face handover ([D] #40;
        None: unchanged). The scheduler adopts the new sources in place (FastScheduler.adopt: revisit phases kept,
        identical frames reused, new pointings appended); the look tables, the false alarms, the per-pointing arrays,
        the Pointer (each pointing keeps the attitude it was laid at) and the confirmations' specifications follow the
        new plan; the tasks, looks, confirmations and tracks in progress go on. Applied at the instant the scheduler is
        final up to (cycle k_c), the same whatever the steps that led there (played = headless). Returns the
        scheduler's counts, the work in flight and the wall time per stage. prepared (RT-6b, section 13):
        prepare_update's result for this plan, computed off the play's critical path (None: computed here, the same
        result bit for bit); it is consumed (its scheduler's frames become the running one's)."""
        import time as _time
        from dataclasses import replace as _replace
        tm: Dict[str, float] = {}
        w0 = w = _time.perf_counter()

        def lap(name: str) -> None:
            nonlocal w
            now = _time.perf_counter()
            tm[name] = now - w
            w = now
        t_s = self.k_c * self.q
        if prepared is None:
            prepared = prepare_update(plan, mission_resolved, rows_of, self.seed)
            tm.update(prepared["times"])
        elif prepared["seed"] != self.seed:
            raise ValueError("FastEngine.hot_update: prepared for another seed")
        w = _time.perf_counter()
        base = {k: v for k, v in plan.items() if k != "mission"}
        from radar.estimate import rules as _rules
        p_t = plan.get("t_s")                         # (a plan of no instant, "t_s": None: the engine's present)
        self.inputs = _replace(self.inputs, plan=base, meta=dict(self.inputs.meta,
                                                                plan_t_s=float(t_s if p_t is None else p_t),
                                                                planner=_rules.planner_of(plan.get("result"))))
        pp, res, new = prepared["pp"], prepared["res"], prepared["new"]
        mis = plan.get("mission") or {"global": {}, "sectors": []}
        self.mission = prepared["mission"]
        s = self.sched
        n0 = len(s.p_sector)
        if self.pointer.active:                      # (the pointings in play keep the attitude they were laid at)
            dv = self.pointer.vol_dirs(s.p_sector, s.p_dir)
            if self.p_dvol is None:
                self.p_dvol = dv
            else:
                fill = np.isnan(self.p_dvol[:, 0]) & ~np.isnan(dv[:, 0])
                self.p_dvol[fill] = dv[fill]
        in_flight = {"queued": int(s.hn.sum()) + int(s.has_after.sum()), "pending_looks": int(len(self._pend["t"]))}
        rep = s.adopt(new, t_s)
        lap("adopt")
        old_secs = dict(self.pointer._secs)
        old_ids = list(self.pointer._secs)
        ids_now = {x.get("id") for x in mis.get("sectors", [])}
        keep_old = [old_secs[i] for i in old_ids if old_secs[i].get("id") not in ids_now]
        self.pointer = Pointer(dict(mis, sectors=list(mis.get("sectors", [])) + keep_old), self.inputs.nav,
                               s.sector_ids, nav_many=self.inputs.nav_many)
        n1 = len(s.p_sector)
        if self.pointer.active or self.p_dvol is not None:
            add = np.full((n1 - n0, 3), np.nan)
            self.p_dvol = add if self.p_dvol is None and n0 == 0 else np.concatenate(
                [self.p_dvol if self.p_dvol is not None else np.full((n0, 3), np.nan), add])
        relaid = [s.sector_ids.index(x) for x in plan.get("_relaid") or () if x in s.sector_ids]
        if relaid and self.p_dvol is not None and self.pointer.active:
            # (RT-6, 14 December 2026) a scan laid again at this update is laid at the present attitude: its pointings
            # -- the reused ones too ([D] #43: a whole-sphere lattice laid again is the same in the ship frame, its
            # dwells reuse the table's pointings) -- are turned from now on from this attitude, not from the one they
            # were first laid at (without it the reused pointings of TEST_MOON_RV_MANOEUVRE's inertial whole
            # sphere were turned from t = 0 after the 90 deg turn: 530 looks lost per second on one face)
            sel = np.flatnonzero(np.isin(np.asarray(s.p_sector, np.int64), relaid) & s.live_pointings())
            if len(sel):
                self.p_dvol[sel] = self.pointer.vol_dirs(s.p_sector[sel], s.p_dir[sel])
        lap("pointer")
        self.tables = prepared["tables"]
        secs = {x["id"]: x for x in self.mission.get("sectors", [])}
        volume = {sid: (float(x.get("range_km", 0.0)), float(x.get("v_close_max_mps", 0.0))) for sid, x in secs.items()}
        volume = {**self.outcome.volume, **volume}
        fa = false_alarms_per_pointing(res, s.scans)
        oc = self.outcome
        oc.tables, oc.fa, oc.volume, oc.plans = self.tables, fa, volume, s.plans
        oc._waves.clear()
        self.cm.set_plan(res, self.mission, self.tables, s.plans)
        r_max = max([v[0] for v in volume.values()] + [0.0])
        self.lookahead_s = 2.0 * r_max / C_KMPS + 1e-3
        self._secs_all = {**self._secs_all, **secs}     # (the volumes no longer planned: their pointings in flight)
        self._derive(res, self._secs_all, volume, fa, live=s.live_pointings())
        if handover is not None:
            self.handover = bool(handover)
        lap("derive")
        tm["total"] = _time.perf_counter() - w0
        return {"t_s": t_s, **rep, "in_flight": in_flight, "pointings": n1, "times": tm}

    def _emit(self, ev: Dict[str, np.ndarray]):
        """The looks of the scheduler's events as pending items (turned at their transmit instant, gap A), the
        confirmation stages, the looks lost by rotation per face."""
        s = self.sched
        lost_n = np.zeros(4, np.int64)
        self._handed_n = np.zeros(4, np.int64)
        conf = []
        if not ev or not len(ev["t_s"]):
            return None, conf, lost_n
        for e in np.flatnonzero(ev["job"] >= 0).tolist():
            run, t = int(ev["job"][e]), float(ev["t_s"][e])
            d = self.cm.stage_decision_s(run, t)
            conf.append((d, t, int(ev["band"][e]), int(ev["face"][e]), run, float(ev["duration_s"][e]),
                         float(ev["release_s"][e]), cycle_of(d, self.q)))
        lk_p, _lid, lk_e = s.look_index(ev)
        n = len(lk_p)
        if not n:
            return None, conf, lost_n
        t = ev["t_s"][lk_e]
        face = np.asarray(ev["face"], np.int64)[lk_e]
        band = np.asarray(ev["band"], np.int64)[lk_e]
        dirs, hp = s.p_dir[lk_p], s.p_hpbw[lk_p]
        keep = None
        if self.pointer.active:                       # gap A: turned at their transmit instant, lost beyond the face
            dirs, cos_t, lost = self.pointer.turn(t, s.p_sector[lk_p], s.p_dir[lk_p], face, band, s.p_freq[lk_p],
                                                  None if self.p_dvol is None else self.p_dvol[lk_p])
            if self.handover and lost.any():          # (RT-5, [D] #40, gap A3) to the face that sees it
                face, cos_t, handed = self.pointer.hand_over(dirs, face, band, s.p_freq[lk_p], lost)
                if handed.any():
                    self._handed_n = np.bincount(face[handed], minlength=4)[:4].astype(np.int64)
                    lost = lost & ~handed
            hp = s.p_hpbw[lk_p] * self.p_cos0[lk_p] / np.maximum(cos_t, 1e-3)
            if lost.any():
                lost_n = np.bincount(face[lost], minlength=4)[:4].astype(np.int64)
                keep = ~lost
        d = t + self.p_rtt[lk_p]
        lk = {"t": t, "p": lk_p, "face": face, "band": band, "q": lk_p - ev["p0"][lk_e], "dur": ev["duration_s"][lk_e],
              "rel": ev["release_s"][lk_e], "d": d, "ci": np.ceil(d / self.q - 1e-9).astype(np.int64), "hp": hp}
        if keep is not None:
            lk = {k: v[keep] for k, v in lk.items()}
            dirs = dirs[keep]
        return (lk, np.asarray(dirs, float)), conf, lost_n

    def _round(self, k_end: Optional[int] = None) -> None:
        if self.sched.bounded:         # (endless play: the slots no query of this round or later can reach dropped)
            self._prune_slots()
        k0, kh = self.k_c, self.k_c + self.chunk_k
        if k_end is not None:          # never judged past the step's last cycle (radar.loop.engine.Engine's bound)
            kh = min(kh, k_end)
        kd = self.cm.next_due(k0)      # (gap F) a track's event known ahead: the round stops at its cycle
        if kd is not None:
            kh = min(kh, kd)
        cm = self.cm
        snap = self.sched.snapshot() if cm.active else None
        ev = self.sched.advance(kh * self.q)
        new, conf_new, lost_new = self._emit(ev)
        handed_new = self._handed_n
        # the items: pending + new, in the judging order (decision instant, transmit instant, band, face, beam)
        P = self._pend
        if new is not None:
            P = {k: np.concatenate([P[k], new[0][k]]) for k in _LK_KEYS}
            pdir = np.concatenate([self._pend_dir, new[1]])
        else:
            pdir = self._pend_dir
        conf = self._pconf + conf_new
        n_s, n_c = len(P["t"]), len(conf)
        cd = np.array([c[0] for c in conf]) if n_c else np.zeros(0)
        d_all = np.concatenate([P["d"], cd])
        t_all = np.concatenate([P["t"], np.array([c[1] for c in conf]) if n_c else np.zeros(0)])
        b_all = np.concatenate([P["band"], np.array([c[2] for c in conf], np.int64) if n_c else np.zeros(0, np.int64)])
        f_all = np.concatenate([P["face"], np.array([c[3] for c in conf], np.int64) if n_c else np.zeros(0, np.int64)])
        q_all = np.concatenate([P["q"], np.zeros(n_c, np.int64)])
        ci_all = np.concatenate([P["ci"], np.array([c[7] for c in conf], np.int64) if n_c else np.zeros(0, np.int64)])
        order = np.lexsort((q_all, f_all, b_all, t_all, d_all))
        order = order[ci_all[order] <= kh]
        is_s = order < n_s
        srch = order[is_s]                                   # the search looks in the judging order
        s = self.sched
        lam = self.p_fa[P["p"][srch]]
        gate_r = None
        if self.ground.active and len(srch):            # (the range cells stop at a body's surface)
            pp = P["p"][srch]
            gate_r = np.minimum(self.ground.ranges(P["t"][srch], pdir[srch], self.p_guard[pp]), self.p_rmax[pp])
            lam = lam * np.where(self.p_rmax[pp] > 0.0, gate_r / np.maximum(self.p_rmax[pp], 1e-12), 1.0)
        st0 = self.rng_fa_n.bit_generator.state
        fa_n = self.rng_fa_n.poisson(lam) if len(srch) else np.zeros(0, np.int64)
        cand_fn = self.inputs.oracle_candidates
        if len(srch) and cand_fn is not None:
            cand = np.asarray(cand_fn(P["t"][srch], pdir[srch], P["hp"][srch]), bool)
            prep_fn = self.inputs.oracle_prepare          # (RT-PERF V1: the candidates' instants in one batch)
            if prep_fn is not None and cand.any():
                prep_fn(P["t"][srch][cand])
        else:
            cand = np.ones(len(srch), bool)
        rank = np.full(n_s, -1, np.int64)
        rank[srch] = np.arange(len(srch))
        inter = np.zeros(len(order), bool)
        inter[~is_s] = True
        inter[np.flatnonzero(is_s)] = cand | (fa_n > 0)
        kstar = None
        oracle = self.inputs.oracle
        out = self._out
        oc = self.outcome
        amb = oc.plans is not None and AMB_ON
        if amb and len(srch):                    # (range ambiguity) the looks a stray echo returns in are visited
            s_pos = np.flatnonzero(is_s)
            s_t, s_f, s_b = P["t"][srch], P["face"][srch], P["band"][srch]
            s_w = self.p_w[P["p"][srch]]
            if any(oc.strays.values()):
                inter[s_pos] |= oc.has_strays_in(s_f, s_b, s_t, s_w)
        todo = np.flatnonzero(inter).tolist()           # (sorted: a heap)
        seen = inter
        oc.new_strays.clear()
        while todo:
            pos = heapq.heappop(todo)
            it = int(order[pos])
            if kstar is not None and ci_all[it] > kstar:
                break
            if it >= n_s:                                    # a confirmation stage
                c = conf[it - n_s]
                kc = cm.judge_stage(c[4], c[1], self._next_conf_id, oracle)
            else:
                r = int(rank[it])
                p = int(P["p"][it])
                lk = Look.trusted(look_id=self._lid + r, t_s=float(P["t"][it]), face=int(P["face"][it]),
                                  band=BANDS[int(P["band"][it])], dir_ship=tuple(float(x) for x in pdir[it]),
                                  freq_ghz=float(s.p_freq[p]), pol="V", waveform=s.p_ref[p],
                                  hpbw_deg=float(P["hp"][it]))
                dets: List[Detection] = []
                if cand[r]:
                    echoes = oracle(lk)
                    if echoes:
                        ech, det = self._judge(lk, echoes, p)
                        out["echoes"].extend(ech)
                        dets.extend(det)
                if fa_n[r] > 0:
                    dets.extend(self._false_alarms(lk, p, int(fa_n[r]),
                                                   float(gate_r[r]) if gate_r is not None else math.inf))
                if amb and self.p_valid[p]:
                    if oc.strays.get((int(lk.face), lk.band)):
                        dets.extend(self._offer(lk, p))
                    if oc.new_strays:                    # (the looks of this round they return in, judged later)
                        for t_rx, f_, b_ in oc.new_strays:
                            hit = np.flatnonzero((s_f == f_) & (s_b == BANDS.index(b_)) & (s_t <= t_rx)
                                                 & (s_t + s_w >= t_rx))
                            for q_ in s_pos[hit].tolist():
                                if q_ > pos and not seen[q_]:
                                    seen[q_] = True
                                    heapq.heappush(todo, q_)
                        oc.new_strays.clear()
                kc = None
                if dets and s.p_sector[p] >= 0:
                    sid = s.sector_ids[int(s.p_sector[p])]
                    for det in dets:
                        k_ = cm.detect(det, lk, sid, int(s.p_bin[p]), float(P["d"][it]), float(P["dur"][it]))
                        if k_ is not None:
                            kc = k_ if kc is None else min(kc, k_)
                out["dets"].extend(dets)
            if kc is not None and kc <= kh:              # (a later event stays due: next_due stops a later round there)
                kstar = kc if kstar is None else min(kstar, kc)
        k_fin = kstar if kstar is not None else kh
        judged = ci_all[order] <= k_fin
        js = order[judged & is_s]                            # (a prefix of srch)
        if len(srch):
            self.rng_fa_n.bit_generator.state = st0       # the false-alarm counts of the judged looks only
            self.rng_fa_n.poisson(lam[:len(js)])
        for k in ("t", "p", "face", "band", "q", "dur", "rel", "hp"):
            out[k].append(P[k][js])
        out["lid"].append(self._lid + np.arange(len(js), dtype=np.int64))
        out["dir"].append(pdir[js])
        self._lid += len(js)
        if kstar is not None and kstar < kh:              # back to the cycle where a task enters the queue
            self.sched.restore(snap)
            ev = self.sched.advance(kstar * self.q)
            new, conf_new, lost_new = self._emit(ev)
            handed_new = self._handed_n
            P = {k: v[:len(self._pend["t"])] for k, v in P.items()}
            pdir = pdir[:len(self._pend["t"])]
            if new is not None:
                P = {k: np.concatenate([P[k], new[0][k]]) for k in _LK_KEYS}
                pdir = np.concatenate([pdir, new[1]])
            conf = self._pconf + conf_new
        keep = P["ci"] > k_fin
        self._pend = {k: v[keep] for k, v in P.items()}
        self._pend_dir = pdir[keep]
        self._pconf = [c for c in conf if c[7] > k_fin]
        out["ev"].append(ev)
        out["lost"].append(lost_new)
        out["handed"].append(handed_new)
        self.k_c = k_fin
        if kstar is not None or cm.due(k_fin):
            for task in cm.flush(k_fin):
                self.sched.inject(*task)

    def _prune_slots(self) -> None:
        """(Endless play, 17 December 2026) The scheduler's common slots ending before every instant still asked
        dropped (FastScheduler.prune_slots): the eclipse and harmonic-slot queries are at or after the scheduler's
        present (k_c, its bands' times), the pending looks' and stages' transmit instants (their echoes later)."""
        s = self.sched
        t_min = min(float(self.k_c * self.q), float(np.min(s.band_t)))
        if len(self._pend["t"]):
            t_min = min(t_min, float(np.min(self._pend["t"])))
        if self._pconf:
            t_min = min(t_min, min(float(c[1]) for c in self._pconf))
        s.prune_slots(t_min)

    def advance(self, dt: float) -> FastStep:
        t0 = self.t
        t1 = t0 + float(dt)
        k_end = cycle_of(t1 + self.lookahead_s, self.q)
        while self.k_c < k_end:
            self._round(k_end)
        self.t = t1
        return self._step(t0, t1)

    def _step(self, t0: float, t1: float) -> FastStep:
        o = self._out
        self._out = self._new_out()
        cat = (lambda k, dt_: _cat(o[k], dt_))
        n = int(sum(len(x) for x in o["t"]))
        ev = {}
        if n:
            p, q = cat("p", np.int64), cat("q", np.int64)
            lid = cat("lid", np.int64)
            ev = {"t_s": cat("t", np.float64), "duration_s": cat("dur", np.float64), "release_s": cat("rel", np.float64),
                  "face": cat("face", np.int64), "band": cat("band", np.int64), "src": np.zeros(n, np.int64),
                  "p0": p - q, "n_looks": np.ones(n, np.int64), "look_id0": lid, "job": np.full(n, -1, np.int64)}
            dirs = np.concatenate(o["dir"])
            hps = cat("hp", np.float64)
        else:
            p = lid = np.zeros(0, np.int64)
            dirs, hps = np.zeros((0, 3)), np.zeros(0)
        lost = sum(o["lost"], np.zeros(4, np.int64))
        step = FastStep(t0, t1, self.sched, ev, p, lid, np.arange(n, dtype=np.int64), dirs, hps, lost,
                        _ev_cat(o["ev"]))
        step.handed = sum(o["handed"], np.zeros(4, np.int64))
        step.echoes = o["echoes"]
        step.detections = o["dets"]
        step.conf_looks, step.conf_echoes, step.confirm, step.conf_eclipsed = self.cm.drain()
        step.tracks = self.cm.tm.snapshot(t1) if self.step_tracks else None
        step.track_events = self.cm.tm.drain()
        step.track_hits = self.cm.tm.drain_hits()
        step.datalink = self.cm.tm.drain_link()
        step.rv_link = self.cm.tm.drain_rv()
        return step

    def _eclipsed(self, band: str, t_rx: float) -> bool:
        sl = self.sched.slots(band)
        k = int(np.searchsorted(sl[:, 0], t_rx, side="right")) - 1
        return k >= 0 and sl[k, 0] <= t_rx < sl[k, 1]

    # ------------------------------------------------------------------------------------------------- outcome
    def _judge(self, lk: Look, echoes: List[Echo], p: int):
        """radar.loop.outcome.Outcome.look for the echoes (the false alarms apart): Outcome.judge."""
        if not self.p_valid[p]:
            return list(echoes), []
        oc = self.outcome
        sid = self.sched.sector_ids[int(self.sched.p_sector[p])]
        i = int(self.sched.p_bin[p])
        st = self.tables.sectors[sid]
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        return oc.judge(lk, echoes, bm, n, thr, lambda t: self._eclipsed(lk.band, t),
                        oc.wave(sid, i, float(self.p_rl[p])))

    def _offer(self, lk: Look, p: int) -> List[Detection]:
        """(range ambiguity) the stray echoes returning while the look listens: Outcome.offer."""
        oc = self.outcome
        sid = self.sched.sector_ids[int(self.sched.p_sector[p])]
        i = int(self.sched.p_bin[p])
        wave = oc.wave(sid, i, float(self.p_rl[p]))
        if wave is None:
            return []
        st = self.tables.sectors[sid]
        return oc.offer(lk, wave, st.models[i], int(st.n_samples[i]), float(st.threshold[i]),
                        lambda t: self._eclipsed(lk.band, t))

    def _false_alarms(self, lk: Look, p: int, count: int, gate_km: float = math.inf) -> List[Detection]:
        """count false alarms of the look, drawn as radar.loop.outcome.Outcome.look draws them (its own generator), out to
        gate_km at most (a body's surface)."""
        sid = self.sched.sector_ids[int(self.sched.p_sector[p])]
        i = int(self.sched.p_bin[p])
        st = self.tables.sectors[sid]
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        r_max, v_max = self.outcome.volume.get(sid, (float(st.r_bin_km[i]), 0.0))
        if math.isfinite(float(self.p_listen[p])):       # (the relief: out to the farthest range it listens to)
            r_max = max(r_max, float(self.p_listen[p]))
        r_max = min(r_max, gate_km)
        cell = bm.tx_cell * rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M if bm.tx_cell > 0.0 else 0.0
        r = self.rng_fa_d
        out = []
        for _ in range(count):
            rho = 0.5 * math.degrees(cell) * math.sqrt(float(r.random()))
            ang = 2.0 * math.pi * float(r.random())
            z = thr + float(r.exponential(1.0))
            out.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, float(r.uniform(0.0, r_max)),
                                 float(r.uniform(-v_max, v_max)), rho * math.cos(ang), rho * math.sin(ang),
                                 10.0 * math.log10(max(z - n, 1e-3) / n), -1))
        return out

    # ------------------------------------------------------------------------------------------------- headless
    def run_to(self, t_end: float, step_s: float = 1.0, progress_cb=None) -> FastStep:
        """Headless: every step up to t_end gathered in one Step; progress_cb(t, step) after each."""
        steps = []
        while self.t < t_end - 1e-12:
            st = self.advance(min(step_s, t_end - self.t))
            steps.append(st)
            if progress_cb is not None:
                progress_cb(self.t, st)
        return FastStep.merge(steps, self.sched)
