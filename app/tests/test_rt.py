#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real-time pointing model (Documentation/radar/Realtime_pointing_model.md): RT-4 live allocator (relief, face rebalancing,
allocation rule), the live sky in a background thread ([D] #30) and the coarse rise map of a large body ([D] #31);
RT-5 engine hot update (section 11: the scheduler adopts a plan in place, played = headless, face handover, the
relief in the volumes' frames, the margin reuse from the live load); RT-6 triggers and rate cap in the play (section
12: the check grid, the triggers, the player checked at the same instants as headless, the sky's age and the wait
beyond sky_age_slow_s, the false alarms per bin, the unchanged plan left in place).
The equality with RULES LIGHT on the 27 volume-instants of section 10 is measured by scratch scripts (one heavy run
at a time); these tests keep the properties that make it hold, on small missions with a cold sky."""
from __future__ import annotations

import copy

import numpy as np
import pytest


def _cap(sid, radius, range_km, rr, phi=0.0, eps=0.0):
    return {"id": sid, "shape": "cap", "phi0_deg": phi, "eps0_deg": eps, "radius_deg": radius, "target_type": "RV",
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
    computed in the worker thread; once that job has ended, the new result, equal to volume_sky's. (RT-6 [D] #52: the
    age counts from the first get() whose inputs differed from the result's: 0 at that get.)"""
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
        assert s1 is s0 and age1 == 0.0      # (the previous result while the new one is computed; stale from t = 15)
        bg._jobs[("A", "S", 2.77, False)][1].result(timeout=120)   # (RT-6b: one slot per volume and relief)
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
    e.cm.secs.clear()                         # (the scheduler alone: no confirmation, no false alarm)
    e.p_fa[:] = 0.0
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
    off.hot_update(dict(off.inputs.plan, mission=inert), handover=False)   # (both through the same update: only
    on.hot_update(dict(on.inputs.plan, mission=inert), handover=True)      # the handover differs)
    for e_ in (off, on):                              # (no confirmation, no false alarm: the same schedule)
        e_.cm.secs.clear()
        e_.p_fa[:] = 0.0
    so, sn = off.advance(12.0), on.advance(12.0)
    assert int(so.lost.sum()) > 0 and int(sn.handed.sum()) > 0
    assert int(so.lost.sum()) == int(sn.lost.sum()) + int(sn.handed.sum())
    # (the same schedule: the looks judged, lost or still pending at the step's end -- a look handed over instead of
    # lost may be pending, its decision after the step)
    assert (so.n_looks + int(so.lost.sum()) + len(off._pend["t"])
            == sn.n_looks + int(sn.lost.sum()) + len(on._pend["t"]))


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


# ----------------------------------------------------------------------------------------------- RT-6 (section 12)
class _Hot:
    """A stand-in for radar/rt/play.HotPlans: records the instants of its updates."""

    def __init__(self):
        self.at, self.meter, self.age, self.resets = [], None, 0.0, 0

    def update(self, eng, t, apply=None):
        self.at.append(float(t))
        return {"plan_s": 0.001, "hot_s": 0.0, "changed": True, "sky_age_s": self.age, "relief_age_s": 0.0,
                "slow_s": 0.0, "statuses": {}}

    def take(self, eng, step):
        pass

    def reset(self):
        self.resets += 1

    def close(self):
        pass


def _q_about_z(deg):
    a = np.radians(deg) / 2.0
    return [float(np.cos(a)), 0.0, 0.0, float(np.sin(a))]


def test_rt6_check_grid_rate_cap_and_ship_events():
    """RT-6 (12.2 point 1, #49, #5, #50): the checks fall on a grid of scenario time of max(check_step_s, speed /
    rate_cap_per_s) and at the own ship's change instants; a start is checked at once; no update closer than speed /
    rate_cap_per_s to the previous one (start and seek excepted)."""
    from types import SimpleNamespace
    from radar.loop import replan as lr
    hot = _Hot()
    rt = lr.RealTimePlans(lambda t: {}, change_instants=[1.2, 7.0], speed=1.0, hot=hot)
    assert rt.step_s() == pytest.approx(max(rt.check_step_s, 1.0 / rt.rate_cap))
    eng = SimpleNamespace(t=0.0)
    assert rt.next_check(0.0) == 0.0
    assert rt.check(eng, 0.0)["why"] == "start" and hot.at == [0.0]
    assert rt.next_check(0.0) == pytest.approx(rt.step_s())
    assert rt.next_check(1.0) == pytest.approx(1.0)
    assert rt.next_check(1.01) == pytest.approx(1.2)              # (the ship's command before the grid's instant)
    rt.check(eng, 1.2)
    assert hot.at[-1] == 1.2                                       # (trigger "ship")
    assert rt.next_check(1.2) > 1.2 + 1e-6                         # (an instant checked is not checked again)
    rt.speed = 100.0
    assert rt.step_s() == pytest.approx(100.0 / rt.rate_cap)
    assert rt.check(eng, 1.2 + 0.5 * rt.gap_s()) is None           # (the rate cap)
    rt.reset()
    assert hot.resets == 1 and rt.next_check(3.3) == 3.3 and rt.check(eng, 3.3)["why"] == "seek"


def test_rt6_triggers_turn_body_period():
    """RT-6 (12.2 point 2, 6 #1-#3): turn (the attitude turned by trigger_turn_deg), body (a surface moved by
    trigger_body_deg or its distance by trigger_body_dist_pct), period (update_period_s), none below; RT-PERF: sky (and
    load) wait update_min_spacing_s after the last update asked, kept until then."""
    from types import SimpleNamespace
    from radar.loop import replan as lr
    from radar.rf.environment import Surface
    att = {"deg": 0.0}
    moon = {"c": (1.0, 0.0, 0.0), "d": 3000.0}
    nav = lambda t: {"q_ship_to_icrf": _q_about_z(att["deg"])}                                  # noqa: E731
    surf = lambda t: (Surface("MOON", moon["c"], 1737.0, moon["d"], (1.0, 1.0), None, None),)   # noqa: E731
    hot = _Hot()
    rt = lr.RealTimePlans(lambda t: {}, nav=nav, surfaces_at=surf, sectors=[{"id": "A", "frame": "inertial"}],
                          speed=0.0, hot=hot)
    eng = SimpleNamespace(t=0.0)
    rt.check(eng, 0.0)
    att["deg"] = 0.5 * rt.turn_deg
    assert rt.check(eng, 0.5) is None
    att["deg"] = 1.01 * rt.turn_deg
    assert rt.check(eng, 1.0)["why"] == "turn"
    a = np.radians(1.01 * rt.body_deg)
    moon["c"] = (float(np.cos(a)), float(np.sin(a)), 0.0)
    assert rt.check(eng, 1.5)["why"] == "body"
    moon["d"] *= 1.0 + 1.01 * rt.body_dist
    hot.age = 5.0                                       # (RT-6b: an update adopted with a stale sky asks another)
    assert rt.check(eng, 2.0)["why"] == "body"
    hot.age = 0.0
    sp = rt.min_spacing_s
    assert sp > 0.5
    assert rt.check(eng, 2.5) is None                   # (RT-PERF: the sky trigger waits, kept)
    t_sky = 2.0 + sp
    assert rt.check(eng, t_sky)["why"] == "sky"
    assert rt.check(eng, t_sky + 0.5 * rt.period_s) is None
    assert rt.check(eng, t_sky + rt.period_s)["why"] == "period"


def test_rt6_player_checks_at_the_same_instants_as_headless(small_plan, tmp_path):
    """RT-6 (12.2 points 1, 5: played = headless): a player advanced in display steps toward targets that do not fall
    on the check grid, and a headless loop run to each check instant, update at the same instants of scenario time,
    the engine exactly there; the looks and detections after are the same."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe, replan as lr
    from radar.loop.player import RadarPlayer
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")
    hh = _Hot()
    seen = []

    class _Rec(_Hot):
        def update(self, eng, t, apply=None):
            seen.append(abs(float(eng.t) - float(t)))
            return super().update(eng, t, apply)
    hp = _Rec()
    pl = RadarPlayer(lambda: fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp))
    rp = lr.RealTimePlans(lambda t: {}, speed=1.0, hot=hp)
    rp.period_s, rp.min_spacing_s = 0.5, 0.0         # (an update at every check: no RT-PERF spacing)
    pl.set_planner(rp)
    for tgt in (0.37, 1.11, 1.9, 3.03):
        pl.advance_to(tgt)
    e = fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp)
    rt = lr.RealTimePlans(lambda t: {}, speed=1.0, hot=hh)
    rt.period_s, rt.min_spacing_s = 0.5, 0.0
    while e.t < 3.03 - 1e-9:
        t_c = rt.next_check(e.t)
        if t_c <= e.t + 1e-9:
            rt.check(e, t_c)
            continue
        e.run_to(min(3.03, t_c), 1.0)
    assert hp.at == hh.at and len(hp.at) >= 6 and max(seen) < 1e-9
    xa = _looks([pl._eng.advance(0.5) for _ in range(2)])
    xb = _looks([e.advance(1.0)])
    assert np.array_equal(xa[0], xb[0]) and np.array_equal(xa[1], xb[1]) and xa[2] == xb[2]


def test_rt6_fa_by_bin_and_the_margin_reuse():
    """RT-6 (12.2 point 8, user 13 December 2026): a live volume's false alarms per bin (play.fa_by_bin) averaged
    over its scan's pointings of a face are its face's false alarms per pointing (play.fa_per_pointing: the same
    formula); played() divides both by the margin reuse g (the Pfa per cell / g)."""
    from radar.loop import plan as lp
    from radar.rt import livesky as ls, mission as rtm, play
    mission = _rt_mission()
    out = rtm.LiveMission(ls.LiveSky(0.0, 0.0)).update(mission, 0.0)
    ep = play.engine_plan(out, {}, 0.0, mission, play.ScanKeeper())
    res = ep["result"]
    by = res["_fa_by_bin"]["A"]
    pl = next(r for r in res["sectors"] if r["id"] == "A")["_plan"]
    face = {(sid, k): v for sid, k, v in res["_fa_per_pointing"]}
    for k, v in ep["scans"]["A"][0].items():
        pts = [p for grp in v.get("dwell_uv", []) for p in grp]
        if pts:
            mean = float(np.mean([by[play._bin_of(float(u), float(w), pl["wf"])] for u, w in pts]))
            assert mean == pytest.approx(face[("A", int(k))], rel=1e-12)
    res2 = dict(res, margin_reuse={"realloc_mode": "PRIO_SEARCH", "sectors": {"A": {"g": 2.0}}})
    got = lp.played({"result": res2, "mission_sig": "x"})["result"]
    assert got["_fa_by_bin"]["A"] == pytest.approx([x / 2.0 for x in by])
    assert {(s, k): v for s, k, v in got["_fa_per_pointing"]}[("A", 0)] == pytest.approx(face.get(("A", 0), 0.0) / 2.0)


def test_rt6_sky_age_is_the_staleness_and_too_old_is_waited_for(monkeypatch):
    """RT-6 [D] #52 and user decision #30: the age of a stale sky counts from the first get() whose inputs differed
    from the result's; beyond max_age_s, get() waits for the worker and returns the present result (age 0)."""
    import threading
    from radar.plan import optimizer as mo
    from radar.rt import geometry as geo, livesky as ls
    sph = mo._sphere(-90.0, 90.0)
    sec = _cap("A", 30.0, 2000.0, 2.0, phi=45.0)
    m = geo.mask(sec, sph)
    gate = threading.Event()
    real = ls.volume_sky
    calls = []

    def gated(*a, **k):
        calls.append(1)
        if len(calls) > 1:
            gate.wait(30.0)
        return real(*a, **k)
    monkeypatch.setattr(ls, "volume_sky", gated)
    bg = ls.BackgroundSky(ls.LiveSky(0.0, 0.0))
    try:
        bg.get(sec, sph, m, 2.77, _small_sky(), 0.0)
        assert bg.get(sec, sph, m, 2.77, _small_sky(phi=62.0), 50.0)[3] == 0.0
        assert bg.get(sec, sph, m, 2.77, _small_sky(phi=62.0), 80.0)[3] == pytest.approx(30.0)
        threading.Timer(0.2, gate.set).start()
        got = bg.get(sec, sph, m, 2.77, _small_sky(phi=62.0), 111.0, max_age_s=60.0)
        assert got[3] == 0.0 and bg.stats["slowed"] == 1 and bg.finished >= 2
    finally:
        gate.set()
        bg.close()


def test_rt6_unchanged_live_plan_leaves_the_engine_as_it_is():
    """RT-6 (11.6 point 3): two live plans of the same inputs have the same signature (the scans the ScanKeeper kept
    are the same objects); a changed margin reuse changes it."""
    from radar.rt import livesky as ls, mission as rtm, play
    mission = _rt_mission()
    lm = rtm.LiveMission(ls.LiveSky(0.0, 0.0))
    keep = play.ScanKeeper()
    a = play.engine_plan(lm.update(mission, 0.0), {}, 0.0, mission, keep)
    b = play.engine_plan(lm.update(copy.deepcopy(mission), 1.0), {}, 1.0, mission, keep)
    assert play.plan_signature(a) == play.plan_signature(b)
    c = play.engine_plan(lm.update(copy.deepcopy(mission), 2.0), {}, 2.0, mission, keep, {"A": 2.0})
    assert play.plan_signature(c) != play.plan_signature(a)


def test_rt6_ship_change_instants():
    """RT-6 [D] #50: the own ship's commands (attitude commands after the start, impulses, burns' start and end)."""
    from radar.loop import replan as lr
    sc = {"ship": {"attitude": [{"t_s": 0.0}, {"t_s": 60.0}], "manoeuvres": [
        {"type": "burn", "t_s": 250.0, "duration_s": 6.0}, {"type": "impulse", "t_s": 300.0}]}}
    assert lr.ship_change_instants(sc) == [60.0, 250.0, 256.0, 300.0]


def test_rt6_prepare_models(monkeypatch):
    """RT-6 [D] #48: sim/radar_run.prepare refuses an unknown model."""
    from sim import radar_run as rr
    with pytest.raises(rr.RadarRunError):
        rr.prepare("nowhere.json", model="exact")

def test_rt6_a_scan_laid_again_is_turned_from_the_present_attitude(small_plan, tmp_path):
    """RT-6 (section 12.5, found on TEST_MOON_RV_MANOEUVRE): a volume whose scan the live plan lays again
    (plan["_relaid"]) has its pointings in play -- the reused ones too ([D] #43) -- turned from the attitude of the new
    plan, not from the one they were first laid at: an inertial volume, the ship turning at 6 deg/s, the same plan
    laid again at t = 5 s (30 deg turned) with the attitude of t = 5 s: the live pointings' volume-frame directions are
    the new Pointer's, and the next second loses fewer looks than the update without "_relaid"."""
    from test_pointing import _frame_inputs, _spin_nav
    from radar.loop import fastengine as fe
    base, res = small_plan
    inert = copy.deepcopy(base)
    inert["sectors"][0]["frame"] = "inertial"
    tp = str(tmp_path / "t.tables.pkl")
    nav = _spin_nav(6.0)
    lost = {}
    for relaid in (False, True):
        e = fe.FastEngine(_frame_inputs(res, nav), inert, seed=8, tables_path=tp)
        e.cm.secs.clear()
        e.p_fa[:] = 0.0
        e.advance(5.0)
        m5 = copy.deepcopy(inert)
        m5["global"]["nav"] = [{"q_ship_to_icrf": nav(5.0)["q_ship_to_icrf"]}]
        # the same lattice laid again (its scans given): the dwells reused, so their pointings keep the attitude they
        # were laid at unless "_relaid" turns them (a scan recomputed on the turned box would append new pointings,
        # laid at t = 5 s in both cases)
        plan = dict(e.inputs.plan, mission=m5, t_s=5.0, scans=e.sched.scans)
        if relaid:
            plan["_relaid"] = [inert["sectors"][0]["id"]]
        rep = e.hot_update(plan, handover=False)
        assert rep["pointings_added"] == 0                 # (the reused pointings, [D] #43)
        if relaid:
            s = e.sched
            sel = np.flatnonzero(s.live_pointings() & (np.asarray(s.p_sector) == 0))
            assert len(sel) and np.allclose(e.p_dvol[sel], e.pointer.vol_dirs(s.p_sector[sel], s.p_dir[sel]))
        e.p_fa[:] = 0.0
        lost[relaid] = int(e.advance(1.0).lost.sum())
    assert lost[False] > 0 and lost[True] < lost[False]


class _OffHot(_Hot):
    """A stand-in for a driver that computes off the play's path (RT-6b): done when `done` is True."""

    def __init__(self):
        super().__init__()
        self.done, self.asked, self.adopted = True, [], []

    def request(self, eng, t=None):
        from types import SimpleNamespace
        self.asked.append(float(t))
        return SimpleNamespace(t_s=float(t), future=SimpleNamespace(cancel=lambda: None))

    def ready(self, job, timeout=None):
        return self.done

    def commit(self, eng, job, apply=None):
        self.adopted.append((job.t_s, float(eng.t)))
        return {"plan_s": 0.001, "hot_s": 0.0, "changed": True, "sky_age_s": 0.0, "relief_age_s": 0.0,
                "slow_s": 0.0, "statuses": {}}


def test_rt6b_an_update_is_adopted_a_lag_after_its_request():
    """RT-6b (13.2 points 3-5): lag = clip(speed x update_lag_wall_s, min, max) on the check grid, the floor for
    ship / turn; the start at once; one in flight; an urgent trigger brings the flight's adoption to its instant; the
    play held while it is not computed; a seek drops it."""
    from types import SimpleNamespace
    from radar.loop import replan as lr
    hot = _OffHot()
    rt = lr.RealTimePlans(lambda t: {}, change_instants=[13.0], speed=10.0, hot=hot)
    rt.lag_wall_s, rt.lag_min_s, rt.lag_max_s, rt.period_s = 0.4, 1.0, 30.0, 10.0
    assert rt.lag_s() == pytest.approx(4.0) and rt.lag_s(True) == 1.0
    rt.speed = 1000.0
    assert rt.lag_s() == 30.0
    rt.speed = 0.0
    assert rt.lag_s() == 1.0
    rt.speed = 10.0
    eng = SimpleNamespace(t=0.0)

    def play_to(t_end):
        out = []
        while eng.t < t_end - 1e-9:
            t_c = rt.next_check(eng.t)
            if t_c <= eng.t + 1e-9:
                rec = rt.check(eng, t_c)
                out += [rec] if rec else []
                continue
            eng.t = min(t_end, t_c)
        return out
    assert rt.check(eng, 0.0)["why"] == "start" and hot.asked == []          # (at once)
    play_to(10.0 + 1e-6)
    assert hot.asked == [pytest.approx(10.0)]                                # (period)
    t_a = rt.adopt_at(10.0)
    assert t_a == pytest.approx(14.0)
    hot.done = False
    assert rt.ready(12.0) is True and rt.ready(t_a) is False
    hot.done = True
    play_to(14.0 + 1e-6)                                                     # (the ship's command at 13: urgent)
    assert hot.adopted[0] == (pytest.approx(10.0), pytest.approx(13.0))
    assert hot.asked[1] == pytest.approx(13.0) and hot.adopted[1] == (pytest.approx(13.0), pytest.approx(14.0))
    play_to(23.5)
    assert len(hot.asked) == 3
    rt.reset()
    n = len(hot.adopted)
    assert rt.next_check(3.0) == 3.0 and rt.check(eng, 3.0)["why"] == "seek" and len(hot.adopted) == n


def test_rt6b_player_and_headless_adopt_at_the_same_instants(small_plan, tmp_path):
    """RT-6b (13.1, played = headless): a player advanced in display steps and a headless loop request and adopt
    their updates at the same instants of scenario time."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe, replan as lr
    from radar.loop.player import RadarPlayer
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")

    def planner(hot):
        rp = lr.RealTimePlans(lambda t: {}, speed=1.0, hot=hot)
        rp.period_s, rp.lag_wall_s, rp.lag_min_s = 0.5, 0.7, 0.5
        rp.min_spacing_s = 0.0                        # (RT-PERF's spacing of the load / sky / period triggers: none)
        return rp
    hp, hh = _OffHot(), _OffHot()
    pl = RadarPlayer(lambda: fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp))
    pl.set_planner(planner(hp))
    for tgt in (0.37, 1.11, 1.9, 3.03):
        pl.advance_to(tgt)
    e = fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp)
    rt = planner(hh)
    while e.t < 3.03 - 1e-9:
        t_c = rt.next_check(e.t)
        if t_c <= e.t + 1e-9:
            rt.check(e, t_c)
            continue
        e.run_to(min(3.03, t_c), 1.0)
    assert hp.asked == hh.asked and len(hp.adopted) >= 2
    assert [a for a, _b in hp.adopted] == [a for a, _b in hh.adopted]
    assert [b for _a, b in hp.adopted] == pytest.approx([b for _a, b in hh.adopted])


def test_rt6b_a_prepared_hot_update_equals_one_computed_in_place(small_plan, tmp_path):
    """RT-6b (13.2 point 1): FastEngine.hot_update with prepare_update's result computed beforehand plays the same
    looks and detections as the update computing it itself."""
    from test_loop import _fast_inputs
    from radar.loop import fastengine as fe
    mission, res = small_plan
    tp = str(tmp_path / "t.tables.pkl")
    a = fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp)
    b = fe.FastEngine(_fast_inputs(res), mission, seed=3, tables_path=tp)
    plan = dict(a.inputs.plan, mission=mission, t_s=1.0)
    prepared = fe.prepare_update(plan, seed=3)                 # (before the engine reaches the update's instant)
    a.advance(1.0)
    b.advance(1.0)
    a.hot_update(plan, handover=False)
    b.hot_update(plan, handover=False, prepared=prepared)
    xa = _looks([a.advance(1.0)])
    xb = _looks([b.advance(1.0)])
    assert np.array_equal(xa[0], xb[0]) and np.array_equal(xa[1], xb[1]) and xa[2] == xb[2]
    with pytest.raises(ValueError):
        a.hot_update(plan, prepared=fe.prepare_update(plan, seed=4))


def test_rt6b_a_failed_update_is_reported_and_the_plan_kept():
    """RT-6b (13.2 point 6): a worker's exception is in the update's record, never raised; the next one starts from a
    fresh state."""
    from types import SimpleNamespace
    from radar.rt import play
    for worker in ("sync", "thread"):
        hot = play.HotPlans(lambda t: {}, live_mission=object(), reuse=False, worker=worker)
        eng = SimpleNamespace(t=0.0, seed=1, inputs=SimpleNamespace(plan={"result": {}}))
        hot.sig = "x"
        try:
            rec = hot.update(eng, 0.0)
        finally:
            hot.close()
        assert "AttributeError" in rec["error"] and rec["changed"] is False and hot.sig is None


def test_rt6b_background_sky_kept_while_the_volume_turned_a_little():
    """RT-6b [D] #60: a volume turned by less than turn_reuse_deg since its result's inputs keeps that result (age 0,
    no job); beyond, the present inputs are asked."""
    from radar.plan import optimizer as mo
    from radar.rt import geometry as geo, livesky as ls
    sph = mo._sphere(-90.0, 90.0)

    def turned(deg):
        c, s_ = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        return dict(_cap("A", 30.0, 2000.0, 2.0, phi=45.0), frame="inertial",
                    frame_m=(c, -s_, 0.0, s_, c, 0.0, 0.0, 0.0, 1.0), frame_eps_offset_deg=0.0)
    bg = ls.BackgroundSky(ls.LiveSky(0.0, 0.0))
    bg.turn_reuse_deg = 0.5
    try:
        a = turned(0.0)
        first = bg.get(a, sph, geo.mask(a, sph), 2.77, _small_sky(), 0.0)
        b = turned(0.3)
        got = bg.get(b, sph, geo.mask(b, sph), 2.77, _small_sky(), 10.0)
        assert got[3] == 0.0 and got[2] is first[2] and bg.stats["near"] == 1 and bg.stats["started"] == 1
        c = turned(0.8)
        bg.get(c, sph, geo.mask(c, sph), 2.77, _small_sky(), 20.0)
        assert bg.stats["near"] == 1 and bg.stats["started"] == 2
    finally:
        bg.close()


def test_rt6b_a_slow_drift_is_not_urgent():
    """RT-6b [D] #61: a turn since the last request at update_urgent_turn_dps or more is a manoeuvre; the orbit's
    drift over a long flight is not."""
    from types import SimpleNamespace
    from radar.loop import replan as lr
    att = {"deg": 0.0}
    nav = lambda t: {"q_ship_to_icrf": _q_about_z(att["deg"])}                                  # noqa: E731
    hot = _OffHot()
    rt = lr.RealTimePlans(lambda t: {}, nav=nav, speed=10.0, hot=hot)
    rt.lag_wall_s, rt.lag_min_s, rt.lag_max_s, rt.period_s, rt.urgent_dps = 3.0, 1.0, 30.0, 10.0, 0.2
    eng = SimpleNamespace(t=0.0)
    rt.check(eng, 0.0)
    rt.check(eng, 10.0)                                  # (period: asked, lag 30 s)
    att["deg"] = 0.033 * 35.0                            # (the drift: over trigger_turn_deg 30 s later)
    assert rt.check(eng, 35.0) is None and rt.next_check(35.0) > 35.0 and not hot.adopted
    att["deg"] += 10.0                                   # (a manoeuvre: the flight adopted at once)
    assert rt.check(eng, 35.5) is None and rt.next_check(35.5) == 35.5
    assert rt.check(eng, 35.5)["t_done_s"] == 35.5 and len(hot.asked) == 2 and rt.next_check(35.5) == 36.5

