#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RE-PLANNING -- the plan of the radar in the loop computed again as the mission is played.

The Player's model (and headless --model realtime) is the real-time model, RealTimePlans below (RT-6, RT-6b): the live
plan computed again on triggers at check instants of scenario time and adopted IN PLACE by the running engine
(radar/rt/play.HotPlans, FastEngine.hot_update -> FastScheduler.adopt): the tasks, looks, confirmations and tracks in
progress and the scans' revisit phases go on. The swap path that follows (Replanner, swap_engine, BackgroundReplanner,
PrecomputedPlans) is the former one, kept for the mission plans and RULES LIGHT online models (headless, and the Player
when sim.stream.in_player is false) and the tests.

The former path (rule-based planner P6, correction M15 of the plan fixed at t_nav, decision A2 of
Documentation/radar/RMPv2_specification.md; Documentation/radar/Rule_planner_specification.md):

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

RT-6 (Realtime_pointing_model.md section 12, user 13 December 2026): RealTimePlans, the real-time model as the play's
"planner" (the Player's default): no swap, the live plan computed again on triggers at check instants of scenario
time (rate-capped) and adopted in place by the running engine (radar/rt/play.HotPlans, FastEngine.hot_update).

RT-6b (section 13, 14 December 2026): an update is computed off the play's path (a worker) from the state at its
instant and adopted at a fixed later instant of scenario time (the lag), the same in the Player and headless; a play
that gets there first waits.

What a swap (the former path) does not carry: the scheduler's state (the tasks in progress, the revisit phases: the
new plan starts its scans at t); the tracks are kept (gap F: FastEngine.start_at adopts the old engine's tracks). The
drift meter (M18) keeps the t_nav plan as its reference under both paths. Uses radar/ and radar/loop/ only; the
mission at t comes from the caller.
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import replace
from typing import Callable, Dict, List, Optional

import numpy as np

from infra.params import P

from .plan import PLAN_VERSION

REPLAN_PERIOD_S = float(P.get("tool.loop.replan_period_s"))     # 0: no re-planning (the plan of t_nav throughout)
REPLAN_ATTITUDE_DEG = float(P.get("tool.loop.replan_attitude_deg"))   # gap A4 (0: the period alone)
REPLAN_SETTLE_DPS = float(P.get("tool.loop.replan_settle_dps"))     # one re-plan per turn (spec 8.15)
REPLAN_HOLD_MAX_S = float(P.get("tool.loop.replan_hold_max_s"))
REPLAN_PLANNER = str(P.get("tool.loop.replan_planner")).upper()   # LIGHT planner decision 4 (spec 8): LIGHT or RULES
if REPLAN_PLANNER not in ("LIGHT", "RULES"):
    raise ValueError(f"{P.path}: tool.loop.replan_planner must be LIGHT or RULES")
# RT-6 (Realtime_pointing_model.md section 12): the model the Player plays by default, the sky age shown in amber
PLAYER_MODEL = str(P.get("tool.display.rt.player_model"))
if PLAYER_MODEL not in ("realtime", "mission_plans", "light_online"):
    raise ValueError(f"{P.path}: tool.display.rt.player_model must be realtime, mission_plans or light_online")
SKY_AGE_WARN_S = float(P.get("tool.display.rt.sky_age_warn_s"))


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
    """Mission plans (Documentation/radar/Mission_plans_specification.md, user 11 December 2026): every plan of the mission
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


class RealTimePlans:
    """RT-6 (Realtime_pointing_model.md section 12, 13 December 2026): the real-time model as the play's "planner".
    The live plan (radar/rt/play.HotPlans: LiveMission -> engine_plan -> FastEngine.hot_update) is computed again when
    a trigger fires at a check instant, and adopted by the running engine in place (no restart). The check instants
    are of scenario time (a grid of max(check_step_s, speed / rate_cap_per_s), plus the own ship's change instants):
    the caller advances the engine EXACTLY to next_check(t) and calls check() there (RadarPlayer.set_planner in the
    Player, sim/radar_run headless), so the updates fall at the same instants in both (played = headless). Triggers
    (first match logged): start / seek; ship (an own-ship change instant passed: attitude commands, impulses, burn
    start / end); turn (the attitude, or a volume's frame seen from the ship, turned by trigger_turn_deg); body (a body
    of the radar's surfaces moved by trigger_body_deg or changed its distance by trigger_body_dist_pct, appeared,
    disappeared); load (the measured non-search time on air of a face moved by trigger_track_load_pct of the face's
    load); sky (a background sky / relief result finished); period (update_period_s). Load and sky wait
    update_min_spacing_s of scenario time after the last update asked (RT-PERF). The rate cap: two updates are
    at least speed / rate_cap_per_s of scenario time apart (start and seek excepted). The same calls as
    PrecomputedPlans / BackgroundReplanner for the play (poll, reset, close, on, log, grid.period).

    RT-6b (section 13): with a driver that has request() (HotPlans), an update triggered at t is asked there and
    committed at adopt_at(t) = the first check-grid instant at or after t + lag_s(), lag = clip(speed x
    update_lag_wall_s, update_lag_min_s, update_lag_max_s); the start and a seek are adopted at once. One update in
    flight: at the adoption the update is committed, then the triggers are evaluated against the state of its
    request. An URGENT update (the trigger ship, or turn at a manoeuvre's rate: the angle since the last request
    over the time since it at least update_urgent_turn_dps, the orbit's slow drift is not) has the lag
    update_lag_min_s; while a non-urgent update is in flight only these are watched: one of them firing brings the
    flight's adoption to that instant (waited for) and asks its own. A driver without request() is synchronous."""

    model = "REAL-TIME"

    def __init__(self, mission_at: Callable[[float], dict], nav: Optional[Callable[[float], dict]] = None,
                 surfaces_at: Optional[Callable[[float], tuple]] = None, sectors: Optional[List[dict]] = None,
                 change_instants: Optional[List[float]] = None, speed: float = 1.0, hot=None):
        from types import SimpleNamespace
        _T = "tool.display.rt."
        self.mission_at, self.nav, self.surfaces_at = mission_at, nav, surfaces_at
        self.sectors = list(sectors or [])
        self.check_step_s = float(P.get(_T + "check_step_s"))
        self.period_s = float(P.get(_T + "update_period_s"))
        self.turn_deg = float(P.get(_T + "trigger_turn_deg"))
        self.body_deg = float(P.get(_T + "trigger_body_deg"))
        self.body_dist = float(P.get(_T + "trigger_body_dist_pct")) / 100.0
        self.load_frac = float(P.get(_T + "trigger_track_load_pct")) / 100.0
        self.rate_cap = float(P.get(_T + "rate_cap_per_s"))
        self.min_spacing_s = float(P.get(_T + "update_min_spacing_s"))
        self.lag_wall_s = float(P.get(_T + "update_lag_wall_s"))
        self.lag_min_s = float(P.get(_T + "update_lag_min_s"))
        self.lag_max_s = float(P.get(_T + "update_lag_max_s"))
        self.urgent_dps = float(P.get(_T + "update_urgent_turn_dps"))
        self._ship_events = bool(P.get(_T + "trigger_ship_events"))
        self.events: List[float] = []
        self.set_change_instants(change_instants)
        self.speed = float(speed)
        if hot is None:
            from radar.rt.play import HotPlans
            hot = HotPlans(mission_at)
        self.hot = hot
        self.grid = SimpleNamespace(period=0.0)       # (the display: neither mission plans nor RULES LIGHT online)
        self.log: List[dict] = []
        self._due: Optional[str] = "start"
        self._t_checked = -math.inf
        self._t_upd = -math.inf
        self._ref: Optional[dict] = None
        self._sent = None
        self.n_checks = 0
        self.waited_s = 0.0                           # (RT-6b) wall time the play held for an update
        self.check_wall_s = 0.0
        self.off_path = hasattr(hot, "request")       # (RT-6b)
        self._job = None                              # the update in flight
        self._asked: Optional[tuple] = None           # its (trigger, adoption instant, urgent)
        self._stale = False                           # the update adopted used a stale sky or relief

    @property
    def on(self) -> bool:
        return True

    def set_change_instants(self, instants) -> None:
        """The own ship's commanded change instants (ship_change_instants of the scenario run): at the start, and again
        when the operator adds or takes away a manoeuvre or an attitude waypoint during the play (C2, 17 December
        2026: the trigger "ship" then fires at a live command's instant as at a planned one's; ui/common/
        radar_process.py; the headless replay the same at each live event injected). Ignored when
        tool.display.rt.trigger_ship_events is off."""
        self.events = sorted(float(t) for t in (instants or [])) if self._ship_events else []

    # ------------------------------------------------------------------------------------------------ the grid
    def gap_s(self) -> float:
        """The rate cap in scenario time: speed / rate_cap_per_s (0 when either is 0)."""
        return self.speed / self.rate_cap if self.rate_cap > 0.0 and self.speed > 0.0 else 0.0

    def step_s(self) -> float:
        return max(self.check_step_s, self.gap_s())

    def next_check(self, t: float) -> float:
        """The first check instant at or after t not done yet (t itself when a start or seek is pending); with an
        update in flight, its adoption instant -- or a check instant before it (an urgent trigger watched)."""
        t = float(t)
        if self._job is not None:
            t_a = max(t, self._asked[1])
            return t_a if self._asked[2] else min(t_a, self._grid_next(t))
        if self._due is not None and t > self._t_checked + 1e-9:
            return t
        return self._grid_next(t)

    def _grid_next(self, t: float) -> float:
        """The first instant at or after t, not checked yet, of the grid or of the own ship's commands."""
        st = self.step_s()
        lo = max(t, self._t_checked + 1e-9)
        k = math.ceil(lo / st - 1e-9) if st > 0 else 0
        t_k = k * st
        if t_k < lo - 1e-9:
            t_k += st
        if t_k <= self._t_checked + 1e-9:            # (a step over 1 s, x > 10: the tolerance above rounded down to
            t_k += st                                #  the instant just checked, the play spun there; 15 Dec 2026)
        for e in self.events:                       # (an own-ship change instant before the grid's)
            if e > self._t_checked + 1e-9 and e >= t - 1e-9:
                if e < t_k:
                    t_k = e
                break
        return t_k

    # ------------------------------------------------------------------------------------------------ the lag
    def urgent(self, why: Optional[str], st: dict) -> bool:
        """[D] #61: the trigger why at the state st is urgent: the own ship's command, or a turn at a manoeuvre's
        rate (since the state of the last request)."""
        if why == "ship":
            return True
        ref = self._ref
        if why != "turn" or ref is None:
            return False
        from radar.rt.mission import _turn_deg
        turned = max((_turn_deg(tuple(m), tuple(ref["frames"][k][0])) for k, (m, _off) in st["frames"].items()
                      if k in ref["frames"]), default=0.0)
        return turned >= self.urgent_dps * max(float(st["t"]) - float(ref["t"]), 1e-9)

    def lag_s(self, urgent: bool = False) -> float:
        """The scenario time between an update's request and its adoption ([D] #56-#58); urgent: the floor."""
        if urgent:
            return self.lag_min_s
        return min(max(self.speed * self.lag_wall_s, self.lag_min_s), max(self.lag_max_s, self.lag_min_s))

    def adopt_at(self, t: float, urgent: bool = False) -> float:
        st = self.step_s()
        t_a = float(t) + self.lag_s(urgent)
        return math.ceil(t_a / st - 1e-9) * st if st > 0 else t_a

    def ready(self, t: float, timeout: Optional[float] = None) -> bool:
        """False when the play is at (or past) the adoption instant of an update not computed yet (waited for at most
        timeout s; None: as long as it takes): the play holds there."""
        if self._job is None or float(t) < self._asked[1] - 1e-9:
            return True
        w0 = time.perf_counter()
        done = self.hot.ready(self._job, timeout)
        self.waited_s += time.perf_counter() - w0
        return done

    # ------------------------------------------------------------------------------------------------ the triggers
    def _state(self, t: float) -> dict:
        """What the triggers compare: the frames seen from the ship, the bodies, the measured loads, the background
        results finished."""
        from radar.rf import frames
        st: Dict[str, object] = {"t": float(t)}
        mats: Dict[tuple, tuple] = {}
        msg = self.nav(float(t)) if self.nav is not None else None
        if msg and msg.get("q_ship_to_icrf") is not None:
            nv = frames.Nav(msg)
            mats[("inertial", None)] = (nv.r_si.T.ravel(), 0.0)
            for s in self.sectors:
                fk = frames.frame_key(s)
                if fk[0] == "ship" or fk in mats:
                    continue
                try:
                    m, off = frames.sector_matrix(s, nv)
                except Exception:  # noqa: BLE001 -- a frame the navigation cannot give: not watched
                    continue
                if m is not None:
                    mats[fk] = (np.asarray(m, float).ravel(), float(off))
        st["frames"] = mats
        bodies = {}
        if self.surfaces_at is not None:
            for sf in self.surfaces_at(float(t)) or ():
                bodies[str(sf.id)] = (np.asarray(sf.c, float), float(sf.dist_km))
        st["bodies"] = bodies
        st["load"] = self._loads(float(t))
        return st

    def _loads(self, t: float) -> Optional[np.ndarray]:
        """Per face (the non-search time on air S + Ku, the whole time on air) measured over the meter's window."""
        m = getattr(self.hot, "meter", None)
        if m is None or self.load_frac <= 0.0:
            return None
        tot, _vol, span = m.loads(t, volumes=False)
        if span <= 0.0:
            return None
        played = getattr(m, "_played", None) or {}
        out = np.zeros((4, 2))
        for k in range(4):
            whole = tot[k]["S time"] + tot[k]["Ku time"]
            srch = (played.get(k) or {}).get("S time", 0.0) + (played.get(k) or {}).get("Ku time", 0.0)
            out[k] = (max(0.0, whole - srch), whole)
        return out

    def _why(self, st: dict) -> Optional[str]:
        ref = self._ref
        t = float(st["t"])
        if ref is None:
            return "start"
        if any(ref["t"] < e <= t + 1e-9 for e in self.events):
            return "ship"
        from radar.rt.mission import _turn_deg
        for fk, (m, off) in st["frames"].items():
            r = ref["frames"].get(fk)
            if r is None or _turn_deg(tuple(m), tuple(r[0])) + abs(off - r[1]) >= self.turn_deg - 1e-12:
                return "turn"
        if set(st["bodies"]) != set(ref["bodies"]):
            return "body"
        for b, (d, dist) in st["bodies"].items():
            d0, dist0 = ref["bodies"][b]
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(d @ d0) / (np.linalg.norm(d) * np.linalg.norm(d0))))))
            if ang >= self.body_deg - 1e-12 or (dist0 > 0 and abs(dist / dist0 - 1.0) >= self.body_dist - 1e-12):
                return "body"
        if t - self._t_upd < self.min_spacing_s - 1e-9:
            return None                       # (RT-PERF: load and sky wait update_min_spacing_s, the trigger kept)
        la, lb = st["load"], ref["load"]
        if la is not None and lb is not None:
            if np.any(np.abs(la[:, 0] - lb[:, 0]) >= self.load_frac * np.maximum(lb[:, 1], 1e-3)):
                return "load"
        if self._stale:
            return "sky"
        if self.period_s > 0.0 and t - self._t_upd >= self.period_s - 1e-9:
            return "period"
        return None

    def check(self, eng, t: Optional[float] = None, apply=None) -> Optional[dict]:
        """At a check instant (the engine exactly there): the update in flight committed when its adoption instant is
        reached (waited for when not computed), the triggers evaluated; when one fires (and the rate cap allows), the
        live plan asked (start and seek: computed and adopted at once; apply: the hot update to use, default the
        engine's). The log entry of an update adopted here, else None."""
        t = float(eng.t if t is None else t)
        out = None
        if self._job is not None:
            why, t_a, urgent = self._asked
            if t < t_a - 1e-9:
                self._t_checked = t
                if not urgent and t - self._t_upd >= self.gap_s() - 1e-9:
                    st = self._state(t)
                    if self.urgent(self._why(st), st):
                        self._asked = (why, t, urgent)     # (adopted at this instant: the next call commits it)
                        self._t_checked = t - 2e-9
                return None
            job, self._job, self._asked = self._job, None, None
            out = self._record(self.hot.commit(eng, job, apply), why, job.t_s, t)
        w0 = time.perf_counter()
        self._t_checked = t
        self.n_checks += 1
        forced = self._due
        if forced is None and t - self._t_upd < self.gap_s() - 1e-9:
            self.check_wall_s += time.perf_counter() - w0
            return out
        st = self._state(t)
        why = forced or self._why(st)
        self.check_wall_s += time.perf_counter() - w0
        if why is None:
            return out
        self._due = None
        self._stale = False
        urgent = self.urgent(why, st)                  # (judged against the last request's state)
        self._ref = st
        self._t_upd = t
        if self.off_path and forced is None:
            self._job = self.hot.request(eng, t)
            self._asked = (why, self.adopt_at(t, urgent), urgent)
            return out
        rec = self.hot.update(eng, t, apply)
        st["load"] = self._loads(t)
        return self._record(rec, why, t, t)

    def _record(self, rec: dict, why: str, t_asked: float, t_done: float) -> dict:
        """The log entry of an update committed."""
        age = max(float(rec.get("sky_age_s", 0.0)), float(rec.get("relief_age_s", 0.0)))
        self._stale = age > 0.0
        out = {"t_asked_s": t_asked, "t_done_s": t_done, "why": why,
               "plan_wall_s": float(rec["plan_s"] + rec["hot_s"]), "live_s": float(rec["plan_s"]),
               "hot_s": float(rec["hot_s"]), "wait_s": float(rec.get("wait_s", 0.0)),
               "commit_s": float(rec.get("commit_s", rec["hot_s"])), "delay_s": max(0.0, t_done - t_asked),
               "changed": bool(rec["changed"]), "sky_age_s": age, "slow_s": float(rec.get("slow_s", 0.0)),
               "updates": len(self.log) + 1, "model": self.model,
               "volumes_ok": sum(1 for v in rec.get("statuses", {}).values() if v == "OK"),
               "volumes": len(rec.get("statuses", {}))}
        if rec.get("error"):
            out["error"] = str(rec["error"])
        self.log.append(out)
        if len(self.log) > 4096:
            del self.log[:-2048]
        return out

    def take(self, eng, step) -> None:
        """After each played step: the margin reuse's meter (radar/rt/play.ReuseMeter)."""
        self.hot.take(eng, step)

    # ------------------------------------------------------------------------------------------------ the play's calls
    def poll(self, player, seed: int) -> Optional[dict]:
        """The play's call after a turn: the updates are done at the check instants (RadarPlayer.set_planner); the
        newest log entry not yet returned."""
        rec = self.log[-1] if self.log else None
        if rec is None or rec is self._sent:
            return None
        self._sent = rec
        return rec

    def reset(self) -> None:
        """A seek: the engine rebuilt from the start plan at its instant; the live plan adopted there at once. The
        update in flight is dropped (never adopted)."""
        if self._job is not None:
            self._job.future.cancel()
        self._job, self._asked, self._stale = None, None, False
        self._due = "seek"
        self._t_checked = -math.inf
        self._t_upd = -math.inf
        self._ref = None
        self.hot.reset()

    def close(self) -> None:
        self.hot.close()


def ship_change_instants(sc: dict) -> List[float]:
    """RT-6 ([D] #50): the own ship's commanded change instants of a scenario (its attitude commands after the start,
    its impulses, its burns' start and end): what the ship knows of its own commands (the real-time model's trigger
    "ship", seen at their instant only)."""
    ship = (sc or {}).get("ship") or {}
    out = []
    for a in ship.get("attitude") or []:
        if isinstance(a, dict) and float(a.get("t_s", 0.0)) > 0.0:
            out.append(float(a["t_s"]))
    for m in ship.get("manoeuvres") or []:
        if m.get("type") in ("impulse", "burn"):
            out.append(float(m["t_s"]))
            if m.get("type") == "burn" and m.get("duration_s"):
                out.append(float(m["t_s"]) + float(m["duration_s"]))
    return sorted(set(out))
