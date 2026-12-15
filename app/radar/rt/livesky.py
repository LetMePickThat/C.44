#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-3 (a) -- the live sky of a volume (Documentation/radar/Realtime_pointing_model.md section 9).

volume_sky(live, sec, sph, m, f) gives, for one volume resolved in the ship frame at the present attitude, what the
planner's optimizer._sky_and_env gives (the S sky summary with its budget T_sys, the keep share of every raster cell,
the S surface data), with the planner's own functions and in the same order of operations, so the result is the same
bit for bit; what changes is what is computed again when the attitude or the orbit moves:

  - the sky used is the ADOPTED sky (LiveSky.effective): each body, and the galactic frame, kept as it was while it
    moved less than tool.display.rt.sky_body_reuse_deg in the ship frame, its angular radius changed less than
    tool.display.rt.sky_body_reuse_dist_pct and its surface closing speed / spread less than
    tool.display.rt.sky_closing_reuse_mps (lever a's rule; 0 / 0: the mission sky itself, exact). TEST_MOON_RV_ATTACK's Moon,
    fixed in the ship frame, is adopted once for the whole run;
  - per evaluation direction (a raster cell, or its block centre, seen by one face: key cell x 4 + face) and per
    sub-point of a refined cell, each adopted body's rise (radar/rf/sky.body_rise_k, the expensive part: 95 % of a
    plan swap on TEST_MOON_RV_ATTACK) and the galactic rise are kept in a layer per entry (_Layer), filled when a volume asks;
  - the structure noise, the blockage and the structure mask (ship frame, sky-free) and the stand-off jammers are kept
    per evaluation direction for the run (_Fixed);
  - the refinement (optimizer._refine_cells: cells near a body's limb, a small body, a jammer, or in a hot block) is
    redone from the layers, the surfaces (range classes, clutter ratios, no-volume cells: they depend on the volume and
    the orbit) by the planner's optimizer._environment_surfaces on the volume's evaluation directions.

The result is kept per (volume place, adopted sky): while no entry of the sky is adopted again, an update costs one
dictionary look-up per volume; a new adoption recomputes the volumes (seconds for a whole-sphere volume when a large
body's layer is new, about 1-3 s with every layer kept: the reduction over the volume's raster cells and sub-points).
"""
from __future__ import annotations

import copy
import json
import math
import threading
import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from infra.params import P
from radar.plan import optimizer as mo
from radar.rf import environment as env
from radar.rf import radar_model as rm
from radar.rf import sky as skym

_T = "tool.display.rt."


def _frames():
    return [mo.face_frame(p) for p in mo.FACE_PHI]


# ----------------------------------------------------------------------------- [D] #31: coarse rise map of a large body
def coarse_rise_map(body: "skym.Body", band_name: str, f_ghz: float, sll: float, frame,
                    step_lam_d: float, supersample: int = 4) -> Tuple[float, float, np.ndarray]:
    """[D] #31 (Realtime_pointing_model.md 3.5 option 2, section 10): the rise (K) of one body over a face's whole
    (u, v) disk at once. radar/rf/sky.body_rise_k is the integral, over the body seen in the face's (u, v) (front half),
    of the azimuthal-mean RX pattern g(rho) x (D_env / lambda)^2 du dv (w dOmega = du dv): a CONVOLUTION of the body's
    indicator in (u, v) by g. Here: the indicator on a grid of step_lam_d x lambda / D_env over [-1, 1]^2 (each pixel's
    covered share from supersample^2 points), g sampled at the pixel offsets with its near part (rho <= R_MAX) and its
    far part each scaled to their exact integrals (a body filling the whole near zone gets near_full, as body_rise_k),
    one FFT product (scipy.fft, size 2N: no wrap inside [-1, 1]). Returns (u0, step, map): rise at u0 + i step,
    u0 + j step (map[i, j], i along e_u, j along e_v)."""
    import scipy.fft as sfft
    from radar.rf import antenna
    prof = skym._profile(band_name, float(sll))
    k_lam = rm.ARRAY_ENVELOPE_M / rm.lambda_m(f_ghz)
    tb = body.tb_k[skym.BAND_ORDER.index(band_name)]
    h = float(step_lam_d) / k_lam
    n = int(math.ceil(2.0 / h)) + 1
    u0 = -1.0
    n_, eu, ev = (np.asarray(x, dtype=float) for x in frame)
    c = np.array(body.c)
    cu, cv, cw = float(eu @ c), float(ev @ c), float(n_ @ c)
    cos_r = math.cos(body.radius_rad)
    # the body's indicator: covered share of each pixel (supersample^2 points), front half only
    ss = max(1, int(supersample))
    off = ((np.arange(ss) + 0.5) / ss - 0.5) * h
    g1 = u0 + np.arange(n) * h
    img = np.zeros((n, n))
    for a in off:
        uu = (g1 + a)[:, None]
        for b in off:
            vv = (g1 + b)[None, :]
            q = 1.0 - uu * uu - vv * vv
            img += (q > 0.0) & (uu * cu + vv * cv + np.sqrt(np.maximum(q, 0.0)) * cw >= cos_r)
    img /= ss * ss
    if not img.any():
        return u0, h, np.zeros((n, n))
    # the pattern at the pixel offsets (rho in lambda / D_env), near and far parts scaled to their integrals
    L = sfft.next_fast_len(2 * n)
    idx = np.arange(L)
    d = np.where(idx < L // 2, idx, idx - L) * float(step_lam_d)
    rho = np.hypot(d[:, None], d[None, :])
    r_near = np.arange(len(prof.near)) * antenna.R_STEP
    near = rho <= antenna.R_MAX
    ker = np.where(near, np.interp(rho, r_near, prof.near), prof.g_far(rho))
    a2 = float(step_lam_d) ** 2
    s_near = float(ker[near].sum()) * a2
    if s_near > 0.0:
        ker[near] *= prof.near_full / s_near
    edges = np.arange(len(prof.far) + 1) * antenna.FAR_PROFILE_STEP
    r_out = max(antenna.R_MAX, min(2.0 * k_lam, float(edges[-1])))       # (two points of the disk: <= 2 k_lam apart)
    lo, hi = np.maximum(edges[:-1], antenna.R_MAX), np.minimum(edges[1:], r_out)
    far_exact = float((prof.far * np.pi * np.maximum(hi * hi - lo * lo, 0.0)).sum())
    far_m = ~near & (rho <= r_out)
    s_far = float(ker[far_m].sum()) * a2
    if s_far > 0.0:
        ker[far_m] *= far_exact / s_far
    ker[rho > r_out] = 0.0
    pad = np.zeros((L, L))
    pad[:n, :n] = img
    out = sfft.irfft2(sfft.rfft2(pad) * sfft.rfft2(ker), s=(L, L), workers=-1)[:n, :n]
    return u0, h, tb * prof.norm * a2 * np.maximum(out, 0.0)


def _append_rows(buf: np.ndarray, n_used: int, new: np.ndarray) -> np.ndarray:
    """buf with new's rows written after its n_used first rows, its capacity doubled when short (RT-PERF, 15 December
    2026: the sub-point tables grew by a whole copy at every call)."""
    need = n_used + len(new)
    if need > len(buf):
        grown = np.zeros((max(need, 2 * len(buf), 1024), buf.shape[1]))
        grown[:n_used] = buf[:n_used]
        buf = grown
    buf[n_used:need] = new
    return buf


def _bilinear(u0: float, h: float, mp: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    n = mp.shape[0]
    x, y = (u - u0) / h, (v - u0) / h
    i, j = np.clip(np.floor(x).astype(int), 0, n - 2), np.clip(np.floor(y).astype(int), 0, n - 2)
    fx, fy = np.clip(x - i, 0.0, 1.0), np.clip(y - j, 0.0, 1.0)
    return ((1 - fx) * (1 - fy) * mp[i, j] + fx * (1 - fy) * mp[i + 1, j] + (1 - fx) * fy * mp[i, j + 1]
            + fx * fy * mp[i + 1, j + 1])


class _Layer:
    """One source's rise (K) at evaluation keys (cell x 4 + face) and at the REFINE_SUB^2 sub-points of refined cells,
    filled when asked: a body (the planner's body_rise_k, per face as optimizer._sky_and_env / sky.rise_k call it) or
    the galaxy (sky.galactic_rise_k, face-free). raw: the sky entry it was made from (the adopted one, LiveSky)."""

    def __init__(self, raw: Optional[dict], body: Optional["skym.Body"], band_name: str, f_ghz: float, sll: float,
                 n_cells: int, galactic: Optional["skym.Sky"] = None, coarse_step: float = 0.0):
        self.raw, self.body, self.band_name, self.f, self.sll = raw, body, band_name, float(f_ghz), float(sll)
        self.gal = galactic
        self.coarse_step = float(coarse_step)         # ([D] #31: > 0, the body's rise from a coarse map per face)
        self.maps: Dict[int, tuple] = {}
        self.val = np.full(4 * n_cells, np.nan)
        self.sub_row = np.full(n_cells, -1, dtype=np.int64)
        self.sub = np.zeros((0, mo.REFINE_SUB * mo.REFINE_SUB))
        self.sub_n = 0                                # (rows of sub in use; the rest is capacity)
        self.calls = 0

    def _fn(self, dirs: np.ndarray, own: np.ndarray) -> np.ndarray:
        if self.gal is not None:
            return skym.galactic_rise_k(self.gal, dirs, self.f)
        fr = _frames()
        out = np.zeros(len(dirs))
        for k in np.unique(own):
            s = own == k
            if self.coarse_step > 0.0:
                mp = self.maps.get(int(k))
                if mp is None:
                    mp = self.maps[int(k)] = coarse_rise_map(self.body, self.band_name, self.f, self.sll, fr[int(k)],
                                                             self.coarse_step)
                n, eu, ev = (np.asarray(x, dtype=float) for x in fr[int(k)])
                out[s] = _bilinear(mp[0], mp[1], mp[2], dirs[s] @ eu, dirs[s] @ ev)
            else:
                out[s] = skym.body_rise_k(self.body, self.band_name, self.f, self.sll, fr[int(k)], dirs[s])
        return out

    def at(self, keys: np.ndarray, dirs_of) -> np.ndarray:
        """Rise at the unique evaluation keys `keys`; dirs_of(idx): the directions of keys[idx]."""
        v = self.val[keys]
        miss = np.flatnonzero(np.isnan(v))
        if len(miss):
            out = self._fn(dirs_of(miss), keys[miss] % 4)
            self.val[keys[miss]] = out
            v[miss] = out
            self.calls += 1
        return v

    def sub_at(self, cells: np.ndarray, own: np.ndarray, dirs_of) -> np.ndarray:
        """Rise at the sub-points of the refined cells `cells` (owner faces own), flat; dirs_of(idx): the sub-point
        directions of cells[idx] ([len(idx) x n2, 3], cell after cell)."""
        n2 = self.sub.shape[1]
        rows = self.sub_row[cells]
        miss = np.flatnonzero(rows < 0)
        if len(miss):
            out = self._fn(dirs_of(miss), np.repeat(own[miss], n2))
            base = self.sub_n
            self.sub = _append_rows(self.sub, base, out.reshape(-1, n2))
            self.sub_n = base + len(miss)
            self.sub_row[cells[miss]] = base + np.arange(len(miss))
            rows = self.sub_row[cells]
            self.calls += 1
        return self.sub[rows].ravel()


class _Fixed:
    """The sky-free environment (optimizer._environment_fixed: structure, stand-off jammers, blockage, structure mask)
    at evaluation keys and at sub-points (structure and jammers, as optimizer._subsampled_rise), for one band,
    frequency, RX option and set of jammers."""

    def __init__(self, band_name: str, f_ghz: float, sll: float, sky: Optional[dict], n_cells: int):
        self.band_name, self.f, self.sll = band_name, float(f_ghz), float(sll)
        self.jam_sky = {"jammers": list((sky or {}).get("jammers", []))}
        self.names = ["structure"] + [f"jammer {j.id}" for j in env.jammers(self.jam_sky)]
        self.done = np.zeros(4 * n_cells, dtype=bool)
        self.parts = {k: np.zeros(4 * n_cells) for k in self.names}
        self.masked = np.zeros(4 * n_cells, dtype=bool)
        self.f_block = np.zeros(4 * n_cells)
        n2 = mo.REFINE_SUB * mo.REFINE_SUB
        self.sub_row = np.full(n_cells, -1, dtype=np.int64)
        self.sub = {k: np.zeros((0, n2)) for k in self.names}
        self.sub_n = 0

    def at(self, keys: np.ndarray, dirs_of) -> Tuple[Dict[str, np.ndarray], np.ndarray, np.ndarray]:
        miss = np.flatnonzero(~self.done[keys])
        if len(miss):
            parts, masked, f_block = mo._environment_fixed(self.band_name, self.f, self.sll, dirs_of(miss),
                                                           keys[miss] % 4, self.jam_sky)
            kk = keys[miss]
            for k in self.names:
                self.parts[k][kk] = parts[k]
            self.masked[kk], self.f_block[kk] = masked, f_block
            self.done[kk] = True
        return {k: self.parts[k][keys] for k in self.names}, self.masked[keys], self.f_block[keys]

    def sub_at(self, cells: np.ndarray, own: np.ndarray, dirs_of) -> Dict[str, np.ndarray]:
        n2 = mo.REFINE_SUB * mo.REFINE_SUB
        rows = self.sub_row[cells]
        miss = np.flatnonzero(rows < 0)
        if len(miss):
            ow = np.repeat(own[miss], n2)
            d = dirs_of(miss)
            jams = env.jammers(self.jam_sky)
            st = np.zeros(len(d))
            jp = {f"jammer {j.id}": np.zeros(len(d)) for j in jams}
            for k in np.unique(ow):                  # (optimizer._subsampled_rise)
                sel = ow == k
                st[sel] = env.structure_rise_k(int(k), d[sel], self.band_name, self.f, self.sll)
                for jid, v in env.jammer_rise_k(jams, int(k), d[sel], self.band_name, self.f, self.sll).items():
                    jp[f"jammer {jid}"][sel] = v
            new = dict(structure=st, **jp)
            base = self.sub_n
            for k in self.names:
                self.sub[k] = _append_rows(self.sub[k], base, new[k].reshape(-1, n2))
            self.sub_n = base + len(miss)
            self.sub_row[cells[miss]] = base + np.arange(len(miss))
            rows = self.sub_row[cells]
        return {k: self.sub[k][rows].ravel() for k in self.names}


_GEOM_KEYS = ("phi_deg", "eps_deg", "angular_radius_deg", "closing_mps", "closing_spread_mps")


def _raw_close(a: dict, b: dict, deg: float, dist: float, closing_mps: float) -> bool:
    """Sky body b (now) may keep the adopted entry a: the same body (every key but its geometry equal), moved less than
    deg in the ship frame, its angular radius (its distance) changed less than dist (relative), its surface closing
    speed and spread (orbit) changed less than closing_mps."""
    if a == b:
        return True
    if deg <= 0.0 and dist <= 0.0:
        return False
    if {k: v for k, v in a.items() if k not in _GEOM_KEYS} != {k: v for k, v in b.items() if k not in _GEOM_KEYS}:
        return False
    ua, ub = skym.unit(a["phi_deg"], a["eps_deg"]), skym.unit(b["phi_deg"], b["eps_deg"])
    if math.degrees(math.acos(max(-1.0, min(1.0, float(ua @ ub))))) >= deg:
        return False
    ra, rb = float(a["angular_radius_deg"]), float(b["angular_radius_deg"])
    if ra > 0.0 and abs(rb / ra - 1.0) >= dist:
        return False
    for k in ("closing_mps", "closing_spread_mps"):
        if (a.get(k) is None) != (b.get(k) is None):
            return False
        if a.get(k) is not None and abs(float(a[k]) - float(b[k])) >= closing_mps:
            return False
    return True


def _gal_close(a: Optional[dict], b: Optional[dict], deg: float) -> bool:
    if a == b:
        return True
    if a is None or b is None or deg <= 0.0:
        return False
    for p in ("pole", "centre"):
        ua = skym.unit(a[f"{p}_phi_deg"], a[f"{p}_eps_deg"])
        ub = skym.unit(b[f"{p}_phi_deg"], b[f"{p}_eps_deg"])
        if math.degrees(math.acos(max(-1.0, min(1.0, float(ua @ ub))))) >= deg:
            return False
    return True


class LiveSky:
    """The live sky of every volume, kept across updates: the adopted sky (each body, and the galactic frame, kept as
    it was while it moved less than the reuse thresholds: lever a), the rise layers of the adopted entries (per band,
    frequency and RX option), the sky-free environment, and the result per (volume place, adopted sky)."""

    def __init__(self, reuse_deg: Optional[float] = None, reuse_dist_pct: Optional[float] = None,
                 closing_mps: Optional[float] = None, coarse: bool = False, coarse_body_deg: Optional[float] = None,
                 coarse_step_lam_d: Optional[float] = None):
        """coarse ([D] #31): the rise of a body whose angular radius is at least coarse_body_deg
        (tool.display.rt.sky_coarse_body_deg) from a coarse map per face (coarse_rise_map, step
        tool.display.rt.sky_coarse_step_lam_d); the other bodies and the galaxy exact."""
        self.reuse_deg = float(P.get(_T + "sky_body_reuse_deg") if reuse_deg is None else reuse_deg)
        self.reuse_dist = float(P.get(_T + "sky_body_reuse_dist_pct") if reuse_dist_pct is None
                                else reuse_dist_pct) / 100.0
        self.closing_mps = float(P.get(_T + "sky_closing_reuse_mps") if closing_mps is None else closing_mps)
        if self.reuse_deg <= 0.0 and self.reuse_dist <= 0.0:
            self.closing_mps = 0.0                       # (0 / 0: exact)
        self.coarse = bool(coarse)
        self.coarse_deg = float(P.get(_T + "sky_coarse_body_deg") if coarse_body_deg is None else coarse_body_deg)
        self.coarse_step = float(P.get(_T + "sky_coarse_step_lam_d") if coarse_step_lam_d is None
                                 else coarse_step_lam_d)
        self._adopted: Dict[str, dict] = {}
        self._geo: Dict[str, dict] = {}              # (RT-PERF P1) per body: the entry whose geometry is adopted
        self._gal_raw: Optional[dict] = None
        self._layers: Dict[tuple, Dict[str, _Layer]] = {}
        self._fixed: Dict[tuple, _Fixed] = {}
        self._out: Dict[tuple, tuple] = {}
        self._surf: Dict[tuple, dict] = {}            # (RT-PERF P1') the S surface data per evaluation direction
        self._surf_lock = threading.Lock()
        self._lock = threading.RLock()
        self._adopt_lock = threading.RLock()          # ([D] #30: the adoption alone, while a volume is computed)
        self.stats = {"layers_built": 0, "kept": 0, "computed": 0}

    def effective(self, sky: Optional[dict]) -> Optional[dict]:
        """The sky the live model uses now: the mission sky with each body and the galactic frame replaced by the
        adopted entry while within the thresholds (the same dict objects then: cache keys by identity)."""
        if sky is None:
            return None
        with self._adopt_lock:
            return self._effective(sky)

    def _effective(self, sky: dict) -> dict:
        bodies = []
        ids = set()
        for b in sky.get("bodies", []):
            bid = str(b["id"])
            old = self._adopted.get(bid)
            if old is None or not _raw_close(old, b, self.reuse_deg, self.reuse_dist, math.inf):
                old = self._adopted[bid] = self._geo[bid] = copy.deepcopy(b)
            elif not _raw_close(old, b, self.reuse_deg, self.reuse_dist, self.closing_mps):
                # (RT-PERF P1: only the closing speed / spread moved: a new entry with the adopted geometry, the
                # geometry owner kept, so the rise layers stay and only the surfaces' Doppler is computed again)
                old = self._adopted[bid] = dict(copy.deepcopy(old), **{k: copy.deepcopy(b.get(k)) for k in
                                                                       ("closing_mps", "closing_spread_mps") if k in b})
            bodies.append(old)
            ids.add(str(b["id"]))
        for k in [k for k in self._adopted if k not in ids]:
            del self._adopted[k]
            self._geo.pop(k, None)
        g = sky.get("galactic")
        if not _gal_close(self._gal_raw, g, self.reuse_deg):
            self._gal_raw = copy.deepcopy(g)
        out = dict(sky, bodies=bodies)
        if g is not None:
            out["galactic"] = self._gal_raw
        return out

    def layers(self, sky_eff: dict, sky_obj: "skym.Sky", band_name: str, f: float, sll: float,
               n_cells: int) -> List[_Layer]:
        """The layer of each adopted body, then the galaxy's (last), for this band, frequency and RX option."""
        d = self._layers.setdefault((band_name, float(f), float(sll), n_cells), {})
        out = []
        raws = list((sky_eff or {}).get("bodies", []))
        for raw, b in zip(raws, sky_obj.bodies):
            lay = d.get(b.id)
            owner = self._geo.get(b.id, raw)          # (RT-PERF P1: the layer follows the adopted geometry only)
            if owner is not raw and any(owner.get(k) != raw.get(k) for k in _GEOM_KEYS[:3]):
                owner = raw
            raw = owner
            if lay is None or lay.raw is not raw:
                cs = self.coarse_step if (self.coarse and math.degrees(b.radius_rad) >= self.coarse_deg) else 0.0
                lay = d[b.id] = _Layer(raw, b, band_name, f, sll, n_cells, coarse_step=cs)
                self.stats["layers_built"] += 1
            out.append(lay)
        g_raw = (sky_eff or {}).get("galactic")
        lay = d.get("\0galactic")
        if lay is None or lay.raw is not g_raw:
            lay = d["\0galactic"] = _Layer(g_raw, None, band_name, f, sll, n_cells,
                                           galactic=skym.Sky((), sky_obj.pole, sky_obj.centre))
        out.append(lay)
        keepk = {b.id for b in sky_obj.bodies} | {"\0galactic"}
        for k in [k for k in d if k not in keepk]:
            del d[k]
        return out

    def surface_dirs(self, sec: dict, f: float, sll: float, keys: np.ndarray, dirs: np.ndarray, owners: np.ndarray,
                     thetas: np.ndarray, surf, n_cells: int) -> dict:
        """(RT-PERF P1', 15 December 2026) optimizer.surface_dirs at the evaluation keys (sorted, unique), from a layer
        kept per volume environment (optimizer._env_key), frequency, RX option, raster and surfaces' GEOMETRY (their
        adopted entries without the closing speeds, which only the columns' Doppler reads): the keys already asked
        are looked up, the others computed and added. A body adopted again for its move (sky_body_reuse_deg /
        sky_body_reuse_dist_pct) starts a new layer; a new closing speed, or another body's move (the Sun), keeps it."""
        geo = tuple((s.id, s.c, s.radius_km, s.dist_km, s.gamma) for s in surf)
        key = (float(f), float(sll), int(n_cells), mo._env_key(sec), geo)
        with self._surf_lock:
            lay = self._surf.get(key)
            if lay is None:
                for k in [k for k in self._surf if k[:4] == key[:4]]:     # (the same volume's former geometry)
                    del self._surf[k]
                if len(self._surf) > 32:
                    self._surf.pop(next(iter(self._surf)))
                lay = self._surf[key] = {"keys": np.zeros(0, dtype=np.int64), "data": None}
                self.stats["surface_layers"] = self.stats.get("surface_layers", 0) + 1
            have = np.isin(keys, lay["keys"], assume_unique=True)
            if not have.all():
                miss = ~have
                new = mo.surface_dirs(sec, f, sll, dirs[miss], owners[miss], thetas[miss], surf, mo.sector_target(sec))
                self.stats["surface_dirs"] = self.stats.get("surface_dirs", 0) + int(miss.sum())
                if lay["data"] is None:
                    allk, data = keys[miss], new
                else:
                    allk = np.concatenate([lay["keys"], keys[miss]])
                    old = lay["data"]
                    data = {k: np.concatenate([old[k], new[k]], axis=-1) for k in mo.SURFACE_DIR_KEYS}
                    data["y"] = {p: np.concatenate([old["y"][p], new["y"][p]], axis=-1) for p in old["y"]}
                o = np.argsort(allk, kind="stable")
                lay["keys"] = allk[o]
                lay["data"] = {k: data[k][..., o] for k in mo.SURFACE_DIR_KEYS}
                lay["data"]["y"] = {p: v[..., o] for p, v in data["y"].items()}
            pos = np.searchsorted(lay["keys"], keys)
            d = lay["data"]
            out = {k: d[k][..., pos] for k in mo.SURFACE_DIR_KEYS}
            out["y"] = {p: v[..., pos] for p, v in d["y"].items()}
        return out

    def fixed(self, band_name: str, f: float, sll: float, sky: Optional[dict], n_cells: int) -> _Fixed:
        jk = json.dumps((sky or {}).get("jammers", []), sort_keys=True)
        key = (band_name, float(f), float(sll), jk, n_cells)
        got = self._fixed.get(key)
        if got is None:
            got = self._fixed[key] = _Fixed(band_name, f, sll, sky, n_cells)
        return got


def volume_sky(live: LiveSky, sec: dict, sph: "mo.Sphere", m: np.ndarray, f_ghz: float, sky: Optional[dict],
               band_name: str = "S", stats: Optional[dict] = None,
               adopted: bool = False) -> Tuple[Tuple[dict, np.ndarray], Optional[dict]]:
    """((summary, keep), S surface data) of a volume, as optimizer._sky_and_env(sec, sph, m, f, band, sky) (module
    docstring). sec: the volume resolved in the ship frame (its relief in "_relief", in m too); m: its mask;
    adopted: sky is already LiveSky.effective's (BackgroundSky: adopted when asked, computed later)."""
    with live._lock:
        return _volume_sky(live, sec, sph, m, f_ghz, sky, band_name, stats, adopted)


def _volume_sky(live, sec, sph, m, f_ghz, sky_in, band_name, stats, adopted=False):
    t_start = time.perf_counter()
    sll, tol = mo.rx_sll_db(sec), sec.get("short_tol", mo.SHORT_TOL)
    band = rm.BANDS[band_name]
    sky = sky_in if adopted else live.effective(sky_in)   # (the mission sky, each entry kept while within the thresholds)
    sky_obj = skym.parse(sky)
    n_cells = sph.phi.size
    lays_all = live.layers(sky, sky_obj, band_name, f_ghz, sll, n_cells)
    lays, gal = lays_all[:-1], lays_all[-1]
    # (the result depends on the volume only through its mask and its environment values: keyed by the mask object,
    # radar/rt/geometry.mask, kept alive with the result)
    okey = (id(m), mo._env_key(sec), sph.window, float(f_ghz), band_name, sll, tol,
            tuple(id(l) for l in lays_all), json.dumps(sky, sort_keys=True))
    got = live._out.get(okey)
    hit = got[1] if got is not None and got[0] is m else None
    if hit is not None:
        live.stats["kept"] += 1
        if stats is not None:
            stats["kept"] = stats.get("kept", 0) + 1
        return hit
    live.stats["computed"] += 1
    fix = live.fixed(band_name, f_ghz, sll, sky, n_cells)
    s_env = None
    sel = m & sph.scan_zone & (sph.theta <= band.scan_limit_deg(f_ghz))
    ii, jj = np.nonzero(sel)
    keep = np.ones(sph.phi.shape)
    n_eps = sph.n_eps

    def dirs_fn(keys: np.ndarray):
        def of(idx):
            cell = keys[idx] // 4
            return skym.unit(sph.phi.flat[cell], sph.eps.flat[cell])
        return of

    def rise_at(keys: np.ndarray) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """skym.rise_k at the unique evaluation keys (galactic + each body, in the planner's order)."""
        of = dirs_fn(keys)
        parts = {"galactic": gal.at(keys, of)}
        for lay in lays:
            parts[lay.body.id] = lay.at(keys, of)
        return sum(parts.values()), parts

    if ii.size == 0:
        res = ({"band": band_name, "t_sys_cold_k": band.t_sys_k, "t_sys_budget_k": band.t_sys_k, "rise_db": 0.0,
                "blinded_pct": 0.0, "blinded_by": [], "above_budget_pct": 0.0, "worst_rise_db": 0.0,
                "galactic": sky_obj.galactic, "blind_rise_db": skym.BLIND_RISE_DB, **mo._EMPTY_ENV}, keep)
    else:
        stride = max(1, int(round(skym.EVAL_STEP_HPBW * rm.hpbw_deg(f_ghz) / (360.0 / sph.n_phi))))
        ri = np.minimum(ii // stride * stride + stride // 2, sph.n_phi - 1)
        rj = np.minimum(jj // stride * stride + stride // 2, sph.n_eps - 1)
        own = sph.owner[ii, jj].astype(np.int64)
        # optimizer._refine_cells, the layers' bodies in place of the sky's (the same when not reused)
        fine = np.zeros(len(ii), dtype=bool)
        jams = env.jammers(sky)
        if sky_obj.bodies or jams:
            rad = math.radians(mo.REFINE_RADIUS_HPBW * rm.hpbw_deg(f_ghz))
            d = skym.unit(sph.phi[ii, jj], sph.eps[ii, jj])
            for lay in lays:
                b = lay.body
                delta = np.arccos(np.clip(d @ np.array(b.c), -1.0, 1.0))
                fine |= (delta < b.radius_rad + rad) if b.radius_rad <= rad else (np.abs(delta - b.radius_rad) < rad)
            for j in jams:
                fine |= np.arccos(np.clip(d @ np.array(j.c), -1.0, 1.0)) < rad
            if sky_obj.bodies:
                uk, inv = np.unique((ri * n_eps + rj) * 4 + own, return_inverse=True)
                rise_b, _ = rise_at(uk)
                hot = rm.t_sys_with_rise(band, rise_b) > band.t_sys_k * rm.db_to_lin(mo.REFINE_RISE_DB)
                fine |= hot[np.ravel(inv)]
        ri, rj = np.where(fine, ii, ri), np.where(fine, jj, rj)
        uk, inv = np.unique((ri * n_eps + rj) * 4 + own, return_inverse=True)
        inv = np.ravel(inv)
        cell, r_own = uk // 4, uk % 4
        rise, parts = rise_at(uk)
        e_parts, masked, f_block = fix.at(uk, dirs_fn(uk))
        dirs = skym.unit(sph.phi.flat[cell], sph.eps.flat[cell])
        surf = env.surfaces(sky)
        if band_name == "S" and surf:                 # (RT-PERF P1': the surface data per direction, kept)
            per = live.surface_dirs(sec, f_ghz, sll, uk, dirs, r_own, sph.theta.flat[cell], surf, n_cells)
            info, x = mo.surface_info(sec, f_ghz, len(uk), per, surf)
        else:
            info, x = mo._environment_surfaces(sec, band_name, f_ghz, sll, dirs, r_own, sph.theta.flat[cell], sky)
        factor = f_block * env.clutter_noise_factor(x)
        info = {**info, "x": x, "f_block": f_block}
        parts.update(e_parts)
        rise = rise + sum(e_parts.values())
        t_base = rm.t_sys_with_rise(band, rise)
        with np.errstate(invalid="ignore"):
            parts["blockage"] = t_base * (info["f_block"] - 1.0)
            parts["clutter"] = np.where(np.isfinite(factor), t_base * (factor - info["f_block"]), np.inf)
        cell_parts = {k: v[inv] for k, v in parts.items()}
        t_sys = (t_base * factor)[inv]
        weights = (sph.w * sph.d_omega)[ii, jj]
        mk = masked[inv]
        split = fine & ~mk if mo.REFINE_SUB > 1 else np.zeros(len(ii), dtype=bool)
        n2, ne = mo.REFINE_SUB * mo.REFINE_SUB, int((~split).sum())
        x_t, x_w = np.where(mk, 0.0, t_sys)[~split], np.where(mk, 0.0, weights)[~split]
        x_parts = {k: v[~split] for k, v in cell_parts.items()}
        if split.any():
            # optimizer._subsampled_rise from the layers (the sub-point directions computed as there)
            si, sj, so = ii[split], jj[split], own[split]
            nsub = mo.REFINE_SUB
            off = (np.arange(nsub) + 0.5) / nsub - 0.5
            dphi, deps = 360.0 / sph.n_phi, 180.0 / sph.n_eps
            a, b_ = np.meshgrid(off, off, indexing="ij")

            def sdirs(idx):                           # (the sub-points of cells idx, as _subsampled_rise)
                ph = (sph.phi[si[idx], sj[idx]][:, None] + a.ravel()[None, :] * dphi).ravel()
                ep = (sph.eps[si[idx], sj[idx]][:, None] + b_.ravel()[None, :] * deps).ravel()
                return skym.unit(ph, ep)
            cells_s = si * n_eps + sj
            sub_parts = {"galactic": gal.sub_at(cells_s, so, sdirs)}
            for lay in lays:
                sub_parts[lay.body.id] = lay.sub_at(cells_s, so, sdirs)
            sub_rise = sum(sub_parts.values())
            fx = fix.sub_at(cells_s, so, sdirs)
            sub_parts = dict(sub_parts, **fx)
            sub_rise = sub_rise + fx["structure"] + sum(fx[k] for k in fix.names[1:])
            f_c, fb_c = np.repeat(factor[inv][split], n2), np.repeat(info["f_block"][inv][split], n2)
            tb_c = rm.t_sys_with_rise(band, sub_rise)
            with np.errstate(invalid="ignore"):
                sub_parts["blockage"] = tb_c * (fb_c - 1.0)
                sub_parts["clutter"] = np.where(np.isfinite(f_c), tb_c * (f_c - fb_c), np.inf)
            x_t = np.concatenate([x_t, tb_c * f_c])
            x_w = np.concatenate([x_w, np.repeat(weights[split], n2) / n2])
            x_parts = {k: np.concatenate([v, sub_parts[k]]) for k, v in x_parts.items()}
        summary, xb = skym.summarise(band, x_t, x_w, x_parts, tol, sky_obj)
        frac = np.zeros(len(ii))
        frac[~split] = xb[:ne]
        if split.any():
            frac[split] = xb[ne:].reshape(-1, n2).mean(axis=1)
        w_all = float(weights.sum())
        summary.update(mo._env_summary(info, inv, mk, weights, w_all, cell_parts["structure"], band, sec))
        frac[mk] = 1.0
        se = info.get("s_env")
        if se is not None:
            nv = se["no_volume"][inv] & (frac < 1.0)
            summary["no_volume_pct"] = 100.0 * float((weights * (1.0 - frac))[nv].sum()) / w_all if w_all > 0 else 0.0
            frac[nv] = 1.0
            s_env = {**se, "ii": ii, "jj": jj, "inv": inv, "w": weights, "theta": sph.theta[ii, jj],
                     "keep": 1.0 - frac, "w_all": w_all}
        keep[ii, jj] = 1.0 - frac
        res = (summary, keep)
    keep.setflags(write=False)
    env_out = s_env if (band_name == "S" and ii.size and s_env is not None) else None
    out = (res, env_out)
    live._out[okey] = (m, out)
    if len(live._out) > 256:
        live._out.pop(next(iter(live._out)))
    if stats is not None:
        stats["computed_s"] = stats.get("computed_s", 0.0) + time.perf_counter() - t_start
    return out


def factor_of(summary: dict) -> float:
    """The range factor of the sky noise, (T_sys cold / T_sys budget)^(1/4) (optimizer.search_positions)."""
    t_b = summary["t_sys_budget_k"]
    return (summary["t_sys_cold_k"] / t_b) ** 0.25 if t_b else 1.0


class BackgroundSky:
    """[D] #30 (Realtime_pointing_model.md section 10): the live sky computed in a background thread. get() returns at
    once the last FINISHED volume_sky result of the volume and its age; when that result is not the one of the
    present inputs (the volume's mask, its environment values, the adopted sky: a body or the galactic frame adopted
    again, the volume moved on the faces), the computation of the present inputs is started in the one worker thread
    (one job per volume at a time; the newest inputs when the job ends) and the previous result is used meanwhile.
    The first result of a volume is waited for (wait_first) or None. Age (RT-6, [D] #52 of Realtime_pointing_model.md
    section 12, 13 December 2026): scenario seconds since the result in use STOPPED being the present one (the first
    get() whose inputs differed from that result's); 0 while it is the present one's. (RT-4 counted the time since the
    result's inputs instant, which also counted the time the result was still the present one.) max_age_s (RT-6, user
    decision #30): a stale result older than this is not used: get() waits for the volume's job (and for a job of the
    newest inputs when that one was for older inputs) -- the pace slows rather than the fidelity drops.
    turn_reuse_deg (RT-6b, [D] #60, section 13 point 8): a result is still the present one's (age 0, nothing started)
    while only the volume's place changed, by a turn on the faces of less than this since the result's inputs (the
    same requirement, RX option, adopted sky, and relief -- the same code, or its own turned with the volume); 0: the
    present inputs exactly (RT-3's rule)."""

    def __init__(self, live: Optional[LiveSky] = None, wait_first: bool = True):
        from concurrent.futures import ThreadPoolExecutor
        self.live = live if live is not None else LiveSky()
        self.wait_first = bool(wait_first)
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rt-sky")
        self._last: Dict[tuple, dict] = {}            # per volume: the last finished result
        self._jobs: Dict[tuple, tuple] = {}           # per volume: (inputs key, future)
        self._want: Dict[tuple, tuple] = {}           # per volume: the newest inputs asked (a job takes them at start)
        self._lost: Dict[tuple, tuple] = {}           # per volume: (result, the instant it stopped being the present)
        self._asked: Dict[tuple, list] = {}          # per volume: [(inputs key, first instant asked)], the latest last
        self._lock = threading.Lock()
        self.finished = 0                             # (RT-6) results finished so far: the "sky" trigger reads it
        self.max_age_s: Optional[float] = None        # (RT-6, #30) get()'s max_age_s when none is given
        self.turn_reuse_deg = 0.0                     # (RT-6b, [D] #60)
        self.stats = {"fresh": 0, "near": 0, "stale": 0, "started": 0, "waited": 0, "wait_s": 0.0, "slowed": 0,
                      "slow_s": 0.0}

    @property
    def lock(self):
        return self.live._lock

    def close(self) -> None:
        self._ex.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def _sig(eff: Optional[dict]) -> tuple:
        if eff is None:
            return ()
        return (tuple(id(b) for b in eff.get("bodies", [])), id(eff.get("galactic")),
                json.dumps({k: v for k, v in eff.items() if k not in ("bodies", "galactic")}, sort_keys=True,
                           default=str))

    def _run(self, vid):
        with self._lock:                              # (the newest inputs of the volume, not those of the request
            key, sec, sph, m, f_ghz, eff, band_name, t_s = self._want[vid]      # that started the job)
            self._jobs[vid] = (key, self._jobs[vid][1])
        res = volume_sky(self.live, sec, sph, m, f_ghz, eff, band_name, adopted=True)
        with self._lock:
            self._last[vid] = {"key": key, "res": res, "m": m, "t_s": float(t_s), "eff": eff, "sec": dict(sec),
                               "done_wall": time.perf_counter()}
            self.finished += 1
        return res

    def _near(self, last: dict, key: tuple, sec: dict) -> bool:
        """[D] #60: the result `last` may stand for the inputs (key, sec): everything but the volume's place the same
        (its requirement, RX option, window, adopted sky: key without the mask object), and its place the same turned
        by less than turn_reuse_deg on the faces."""
        tol = float(self.turn_reuse_deg)
        a = last.get("sec")
        if tol <= 0.0 or a is None or last["key"][1:] != key[1:]:
            return False
        turned = ("frame_m", "frame_eps_offset_deg", "_relief")
        if any(repr(a.get(k)) != repr(sec.get(k)) for k in mo.SECTOR_GEOMETRY_FIELDS if k not in turned):
            return False
        m0, m1 = a.get("frame_m"), sec.get("frame_m")
        if m0 is None or m1 is None:
            return False
        from radar.rt.mission import _turn_deg, turn_code
        if _turn_deg(m1, m0) >= tol:
            return False
        if abs(float(sec.get("frame_eps_offset_deg", 0.0)) - float(a.get("frame_eps_offset_deg", 0.0))) >= tol:
            return False
        r0, r1 = a.get("_relief"), sec.get("_relief")
        return r0 == r1 or (bool(r0) and bool(r1) and turn_code(r0, m0, m1) == r1)

    def _start(self, vid, key) -> tuple:
        """(under the lock) The volume's job started when none runs or the last one ended on other inputs."""
        job = self._jobs.get(vid)
        if job is None or (job[1].done() and (job[0] != key or job[1].exception() is not None)):
            job = self._jobs[vid] = (key, None)
            job = self._jobs[vid] = (key, self._ex.submit(self._run, vid))
            self.stats["started"] += 1
        return job

    def get(self, sec: dict, sph: "mo.Sphere", m: np.ndarray, f_ghz: float, sky: Optional[dict], t_s: float,
            band_name: str = "S", max_age_s: Optional[float] = None) -> Optional[tuple]:
        """((summary, keep), S surface data, the mask it was computed on, age s) of the volume at scenario time t_s,
        or None (no result yet and not wait_first). max_age_s: see the class docstring."""
        if max_age_s is None:
            max_age_s = self.max_age_s
        eff = self.live.effective(sky)                # (the adoption only: fast, never blocked by the worker)
        # (RT-6b: a volume relieved and the same volume in full are two slots: one slot let the second request of an
        # update replace the first, whose sky was then never computed again and aged with the lag)
        vid = (str(sec.get("id")), band_name, float(f_ghz), bool(sec.get("_relief")))
        key = (id(m), mo._env_key(sec), sph.window, mo.rx_sll_db(sec), self._sig(eff))
        with self._lock:
            last = self._last.get(vid)
            if last is not None and last["key"] == key:
                self.stats["fresh"] += 1
                self._lost.pop(vid, None)
                (summary, keep), se = last["res"]
                return (summary, keep), se, last["m"], 0.0
            if last is not None and self._near(last, key, sec):      # ([D] #60: the volume turned a little only)
                self.stats["near"] += 1
                self._lost.pop(vid, None)
                (summary, keep), se = last["res"]
                return (summary, keep), se, last["m"], 0.0
            self._want[vid] = (key, sec, sph, m, f_ghz, eff, band_name, t_s)
            hist = self._asked.setdefault(vid, [])
            if not hist or hist[-1][0] != key:
                hist.append((key, float(t_s)))
                del hist[:-64]
            job = self._start(vid, key)
        if last is not None and max_age_s is not None:          # (RT-6, #30: too old, waited for)
            with self._lock:
                t_l = self._lost_at(vid, last, t_s)
            if float(t_s) - t_l > float(max_age_s):
                t0 = time.perf_counter()
                for _ in range(2):                    # (the running job, then one of the newest inputs if needed)
                    try:
                        job[1].result()
                    except Exception:  # noqa: BLE001 -- a failed job: the last result kept
                        break
                    with self._lock:
                        last = self._last.get(vid)
                        if last is not None and last["key"] == key:
                            break
                        job = self._start(vid, key)
                self.stats["slowed"] += 1
                self.stats["slow_s"] += time.perf_counter() - t0
                with self._lock:
                    if last is not None and last["key"] == key:
                        self._lost.pop(vid, None)
                        (summary, keep), se = last["res"]
                        return (summary, keep), se, last["m"], 0.0
        if last is None:
            if not self.wait_first:
                return None
            t0 = time.perf_counter()
            job[1].result()
            self.stats["waited"] += 1
            self.stats["wait_s"] += time.perf_counter() - t0
            with self._lock:
                last = self._last[vid]
            (summary, keep), se = last["res"]
            return (summary, keep), se, last["m"], max(0.0, float(t_s) - last["t_s"])
        self.stats["stale"] += 1
        with self._lock:
            t_l = self._lost_at(vid, last, t_s)
        (summary, keep), se = last["res"]
        return (summary, keep), se, last["m"], max(0.0, float(t_s) - t_l)

    def _lost_at(self, vid, last: dict, t_s: float) -> float:
        """(under the lock; [D] #52) the instant the result last stopped being the present one: the first instant after
        its inputs' at which other inputs were asked."""
        lost = self._lost.get(vid)
        if lost is None or lost[0] is not last:
            t_l = next((t_ for k_, t_ in self._asked.get(vid, []) if t_ >= last["t_s"] and k_ != last["key"]),
                       float(t_s))
            lost = self._lost[vid] = (last, min(float(t_s), t_l))
        return lost[1]

    def pending(self) -> int:
        with self._lock:
            return sum(1 for _k, f in self._jobs.values() if not f.done())
