"""Radar skeleton gap F (user, 12 December 2026, Tracking_domain_specification.md section 6): the tracks of the play
(radar/loop/track.py), the threat levels from the CMS (cms/cms.py), TWS for L0-L3, Ku from L4, L10."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest


@pytest.fixture(scope="module")
def plan_s2():
    from infra import mission as md
    from radar.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0, rr_target_s=10.0, frame="ship")      # (10 s: TWS possible up to L1, rule B1)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    return mission, res


def _dir(phi_deg: float, eps_deg: float = 5.0) -> np.ndarray:
    p, e = math.radians(phi_deg), math.radians(eps_deg)
    return np.array([math.cos(e) * math.cos(p), math.cos(e) * math.sin(p), math.sin(e)])


def _inputs(res, motion, rcs_dbsm=15.0, until_s=math.inf):
    """One point target: motion(t) -> (unit direction, range km, range rate m/s) in the ship frame; no echo after
    until_s (the target vanishes)."""
    from radar.plan import optimizer as mo
    from radar.loop.interface import Echo, RadarInputs
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}
    faces = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]

    def oracle(lk):
        if lk.t_s >= until_s:
            return []
        u, r, vr = motion(lk.t_s)
        d = np.asarray(lk.dir_ship, float)
        if np.degrees(np.arccos(np.clip(d @ u, -1.0, 1.0))) > 3.0 * lk.hpbw_deg:
            return []
        _n, e_u, _e_v = faces[lk.face]
        a_h = e_u - (e_u @ d) * d
        a_h /= np.linalg.norm(a_h)
        a_v = np.cross(d, a_h)
        return [Echo(look_id=lk.look_id, range_km=r, range_rate_mps=vr,
                     off_u_deg=float(np.degrees(np.arctan((u @ a_h) / (u @ d)))),
                     off_v_deg=float(np.degrees(np.arctan((u @ a_v) / (u @ d)))), rcs_dbsm=rcs_dbsm)]
    return RadarInputs(plan=plan, nav=lambda t: {}, oracle=oracle)


def _fixed(t):
    u = np.array([0.8, 0.3, 0.1])
    return u / np.linalg.norm(u), 300.0 - 0.3 * t, -300.0


def _engines(res, mission, tmp_path, motion, seed=4, **kw):
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    tp = str(tmp_path / "t.tables.pkl")
    f = fe.FastEngine(_inputs(res, motion, **kw), mission, seed=seed, tables_path=tp)
    p = le.Engine(_inputs(res, motion, **kw), mission, seed=seed, tables_path=tp)
    f.p_fa[:] = 0.0
    p.outcome.fa = {}
    return f, p


def _force_level(monkeypatch, level):
    """The CMS answers this level for every track (the radar consumes it)."""
    from cms import cms
    monkeypatch.setattr(cms.ProvisionalCMS, "evaluate",
                        lambda self, t, reports: {r.tid: cms.Verdict(level) for r in reports})


def test_target_tracked_within_its_sigmas_and_engines_equal(plan_s2, tmp_path):
    """A confirmed target opens one track (a new track starts at the CMS's start level, Ku); held 120 s, its
    estimate stays within 3 sigma of the truth; it is never confirmed again; both engines give the same tracks."""
    from cms import cms
    mission, res = plan_s2
    f, p = _engines(res, mission, tmp_path, _fixed)
    rf, rp = f.run_to(120.0, 0.37), p.run_to(120.0, 1.0)
    assert rf.track_events == rp.track_events and rf.tracks == rp.tracks
    assert rf.conf_looks == rp.conf_looks and rf.looks == rp.looks
    opened = [e for e in rf.track_events if e["event"] == "opened"]
    assert len(opened) == 1 and opened[0]["level"] == cms.START_LEVEL
    assert len([c for c in rf.confirm if c["status"] == "confirmed"]) == 1      # (a touch may fail before: an eclipse)
    assert len(rf.tracks) == 1
    tr = rf.tracks[0]
    u, r, _vr = _fixed(120.0)
    est = np.asarray(tr["r_km"])
    ang = math.degrees(math.acos(np.clip(est @ u / np.linalg.norm(est), -1.0, 1.0)))
    bias = math.degrees(math.sqrt(2.0) * 1e-3 * __import__("radar.track.tracking", fromlist=["x"]).BIAS_MRAD)
    assert ang <= 3.0 * tr["sigma_deg"] + bias
    assert abs(np.linalg.norm(est) - r) <= 3.0 * tr["sigma_r_km"] + 0.01
    assert tr["updates"] >= 8


def test_vanishing_target_lost(plan_s2, tmp_path):
    """A target that vanishes at 30 s: its track lost (missed Ku updates or its uncertainty), never dropped silently."""
    mission, res = plan_s2
    f, _p = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    rf = f.run_to(80.0, 1.0)
    ends = [e for e in rf.track_events if e["event"] in ("lost", "dropped")]
    assert ends and ends[0]["event"] == "lost" and ends[0]["t_s"] > 30.0
    assert not rf.tracks


def test_tws_then_ku_by_the_cms_level(plan_s2, tmp_path, monkeypatch):
    """L0 (TWS: its volume revisits faster than the level's period): no Ku update, held by the search's detections;
    the CMS raising it to L6 switches it to Ku updates."""
    from radar.loop import track as lt
    mission, res = plan_s2
    assert float(mission["sectors"][0]["rr_target_s"]) <= __import__("cms.threat", fromlist=["x"]) \
        .level_params(0).period_s
    _force_level(monkeypatch, 0)
    f, _p = _engines(res, mission, tmp_path, _fixed)
    r1 = f.run_to(60.0, 1.0)
    modes = [e for e in r1.track_events if e["event"] == "mode"]
    assert modes and modes[0]["mode"] == "tws" and r1.tracks and r1.tracks[0]["mode"] == "tws"
    n_ku = sum(1 for lk in r1.conf_looks if lk.waveform.endswith(":ku"))
    _force_level(monkeypatch, 6)
    r2 = f.run_to(90.0, 1.0)
    assert r2.tracks and r2.tracks[0]["mode"] == "ku" and r2.tracks[0]["level"] == 6
    t_switch = next(e["t_s"] for e in r2.track_events if e["event"] == "mode")
    ku_after = [lk for lk in r2.conf_looks if lk.waveform.endswith(":ku") and lk.t_s > t_switch]
    assert len(ku_after) >= 0.5 * (90.0 - t_switch) / lt.th.level_params(6).period_s
    assert n_ku <= 30                                     # (the confirmation's looks only, before the switch)


def test_hand_over_between_faces(plan_s2, tmp_path, monkeypatch):
    """A Ku track crossing from one face to the next is updated by whichever face sees it (no loss)."""
    mission, res = plan_s2
    _force_level(monkeypatch, 6)

    p0 = 300.0 * _dir(25.0)
    v = 2.0 * _dir(115.0, 0.0)                          # 2 km/s across, a straight line (constant velocity)

    def moving(t):                                      # 25 deg -> about 53 deg over 80 s: across the face boundary
        x = p0 + v * t
        r = float(np.linalg.norm(x))
        return x / r, r, 1e3 * float(x @ v) / r
    f, _p = _engines(res, mission, tmp_path, moving)
    rf = f.run_to(80.0, 1.0)
    ku = [lk for lk in rf.conf_looks if lk.waveform.endswith(":ku")]
    assert len({lk.face for lk in ku}) >= 2
    assert not [e for e in rf.track_events if e["event"] == "lost"] and len(rf.tracks) == 1


def test_l10_given_by_the_cms_only():
    """L10 = L9 with a 0.1 s period, above the score's levels; the provisional CMS gives it to a close KKV at L9."""
    from cms import threat as th
    from cms import cms
    assert th.max_level() == 10 and th.level_of(1.0) == th.n_levels() - 1
    l9, l10 = th.level_params(9), th.level_params(10)
    assert l10.period_s == pytest.approx(0.1) and l10.angle_zone_deg == l9.angle_zone_deg
    near = cms.TrackReport(0, (50.0, 0.0, 0.0), (-10.0, 0.0, 0.0), 0.01, {"KKV": 1.0}, 9)
    far = cms.TrackReport(1, (2000.0, 0.0, 0.0), (0.1, 0.0, 0.0), 0.01, {"KKV": 1.0}, 9)
    other = cms.TrackReport(2, (50.0, 0.0, 0.0), (-10.0, 0.0, 0.0), 0.01, {"DEBRIS": 1.0}, 9)
    thr = th.score(th.TrackView(near.r_km, near.v_kmps, near.class_probs))
    assert cms.ProvisionalCMS._l10(near, thr)
    assert not cms.ProvisionalCMS._l10(other, thr)
    assert not cms.ProvisionalCMS._l10(far, th.score(th.TrackView(far.r_km, far.v_kmps, far.class_probs)))


def test_plan_tws_track_costs_no_ku():
    """C: a track held in TWS (level <= 3, its volume revisiting fast enough, inside it) costs nothing on the Ku
    timeline in the plan; the same track at L5 is a Ku track."""
    from infra import mission as md
    from radar.track import trackfile as tf
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0, rr_target_s=5.0, frame="ship")
    t = {"id": "T1", "r_km": list(300.0 * _dir(40.0)), "v_kmps": [0.0, 0.0, 0.0], "class_probs": {"GENERIC": 1.0}}
    assert tf.tws(t, sec, 2) and not tf.tws(t, sec, 5)
    assert not tf.tws(dict(t, r_km=list(300.0 * _dir(150.0))), sec, 2)       # out of its volume
    c = tf.tws_cost(t, sec, 2)
    assert c["mode"] == "tws" and c["tk"] == 0.0 and c["e"] == 0.0 and c["reachable"]


def test_characterisation_measures_only(plan_s2, tmp_path):
    """G1: the radar characterisation of a held target from its measures only: its S and Ku RCS near the truth's
    (15 dBsm, no fluctuation in this oracle), no manoeuvre detected on a constant-velocity target, its speed; the
    report carries no class of its own making."""
    mission, res = plan_s2
    f, _p = _engines(res, mission, tmp_path, _fixed)
    rf = f.run_to(60.0, 1.0)
    assert len(rf.tracks) == 1
    ch = rf.tracks[0]["char"]
    m_s, sd_s, n_s = ch["rcs_s"]
    m_k, sd_k, n_k = ch["rcs_ku"]
    assert n_s >= 5 and n_k >= 5
    assert abs(m_s - 15.0) <= 3.0 and abs(m_k - 15.0) <= 3.0
    assert ch["manoeuvre_ratio"] is not None and ch["manoeuvre_ratio"] < 1.0
    assert abs(ch["speed_kmps"] - 0.3) <= 3.0 * ch["sigma_speed_kmps"] + 0.05


def test_cms_classes_from_the_radar_measures():
    """G2: the CMS's probable classes from the radar's measures only (Bayes over the library, floor): a steady
    0.135 m2 object that never manoeuvres reads DECOY; the same RCS fluctuating and manoeuvring reads KKV; a tiny
    fluctuating one DEBRIS; a manoeuvre rules out the unpowered classes; every class keeps the floor."""
    from cms import cms
    lib = cms.class_library()

    def ch(m, sd, n=10, sp=7.0):
        return {"rcs_s": (m, sd, n), "rcs_ku": (m, sd, n), "speed_kmps": sp, "sigma_speed_kmps": 0.01}
    decoy = cms.classify(ch(-8.7, 1.0), lib, False)
    kkv = cms.classify(ch(-8.0, 3.5), lib, True)
    debris = cms.classify(ch(-20.0, 5.5), lib, False)
    assert max(decoy, key=decoy.get) == "DECOY" and max(kkv, key=kkv.get) == "KKV"
    assert max(debris, key=debris.get) == "DEBRIS"
    assert kkv["DEBRIS"] == pytest.approx(cms.CLASS_FLOOR) and kkv["DECOY"] == pytest.approx(cms.CLASS_FLOOR)
    for p in (decoy, kkv, debris):
        assert sum(p.values()) == pytest.approx(1.0) and min(p.values()) >= cms.CLASS_FLOOR - 1e-12
    slow = cms.classify(ch(0.0, 5.5, sp=3.0), lib, False)
    fast = cms.classify(ch(0.0, 5.5, sp=12.0), lib, False)                 # 12 km/s: above GENERIC's 10
    assert max(slow, key=slow.get) == "GENERIC" and fast["GENERIC"] < 0.5 * slow["GENERIC"]   # (a penalty, no veto)


def test_cms_classes_reach_the_tracks(plan_s2, tmp_path):
    """G2 in the play: the radar's report carries measures only, the CMS's classes come back with its level (display);
    both engines alike (test_target_tracked... compares the whole tracks)."""
    mission, res = plan_s2
    f, _p = _engines(res, mission, tmp_path, _fixed)
    rf = f.run_to(20.0, 1.0)
    pr = rf.tracks[0]["class_probs"]
    assert pr is not None and sum(pr.values()) == pytest.approx(1.0)


def test_cms_behaviour_separation_and_manoeuvre():
    """G3: a track first seen young within sep_km of a known one is a separation (the cue on both, raising the
    intent); one born far, or seen first when old, is not; a manoeuvre statistic raises the score."""
    from cms import cms
    c = cms.ProvisionalCMS()
    ch = {"rcs_s": (-8.0, 3.5, 10), "rcs_ku": (-8.0, 3.5, 10), "speed_kmps": 7.0, "sigma_speed_kmps": 0.01,
          "manoeuvre_z": 0.0}
    mother = cms.TrackReport(0, (500.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch, 30.0)
    c.evaluate(0.0, [mother])
    far = cms.TrackReport(2, (900.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch, 1.0)
    old = cms.TrackReport(3, (501.0, 1.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch, 60.0)
    daughter = cms.TrackReport(1, (502.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch, 2.0)
    v1 = c.evaluate(1.0, [mother, far, old, daughter])
    assert set(c.t_sep) == {0, 1}
    c2 = cms.ProvisionalCMS()
    c2.evaluate(0.0, [mother])
    v2 = c2.evaluate(1.0, [mother, cms.TrackReport(1, (502.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch, 60.0)])
    assert v1[1].score > v2[1].score
    man = dict(ch, manoeuvre_z=7.0)
    v3 = cms.ProvisionalCMS().evaluate(0.0, [cms.TrackReport(5, (500.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, man)])
    v4 = cms.ProvisionalCMS().evaluate(0.0, [cms.TrackReport(5, (500.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, 4, ch)])
    assert v3[5].score > v4[5].score


def test_plots_show_the_measured_direction(plan_s2, tmp_path):
    """User 13 December 2026: a detection carries the direction the radar measured (its noise and the alignment bias),
    what the plot shows; never the oracle's true direction."""
    from radar.track import tracking as trk
    mission, res = plan_s2
    f, _p = _engines(res, mission, tmp_path, _fixed)
    rf = f.run_to(10.0, 1.0)
    dets = [d for d in rf.detections if d.echo_index >= 0]
    assert dets and all(d.dir_meas is not None for d in dets)
    errs = []
    for d in dets:
        u, _r, _vr = _fixed(d.t_s)
        errs.append(math.degrees(math.acos(min(1.0, float(np.asarray(d.dir_meas) @ u)))))
    bias = math.degrees(math.sqrt(2.0) * 1e-3 * trk.BIAS_MRAD)
    assert min(errs) > 0.0 and np.median(errs) >= 0.5 * bias
