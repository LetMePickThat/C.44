#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
POINTING -- the pointings of the play follow their volumes while the ship turns (radar skeleton gap A,
Documentation/radar/Radar_skeleton_gap_analysis.md; framing A1-A6 accepted by the user on 10 December 2026).

The plan gives each search pointing as a direction in the SHIP frame of its instant (radar/rf/frames.resolve: the
navigation snapshot of the mission). A volume tied to the ship keeps it. A volume in another frame (inertial,
equatorial, rtn, velocity, limb) is fixed in that frame, not in the ship: the radar keeps the pointing in the volume's
frame (d_vol = M0 d_plan, M0 the matrix ship -> volume frame of the plan's instant) and turns it back into the ship
frame at its transmit instant t with its own navigation (A1):

    d(t) = M(t_k)^T d_vol - (w x M(t_k)^T d_vol) (t - t_k)

t_k the start of the slice of tool.loop.repoint_step_s holding t (the navigation read once per slice), w the ship's
angular rate of that message (ship frame): the rotation inside the slice to first order. When the simulator gives its
navigation for many instants at once (RadarInputs.nav_many: the attitude, position and velocity), every look is
turned EXACTLY at its own instant instead (d(t) = R(t)^T A(t)^T d_vol, R ship -> ICRF, A ICRF -> the volume's frame
from the orbit for rtn / velocity / limb), all at once: more accurate and ~50 x cheaper (TEST_MOON_RV_ATTACK: 14 ms per scenario
second by slices). The radar never computes where a body is: the navigation is the simulator's (RadarInputs.nav).

A2: the waveform stays the planned one (the transmit time was reserved for it); the SNR takes the true scan angle on
the face (radar.loop.outcome: the scan factor h(theta) at the look's direction). The beam width follows: hpbw0 cos(theta0) /
cos(theta).
A3: a pointing turned beyond the scan limit of its face (band, frequency) is not transmitted: it is LOST BY ROTATION,
counted per face. RT-5 ([D] #40 of Realtime_pointing_model.md section 11, 13 December 2026): hand_over() gives it to
the face of the smallest scan angle when that face's scan limit holds it (the receiving face's load not checked:
gap B). A pointing laid at another attitude (a hot update of the plan) carries its direction in its volume's frame
(turn(..., d_vol=)), so it is turned from the attitude it was laid at.
A5: a limb volume follows the rotation of its frame; its elevation offset (the limb's depression with the altitude)
stays the plan's until the next plan.
"""
from __future__ import annotations

import math
from typing import Callable, Dict, Optional, Sequence, Tuple

import numpy as np

from radar.rf import frames
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from infra.params import P

REPOINT_STEP_S = float(P.get("tool.loop.repoint_step_s"))
BANDS = ("S", "Ku")
_CACHE_MAX = 4096                        # slices of navigation kept (the steps go forward: the oldest dropped)


def face_normals() -> np.ndarray:
    """(4, 3) the boresight of each face in the ship frame (as radar.loop.fastsched builds the pointings)."""
    return np.array([np.array(mo.face_frame(p)[0], float) for p in mo.FACE_PHI])


class Pointer:
    """The pointings of one plan turned with the navigation. sector_ids: the scheduler's sector order (the index the
    looks carry); mission: the kept mission, unresolved (its sectors' "frame", its global navigation snapshot)."""

    def __init__(self, mission: dict, nav: Callable[[float], dict], sector_ids: Sequence[str],
                 step_s: float = REPOINT_STEP_S, nav_many: Optional[Callable] = None):
        g = mission.get("global", {}) or {}
        secs = {s.get("id"): s for s in mission.get("sectors", [])}
        nav0 = None
        self.step_s = float(step_s)
        self.nav = nav
        self.nav_many = nav_many
        self._secs: Dict[int, dict] = {}
        self._m0: Dict[int, np.ndarray] = {}
        for i, sid in enumerate(sector_ids):
            sec = secs.get(sid)
            if sec is None or sec.get("frame", "ship") == "ship":
                continue
            if nav0 is None:
                nav0 = frames.parse_nav(g.get("nav") or None)          # (the plan's snapshot; none: identity)
            m0, _off = frames.sector_matrix(sec, nav0)
            if m0 is None:
                continue
            self._secs[i], self._m0[i] = sec, np.asarray(m0, float)
        self.active = bool(self._secs)
        self._ix = np.full(max(len(sector_ids), 1), -1, np.int64)     # sector index -> row of the active ones
        for r, i in enumerate(sorted(self._secs)):
            self._ix[i] = r
        self._order = sorted(self._secs)
        self._m0_stack = np.array([self._m0[i] for i in self._order]) if self.active else np.zeros((0, 3, 3))
        self._slices: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}
        # per active volume: its frame kind and, for a frame fixed in the sky, A (ICRF -> volume frame)
        self._kind = [self._secs[i].get("frame", "ship") for i in self._order]
        self._kind_arr = np.array(self._kind, object)   # (RT-PERF P7: the frame kind per active row, on arrays)
        self._a_const = np.array([self._m0[i] @ nav0.r_si.T if self._kind[r] in ("inertial", "equatorial")
                                  else np.eye(3) for r, i in enumerate(self._order)]) if self.active else \
            np.zeros((0, 3, 3))
        self._normals = face_normals()
        self._cos_lim: Dict[Tuple[int, float], float] = {}

    # ------------------------------------------------------------------------------------------------- navigation
    def _slice(self, k: int) -> Tuple[np.ndarray, np.ndarray]:
        """(matrices ship -> volume frame of the active volumes (n, 3, 3), w rad/s ship frame) at t = k step."""
        got = self._slices.get(k)
        if got is not None:
            return got
        msg = self.nav(k * self.step_s) or {}
        nav = frames.parse_nav([msg] if msg.get("q_ship_to_icrf") is not None else None)
        mats = np.array([frames.sector_matrix(self._secs[i], nav)[0] for i in self._order], float)
        w = np.radians(np.asarray(msg.get("w_ship_dps", (0.0, 0.0, 0.0)), float))
        if len(self._slices) >= _CACHE_MAX:
            for old in sorted(self._slices)[:_CACHE_MAX // 2]:
                del self._slices[old]
        self._slices[k] = (mats, w)
        return mats, w

    def cos_limit(self, band: int, f_ghz: float) -> float:
        key = (int(band), round(float(f_ghz), 6))
        c = self._cos_lim.get(key)
        if c is None:
            c = math.cos(math.radians(rm.BANDS[BANDS[int(band)]].scan_limit_deg(float(f_ghz))))
            self._cos_lim[key] = c
        return c

    def _cos_limits(self, band, f_ghz) -> np.ndarray:
        """cos_limit of each (band, frequency) pair (RT-PERF P7, 17 December 2026): cos_limit called once per distinct
        pair, in the order of their first appearance (its cache filled as the former per-look loop filled it), the
        values scattered back: the same floats."""
        band = np.asarray(band, np.int64).reshape(-1)
        f_ghz = np.asarray(f_ghz, float).reshape(-1)
        if not len(band):
            return np.zeros(0)
        pairs = np.empty(len(band), dtype=[("b", np.int64), ("f", np.float64)])
        pairs["b"], pairs["f"] = band, f_ghz
        _u, first, inv = np.unique(pairs, return_index=True, return_inverse=True)
        inv = np.asarray(inv).reshape(-1)
        vals = np.empty(len(first))
        for k in np.argsort(first, kind="stable").tolist():
            j = int(first[k])
            vals[k] = self.cos_limit(int(band[j]), float(f_ghz[j]))
        return vals[inv]

    # ------------------------------------------------------------------------------------------------- the looks
    def turn(self, ts: np.ndarray, sec_ix: np.ndarray, d_plan: np.ndarray, face: np.ndarray, band: np.ndarray,
             f_ghz: np.ndarray, d_vol: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """For looks at instants ts of the sectors sec_ix (scheduler index), planned directions d_plan (n, 3, ship
        frame of the plan), on faces face, bands band (0 S, 1 Ku), frequencies f_ghz: (directions (n, 3) ship frame
        at ts, cos of the scan angle on the face (n,), lost by rotation (n,) bool). Ship-tied volumes unchanged.
        d_vol (RT-5): (n, 3) the looks' directions in their volume's frame where known (laid at another attitude),
        NaN rows: M0 d_plan as before."""
        ts = np.asarray(ts, float)
        d = np.array(d_plan, float).reshape(-1, 3)
        face = np.asarray(face, np.int64)
        n = len(ts)
        lost = np.zeros(n, bool)
        if self.active and n:
            sec_ix = np.asarray(sec_ix, np.int64)
            row = np.where((sec_ix >= 0) & (sec_ix < len(self._ix)), self._ix[np.clip(sec_ix, 0, len(self._ix) - 1)],
                           -1)
            act = row >= 0
            got = self.nav_many(ts[act]) if (act.any() and self.nav_many is not None) else None
            if got is not None:                             # every look at its own instant (exact)
                rot, r_km, v_kms = (np.asarray(x, float) for x in got)
                r = row[act]
                a = self._a_const[r].copy()
                for kind in set(self._kind) - {"inertial", "equatorial"}:
                    sel = self._kind_arr[r] == kind
                    if sel.any():
                        rr, vv = r_km[sel], v_kms[sel]
                        h = np.cross(rr, vv)
                        a[sel] = (_axes_many(h, rr) if kind == "rtn" else _axes_many(h, vv) if kind == "velocity"
                                  else _axes_many(rr, vv))
                m_t = np.einsum("nij,njk->nik", a, rot)               # ship -> volume frame at t
                dv = self._dvol(r, d[act], d_vol, act)
                db = np.einsum("nji,nj->ni", m_t, dv)
                d[act] = db / np.linalg.norm(db, axis=1, keepdims=True)
            elif act.any():
                k = np.floor(ts[act] / self.step_s).astype(np.int64)
                ks, inv = np.unique(k, return_inverse=True)
                got = [self._slice(int(kk)) for kk in ks.tolist()]
                mats = np.array([m for m, _w in got])                  # (slices, active volumes, 3, 3)
                ws = np.array([w for _m, w in got])                    # (slices, 3)
                r = row[act]
                dv = self._dvol(r, d[act], d_vol, act)
                m_t = mats[inv, r]                                     # (n, 3, 3) ship -> volume at t_k
                db = np.einsum("nji,nj->ni", m_t, dv)                  # M^T d_vol
                dt = ts[act] - ks[inv] * self.step_s
                db = db - np.cross(ws[inv], db) * dt[:, None]
                db = db / np.linalg.norm(db, axis=1, keepdims=True)
                # (a volume whose frame has not moved since the plan keeps its planned direction bit for bit)
                still = np.all(m_t == self._m0_stack[r], axis=(1, 2)) & np.all(ws[inv] == 0.0, axis=1)
                if d_vol is not None:                                  # (laid at another attitude: always turned)
                    still &= np.isnan(np.asarray(d_vol, float)[act][:, 0])
                d[np.flatnonzero(act)[~still]] = db[~still]
        cos_t = np.einsum("ni,ni->n", d, self._normals[face]) if n else np.zeros(0)
        if self.active and n:
            band = np.asarray(band, np.int64)
            f_ghz = np.asarray(f_ghz, float)
            lim = self._cos_limits(band, f_ghz) if n else np.zeros(0)
            lost = act & (cos_t < lim - 1e-12)
        return d, cos_t, lost

    def _dvol(self, r: np.ndarray, d_act: np.ndarray, d_vol: Optional[np.ndarray], act: np.ndarray) -> np.ndarray:
        """The looks' directions in their volume's frame: M0 d_plan, or the one each carries (RT-5, d_vol rows not NaN)."""
        dv = np.einsum("nij,nj->ni", self._m0_stack[r], d_act)
        if d_vol is not None:
            given = np.asarray(d_vol, float).reshape(-1, 3)[act]
            ok = ~np.isnan(given[:, 0])
            if ok.any():
                dv[ok] = given[ok]
        return dv

    def vol_dirs(self, sec_ix: np.ndarray, d_plan: np.ndarray) -> np.ndarray:
        """(RT-5) (n, 3) directions d_plan (ship frame of this Pointer's plan) in their volume's frame (M0 d_plan);
        NaN rows for the volumes tied to the ship (never turned)."""
        d = np.asarray(d_plan, float).reshape(-1, 3)
        out = np.full(d.shape, np.nan)
        if not self.active or not len(d):
            return out
        sec_ix = np.asarray(sec_ix, np.int64)
        row = np.where((sec_ix >= 0) & (sec_ix < len(self._ix)), self._ix[np.clip(sec_ix, 0, len(self._ix) - 1)], -1)
        act = row >= 0
        if act.any():
            out[act] = np.einsum("nij,nj->ni", self._m0_stack[row[act]], d[act])
        return out

    def hand_over(self, d: np.ndarray, face: np.ndarray, band: np.ndarray, f_ghz: np.ndarray,
                  lost: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """RT-5 ([D] #40, gap A3): the looks lost by rotation given to the face of the smallest scan angle (largest
        cos) at their transmit instant when that face's scan limit (band, frequency) holds them: (face (n,), cos of
        the scan angle on it (n,), handed over (n,) bool); the others unchanged (still lost)."""
        face = np.array(face, np.int64)
        d = np.asarray(d, float).reshape(-1, 3)
        cos_t = np.einsum("ni,ni->n", d, self._normals[face]) if len(face) else np.zeros(0)
        handed = np.zeros(len(face), bool)
        j = np.flatnonzero(lost)
        if not len(j):
            return face, cos_t, handed
        c_all = d[j] @ self._normals.T                                 # (m, 4)
        lim = self._cos_limits(np.asarray(band)[j], np.asarray(f_ghz)[j])
        c_ok = np.where(c_all >= lim[:, None] - 1e-12, c_all, -np.inf)
        best = np.argmax(c_ok, axis=1)
        ok = np.isfinite(c_ok[np.arange(len(j)), best]) & (best != face[j])
        jj = j[ok]
        face[jj] = best[ok]
        cos_t[jj] = c_all[ok, best[ok]]
        handed[jj] = True
        return face, cos_t, handed

    def planned_cos(self, d_plan: np.ndarray, face: np.ndarray) -> np.ndarray:
        """cos of the planned scan angle of directions d_plan (n, 3) on faces face (n,)."""
        d = np.asarray(d_plan, float).reshape(-1, 3)
        return np.einsum("ni,ni->n", d, self._normals[np.asarray(face, np.int64)])


def _axes_many(z: np.ndarray, x_hint: np.ndarray) -> np.ndarray:
    """radar.rf.frames._axes on rows: (n, 3, 3) matrices ICRF -> frame (rows X, Y, Z), Z along z, X = x_hint made
    orthogonal to Z."""
    z = z / np.linalg.norm(z, axis=1, keepdims=True)
    x = x_hint - np.sum(x_hint * z, axis=1, keepdims=True) * z
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    return np.stack([x, np.cross(z, x), z], axis=1)


_FACE_FR = np.array([np.array(mo.face_frame(p), float) for p in mo.FACE_PHI])     # (4, 3, 3): n, e_u, e_v


def uv_on_face(d: np.ndarray, face: np.ndarray) -> np.ndarray:
    """(n, 2) direction cosines (u, v) of directions d (n, 3, ship frame) on faces face (n,)."""
    f = _FACE_FR[np.asarray(face, np.int64)]                # (RT-PERF P7: the face frames built once, the same values)
    d = np.asarray(d, float).reshape(-1, 3)
    return np.stack([np.einsum("ni,ni->n", d, f[:, 1]), np.einsum("ni,ni->n", d, f[:, 2])], axis=1)
