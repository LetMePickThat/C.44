#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCAN ORDER -- the real search pointings of a volume on a face and the order they are served in (roadmap step 4.3 bis,
validated by the user on 25 October 2026).

  - Pointings: the hexagonal lattice of the sector's search plan in the face's direction cosines (u, v) (spacing
    beam_spacing_hpbw x the transmit beamwidth: the beam has a constant width in (u, v), its widening with the scan
    is exact there), kept where the sector, the face, the scan limit and the unblinded sky are.
  - Frame-to-frame shift of the lattice (step 2.3 grid dithering): a cycle of 3 shifts 0, (a + b)/3, 2(a + b)/3 of the
    lattice basis a, b, which fill the hexagonal cell.
  - Order: bit-reversed Morton (2D van der Corput): the first 4^k pointings fall one in each of the 4^k sub-squares of
    the volume, at every scale -- the coverage is uniform from the start of the frame, so a frame stretched or cut by
    the priority shedding degrades uniformly. Ties by pointing number. Changing the pointing costs nothing with the
    digital true time delay, so no locality is sought.
  - Each pointing lasts the transmit time of the waveform of its scan bin in the plan (shortened pulse); a multibeam
    dwell serves the next positions_per_dwell pointings of the order at once.
  - Outputs: pointings, frame duration, uniformity of the coverage at 10 / 25 / 50 % of the frame (share of the coarse
    5 x 5 cells of the volume already visited, against the ideal), pointing changes per second and mean step between
    two pointings (inputs of step 4.4).
The RADARv5 scan visualizer (PSCLB) was read for ideas only: its prefix-uniform principle is kept, not its grid nor
its locality bias.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from infra.params import P

_T = "tool.scanorder."
N_SHIFTS = int(P.get(_T + "n_shifts"))
COARSE_CELLS = int(P.get(_T + "coarse_cells"))
FRACTIONS = tuple(P.get(_T + "uniformity_fractions"))
MORTON_BITS = 16


# LIGHT lever 5 (spec 8.6, user 11 December 2026): the face coordinates and the lattices of the scan order kept per
# process; both are pure functions of their inputs (bit-identical), so every planner takes them
_UV: Dict[tuple, Tuple[np.ndarray, np.ndarray]] = {}
_LATTICES: Dict[tuple, np.ndarray] = {}
_LATTICES_MAX = 512


def face_uv(sph: "mo.Sphere", k: int) -> Tuple[np.ndarray, np.ndarray]:
    """(u, v) of every raster cell in the frame of face k (direction = u e_u + v e_v + w n); kept per raster."""
    key = (sph.n_phi, sph.n_eps, float(sph.phi[0, 0]), float(sph.eps[0, 0]), int(k))
    got = _UV.get(key)
    if got is None:
        u, v = _face_uv(sph, k)
        u.setflags(write=False)
        v.setflags(write=False)
        got = _UV[key] = (u, v)
    return got


def _lattice_kept(sel: np.ndarray, uu: np.ndarray, vv: np.ndarray, d: float, shift: int, r_max: float,
                  face_key: tuple) -> np.ndarray:
    """lattice() of the scan order, kept per (selection, face raster, spacing, shift, scan limit)."""
    import hashlib
    key = (hashlib.blake2b(np.packbits(sel).tobytes(), digest_size=16).digest(), sel.shape, face_key,
           float(d), int(shift), float(r_max))
    got = _LATTICES.get(key)
    if got is None:
        if len(_LATTICES) >= _LATTICES_MAX:
            _LATTICES.clear()
        got = lattice(sel, uu, vv, d, shift, r_max)
        got.setflags(write=False)
        _LATTICES[key] = got
    return got


def _face_uv(sph: "mo.Sphere", k: int) -> Tuple[np.ndarray, np.ndarray]:
    n, eu, ev = mo.face_frame(mo.FACE_PHI[k])
    p, e = np.radians(sph.phi), np.radians(sph.eps)
    dx, dy, dz = np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)
    return dx * eu[0] + dy * eu[1], dx * ev[0] + dy * ev[1] + dz * ev[2]


