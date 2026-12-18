#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEOMETRY -- what the ship sees of every object and body, in its own frame (roadmap step 6.3, pass S3b; framing G3-G9
validated by the user on 29 October 2026). It reads the truth (truth/propagate.py); the radar never computes where a
body is (the truth is the scenario's, the radar gets only its navigation and its own detections, pass S4 / step 6.4).

  G3 face and off-boresight: the direction of each object in the ship frame (the ship's flown attitude), its owner
     face by radar.plan.optimizer.face_of (the same rule as the sphere raster of the tool), theta from the face normal and
     (u, v) in the face frame; -1 = no face covers it;
  G4 any instant: states by a cubic Hermite on position and velocity between the recorded points (sim.log_step_s),
     attitudes by SLERP between the steps; a row that appears or ends inside an interval is extrapolated linearly
     from the recorded end it has;
     Everything the radar sees is taken from the apertures, not from the ship's point, its centre of gravity (user,
     30 October 2026): array_state, r + m d and v + w x (m d), d = env.ARRAY_FROM_CG_M;
  G5 default attitudes of the objects (nose = body Z), unless the object flies waypoints (SHIP, RV) or is an RV
     (its recorded attitude, step D1 of Documentation/truth/RV_flight_specification.md: launched, or attitude type thrust
     of a standalone RV; read at all the instants at once): DECOY (and an RV without record)
     nose on their velocity relative to the ship, GENERIC and SHIP on their inertial velocity (central-body frame),
     DEBRIS tumbling at the class's rotation_dps about an axis drawn once (nose normal to it), ST toward the ship;
     a class not listed points at the ship;
  G6 aspect = angle between the nose and the direction toward the ship; RCS = the class's aspect table
     (Target.aspect_table_db: the class as it is, no sizing margin) at the centres of the usable S and Ku bands, plus
     an offset per object drawn once from the class spread (rcs_spread_db, truncated at sim.rcs_trunc_sigmas) or
     given by the scenario (rcs_offset_db); the Swerling fluctuation is NOT drawn here (radar in the loop, step 6.4);
     an object with an RCS file (step F of Documentation/truth/RV_flight_specification.md, truth/rcs_truth.py: its
     rcs_file, else its class's default, [sim.rcs_files]) reads instead the calculator's truth table at the band
     centres, at (el, az) of the direction of the apertures in its body frame (its full attitude: recorded or flown;
     a body without one: X normal to its nose and the ICRF Z) and at the angle psi of the transmitted field (the
     owner face's e_v, the ship's Z with no face, made normal to the line of sight) from the table's V; no class
     offset drawn, only the scenario's rcs_offset_db (F-7);
  G7 occultation: the line of sight cut by the Earth or the Moon (spheres of mean radius); structure: the blocked
     fraction of the owner face's aperture tube toward the object (radar.rf.environment.blockage, geometric, the same in
     S and Ku), its loss per pass and the mask flag (above ship.block_mask_db);
  G8 Sun, Earth and Moon (truth/ephemeris.py): direction in the ship frame, distance, apparent radius, owner face and
     theta, the angle of every object from each of them (Sun in the beam, object against a disk), and the share of
     the solar disk hidden by the Earth or the Moon seen from the ship (umbra 1, penumbra between, flat disks).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.rf import environment as env
from radar.plan import optimizer as opt
from radar.rf import radar_model as rm
from infra.params import P

from . import attitude as att
from . import ephemeris as eph
from . import rv_pointing as kpt
from . import rcs_truth as rt
from . import scenario as scn
from .propagate import Truth, row_seed

BODIES = ("sun", "earth", "moon")                         # always; the central body (and its planet) added per run


def body_names(central: str) -> List[str]:
    """The bodies of a run's geometry (user, 30 October 2026: any central body): the Sun, the Earth, the Moon, and
    the central body and, for a moon, its planet when they are other ones (they hide the objects and the Sun; the
    radar sky knows the Sun, the Earth and the Moon only)."""
    out = list(BODIES)
    for b in (central, eph._MOONS[central]["planet"] if central in eph._MOONS else None):
        if b and b not in out:
            out.append(b)
    return out
SUN_RADIUS_KM = float(P.get("sim.sun_radius_km"))
RCS_TRUNC_SIGMAS = float(P.get("sim.rcs_trunc_sigmas"))
F_S_GHZ = 0.5 * (rm.BAND_S.usable_lo_ghz + rm.BAND_S.usable_hi_ghz)
F_KU_GHZ = 0.5 * (rm.BAND_KU.usable_lo_ghz + rm.BAND_KU.usable_hi_ghz)
NOSE_RULES = {"RV": "relative", "DECOY": "relative", "GENERIC": "inertial", "SHIP": "inertial",
              "DEBRIS": "tumble", "ST": "ship"}             # G5; any other class: "ship"
SEED_RCS, SEED_TUMBLE = 200000, 300000                     # generator streams per row (propagation: 0.., 100000..)
ARRAY_KM = 1e-3 * env.ARRAY_FROM_CG_M                      # centre of gravity -> apertures, ship frame


@dataclass
class Geometry:
    """Per instant t_s (n_t,) and object (ids, n_o: the truth rows without the ship), arrays (n_t, n_o[, 3]); NaN, -1 or
    False where the object does not exist. Bodies (body_names: BODIES, then the central body and its planet when
    others) per instant (n_t, n_b[, 3])."""
    t_s: np.ndarray
    ids: List[str]
    classes: List[str]
    f_s_ghz: float
    f_ku_ghz: float
    rcs_offset_db: np.ndarray                 # (n_o,)
    exists: np.ndarray
    range_km: np.ndarray
    range_rate_mps: np.ndarray                # > 0: opening
    dir_ship: np.ndarray                      # unit, ship frame
    face: np.ndarray                          # int8, -1 = no face
    theta_deg: np.ndarray
    u: np.ndarray
    v: np.ndarray
    aspect_deg: np.ndarray                    # 0 = nose on the ship
    nose_ship: np.ndarray                     # (n_t, n_o, 3) unit nose (body Z) of each object, ship frame
    rcs_s_dbsm: np.ndarray
    rcs_ku_dbsm: np.ndarray
    occulted_by: np.ndarray                   # int8 index into body_names, -1 = clear
    block_f: np.ndarray                       # blocked aperture fraction of the owner face
    block_loss_db: np.ndarray                 # per pass
    masked: np.ndarray                        # loss per pass above ship.block_mask_db
    body_angle_deg: np.ndarray                # (n_t, n_o, 3) angle from each body's centre
    ship_m: np.ndarray                        # (n_t, 3, 3) ship body -> ICRF
    body_dir_ship: np.ndarray                 # (n_t, 3, 3)
    body_range_km: np.ndarray                 # (n_t, 3)
    body_radius_deg: np.ndarray               # (n_t, 3) apparent radius
    body_face: np.ndarray                     # (n_t, 3) int8
    body_theta_deg: np.ndarray                # (n_t, 3)
    ship_shadow: np.ndarray                   # (n_t,) share of the solar disk hidden
    nose_rule: List[str] = field(default_factory=list)
    body_names: List[str] = field(default_factory=lambda: list(BODIES))
    rcs_file: List[str] = field(default_factory=list)   # (n_o,) model of the RCS table, "" = the class model (F)
    # (n_t, n_o) direction of the radar in the body frame (rcs_truth.aspect: nose +Z = el 0 az 0, az 90 toward +X,
    # el 90 toward +Y; user, 6 December 2026): the angles read in the RCS table of an object with a file, given for
    # information for an object of a class model with a full attitude (flown by waypoints, an RV's); NaN otherwise
    # (a class model knows the nose only: aspect_deg); None in a journal written before
    aspect_el_deg: Optional[np.ndarray] = None
    aspect_az_deg: Optional[np.ndarray] = None


@lru_cache(maxsize=64)
def _aspect_tables(cls: str, overrides_json: str) -> Tuple[np.ndarray, np.ndarray]:
    """The class's aspect tables at S and Ku (computed once per class and overrides: 181 RCS each)."""
    tgt = rm.target_for_sector({"id": "_", "target_type": cls, **json.loads(overrides_json)})
    return tgt.aspect_table_db(F_S_GHZ), tgt.aspect_table_db(F_KU_GHZ)


# ----------------------------------------------------------------------------- G4 states at any instant
def _hermite(s, h) -> tuple:
    """The cubic Hermite weights of states_at at the fraction s of a record step of h seconds (numpy scalars of one
    instant): position (r0, v0, r1, v1), then velocity x h (RT-PERF V1, 16 December 2026: computed per instant, the
    same scalar operations whatever the batch, so a batch of instants gives each instant's values to the bit)."""
    h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
    d00, d10, d01, d11 = 6 * s ** 2 - 6 * s, 3 * s ** 2 - 4 * s + 1, -6 * s ** 2 + 6 * s, 3 * s ** 2 - 2 * s
    return h00, h10 * h, h01, h11 * h, d00, d10 * h, d01, d11 * h


def states_at_many(truth: Truth, ts, rows=None) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) (n_t, n_rows, 3) of the rows (all: None) at the instants ts, NaN where a row does not exist: the
    cubic Hermite between the records, a row that appears or ends inside the step extrapolated linearly from the
    recorded end it has (G4), each instant read through truth.readable (TruthAhead past an incomplete record).
    (RT-PERF V1, 16 December 2026: the one implementation, states_at is its single instant; the weights per instant as
    numpy scalars, the element-wise operations batched, the same values to the bit whatever the batch; a row absent at
    every instant is left NaN without being interpolated, as the mask would leave it.)"""
    t = np.array([truth.readable(x) for x in np.asarray(ts, float).reshape(-1).tolist()], float)
    idx = np.arange(len(truth.ids)) if rows is None else np.asarray(rows, int).reshape(-1)
    nt, tl = len(t), truth.t_s
    r = np.full((nt, len(idx), 3), np.nan)
    v = np.full((nt, len(idx), 3), np.nan)
    t_sd = np.full(len(idx), np.inf)
    rv = getattr(truth, "rv", {})
    if rv and any(rec.get("self_destruct_time_s") is not None for rec in rv.values()):
        row_of_id = {oid: i for i, oid in enumerate(truth.ids)}     # (RV-4: self-destruction ends existence)
        q_of_row = {int(row): q for q, row in enumerate(idx)}
        for oid, rec in rv.items():
            if rec.get("self_destruct_time_s") is not None:
                q = q_of_row.get(row_of_id.get(oid))
                if q is not None:
                    t_sd[q] = float(rec["self_destruct_time_s"])
    ex = (t[:, None] >= truth.t_appear_s[idx][None, :] - 1e-9) & ~(t[:, None] >= truth.t_impact_s[idx][None, :] - 1e-9)
    ex &= ~(t[:, None] >= t_sd[None, :] - 1e-9)
    ex[:, idx == 0] = True                                         # (the ship, row 0, always)
    cols = np.flatnonzero(ex.any(axis=0))
    if not nt or not len(cols):
        return r, v
    rc = idx[cols]
    if len(tl) == 1:
        rl = np.repeat(truth.r_km[0][rc][None], nt, axis=0)
        vl = np.repeat(truth.v_kms[0][rc][None], nt, axis=0)
    else:
        k = np.clip(np.searchsorted(tl, t, side="right") - 1, 0, len(tl) - 2)
        t0, t1 = tl[k], tl[k + 1]
        h = t1 - t0
        s = (t - t0) / h
        c = np.array([_hermite(s[q], h[q]) for q in range(nt)], float).T[:, :, None, None]     # (8, n_t, 1, 1)
        ka, kb = k[:, None], k[:, None] + 1
        r0, r1 = truth.r_km[ka, rc[None, :]], truth.r_km[kb, rc[None, :]]                       # (n_t, n_c, 3)
        v0, v1 = truth.v_kms[ka, rc[None, :]], truth.v_kms[kb, rc[None, :]]
        rl = c[0] * r0 + c[1] * v0 + c[2] * r1 + c[3] * v1
        vl = (c[4] * r0 + c[5] * v0 + c[6] * r1 + c[7] * v1) / h[:, None, None]
        ok0, ok1 = np.isfinite(r0[..., 0]), np.isfinite(r1[..., 0])
        lo = (ok0 & ~ok1)[..., None]                               # (appears after the step's start: from its end)
        hi = (ok1 & ~ok0)[..., None]                               # (ends inside the step: from its start)
        rl = np.where(lo, r0 + v0 * (t - t0)[:, None, None], np.where(hi, r1 + v1 * (t - t1)[:, None, None], rl))
        vl = np.where(lo, v0, np.where(hi, v1, vl))
    exc = ex[:, cols][..., None]
    r[:, cols] = np.where(exc, rl, np.nan)
    v[:, cols] = np.where(exc, vl, np.nan)
    return r, v


def states_at(truth: Truth, t: float):
    """(r km, v km/s) of every row at t (n_rows, 3), NaN where the row does not exist (states_at_many's one instant)."""
    r, v = states_at_many(truth, [t])
    return r[0], v[0]


def _ship_m(truth: Truth, t: float) -> np.ndarray:
    t = truth.readable(t)
    return truth.attitude("ship", min(max(t, float(truth.att_t_s[0])), float(truth.att_t_s[-1])))


def ship_rate_many(truth: Truth, ts, ms=None) -> np.ndarray:
    """Angular rates (n_t, 3) of the ship (deg/s, ship frame) at the instants ts, from the recorded attitude over the
    step around each (read through truth.readable(step=True): TruthAhead at or past an incomplete record's end), the
    rate of a step computed once. ms: _ship_m(truth, t) at the instants ts when the caller has them (used where the
    step read is the instant itself). (RT-PERF V1, 16 December 2026: the one implementation, ship_rate_dps is its
    single instant; the same operations per instant, the same values to the bit.)"""
    ta = truth.att_t_s
    ts = np.asarray(ts, float).reshape(-1).tolist()
    out = np.empty((len(ts), 3))
    w_k: Dict[int, np.ndarray] = {}
    for q, t in enumerate(ts):
        t2 = truth.readable(t, step=True)
        k = int(np.clip(np.searchsorted(ta, t2, side="right") - 1, 0, len(ta) - 2))
        w_icrf = w_k.get(k)
        if w_icrf is None:
            m0, m1 = _ship_m(truth, float(ta[k])), _ship_m(truth, float(ta[k + 1]))
            w_icrf = w_k[k] = att.rotvec(m1 @ m0.T) / float(ta[k + 1] - ta[k])
        m = ms[q] if ms is not None and t2 == t else _ship_m(truth, t2)
        out[q] = np.degrees(m.T @ w_icrf)
    return out


def ship_rate_dps(truth: Truth, t: float) -> np.ndarray:
    """Angular rate of the ship (deg/s, ship frame), from the recorded attitude over the step around t."""
    return ship_rate_many(truth, [t])[0]


def array_state_many(truth: Truth, ts, rs: np.ndarray, vs: np.ndarray, ms=None) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) (n_t, 3) of the apertures at the instants ts, from the ship's own rs, vs (n_t, 3) (its centre of
    gravity): r + m d and v + m (w x d). ms: _ship_m(truth, t) at the instants ts when the caller has them.
    (RT-PERF V1, 16 December 2026: the one implementation, array_state is its single instant; the same operations
    instant by instant, the same values to the bit.)"""
    ts = np.asarray(ts, float).reshape(-1).tolist()
    if ms is None:
        ms = [_ship_m(truth, t) for t in ts]
    rate = ship_rate_many(truth, ts, ms)
    rs, vs = np.asarray(rs), np.asarray(vs)
    ra, va = np.empty((len(ts), 3)), np.empty((len(ts), 3))
    for q in range(len(ts)):
        m = ms[q]
        ra[q] = rs[q] + m @ ARRAY_KM
        va[q] = vs[q] + m @ np.cross(np.radians(rate[q]), ARRAY_KM)
    return ra, va


def array_state(truth: Truth, t: float, rs: np.ndarray, vs: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) of the apertures at t, from the ship's own (its centre of gravity) (array_state_many's one
    instant)."""
    ra, va = array_state_many(truth, [t], np.asarray(rs)[None], np.asarray(vs)[None])
    return ra[0], va[0]


