#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-3 (a) -- the live sky of a volume (Documentation/Realtime_pointing_model.md section 9).

volume_sky(live, sec, sph, m, f) gives, for one volume resolved in the ship frame at the present attitude, what the
planner's optimizer._sky_and_env gives (the S sky summary with its budget T_sys, the keep share of every raster cell,
the S surface data), with the planner's own functions and in the same order of operations, so the result is the same
bit for bit; what changes is what is computed again when the attitude or the orbit moves:

  - per evaluation direction (a raster cell, or its block centre, seen by one face: key cell x 4 + face) and per
    sub-point of a refined cell, each body's rise (radar/rf/sky.body_rise_k, the expensive part: 95 % of a plan swap on
    KKV test) is kept in a layer per body (_Layer). A layer is reused while its body moved less than
    tool.display.rt.sky_body_reuse_deg in the ship frame and its angular radius changed less than
    tool.display.rt.sky_body_reuse_dist_pct (0 / 0: a new layer at every move, exact); KKV test's Moon, fixed in the
    ship frame, is computed once for the whole run;
  - the structure noise, the blockage and the structure mask (ship frame, sky-free) and the stand-off jammers are kept
    per evaluation direction for the run (_Fixed);
  - the galactic rise (it turns with the attitude, a formula) is computed at every call, the galactic frame reused
    within the same angle (lever a);
  - the refinement (optimizer._refine_cells: cells near a body's limb, a small body, a jammer, or in a hot block) is
    redone from the layers, the surfaces (range classes, clutter ratios, no-volume cells: they depend on the volume and
    the orbit) by the planner's optimizer._environment_surfaces on the volume's evaluation directions.

The result is kept per (volume place, sky state); the sky state is the layers in use plus the galactic frame and the
surfaces (a ship that does not turn and a sky that does not move cost one dictionary look-up).
"""
from __future__ import annotations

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


class _Layer:
    """One body's rise (K) at evaluation keys (cell x 4 + face) and at the REFINE_SUB^2 sub-points of refined cells,
    filled when asked (the planner's body_rise_k, per face as optimizer._sky_and_env / sky.rise_k call it)."""

    def __init__(self, body: "skym.Body", band_name: str, f_ghz: float, sll: float, n_cells: int):
        self.body, self.band_name, self.f, self.sll = body, band_name, float(f_ghz), float(sll)
        self.val = np.full(4 * n_cells, np.nan)
        self.sub_row = np.full(n_cells, -1, dtype=np.int64)
        self.sub = np.zeros((0, mo.REFINE_SUB * mo.REFINE_SUB))
        self.calls = 0

    def at(self, keys: np.ndarray, dirs: np.ndarray) -> np.ndarray:
        """Rise at the unique evaluation keys `keys` (directions dirs, one per key)."""
        v = self.val[keys]
        miss = np.flatnonzero(np.isnan(v))
        if len(miss):
            own = keys[miss] % 4
            fr = _frames()
            out = np.zeros(len(miss))
            for k in np.unique(own):
                s = own == k
                out[s] = skym.body_rise_k(self.body, self.band_name, self.f, self.sll, fr[int(k)], dirs[miss[s]])
            self.val[keys[miss]] = out
            v[miss] = out
            self.calls += 1
        return v

    def sub_at(self, cells: np.ndarray, own: np.ndarray, dirs: np.ndarray) -> np.ndarray:
        """Rise at the sub-points of the refined cells `cells` (owner faces own; dirs [cells x n2, 3]), flat."""
        n2 = self.sub.shape[1]
        rows = self.sub_row[cells]
        miss = np.flatnonzero(rows < 0)
        if len(miss):
            fr = _frames()
            sel_pts = (miss[:, None] * n2 + np.arange(n2)[None, :]).ravel()
            ow = np.repeat(own[miss], n2)
            d = dirs[sel_pts]
            out = np.zeros(len(sel_pts))
            for k in np.unique(ow):
                s = ow == k
                out[s] = skym.body_rise_k(self.body, self.band_name, self.f, self.sll, fr[int(k)], d[s])
            base = len(self.sub)
            self.sub = np.vstack([self.sub, out.reshape(-1, n2)])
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

    def at(self, keys: np.ndarray, dirs: np.ndarray) -> Tuple[Dict[str, np.ndarray], np.ndarray, np.ndarray]:
        miss = np.flatnonzero(~self.done[keys])
        if len(miss):
            parts, masked, f_block = mo._environment_fixed(self.band_name, self.f, self.sll, dirs[miss],
                                                           keys[miss] % 4, self.jam_sky)
            kk = keys[miss]
            for k in self.names:
                self.parts[k][kk] = parts[k]
            self.masked[kk], self.f_block[kk] = masked, f_block
            self.done[kk] = True
        return {k: self.parts[k][keys] for k in self.names}, self.masked[keys], self.f_block[keys]

    def sub_at(self, cells: np.ndarray, own: np.ndarray, dirs: np.ndarray) -> Dict[str, np.ndarray]:
        n2 = mo.REFINE_SUB * mo.REFINE_SUB
        rows = self.sub_row[cells]
        miss = np.flatnonzero(rows < 0)
        if len(miss):
            sel_pts = (miss[:, None] * n2 + np.arange(n2)[None, :]).ravel()
            ow = np.repeat(own[miss], n2)
            d = dirs[sel_pts]
            jams = env.jammers(self.jam_sky)
            st = np.zeros(len(d))
            jp = {f"jammer {j.id}": np.zeros(len(d)) for j in jams}
            for k in np.unique(ow):                  # (optimizer._subsampled_rise)
                sel = ow == k
                st[sel] = env.structure_rise_k(int(k), d[sel], self.band_name, self.f, self.sll)
                for jid, v in env.jammer_rise_k(jams, int(k), d[sel], self.band_name, self.f, self.sll).items():
                    jp[f"jammer {jid}"][sel] = v
            new = dict(structure=st, **jp)
            base = len(self.sub["structure"])
            for k in self.names:
                self.sub[k] = np.vstack([self.sub[k], new[k].reshape(-1, n2)])
            self.sub_row[cells[miss]] = base + np.arange(len(miss))
            rows = self.sub_row[cells]
        return {k: self.sub[k][rows].ravel() for k in self.names}


def _body_close(a: "skym.Body", b: "skym.Body", deg: float, dist: float) -> bool:
    """b (now) may use a's layer: same body, moved less than deg, radius changed less than dist (relative)."""
    if (a.id, a.type, a.tb_k) != (b.id, b.type, b.tb_k):
        return False
    if a == b:
        return True
    if deg <= 0.0 and dist <= 0.0:
        return False
    cos_ab = max(-1.0, min(1.0, sum(x * y for x, y in zip(a.c, b.c))))
    if math.degrees(math.acos(cos_ab)) >= deg:
        return False
    return a.radius_rad <= 0.0 or abs(b.radius_rad / a.radius_rad - 1.0) < dist


class LiveSky:
    """The live sky of every volume at one frequency per volume (layers per band, frequency and RX option)."""

    def __init__(self, reuse_deg: Optional[float] = None, reuse_dist_pct: Optional[float] = None):
        self.reuse_deg = float(P.get(_T + "sky_body_reuse_deg") if reuse_deg is None else reuse_deg)
        self.reuse_dist = float(P.get(_T + "sky_body_reuse_dist_pct") if reuse_dist_pct is None
                                else reuse_dist_pct) / 100.0
        self._layers: Dict[tuple, Dict[str, _Layer]] = {}
        self._fixed: Dict[tuple, _Fixed] = {}
        self._out: Dict[tuple, tuple] = {}
        self._lock = threading.RLock()
        self.stats = {"layers_built": 0, "kept": 0, "computed": 0}

    def layers(self, sky_obj: "skym.Sky", band_name: str, f: float, sll: float, n_cells: int) -> List[_Layer]:
        """The layer of each body of the sky now: the one in use if the body stayed within the reuse thresholds, else
        a new one (the old dropped)."""
        d = self._layers.setdefault((band_name, float(f), float(sll), n_cells), {})
        out = []
        for b in sky_obj.bodies:
            lay = d.get(b.id)
            if lay is None or not _body_close(lay.body, b, self.reuse_deg, self.reuse_dist):
                lay = d[b.id] = _Layer(b, band_name, f, sll, n_cells)
                self.stats["layers_built"] += 1
            out.append(lay)
        for k in [k for k in d if k not in {b.id for b in sky_obj.bodies}]:
            del d[k]
        return out

    def galactic(self, sky_obj: "skym.Sky") -> Tuple[Optional[tuple], Optional[tuple]]:
        """The galactic frame (pole, centre) used now: the one in use while both moved less than the reuse angle in the
        ship frame (lever a: "every body and the galactic frame"), else the sky's."""
        now = (sky_obj.pole, sky_obj.centre)
        used = getattr(self, "_gal", None)
        if used is not None and used != now and None not in now and None not in used and self.reuse_deg > 0.0:
            ang = max(math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))
                      for a, b in zip(used, now))
            if ang < self.reuse_deg:
                return used
        self._gal = now
        return now

    def fixed(self, band_name: str, f: float, sll: float, sky: Optional[dict], n_cells: int) -> _Fixed:
        jk = json.dumps((sky or {}).get("jammers", []), sort_keys=True)
        key = (band_name, float(f), float(sll), jk, n_cells)
        got = self._fixed.get(key)
        if got is None:
            got = self._fixed[key] = _Fixed(band_name, f, sll, sky, n_cells)
        return got


