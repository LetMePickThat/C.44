#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ORACLE -- the world's answer to a look of the radar in the loop (step 6.4-1 d, decisions I3, I5 and O1-O4 of
Documentation/radar/Radar_in_the_loop_specification.md, the user, 6 December 2026). Truth side: the radar (radar/loop/) gets only
the echoes, as radar.loop.interface.Echo; the association echo -> body goes to the scoring rows, kept here.

A look (radar.loop.interface.Look) is commanded in the ship frame as the radar knows it; the array forms the beam in the TRUE
ship frame, so the beam axis is dir_ship in the true ship frame, and a navigation error is a real pointing error. For
each body at the look's instant:
  - its state interpolated between the Truth records (geometry.states_at, Hermite: I3), seen from the apertures
    (geometry.array_state: the true attitude of the ship, SLERP between the records, the apertures' speed from its
    rotation);
  - O4: no echo from a body that does not exist at that instant (not appeared yet, gone, impact);
  - O2: no echo from a body hidden by a celestial body (occultation of the nearest record of the run's geometry);
  - O1: an echo when the body lies within beam_cone_hpbw x hpbw of the beam axis (main lobe and first side lobes: the
    antenna gain of step 6.4-3 weighs it), none beyond;
  - O3: a body masked by the ship's structure keeps its echo (its loss enters the SNR in 6.4-3);
  - its RCS at the look's frequency and polarisation (transmitted field along the face's e_v for V, e_u for H): from
    its calculator table by its full attitude (truth/rcs_truth.py; the pointing jitter of an RV included) when it has a
    file, else from its class's aspect table at that frequency by the angle off its nose, plus its RCS offset; the
    nose / attitude of a body without a recorded attitude is the one of the nearest record (slow: relative or
    inertial rules; a tumbling body is the coarsest case); the fluctuation is drawn in 6.4-3.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import List, Optional, Sequence, Tuple

import numpy as np

from radar.plan import optimizer as opt
from radar.rf import radar_model as rm
from infra.params import P
from radar.loop.interface import Echo, Look

from . import geometry as geo
from . import rcs_truth as rt
from .propagate import Truth, TruthAhead
from .fast import _jit

CONE_HPBW = float(P.get("sim.oracle.beam_cone_hpbw"))
_FACES = [tuple(np.array(v, float) for v in opt.face_frame(p)) for p in opt.FACE_PHI]      # (n, e_u, e_v) per face


LN10_10 = math.log(10.0) / 10.0
PREFILTER_MARGIN = 1.2          # RMPv2 R1 g: look_many's pre-filter cone, x the exact cone (the exact test follows)
PREFILTER_ABS_DEG = 0.5         # ... plus this (the ship's motion between the records)
CAND_KERNEL = True               # the pre-filter in one compiled pass (False: the numpy chain, the reference of its check)
PREFILTER_POS_KM = 1.0          # ... plus the angle of this position error (linear states between the records)
PREP_CHUNK = 256                # RT-PERF V1: prepare_many's instants per batch (memory: instants x rows x 3), as GEO_CHUNK


@lru_cache(maxsize=256)
def _class_shape(cls: str, overrides_json: str, f_ghz: float) -> float:
    """Gamma shape of a class's power from one look to the next (its Swerling case: SW1/2 1, SW3/4 2, SW0 steady)."""
    import json
    tgt = rm.target_for_sector({"id": "oracle", "target_type": cls, **json.loads(overrides_json)})
    return float(rm.FLUCTUATIONS[tgt.fluctuation(float(f_ghz))])


ARRAY_KM_ = np.asarray(geo.ARRAY_KM, float)


