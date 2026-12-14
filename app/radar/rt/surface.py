#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-3 (b) -- the surface clutter columns of a volume that sees a surface (Moon / Earth in the
main lobe or an iso-range ring in reach; Documentation/radar/Realtime_pointing_model.md section 9).

A RULES LIGHT plan of such a volume (optimizer._freq_ranges) plans over COLUMNS = 1-deg scan bin x requirement class
(the requirement brought back in front of the surface, optimizer._surface_env_s), with, per candidate, the ranges
lowered by the clutter it cannot reject (optimizer._surface_columns: Doppler residual, clutter limit, per-column
quantile, SNR gain). columns() gives the same inputs to the live choice (radar/rt/allocate.volume_plan):

  - geometry-free, kept per volume (in its library, per spacing, candidate Pfas and class range): the candidates'
    range parts at each requirement class (optimizer._range_parts with the cumulative criterion at the class range,
    the planner's own solves, cached);
  - live: the S surface data of the volume at the present attitude and orbit (radar/rt/livesky.volume_sky: classes per
    evaluation direction, clutter ratios, no-volume cells), then the planner's optimizer._surface_columns itself.

The result is the planner's, bit for bit, for the same sky and positions.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from radar.rt.library import VolumeLibrary


def has_surfaces(se: Optional[dict]) -> bool:
    """The volume plans over columns (optimizer._freq_ranges' "surfaces")."""
    return not (se is None or (len(se["classes"]) == 1
                               and not any(float(y.max(initial=0.0)) > 0.0 for y in se["y"].values())))


def _class_parts(lib: VolumeLibrary, sp: float, fit: np.ndarray, pfas: List[float], classes) -> List[tuple]:
    """optimizer._range_parts of the fitting candidates at each class range (kept in the library, per process)."""
    memo = lib.__dict__.setdefault("_class_parts", {})
    fc = [lib.cands[c] for c in np.flatnonzero(fit)]
    pf = [pfas[c] for c in np.flatnonzero(fit)]
    crit = lib.cum
    v, rr = crit[0], crit[1]
    tgt = mo.sector_target(lib.sec)
    out = []
    for rk in classes:
        key = (float(sp), tuple(np.flatnonzero(fit)), tuple(pf), float(rk))
        got = memo.get(key)
        if got is None:
            got = memo[key] = mo._range_parts(fc, lib.freq_ghz, tgt, lib.nb, mo.rx_sll_db(lib.sec),
                                              mo.velocity_span_mps(lib.sec), pf, (v, rr, float(rk)) + crit[3:],
                                              lib.spj, float(sp))
            if len(memo) > 512:
                memo.pop(next(iter(memo)))
        out.append(got)
    return out


def columns(lib: VolumeLibrary, sec: dict, sph: "mo.Sphere", m: np.ndarray, sp: float, positions: float,
            se: dict, sky_s: dict, factor: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, bool,
                                                           List[float]]:
    """(P [4, columns], r [candidates, columns] (NaN: not fitting / not playable), column bin, requirement per column,
    quiet (the self-protection jammer left out, P4 R5 b), Pfas) of a volume that sees surfaces at spacing sp, its
    positions count (with the sky's keep) `positions`, its S surface data se and sky summary sky_s
    (radar/rt/livesky.volume_sky), as optimizer._freq_ranges."""
    memo = lib.__dict__.setdefault("_cols_cache", {})
    key = (id(se), id(sky_s), float(sp), float(positions), float(factor))
    got = memo.get(key)
    if got is not None and got[0] is se and got[1] is sky_s:     # (the same live sky object: the same columns)
        return got[2]
    out = _columns(lib, sec, sph, m, sp, positions, se, sky_s, factor)
    memo[key] = (se, sky_s, out)
    if len(memo) > 32:
        memo.pop(next(iter(memo)))
    return out


def _columns(lib, sec, sph, m, sp, positions, se, sky_s, factor):
    pfas = lib.pfas(sp, positions)
    fit = lib.fit[sp] & ~(lib.staggered & bool(sky_s.get("main_lobe_surface")))
    fit_idx = np.flatnonzero(fit)
    fc = [lib.cands[c] for c in fit_idx]
    classes = se["classes"]
    parts = _class_parts(lib, sp, fit, pfas, classes)
    ss = dict(sec, _grid_spacing=float(sp))
    tgt = mo.sector_target(lib.sec)
    Pc, rc, col_bin, r_want, _ = mo._surface_columns(ss, sph, m, lib.freq_ghz, tgt, fc, parts, se, sky_s, factor,
                                                     lib.nb)
    quiet = False
    if lib.spj is not None and len(fit_idx):
        qp = [(rn, np.full_like(rbt, np.inf), sd, lw) for rn, rbt, sd, lw in parts]
        Pq, rq, cbq, rwq, _ = mo._surface_columns(ss, sph, m, lib.freq_ghz, tgt, fc, qp, se, sky_s, factor, lib.nb)
        if mo._short_columns(Pq, rq, rwq) < mo._short_columns(Pc, rc, r_want):
            Pc, rc, col_bin, r_want, quiet = Pq, rq, cbq, rwq, True
    r = np.full((len(lib.cands), rc.shape[1]), np.nan)
    if len(fit_idx):
        r[fit_idx] = rc
    return Pc, r, col_bin, np.asarray(r_want, dtype=float), quiet, pfas