GEO_CHUNK = 256                # C4: the instants of a block computed at once (memory: blocks x objects x bodies) (D)


def ship_m_many(truth: Truth, ts: np.ndarray) -> np.ndarray:
    """The ship's attitude matrices (ship -> ICRF) at the instants ts, all at once: the SLERP of the recorded steps as
    _ship_m (a jittered ship: one at a time)."""
    tr = truth
    ts = tr.readable_many(np.asarray(ts, float))
    ta = tr.att_t_s
    j = tr.att_ids.index("ship")
    if j < len(tr.att_jit) and tr.att_jit[j, :, :, 0].any():          # (a jittered ship: one at a time)
        return np.array([_ship_m(tr, float(t)) for t in ts])
    t = np.clip(ts, float(ta[0]), float(ta[-1]))
    k = np.clip(np.searchsorted(ta, t, side="right") - 1, 0, len(ta) - 2)
    q0, q1 = tr.att_q[k, j].astype(float), tr.att_q[k + 1, j].astype(float)
    u = np.clip((t - ta[k]) / (ta[k + 1] - ta[k]), 0.0, 1.0)[:, None]
    d = np.sum(q0 * q1, axis=1)
    q1 = np.where(d[:, None] < 0.0, -q1, q1)
    d = np.abs(d)
    th = np.arccos(np.clip(d, -1.0, 1.0))[:, None]
    sn = np.sin(th)
    lin = (d > 0.9995)[:, None]
    with np.errstate(invalid="ignore", divide="ignore"):
        w0 = np.where(lin, 1.0 - u, np.sin((1.0 - u) * th) / sn)
        w1 = np.where(lin, u, np.sin(u * th) / sn)
    q = w0 * q0 + w1 * q1
    q /= np.linalg.norm(q, axis=1)[:, None]
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
                     np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
                     np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], 1)


