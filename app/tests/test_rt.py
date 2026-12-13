#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real-time pointing model (Documentation/Realtime_pointing_model.md): RT-4 live allocator (relief, face rebalancing,
allocation rule), the live sky in a background thread ([D] #30) and the coarse rise map of a large body ([D] #31);
RT-5 engine hot update (section 11: the scheduler adopts a plan in place, played = headless, face handover, the
relief in the volumes' frames, the margin reuse from the live load).
The equality with RULES LIGHT on the 27 volume-instants of section 10 is measured by scratch scripts (one heavy run
at a time); these tests keep the properties that make it hold, on small missions with a cold sky."""
from __future__ import annotations

import copy

import numpy as np
import pytest


def _cap(sid, radius, range_km, rr, phi=0.0, eps=0.0):
    return {"id": sid, "shape": "cap", "phi0_deg": phi, "eps0_deg": eps, "radius_deg": radius, "target_type": "KKV",
            "range_km": range_km, "rr_target_s": rr, "v_close_min_mps": 1000.0, "v_close_max_mps": 8000.0,
            "confirm_mode": "auto", "new_targets_per_rr": 1.0, "tracking": []}


def _rt_mission():
    """Two ship-frame caps of the same tier: A (2000 km, 2 s) holds B's need (2000 km, 10 s) over all of B."""
    return {"global": {"eps_min_deg": -90.0, "eps_max_deg": 90.0},
            "sectors": [_cap("A", 40.0, 2000.0, 2.0), _cap("B", 20.0, 2000.0, 10.0)]}


def test_rt4_live_mission_relief_rule_and_moves():
    """RT-4 (section 10): the relief is computed live (redundancy.relief on the live plans, no code from a plan): B,
    wholly inside A and met there, is relieved by A; the same inputs again keep the relief computed; the moves
    between faces and the faces do not depend on the confirmation / track loads given (the moves are per share at
    the least cost), the rule's levels do."""
    from radar.rt import livesky as ls, mission as rtm
    lm = rtm.LiveMission(ls.LiveSky(0.0, 0.0))
    out = lm.update(_rt_mission(), 0.0)
    assert out["relief"]["B"]["by"] == ["A"]
    st = {r["id"]: r for r in out["sectors"]}
    assert st["A"]["status"] == "OK" and st["B"]["status"] == "RELIEVED"
    assert st["B"]["faces"] == {} and st["B"]["_plan"]["wf"]          # (its own plan kept, as optimizer._run)
    assert lm.stats["relief_computed"] == 1
    trk = {"sectors": [{"id": "A", "confirmation": {"faces": {str(k): {"energy_fraction": 0.3, "s_time_fraction": 0.3,
                                                                       "ku_time_fraction": 0.0} for k in range(4)}}}],
           "faces": {}}
    out2 = lm.update(copy.deepcopy(_rt_mission()), 1.0, tracking=trk)
    assert lm.stats["relief_kept"] == 1
    assert [m["sector"] for m in out2["moves"]] == [m["sector"] for m in out["moves"]]
    for a, b in zip(out["sectors"], out2["sectors"]):
        assert a["faces"] == b["faces"], a["id"]
    labels = {d["label"] for d in out2["power_allocation"]["rule"]["demands"]}
    assert "confirmation A" in labels and "search A" in labels and "search B" not in labels


def test_rt4_faces_of_matches_the_planner_formula():
    """RT-4: a live plan's faces carry optimise_sector's figures (positions rounded to 0.1, energy per refresh =
    energy fraction x face power x revisit, mean power, largest scan angle of the populated bins)."""
    from radar.plan import optimizer as mo
    from radar.rt import mission as rtm

    class _P:
        fe = np.array([0.1, 0.0, 0.2, 0.0])
        ft = np.array([0.05, 0.0, 0.01, 0.0])
        e_bin = np.array([1.0, 2.0, 0.0])
        pae_bin = np.array([0.5, 0.25, 1.0])
    P = np.array([[1.04, 2.0, 0.0], [0, 0, 0], [0.0, 0.0, 0.0], [0, 0, 0]], dtype=float)
    P[2, 0] = 3.0
    f = rtm.faces_of({"_plan_obj": _P(), "_P": P}, 1.0e6, 2.0)
    assert set(f) == {"0", "2"}
    assert f["0"]["positions"] == 3.0 and f["0"]["energy_J_per_refresh"] == pytest.approx(0.1 * 1.0e6 * 2.0)
    assert f["0"]["dissipation_kW"] == pytest.approx((1.04 * 1.0 * 0.5 + 2.0 * 2.0 * 0.75) / 2.0 / 1e3)
    assert f["0"]["theta_max_deg"] == 2 * mo.THETA_BIN_DEG and f["2"]["theta_max_deg"] == 1 * mo.THETA_BIN_DEG


def _small_sky(phi=60.0, eps=10.0, radius=3.0):
    return {"bodies": [{"id": "MOON", "type": "moon", "phi_deg": phi, "eps_deg": eps, "angular_radius_deg": radius}]}


def test_rt30_background_sky_gives_the_last_finished_result_and_its_age():
    """[D] #30 (section 10): BackgroundSky.get waits for a volume's first result, then answers at once: fresh (age 0)
    while the inputs are the same, else the previous result with its age in scenario seconds while the new inputs are
    computed in the worker thread; once that job has ended, the new result, equal to volume_sky's."""
    from radar.plan import optimizer as mo
    from radar.rt import geometry as geo, livesky as ls
    sph = mo._sphere(-90.0, 90.0)
    sec = _cap("A", 30.0, 2000.0, 2.0, phi=45.0)
    m = geo.mask(sec, sph)
    bg = ls.BackgroundSky(ls.LiveSky(0.0, 0.0))
    try:
        sky0, sky1 = _small_sky(), _small_sky(phi=62.0)
        (s0, k0), se0, m0, age0 = bg.get(sec, sph, m, 2.77, sky0, 10.0)
        assert age0 == 0.0 and m0 is m and bg.stats["waited"] == 1
        assert bg.get(sec, sph, m, 2.77, sky0, 11.0)[3] == 0.0 and bg.stats["fresh"] == 1
        (s1, k1), _se, _m, age1 = bg.get(sec, sph, m, 2.77, sky1, 15.0)
        assert s1 is s0 and age1 == pytest.approx(5.0)       # (the previous result while the new one is computed)
        bg._jobs[("A", "S", 2.77)][1].result(timeout=120)
        (s2, k2), _se, _m, age2 = bg.get(sec, sph, m, 2.77, sky1, 16.0)
        assert age2 == 0.0
        (sx, kx), _sx = ls.volume_sky(ls.LiveSky(0.0, 0.0), sec, sph, m, 2.77, sky1)
        assert ls.factor_of(s2) == ls.factor_of(sx) and s2["t_sys_budget_k"] == sx["t_sys_budget_k"]
        assert np.array_equal(k2, kx)
    finally:
        bg.close()


def test_rt31_coarse_rise_map_against_body_rise_k():
    """[D] #31 (section 10): the coarse rise map of a large body (its disk convolved with the azimuthal-mean RX
    pattern by FFT, tool.display.rt.sky_coarse_step_lam_d) gives body_rise_k's rise within 0.25 dB of T_sys at every
    direction tried (deep inside the disk, across the limb, outside; 0.14 dB at worst measured on the 72 face cases
    of section 10), within 3 % deep inside the disk."""
    from radar.plan import optimizer as mo
    from radar.rf import radar_model as rm, sky as skym
    from radar.rt import livesky as ls
    body = skym.parse(_small_sky(phi=mo.FACE_PHI[0] + 10.0, eps=5.0, radius=30.0)).bodies[0]
    fr = mo.face_frame(mo.FACE_PHI[0])
    rng = np.random.default_rng(31)
    ph = mo.FACE_PHI[0] + rng.uniform(-60.0, 60.0, 600)
    ep = rng.uniform(-60.0, 60.0, 600)
    dirs = skym.unit(ph, ep)
    n, eu, ev = (np.asarray(x, dtype=float) for x in fr)
    keep = dirs @ n > 0.3
    dirs = dirs[keep]
    ex = skym.body_rise_k(body, "S", 2.77, -30.0, fr, dirs)
    u0, h, mp = ls.coarse_rise_map(body, "S", 2.77, -30.0, fr, 0.25)
    co = ls._bilinear(u0, h, mp, dirs @ eu, dirs @ ev)
    t0 = rm.BANDS["S"].t_sys_k
    err_db = 10.0 * np.log10((t0 + co) / (t0 + ex))
    assert float(np.abs(err_db).max()) < 0.25
    deep = np.arccos(np.clip(dirs @ np.array(body.c), -1.0, 1.0)) < body.radius_rad - np.radians(5.0)
    assert deep.any() and np.allclose(co[deep], ex[deep], rtol=0.03)


def test_rt31_coarse_sky_layer_only_for_large_bodies():
    """[D] #31: with the coarse live sky on, a body of at least tool.display.rt.sky_coarse_body_deg gets a coarse layer,
    a smaller one (the Sun) keeps the exact rise; off (the default), every layer is exact."""
    from radar.rf import sky as skym
    from radar.rt import livesky as ls
    sky = {"bodies": [{"id": "MOON", "type": "moon", "phi_deg": 0.0, "eps_deg": 0.0, "angular_radius_deg": 30.0},
                      {"id": "SUN", "type": "sun", "phi_deg": 90.0, "eps_deg": 0.0, "angular_radius_deg": 0.27}]}
    for coarse, want in ((True, {"MOON": True, "SUN": False}), (False, {"MOON": False, "SUN": False})):
        live = ls.LiveSky(0.0, 0.0, coarse=coarse)
        eff = live.effective(sky)
        lays = live.layers(eff, skym.parse(eff), "S", 2.77, -30.0, 100)
        got = {lay.body.id: lay.coarse_step > 0.0 for lay in lays[:-1]}
        assert got == want


# ----------------------------------------------------------------------------------------------- RT-5 (section 11)
@pytest.fixture(scope="module")
def small_plan():
    """A one-sector mission computed with its plans kept (tests/test_loop.py's)."""
    import json
    from infra import mission as md
    from radar.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    return mission, res


def _looks(steps):
    return (np.concatenate([np.asarray(s.lk_p) for s in steps]), np.concatenate([np.asarray(s.lk_id) for s in steps]),
            [(d.t_s, d.face, d.echo_index) for s in steps for d in s.detections])


def _reuse(res, g):
    """The plan with the margin reuse g on every search volume (radar/loop/plan.played: RR / g, Pfa / g)."""
    r2 = copy.deepcopy(res)
    r2["margin_reuse"] = {"realloc_mode": "PRIO_SEARCH",
                          "sectors": {r["id"]: {"g": g} for r in r2["sectors"] if r.get("status") == "OK"}}
    return r2


def test_rt5_hot_update_with_the_plan_in_play_changes_nothing(small_plan, tmp_path):
    """RT-5 E1 (section 11.2 points 2, 4): a hot update with the plan in play keeps every source (same frames, no
    pointing appended) and leaves the looks, their ids and the detections exactly those of the engine not updated."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")
    a = fe.FastEngine(_fast_inputs(res), mission, seed=5, tables_path=tp)
    b = fe.FastEngine(_fast_inputs(res), mission, seed=5, tables_path=tp)
    a.advance(1.0)
    b.advance(1.0)
    rep = b.hot_update(dict(b.inputs.plan, mission=mission))
    assert rep["changed"] == rep["added"] == rep["idled"] == rep["pointings_added"] == 0 and rep["kept"] > 0
    xa = _looks([a.advance(0.5) for _ in range(3)])
    xb = _looks([b.advance(0.5) for _ in range(3)])
    assert len(xa[0]) > 100
    assert np.array_equal(xa[0], xb[0]) and np.array_equal(xa[1], xb[1]) and xa[2] == xb[2]


def test_rt5_hot_update_is_played_as_headless_and_equals_a_restart_in_content(small_plan, tmp_path):
    """RT-5 E2 / E3 (section 11.2 points 2-5, [D] #41-#43): a new plan (the margin reuse g = 2: RR / 2, Pfa / 2)
    adopted in place at the same instant by two engines advanced in different steps gives the same looks and
    detections after it (played = headless); the scheduler keeps its sources (their frames changed), and the
    content of the updated engine equals that of an engine restarted on the new plan: per pointing in play its table
    validity, false alarms, decision delay and listening window, the look tables, the sources' periods."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe
    from radar.loop import replan
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")
    a = fe.FastEngine(_fast_inputs(res), mission, seed=6, tables_path=tp)
    b = fe.FastEngine(_fast_inputs(res), mission, seed=6, tables_path=tp)
    for dt in (0.37, 0.41, 0.22):
        a.advance(dt)
    b.advance(1.0)
    assert a.k_c == b.k_c
    plan = {"version": 1, "t_s": 1.0, "mission_sig": "g2", "result": _reuse(res, 2.0), "mission": mission}
    ra, rb = a.hot_update(plan), b.hot_update(plan)
    assert ra["changed"] > 0 and ra["added"] == 0 and {k: ra[k] for k in ("kept", "changed")} == \
        {k: rb[k] for k in ("kept", "changed")}
    xa = _looks([a.advance(dt) for dt in (0.3, 0.9, 0.8)])
    xb = _looks([b.advance(1.0) for _ in range(2)])
    assert len(xa[0]) > 100
    assert np.array_equal(xa[0], xb[0]) and np.array_equal(xa[1], xb[1]) and xa[2] == xb[2]
    f = replan.swap_engine(b, plan, b.t, 6)
    live = b.sched.live_pointings()
    key = lambda s, i: (int(s.p_sector[i]), int(s.p_bin[i]), s.p_uv[i].tobytes(), int(s.p_face[i]))   # noqa: E731
    hk = {key(b.sched, i): i for i in np.flatnonzero(live)}
    fl = np.flatnonzero(f.sched.live_pointings())
    assert len(fl) and all(key(f.sched, j) in hk for j in fl)
    for name in ("p_valid", "p_fa", "p_rtt", "p_w", "p_rmax", "p_cos0"):
        assert all(getattr(b, name)[hk[key(f.sched, j)]] == getattr(f, name)[j] for j in fl), name
    for sid, ft in f.tables.sectors.items():
        ht = b.tables.sectors[sid]
        assert np.array_equal(ht.threshold, ft.threshold, equal_nan=True) and np.array_equal(ht.pfa, ft.pfa, equal_nan=True)
    per = lambda s: {(s.src_kind[i], s.src_label[i]): float(s.src_f[i, 2]) for i in range(len(s.src_kind))  # noqa: E731
                     if np.isfinite(s.src_next[i])}
    assert per(b.sched) == per(f.sched)


def test_rt5_reused_dwells_append_no_pointing(small_plan, tmp_path):
    """RT-5 [D] #43: the pointing table is append-only, and a dwell whose pointings are already in the table (a scan
    laid again with the same lattice, other dwell durations) reuses them: g = 2 then g = 1 again appends nothing the
    second time, and the sources come back to the first plan's frames' content."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")
    e = fe.FastEngine(_fast_inputs(res), mission, seed=7, tables_path=tp)
    e.advance(0.5)
    n0 = len(e.sched.p_sector)
    e.hot_update({"version": 1, "t_s": 0.5, "mission_sig": "g2", "result": _reuse(res, 2.0), "mission": mission})
    e.advance(0.5)
    r = e.hot_update({"version": 1, "t_s": 1.0, "mission_sig": "g1", "result": res, "mission": mission})
    assert r["pointings_added"] == 0 and len(e.sched.p_sector) == n0
    assert len(_looks([e.advance(0.5)])[0]) > 0


def test_rt5_handover_gives_lost_looks_to_the_face_that_sees_them(small_plan, tmp_path):
    """RT-5 [D] #40 (gap A3): an inertial volume with the ship turning at 6 deg/s about Z -- the looks turned beyond
    their face's scan limit are handed to the face of the smallest scan angle that holds them: the schedule is the
    same, every look handed over is one fewer lost (lost off = lost on + handed), and the handed looks are
    transmitted inside the receiving face's scan limit."""
    from test_pointing import _frame_inputs, _spin_nav
    from radar.loop import fastengine as fe
    base, res = small_plan
    inert = copy.deepcopy(base)
    inert["sectors"][0]["frame"] = "inertial"
    tp = str(tmp_path / "t.tables.pkl")
    nav = _spin_nav(6.0)
    off = fe.FastEngine(_frame_inputs(res, nav), inert, seed=4, tables_path=tp)
    on = fe.FastEngine(_frame_inputs(res, nav), inert, seed=4, tables_path=tp)
    on.hot_update(dict(on.inputs.plan, mission=inert), handover=True)
    for e_ in (off, on):                              # (no confirmation, no false alarm: the same schedule)
        e_.cm.secs.clear()
        e_.p_fa[:] = 0.0
    so, sn = off.advance(12.0), on.advance(12.0)
    assert int(so.lost.sum()) > 0 and int(sn.handed.sum()) > 0
    assert int(so.lost.sum()) == int(sn.lost.sum()) + int(sn.handed.sum())
    assert so.n_looks + int(so.lost.sum()) == sn.n_looks + int(sn.lost.sum())


def test_rt5_turn_code_and_background_relief():
    """RT-5 [D] #46 (#37 option c): a relief raster brought to a turned frame is the same raster turned (identity:
    the code itself; a turn of 90 deg about Z moves a cell by 90 deg of azimuth); BackgroundRelief waits for its
    first result, then answers at once with the last finished one while the new inputs are computed."""
    import threading
    from radar.plan import optimizer as mo
    from radar.rt import mission as rtm
    c = np.zeros((72, 36), bool)
    c[2:5, 18:20] = True                              # (azimuth 10-25 deg, elevation 0-10 deg)
    code = mo.relief_code(c)
    eye = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    assert rtm.turn_code(code, eye, eye) == code
    rz = (0.0, 1.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0)  # ship -> volume: the volume turned by -90 deg about Z
    got = mo.relief_grid(rtm.turn_code(code, eye, rz))
    assert np.array_equal(got, np.roll(c, 18, axis=0))      # (the volume's directions now 90 deg further in azimuth)
    bg = rtm.BackgroundRelief()
    gate = threading.Event()
    r1 = bg.get("k", lambda: {"A": 1}, {}, 0.0)
    assert r1["rl"] == {"A": 1} and r1["t_s"] == 0.0
    r2 = bg.get("k2", lambda: gate.wait(5.0) and {"A": 2}, {}, 3.0)
    assert r2["rl"] == {"A": 1}                       # (the last finished, its inputs of t = 0)
    gate.set()
    bg._job.result()
    assert bg.newer("k2", 0.0) and bg.latest("k2")["rl"] == {"A": 2}
    bg.close()


def test_rt5_reuse_meter_spare_step():
    """RT-5 [D] #45 (user #36): ReuseMeter.g -- one common factor for the search volumes, raised until a face's
    measured resource reaches the load ceiling or a volume its revisit floor, quantised down to
    reuse_grid_per_octave; nothing measured: no reuse."""
    from radar.plan import margin
    from radar.rt import play
    m = play.ReuseMeter(window_s=10.0, grid=4)
    mission = {"global": {}, "sectors": [{"id": "A", "rr_target_s": 8.0, "rr_min_s": 1.0}]}
    res = {"sectors": [{"id": "A", "status": "OK", "faces": {}}]}
    assert m.g(10.0, res, mission) == {}
    x = margin.load_ceiling(mission)
    # 10 s measured on face 0: the search of A takes 20 % of the S time, nothing else
    m.t_start = 0.0
    n = 100
    m._ev.append((np.linspace(0.05, 9.95, n), np.zeros(n, np.int64), np.zeros(n, np.int64), np.full(n, 0.02),
                  np.zeros((n, 5)), np.array(["A"] * n, object), np.ones(n), 10.0))
    g = m.g(10.0, res, mission)["A"]
    lam = min(x / 0.2, 8.0)
    assert g <= lam + 1e-9 and g > lam / 2.0 ** 0.25 - 1e-9
    assert abs(4.0 * np.log2(g) - round(4.0 * np.log2(g))) < 1e-9
