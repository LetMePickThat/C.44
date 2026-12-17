#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEAMS -- the shape of the search beams the arrays really transmit, for the Radar Mission Player (RMPv2 R5-min,
decision M20, the user, 10 December 2026). No GUI: the view draws what this module gives.

Only the search looks are beams of the engine in the MVP (the confirmations, initiations and track updates are a
reserved load without a direction until R3, E1; the calibration has no direction): only they are drawn.

A beam is a truncated cone, in the ship frame:
  base    the real radiating aperture of the look on its face: the octagon of the TRSA tiles (S and Ku share the
          face), or, for a partition dwell, the sub-aperture of the look (half or quadrant; the look's rank q in its
          dwell gives which one: q = 0 the sub-aperture of radar/rf/antenna.subaperture, then mirrored; the engine does
          not say which part transmits which pointing: a display convention);
  opening the real -3 dB TX beamwidth of the look's waveform at its frequency, along u and v of the face (the full
          face's, or the sub-aperture's two cuts), centred on the pointing in direction cosines: the scan broadening
          (1 / cos theta in the scan plane only) is in the geometry itself;
  length  the farthest asked range of the volumes the look serves (user, 10 December 2026, option B): its own volume's,
          and that of every volume its volume relieves (the plan's result "relief": the relieved volume has no search
          of its own, its need met by the relievers' looks) when the pointing falls in the relieved cells.
Side k of the base (angle psi_k in the face plane, along e_u then e_v) joins the edge of the beam at the same psi_k in
(u, v): base_k + r d_k, d_k the unit direction of (u0 + du/2 cos psi_k, v0 + dv/2 sin psi_k). The width at range r
is thus the aperture plus the divergence (the near field, a few metres up to D^2 / lambda, not drawn apart).
"""
from __future__ import annotations

import functools
import math
from typing import Dict, Optional, Tuple

import numpy as np

from radar.rf import environment as env
from radar.plan import optimizer as opt
from radar.rf import radar_model as rm
from infra.params import P

from .schedule import parse_plan_ref

SIDES = int(P.get("tool.loop.beam_sides"))                  # M20: sides of a beam's section
PSI = 2.0 * math.pi * np.arange(SIDES) / SIDES
_KINDS: Tuple[Optional[str], ...] = (None, "half_h", "half_v", "quarter")
_SIGNS = {None: ((1, 1),), "half_h": ((1, 1), (-1, -1)), "half_v": ((1, 1), (-1, -1)),
          "quarter": ((1, 1), (-1, 1), (-1, -1), (1, -1))}
_N_SUB = np.array([len(_SIGNS[k]) for k in _KINDS], np.int64)


def _hull(pts: np.ndarray) -> np.ndarray:
    """Convex hull of 2D points, counter-clockwise (monotone chain)."""
    p = sorted(set(map(tuple, np.round(pts, 9).tolist())))

    def half(seq):
        out = []
        for q in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (q[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0])) <= 0.0:
                out.pop()
            out.append(q)
        return out
    lo, hi = half(p), half(p[::-1])
    return np.array(lo[:-1] + hi[:-1], float)


def _radius(poly: np.ndarray, c: np.ndarray, psi: np.ndarray) -> np.ndarray:
    """Distance from c (inside the convex polygon poly) to its edge along each angle psi."""
    a = poly
    e = np.roll(poly, -1, axis=0) - a
    w = a - c
    out = np.empty(len(psi))
    for i, s in enumerate(psi):
        d = (math.cos(s), math.sin(s))
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den        # along the ray
            g = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den              # along the edge
        ok = np.isfinite(t) & (t > 0.0) & (g >= -1e-9) & (g <= 1.0 + 1e-9)
        out[i] = float(t[ok].min())
    return out


@functools.lru_cache(maxsize=None)
def aperture_outline(kind: Optional[str], q: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    """(centre (2,), edge points (SIDES, 2)) in metres in the face plane (x along e_u, y along e_v, from the face's
    aperture centre) of the TRSA tiles radiating: the whole face (kind None) or the sub-aperture of rank q."""
    rows = rm.TRSA_ROWS
    pitch = rm.TRSA_SIDE_M + rm.TRSA_GAP_M
    cen = np.array([((i - (n - 1) / 2.0) * pitch, (r - (len(rows) - 1) / 2.0) * pitch)
                    for r, n in enumerate(rows) for i in range(n)])
    sx, sy = _SIGNS[kind][int(q) % len(_SIGNS[kind])]
    x, y = sx * cen[:, 0], sy * cen[:, 1]
    sel = {None: np.ones(len(cen), bool), "half_h": y > 0, "half_v": x > 0, "quarter": (x > 0) & (y > 0)}[kind]
    tiles = cen[sel]
    h = rm.TRSA_SIDE_M / 2.0
    corners = np.vstack([tiles + np.array([dx, dy]) for dx in (-h, h) for dy in (-h, h)])
    poly = _hull(corners)
    c = tiles.mean(axis=0)
    rho = _radius(poly, c, PSI)
    return c, c + rho[:, None] * np.c_[np.cos(PSI), np.sin(PSI)]


_RINGS = np.zeros((len(_KINDS), 4, SIDES, 2))                       # (kind, rank, side, x / y) metres
for _a, _kd in enumerate(_KINDS):
    for _r in range(4):
        _RINGS[_a, _r] = aperture_outline(_kd, _r)[1]


def confirmation_cones(face: np.ndarray, dirs: np.ndarray, hpbw_deg: np.ndarray, rng_km: np.ndarray):
    """The beams of confirmation looks (user, 11 December 2026: drawn as the search beams, up to the plot they
    confirm): the whole face's aperture, the look's -3 dB width (hpbw_deg: on its axis, the scan broadening
    included, so taken back to the face's direction cosines), centred on its direction, to rng_km. Same format as
    BeamShapes.shapes: (base (n, SIDES, 3) metres, unit directions (n, SIDES, 3), range km (n,), face (n,))."""
    face = np.asarray(face, np.int64)
    n = len(face)
    if n == 0:
        z = np.zeros((0, SIDES, 3))
        return z, z.copy(), np.zeros(0), face
    n_f = len(env.face_phis())
    frames = np.array([np.array(env.face_frame(k)) for k in range(n_f)])[face]
    centre = np.array([env.array_centre_m(k) for k in range(n_f)])[face]
    nn, eu, ev = frames[:, 0], frames[:, 1], frames[:, 2]
    d0 = np.asarray(dirs, float).reshape(-1, 3)
    d0 = d0 / np.linalg.norm(d0, axis=1, keepdims=True)
    cos_t = np.clip(np.sum(d0 * nn, axis=1), 1e-3, 1.0)
    du = np.radians(np.asarray(hpbw_deg, float)) * cos_t               # (direction cosines, as BeamShapes)
    u = np.sum(d0 * eu, axis=1)[:, None] + 0.5 * du[:, None] * np.cos(PSI)[None, :]
    v = np.sum(d0 * ev, axis=1)[:, None] + 0.5 * du[:, None] * np.sin(PSI)[None, :]
    r2 = u * u + v * v
    k = np.where(r2 > 0.9999, np.sqrt(0.9999 / np.maximum(r2, 1e-300)), 1.0)
    u, v = u * k, v * k
    w = np.sqrt(np.maximum(0.0, 1.0 - u * u - v * v))
    d = u[..., None] * eu[:, None, :] + v[..., None] * ev[:, None, :] + w[..., None] * nn[:, None, :]
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    ring = _RINGS[_KINDS.index(None), 0]                                 # the whole face
    base = centre[:, None, :] + ring[None, :, 0:1] * eu[:, None, :] + ring[None, :, 1:2] * ev[:, None, :]
    return base, d, np.asarray(rng_km, float), face


@functools.lru_cache(maxsize=None)
def _face_geom() -> Tuple[np.ndarray, np.ndarray]:
    """(frames (faces, 3, 3): n, e_u, e_v; aperture centres (faces, 3) metres), ship frame."""
    n_f = len(env.face_phis())
    return (np.array([np.array(env.face_frame(k)) for k in range(n_f)]),
            np.array([env.array_centre_m(k) for k in range(n_f)]))


def polygons(face: np.ndarray, du: np.ndarray, dv: np.ndarray, kind: np.ndarray, sub: np.ndarray, uv: np.ndarray):
    """The beams of looks given by their few numbers (BeamShapes.params: face, opening du / dv in direction cosines,
    outline kind and sub-aperture rank, (u, v) of the pointing on its face): (base (n, SIDES, 3) metres from the
    aperture station in the ship frame, unit directions (n, SIDES, 3)). Row by row: the same floats whatever the
    looks computed together (the engine process sends the numbers, the display expands them: RT-PERF P3)."""
    frames, centre = _face_geom()
    face = np.asarray(face, np.int64)
    du, dv = np.asarray(du, float), np.asarray(dv, float)
    uv = np.asarray(uv, float).reshape(-1, 2)
    fr = frames[face]                                               # (n, 3, 3): n, e_u, e_v
    nn, eu, ev = fr[:, 0], fr[:, 1], fr[:, 2]
    u = uv[:, 0:1] + 0.5 * du[:, None] * np.cos(PSI)[None, :]
    v = uv[:, 1:2] + 0.5 * dv[:, None] * np.sin(PSI)[None, :]
    r2 = u * u + v * v
    k = np.where(r2 > 0.9999, np.sqrt(0.9999 / np.maximum(r2, 1e-300)), 1.0)   # (beyond the face's horizon)
    u, v = u * k, v * k
    w = np.sqrt(np.maximum(0.0, 1.0 - u * u - v * v))
    d = u[..., None] * eu[:, None, :] + v[..., None] * ev[:, None, :] + w[..., None] * nn[:, None, :]
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    ring = _RINGS[np.asarray(kind, np.int64), np.asarray(sub, np.int64)]   # (n, SIDES, 2)
    base = centre[face][:, None, :] + ring[..., 0:1] * eu[:, None, :] + ring[..., 1:2] * ev[:, None, :]
    return base, d


class BeamShapes:
    """The beams of one engine's pointings (its scheduler's p_uv, p_freq, p_ref, its plans and its face per
    pointing)."""

    def __init__(self, engine):
        self.s = engine.sched
        self.p_face = np.asarray(engine.p_face, np.int64)
        secs = {sc["id"]: sc for sc in engine.mission.get("sectors", [])}
        self._range = {sid: float(sc.get("range_km", 0.0)) for sid, sc in secs.items()}
        rl = (getattr(engine, "inputs", None) and engine.inputs.plan.get("result", {}).get("relief")) or {}
        self._relief = [(str(vid), [str(b) for b in (r.get("by") or [])], r["code"])
                        for vid, r in rl.items() if r.get("code") and str(vid) in self._range]
        self._frames, self._centre_m = _face_geom()                 # (faces, 3, 3), (faces, 3)
        self._cut: Dict[str, Tuple[float, float, Optional[str], float]] = {}
        n_p = len(self.s.p_ref)
        self._du = np.full(n_p, np.nan)
        self._dv = np.zeros(n_p)
        self._rng = np.zeros(n_p)
        self._kind = np.zeros(n_p, np.int64)

    def _beam(self, ref: str, f_ghz: float) -> Tuple[float, float, Optional[str], float]:
        """(du, dv, sub-aperture kind, range km) of a plan reference "<sector>:<bin>" at f_ghz."""
        key = f"{ref}@{f_ghz!r}"
        g = self._cut.get(key)
        if g is None:
            sid, ib = parse_plan_ref(ref)
            wf = self.s.plans[sid]["wf"][ib]
            kind = rm.tx_subaperture(wf)
            k = rm.lambda_m(f_ghz) / rm.ARRAY_ENVELOPE_M
            if kind is None:
                du = dv = rm._pattern(f_ghz).tx.hpbw * k
            else:
                sa = rm.subaperture(wf.band, kind)
                du, dv = sa.hpbw_u * k, sa.hpbw_v * k
            g = (float(du), float(dv), kind, self._range.get(sid, 0.0))
            self._cut[key] = g
        return g

    def _known(self, p: np.ndarray) -> None:
        """The per-pointing (du, dv, outline kind, range) of the pointings p not met yet; the range: the farthest of
        the volumes the pointing serves (its own, and those its volume relieves where it falls in their cells)."""
        new = np.unique(p[np.isnan(self._du[p])])
        if len(new) == 0:
            return
        for i in new.tolist():
            du, dv, kind, rng = self._beam(self.s.p_ref[i], float(self.s.p_freq[i]))
            self._du[i], self._dv[i], self._rng[i] = du, dv, rng
            self._kind[i] = _KINDS.index(kind)
        if self._relief:
            d = np.array([self.s.p_dir_t[i] for i in new.tolist()], float)
            phi = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
            eps = np.degrees(np.arcsin(np.clip(d[:, 2] / np.linalg.norm(d, axis=1), -1.0, 1.0)))
            own = [self.s.sector_ids[int(self.s.p_sector[i])] for i in new.tolist()]
            for vid, by, code in self._relief:
                serves = np.array([o in by for o in own])
                if not serves.any():
                    continue
                inside = serves & opt.relief_cells(code, phi, eps)
                self._rng[new[inside]] = np.maximum(self._rng[new[inside]], self._range[vid])

    def shapes(self, p: np.ndarray, q: np.ndarray, uv: Optional[np.ndarray] = None):
        """For looks at pointings p of ranks q in their dwells: (base (n, SIDES, 3) metres from the aperture station
        in the ship frame, unit directions (n, SIDES, 3), range km (n,), face (n,)). uv: the (u, v) each look was
        really transmitted at on its face (gap A, the pointing turned with the ship); None: the planned ones."""
        p = np.asarray(p, np.int64)
        n = len(p)
        if n == 0:
            z = np.zeros((0, SIDES, 3))
            return z, z.copy(), np.zeros(0), np.zeros(0, np.int64)
        face, du, dv, kind, sub, uv, rng = self.params(p, q, uv)
        base, d = polygons(face, du, dv, kind, sub, uv)
        return base, d, rng, face

    def params(self, p: np.ndarray, q: np.ndarray, uv: Optional[np.ndarray] = None):
        """The few numbers of each look's beam (polygons expands them): (face (n,), du (n,), dv (n,), outline kind
        (n,), sub-aperture rank (n,), (u, v) (n, 2), range km (n,)); p, q, uv as shapes."""
        p = np.asarray(p, np.int64)
        q = np.asarray(q, np.int64)
        self._known(p)
        face = self.p_face[p]
        du, dv, rng, kind = self._du[p], self._dv[p], self._rng[p], self._kind[p]
        uv = self.s.p_uv[p] if uv is None else np.asarray(uv, float).reshape(-1, 2)
        return face, du, dv, kind, q % _N_SUB[kind], uv, rng