def ship_states_many(truth: Truth, ts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) (n, 3) of the ship (row 0) at the instants ts, all at once: the Hermite of states_at."""
    tl = truth.t_s
    ts = truth.readable_many(np.asarray(ts, float))
    if len(tl) == 1:
        return np.repeat(truth.r_km[0, 0][None], len(ts), 0), np.repeat(truth.v_kms[0, 0][None], len(ts), 0)
    k = np.clip(np.searchsorted(tl, ts, side="right") - 1, 0, len(tl) - 2)
    t0, t1 = tl[k], tl[k + 1]
    h = (t1 - t0)[:, None]
    s = ((ts - t0) / (t1 - t0))[:, None]
    r0, r1, v0, v1 = truth.r_km[k, 0], truth.r_km[k + 1, 0], truth.v_kms[k, 0], truth.v_kms[k + 1, 0]
    h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
    d00, d10, d01, d11 = 6 * s ** 2 - 6 * s, 3 * s ** 2 - 4 * s + 1, -6 * s ** 2 + 6 * s, 3 * s ** 2 - 2 * s
    r = h00 * r0 + h10 * h * v0 + h01 * r1 + h11 * h * v1
    v = (d00 * r0 + d10 * h * v0 + d01 * r1 + d11 * h * v1) / h
    return r, v


class _ShipAttitude:
    """The ship's attitude and apertures at the geometry's instants (C4): as truth.attitude("ship"), _ship_m and
    array_state, with the attitudes and the rate of each recorded step computed once (they were four times per
    instant): the same values."""

    def __init__(self, truth: Truth):
        self.truth = truth
        self._m: Dict[float, np.ndarray] = {}
        self._w: Dict[int, np.ndarray] = {}

    def ship_m(self, t: float) -> np.ndarray:                 # _ship_m
        ta = self.truth.att_t_s
        t = min(max(t, float(ta[0])), float(ta[-1]))
        m = self._m.get(t)
        if m is None:
            if len(self._m) > 4096:
                self._m.clear()
            m = self._m[t] = self.truth.attitude("ship", t)
        return m

    def matrix(self, t: float) -> np.ndarray:                 # truth.attitude("ship", t)
        ta = self.truth.att_t_s
        if float(ta[0]) <= t <= float(ta[-1]):
            return self.ship_m(t)
        return self.truth.attitude("ship", t)

    def array_state(self, t: float, rs: np.ndarray, vs: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        t = self.truth.readable(t, step=True)
        ta = self.truth.att_t_s
        k = int(np.clip(np.searchsorted(ta, t, side="right") - 1, 0, len(ta) - 2))
        w_icrf = self._w.get(k)
        if w_icrf is None:
            m0, m1 = self.ship_m(float(ta[k])), self.ship_m(float(ta[k + 1]))
            w_icrf = self._w[k] = att.rotvec(m1 @ m0.T) / float(ta[k + 1] - ta[k])
        m = self.ship_m(t)
        rate = np.degrees(m.T @ w_icrf)
        return rs + m @ ARRAY_KM, vs + m @ np.cross(np.radians(rate), ARRAY_KM)


# ----------------------------------------------------------------------------- G8 shadow
def _disk_overlap(rs: float, rb: float, d: float) -> float:
    """Area shared by two flat disks of radii rs, rb whose centres are d apart."""
    if d >= rs + rb:
        return 0.0
    if d <= abs(rb - rs):
        return math.pi * min(rs, rb) ** 2
    a1 = rs * rs * math.acos(max(-1.0, min(1.0, (d * d + rs * rs - rb * rb) / (2.0 * d * rs))))
    a2 = rb * rb * math.acos(max(-1.0, min(1.0, (d * d + rb * rb - rs * rs) / (2.0 * d * rb))))
    k = 0.5 * math.sqrt(max(0.0, (-d + rs + rb) * (d + rs - rb) * (d - rs + rb) * (d + rs + rb)))
    return a1 + a2 - k


def _recorded_noses(truth: Truth, ts: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """(n_t, k, 3) noses (body Z, ICRF) of the recorded attitude columns cols at the instants ts, all at once: the
    SLERP of Truth.attitude between the recorded steps (attitude.slerp, element-wise); NaN where an end is missing."""
    q = _recorded_quats(truth, ts, cols)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.stack([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], axis=-1)


def _recorded_quats(truth: Truth, ts: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """(n_t, k, 4) unit quaternions of the recorded attitude columns cols at the instants ts (see _recorded_noses),
    with the pointing jitter of the RVs (Truth.att_jit, section 9 of RV_flight_specification.md)."""
    ts = truth.readable_many(np.asarray(ts, float))
    ta = truth.att_t_s
    k = np.clip(np.searchsorted(ta, ts, side="right") - 1, 0, len(ta) - 2)
    u = np.clip((ts - ta[k]) / (ta[k + 1] - ta[k]), 0.0, 1.0)[:, None]
    q0, q1 = truth.att_q[k][:, cols], truth.att_q[k + 1][:, cols]
    d = np.einsum("tkc,tkc->tk", q0, q1)
    q1 = np.where((d < 0.0)[..., None], -q1, q1)
    d = np.abs(d)
    with np.errstate(invalid="ignore", divide="ignore"):
        lin = q0 + u[..., None] * (q1 - q0)
        lin = lin / np.sqrt(np.einsum("tkc,tkc->tk", lin, lin))[..., None]
        th = np.arccos(np.minimum(d, 1.0))
        sth = np.sin(th)
        sl = (np.sin((1.0 - u) * th)[..., None] * q0 + np.sin(u * th)[..., None] * q1) / sth[..., None]
    q = np.where((d > 0.9995)[..., None], lin, sl)
    jt = truth.att_jit
    if len(jt) and len(cols) and jt[cols, :, :, 0].any():
        tt = np.broadcast_to(np.asarray(ts, float)[:, None], q.shape[:2])
        q = kpt.apply(q, kpt.quats(jt[cols][None], tt))
    return q


def _unit(x: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return x / np.linalg.norm(x, axis=-1, keepdims=True)


def _angle_deg(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.degrees(np.arccos(np.clip(np.einsum("...i,...i->...", a, b), -1.0, 1.0)))


# ----------------------------------------------------------------------------- the geometry
def _specs(sc: dict, truth: Truth) -> List[dict]:
    """The scenario entry behind each truth row (the group's for its members; {} for the ship and for a launched RV,
    "<launcher>/RV#<k>": the class's values, its RCS offset drawn by its id)."""
    by_id = {o["id"]: o for o in sc.get("objects", [])}
    by_id.update({g["id"]: g for g in sc.get("groups", [])})
    return [{}] + [by_id[truth.group_of[i] or oid] if scn.launcher_of(oid) is None else {}
                   for i, oid in enumerate(truth.ids) if i]


def geometry_prep(sc: dict, truth: Truth) -> SimpleNamespace:
    """What the geometry needs per object, independent of the instants (class targets, aspect tables, RCS
    offsets and files, nose rules, tumble axes, attitude columns): computed once per stream (RTT-1, user 15
    December 2026: per call it was the fixed cost of a 1 s block) and passed to geometry(prep=)."""
    seed = int(sc["meta"]["seed"])
    epoch = scn.epoch(sc)
    specs = _specs(sc, truth)
    rows = list(range(1, len(truth.ids)))
    n_o = len(rows)
    names = body_names(truth.body.name)
    nb = len(names)
    radius = {b: (SUN_RADIUS_KM if b == "sun" else float(scn.bodies()[b]["radius_km"])) for b in names}

    # per object: class target, aspect tables, RCS offset, nose rule, tumble axis
    tabs, offs, rules, tumble, files = [], np.zeros(n_o), [], {}, []
    cfiles = rt.class_files()                            # (once, not per object)
    for j, i in enumerate(rows):
        cls, sp = truth.classes[i], specs[i]
        ov = json.dumps(sp.get("overrides", {}), sort_keys=True)
        tgt = rm.target_for_sector({"id": truth.ids[i], "target_type": cls, **sp.get("overrides", {})})
        tabs.append(_aspect_tables(cls, ov))
        files.append(rt.file_of(sp, cls, cfiles) or "")
        if "rcs_offset_db" in sp:
            offs[j] = float(sp["rcs_offset_db"])
        elif files[j]:                                   # a table: no class offset (F-7)
            offs[j] = 0.0
        else:
            g = np.random.default_rng(row_seed(seed, SEED_RCS, truth.ids[i]))     # by name (user, 8 Nov 2026)
            offs[j] = float(np.clip(g.standard_normal(), -RCS_TRUNC_SIGMAS, RCS_TRUNC_SIGMAS)) * tgt.rcs_spread_db
        flies = truth.ids[i] in truth.att_ids
        # a recorded attitude: flown by waypoints (its entry has them), else an RV's (step D1: attitude type thrust
        # of a standalone RV, or a launched RV), read for all the instants at once
        rule = ("waypoints" if "attitude" in sp else "rv") if flies else NOSE_RULES.get(cls, "ship")
        rules.append(rule)
        if rule == "tumble":
            g = np.random.default_rng(row_seed(seed, SEED_TUMBLE, truth.ids[i]))
            a = _unit(g.standard_normal(3))
            n0 = g.standard_normal(3)
            n0 = _unit(n0 - (n0 @ a) * a)
            tumble[j] = (a, n0, math.radians(tgt.rotation_dps))
    grid = np.arange(181.0)
    # per rule, the objects (columns) concerned; tumble axes and rates as arrays (speed with 1000+ objects, user,
    # 29 October 2026: every instant handles all the objects at once)
    rule_cols = {r: np.array([j for j, x in enumerate(rules) if x == r], int)
                 for r in ("waypoints", "rv", "relative", "inertial", "tumble")}
    tum = rule_cols["tumble"]
    tum_a = np.array([tumble[j][0] for j in tum]).reshape(-1, 3)
    tum_n0 = np.array([tumble[j][1] for j in tum]).reshape(-1, 3)
    tum_b = np.cross(tum_a, tum_n0) if len(tum) else np.zeros((0, 3))     # n0 normal to a: Rodrigues in the plane
    tum_om = np.array([tumble[j][2] for j in tum])
    tum_t0 = np.array([truth.t_appear_s[rows[j]] for j in tum])
    tab_s = np.array([tb[0] for tb in tabs]).reshape(n_o, len(grid))      # (also with no object at all)
    tab_ku = np.array([tb[1] for tb in tabs]).reshape(n_o, len(grid))
    fly_ids = [truth.ids[rows[j]] for j in rule_cols["waypoints"]]
    rv_att = np.array([truth.att_ids.index(truth.ids[rows[j]]) for j in rule_cols["rv"]], int)
    # step F: the objects read from a table, by model; their attitude source
    fcols = np.array([j for j in range(n_o) if files[j]], int)
    by_model = {m: np.flatnonzero(np.array([files[j] for j in fcols]) == m) for m in sorted(set(files) - {""})}
    f_rv = np.array([k for k, j in enumerate(fcols) if rules[j] == "rv"], int)
    f_rv_att = np.array([truth.att_ids.index(truth.ids[rows[fcols[k]]]) for k in f_rv], int)
    f_fly = [(k, truth.ids[rows[fcols[k]]]) for k, j in enumerate(fcols) if rules[j] == "waypoints"]
    # the class-model objects with a full attitude: their el / az in the body frame, for information
    acols = np.array([j for j in range(n_o) if not files[j] and rules[j] in ("waypoints", "rv")], int)
    a_rv = np.array([k for k, j in enumerate(acols) if rules[j] == "rv"], int)
    a_rv_att = np.array([truth.att_ids.index(truth.ids[rows[acols[k]]]) for k in a_rv], int)
    a_fly = [(k, truth.ids[rows[acols[k]]]) for k, j in enumerate(acols) if rules[j] == "waypoints"]
    ev_faces = np.array([opt.face_frame(p)[2] for p in opt.FACE_PHI] + [(0.0, 0.0, 1.0)])   # [-1]: no face
    return SimpleNamespace(seed=seed, epoch=epoch, specs=specs, rows=rows, n_o=n_o, names=names, nb=nb, radius=radius,
                           tabs=tabs, offs=offs, rules=rules, tumble=tumble, files=files, cfiles=cfiles, grid=grid,
                           rule_cols=rule_cols, tum=tum, tum_a=tum_a, tum_n0=tum_n0, tum_b=tum_b, tum_om=tum_om,
                           tum_t0=tum_t0, tab_s=tab_s, tab_ku=tab_ku, fly_ids=fly_ids, rv_att=rv_att, fcols=fcols,
                           by_model=by_model, f_rv=f_rv, f_rv_att=f_rv_att, f_fly=f_fly, acols=acols, a_rv=a_rv,
                           a_rv_att=a_rv_att, a_fly=a_fly, ev_faces=ev_faces)


def geometry(sc: dict, truth: Truth, times: Optional[np.ndarray] = None,
             prep: Optional[SimpleNamespace] = None) -> Geometry:
    """The geometry of a propagated scenario (sc: truth.scenario.load) at the instants times (default: the recorded
    ones); prep: geometry_prep(sc, truth) computed before (a stream's blocks), else here."""
    t_all = truth.t_s if times is None else np.asarray(times, float)
    pr = geometry_prep(sc, truth) if prep is None else prep
    n_t = len(t_all)
    (seed, epoch, specs, rows, n_o, names, nb, radius, tabs, offs, rules, tumble, files, cfiles, grid, rule_cols,
     tum, tum_a, tum_n0, tum_b, tum_om, tum_t0, tab_s, tab_ku, fly_ids, rv_att, fcols, by_model, f_rv, f_rv_att,
     f_fly, acols, a_rv, a_rv_att, a_fly, ev_faces) = (
        pr.seed, pr.epoch, pr.specs, pr.rows, pr.n_o, pr.names, pr.nb, pr.radius, pr.tabs, pr.offs, pr.rules,
        pr.tumble, pr.files, pr.cfiles, pr.grid, pr.rule_cols, pr.tum, pr.tum_a, pr.tum_n0, pr.tum_b, pr.tum_om,
        pr.tum_t0, pr.tab_s, pr.tab_ku, pr.fly_ids, pr.rv_att, pr.fcols, pr.by_model, pr.f_rv, pr.f_rv_att, pr.f_fly,
        pr.acols, pr.a_rv, pr.a_rv_att, pr.a_fly, pr.ev_faces)
    tum_t0 = np.array([truth.t_appear_s[rows[j]] for j in tum])   # (the appearance times are set at the spawn: read
                                                                   # each call, not kept in prep)

    shp = (n_t, n_o)
    out = {k: np.full(shp, np.nan) for k in ("range_km", "range_rate_mps", "theta_deg", "u", "v", "aspect_deg",
                                              "rcs_s_dbsm", "rcs_ku_dbsm", "block_f", "block_loss_db",
                                              "aspect_el_deg", "aspect_az_deg")}
    exists = np.zeros(shp, bool)
    dir_ship = np.full(shp + (3,), np.nan)
    nose_sh = np.full(shp + (3,), np.nan)
    face = -np.ones(shp, np.int8)
    occ = -np.ones(shp, np.int8)
    masked = np.zeros(shp, bool)
    b_ang = np.full(shp + (nb,), np.nan)
    ship_m = np.full((n_t, 3, 3), np.nan)
    b_dir = np.full((n_t, nb, 3), np.nan)
    b_rng = np.full((n_t, nb), np.nan)
    b_rad = np.full((n_t, nb), np.nan)
    b_face = -np.ones((n_t, nb), np.int8)
    b_th = np.full((n_t, nb), np.nan)
    shadow = np.zeros(n_t)

    # C4 (user, 8 November 2026): the instants by blocks of GEO_CHUNK, each block in two passes: what stays scalar
    # (states, the ship's attitude and apertures, the ephemerides, the shadow) instant by instant, then every object
    # of every instant of the block at once (the same element-wise formulas as one instant at a time)
    ship_at = _ShipAttitude(truth)
    n_rows = len(truth.ids)
    radii = np.array([radius[b] for b in names])
    for a0 in range(0, n_t, GEO_CHUNK):
        ts = t_all[a0:a0 + GEO_CHUNK]
        nt = len(ts)
        sl = slice(a0, a0 + nt)
        R, V = np.empty((nt, n_rows, 3)), np.empty((nt, n_rows, 3))
        RA, VA = np.empty((nt, 3)), np.empty((nt, 3))
        BPOS, BU = np.empty((nt, nb, 3)), np.empty((nt, nb, 3))
        for q, t in enumerate(ts):
            it = a0 + q
            r, v = states_at(truth, float(t))
            R[q], V[q] = r, v
            rs, vs = r[0], v[0]
            m = ship_at.matrix(float(t))
            ship_m[it] = m
            RA[q], VA[q] = ship_at.array_state(float(t), rs, vs)
            # bodies, ship-centred (ICRF axes)
            T = eph.centuries_tt(epoch, float(t))
            geo_at = {b: eph.body_icrf_km(b, T) for b in names}
            ship_geo = geo_at[truth.body.name] + RA[q]
            bpos = np.array([geo_at[b] - ship_geo for b in names])
            bd = np.linalg.norm(bpos, axis=1)
            bu = bpos / bd[:, None]
            BPOS[q], BU[q] = bpos, bu
            b_rng[it] = bd
            b_rad[it] = np.degrees(np.arcsin(np.minimum(1.0, radii / bd)))
            rsun = math.radians(b_rad[it, 0])
            hid = sum(_disk_overlap(rsun, math.radians(b_rad[it, k]),
                                    math.radians(float(_angle_deg(bu[0], bu[k])))) for k in range(1, nb))
            shadow[it] = min(1.0, hid / (math.pi * rsun * rsun))
        M = ship_m[sl]
        b_dir[sl] = np.matmul(BU, M)
        fo, w, _, _ = opt.face_of(b_dir[sl, :, 0], b_dir[sl, :, 1], b_dir[sl, :, 2])
        b_face[sl] = fo
        b_th[sl] = np.where(fo >= 0, np.degrees(np.arccos(np.clip(w, 0.0, 1.0))), np.nan)

        ro, vo = R[:, rows], V[:, rows]                           # (nt, n_o, 3)
        ex = np.isfinite(ro[..., 0])
        exists[sl] = ex
        if not ex.any():
            continue
        los = ro - RA[:, None, :]                                 # apertures -> object, ICRF
        rng_km = np.linalg.norm(los, axis=2)
        lu = los / rng_km[..., None]
        out["range_km"][sl] = rng_km
        out["range_rate_mps"][sl] = 1e3 * np.einsum("tij,tij->ti", lu, vo - VA[:, None, :])
        ds = np.matmul(lu, M)                                    # ship frame
        dir_ship[sl] = ds
        fo, w, uu, vv = opt.face_of(ds[..., 0], ds[..., 1], ds[..., 2])
        fo = np.where(ex, fo, -1).astype(np.int8)
        face[sl] = fo
        out["theta_deg"][sl] = np.where(fo >= 0, np.degrees(np.arccos(np.clip(w, 0.0, 1.0))), np.nan)
        out["u"][sl], out["v"][sl] = np.where(fo >= 0, uu, np.nan), np.where(fo >= 0, vv, np.nan)
        # G5 noses (ICRF) and G6 aspect / RCS, all the objects at once (by nose rule)
        nose = -lu.copy()                                      # default rule: nose on the ship
        cols = rule_cols["relative"]
        nose[:, cols] = vo[:, cols] - V[:, None, 0]
        cols = rule_cols["inertial"]
        nose[:, cols] = vo[:, cols]
        if len(tum):
            ang = tum_om[None, :] * (ts[:, None] - tum_t0[None, :])
            nose[:, tum] = tum_n0[None] * np.cos(ang)[..., None] + tum_b[None] * np.sin(ang)[..., None]
        for j, oid in zip(rule_cols["waypoints"], fly_ids):
            for q in np.flatnonzero(ex[:, j]):
                mo = truth.attitude(oid, float(ts[q]))
                nose[q, j] = mo[:, 2] if mo is not None else -lu[q, j]
        if len(rv_att):
            nose[:, rule_cols["rv"]] = _recorded_noses(truth, ts, rv_att)   # (NaN before it exists: on the ship)
        with np.errstate(invalid="ignore"):
            weak = ~(np.linalg.norm(nose, axis=2) > 1e-12)       # no velocity: nose on the ship
        nose[weak] = -lu[weak]
        nose[~ex] = np.nan
        un = _unit(nose)
        asp = _angle_deg(un, -lu)
        nose_sh[sl] = np.matmul(un, M)
        out["aspect_deg"][sl] = asp
        # the tables on the 1-degree grid 0..180: linear interpolation as np.interp, every object at once
        qe, e = np.nonzero(ex)
        a_e = np.clip(asp[qe, e], 0.0, grid[-1])
        k0 = np.minimum(np.floor(a_e).astype(int), len(grid) - 2)
        fr = a_e - k0
        out["rcs_s_dbsm"][a0 + qe, e] = tab_s[e, k0] + fr * (tab_s[e, k0 + 1] - tab_s[e, k0]) + offs[e]
        out["rcs_ku_dbsm"][a0 + qe, e] = tab_ku[e, k0] + fr * (tab_ku[e, k0 + 1] - tab_ku[e, k0]) + offs[e]
        if len(fcols):                                   # step F: the calculator's tables
            _table_rcs(truth, ts, sl, fcols, by_model, f_rv, f_rv_att, f_fly, un[:, fcols], lu[:, fcols],
                       ex[:, fcols], fo[:, fcols], M, ev_faces, offs, out)
        if len(acols):
            mats = _body_mats(truth, ts, un[:, acols], a_rv, a_rv_att, a_fly, ex[:, acols])
            to_radar = -lu[:, acols]
            el, az, _psi = rt.aspect(mats, to_radar, _frame_of_nose(to_radar)[..., 0])
            _put_el_az(out, sl, acols, el, az, ex[:, acols])
        # G7 occultation by the bodies but the Sun (segment ship -> object against each sphere)
        oc = occ[sl]
        for k in range(1, nb):
            c = BPOS[:, k]
            sk = np.clip(np.einsum("tij,tj->ti", los, c) / (rng_km * rng_km), 0.0, 1.0)
            dmin = np.linalg.norm(los * sk[..., None] - c[:, None, :], axis=2)
            hit = ex & (dmin < radius[names[k]]) & (oc < 0)
            oc[hit] = k
        # G7 structure of the owner face
        bf, bl, mk = out["block_f"][sl], out["block_loss_db"][sl], masked[sl]
        for k in range(len(opt.FACE_PHI)):
            sel = fo == k
            if sel.any():
                f, _ = env.blockage(k, ds[sel], "S")
                bf[sel] = f
                loss = env.block_loss_db(f)
                bl[sel] = loss
                mk[sel] = loss > env.BLOCK_MASK_DB
        ba = _angle_deg(lu[:, :, None, :], BU[:, None, :, :])
        ba[~ex] = np.nan
        b_ang[sl] = ba

    return Geometry(t_s=t_all, ids=[truth.ids[i] for i in rows], classes=[truth.classes[i] for i in rows],
                    f_s_ghz=F_S_GHZ, f_ku_ghz=F_KU_GHZ, rcs_offset_db=offs, exists=exists,
                    dir_ship=dir_ship, nose_ship=nose_sh, face=face, occulted_by=occ, masked=masked, body_angle_deg=b_ang,
                    ship_m=ship_m, body_dir_ship=b_dir, body_range_km=b_rng, body_radius_deg=b_rad, body_face=b_face,
                    body_theta_deg=b_th, ship_shadow=shadow, nose_rule=rules, body_names=names, rcs_file=files,
                    **out)


def _frame_of_nose(nose: np.ndarray) -> np.ndarray:
    """(..., 3, 3) body -> ICRF of a body known by its nose only (unit, ICRF): Z the nose, X normal to it and to the
    ICRF Z (the ICRF X when the nose is along Z), Y = Z x X."""
    ref = np.where((np.abs(nose[..., 2]) > 0.999)[..., None], np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]))
    x = _unit(np.cross(ref, nose))
    return np.stack([x, np.cross(nose, x), nose], axis=-1)