def _state_key(sky_obj: "skym.Sky", lays: List[_Layer], sky: Optional[dict]) -> tuple:
    """What the result depends on besides the volume: the bodies' layers (their bodies), the galactic frame, the
    surfaces (orbit) and jammers of the sky."""
    surf = list(env.surfaces(sky))
    return (tuple((id(l), l.body) for l in lays), sky_obj.pole, sky_obj.centre, tuple(surf),
            json.dumps((sky or {}).get("jammers", []), sort_keys=True))


def volume_sky(live: LiveSky, sec: dict, sph: "mo.Sphere", m: np.ndarray, f_ghz: float, sky: Optional[dict],
               band_name: str = "S", stats: Optional[dict] = None) -> Tuple[Tuple[dict, np.ndarray], Optional[dict]]:
    """((summary, keep), S surface data) of a volume, as optimizer._sky_and_env(sec, sph, m, f, band, sky) (module
    docstring). sec: the volume resolved in the ship frame (its relief in "_relief", in m too); m: its mask."""
    with live._lock:
        return _volume_sky(live, sec, sph, m, f_ghz, sky, band_name, stats)


def _volume_sky(live, sec, sph, m, f_ghz, sky, band_name, stats):
    t_start = time.perf_counter()
    sll, tol = mo.rx_sll_db(sec), sec.get("short_tol", mo.SHORT_TOL)
    band = rm.BANDS[band_name]
    sky_now = skym.parse(sky)
    n_cells = sph.phi.size
    lays = live.layers(sky_now, band_name, f_ghz, sll, n_cells)
    pole, centre = live.galactic(sky_now)
    sky_obj = skym.Sky(tuple(lay.body for lay in lays), pole, centre)      # (the sky now, or the one reused)
    okey = (mo.sector_geometry_key(sec), mo._env_key(sec), sph.window, float(f_ghz), band_name, sll, tol,
            _state_key(sky_obj, lays, sky))
    hit = live._out.get(okey)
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

    def rise_at(keys: np.ndarray) -> Tuple[np.ndarray, Dict[str, np.ndarray], np.ndarray]:
        """skym.rise_k at the unique evaluation keys (galactic + each body, in the planner's order)."""
        cell = keys // 4
        dirs = skym.unit(sph.phi.flat[cell], sph.eps.flat[cell])
        parts = {"galactic": skym.galactic_rise_k(sky_obj, dirs, f_ghz)}
        for lay in lays:
            parts[lay.body.id] = lay.at(keys, dirs)
        return sum(parts.values()), parts, dirs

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
                rise_b, _, _ = rise_at(uk)
                hot = rm.t_sys_with_rise(band, rise_b) > band.t_sys_k * rm.db_to_lin(mo.REFINE_RISE_DB)
                fine |= hot[np.ravel(inv)]
        ri, rj = np.where(fine, ii, ri), np.where(fine, jj, rj)
        uk, inv = np.unique((ri * n_eps + rj) * 4 + own, return_inverse=True)
        inv = np.ravel(inv)
        cell, r_own = uk // 4, uk % 4
        rise, parts, dirs = rise_at(uk)
        e_parts, masked, f_block = fix.at(uk, dirs)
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
            ph = (sph.phi[si, sj][:, None] + a.ravel()[None, :] * dphi).ravel()
            ep = (sph.eps[si, sj][:, None] + b_.ravel()[None, :] * deps).ravel()
            sdirs = skym.unit(ph, ep)
            cells_s = si * n_eps + sj
            sub_parts = {"galactic": skym.galactic_rise_k(sky_obj, sdirs, f_ghz)}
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
    live._out[okey] = out
    if len(live._out) > 256:
        live._out.pop(next(iter(live._out)))
    if stats is not None:
        stats["computed_s"] = stats.get("computed_s", 0.0) + time.perf_counter() - t_start
    return out


def factor_of(summary: dict) -> float:
    """The range factor of the sky noise, (T_sys cold / T_sys budget)^(1/4) (optimizer.search_positions)."""
    t_b = summary["t_sys_budget_k"]
    return (summary["t_sys_cold_k"] / t_b) ** 0.25 if t_b else 1.0
