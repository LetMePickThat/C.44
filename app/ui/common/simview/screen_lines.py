"""Screen-space line helpers (pure numpy): occlusion by a body, camera axes, the coast reuse test, dashes and arrowheads.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import math
from typing import Optional, Tuple
import numpy as np
from ui.common.simview.constants import ARROW_DEG, COAST_DV_TOL_KMS, SCREEN_MARGIN


def _occluded(pts: np.ndarray, eye: np.ndarray, discs: list) -> Tuple[np.ndarray, np.ndarray]:
    """Which points are hidden from eye by a sphere of discs (centre, radius): (mask, distance from eye to the first
    surface on the way to each point, its own distance when none)."""
    d = np.asarray(pts, float) - eye
    dist = np.linalg.norm(d, axis=-1)
    u = d / np.maximum(dist, 1e-300)[..., None]
    entry = dist.copy()
    for c, rad in discs:
        m = np.asarray(c, float) - eye
        along = u @ m
        h2 = rad * rad - (m @ m - along * along)
        first = along - np.sqrt(np.maximum(h2, 0.0))
        hit = (h2 > 0.0) & (first > 0.0) & (first < entry)
        entry = np.where(hit, first, entry)
    return entry < dist, entry


def _cam_axes(cam, size) -> Tuple[np.ndarray, np.ndarray, float]:
    """The camera's position, its axes (rows: right, up, forward) and the world length of one pixel at unit depth."""
    pos = np.asarray(cam.GetPosition(), float)
    fwd = np.asarray(cam.GetDirectionOfProjection(), float)
    up = np.asarray(cam.GetViewUp(), float)
    up = up - (up @ fwd) * fwd
    up /= max(float(np.linalg.norm(up)), 1e-12)
    k = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(size[1], 1)
    return pos, np.array([np.cross(fwd, up), up, fwd]), k


def _coast_reuse(path: np.ndarray, t0: float, h: float, t: float, n: int, r: np.ndarray, v: np.ndarray
                 ) -> Optional[np.ndarray]:
    """The free falls of r, v at t over n steps of h read on a propagation from t0 (path (m, rows, 3) on steps of h):
    three-point (quadratic) interpolation, each row moved to start exactly at r; None when a row's velocity at t
    differs from the propagation's by more than COAST_DV_TOL_KMS (a burn since t0) or its position by more than
    1 km, or a row has a state the propagation has not (propagated again)."""
    m = len(path)

    def at(tau: np.ndarray):
        sv = (np.asarray(tau, float) - t0) / h
        k = np.clip(np.rint(sv).astype(np.int64), 1, m - 2)
        x = (sv - k)[:, None, None]
        p0, p1, p2 = path[k - 1], path[k], path[k + 1]
        pos = p0 * (x * (x - 1.0) / 2.0) + p1 * (1.0 - x * x) + p2 * (x * (x + 1.0) / 2.0)
        vel = (p0 * (2.0 * x - 1.0) / 2.0 - 2.0 * x * p1 + p2 * (2.0 * x + 1.0) / 2.0) / h
        return pos, vel
    p_t, v_t = at(np.array([t]))
    p_t, v_t = p_t[0], v_t[0]
    ok = np.isfinite(r[:, 0]) & np.isfinite(v[:, 0])
    if not np.isfinite(p_t[ok]).all() or np.isfinite(p_t[~ok]).any():
        return None
    if ok.any() and (np.max(np.linalg.norm(v_t[ok] - v[ok], axis=1)) > COAST_DV_TOL_KMS
                     or np.max(np.linalg.norm(p_t[ok] - r[ok], axis=1)) > 1.0):
        return None
    out = at(t + h * np.arange(n + 1))[0]
    out[:, ok] += (r[ok] - p_t[ok])[None]
    out[0, ok] = r[ok]
    return out