def _body_mats(truth, ts, un, rv_k, rv_att, fly, ex) -> np.ndarray:
    """(n_t, k, 3, 3) body -> ICRF of k objects: their recorded attitude (RVs rv_k: truth attitude columns rv_att;
    fly: (column, id) flown by waypoints), else the frame of their nose un (_frame_of_nose)."""
    mats = _frame_of_nose(np.where(np.isfinite(un), un, np.array([0.0, 0.0, 1.0])))
    if len(rv_k):
        q = _recorded_quats(truth, ts, rv_att)
        ok = np.isfinite(q[..., 0])
        mk = _quats_to_matrices(np.where(ok[..., None], q, np.array([1.0, 0, 0, 0])).reshape(-1, 4))
        mk = mk.reshape(q.shape[:2] + (3, 3))
        sub = mats[:, rv_k]
        sub[ok] = mk[ok]
        mats[:, rv_k] = sub
    for k, oid in fly:
        for t_i in np.flatnonzero(ex[:, k]):
            mo = truth.attitude(oid, float(ts[t_i]))
            if mo is not None:
                mats[t_i, k] = mo
    return mats


def _put_el_az(out, sl, cols, el, az, ex) -> None:
    """el / az (n_t, k) of the columns cols into out[...][sl], NaN where the object does not exist."""
    out["aspect_el_deg"][sl, cols] = np.where(ex, el, np.nan)
    out["aspect_az_deg"][sl, cols] = np.where(ex, az, np.nan)


