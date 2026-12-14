#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLAN -- the detailed plan the radar executes in the loop (step 6.4-1 c, decisions I1, I6, I7 of
Documentation/radar/Radar_in_the_loop_specification.md, the user, 6 December 2026).

The plan is the exact calculation KEPT WITH THE MISSION at the instant t_nav_s (ui/common/kept_results.py: {"exact", "t_s",
"mission_sig", "mission"}). A kept calculation holds the results, not the plan of each scan bin ("_plan", Python
objects): the run rebuilds it at its start with the same exact calculation (radar.plan.optimizer.run, keep_plans) on the kept
mission (its navigation and sky at t_s already in it), checks that the results are the kept ones (compare(): every
value equal, floats within tool.loop.plan_identity_rtol relative; the "_" keys, the run's own, left out), then caches
it next to the mission (cache_path()). Refusals (PlanError): no calculation kept at that instant, the mission changed
since. A rebuilt result that differs (a model or parameter change since the calculation) is no longer refused (user,
11 December 2026: "supprime ce verrou de version"): the run plays the rebuilt plan, the current model's, and the plan
carries the differences under "differs" (the run says so).

Uses radar/ only (the radar's model), never sim/.
"""
from __future__ import annotations

import copy
import math
import os
import pickle
from typing import Callable, List, Optional, Sequence

from infra.params import P

PLAN_VERSION = 1                 # the cached file's layout
T_TOL_S = 1e-6                   # two instants this close are the same instant (as gui/kept_results.T_TOL_S)
RTOL = float(P.get("tool.loop.plan_identity_rtol"))
MAX_DIFFS = 20                   # differences listed in a refusal


class PlanError(Exception):
    pass


def select(entries: Sequence[dict], t_s: Optional[float], mission_sig: str) -> dict:
    """The kept calculation the run uses: the last one at the instant t_s (decision I1); PlanError when there is none
    or when the mission changed since (its signature)."""
    at = [e for e in entries if isinstance(e, dict) and isinstance(e.get("exact"), dict)
          and _same_instant(e.get("t_s"), t_s)]
    if not at:
        when = "without a scenario" if t_s is None else f"at t = {float(t_s):g} s"
        raise PlanError(f"no exact calculation kept {when}: run the exact calculation in the mission preparation at "
                        f"that instant, then launch the radar run again")
    entry = at[-1]
    if entry.get("mission_sig") != mission_sig:
        raise PlanError("the mission changed since its exact calculation at that instant: run the exact calculation "
                        "again in the mission preparation, then launch the radar run again")
    return entry


def _same_instant(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= T_TOL_S


def cache_path(mission_path: str, mission_sig: str, t_s: Optional[float], kind: Optional[str] = None) -> str:
    """<mission>.plan_<signature>_<t_s>[_<kind>].pkl next to the mission file (decision I7); kind: the type of plan of
    the kept calculation, its name in the file for RULES and LIGHT (user, 11 December 2026: the mission's signature
    no longer holds the type, so plans of several types at one instant need their own files)."""
    stem = os.path.splitext(mission_path)[0]
    t = "none" if t_s is None else f"{float(t_s):.3f}"
    k = "" if kind in (None, "EXACT") else f"_{str(kind).lower()}"
    return f"{stem}.plan_{mission_sig[:16]}_{t}{k}.pkl"


DIAGNOSTIC_KEYS = ("saturation", "redundancy")      # I6 b: the operator's diagnostics (and the verdict's summary)
SATURATION_WARNING_PREFIXES = ("saturation:", "saturation critique:")   # I6 b: warnings of the table and its critique


def without_diagnostics(x):
    """A result without the operator's diagnostics (I6 b): the keys DIAGNOSTIC_KEYS at every level, the verdict's
    advice of kind "redundancy" (the others renumbered), the warnings of the saturation table and of its critique
    ("saturation:", "saturation critique:")."""
    if isinstance(x, dict):
        return {k: without_diagnostics(v) for k, v in x.items() if k not in DIAGNOSTIC_KEYS}
    if isinstance(x, (list, tuple)):
        items = [v for v in x if not (isinstance(v, dict) and v.get("kind") == "redundancy")
                 and not (isinstance(v, str) and v.startswith(SATURATION_WARNING_PREFIXES))]
        items = [without_diagnostics(v) for v in items]
        if len(items) != len(x) and all(isinstance(v, dict) and "n" in v for v in items):
            items = [dict(v, n=i + 1) for i, v in enumerate(items)]
        return items
    return x


def compare(rebuilt, kept, path: str = "", out: Optional[List[str]] = None) -> List[str]:
    """The differences between a rebuilt result and the kept one (empty: identical): same keys and lengths, the same
    strings, booleans and whole numbers, floats within RTOL relative (both NaN, or equal infinities, are equal); the
    keys starting with "_" (the run's own: "_plan", "_computed_local", ...) left out."""
    out = [] if out is None else out
    if len(out) >= MAX_DIFFS:
        return out
    if isinstance(kept, dict) and isinstance(rebuilt, dict):
        ka = {k for k in kept if not str(k).startswith("_")}
        kb = {k for k in rebuilt if not str(k).startswith("_")}
        for k in sorted(ka ^ kb, key=str):
            out.append(f"{path}/{k}: {'missing' if k in ka else 'extra'} in the rebuilt result")
        for k in sorted(ka & kb, key=str):
            compare(rebuilt[k], kept[k], f"{path}/{k}", out)
        return out
    if isinstance(kept, (list, tuple)) and isinstance(rebuilt, (list, tuple)):
        if len(kept) != len(rebuilt):
            out.append(f"{path}: {len(rebuilt)} items rebuilt, {len(kept)} kept")
            return out
        for i, (a, b) in enumerate(zip(rebuilt, kept)):
            compare(a, b, f"{path}[{i}]", out)
        return out
    if _is_float(kept) or _is_float(rebuilt):
        if not (_is_number(kept) and _is_number(rebuilt)):
            out.append(f"{path}: {rebuilt!r} rebuilt, {kept!r} kept")
        elif not _close(float(rebuilt), float(kept)):
            out.append(f"{path}: {rebuilt!r} rebuilt, {kept!r} kept")
        return out
    if rebuilt != kept or type(rebuilt) is not type(kept) and not (_is_number(rebuilt) and _is_number(kept)):
        out.append(f"{path}: {rebuilt!r} rebuilt, {kept!r} kept")
    return out


def _is_float(x) -> bool:
    return isinstance(x, float) or type(x).__name__.startswith("float")


def _is_number(x) -> bool:
    return not isinstance(x, bool) and (isinstance(x, (int, float)) or type(x).__name__.startswith(("float", "int")))


def _close(a: float, b: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= RTOL * max(abs(a), abs(b))


def rebuild(entry: dict, path: Optional[str] = None, run: Optional[Callable] = None, progress_cb=None,
            **run_kw) -> dict:
    """The detailed plan of a kept calculation: {"version", "t_s", "mission_sig", "result"} (result: the exact run
    with "_plan" per sector). Read from the cache file path when it is there and of this version, else rebuilt with
    run(mission, keep_plans=True, progress_cb=...) (radar.plan.optimizer.run by default), checked against the kept result
    (PlanError listing the differences) and written to path. run_kw: passed to run (the progress file, the
    checkpoints and the stages of the exact calculation, 7 December 2026)."""
    if path and os.path.exists(path):
        try:
            with open(path, "rb") as fh:
                plan = pickle.load(fh)
            from radar.estimate import rules
            if (isinstance(plan, dict) and plan.get("version") == PLAN_VERSION
                    and plan.get("mission_sig") == entry.get("mission_sig")
                    and _same_instant(plan.get("t_s"), entry.get("t_s"))
                    and rules.planner_of(plan.get("result")) == rules.planner_of(entry.get("exact"))):
                return plan                     # (the same type of plan: user, 11 December 2026)
        except Exception:  # noqa: BLE001 -- a cache that does not read is rebuilt
            pass
    if run is None:
        from radar.plan import optimizer
        run = optimizer.run
    # I6 b (user, 6 December 2026): the operator's diagnostics (saturation table, redundancies) are not rebuilt (the
    # plan never depends on them) and are left out of the identity check on both sides
    result = run(copy.deepcopy(entry["mission"]), keep_plans=True, progress_cb=progress_cb, diagnostics=False,
                 **run_kw)
    if result.get("cancelled"):
        raise PlanError("the rebuild of the plan was cancelled")
    diffs = compare(without_diagnostics(result), without_diagnostics(entry["exact"]))
    plan = {"version": PLAN_VERSION, "t_s": entry.get("t_s"), "mission_sig": entry.get("mission_sig"),
            "result": result}
    if diffs:                       # (user, 11 December 2026: no lock; the current model's plan played, said so)
        plan["differs"] = list(diffs)
    if path:
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "wb") as fh:
            pickle.dump(plan, fh, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
    return plan


def played(plan: dict) -> dict:
    """The plan as the loop plays it with the margin reuse (user, 12 December 2026: the Player showed the plan's RR
    1 s on TEST_MOON_RV_ATTACK, the play scanned at the RR asked, 2 s: the reuse was computed, never played). Rule R1 of
    radar/plan/margin.py, per search volume of factor g > 1 (realloc_mode PRIO_SEARCH): the same plan (waveforms,
    lattice, pulse scale), the revisit RR / g (its time fraction x g on each face), the false alarms frozen per second
    (the Pfa per cell of each bin / g, its threshold raised; the false alarms per revisit / g, a live plan's per
    pointing too, RT-6). The plan itself unchanged
    (a copy); its mission_sig marked (the look tables of the played plan cached apart). No reuse: plan itself."""
    res = plan.get("result") or {}
    mr = res.get("margin_reuse") or {}
    if mr.get("realloc_mode", "PRIO_SEARCH") != "PRIO_SEARCH":
        return plan
    g = {str(s): float(v.get("g", 1.0)) for s, v in (mr.get("sectors") or {}).items()
         if float(v.get("g", 1.0) or 1.0) > 1.0 + 1e-9}
    if not g:
        return plan
    res = dict(res)
    secs = []
    for r in res.get("sectors", []):
        k = g.get(str(r.get("id")))
        if k is None or r.get("status") != "OK":
            secs.append(r)
            continue
        r = dict(r)
        r["rr_target_s"] = float(r["rr_target_s"]) / k
        r["_reuse_g"] = k                          # V6.56.1: a face shedding P5 plays the RR asked (period x g)
        r["faces"] = {f: dict(v, time_fraction=float(v.get("time_fraction", 0.0)) * k)
                      for f, v in (r.get("faces") or {}).items()}
        if r.get("_plan") is not None:
            pl = dict(r["_plan"])
            pl["pfa"] = [None if x is None else float(x) / k for x in pl.get("pfa", [])]
            r["_plan"] = pl
        secs.append(r)
    res["sectors"] = secs
    trk = res.get("tracking")
    if trk:
        trk = dict(trk)
        trk["sectors"] = [dict(t, false_alarms_per_rr_face=[float(x) / g[str(t["id"])]
                                                             for x in t.get("false_alarms_per_rr_face", [])])
                          if str(t.get("id")) in g else t for t in trk.get("sectors", [])]
        res["tracking"] = trk
    # (RT-6, 13 December 2026) a live plan's own false alarms per pointing (radar/rt/play.engine_plan: per face and
    # per scan bin, from the plan's Pfa) follow the same rule: the Pfa per cell / g
    if res.get("_fa_per_pointing"):
        res["_fa_per_pointing"] = [(sid, k, float(v) / g.get(str(sid), 1.0)) for sid, k, v in res["_fa_per_pointing"]]
    if res.get("_fa_by_bin"):
        res["_fa_by_bin"] = {sid: [float(x) / g.get(str(sid), 1.0) for x in v] for sid, v in res["_fa_by_bin"].items()}
    out = dict(plan, result=res)
    out["mission_sig"] = f"{plan.get('mission_sig')}+reuse"
    return out
