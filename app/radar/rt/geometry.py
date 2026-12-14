#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-2 -- live geometry (Documentation/radar/Realtime_pointing_model.md, architecture C built as A).

Per volume resolved in the ship frame at t (radar/rf/frames.resolve), the search positions per face and 1-deg scan bin
of each lattice spacing of its library, the count the planner makes with optimizer.positions_table (B1: the pointings
of the real scan lattice, mean over the frame shifts, the points beyond the scan limit brought back onto it), in
milliseconds instead of the planner's 20-35 ms per volume (mask on the 0.2-deg raster, then the lattice counts).

How: the lattice of a face does not depend on the volume. A pointing of shift s is counted when its occupancy square
(step d / 4 in the face's (u, v), scanorder.lattice) holds at least one swept raster cell (in the volume, scanned,
within the scan limit, owned by the face). So, once per (eps window, frequency, spacing) -- FaceLattice --, every
pointing that some volume could count is laid with the planner's own arithmetic (the same x = x0 + i d, the same
squares, the same projection onto the scan limit, the same bins), with the raster cells of its square. Live, a
pointing is decided from its square's centre direction and angular radius when the square lies wholly inside or
outside the volume (caps: an angle test with a margin of 1e-6 deg); only the squares on the volume's edge evaluate
their cells with the planner's own mask function (optimizer.Sphere._mask). The counts are then the planner's, bit for
bit (the sums of 1 / N_SHIFTS rebuilt in the planner's order), for every shape; the shortcut exists for caps (every
volume of the test scenarios), a box or a rect evaluates every cell of its candidate squares (exact, slower).