def _table_rcs(truth, ts, sl, fcols, by_model, f_rv, f_rv_att, f_fly, un, lu, ex, fo, M, ev_faces, offs, out):
    """RCS S and Ku of the objects fcols read from their tables (step F, see G6) into out[...][sl], with the el / az
    read."""
    mats = _body_mats(truth, ts, un, f_rv, f_rv_att, f_fly, ex)
    to_radar = -lu
    ev = np.einsum("tij,tkj->tki", M, ev_faces[fo.astype(int)])          # the owner face's e_v, ICRF
    ev = _unit(ev - np.einsum("tki,tki->tk", ev, to_radar)[..., None] * to_radar)
    el, az, psi = rt.aspect(mats, to_radar, ev)
    _put_el_az(out, sl, fcols, el, az, ex)
    for model, ks in by_model.items():
        tab = rt.table(model)
        sel = ex[:, ks]
        qe, kk = np.nonzero(sel)
        cols = fcols[ks[kk]]
        e_, a_, p_ = el[qe, ks[kk]], az[qe, ks[kk]], psi[qe, ks[kk]]
        out["rcs_s_dbsm"][sl][qe, cols] = tab.dbsm("S", F_S_GHZ, e_, a_, p_) + offs[cols]
        out["rcs_ku_dbsm"][sl][qe, cols] = tab.dbsm("Ku", F_KU_GHZ, e_, a_, p_) + offs[cols]


