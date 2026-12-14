"""Radar skeleton gap A (Documentation/radar/Radar_skeleton_gap_analysis.md; framing A1-A6 accepted by the user on
10 December 2026): the pointings of a volume not tied to the ship follow it while the ship turns."""
import copy
from dataclasses import replace
import math

import numpy as np
import pytest


def _rot_z(a_rad):
    c, s = math.cos(a_rad), math.sin(a_rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _spin_nav(w_dps):
    """A navigation turning the ship about its Z axis at w_dps from the identity at t = 0 (ship -> ICRF)."""
    def nav(t):
        a = math.radians(w_dps * float(t))
        return {"q_ship_to_icrf": [math.cos(a / 2), 0.0, 0.0, math.sin(a / 2)], "w_ship_dps": [0.0, 0.0, w_dps]}
    return nav


def test_pointer_turns_an_inertial_volume_and_loses_beyond_the_face():
    """A1: an inertial volume's pointing seen from a ship turning about Z is the planned one turned back by the angle
    turned (R^T d), within 1e-6 between two slices (first-order rate correction); a ship-frame volume is not
    turned; A3: a pointing turned beyond its face's scan limit is lost."""
    from radar.loop.pointing import Pointer, face_normals
    mission = {"global": {"nav": [{"q_ship_to_icrf": [1.0, 0.0, 0.0, 0.0]}]},
               "sectors": [{"id": "A", "frame": "inertial"}, {"id": "B"}]}
    p = Pointer(mission, _spin_nav(10.0), ["A", "B"])
    assert p.active
    n0 = face_normals()[0]
    ts = np.array([1.234, 3.0071, 1.234])
    d, cos_t, lost = p.turn(ts, np.array([0, 0, 1]), np.array([n0, n0, n0]), np.zeros(3, np.int64),
                            np.zeros(3, np.int64), np.full(3, 3.0))
    for j in range(2):
        want = _rot_z(math.radians(10.0 * ts[j])).T @ n0
        assert np.allclose(d[j], want, atol=1e-6)
        assert cos_t[j] == pytest.approx(float(want @ n0), abs=1e-6)
    assert np.allclose(d[2], n0) and not lost.any()                      # (B: tied to the ship)
    d, cos_t, lost = p.turn(np.array([8.0]), np.array([0]), np.array([n0]), np.zeros(1, np.int64),
                            np.zeros(1, np.int64), np.array([3.0]))     # 80 deg turned about Z
    want = _rot_z(math.radians(80.0)).T @ n0
    assert cos_t[0] == pytest.approx(float(want @ n0), abs=1e-6)
    assert lost[0] == (cos_t[0] < p.cos_limit(0, 3.0))
    assert lost[0]                                  # (the face's boresight tilted: still beyond the S scan limit)
    q = Pointer({"global": {}, "sectors": [{"id": "B"}]}, _spin_nav(10.0), ["B"])
    assert not q.active


def _frame_inputs(res, nav):
    from radar.loop.interface import Echo, RadarInputs
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}

    def oracle(lk):
        return [Echo(look_id=lk.look_id, range_km=200.0, range_rate_mps=-300.0, off_u_deg=0.05, off_v_deg=0.0,
                     rcs_dbsm=12.0)]
    return RadarInputs(plan=plan, nav=nav, oracle=oracle)


@pytest.fixture(scope="module")
def small_plan():
    import json
    from infra import mission as md
    from radar.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    return mission, res


def test_engines_turn_the_looks(small_plan, tmp_path):
    """A1, A6: the same volume declared inertial (identity attitude at the plan: the same plan) gives, with a ship
    that does not turn, exactly the looks of the ship-frame volume (non-regression); with the ship turning about Z,
    the fast and Python engines transmit the same turned looks (the planned direction turned back by the angle
    turned), and the looks turned beyond their face are lost and counted, not transmitted."""
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    base, res = small_plan
    mission = copy.deepcopy(base)
    mission["sectors"][0]["frame"] = "ship"
    inert = copy.deepcopy(base)
    inert["sectors"][0]["frame"] = "inertial"
    tp = str(tmp_path / "t.tables.pkl")
    ship = fe.FastEngine(_frame_inputs(res, lambda t: {}), mission, seed=4, tables_path=tp)
    still = fe.FastEngine(_frame_inputs(res, _spin_nav(0.0)), inert, seed=4, tables_path=tp)
    assert not ship.pointer.active and still.pointer.active
    # (gap A alone: every look of this oracle detects; the confirmations, gap E, are tested in tests/test_confirm.py)
    for e_ in (ship, still):
        e_.cm.secs.clear()
    ship.p_fa[:] = 0.0
    still.p_fa[:] = 0.0
    a, b = ship.run_to(5.0, 1.0), still.run_to(5.0, 1.0)
    assert a.looks and len(a.looks) == len(b.looks)
    for x, y in zip(a.looks, b.looks):
        assert x.look_id == y.look_id and np.allclose(x.dir_ship, y.dir_ship, atol=1e-12)
    # (the measured directions drawn from the looks' directions: equal to rounding, user 13 December 2026)
    assert [replace(d, dir_meas=None) for d in a.detections] == [replace(d, dir_meas=None) for d in b.detections]
    assert all(np.allclose(x.dir_meas, y.dir_meas, atol=1e-12) for x, y in zip(a.detections, b.detections))
    # the ship turning at 6 deg/s about Z: both engines, the same turned looks
    nav = _spin_nav(6.0)
    f = fe.FastEngine(_frame_inputs(res, nav), inert, seed=4, tables_path=tp)
    p = le.Engine(_frame_inputs(res, nav), inert, seed=4, tables_path=tp)
    f.p_fa[:] = 0.0
    p.outcome.fa = {}
    f.cm.secs.clear()
    p.cm.secs.clear()
    rf, rp = f.run_to(12.0, 1.0), p.run_to(12.0, 1.0)
    # (the looks transmitted before the end compared: the fast engine also gives the last looks of a dwell started
    # before it; seen since the margin reuse is played, 12 December 2026: this plan revisits at 1 s, not 30 s)
    lf, lp_ = [x for x in rf.looks if x.t_s < 12.0], [x for x in rp.looks if x.t_s < 12.0]
    assert lf and len(lf) == len(lp_)
    for x, y in zip(lf, lp_):
        assert x.look_id == y.look_id and np.allclose(x.dir_ship, y.dir_ship, atol=1e-12)
        assert x.hpbw_deg == pytest.approx(y.hpbw_deg, rel=1e-12)
    assert [d.look_id for d in rf.detections if d.t_s < 12.0] == [d.look_id for d in rp.detections if d.t_s < 12.0]
    # (72 deg turned: some leave face 0/1; the fast engine also counts those of the dwells started before the end)
    n_after = sum(1 for x in rf.looks if x.t_s >= 12.0)
    assert all(a >= b for a, b in zip(rf.lost, rp.lost)) and sum(rf.lost) - sum(rp.lost) <= n_after
    assert sum(rp.lost) > 0
    # a turned look is its planned direction turned back by the angle turned at its instant
    ref = fe.FastEngine(_frame_inputs(res, lambda t: {}), mission, seed=4, tables_path=tp)
    ref.cm.secs.clear()
    planned = {}                      # (gap E: the look ids follow the judging order, lost looks have none)
    for lk in ref.run_to(12.0, 1.0).looks:
        planned.setdefault((round(lk.t_s, 9), lk.face), []).append(np.asarray(lk.dir_ship))
    for lk in rf.looks[::97]:
        rot = _rot_z(math.radians(6.0 * lk.t_s)).T
        assert any(np.allclose(lk.dir_ship, rot @ d0, atol=1e-5) for d0 in planned[(round(lk.t_s, 9), lk.face)])