def _dashes(pts: np.ndarray, counts: np.ndarray, rgb: np.ndarray, cam, size, on_px: float, off_px: float):
    """Polylines (pts in order, counts points each, rgb per point) cut into dashes of on_px every on_px + off_px on
    screen (user, 30 October 2026), each polyline's dashes counted from its start; the parts out of the view (beyond
    SCREEN_MARGIN, behind the near plane) left out: (points, VTK lines, rgb per point), two points per dash."""
    pos, axes, k = _cam_axes(cam, size)
    q = (np.asarray(pts, float) - pos) @ axes.T                          # camera axes: x right, y up, z depth
    pid = np.repeat(np.arange(len(counts)), counts)
    i0 = np.flatnonzero(pid[:-1] == pid[1:])
    a, b, sp = q[i0], q[i0 + 1], pid[i0]
    t0, t1 = np.zeros(len(i0)), np.ones(len(i0))
    keep = np.ones(len(i0), bool)
    tx, ty = SCREEN_MARGIN * 0.5 * size[0] * k, SCREEN_MARGIN * 0.5 * size[1] * k
    zn = 1e-6 * cam.GetDistance()                     # (not the clipping range: stale before a render)
    for f in (lambda p: p[:, 2] - zn, lambda p: tx * p[:, 2] - p[:, 0], lambda p: tx * p[:, 2] + p[:, 0],
              lambda p: ty * p[:, 2] - p[:, 1], lambda p: ty * p[:, 2] + p[:, 1]):
        fa, fb = f(a), f(b)
        keep &= ~((fa < 0) & (fb < 0))
        with np.errstate(divide="ignore", invalid="ignore"):
            tc = fa / (fa - fb)
        t0 = np.where((fa < 0) & (fb >= 0), np.maximum(t0, tc), t0)
        t1 = np.where((fb < 0) & (fa >= 0), np.minimum(t1, tc), t1)
    keep &= t1 > t0
    p0, p1 = a + t0[:, None] * (b - a), a + t1[:, None] * (b - a)
    z0, z1 = np.where(keep, p0[:, 2], 1.0), np.where(keep, p1[:, 2], 1.0)   # (kept: in front of the camera)
    s0, s1 = p0[:, :2] / z0[:, None] / k, p1[:, :2] / z1[:, None] / k     # px
    ln = np.where(keep, np.linalg.norm(s1 - s0, axis=1), 0.0)
    if not len(ln):
        return np.zeros((0, 3)), None, np.zeros((0, 3))
    base = np.cumsum(ln) - ln
    first = np.r_[True, sp[1:] != sp[:-1]]
    start = base - base[first][np.cumsum(first) - 1]                     # px along its polyline from its start
    per = on_px + off_px
    jmin = np.floor((start - on_px) / per).astype(np.int64) + 1
    jmax = np.ceil((start + ln) / per).astype(np.int64) - 1
    n = np.where(keep & (ln > 0), np.maximum(jmax - jmin + 1, 0), 0)
    if not n.sum():
        return np.zeros((0, 3)), None, np.zeros((0, 3))
    seg = np.repeat(np.arange(len(n)), n)
    j = jmin[seg] + np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
    sa = np.clip(j * per - start[seg], 0.0, ln[seg]) / ln[seg]
    sb = np.clip(j * per + on_px - start[seg], 0.0, ln[seg]) / ln[seg]

    def at(s):                                                           # screen share -> point (perspective)
        t = s * z0[seg] / ((1.0 - s) * z1[seg] + s * z0[seg])
        return pos + (p0[seg] + t[:, None] * (p1[seg] - p0[seg])) @ axes

    out = np.empty((2 * len(seg), 3))
    out[0::2], out[1::2] = at(sa), at(sb)
    return out, _pairs_seq(len(seg)), np.repeat(np.asarray(rgb)[i0][seg], 2, axis=0)


def _pairs_seq(n: int) -> np.ndarray:
    """Lines of segment j from point 2j to point 2j + 1."""
    return np.column_stack([np.full(n, 2), 2 * np.arange(n), 2 * np.arange(n) + 1]).ravel()


def _arrowheads(tips: np.ndarray, back: np.ndarray, rgb: np.ndarray, cam, size, px: float):
    """Two wings of px on screen at each tip, ARROW_DEG from the shaft coming from back, in the screen's plane."""
    pos, axes, k = _cam_axes(cam, size)
    tips, back = np.asarray(tips, float), np.asarray(back, float)
    view = tips - pos
    depth = view @ axes[2]
    ok = depth > 0
    vv = view / np.maximum(np.linalg.norm(view, axis=1), 1e-300)[:, None]
    d = tips - back
    d = d - np.sum(d * vv, axis=1)[:, None] * vv
    dn = np.linalg.norm(d, axis=1)
    ok &= dn > 0
    d = d / np.maximum(dn, 1e-300)[:, None]
    side = np.cross(d, vv)
    ln = (px * k * depth)[:, None]
    c, s = math.cos(math.radians(ARROW_DEG)), math.sin(math.radians(ARROW_DEG))
    tips, d, side, ln, rgb = tips[ok], d[ok], side[ok], ln[ok], np.asarray(rgb)[ok]
    out = np.empty((4 * len(tips), 3))
    out[0::4], out[1::4] = tips, tips - ln * (c * d + s * side)
    out[2::4], out[3::4] = tips, tips - ln * (c * d - s * side)
    return out, _pairs_seq(2 * len(tips)), np.repeat(rgb, 4, axis=0).astype(np.uint8)
