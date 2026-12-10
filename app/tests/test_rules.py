#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rule-based planner (Documentation/Rule_planner_specification.md, user 10 December 2026): the greedy allocation
against the linear programmes, the switch of the planner, the re-planning of the radar in the loop (P6)."""
from __future__ import annotations

import json

import numpy as np
import pytest


def _demand(label, tier, face_costs, kind="search", h_max=1.0, rr=10.0):
    from core import allocation as al
    rows = []
    for k, c in face_costs.items():
        r = np.full((4, 3), np.nan)
        r[k] = c
        rows.append(r)
    return al.Demand(label, tier, kind, np.array(rows), rr_s=rr, h_max=h_max, sector=label)


def test_greedy_allocation_matches_the_programmes_without_moves():
    """P3: without a share two faces can serve, the progressive filling in closed form gives the levels of the
    linear programmes (the tiers in order, max-min within a tier, the spare to the revisits)."""
    from core import allocation as al
    from core import rules
    b = al.Budgets(ship_w=4.0e6, face_w=(2.0e6,) * 4, time_max=1.0, ceiling=0.9)
    ds = [_demand("always", (0, 0), {k: (2.0e5, 0.01, 0.01) for k in range(4)}, kind="other"),
          _demand("P1", (1, 0), {0: (6.0e5, 0.2, 0.0)}),
          _demand("A", (4, 1), {0: (9.0e5, 0.3, 0.0)}, h_max=4.0),
          _demand("B", (4, 1), {0: (3.0e5, 0.1, 0.0), 1: (2.0e5, 0.05, 0.0)}, h_max=2.0),
          _demand("C", (4, 1), {2: (1.0e5, 0.9, 0.0)}, h_max=3.0),
          _demand("D", (4, 2), {1: (1.0e6, 0.2, 0.0)})]
    lp = al.solve(ds, b)
    with rules.running(True):
        gr = al.solve(ds, b)
    assert gr["solver"] == "greedy"
    for a, g in zip(lp["demands"], gr["demands"]):
        assert g["level"] == pytest.approx(a["level"], rel=1e-6, abs=1e-9), a["label"]
    assert gr["status"] == lp["status"]


def test_rules_switch_and_overrides(monkeypatch):
    """The switch: a mission with global planner RULES; the sectors marked; the context flag only inside a run."""
    from core import rules
    m = {"global": {"planner": "rules"}, "sectors": [{"id": "S01"}]}
    assert rules.is_rules(m) and not rules.is_rules({"global": {}})
    mm = rules.mark(m)
    assert rules.sector_on(mm["sectors"][0]) and not rules.sector_on(m["sectors"][0])
    assert not rules.active()
    with rules.running(True):
        assert rules.active()
    assert not rules.active()


def test_replan_grid():
    """P6: the re-planning instants t_nav + k x period, never t_nav itself (the kept plan), strictly after t."""
    from loop.replan import Replanner
    r = Replanner(lambda t: {}, 330.0, 60.0)
    assert [r.next_after(t) for t in (0.0, 29.9, 30.0, 269.99, 270.0, 330.0, 389.0)] == \
        [30.0, 30.0, 90.0, 270.0, 390.0, 390.0, 390.0]
    assert Replanner(lambda t: {}, 0.0, 0.0).next_after(5.0) is None


def test_rules_plan_and_engine_swap(tmp_path):
    """P2-P6 on a small mission: the rule-based plan has the exact's result format (every key of the exact's
    result and of its volumes), its sectors never carry the rules' mark, and a re-planning swaps the engine at the
    instant reached with look ids that keep rising (unique over the run) and looks on the new plan after it."""
    from core import mission as md
    from core import optimizer as mo
    from core import rules
    from loop import fastengine as fe
    from loop import player as lpl
    from loop import replan as lr
    from loop.interface import RadarInputs
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    ex = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    ru = rules.plan(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    assert ru["planner"]["kind"] == "RULES" and ru["_planner_wall_s"] > 0 and "planner" not in ex
    assert set(ex) <= set(ru)
    assert set(ex["sectors"][0]) - {"_plan"} <= set(ru["sectors"][0])
    assert all(rules.SECTOR_KEY not in r for r in ru["sectors"])
    assert ru["sectors"][0]["status"] == "OK"
    plan = {"version": 1, "t_s": 0.0, "mission_sig": "test", "result": ex}
    inputs = RadarInputs(plan=plan, nav=lambda t: {}, oracle=lambda lk: [])
    pl = lpl.RadarPlayer(lambda: fe.FastEngine(inputs, mission, seed=8, tables_path=None))
    pl.advance_to(1.0)
    id_before = int(pl._eng.sched.look_id)
    new = {"version": 1, "t_s": 1.0, "mission_sig": "rules@1", "result": ru, "mission": mission}
    t_swap = pl.swap_plan(new, 8)
    assert t_swap == pytest.approx(1.0) and pl.plan_t_s == 1.0
    assert pl._eng.inputs.plan["result"] is ru and pl._eng.inputs.meta["planner"] == "RULES"
    st = pl._eng.advance(0.5)
    assert st.n_looks > 0 and int(st.lk_id.min()) >= id_before
    assert float(st.lk_t.min()) >= 1.0 - 1e-9