def lattice(sel: np.ndarray, uu: np.ndarray, vv: np.ndarray, d: float, shift: int, r_max: float,
            cells: bool = False):
    """Points (N, 2) of the hexagonal lattice of spacing d, shifted by shift/3 (a + b), inside the cells sel (an
    occupancy grid in (u, v) of step d/4 built from the raster cells). r_max = sin(scan limit): a point of a square
    still occupied but beyond it (up to ~0.3 deg) is moved radially onto |(u, v)| = r_max, every point kept (B1-f,
    V6.53.5, user 8 December 2026: nothing is playable beyond the scan limit). cells=True (B1, V6.53.4: the plan's
    class count): also the flat index in sel's array of one raster cell of each point's occupancy square."""
    us, vs = uu[sel], vv[sel]
    if us.size == 0:
        return (np.zeros((0, 2)), np.zeros(0, dtype=np.int64)) if cells else np.zeros((0, 2))
    if _njit is not None:                      # (RT-PERF, 15 December 2026: compiled, the same steps and values)
        a, b = np.array([d, 0.0]), np.array([d / 2.0, d * math.sqrt(3.0) / 2.0])
        off = (shift % N_SHIFTS) / N_SHIFTS * (a + b)
        p, idx = _lattice_nb(np.ascontiguousarray(us, dtype=np.float64), np.ascontiguousarray(vs, dtype=np.float64),
                             np.flatnonzero(sel).astype(np.int64), float(d), float(b[0]), float(b[1]),
                             float(off[0]), float(off[1]))
        if len(p):
            r = np.hypot(p[:, 0], p[:, 1])
            out_ = r > r_max
            if out_.any():
                p[out_] *= (r_max / r[out_])[:, None]
        return (p, idx) if cells else p
    step = d / 4.0
    occ = dict(zip(zip(np.floor(us / step).astype(int).tolist(), np.floor(vs / step).astype(int).tolist()),
                   np.flatnonzero(sel).tolist()))
    a, b = np.array([d, 0.0]), np.array([d / 2.0, d * math.sqrt(3.0) / 2.0])
    off = (shift % N_SHIFTS) / N_SHIFTS * (a + b)
    jmin, jmax = int(math.floor(vs.min() / b[1])) - 1, int(math.ceil(vs.max() / b[1])) + 1
    pts, idx = [], []
    for j in range(jmin, jmax + 1):
        y = j * b[1] + off[1]
        x0 = j * b[0] + off[0]
        imin = int(math.floor((us.min() - x0) / d)) - 1
        imax = int(math.ceil((us.max() - x0) / d)) + 1
        for i in range(imin, imax + 1):
            x = x0 + i * d
            c = occ.get((int(math.floor(x / step)), int(math.floor(y / step))))
            if c is not None:
                pts.append((x, y))
                idx.append(c)
    p = np.array(pts) if pts else np.zeros((0, 2))
    if len(p):
        r = np.hypot(p[:, 0], p[:, 1])
        out_ = r > r_max
        if out_.any():
            p[out_] *= (r_max / r[out_])[:, None]
    return (p, np.array(idx, dtype=np.int64)) if cells else p


try:
    from numba import njit as _njit
except ImportError:                            # (the Python loop then)
    _njit = None

if _njit is not None:
    @_njit(cache=True)
    def _lattice_nb(us, vs, flat, d, b0, b1, off0, off1):
        """lattice()'s occupancy grid and point loop: a cell index per occupied (u, v) square of step d / 4 (the
        last cell of the square wins, as the dict there), the points of rows j and columns i in the same order."""
        step = d / 4.0
        occ = dict()
        for n in range(len(us)):
            kx = np.int64(math.floor(us[n] / step))
            ky = np.int64(math.floor(vs[n] / step))
            occ[(kx, ky)] = flat[n]
        umin, umax, vmin, vmax = us.min(), us.max(), vs.min(), vs.max()
        jmin, jmax = int(math.floor(vmin / b1)) - 1, int(math.ceil(vmax / b1)) + 1
        xs = []
        ys = []
        idx = []
        for j in range(jmin, jmax + 1):
            y = j * b1 + off1
            x0 = j * b0 + off0
            imin = int(math.floor((umin - x0) / d)) - 1
            imax = int(math.ceil((umax - x0) / d)) + 1
            ky = np.int64(math.floor(y / step))
            for i in range(imin, imax + 1):
                x = x0 + i * d
                c = occ.get((np.int64(math.floor(x / step)), ky), np.int64(-1))
                if c >= 0:
                    xs.append(x)
                    ys.append(y)
                    idx.append(c)
        p = np.zeros((len(xs), 2))
        out = np.zeros(len(xs), dtype=np.int64)
        for n in range(len(xs)):
            p[n, 0] = xs[n]
            p[n, 1] = ys[n]
            out[n] = idx[n]
        return p, out


