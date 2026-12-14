#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-1 -- the live per-volume waveform choice (Documentation/radar/Realtime_pointing_model.md).

volume_plan(library, positions per spacing) redoes, for one volume, the choice a RULES LIGHT plan makes at its
frequency (optimizer._best_plan, rules branch, without the frequency search): for each spacing of the library, the
ranges of the candidates (radar/rt/library.py), the dominated ones pruned (optimizer.prune_dominated), the joint
per-bin choice of optimizer._plan_waveforms (THE SAME function: the dynamic programme over the 5-deg groups, at most
max_wf_per_sector waveforms, the energy / time sweep against the face power), the self-protection jammer's R5 (b)
alternative; then the spacing ranked by the planner's own key (optimizer.rank_plans). Output: the volume's plan in
the format of the planner's "_plan" plus its loads per face (energy and time fractions at its asked revisit).

Not here: the mission-level allocation between volumes (RT-4: solve_greedy, just need, margin reuse), the relief
between volumes. The sky and the surfaces are inputs (RT-3: radar/rt/livesky.py gives the factor, the keep mask and
the S surface data, radar/rt/surface.py the columns of a volume that sees a surface); live_plan() chains them.
"""
from __future__ import annotations

import copy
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
                unscanned: float = 0.0, main_lobe_surface: bool = False,
                cols: Optional[Dict[float, tuple]] = None, spacings: Optional[tuple] = None,
                share: Optional[List[float]] = None, nulled: Optional[List[int]] = None) -> Optional[dict]:
    """The LIGHT choice of one volume from its library and its live positions ({spacing: [4, nb]}, radar/rt/
    geometry.positions); factor: the sky's range factor (T_sys cold / budget)^(1/4) (radar/rt/livesky; 1 = cold sky);
    main_lobe_surface: a surface in the volume's main lobe (the staggered trains left out, as the planner);
    cols: {spacing: radar/rt/surface.columns(...)} for a volume that sees surfaces (the planner's columns = bin x
    requirement class, its plan then brought back to bins as optimizer._plan_to_bins); spacings: the spacings
    evaluated (None: every spacing of the library; [D] #23 the one in play only between re-rankings).
    PROC-B (user 14 December 2026): share, the volume's share of each face's compute limits (optimizer.compute_shares;
    None: alone on its faces), nulled: the jammers each face nulls (compute.nulled_from_sky; None: none); the choice is
    the planner's optimizer.plan_in_compute with optimizer.compute_need, and its revisit rule compute.stretch_rule
    (the library's ranges stay those of the revisit asked: a stretched revisit re-plans the loads, not the ranges).
    None when the volume has no position. Keys: freq_ghz, beam_spacing_hpbw, choice, wf, pfa, pulse_scale, range_km,
    short, positions (per bin), faces {k: positions, energy_fraction, time_fraction}, short_frac, objective, solved
    (Pfa levels solved now), alloc_s, evaluated (the spacings evaluated), rr_s (the revisit planned), compute_excluded,
    compute_limit (None, or the DEGRADED / NOK record of compute.stretch_rule)."""
    from radar.plan import compute
    t0 = time.perf_counter()
    f = lib.freq_ghz
    costs = lib.costs()
    e_fa = float(lib.sec.get("_fa_energy_J", 0.0))
    shares = [1.0] * 4 if share is None else [float(x) for x in share]
    null_ = [0] * 4 if nulled is None else [int(x) for x in nulled]
    ckey = (tuple(shares), tuple(null_))
    st = {"solved": 0, "done": []}

    def plan_at(rr: float, least: bool):
        done: List[tuple] = []
        st["info"] = {}
        for sp in (lib.spacings if spacings is None else spacings):
            sp = float(sp)
            c_in = (cols or {}).get(sp)
            if c_in is not None:                          # (surfaces: the planner's columns, radar/rt/surface.py)
                P, r, col_bin, r_cols, quiet, pfas = c_in
                P = np.asarray(P, dtype=float)
                if P.sum() <= 0:
                    continue
                pkey = ("cols", sp, P.tobytes(), r.tobytes(), col_bin.tobytes(), np.asarray(r_cols).tobytes())
                rkey = ("cols", sp, tuple(pfas), r.tobytes())
            else:
                P = np.asarray(positions[sp], dtype=float)
                if P.sum() <= 0:
                    continue
                r, r_q, fit, pfas, n = lib.ranges(sp, float(P.sum()), factor, main_lobe_surface)
                st["solved"] += n
                r_cols = lib.r_want
                col_bin = np.arange(P.shape[1])
                quiet = bool(r_q is not None and fit.any()
                             and mo._short_columns(P, r_q, r_cols) < mo._short_columns(P, r, r_cols))
                if quiet:
                    r = r_q                                   # (optimizer._freq_ranges, P4 R5 b)
                # the same inputs give the same plan: kept per (spacing, ranges, positions) -- a volume whose
                # positions and sky do not move costs nothing at an update
                rkey = (sp, tuple(pfas), float(factor), bool(main_lobe_surface), quiet)
                pkey = rkey + (P.tobytes(),)
            # (PROC-B) the plan of every candidate kept per (inputs, revisit), as before; its compute check runs at
            # every update (the waveforms it uses, cached costs), the plan within the limits kept per shares too
            pkey = pkey + (float(rr),)
            c_f = costs
            if e_fa > 0.0:
                c_f = costs.with_extra(np.array([float(lib.cells[sp][j]) * pfas[j] * e_fa
                                                 for j in range(len(lib.cands))]))
            plan0 = lib._plan_cache.get(pkey) if hasattr(lib, "_plan_cache") else None
            keep = None
            if plan0 is None or least:
                keep = lib._keep_cache.get(rkey) if hasattr(lib, "_keep_cache") else None
                if keep is None:
                    keep = mo.prune_dominated(r, c_f.keys)
                    _put(lib, "_keep_cache", rkey, keep)
            if plan0 is None:
                plan0 = mo.plan_all(P, r, c_f, r_cols, rr, lib.p_avg_max_w, lib.max_wf, lib.short_tol, col_bin, keep)
                _put(lib, "_plan_cache", pkey, plan0 if plan0 is not None else False)
            need = mo.compute_need(dict(lib.sec, _grid_spacing=sp, _compute_share=shares), lib.cands, f,
                                   P.sum(axis=1), rr, null_)
            ckey_p = pkey + (bool(least),) + ckey
            got = lib._cplan_cache.get(ckey_p) if hasattr(lib, "_cplan_cache") else None
            if got is None:
                plan, info = mo.plan_in_compute(P, r, c_f, r_cols, rr, lib.p_avg_max_w, lib.max_wf, lib.short_tol,
                                                col_bin, need, least=least, keep=keep,
                                                plan0=None if plan0 is False else plan0)
                if info["excluded"] or least:         # (a plan within the limits: kept per shares)
                    _put(lib, "_cplan_cache", ckey_p, (plan, info))
            else:
                plan, info = got
            if plan is not None:
                plan.compute = info
            done.append((f, P, float(unscanned), plan, None, pfas, factor, col_bin, r_cols, sp))
            st["info"][sp] = info
        st["done"] = done
        best = mo.rank_plans(done, lib.short_tol)
        if least:
            return best, None
        if best is not None:
            return best, mo.compute_stretch(best)
        return None, mo.compute_stretch(None, st["info"])

    best, rr_s, limit = compute.stretch_rule(plan_at, float(lib.rr))
    done = st["done"]
    if best is None:
        return None
    f, P, _, plan, _, pfas, _, col_bin, r_cols, sp = best
    if len(col_bin) != int(col_bin.max()) + 1:          # (columns back to 1-deg bins, optimizer._best_plan)
        plan = copy.copy(plan)
        P = mo._plan_to_bins(P, plan, col_bin, r_cols)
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
            "solved": st["solved"], "alloc_s": time.perf_counter() - t0,
            "evaluated": tuple(float(x[9]) for x in done), "pfa_level": tuple(pfas),
            "rr_s": float(rr_s), "compute_excluded": int((getattr(plan, "compute", None) or {}).get("excluded", 0)),
            "compute_limit": limit,
            "_plan_obj": plan, "_P": P}                   # (RT-4: the faces and the face overlap, radar/rt/mission.py)


def live_plan(live, sec: dict, sky: Optional[dict], eps_min: float = -90.0, eps_max: float = 90.0,
              lib: Optional[VolumeLibrary] = None, spacings: Optional[tuple] = None,
              times: Optional[dict] = None, t_s: float = 0.0) -> Optional[dict]:
    """RT-1 + RT-2 + RT-3 for one volume at the present attitude and orbit, nothing from a precomputed plan: the
    library (built when missing), the planner's mask (radar/rt/geometry.mask), the live sky (radar/rt/livesky.volume_sky: factor, keep, surface
    data), the positions without the blinded cells (radar/rt/geometry.positions), the surface columns when the volume
    sees a surface (radar/rt/surface.columns), the choice (volume_plan). live: a livesky.LiveSky kept across updates;
    sec: the volume resolved in the ship frame (its relief in "_relief" when RT-4 gives one); times: per stage (s).
    live may be a livesky.BackgroundSky ([D] #30): the sky is then its last finished result for the volume (its age
    in "sky_age_s", scenario seconds since it stopped being the present one, RT-6 [D] #52; t_s: the present time), the
    positions are the live ones without the cells that result blinds, and a volume that sees a surface plans its
    columns on the mask the result was computed on (the surface data belong to it). {"sky_pending": True} when no
    result exists yet (BackgroundSky without wait_first)."""
    from radar.rt import geometry as geo, library as rtl, livesky as ls, surface as sf
    tm = times if times is not None else {}

    def lap(name: str, t: float) -> float:
        now = time.perf_counter()
        tm[name] = tm.get(name, 0.0) + now - t
        return now

    t = time.perf_counter()
    sph = mo._sphere(eps_min, eps_max)
    if lib is None:
        lib = rtl.library(sec, sky, lambda f_, sps: geo.positions(sec, f_, sps, eps_min, eps_max))
    f = lib.freq_ghz
    t = lap("library", t)
    m = geo.mask(sec, sph)
    t = lap("mask", t)
    if isinstance(live, ls.BackgroundSky):
        got = live.get(sec, sph, m, f, sky, t_s)
        if got is None:
            return {"id": lib.id, "sky_pending": True}
        (summary, keep), se, m_sky, age = got
    else:
        (summary, keep), se = ls.volume_sky(live, sec, sph, m, f, sky)
        m_sky, age = m, 0.0
    factor = ls.factor_of(summary)
    mls = bool(summary.get("main_lobe_surface"))
    t = lap("sky", t)
    sps = tuple(lib.spacings if spacings is None else spacings)
    pos = geo.positions(sec, f, sps, eps_min, eps_max, blind=geo.blind_cells(keep, m))
    t = lap("positions", t)
    cols = None
    if sf.has_surfaces(se):
        # (a stale result: the columns on the mask its surface data belong to, the live position count for the Pfa)
        cols = {float(sp): sf.columns(lib, sec, sph, m_sky, float(sp), float(pos[float(sp)].sum()), se, summary,
                                      factor)
                for sp in sps if pos[float(sp)].sum() > 0}
    t = lap("columns", t)
    from radar.plan import compute                  # (PROC-B: the volume's share of the faces' compute, the nulling)
    vp = volume_plan(lib, pos, factor, 0.0, mls, cols, sps, sec.get("_compute_share"), compute.nulled_from_sky(sky))
    lap("choice", t)
    if vp is not None:
        vp.update({"sky_factor": factor, "sky": summary, "surfaces": cols is not None, "sky_age_s": float(age),
                   # (RT-5) the volume's library (its look-table rows kept there), mask and the live sky's keep share
                   # (the scan's, radar/rt/play.ScanKeeper)
                   "_lib": lib, "_mask": m, "_keep": keep})
    return vp


class LiveChoice:
    """[D] #23 (Realtime_pointing_model.md, RT-3 c): per volume, only the spacing in play is evaluated at an update;
    the library's spacings are ranked again when tool.display.rt.rerank_period_s of scenario time has passed since the
    last ranking, or when the volume's Pfa level (its candidates' Pfas at the spacing in play, which follow its
    position count) changed, or at the first update."""

    def __init__(self, period_s: Optional[float] = None):
        from infra.params import P
        self.period_s = float(P.get("tool.display.rt.rerank_period_s") if period_s is None else period_s)
        self._st: Dict[str, dict] = {}

    def plan(self, live, sec: dict, sky: Optional[dict], t_s: float, eps_min: float = -90.0, eps_max: float = 90.0,
             lib: Optional[VolumeLibrary] = None, times: Optional[dict] = None) -> Optional[dict]:
        """live_plan of the volume at scenario time t_s, with the rule above ("reranked" says which path ran)."""
        vid = str(sec.get("id"))
        st = self._st.get(vid)
        if st is not None and 0.0 <= t_s - st["t"] < self.period_s:
            vp = live_plan(live, sec, sky, eps_min, eps_max, lib, (st["sp"],), times, t_s)
            if vp is not None and not vp.get("sky_pending") and vp["pfa_level"] == st["pfa"]:
                vp["reranked"] = False
                return vp
        vp = live_plan(live, sec, sky, eps_min, eps_max, lib, None, times, t_s)
        if vp is None or vp.get("sky_pending"):
            self._st.pop(vid, None)
            return vp
        self._st[vid] = {"t": float(t_s), "sp": float(vp["beam_spacing_hpbw"]), "pfa": vp["pfa_level"]}
        vp["reranked"] = True
        return vp
