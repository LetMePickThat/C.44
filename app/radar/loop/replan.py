#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RE-PLANNING -- the plan of the radar in the loop computed again as the mission is played (rule-based planner P6,
correction M15 of the plan fixed at t_nav, decision A2 of Documentation/RMPv2_specification.md;
Documentation/Rule_planner_specification.md).

Until P6 the engine played the exact calculation kept at t_nav for the whole scenario (A2): as the ship turns and the
bodies move, the plan's ship-frame volumes, sky and lattice drift from the world (M18 measures it). With the
rule-based planner a plan takes seconds to minutes instead of hours: every REPLAN_PERIOD_S of scenario time the radar
asks the world for the mission at that instant (its navigation and sky: the radar never computes where a body is,
the simulator gives it) and plans it again with the rules (radar/estimate/rules.plan, keep_plans), then the engine is swapped.

  Replanner      the plans to come: the instants t_k = t_nav + k x period (k >= 1), the mission at t_k (a function the
                 world side gives: mission_at(t) -> mission), the rule-based plan (the same detailed plan format as
                 radar/loop/plan.rebuild: {"version", "t_s", "mission_sig", "result"}).
  swap_engine    a new engine on the new plan, brought to the instant of the swap like a restart (M8: its scheduler
                 advanced to t without any look judged), its look ids following the old engine's (unique over the
                 run); the looks the old engine had scheduled beyond t are dropped (a re-planning interrupts them).

Radar skeleton gap A4 (user, 10 December 2026): the play also plans again when the ship has turned by
REPLAN_ATTITUDE_DEG since the instant of the plan it plays, seen in the radar's own navigation at the instant (never
the future attitude): the plan of that instant, which comes after its computing time in the played mode. One re-plan
per turn (user, 11 December 2026; LIGHT planner spec 8.15): once turned by that much, the re-plan waits until the
ship turns slower than REPLAN_SETTLE_DPS over the last second, or REPLAN_HOLD_MAX_S after the turn was first seen.

What a swap does not carry (MVP, to refine): the scheduler's state (the tasks in progress, the revisit phases: the
new plan starts its scans at t), the confirmations / tracks (out of the MVP, M9); the drift meter (M18) keeps the
t_nav plan as its reference. Uses radar/ and radar/loop/ only; the mission at t comes from the caller.
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import replace
from typing import Callable, List, Optional

from infra.params import P

from .plan import PLAN_VERSION

REPLAN_PERIOD_S = float(P.get("tool.loop.replan_period_s"))     # 0: no re-planning (the plan of t_nav throughout)
REPLAN_ATTITUDE_DEG = float(P.get("tool.loop.replan_attitude_deg"))   # gap A4 (0: the period alone)
REPLAN_SETTLE_DPS = float(P.get("tool.loop.replan_settle_dps"))     # one re-plan per turn (spec 8.15)
REPLAN_HOLD_MAX_S = float(P.get("tool.loop.replan_hold_max_s"))
REPLAN_PLANNER = str(P.get("tool.loop.replan_planner")).upper()   # LIGHT planner decision 4 (spec 8): LIGHT or RULES
if REPLAN_PLANNER not in ("LIGHT", "RULES"):
    raise ValueError(f"{P.path}: tool.loop.replan_planner must be LIGHT or RULES")


def turned_deg(nav: Optional[Callable[[float], dict]], t_ref: float, t: float) -> float:
    """The angle the ship has turned between t_ref and t in the radar's navigation (deg; 0 without navigation)."""
    if nav is None:
        return 0.0
    from radar.rf import frames
    import numpy as np
    a, b = nav(float(t_ref)) or {}, nav(float(t)) or {}
    if a.get("q_ship_to_icrf") is None or b.get("q_ship_to_icrf") is None:
        return 0.0
    m = frames.quat_to_matrix(a["q_ship_to_icrf"]).T @ frames.quat_to_matrix(b["q_ship_to_icrf"])
    return float(np.degrees(np.arccos(np.clip((np.trace(m) - 1.0) / 2.0, -1.0, 1.0))))