def pointing_theta_deg(pts: np.ndarray) -> np.ndarray:
    """Scan angle (deg) of lattice points (u, v)."""
    return np.degrees(np.arcsin(np.clip(np.hypot(pts[:, 0], pts[:, 1]), 0.0, 1.0)))


def pointing_bins(theta_deg: np.ndarray, lim_deg: float, bin_deg: float, nb: int) -> np.ndarray:
    """1-deg scan bin of each pointing: floor(theta / bin), a pointing on the scan limit (B1-f) in the last bin INSIDE
    the cone, [lim - bin, lim] (V6.53.6, user 8 December 2026: a bin beyond the limit made a 75-80 deg report group,
    judged at 76 deg, out of Ku reach: no confirmation mode on TEST_MOON_RV_ATTACK S01), whatever the round-off."""
    last = min(nb, max(1, int(math.ceil(lim_deg / bin_deg - 1e-9)))) - 1
    return np.minimum((theta_deg / bin_deg).astype(int), last)


def _spread(x: np.ndarray) -> np.ndarray:
    """Spread the MORTON_BITS low bits of x to the even bit positions."""
    x = x.astype(np.uint64) & np.uint64((1 << MORTON_BITS) - 1)
    for s, m in ((8, 0x00FF00FF), (4, 0x0F0F0F0F), (2, 0x33333333), (1, 0x55555555)):
        x = (x | (x << np.uint64(s))) & np.uint64(m)
    return x


def order_bitrev_morton(pts: np.ndarray, d: Optional[float] = None) -> np.ndarray:
    """Indices of the pointings in bit-reversed Morton order (ties by index). The points are binned on square cells
    of the volume's bounding square, 2^L per side, 2^L the largest power of two below the extent over the point
    spacing d (estimated as
    sqrt(area / N) when not given): the Morton code of the cell, bits reversed, puts the coarse halvings first."""
    n = len(pts)
    if n == 0:
        return np.zeros(0, dtype=int)
    lo = pts.min(axis=0)
    ext = np.ptp(pts, axis=0)
    span = max(float(ext.max()), 1e-12)
    if d is None:
        d = math.sqrt(max(float(ext[0]) * float(ext[1]), span * 1e-6) / n)
    # cells no finer than the spacing: every bit of the cell code then splits the points evenly
    lev = int(min(MORTON_BITS, max(1, math.floor(math.log2(span / max(d, 1e-12) + 1.0)))))
    side = 1 << lev
    q = np.minimum(((pts - lo) / span * side).astype(np.int64), side - 1)
    code = _spread(q[:, 0]) | (_spread(q[:, 1]) << np.uint64(1))
    rev = np.zeros(n, dtype=np.uint64)
    c = code.copy()
    for _ in range(2 * lev):
        rev = (rev << np.uint64(1)) | (c & np.uint64(1))
        c = c >> np.uint64(1)
    return np.lexsort((np.arange(n), rev))


def uniformity(pts: np.ndarray, order: np.ndarray) -> Dict[str, float]:
    """Share of the coarse cells (COARSE_CELLS^2 over the volume, the non-empty ones) visited after each fraction of
    the frame, over the ideal min(1, fraction x N / cells)."""
    n = len(pts)
    if n == 0:
        return {}
    lo, span = pts.min(axis=0), np.maximum(np.ptp(pts, axis=0), 1e-12)
    cell = np.minimum(((pts - lo) / span * COARSE_CELLS).astype(int), COARSE_CELLS - 1)
    cid = cell[:, 0] * COARSE_CELLS + cell[:, 1]
    n_cells = len(np.unique(cid))
    out = {}
    for f in FRACTIONS:
        m = max(1, int(round(f * n)))
        seen = len(np.unique(cid[order[:m]]))
        out[f"{int(round(100 * f))}%"] = seen / min(n_cells, m)
    return out


def mean_step_deg(pts: np.ndarray, order: np.ndarray) -> float:
    """Mean distance between two consecutive pointings, as an angle near boresight (input of step 4.4)."""
    if len(order) < 2:
        return 0.0
    d = np.hypot(*np.diff(pts[order], axis=0).T)
    return float(np.degrees(np.mean(d)))


