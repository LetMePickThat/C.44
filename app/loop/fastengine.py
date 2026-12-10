#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAST ENGINE -- the radar in the loop on arrays (RMPv2 step R1 g, Documentation/RMPv2_specification.md section 9,
decisions N1-N7 of the user, 9 December 2026). The same advance(dt) / run_to(t_end) as loop.engine.Engine (kept as
the reference, N3), the same modes (played, headless):
  1. the fast scheduler (loop/fastsched.py: the Python scheduler's rule compiled, identical events) is advanced
     LOOKAHEAD_S beyond the new time;
  2. the looks of the step stay arrays (pointing index, look id, instant); the oracle's pre-filter on arrays
     (RadarInputs.oracle_candidates) keeps the looks that may have an echo; only those become Look objects and are
     answered by the exact oracle, in the same order as the Python engine (identical echoes and RCS draws);
  3. outcome: each echo judged as loop.outcome.Outcome.look does, its draws from the outcome's generator (seed, 6403);
     the false alarms drawn for every look at once, their count from their own generator (seed, 6404), their values
     from another (seed, 6405): the draws do not depend on the step sizes (played = headless). Without false alarms
     the detections are the Python engine's exactly; with them, the same laws (N2, statistical test).
A Step keeps the looks as arrays; .looks / .events build the objects only when asked (the headless journal, N5).
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List, Optional

import numpy as np

from core import radar_model as rm
from core import scheduler as sch

from . import tables as lt
from .engine import C_KMPS, DEFAULT_SEED, PLAY_STEP_S  # noqa: F401  (PLAY_STEP_S re-exported for the callers)
from .fastsched import BANDS, FastScheduler
from .interface import Echo, Look, RadarInputs
from .outcome import Detection, Outcome, false_alarms_per_pointing, listen_weights
from .pointing import Pointer


def opt_range_min(sec: dict) -> float:
    from core import optimizer as opt
    return opt.range_min_km(sec)


SCHED_CHUNK_S = 0.5      # the scheduler advanced by blocks of this length beyond the step's horizon (played: fewer calls)


def _cat(parts: List[np.ndarray], dtype) -> np.ndarray:
    return np.concatenate(parts) if parts else np.zeros(0, dtype)


class FastStep:
    """What the radar did over [t0_s, t1_s): the events and looks as arrays, the echoes and detections as objects."""

    def __init__(self, t0_s: float, t1_s: float, sched: FastScheduler, ev: Optional[Dict[str, np.ndarray]] = None,
                 lk_p: Optional[np.ndarray] = None, lk_id: Optional[np.ndarray] = None,
                 lk_e: Optional[np.ndarray] = None, lk_dir: Optional[np.ndarray] = None,
                 lk_hpbw: Optional[np.ndarray] = None, lost: Optional[np.ndarray] = None):
        self.t0_s, self.t1_s, self._s = t0_s, t1_s, sched
        # (gap A, loop/pointing.py) the direction and beam width each look was really transmitted with (None: the
        # planned ones, every volume tied to the ship); per face, the looks lost by rotation (not transmitted)
        self.lk_dir = lk_dir
        self.lk_hpbw = lk_hpbw
        self.lost = lost if lost is not None else np.zeros(4, np.int64)
        self.ev = ev if ev is not None else {}
        self.lk_p = lk_p if lk_p is not None else np.zeros(0, np.int64)        # pointing index of each look
        self.lk_id = lk_id if lk_id is not None else np.zeros(0, np.int64)
        self.lk_e = lk_e if lk_e is not None else np.zeros(0, np.int64)        # its event in ev
        self.echoes: List[Echo] = []
        self.detections: List[Detection] = []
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
        return Look(look_id=int(self.lk_id[j]), t_s=float(self.ev["t_s"][e]), face=int(self.ev["face"][e]),
                    band=BANDS[int(self.ev["band"][e])], dir_ship=dr, freq_ghz=float(s.p_freq[p]),
                    pol="V", waveform=s.p_ref[p], hpbw_deg=hp)

    @property
    def looks(self) -> List[Look]:
        if self._looks is None:
            self._looks = [self.look_object(j) for j in range(self.n_looks)]
        return self._looks

    @property
    def events(self):
        return self._s.events_as_objects(self.ev) if self.ev else []

    @staticmethod
    def merge(steps: List["FastStep"], sched: FastScheduler) -> "FastStep":
        """One Step of consecutive steps (headless run_to)."""
        if not steps:
            return FastStep(0.0, 0.0, sched)
        keys = ("t_s", "duration_s", "release_s", "face", "band", "src", "p0", "n_looks", "look_id0")
        evs = [st.ev for st in steps if st.ev]
        ev = {k: _cat([e[k] for e in evs], np.float64 if k in ("t_s", "duration_s", "release_s") else np.int64)
              for k in keys} if evs else {}
        off, lk_e = 0, []
        for st in steps:
            lk_e.append(st.lk_e + off)
            off += len(st.ev["t_s"]) if st.ev else 0
        turned = any(st.lk_dir is not None for st in steps)
        out = FastStep(steps[0].t0_s, steps[-1].t1_s, sched, ev, _cat([st.lk_p for st in steps], np.int64),
                       _cat([st.lk_id for st in steps], np.int64), _cat(lk_e, np.int64),
                       np.concatenate([st.dirs for st in steps]) if turned else None,
                       np.concatenate([st.hpbws for st in steps]) if turned else None,
                       sum((st.lost for st in steps), np.zeros(4, np.int64)))
        for st in steps:
            out.echoes.extend(st.echoes)
            out.detections.extend(st.detections)
        return out


class FastEngine:
    """The radar of one session on arrays: advance(dt) -> FastStep (loop.engine.Engine's interface)."""

    def __init__(self, inputs: RadarInputs, mission: dict, seed: int = DEFAULT_SEED,
                 tables_path: Optional[str] = None, t0_s: float = 0.0):
        self.inputs = inputs
        res = inputs.plan["result"]
        self.mission = sch.mission_for_replay(mission, res)
        self.sched = FastScheduler(self.mission, res, seed=seed)
        self.tables = lt.load_or_build(inputs.plan, self.mission, tables_path)
        secs = {s["id"]: s for s in self.mission.get("sectors", [])}
        volume = {sid: (float(s.get("range_km", 0.0)), float(s.get("v_close_max_mps", 0.0))) for sid, s in secs.items()}
        fa = false_alarms_per_pointing(res, self.sched.scans)
        self.outcome = Outcome(self.tables, seed, fa, volume)                # (its generator: the echoes' draws)
        self.rng_fa_n = np.random.default_rng([int(seed), 6404])
        self.rng_fa_d = np.random.default_rng([int(seed), 6405])
        r_max = max([v[0] for v in volume.values()] + [0.0])
        self.lookahead_s = 2.0 * r_max / C_KMPS + 1e-3
        self.t = float(t0_s)
        self._horizon = float(t0_s)
        self._pending: Dict[str, np.ndarray] = {}
        # per pointing: its sector's table valid in its bin, and the false alarms per look (sector, face)
        s = self.sched
        n_p = len(s.p_sector)
        self.p_valid = np.zeros(n_p, bool)
        self.p_fa = np.zeros(n_p)
        self.p_face = np.full(n_p, -1, np.int64)
        for si in range(len(s.src_i)):
            if s.src_i[si, 1] != 1:
                continue
            f0, nf = s.src_i[si, 2], s.src_i[si, 3]
            face = int(s.lane_face[s.src_i[si, 0]])
            for f in range(f0, f0 + nf):
                for d in range(s.f_d0[f], s.f_d0[f] + s.f_nd[f]):
                    self.p_face[s.d_p0[d]:s.d_p0[d] + s.d_np[d]] = face
        for p in range(n_p):
            if s.p_sector[p] < 0:
                continue
            sid = s.sector_ids[int(s.p_sector[p])]
            st = self.tables.sectors.get(sid)
            if st is None or not st.valid[int(s.p_bin[p])]:
                continue
            self.p_valid[p] = True
            self.p_fa[p] = float(fa.get((sid, int(self.p_face[p])), 0.0))
        # (user, 10 December 2026) a pointing that also listens for the volumes its volume relieves tests the range
        # cells out to their range: its share of the (sector, face)'s false alarms grows with its range extent
        # (cells linear in R - R_min, the same Pfa per cell), their total kept (the plan's, which counts them)
        w_l, self.p_listen = listen_weights(res, s, {sid: v[0] for sid, v in volume.items()},
                                            {sid: float(opt_range_min(sec)) for sid, sec in secs.items()},
                                            self.p_valid, self.p_face)
        self.p_fa *= w_l
        self.p_fa_w = w_l
        # (gap A) the pointings of the volumes not tied to the ship follow them with the navigation
        self.pointer = Pointer(mission, inputs.nav, s.sector_ids, nav_many=inputs.nav_many)
        self.p_cos0 = np.ones(n_p)
        if self.pointer.active:
            ok = self.p_face >= 0
            self.p_cos0[ok] = self.pointer.planned_cos(s.p_dir[ok], self.p_face[ok])
        self._slot_arr = {b: None for b in BANDS}

    # ------------------------------------------------------------------------------------------------- the step
    def _take_now(self, t1: float) -> Dict[str, np.ndarray]:
        pend = self._pending
        if not pend or not len(pend["t_s"]):
            return {}
        m = pend["t_s"] < t1
        now = {k: v[m] for k, v in pend.items()}
        self._pending = {k: v[~m] for k, v in pend.items()}
        return now

    def _eclipsed(self, band: str, t_rx: float) -> bool:
        sl = self.sched.slots(band)
        k = int(np.searchsorted(sl[:, 0], t_rx, side="right")) - 1
        return k >= 0 and sl[k, 0] <= t_rx < sl[k, 1]

    def advance(self, dt: float) -> FastStep:
        t0 = self.t
        t1 = t0 + float(dt)
        h = t1 + self.lookahead_s
        if h > self._horizon:
            h += SCHED_CHUNK_S                      # (ahead by blocks: the scheduler's result does not depend on them)
            ev = self.sched.advance(h)
            if self._pending and len(self._pending["t_s"]):
                self._pending = {k: np.concatenate([self._pending[k], ev[k]]) for k in ev}
            else:
                self._pending = ev
            self._horizon = h
        now = self._take_now(t1)
        if not now:
            self.t = t1
            return FastStep(t0, t1, self.sched)
        lk_p, lk_id, lk_e = self.sched.look_index(now)
        lk_dir = lk_hp = None
        lost_n = np.zeros(4, np.int64)
        if len(lk_p) and self.pointer.active:       # gap A: turned at their transmit instant, lost beyond the face
            s = self.sched
            faces = np.asarray(now["face"], np.int64)[lk_e]
            lk_dir, cos_t, lost = self.pointer.turn(now["t_s"][lk_e], s.p_sector[lk_p], s.p_dir[lk_p], faces,
                                                     np.asarray(now["band"], np.int64)[lk_e], s.p_freq[lk_p])
            if lost.any():
                lost_n = np.bincount(faces[lost], minlength=4)[:4].astype(np.int64)
                keep = ~lost
                lk_p, lk_id, lk_e, lk_dir, cos_t = lk_p[keep], lk_id[keep], lk_e[keep], lk_dir[keep], cos_t[keep]
            lk_hp = s.p_hpbw[lk_p] * self.p_cos0[lk_p] / np.maximum(cos_t, 1e-3)
        step = FastStep(t0, t1, self.sched, now, lk_p, lk_id, lk_e, lk_dir, lk_hp, lost_n)
        n = len(lk_p)
        if n:
            ts = now["t_s"][lk_e]
            cand_fn = self.inputs.oracle_candidates
            if cand_fn is not None:
                cand = np.asarray(cand_fn(ts, step.dirs, step.hpbws), bool)
            else:
                cand = np.ones(n, bool)
            fa_n = self.rng_fa_n.poisson(self.p_fa[lk_p])
            dets: List[tuple] = []                     # (look position, order within the look, detection)
            oracle = self.inputs.oracle
            for j in np.flatnonzero(cand | (fa_n > 0)).tolist():
                lk = None
                if cand[j]:
                    lk = step.look_object(j)
                    echoes = oracle(lk)
                    if echoes:
                        ech, det = self._judge(lk, echoes, int(lk_p[j]))
                        step.echoes.extend(ech)
                        dets.extend((j, q, d) for q, d in enumerate(det))
                if fa_n[j] > 0:
                    lk = lk or step.look_object(j)
                    dets.extend((j, 10 ** 6 + q, d) for q, d in enumerate(self._false_alarms(lk, int(lk_p[j]),
                                                                                             int(fa_n[j]))))
            dets.sort(key=lambda x: (x[0], x[1]))
            step.detections = [d for _j, _q, d in dets]
        self.t = t1
        return step

    # ------------------------------------------------------------------------------------------------- outcome
    def _judge(self, lk: Look, echoes: List[Echo], p: int):
        """loop.outcome.Outcome.look for the echoes (the false alarms apart)."""
        if not self.p_valid[p]:
            return list(echoes), []
        oc = self.outcome
        sid = self.sched.sector_ids[int(self.sched.p_sector[p])]
        i = int(self.sched.p_bin[p])
        st = self.tables.sectors[sid]
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        out, det = [], []
        for idx, e in enumerate(echoes):
            snr = oc.mean_snr_db(lk, e) - oc._drawn_losses_db(bm)
            out.append(replace(e, snr_db=snr))
            lam = 10.0 ** (snr / 10.0)
            z = 0.5 * float(oc.rng.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
            if z > thr and not self._eclipsed(lk.band, lk.t_s + 2.0 * e.range_km / C_KMPS):
                det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, e.range_km, e.range_rate_mps,
                                     e.off_u_deg, e.off_v_deg, snr, idx))
        return out, det

    def _false_alarms(self, lk: Look, p: int, count: int) -> List[Detection]:
        """count false alarms of the look, drawn as loop.outcome.Outcome.look draws them (its own generator)."""
        sid = self.sched.sector_ids[int(self.sched.p_sector[p])]
        i = int(self.sched.p_bin[p])
        st = self.tables.sectors[sid]
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        r_max, v_max = self.outcome.volume.get(sid, (float(st.r_bin_km[i]), 0.0))
        if math.isfinite(float(self.p_listen[p])):       # (the relief: out to the farthest range it listens to)
            r_max = max(r_max, float(self.p_listen[p]))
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