class Replanner:
    """The rule-based plans of a played mission: mission_at(t) -> the mission at t (world side)."""

    def __init__(self, mission_at: Callable[[float], dict], t_nav_s: float, period_s: float = REPLAN_PERIOD_S,
                 workers: Optional[int] = None, nav: Optional[Callable[[float], dict]] = None,
                 attitude_deg: float = REPLAN_ATTITUDE_DEG):
        self.mission_at = mission_at
        self.t_nav = float(t_nav_s)
        self.period = float(period_s)
        self.workers = workers
        self.nav = nav                            # gap A4: the radar's navigation (None: the period alone)
        self.attitude_deg = float(attitude_deg)
        self._due_since: Optional[float] = None   # spec 8.15: when the turn was first seen past attitude_deg
        self.log: List[dict] = []                 # per plan: instant, wall time, volumes OK

    @property
    def on(self) -> bool:
        return self.period > 0.0

    def attitude_due(self, t_ref: float, t: float) -> bool:
        """Gap A4: the ship has turned by attitude_deg or more since t_ref, the instant of the plan played; one re-plan
        per turn (spec 8.15): due once the ship turns slower than REPLAN_SETTLE_DPS over the last second (past
        navigation only), or REPLAN_HOLD_MAX_S after the turn was first seen past attitude_deg."""
        if not (self.on and self.attitude_deg > 0.0) or turned_deg(self.nav, t_ref, t) < self.attitude_deg:
            self._due_since = None
            return False
        if self._due_since is None or self._due_since < t_ref - 1e-9 or self._due_since > t + 1e-9:
            self._due_since = float(t)                  # (a new plan or a seek since: the turn seen anew)
        dt = min(1.0, float(t) - float(t_ref))
        rate = turned_deg(self.nav, float(t) - dt, t) / dt if dt > 1e-9 else 0.0
        return rate < REPLAN_SETTLE_DPS or float(t) - self._due_since >= REPLAN_HOLD_MAX_S - 1e-9

    def next_after(self, t: float) -> Optional[float]:
        """The first re-planning instant strictly after t on the grid t_nav + k x period (k any integer but 0: the
        plan of t_nav is the kept calculation; a play started before t_nav re-plans on the same grid); None when
        off."""
        if not self.on:
            return None
        k = math.floor((float(t) - self.t_nav) / self.period) + 1
        tk = self.t_nav + k * self.period
        while tk <= float(t) + 1e-9 or abs(tk - self.t_nav) <= 1e-9:
            tk += self.period
        return tk

    def plan_at(self, t: float, stage_cb=None) -> dict:
        """The detailed plan at t by the rules (the mission at t from the world)."""
        from radar.estimate import rules
        t0 = time.perf_counter()
        mission = self.mission_at(float(t))
        reused = False
        if REPLAN_PLANNER == "LIGHT":                     # LIGHT lever a (spec 8.14): the sky between re-plans
            with rules.replan_reuse(mission, float(t)) as reused:
                res = rules.plan(mission, kind=REPLAN_PLANNER, keep_plans=True, diagnostics=False,
                                 workers=self.workers, stage_cb=stage_cb)
        else:
            res = rules.plan(mission, kind=REPLAN_PLANNER, keep_plans=True, diagnostics=False, workers=self.workers,
                             stage_cb=stage_cb)
        wall = time.perf_counter() - t0
        n_ok = sum(1 for r in res.get("sectors", []) if r.get("status") in ("OK", "RELIEVED"))
        self.log.append({"t_s": float(t), "wall_s": wall, "volumes_ok": n_ok,
                         "volumes": len(res.get("sectors", [])), "sky_reused": bool(reused)})
        return {"version": PLAN_VERSION, "t_s": float(t), "mission_sig": f"{REPLAN_PLANNER.lower()}@{float(t):.3f}", "result": res,
                "mission": mission}


def _rules_kind(plan: dict) -> str:
    """The type of plan swapped in (its result's planner.kind: EXACT, RULES or LIGHT)."""
    from radar.estimate import rules
    return rules.planner_of(plan.get("result"))