def _bin_time(r: dict) -> List[Tuple[float, float, float, int]]:
    """(theta_lo, theta_hi, transmit time per position, positions per dwell) of the plan's scan bins: its 1-deg bins
    with their own shortened pulse (scan_tx_by_bin, the plan's time fraction; user, 7 December 2026), a bin without a
    waveform taking the one below it; a result without them (computed before): the 5-deg report bins (wf_by_bin)."""
    fine = r.get("scan_tx_by_bin")
    if fine:
        out, last = [], None
        w_deg = float(mo.THETA_BIN_DEG)
        for i, x in enumerate(fine):
            last = x if x is not None else last
            if last is not None:
                out.append((i * w_deg, (i + 1) * w_deg, float(last[0]), int(round(max(1.0, float(last[1]))))))
        return out
    out = []
    for b in r.get("wf_by_bin", []):
        w = b["wf"]
        cpd = max(1.0, float(w.get("positions_per_dwell", 1.0)))
        t = w["n_pulses"] * w["tau_us"] * 1e-6 * float(b.get("pulse_scale", 1.0)) / cpd
        out.append((b["theta_lo_deg"], b["theta_hi_deg"], t, int(round(cpd))))
    return out


def sector_scan(sec: dict, r: dict, sph: "mo.Sphere", sky: Optional[dict], shift: int = 0,
                keep: Optional[np.ndarray] = None, m: Optional[np.ndarray] = None) -> Dict[int, dict]:
    """Pointings of an optimised sector per face (the frame of shift `shift`), in scan order, with their transmit times
    and the multibeam grouping, and the metrics of the order. keep, m (RT-5): the volume's keep share and mask when
    already known (the live sky's volume_sky result, identical to sector_keep's), else computed here."""
    f = float(r["frequency"]["freq_ghz"])
    spacing = float(r.get("beam_spacing_hpbw", rm.BEAM_SPACING_HPBW))
    if m is None:
        m = sph.mask(sec)
    # the cells blinded by the sky, masked by the structure or with no volume in front of a surface: the keep share of
    # sector_sky, without its full sky rise (optimizer.sector_keep, quick win 1 of Realtime_pointing_model.md, user,
    # 13 December 2026: identical mask; TEST_MOON_RV_ATTACK scans_of 17.7-19.6 s -> 0.5-1.8 s)
    if keep is None:
        keep = mo.sector_keep(sec, sph, m, f, "S", sky)
    lim = rm.band_for_frequency(f).scan_limit_deg(f)
    sel0 = m & sph.scan_zone & (sph.theta <= lim) & (np.asarray(keep) > 0.5)
    d = spacing * rm._pattern(f).tx.hpbw * rm.lambda_m(f) / rm.ARRAY_ENVELOPE_M
    bins = _bin_time(r)
    out = {}
    for k in range(4):
        if str(k) not in r.get("faces", {}):
            continue
        uu, vv = face_uv(sph, k)
        pts = _lattice_kept(sel0 & (sph.owner == k), uu, vv, d, shift, math.sin(math.radians(lim)),
                            (sph.n_phi, sph.n_eps, k))
        if len(pts) == 0:
            continue
        order = order_bitrev_morton(pts, d)
        theta = pointing_theta_deg(pts)
        dur = np.zeros(len(pts))
        cpd = np.ones(len(pts), dtype=int)
        for lo_, hi_, t, c in bins:
            sel = (theta >= lo_) & (theta < hi_ + 1e-9)
            dur[sel], cpd[sel] = t, c
        if bins:
            last = max(bins, key=lambda x: x[1])
            sel = theta >= last[1]
            dur[sel], cpd[sel] = last[2], last[3]
        # dwells: the next positions_per_dwell pointings of the order served together
        dwells, dwell_uv, i = [], [], 0
        while i < len(order):
            c = int(cpd[order[i]])
            grp = order[i:i + c]
            dwells.append(float(dur[grp].sum()))
            dwell_uv.append([(float(pts[g, 0]), float(pts[g, 1])) for g in grp])   # (5.5 B: the Timeline's tooltip)
            i += c
        rr = float(r["rr_target_s"])
        out[k] = {"pointings": len(pts), "plan_positions": float(r["faces"][str(k)]["positions"]),
                  "dwell_times_s": dwells, "dwell_uv": dwell_uv, "frame_tx_s": float(sum(dwells)),
                  "uniformity": uniformity(pts, order), "mean_step_deg": mean_step_deg(pts, order),
                  "pointing_rate_hz": len(dwells) / rr}
    return out