# ----------------------------------------------------------------------------- the scenario editor's geometry
SHADOW_SAMPLES = 120           # preview: the ship's shadow on at most this many instants, held between them (D)
_SHADOW: Dict[tuple, np.ndarray] = {}   # the last preview's shadow samples, by the ship's path


def _quats_to_matrices(q: np.ndarray) -> np.ndarray:
    """(n, 4) unit Hamilton quaternions [w, x, y, z] -> (n, 3, 3) (radar/rf/frames.quat_to_matrix)."""
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
                     np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
                     np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)


class _AtInstant:
    """A field of the preview's geometry computed at one recorded instant when read (g.rcs_s_dbsm[k, j]): the
    full geometry() of that instant, kept (LazyGeometry)."""

    def __init__(self, owner: "LazyGeometry", name: str):
        self.owner, self.name = owner, name

    def __getitem__(self, key):
        k = key[0] if isinstance(key, tuple) else key
        rest = key[1:] if isinstance(key, tuple) else ()
        if isinstance(k, (int, np.integer)):
            return getattr(self.owner.at(int(k)), self.name)[0][rest] if rest else getattr(self.owner.at(int(k)), self.name)[0]
        ks = np.arange(len(self.owner.t_s))[k]
        out = np.stack([getattr(self.owner.at(int(i)), self.name)[0] for i in np.atleast_1d(ks)])
        return out[(slice(None),) + rest] if rest else out

    @property
    def shape(self):
        return (len(self.owner.t_s), len(self.owner.ids))


