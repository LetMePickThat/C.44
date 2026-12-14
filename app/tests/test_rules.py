#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rule-based planner (Documentation/radar/Rule_planner_specification.md, user 10 December 2026): the greedy allocation
against the linear programmes, the switch of the planner, the re-planning of the radar in the loop (P6)."""
from __future__ import annotations

import json

import numpy as np
import pytest


def _demand(label, tier, face_costs, kind="search", h_max=1.0, rr=10.0):
    from radar.plan import allocation as al
    rows = []
    for k, c in face_costs.items():
        r = np.full((4, 3), np.nan)
        r[k] = c
        rows.append(r)
    return al.Demand(label, tier, kind, np.array(rows), rr_s=rr, h_max=h_max, sector=label)


def test_greedy_allocation_matches_the_programmes_without_moves():
    """P3: without a share two faces can serve, the progressive filling in closed form gives the levels of the
    linear programmes (the tiers in order, max-min within a tier, the spare to the revisits)."""
    from radar.plan import allocation as al
    from radar.estimate import rules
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
    from radar.estimate import rules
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
    from radar.loop.replan import Replanner
    r = Replanner(lambda t: {}, 330.0, 60.0)
    assert [r.next_after(t) for t in (0.0, 29.9, 30.0, 269.99, 270.0, 330.0, 389.0)] == \
        [30.0, 30.0, 90.0, 270.0, 390.0, 390.0, 390.0]
    assert Replanner(lambda t: {}, 0.0, 0.0).next_after(5.0) is None


def test_rules_plan_and_engine_swap(tmp_path):
    """P2-P6 on a small mission: the rule-based plan has the exact's result format (every key of the exact's
    result and of its volumes), its sectors never carry the rules' mark, and a re-planning swaps the engine at the
    instant reached with look ids that keep rising (unique over the run) and looks on the new plan after it."""
    from infra import mission as md
    from radar.plan import optimizer as mo
    from radar.estimate import rules
    from radar.loop import fastengine as fe
    from radar.loop import player as lpl
    from radar.loop import replan as lr
    from radar.loop.interface import RadarInputs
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
    id_before = int(pl._eng._lid)                       # (the fast engine numbers its looks in the judging order)
    new = {"version": 1, "t_s": 1.0, "mission_sig": "rules@1", "result": ru, "mission": mission}
    t_swap = pl.swap_plan(new, 8)
    assert t_swap == pytest.approx(1.0) and pl.plan_t_s == 1.0
    assert pl._eng.inputs.plan["result"] is ru and pl._eng.inputs.meta["planner"] == "RULES"
    st = pl._eng.advance(0.5)
    assert st.n_looks > 0 and int(st.lk_id.min()) >= id_before
    assert float(st.lk_t.min()) >= 1.0 - 1e-9


def test_relief_false_alarms(tmp_path):
    """User, 10 December 2026: a relieved volume's false alarms come from the relieving looks, out to its range. The
    plan counts the range cells the relieving volume listens to for it (tracking budget, "_listen_ext"); the engines
    give the pointings in the relief cells the larger share of the (volume, face)'s false alarms (their total kept)
    and draw them out to the relieved volume's range."""
    from infra import mission as md
    from radar.plan import optimizer as mo
    from radar.track import tracking as tr
    from radar.loop import fastengine as fe
    from radar.loop.interface import RadarInputs
    base = dict(md.new_sector([]), eps_min_deg=-20.0, eps_max_deg=20.0, phi_min_deg=20.0, phi_max_deg=60.0)
    mission = {"global": md.empty_mission()["global"],
               "sectors": [dict(base, id="S01", range_km=500.0, rcs_m2=0.5),
                           dict(base, id="S02", range_km=2500.0, rcs_m2=500.0, phi_min_deg=30.0, phi_max_deg=50.0)]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    assert "S02" in (res.get("relief") or {}) and res["relief"]["S02"]["by"] == ["S01"]
    # the plan: S01's false alarms with and without the listening out to S02's range
    trk = {t["id"]: t for t in res["tracking"]["sectors"]}
    fa_with = sum(trk["S01"]["false_alarms_per_rr_face"])
    mis_no = json.loads(json.dumps(mission))
    no = tr.budget(dict(mis_no, sectors=[dict(s, _relief=None) for s in mis_no["sectors"]]), res)
    fa_without = sum(next(t for t in no["sectors"] if t["id"] == "S01")["false_alarms_per_rr_face"])
    assert fa_with > 1.5 * fa_without
    # the engine: weights above 1 in the relief cells, their mean 1 per (volume, face); ranges out to 2500 km
    plan = {"version": 1, "t_s": None, "mission_sig": "t", "result": res}
    eng = fe.FastEngine(RadarInputs(plan=plan, nav=lambda t: {}, oracle=lambda lk: []), mission, seed=3)
    v = eng.p_valid
    assert set(np.unique(np.round(eng.p_listen[v]))) == {500.0, 2500.0}
    s01 = v & (np.array([eng.sched.sector_ids[int(i)] if i >= 0 else "" for i in eng.sched.p_sector]) == "S01")
    for k in range(4):
        g = s01 & (eng.p_face == k)
        if g.any():
            assert eng.p_fa_w[g].mean() == pytest.approx(1.0, rel=1e-9)
            assert eng.p_fa_w[g & (eng.p_listen > 600)].min() > 1.0
    rr = []
    while eng.t < 20.0:
        rr += [d.range_km for d in eng.advance(0.5).detections if d.echo_index < 0]
    assert max(rr) > 500.0 and max(rr) <= 2500.0