@_jit
def _cand_kernel(r_km, k, w, two, rows, t_app, t_imp, ts, r0, m, d_c, cone0, pos_km):
    """The pre-filter of Oracle.candidates in one pass without temporaries (19 December 2026, performance: the
    (looks x bodies x 3) arrays of the numpy chain, 15 % of the engine's thread on TEST_MOON_MASS_RAID): per look,
    True when a live body lies in the widened cone; the same tests, the body loop ending at the first one that passes
    (the answer is an any). r_km (T, N, 3) read at record k (and k + 1 when two), weight w; r0 the ship's position."""
    n_l, n_o = len(ts), len(rows)
    out = np.zeros(n_l, np.bool_)
    ra_ = np.empty(3)
    los = np.empty(3)
    for l in range(n_l):
        for i in range(3):
            ra_[i] = r0[l, i] + (m[l, i, 0] * ARRAY_KM_[0] + m[l, i, 1] * ARRAY_KM_[1] + m[l, i, 2] * ARRAY_KM_[2])
        for o in range(n_o):
            b = rows[o]
            if not (ts[l] >= t_app[b] - 1e-9) or (ts[l] >= t_imp[b] - 1e-9):
                continue
            for i in range(3):
                if two:
                    rv = (1.0 - w[l]) * r_km[k[l], b, i] + w[l] * r_km[k[l] + 1, b, i]
                else:
                    rv = r_km[0, b, i]
                los[i] = rv - ra_[i]
            rng = math.sqrt(los[0] * los[0] + los[1] * los[1] + los[2] * los[2])
            if not (math.isfinite(rng) and rng > 0.0):
                continue
            c = 0.0
            for j in range(3):
                dj = (los[0] / rng) * m[l, 0, j] + (los[1] / rng) * m[l, 1, j] + (los[2] / rng) * m[l, 2, j]
                c += dj * d_c[l, j]
            cone = cone0[l] + math.atan(pos_km / rng)
            if c >= math.cos(min(cone, math.pi)):
                out[l] = True
                break
    return out


@lru_cache(maxsize=256)
def _class_table(cls: str, overrides_json: str, f_ghz: float) -> np.ndarray:
    """A class's aspect table (181 values, dBsm, 0..180 deg off the nose) at f_ghz."""
    import json
    tgt = rm.target_for_sector({"id": "oracle", "target_type": cls, **json.loads(overrides_json)})
    return np.asarray(tgt.aspect_table_db(float(f_ghz)), float)