@dataclass
class LazyGeometry(Geometry):
    """The geometry of a preview (sim/preview, the scenario editor, user 8 November 2026): the kinematics at every
    recorded instant at once (range, range rate, direction in the ship frame, existence, the ship's attitude; from the
    apertures as geometry(), their rotation speed left out), the radar's fields (faces, aspect, RCS, occultation,
    blockage, noses, the bodies) at one instant when read (_AtInstant), the ship's shadow on SHADOW_SAMPLES instants."""
    sc: dict = field(default_factory=dict)
    truth: Optional[Truth] = None
    _one: Dict[int, Geometry] = field(default_factory=dict)
    _shadow: Optional[np.ndarray] = None

    def at(self, k: int) -> Geometry:
        g = self._one.get(k)
        if g is None:
            if len(self._one) > 64:
                self._one.clear()
            g = self._one[k] = geometry(self.sc, self.truth, self.t_s[k:k + 1])
        return g

    def __getattribute__(self, name):
        if name == "ship_shadow":
            sh = object.__getattribute__(self, "_shadow")
            if sh is None:
                sh = object.__getattribute__(self, "_shadow_now")()
                object.__setattr__(self, "_shadow", sh)
            return sh
        return object.__getattribute__(self, name)

    def _shadow_now(self) -> np.ndarray:
        t = self.t_s
        if not len(t):
            return np.zeros(0)
        ks = np.unique(np.linspace(0, len(t) - 1, min(len(t), SHADOW_SAMPLES)).round().astype(int))
        tr = self.truth                                # kept while the ship's path is the same (an object's edit:
        key = (tr.body.name, str(self.sc["meta"].get("epoch_utc")),       # 46 ms per node drag event otherwise)
               t[ks].tobytes(), tr.r_km[ks, 0].tobytes())
        sub = _SHADOW.get(key)
        if sub is None:
            sub = geometry({**self.sc, "objects": [], "groups": []}, _ship_only(tr), t[ks]).ship_shadow
            _SHADOW.clear()
            _SHADOW[key] = sub
        return sub[np.clip(np.searchsorted(ks, np.arange(len(t)), side="right") - 1, 0, len(ks) - 1)]


