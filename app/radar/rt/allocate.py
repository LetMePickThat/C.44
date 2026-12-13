#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-1 -- the live per-volume waveform choice (Documentation/Realtime_pointing_model.md).

volume_plan(library, positions per spacing) redoes, for one volume, the choice a RULES LIGHT plan makes at its
frequency (optimizer._best_plan, rules branch, without the frequency search): for each spacing of the library, the
ranges of the candidates (radar/rt/library.py), the dominated ones pruned (optimizer.prune_dominated), the joint
per-bin choice of optimizer._plan_waveforms (THE SAME function: the dynamic programme over the 5-deg groups, at most
max_wf_per_sector waveforms, the energy / time sweep against the face power), the self-protection jammer's R5 (b)
alternative; then the spacing ranked by the planner's own key (optimizer.rank_plans). Output: the volume's plan in
the format of the planner's "_plan" plus its loads per face (energy and time fractions at its asked revisit).

Not here: the mission-level allocation between volumes (RT-4: solve_greedy, just need, margin reuse), the relief
between volumes, the sky and clutter (RT-3: the factor is an input, 1 = cold sky).
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional

import numpy as np

from radar.plan import optimizer as mo
from radar.rt.library import VolumeLibrary


def _put(lib: VolumeLibrary, name: str, key: tuple, value, size: int = 64) -> None:
    d = getattr(lib, name, None)
    if d is None:
        d = {}
        setattr(lib, name, d)
    d[key] = value
    if len(d) > size:
        d.pop(next(iter(d)))


def volume_plan(lib: VolumeLibrary, positions: Dict[float, np.ndarray], factor: float = 1.0,
                unscanned: float = 0.0, main_lobe_surface: bool = False) -> Optional[dict]:
    """The LIGHT choice of one volume from its library and its live positions ({spacing: [4, nb]}, radar/rt/
    geometry.positions); factor: the sky's range factor (T_sys cold / budget)^(1/4) (RT-3; 1 = cold sky). None when
    the volume has no position. Keys: freq_ghz, beam_spacing_hpbw, choice, wf, pfa, pulse_scale, range_km, short,
    positions (per bin), faces {k: positions, energy_fraction, time_fraction}, short_frac, objective, solved (Pfa
    levels solved now), alloc_s."""
    t0 = time.perf_counter()
    f = lib.freq_ghz
    costs = lib.costs()
    e_fa = float(lib.sec.get("_fa_energy_J", 0.0))
    done: List[tuple] = []
    solved = 0
    for sp in lib.spacings:
        P = np.asarray(positions[float(sp)], dtype=float)
        if P.sum() <= 0:
            continue
        r, r_q, fit, pfas, n = lib.ranges(sp, float(P.sum()), factor, main_lobe_surface)
        solved += n
        r_cols = lib.r_want
        col_bin = np.arange(P.shape[1])
        quiet = bool(r_q is not None and fit.any()
                     and mo._short_columns(P, r_q, r_cols) < mo._short_columns(P, r, r_cols))
        if quiet:
            r = r_q                                   # (optimizer._freq_ranges, P4 R5 b)
        # the same inputs give the same plan: kept per (spacing, ranges, positions) -- a volume whose positions and
        # sky do not move costs nothing at an update
        rkey = (sp, tuple(pfas), float(factor), bool(main_lobe_surface), quiet)
        pkey = rkey + (P.tobytes(),)
        plan = lib._plan_cache.get(pkey) if hasattr(lib, "_plan_cache") else None
        if plan is None:
            keep = lib._keep_cache.get(rkey) if hasattr(lib, "_keep_cache") else None
            c_f = costs
            if e_fa > 0.0:
                c_f = costs.with_extra(np.array([float(lib.cells[sp][j]) * pfas[j] * e_fa
                                                 for j in range(len(lib.cands))]))
            if keep is None:
                keep = mo.prune_dominated(r, c_f.keys)
                _put(lib, "_keep_cache", rkey, keep)
            plan = mo._plan_waveforms(P, r[keep], c_f.subset(keep), r_cols, lib.rr, lib.p_avg_max_w, lib.max_wf,
                                      lib.short_tol, col_bin)
            if plan is not None:
                plan.choice = np.where(plan.choice >= 0, keep[np.maximum(plan.choice, 0)], -1)
            _put(lib, "_plan_cache", pkey, plan if plan is not None else False)
        elif plan is False:
            plan = None
        done.append((f, P, float(unscanned), plan, None, pfas, factor, col_bin, r_cols, float(sp)))
    best = mo.rank_plans(done, lib.short_tol)
    if best is None:
        return None
    f, P, _, plan, _, pfas, _, _, _, sp = best
    p_tot = P.sum(axis=0)
    faces = {k: {"positions": float(P[k].sum()), "energy_fraction": float(plan.fe[k]),
                 "time_fraction": float(plan.ft[k])} for k in range(4) if P[k].sum() > 0}
    return {"id": lib.id, "freq_ghz": f, "beam_spacing_hpbw": sp, "choice": plan.choice.copy(),
            "wf": [lib.cands[c] if c >= 0 else None for c in plan.choice],
            "pfa": [pfas[c] if c >= 0 else None for c in plan.choice],
            "pulse_scale": [float(s) for s in plan.s_bin],
            "range_km": [float(x) for x in plan.r_bin],
            "short": [bool(x < lib.r_want) for x in plan.r_bin],
            "positions": [float(x) for x in p_tot], "faces": faces,
            "e_bin": plan.e_bin.copy(), "t_bin": plan.t_bin.copy(),
            "short_frac": float(plan.short_frac), "objective": float(plan.objective),
            "solved": solved, "alloc_s": time.perf_counter() - t0}