class Oracle:
    """The answers of one run's world to the looks: look(lk) -> [Echo]; scoring: rows (look_id, echo index, body id)
    of the echoes given (Truth side, for 6.6)."""

    def __init__(self, sc: dict, truth: Truth, g: "geo.Geometry", seed: Optional[int] = None):
        """seed (RMPv2 R1 d, C2 C3 C7 E3 E4): the RCS of every echo is drawn per look (log-normal with the spread of
        the calculator's cell, mean power kept; a body without a file: a Gamma power of its class's Swerling shape,
        mean 1), with this session seed; None: the mean RCS (no draw, as step 6.4-1)."""
        self.rng = np.random.default_rng([int(seed), 6401]) if seed is not None else None
        self.scoring: List[Tuple[int, int, str]] = []
        self.set_world(sc, truth, g, force=True)

    def set_world(self, sc: dict, truth: Truth, g: "geo.Geometry", force: bool = False) -> None:
        """The world read from now on (a live record's new views, RTT-3); DW-3 (dynamic world, user 15 December
        2026): when its rows changed (a body added during the play) the per-object data taken again (classes,
        overrides, RCS files and offsets, attitude columns), by row as the geometry's columns."""
        import json
        same = not force and list(truth.ids) == list(self.truth.ids) and list(truth.att_ids) == list(self.truth.att_ids)
        self.sc, self.truth, self.g = sc, truth, g
        self._at = None                                            # (look's per-instant states: the new views')
        self._prep = {}                                            # (prepare_many's, by the same key)
        if same:
            return
        specs = geo._specs(sc, truth)
        self.rows = list(range(1, len(truth.ids)))                 # geometry column j = truth row j + 1
        self.ids = [truth.ids[i] for i in self.rows]
        self.cls = [truth.classes[i] for i in self.rows]
        self.ov = [json.dumps(specs[i].get("overrides", {}), sort_keys=True) for i in self.rows]
        self.files = list(g.rcs_file) if len(g.rcs_file) == len(self.rows) else [""] * len(self.rows)
        self.offs = np.asarray(g.rcs_offset_db, float)
        self.att = {oid: k for k, oid in enumerate(truth.att_ids)}

    # ---------------------------------------------------------------------------------------------------------------
    def _record(self, t: float) -> int:
        ts = self.g.t_s
        return int(np.clip(np.rint(np.interp(t, ts, np.arange(len(ts)))), 0, len(ts) - 1))

    def look(self, lk: Look) -> List[Echo]:
        tr, t = self.truth, float(lk.t_s)
        # (RT-PERF, 16 December 2026: the looks of one instant -- a Ku confirmation's simultaneous beams, 66 000 looks
        # in 30 s on TEST_MOON_MASS_RAID, the states and the apertures 0.18 ms of each look's 0.23 -- share the ship's
        # attitude, every body's state, the apertures' state and the lines of sight: computed once per instant of the views
        # read; the same operations on the same record, the same values to the bit; set_world forgets them)
        key = (id(tr), t, len(tr.t_s), len(tr.att_t_s), id(self.g), len(self.g.t_s))
        at = self._at
        if (at is None or at[0] != key) and self._prep:
            at = self._prep.get(key)                                # (prepared in a batch: prepare_many)
            if at is not None:
                self._at = at
        if at is None or at[0] != key:
            self._at = at = self._instants([t])[0]                 # (the one path of prepare_many's batches)
        _key, m, v, va, rng, ok0, k, u, d_t = at
        d_c = np.asarray(lk.dir_ship, float)                        # the beam axis, true ship frame
        with np.errstate(invalid="ignore", divide="ignore"):
            ang = np.degrees(np.arccos(np.clip(d_t @ d_c, -1.0, 1.0)))
        ok = ok0 & (ang <= CONE_HPBW * float(lk.hpbw_deg))          # O1
        js = np.flatnonzero(ok)
        if not len(js):
            return []
        n_f, e_u, e_v = _FACES[int(lk.face)]
        a_h = e_u - (e_u @ d_c) * d_c                               # local axes at the beam axis (face's u, v)
        a_h /= np.linalg.norm(a_h)
        a_v = np.cross(d_c, a_h)
        e_tx = m @ (e_v if lk.pol == "V" else e_u)                  # transmitted field, ICRF
        out = []
        for j in js.tolist():
            i = self.rows[j]
            dt = d_t[j]
            rr = 1e3 * float(u[j] @ (v[i] - va))                    # > 0: opening
            off_u = math.degrees(math.atan2(float(dt @ a_h), float(dt @ d_c)))
            off_v = math.degrees(math.atan2(float(dt @ a_v), float(dt @ d_c)))
            rcs = self._rcs(j, t, k, -u[j], e_tx, lk)
            bl = float(self.g.block_loss_db[k, j]) if self.g.block_loss_db is not None else 0.0
            out.append(Echo(look_id=int(lk.look_id), range_km=float(rng[j]), range_rate_mps=rr, off_u_deg=off_u,
                            off_v_deg=off_v, rcs_dbsm=rcs,
                            path_loss_db=2.0 * bl if math.isfinite(bl) else 0.0))   # O3: two passes
            self.scoring.append((int(lk.look_id), len(out) - 1, self.ids[j]))
        return out

    # ---------------------------------------------------------------------------------------------------------------
    def prepare_many(self, ts) -> None:
        """(RT-PERF V1, 16 December 2026) look()'s per-instant values (the ship's attitude, every body's state, the
        apertures' state, the lines of sight, the occultations) computed in batches for the instants ts (the fast
        engine's search looks that pass the pre-filter, one instant each), by the same path as look()'s own (_instants):
        the same values to the bit. look() uses them by its cache key; an instant not prepared (or one the record cannot
        be read at yet: TruthAhead) takes look()'s own path. The previous batch is forgotten, except its instants
        asked again (a look left for a later round)."""
        tr, g = self.truth, self.g
        old, self._prep = self._prep, {}
        ts = np.unique(np.asarray(ts, float))
        if not len(ts) or not len(self.rows):
            return
        base = (id(tr), len(tr.t_s), len(tr.att_t_s), id(g), len(g.t_s))
        todo = []
        for t in ts.tolist():
            key = (base[0], t, base[1], base[2], base[3], base[4])
            at = old.get(key)
            if at is not None:
                self._prep[key] = at
                continue
            try:
                tr.readable(t, step=True)                           # (look()'s reads: the states' point read and the
            except TruthAhead:                                      # rate's step read, the stricter; look() meets it)
                continue
            todo.append(t)
        for c0 in range(0, len(todo), PREP_CHUNK):
            for at in self._instants(todo[c0:c0 + PREP_CHUNK]):
                self._prep[at[0]] = at

    def _instants(self, ts: List[float]) -> List[tuple]:
        """look()'s per-instant values at the instants ts (floats): (key, ship matrix, every row's velocity, the
        apertures' velocity, ranges, existing and not occulted (O4, O2), record, unit lines of sight ICRF, the same in
        the ship frame). (RT-PERF V1, 16 December 2026: the one path of look(), one instant, and of prepare_many, a
        batch: geometry's states_at_many and array_state_many, whose operations per instant do not depend on the
        batch, then the lines of sight instant by instant: the same values to the bit whichever path.)"""
        tr, g = self.truth, self.g
        base = (id(tr), len(tr.t_s), len(tr.att_t_s), id(g), len(g.t_s))
        ms = [geo._ship_m(tr, t) for t in ts]                       # true ship body -> ICRF
        r, v = geo.states_at_many(tr, ts)                           # (n_t, n, 3)
        ra, va = geo.array_state_many(tr, ts, r[:, 0], v[:, 0], ms=ms)   # the apertures (with the ship's rotation)
        occ_k = {}
        out = []
        for q, t in enumerate(ts):
            m = ms[q]
            los = r[q, self.rows] - ra[q]                           # (n_o, 3) ICRF
            rng = np.linalg.norm(los, axis=1)
            ok0 = np.isfinite(rng) & (rng > 0.0)                    # O4
            k = self._record(t)
            occ = occ_k.get(k)
            if occ is None:
                occ = occ_k[k] = np.asarray(g.occulted_by[k], int) < 0
            ok0 &= occ                                              # O2
            with np.errstate(invalid="ignore", divide="ignore"):
                u = los / rng[:, None]
                d_t = u @ m                                         # ship frame
            out.append(((base[0], t, base[1], base[2], base[3], base[4]), m, v[q], va[q], rng, ok0, k, u, d_t))
        return out

    def look_many(self, looks: Sequence[Look]) -> List[List[Echo]]:
        """[look(lk) for lk in looks], the same echoes and draws (RMPv2 R1 g): a vectorised pre-filter over all the
        looks at once (states interpolated linearly between the records, the ship's attitude by SLERP, the cone
        widened by PREFILTER_MARGIN) keeps the looks that may have an echo; look() decides them exactly, in order
        (the draws come in the same order as one look at a time: a look without an echo draws nothing)."""
        n = len(looks)
        out: List[List[Echo]] = [[] for _ in range(n)]
        if n == 0 or len(self.rows) == 0:
            return out
        cand = self._candidates(looks)
        for i in np.flatnonzero(cand):
            out[int(i)] = self.look(looks[int(i)])
        return out

    def _ship_m_many(self, ts: np.ndarray) -> np.ndarray:
        return geo.ship_m_many(self.truth, ts)

    def _candidates(self, looks: Sequence[Look]) -> np.ndarray:
        return self.candidates(np.array([lk.t_s for lk in looks], float),
                               np.array([lk.dir_ship for lk in looks], float),
                               np.array([lk.hpbw_deg for lk in looks], float))

    def candidates(self, ts: np.ndarray, d_c: np.ndarray, hpbw_deg: np.ndarray) -> np.ndarray:
        """The pre-filter of look_many on arrays (RMPv2 R1 g, the fast engine: no Look object): per look (instant,
        commanded direction in the ship frame, beam width), True when a body may give an echo (look() decides)."""
        tr = self.truth
        ts = tr.readable_many(np.asarray(ts, float))
        n = len(ts)
        if n == 0 or len(self.rows) == 0:
            return np.zeros(n, bool)
        tl = tr.t_s
        rows = np.asarray(self.rows)
        # (RT-PERF, 16 December 2026: only the bodies existing at one of the looks' instants -- a body not there at
        # any of them gives no echo -- the record's rows grown by doubling and the RVs not yet launched left out;
        # each kept body's test the same)
        live = ((ts.max() >= tr.t_appear_s[rows] - 1e-9) & ~(ts.min() >= tr.t_impact_s[rows] - 1e-9))
        rows = rows[live]
        if len(rows) == 0:
            return np.zeros(n, bool)
        m = self._ship_m_many(ts)                                                     # (n_l, 3, 3)
        if CAND_KERNEL:                                          # (one compiled pass, no (n_l, n_o, 3) temporaries)
            two = len(tl) > 1
            if two:
                k = np.clip(np.searchsorted(tl, ts, side="right") - 1, 0, len(tl) - 2)
                w = (ts - tl[k]) / (tl[k + 1] - tl[k])
                r0 = (1.0 - w[:, None]) * tr.r_km[k, 0] + w[:, None] * tr.r_km[k + 1, 0]
            else:
                k = np.zeros(n, np.int64)
                w = np.zeros(n)
                r0 = np.broadcast_to(tr.r_km[0, 0], (n, 3))
            cone0 = np.radians(CONE_HPBW * np.asarray(hpbw_deg, float) * PREFILTER_MARGIN + PREFILTER_ABS_DEG)
            return _cand_kernel(np.ascontiguousarray(tr.r_km, dtype=np.float64), k.astype(np.int64), w, two,
                                rows.astype(np.int64), np.ascontiguousarray(tr.t_appear_s, dtype=np.float64),
                                np.ascontiguousarray(tr.t_impact_s, dtype=np.float64), np.ascontiguousarray(ts, dtype=np.float64),
                                np.ascontiguousarray(r0, dtype=np.float64), np.ascontiguousarray(m, dtype=np.float64),
                                np.ascontiguousarray(np.asarray(d_c, float)), cone0, PREFILTER_POS_KM)
        if len(tl) > 1:
            k = np.clip(np.searchsorted(tl, ts, side="right") - 1, 0, len(tl) - 2)
            w = ((ts - tl[k]) / (tl[k + 1] - tl[k]))[:, None, None]
            r = (1.0 - w) * tr.r_km[k][:, rows] + w * tr.r_km[k + 1][:, rows]           # (n_l, n_o, 3)
            r0 = (1.0 - w[:, 0]) * tr.r_km[k, 0] + w[:, 0] * tr.r_km[k + 1, 0]          # (n_l, 3)
        else:
            r = np.broadcast_to(tr.r_km[0][rows], (len(ts), len(rows), 3))
            r0 = np.broadcast_to(tr.r_km[0, 0], (len(ts), 3))
        ex = (ts[:, None] >= tr.t_appear_s[rows][None, :] - 1e-9) & ~(ts[:, None] >= tr.t_impact_s[rows][None, :] - 1e-9)
        ra = r0 + np.einsum("lij,j->li", m, geo.ARRAY_KM)
        los = r - ra[:, None, :]
        rng = np.linalg.norm(los, axis=2)
        with np.errstate(invalid="ignore", divide="ignore"):
            d_ship = np.einsum("loi,lij->loj", los / rng[..., None], m)                 # ship frame
            cosang = np.einsum("loj,lj->lo", d_ship, np.asarray(d_c, float))
        cone = np.radians(CONE_HPBW * np.asarray(hpbw_deg, float) * PREFILTER_MARGIN + PREFILTER_ABS_DEG)
        with np.errstate(invalid="ignore", divide="ignore"):
            cone = cone[:, None] + np.arctan(PREFILTER_POS_KM / rng)                   # a close fast body
        ok = ex & np.isfinite(rng) & (rng > 0.0) & (cosang >= np.cos(np.minimum(cone, math.pi)))
        return ok.any(axis=1)

    def _body_matrix(self, j: int, t: float, k: int) -> np.ndarray:
        """Body -> ICRF of the body of column j at t: its recorded attitude (with an RV's jitter), else the frame of its
        nose at the nearest record."""
        oid = self.ids[j]
        if oid in self.att:
            mo = self.truth.attitude(oid, t)
            if mo is not None:
                return mo
        nose = self.g.ship_m[k] @ np.asarray(self.g.nose_ship[k, j], float)
        return geo._frame_of_nose(nose[None])[0]

    def _rcs(self, j: int, t: float, k: int, to_radar: np.ndarray, e_tx: np.ndarray, lk: Look) -> float:
        mb = self._body_matrix(j, t, k)
        e = e_tx - (e_tx @ to_radar) * to_radar                     # the field normal to the line of sight
        e /= np.linalg.norm(e)
        if self.files[j]:
            tab = rt.table(self.files[j])
            # (19 December 2026, performance: aspect, dbsm and spread_db in one compiled pass, the same values to the bit)
            db, sp = tab.scalar(lk.band, float(lk.freq_ghz), mb, to_radar, e)
            mean = float(db) + float(self.offs[j])
            if self.rng is None:
                return mean
            s = float(sp) * LN10_10
            return mean + (s * float(self.rng.standard_normal()) - 0.5 * s * s) / LN10_10 if s > 0.0 else mean
        a = math.degrees(math.acos(max(-1.0, min(1.0, float(mb[:, 2] @ to_radar)))))
        tab = _class_table(self.cls[j], self.ov[j], round(float(lk.freq_ghz), 4))
        mean = float(rt.interp_unit(tab, a)) + float(self.offs[j])
        if self.rng is None:
            return mean
        k = _class_shape(self.cls[j], self.ov[j], round(float(lk.freq_ghz), 4))
        if not math.isfinite(k):
            return mean
        return mean + 10.0 * math.log10(max(float(self.rng.gamma(k, 1.0 / k)), 1e-30))