def swap_engine(old, plan: dict, t: float, seed: int, engine_cls=None):
    """A new engine on plan, at the instant t (M8 restart), its look ids following old's; old's inputs (navigation,
    oracle) kept."""
    if engine_cls is None:
        from .fastengine import FastEngine as engine_cls
    inputs = replace(old.inputs, plan={k: v for k, v in plan.items() if k != "mission"},
                     meta=dict(old.inputs.meta, plan_t_s=float(plan["t_s"]),
                                       planner=_rules_kind(plan)))
    eng = engine_cls(inputs, copy.deepcopy(plan["mission"]), seed=seed,
                     tables_path=plan.get("tables_path"))    # (mission plans: their tables kept beside them)
    # (the tasks started before t dropped: no look judged; the look ids follow old's; gap E: the confirmations in
    # progress in old end with it, its confirmed plots are not handed over: until the tracking, gap F)
    eng.start_at(float(t), after=old)
    return eng


def _plan_job(mission: dict, t: float) -> dict:
    """Worker entry point of BackgroundReplanner: the rule-based plan of the mission at t, sequential in the worker
    (no nested pool)."""
    from radar.plan import optimizer as mo
    from radar.estimate import rules
    mo._mark_pool_worker()
    t0 = time.perf_counter()
    reused = False
    if REPLAN_PLANNER == "LIGHT":                         # LIGHT lever a (spec 8.14): the sky between re-plans
        with rules.replan_reuse(mission, float(t)) as reused:
            res = rules.plan(mission, kind=REPLAN_PLANNER, keep_plans=True, diagnostics=False, workers=1)
    else:
        res = rules.plan(mission, kind=REPLAN_PLANNER, keep_plans=True, diagnostics=False, workers=1)
    return {"version": PLAN_VERSION, "t_s": float(t), "mission_sig": f"{REPLAN_PLANNER.lower()}@{float(t):.3f}", "result": res,
            "mission": mission, "wall_s": time.perf_counter() - t0, "sky_reused": bool(reused)}


class BackgroundReplanner:
    """P6 in the played mode (the Radar Mission Player): the next re-planning instant's plan computed AHEAD in a
    process of its own (the display and the engine keep the interpreter: no GIL taken), as soon as the previous swap
    is done; the engine swapped when the play reaches that instant and the plan is ready (late when the plan comes
    after the instant: the swap at the instant reached, the delay logged). A seek drops the plan in progress (the
    plan of t_nav until the next instant, as a restart). The mission at the instant comes from the world side
    (mission_at), computed here in the caller's thread (navigation and sky: cheap)."""

    def __init__(self, mission_at: Callable[[float], dict], t_nav_s: float, duration_s: float,
                 period_s: float = REPLAN_PERIOD_S, nav: Optional[Callable[[float], dict]] = None,
                 attitude_deg: float = REPLAN_ATTITUDE_DEG):
        self.grid = Replanner(mission_at, t_nav_s, period_s, nav=nav, attitude_deg=attitude_deg)
        self.duration_s = float(duration_s)
        self._ex = None
        self._fut = None
        self._t_k: Optional[float] = None
        self._why = "period"
        self.t_ref = float(t_nav_s)                # the instant of the plan played (gap A4's reference)
        self.log: List[dict] = []                 # per swap: instant asked, instant done, plan wall time, delay

    @property
    def on(self) -> bool:
        return self.grid.on

    def _executor(self):
        if self._ex is None:
            from concurrent.futures import ProcessPoolExecutor
            self._ex = ProcessPoolExecutor(max_workers=1)
        return self._ex

    def reset(self) -> None:
        """A seek or a restart: the plan in progress dropped."""
        if self._fut is not None:
            self._fut.cancel()
        self._fut, self._t_k = None, None
        self.t_ref = self.grid.t_nav                # (the engine restarts on the plan of t_nav)

    def poll(self, player, seed: int) -> Optional[dict]:
        """Called at each turn of the engine: the next plan launched when none is in progress, the engine swapped
        when its instant is reached and it is ready; the swap's log entry when one was done."""
        if not self.on:
            return None
        t = player.t
        if self._fut is None:
            if self.grid.attitude_due(self.t_ref, t):       # gap A4: the plan of now, ready after its computing
                t_k, self._why = t, "attitude"
            else:
                t_k, self._why = self.grid.next_after(t), "period"
            if t_k is None or t_k > self.duration_s + 1e-9:
                return None
            self._t_k = t_k
            self._fut = self._executor().submit(_plan_job, self.grid.mission_at(t_k), t_k)
            return None
        if t < self._t_k - 1e-9 or not self._fut.done():
            return None
        fut, t_k = self._fut, self._t_k
        self._fut, self._t_k = None, None
        try:
            plan = fut.result()
        except Exception as exc:  # noqa: BLE001 -- a plan that fails: the current plan kept, said in the log
            rec = {"t_asked_s": t_k, "t_done_s": t, "error": f"{type(exc).__name__}: {exc}"}
            self.log.append(rec)
            return rec
        t_done = player.swap_plan(plan, seed)
        self.t_ref = t_k
        rec = {"t_asked_s": t_k, "t_done_s": t_done, "plan_wall_s": float(plan.get("wall_s", 0.0)),
               "delay_s": max(0.0, t_done - t_k), "why": self._why,
               "sky_reused": bool(plan.get("sky_reused", False))}
        self.log.append(rec)
        return rec

    def close(self) -> None:
        self.reset()
        if self._ex is not None:
            self._ex.shutdown(wait=False, cancel_futures=True)
            self._ex = None


