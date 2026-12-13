#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real-time pointing model (Documentation/Realtime_pointing_model.md): RT-4 live allocator (relief, face rebalancing,
allocation rule), the live sky in a background thread ([D] #30) and the coarse rise map of a large body ([D] #31).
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