The cells blinded by the sky (the planner's keep mask, RT-3: radar/rt/livesky.py) are given as `blind`: the squares
holding one are decided cell by cell. The counts are those of positions_table(keep) on the volume's mask, its relief
included when the volume carries one ("_relief", RT-4 computes it; the squares wholly inside a relieved volume then
test their cells against the relief only).
"""
from __future__ import annotations

import math
import os
import pickle
import threading
import time
from typing import Dict, Optional, Tuple

import numpy as np

from infra.paths import cache_path
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm

_LOCK = threading.RLock()
_LATTICES: Dict[tuple, "FaceLattice"] = {}
_FORMAT = 1
_COUNTS: Dict[tuple, np.ndarray] = {}   # positions per (volume's place, window, f, spacing), last ones first out
_COUNTS_MAX = 256
_MARGIN_DEG = 1e-6          # a square is wholly in / out of a cap only beyond this margin (the mask's own rounding)


def _nb() -> int:
    return int(math.ceil(rm.SECTOR_RADIUS_DEG / mo.THETA_BIN_DEG)) + 1


class FaceLattice:
    """Every pointing of the four faces' scan lattices (all shifts) at one frequency and spacing that a volume could
    count, with the raster cells of its occupancy square (CSR), its scan bin, its square's centre direction (ship frame)
    and angular radius."""

    def __init__(self, eps_min: float, eps_max: float, f_ghz: float, spacing: float):
        from radar.plan import scanorder as so
        t0 = time.perf_counter()
        sph = mo._sphere(eps_min, eps_max)
        self.key = (sph.n_phi, sph.n_eps, float(eps_min), float(eps_max), float(f_ghz), float(spacing), so.N_SHIFTS)
        self.nb = nb = _nb()
        d = mo.lattice_step_uv(f_ghz, spacing)
        lim = rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)
        r_max = math.sin(math.radians(lim))
        step = d / 4.0
        cand = sph.scan_zone & (sph.theta <= lim)          # cells some volume could sweep
        face, binn, start, cells, cdir, crad = [], [], [0], [], [], []
        a, b = np.array([d, 0.0]), np.array([d / 2.0, d * math.sqrt(3.0) / 2.0])
        for k in range(4):
            flat = np.flatnonzero(cand & (sph.owner == k))
            if not len(flat):
                continue
            n, eu, ev = mo.face_frame(mo.FACE_PHI[k])
            p, e = np.radians(sph.phi.ravel()[flat]), np.radians(sph.eps.ravel()[flat])
            dx, dy, dz = np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)
            us, vs = dx * eu[0] + dy * eu[1], dx * ev[0] + dy * ev[1] + dz * ev[2]   # (as _face_lattice_counts)
            iu, iv = np.floor(us / step).astype(np.int64), np.floor(vs / step).astype(np.int64)
            off_u, off_v = int(iu.min()) - 2, int(iv.min()) - 2
            width = int(iu.max()) - off_u + 3
            sq = (iv - off_v) * width + (iu - off_u)
            order = np.argsort(sq, kind="stable")
            sq_sorted = sq[order]
            dirs = np.stack([dx, dy, dz], axis=1)
            for sh in range(so.N_SHIFTS):
                off = (sh % so.N_SHIFTS) / so.N_SHIFTS * (a + b)
                jmin, jmax = int(math.floor(vs.min() / b[1])) - 1, int(math.ceil(vs.max() / b[1])) + 1
                js = np.arange(jmin, jmax + 1)
                # every lattice point of the rows over the face's candidate cells, the planner's arithmetic
                pts_x, pts_y = [], []
                for j in js:
                    y = j * b[1] + off[1]
                    x0 = j * b[0] + off[0]
                    imin = int(math.floor((us.min() - x0) / d)) - 1
                    imax = int(math.ceil((us.max() - x0) / d)) + 1
                    i = np.arange(imin, imax + 1)
                    pts_x.append(x0 + i * d)
                    pts_y.append(np.full(len(i), y))
                x, y = np.concatenate(pts_x), np.concatenate(pts_y)
                kx = np.floor(x / step).astype(np.int64) - off_u
                ky = np.floor(y / step).astype(np.int64) - off_v
                inside = (kx >= 0) & (kx < width) & (ky >= 0)
                key = np.where(inside, ky * width + kx, -1)
                lo = np.searchsorted(sq_sorted, key, side="left")
                hi = np.searchsorted(sq_sorted, key, side="right")
                occ = inside & (hi > lo)
                x, y, lo, hi = x[occ], y[occ], lo[occ], hi[occ]
                pts = np.stack([x, y], axis=1)
                r = np.hypot(pts[:, 0], pts[:, 1])
                out_ = r > r_max
                if out_.any():
                    pts[out_] *= (r_max / r[out_])[:, None]
                bins = so.pointing_bins(so.pointing_theta_deg(pts), lim, mo.THETA_BIN_DEG, nb)
                for q in range(len(x)):
                    c = flat[order[lo[q]:hi[q]]]
                    cells.append(c)
                    start.append(start[-1] + len(c))
                    v = dirs[order[lo[q]:hi[q]]]
                    m_ = v.sum(axis=0)
                    m_ /= np.linalg.norm(m_)
                    cdir.append(m_)
                    crad.append(math.degrees(math.acos(max(-1.0, min(1.0, float((v @ m_).min()))))))
                face.append(np.full(len(x), k, dtype=np.int8))
                binn.append(bins.astype(np.int16))
        self.face = np.concatenate(face) if face else np.zeros(0, np.int8)
        self.bin = np.concatenate(binn) if binn else np.zeros(0, np.int16)
        self.start = np.asarray(start, dtype=np.int64)
        self.cells = np.concatenate(cells).astype(np.int64) if cells else np.zeros(0, np.int64)
        self.cdir = np.asarray(cdir, dtype=float).reshape(-1, 3)
        self.crad = np.asarray(crad, dtype=float)
        self.n_shifts = so.N_SHIFTS
        # the planner's np.add.at of 1 / N_SHIFTS, k times in a row: the same value for k points of a bin
        tab = np.zeros(len(self.face) + 1)
        acc = 0.0
        for k_ in range(1, len(tab)):
            acc += 1.0 / so.N_SHIFTS
            tab[k_] = acc
        self.sum_tab = tab
        self.build_s = time.perf_counter() - t0

    def counts(self, counted: np.ndarray) -> np.ndarray:
        """[4, nb] positions per face and bin of the pointings counted (bool per pointing)."""
        k = np.bincount(self.face[counted].astype(np.int64) * self.nb + self.bin[counted], minlength=4 * self.nb)
        return self.sum_tab[k].reshape(4, self.nb)


def face_lattice(eps_min: float, eps_max: float, f_ghz: float, spacing: float) -> FaceLattice:
    """The FaceLattice of (eps window, f, spacing), kept per process and on disk (cache/radar/rt/)."""
    from infra.params import values_stamp
    from radar.plan import scanorder as so
    sph_n = (int(round(360.0 / mo.D_RES_DEG)), int(round(180.0 / mo.D_RES_DEG)))
    key = sph_n + (float(eps_min), float(eps_max), float(f_ghz), float(spacing), so.N_SHIFTS)
    with _LOCK:
        got = _LATTICES.get(key)
        if got is not None:
            return got
        f = cache_path("radar", "rt", "lattice_" + "_".join(f"{v:g}" if isinstance(v, float) else str(v) for v in key)
                       + f"_{values_stamp()[:8]}.pkl")
        if os.path.exists(f):
            try:
                with open(f, "rb") as fh:
                    obj = pickle.load(fh)
                if getattr(obj, "_format", None) == _FORMAT:
                    _LATTICES[key] = obj
                    return obj
            except Exception:  # noqa: BLE001 -- a damaged cache file: rebuilt
                pass
        obj = FaceLattice(eps_min, eps_max, f_ghz, spacing)
        obj._format = _FORMAT
        tmp = f"{f}.{os.getpid()}.tmp"
        with open(tmp, "wb") as fh:
            pickle.dump(obj, fh, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, f)
        _LATTICES[key] = obj
        return obj


class _Cells:
    """The planner's mask function (optimizer.Sphere._mask) on a few raster cells: phi, eps of those cells."""

    def __init__(self, phi: np.ndarray, eps: np.ndarray):
        self.phi, self.eps = phi, eps


def _whole(sec: dict) -> bool:
    """The volume is the whole sphere whatever its frame (a cap of 180 deg, a box over every azimuth and elevation)."""
    if sec.get("shape") == "cap":
        return float(sec.get("radius_deg", 0.0)) >= 180.0
    if sec.get("shape", "box") == "box" and "phi_min_deg" in sec:
        off = float(sec.get("frame_eps_offset_deg", 0.0) or 0.0)
        return (float(sec["phi_max_deg"]) - float(sec["phi_min_deg"]) >= 360.0
                and float(sec["eps_min_deg"]) + off <= -90.0 and float(sec["eps_max_deg"]) + off >= 90.0)
    return False


def _csr(lat: FaceLattice, idx: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(positions in lat.cells of the cells of the squares of pointings idx, first position of each pointing)."""
    lo, hi = lat.start[idx], lat.start[idx + 1]
    ln = hi - lo
    first = np.cumsum(ln) - ln
    return np.repeat(lo, ln) + (np.arange(int(ln.sum())) - np.repeat(first, ln)), first


def _any_cell(lat: FaceLattice, idx: np.ndarray, sph: "mo.Sphere", test, stats: Optional[dict],
              blind: Optional[np.ndarray] = None) -> np.ndarray:
    """Per pointing idx: does a raster cell of its square pass test(phi, eps) (bool per cell) and is it not blind
    (blind: bool per raster cell, flat; the sky's keep <= 0.5, as optimizer._swept)?"""
    if not len(idx):
        return np.zeros(0, dtype=bool)
    sel, first = _csr(lat, idx)
    uc, inv = np.unique(lat.cells[sel], return_inverse=True)
    ok = test(sph.phi.ravel()[uc], sph.eps.ravel()[uc])
    if blind is not None:
        ok = ok & ~blind[uc]
    mk = ok[inv]
    if stats is not None:
        stats["cell_points"] = stats.get("cell_points", 0) + len(idx)
        stats["cells"] = stats.get("cells", 0) + len(uc)
    return np.add.reduceat(mk.astype(np.int64), first) > 0


def counted(lat: FaceLattice, sec_ship: dict, sph: "mo.Sphere", stats: Optional[dict] = None,
            blind: Optional[np.ndarray] = None) -> np.ndarray:
    """Bool per pointing of lat: counted for the volume sec_ship (resolved in the ship frame; its relief, the key
    "_relief", taken out as optimizer.Sphere.mask does); blind: the raster cells the sky blinds (bool, flat; RT-3,
    optimizer.positions_table's keep <= 0.5), None = none."""
    n = len(lat.face)
    relief = sec_ship.get("_relief")
    sec = {k: v for k, v in sec_ship.items() if k != "_relief"}
    if _whole(sec):
        inner, outer = np.ones(n, dtype=bool), np.zeros(n, dtype=bool)
    elif sec.get("shape") == "cap":
        c0 = np.array([math.cos(math.radians(sec["eps0_deg"])) * math.cos(math.radians(sec["phi0_deg"])),
                       math.cos(math.radians(sec["eps0_deg"])) * math.sin(math.radians(sec["phi0_deg"])),
                       math.sin(math.radians(sec["eps0_deg"]))])
        m = sec.get("frame_m")
        if m is not None:
            c0 = np.asarray(m, float).reshape(3, 3).T @ c0      # the cap's centre in the ship frame
        ang = np.degrees(np.arccos(np.clip(lat.cdir @ c0, -1.0, 1.0)))
        rad = float(sec["radius_deg"])
        inner = ang + lat.crad < rad - _MARGIN_DEG
        outer = ang - lat.crad > rad + _MARGIN_DEG
    else:                                    # (a box, a rect: every cell of every square evaluated)
        inner, outer = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
    out = np.zeros(n, dtype=bool)
    if blind is not None:
        # RT-3: an inner square holding a blinded cell is decided cell by cell (its other cells may still count)
        cand = np.flatnonzero(inner)
        if len(cand):
            sel, first = _csr(lat, cand)
            hit = np.add.reduceat(blind[lat.cells[sel]].astype(np.int64), first) > 0
            if hit.any():
                inner = inner.copy()
                inner[cand[hit]] = False
                if relief is None:          # (inside the volume: only the blinded cells fail)
                    h = cand[hit]
                    out[h] = _any_cell(lat, h, sph, lambda ph, ep: np.ones(len(ph), dtype=bool), stats, blind)
                    outer = outer.copy()
                    outer[h] = True         # (settled)
    edge = np.flatnonzero(~(inner | outer))
    if relief is None:
        out[inner] = True
        out[edge] = _any_cell(lat, edge, sph, lambda ph, ep: mo.Sphere._mask(_Cells(ph, ep), sec), stats, blind)
    else:
        ii = np.flatnonzero(inner)
        out[ii] = _any_cell(lat, ii, sph, lambda ph, ep: ~mo.relief_cells(relief, ph, ep), stats, blind)
        out[edge] = _any_cell(lat, edge, sph, lambda ph, ep: mo.Sphere._mask(_Cells(ph, ep), sec)
                              & ~mo.relief_cells(relief, ph, ep), stats, blind)
    return out


def blind_cells(keep: Optional[np.ndarray], m: np.ndarray) -> Optional[np.ndarray]:
    """The raster cells of mask m that the sky's keep share blinds (keep <= 0.5, optimizer._swept), flat bool; None
    when there is none (the counts are then positions_table(keep=None)'s, as optimizer.search_positions)."""
    if keep is None:
        return None
    got = _BLIND.get((id(keep), id(m)))
    if got is not None and got[0] is keep and got[1] is m:      # (the same live sky and mask objects)
        return got[2]
    out = _blind_cells(keep, m)
    _BLIND[(id(keep), id(m))] = (keep, m, out)
    if len(_BLIND) > 64:
        _BLIND.pop(next(iter(_BLIND)))
    return out


_BLIND: Dict[tuple, tuple] = {}


def _blind_cells(keep: np.ndarray, m: np.ndarray) -> Optional[np.ndarray]:
    b = m & (np.asarray(keep) <= 0.5)
    if not (np.asarray(keep)[m] < 1.0).any() or not b.any():
        return None
    return b.ravel()


def positions(sec_ship: dict, f_ghz: float, spacings: Tuple[float, ...], eps_min: float = -90.0,
              eps_max: float = 90.0, stats: Optional[dict] = None,
              blind: Optional[np.ndarray] = None) -> Dict[float, np.ndarray]:
    """{spacing: [4, nb] positions per face and 1-deg scan bin} of a volume resolved in the ship frame: the planner's
    positions_table(keep) on the volume's mask, for each spacing (blind: blind_cells(keep, mask), None = no cell
    blinded)."""
    sph = mo._sphere(eps_min, eps_max)
    out = {}
    gkey = mo.sector_geometry_key(sec_ship)
    bkey = None
    if blind is not None:
        import hashlib
        bkey = hashlib.blake2b(np.flatnonzero(blind).tobytes(), digest_size=16).hexdigest()
    for sp in spacings:
        key = (gkey, float(eps_min), float(eps_max), float(f_ghz), float(sp), bkey)
        with _LOCK:
            got = _COUNTS.get(key)
        if got is None:                  # (a volume whose place on the faces did not change: its counts kept)
            lat = face_lattice(eps_min, eps_max, f_ghz, sp)
            got = lat.counts(counted(lat, sec_ship, sph, stats, blind))
            got.setflags(write=False)
            with _LOCK:
                _COUNTS[key] = got
                if len(_COUNTS) > _COUNTS_MAX:
                    _COUNTS.pop(next(iter(_COUNTS)))
        elif stats is not None:
            stats["kept"] = stats.get("kept", 0) + 1
        out[float(sp)] = got
    return out


# ----------------------------------------------------------------------------- face shares, holes (coarse)
_COARSE: Dict[tuple, tuple] = {}


def face_split(sec_ship: dict, f_ghz: float, eps_min: float = -90.0, eps_max: float = 90.0,
               res_deg: Optional[float] = None) -> dict:
    """optimizer.split_by_face on a coarse raster (res_deg, tool.display.rt.split_res_deg): {"faces": {k: share of the
    volume's solid angle that face k scans within the scan limit at f}, "hole": the share no face scans, "sr"}."""
    from infra.params import P
    res = float(P.get("tool.display.rt.split_res_deg") if res_deg is None else res_deg)
    key = (res, float(eps_min), float(eps_max), float(f_ghz))
    got = _COARSE.get(key)
    if got is None:
        sph = mo.Sphere(eps_min, eps_max, res)
        lim = rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)
        own = np.where(sph.scan_zone & (sph.theta <= lim), sph.owner, -1)
        got = _COARSE[key] = (sph, own)
    sph, own = got
    sec = {k: v for k, v in sec_ship.items() if k != "_relief"}
    m = np.ones(sph.phi.shape, dtype=bool) if _whole(sec) else mo.Sphere._mask(sph, sec)
    w = sph.d_omega * m
    tot = float(w.sum())
    if tot <= 0.0:
        return {"faces": {}, "hole": 0.0, "sr": 0.0}
    faces = {k: float(w[own == k].sum()) / tot for k in range(4)}
    faces = {k: v for k, v in faces.items() if v > 0.0}
    return {"faces": faces, "hole": max(0.0, 1.0 - sum(faces.values())), "sr": tot}


# ----------------------------------------------------------------------------- the volume's raster mask (RT-3)
_MASKS: Dict[tuple, np.ndarray] = {}
_DIRS: Dict[tuple, np.ndarray] = {}


def mask(sec_ship: dict, sph: "mo.Sphere") -> np.ndarray:
    """optimizer.Sphere.mask(sec_ship) (relief included), the same array, in a few milliseconds for a cap: the raster
    cells wholly in / out of it by a dot product with a margin of _MARGIN_DEG, the planner's own formula on the cells
    of the edge only. Kept per volume place (read-only); a whole-sphere volume has one mask whatever its frame (the
    same object: the live sky keys its results by the mask)."""
    if _whole({k: v for k, v in sec_ship.items() if k != "_relief"}):
        key = (sph.window, "whole", sec_ship.get("_relief"))
    else:
        key = (sph.window, mo.sector_geometry_key(sec_ship))
    with _LOCK:
        got = _MASKS.get(key)
    if got is not None:
        return got
    sec = {k: v for k, v in sec_ship.items() if k != "_relief"}
    if sec.get("shape") == "cap" and not _whole(sec):
        d = _DIRS.get(sph.window)
        if d is None:
            p, e = np.radians(sph.phi.ravel()), np.radians(sph.eps.ravel())
            d = _DIRS[sph.window] = np.stack([np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)], axis=1)
        c0 = np.array([math.cos(math.radians(sec["eps0_deg"])) * math.cos(math.radians(sec["phi0_deg"])),
                       math.cos(math.radians(sec["eps0_deg"])) * math.sin(math.radians(sec["phi0_deg"])),
                       math.sin(math.radians(sec["eps0_deg"]))])
        fm = sec.get("frame_m")
        if fm is not None:
            c0 = np.asarray(fm, float).reshape(3, 3).T @ c0
        rad = float(sec["radius_deg"])
        dot = d @ c0
        hi = math.cos(math.radians(max(rad - _MARGIN_DEG, 0.0)))
        lo = math.cos(math.radians(min(rad + _MARGIN_DEG, 180.0)))
        m = dot > hi
        edge = np.flatnonzero((dot >= lo) & ~m)
        if len(edge):
            m[edge] = mo.Sphere._mask(_Cells(sph.phi.ravel()[edge], sph.eps.ravel()[edge]), sec)
        m = m.reshape(sph.phi.shape)
    else:
        m = np.ones(sph.phi.shape, dtype=bool) if _whole(sec) else mo.Sphere._mask(sph, sec)
    relief = sec_ship.get("_relief")
    if relief:
        idx = np.flatnonzero(m)
        m = m.copy()
        m.ravel()[idx] = ~mo.relief_cells(relief, sph.phi.ravel()[idx], sph.eps.ravel()[idx])
    m.setflags(write=False)
    with _LOCK:
        _MASKS[key] = m
        if len(_MASKS) > 64:
            _MASKS.pop(next(iter(_MASKS)))
    return m