class PrecomputedPlans:
    """Mission plans (Documentation/Mission_plans_specification.md, user 11 December 2026): every plan of the mission
    computed beforehand, at the instants the world side found; the play swaps the engine to the plan of an instant
    when it reaches it (decision 5: no delay, the 2050 assumption), and after a seek to the plan holding there.
    load(t_k) -> the detailed plan of the instant t_k (format of swap_engine); the engine starts on the plan of
    instants[0]. The same calls as BackgroundReplanner (poll, reset, close, on, log, grid.period)."""

    def __init__(self, instants: List[float], load: Callable[[float], dict], kind: str = "",
                 whys: Optional[List[str]] = None):
        from types import SimpleNamespace
        self.instants = sorted(float(t) for t in instants)
        if not self.instants:
            raise ValueError("mission plans: no instant")
        self.load = load
        self.kind = kind
        self.whys = dict(zip(self.instants, whys or []))
        self.grid = SimpleNamespace(period=-1.0)       # (the display: the mission plans, not a period)
        self.current = self.instants[0]                # the instant of the plan the engine plays
        self.log: List[dict] = []

    @property
    def on(self) -> bool:
        return True

    def at(self, t: float) -> float:
        """The instant whose plan holds at t (the last one at or before t; the first one before it)."""
        before = [x for x in self.instants if x <= float(t) + 1e-9]
        return before[-1] if before else self.instants[0]

    def next_after(self, t: float) -> Optional[float]:
        after = [x for x in self.instants if x > float(t) + 1e-9]
        return after[0] if after else None

    def reset(self) -> None:
        """A seek or a restart: the engine is back on the plan of the first instant."""
        self.current = self.instants[0]

    def poll(self, player, seed: int) -> Optional[dict]:
        t_k = self.at(player.t)
        if abs(t_k - self.current) <= 1e-9:
            return None
        t0 = time.perf_counter()
        try:
            plan = self.load(t_k)
        except Exception as exc:  # noqa: BLE001 -- a plan file that does not read: the current plan kept, said
            rec = {"t_asked_s": t_k, "t_done_s": player.t, "error": f"{type(exc).__name__}: {exc}"}
            self.current = t_k
            self.log.append(rec)
            return rec
        t_done = player.swap_plan(plan, seed)
        self.current = t_k
        rec = {"t_asked_s": t_k, "t_done_s": t_done, "plan_wall_s": 0.0, "load_s": time.perf_counter() - t0,
               "delay_s": max(0.0, t_done - t_k), "why": self.whys.get(t_k, "mission plan"), "precomputed": True}
        self.log.append(rec)
        return rec

    def close(self) -> None:
        pass