def _ship_only(truth: Truth) -> Truth:
    """The truth reduced to the ship's row (the shadow reads only it)."""
    return replace(truth, ids=truth.ids[:1], classes=truth.classes[:1], r_km=truth.r_km[:, :1],
                   v_kms=truth.v_kms[:, :1], t_appear_s=truth.t_appear_s[:1], t_impact_s=truth.t_impact_s[:1],
                   t_pn_start_s=truth.t_pn_start_s[:1], miss_km=truth.miss_km[:1], group_of=truth.group_of[:1])


def lazy_geometry(sc: dict, truth: Truth) -> LazyGeometry:
    """The preview's geometry (LazyGeometry)."""
    t = truth.t_s
    n_t = len(t)
    rows = list(range(1, len(truth.ids)))
    ship_j = truth.att_ids.index("ship") if "ship" in truth.att_ids else None
    q = truth.att_q[:n_t, ship_j] if ship_j is not None else np.tile([1.0, 0.0, 0.0, 0.0], (n_t, 1))
    q = np.where(np.isfinite(q), q, [1.0, 0.0, 0.0, 0.0])
    m = _quats_to_matrices(q / np.linalg.norm(q, axis=1, keepdims=True))          # ship -> ICRF per instant
    rs, vs = truth.r_km[:, 0], truth.v_kms[:, 0]
    ra = rs + np.einsum("kij,j->ki", m, ARRAY_KM)
    ro, vo = truth.r_km[:, rows], truth.v_kms[:, rows]
    los = ro - ra[:, None]
    rng = np.linalg.norm(los, axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        lu = los / rng[..., None]
        rate = 1e3 * np.einsum("kij,kij->ki", lu, vo - vs[:, None])
    dir_ship = np.einsum("kij,kjl->kil", lu, m)                                    # ship frame
    shp = (n_t, len(rows))
    nan = np.full(shp, np.nan)
    names = body_names(truth.body.name)
    g = LazyGeometry(t_s=t, ids=[truth.ids[i] for i in rows], classes=[truth.classes[i] for i in rows],
                     f_s_ghz=F_S_GHZ, f_ku_ghz=F_KU_GHZ, rcs_offset_db=np.zeros(len(rows)),
                     exists=np.isfinite(ro[..., 0]), range_km=rng, range_rate_mps=rate, dir_ship=dir_ship,
                     face=None, theta_deg=None, u=nan, v=nan, aspect_deg=None, nose_ship=None, rcs_s_dbsm=None,
                     rcs_ku_dbsm=None, occulted_by=None, block_f=None, block_loss_db=None, masked=None,
                     body_angle_deg=None, ship_m=m, body_dir_ship=None, body_range_km=None, body_radius_deg=None,
                     body_face=None, body_theta_deg=None, ship_shadow=None, body_names=names, sc=sc, truth=truth,
                     rcs_file=[rt.file_of(sp, truth.classes[i], cf) or "" for cf in (rt.class_files(),)
                               for i, sp in enumerate(_specs(sc, truth)) if i])
    for name in ("face", "theta_deg", "aspect_deg", "aspect_el_deg", "aspect_az_deg", "nose_ship", "rcs_s_dbsm", "rcs_ku_dbsm", "occulted_by",
                 "block_f", "block_loss_db", "masked", "body_angle_deg", "body_dir_ship", "body_range_km",
                 "body_radius_deg", "body_face", "body_theta_deg", "u", "v"):
        object.__setattr__(g, name, _AtInstant(g, name))
    return g