def test_attitude_triggers_a_replan():
    """A4: the play plans again when the ship has turned by replan_attitude_deg since the plan's instant, seen in its
    navigation; not without navigation or below the angle; one re-plan per turn (spec 8.15)."""
    from radar.loop import replan as lr
    assert lr.turned_deg(_spin_nav(1.0), 1.0, 4.0) == pytest.approx(3.0, abs=1e-9)
    # a slow turn (below replan_settle_dps): due as soon as the angle is reached
    slow = 0.5 * lr.REPLAN_SETTLE_DPS
    r = lr.Replanner(lambda t: {}, 0.0, 60.0, nav=_spin_nav(slow), attitude_deg=2.0)
    t2 = 2.0 / slow
    assert not r.attitude_due(0.0, t2 - 0.1) and r.attitude_due(0.0, t2 + 0.1) and not r.attitude_due(t2, t2 + 1.0)
    # one re-plan per turn (spec 8.15): a fast turn waits until replan_hold_max_s after it was first seen
    r = lr.Replanner(lambda t: {}, 0.0, 60.0, nav=_spin_nav(1.0), attitude_deg=2.0)
    assert not r.attitude_due(0.0, 1.9) and not r.attitude_due(0.0, 2.1)
    assert not r.attitude_due(0.0, 2.1 + lr.REPLAN_HOLD_MAX_S - 0.5)
    assert r.attitude_due(0.0, 2.1 + lr.REPLAN_HOLD_MAX_S)
    assert not lr.Replanner(lambda t: {}, 0.0, 60.0).attitude_due(0.0, 100.0)


def test_pointer_exact_with_the_navigation_of_many_instants():
    """A1 with RadarInputs.nav_many: every look turned exactly at its own instant (no slice): an inertial volume's
    pointing is R(t)^T d to 1e-12; a velocity-frame volume follows the orbit's axes."""
    from radar.loop.pointing import Pointer, face_normals

    def many(ts):
        ts = np.asarray(ts, float)
        rot = np.array([_rot_z(math.radians(10.0 * t)) for t in ts])
        a = 1e-3 * ts                                    # an orbit in the XY plane, turning at 1e-3 rad/s
        r = 7000.0 * np.stack([np.cos(a), np.sin(a), 0 * a], 1)
        v = 7.5 * np.stack([-np.sin(a), np.cos(a), 0 * a], 1)
        return rot, r, v
    nav0 = {"q_ship_to_icrf": [1.0, 0.0, 0.0, 0.0], "central_body": "earth", "r_km": [7000.0, 0.0, 0.0],
            "v_kms": [0.0, 7.5, 0.0]}
    mission = {"global": {"nav": [nav0]}, "sectors": [{"id": "A", "frame": "inertial"},
                                                      {"id": "V", "frame": "velocity"}]}
    p = Pointer(mission, lambda t: {}, ["A", "V"], nav_many=many)
    n0 = face_normals()[1]
    ts = np.array([0.5, 2.25, 7.0, 7.0])
    d, _c, _l = p.turn(ts, np.array([0, 0, 0, 1]), np.tile(n0, (4, 1)), np.ones(4, np.int64), np.zeros(4, np.int64),
                       np.full(4, 3.0))
    for j in range(3):
        assert np.allclose(d[j], _rot_z(math.radians(10.0 * ts[j])).T @ n0, atol=1e-12)
    # the velocity frame turned by 1e-3 x 7 rad with the orbit, the ship by 70 deg: R^T A^T A0 n0
    rot, r, v = many(ts[3:])
    want = rot[0].T @ _rot_z(1e-3 * 7.0) @ n0
    assert np.allclose(d[3], want, atol=1e-9)
