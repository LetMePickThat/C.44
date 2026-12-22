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
                        lambda self, t, reports, *_a: {r.tid: cms.Verdict(level) for r in reports})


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
    held = [d for d in r1.detections if d.band == "S" and d.track >= 0]   # (the S plots holding it: its colour,
    assert held and {d.track for d in held} <= {int(x["track"]) for x in r1.tracks}   # user 15 Dec 2026)
    n_ku = sum(1 for lk in r1.conf_looks if lk.waveform.endswith(":ku"))
    _force_level(monkeypatch, 6)
    r2 = f.run_to(90.0, 1.0)
    assert r2.tracks and r2.tracks[0]["mode"] == "ku" and r2.tracks[0]["level"] == 6
    t_switch = next(e["t_s"] for e in r2.track_events if e["event"] == "mode")
    ku_after = [lk for lk in r2.conf_looks if lk.waveform.endswith(":ku") and lk.t_s > t_switch]
    assert len(ku_after) >= 0.5 * (90.0 - t_switch) / lt.th.level_params(6).period_s
    assert n_ku <= 30                                     # (the confirmation's looks only, before the switch)


def test_force_and_prohibit_active_tracking(plan_s2, tmp_path, monkeypatch):
    """User, 15 December 2026: the operator forces the active tracking (Ku updates) of a TWS track whatever its
    level, then prohibits it (TWS kept whatever its level), then removes the choice (the rule back); applied from the
    next manager cycle, recorded as operator actions (kind "at"); the track menu greys one while the other is on."""
    from radar.loop import operator as lop
    from ui.common import sim_view as sv
    mission, res = plan_s2
    _force_level(monkeypatch, 0)
    f, _p = _engines(res, mission, tmp_path, _fixed)
    r1 = f.run_to(60.0, 1.0)
    tid = int(r1.tracks[0]["track"])
    assert r1.tracks[0]["mode"] == "tws"
    assert lop.apply(f, tid, "force", "at")
    r2 = f.run_to(75.0, 1.0)
    assert r2.tracks[0]["mode"] == "ku" and r2.tracks[0]["at_op"] == "force"
    assert any(lk.waveform.endswith(":ku") and lk.t_s > 60.0 for lk in r2.conf_looks)
    _force_level(monkeypatch, 6)
    assert lop.apply(f, tid, "prohibit", "at")
    r3 = f.run_to(110.0, 1.0)
    assert r3.tracks[0]["mode"] == "tws" and r3.tracks[0]["level"] == 6
    assert lop.apply(f, tid, "", "at")
    r4 = f.run_to(125.0, 1.0)
    assert r4.tracks[0]["mode"] == "ku" and r4.tracks[0]["at_op"] == ""
    top = sv.operator_menu_entries({"at_op": "force"})[sv.AT_ENTRIES]
    assert top[0][2] and top[0][3] and not top[1][3]
    top = sv.operator_menu_entries({"at_op": "prohibit"})[sv.AT_ENTRIES]
    assert top[1][2] and not top[0][3]
    top = sv.operator_menu_entries({})[sv.AT_ENTRIES]
    assert all(e[3] and not e[2] for e in top)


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
    """L10 = L9 with a 0.1 s period, above the score's levels; the provisional CMS gives it to a close RV at L9."""
    from cms import threat as th
    from cms import cms
    assert th.max_level() == 10 and th.level_of(1.0) == th.n_levels() - 1
    l9, l10 = th.level_params(9), th.level_params(10)
    assert l10.period_s == pytest.approx(0.1) and l10.angle_zone_deg == l9.angle_zone_deg
    near = cms.TrackReport(0, (50.0, 0.0, 0.0), (-10.0, 0.0, 0.0), 0.01, {"RV": 1.0}, 9)
    far = cms.TrackReport(1, (2000.0, 0.0, 0.0), (0.1, 0.0, 0.0), 0.01, {"RV": 1.0}, 9)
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
    0.135 m2 object that never manoeuvres reads DECOY; an RV seen nose-on (FR_truth, 20 December 2026: S -2.8 /
    Ku +1.8 dBsm, little fluctuation) and manoeuvring reads RV; the former test's -8 dBsm object fluctuating 3.5 dB
    (the aspect-averaged RV of the old library) now reads GENERIC; a tiny fluctuating one DEBRIS; a manoeuvre rules out
    the unpowered classes; every class keeps the floor."""
    from cms import cms
    lib = cms.class_library()

    def ch(m, sd, n=10, sp=7.0):
        return {"rcs_s": (m, sd, n), "rcs_ku": (m, sd, n), "speed_kmps": sp, "sigma_speed_kmps": 0.01}
    decoy = cms.classify(ch(-8.7, 1.0), lib, False)
    rv = cms.classify({"rcs_s": (-2.8, 0.4, 10), "rcs_ku": (1.8, 1.0, 10), "speed_kmps": 7.0, "sigma_speed_kmps": 0.01},
                      lib, True)
    wide = cms.classify(ch(-8.0, 3.5), lib, True)
    assert max(wide, key=wide.get) == "GENERIC"
    debris = cms.classify(ch(-20.0, 5.5), lib, False)
    assert max(decoy, key=decoy.get) == "DECOY" and max(rv, key=rv.get) == "RV"
    assert max(debris, key=debris.get) == "DEBRIS"
    assert rv["DEBRIS"] == pytest.approx(cms.CLASS_FLOOR) and rv["DECOY"] == pytest.approx(cms.CLASS_FLOOR)
    for p in (decoy, rv, debris):
        assert sum(p.values()) == pytest.approx(1.0) and min(p.values()) >= cms.CLASS_FLOOR - 1e-12
    slow = cms.classify(ch(-8.0, 5.5, sp=3.0), lib, False)                 # (-8 dBsm: GENERIC and DEBRIS compete; at 0 dBsm
    fast = cms.classify(ch(-8.0, 5.5, sp=12.0), lib, False)                #  the nose-on RV class no longer does, 20 Dec 2026)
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


# ---------------------------------------------------------------------------------------------------------------------
# TM-1 (Documentation/tracking/Track_manoeuvre_study.md section 7, decisions D1-D10 and D13 accepted by the user on 13 December
# 2026): manoeuvre gate (M1), manoeuvre detection (M2), duplicate merge (M4), re-offer before opening (M3), lost-track
# re-acquisition (D10). Small synthetic cases; the manager's pieces driven directly where the engine is not needed.

def _bare_tm():
    """A track manager without a session: only what the gates, the filter, the merge and the re-offer use."""
    from types import SimpleNamespace
    from radar.loop import track as lt
    tm = lt.TrackManager(
        SimpleNamespace(rng=np.random.default_rng(1), q=0.01),
        {"global": {}, "sectors": []},
    )
    tm.secs = {"S01": {}}
    tm.cms_cycle = 10 ** 9                                           # (a CMS cycle already scheduled)
    tm._mode_for = lambda tr, t: "tws"                              # (no volume: no Ku update scheduled)
    tm.link = []                                                    # (the data link's messages)
    return tm


def _trk(tid, x, p, t, level=2):
    from radar.loop import track as lt
    tr = lt.Track(tid, "S01", float(t), np.asarray(x, float), np.asarray(p, float), 5.66e-3, "GENERIC", level,
                  t_assoc=float(t), t_born=float(t))
    return tr


def _plot(t, x_km, look_id, jid=1, cell_km=0.0015, sig_deg=0.01, snr_db=20.0):
    from types import SimpleNamespace
    x = np.asarray(x_km, float)
    r = float(np.linalg.norm(x))
    return SimpleNamespace(t_r=float(t), d_in=x / r, r_km=r, sig_deg=sig_deg, hp_s_deg=1.52, cell_km=cell_km,
                           snr_lin=10.0 ** (snr_db / 10.0), rcs_db=math.nan, det=SimpleNamespace(look_id=look_id),
                           jid=jid, sid="S01", vr_mps=0.0)


def test_manoeuvre_gate_bounded():
    """T2 (M1, D2, D3): the envelope 0.5 a_g dt^2 with a_g = 10 g: 0.49 m at 0.1 s, 49 m at 1 s, 3.8 km at 8.8 s,
    capped at track_gate_dt_max_s (10 s: 4.9 km) at 20 s; it adds to the Ku update's range gate."""
    from radar.loop import track as lt
    tr = _trk(0, [1000.0, 0, 0, 0, 0, 0], np.eye(6) * 1e-6, 0.0)
    a = lt.GATE_ACCEL_KMPS2
    assert a == pytest.approx(98.0665e-3)
    for dt, e_km in ((0.1, 0.00049), (1.0, 0.049), (8.8, 3.797), (20.0, 4.903)):
        assert lt.TrackManager.env_km(tr, dt) == pytest.approx(e_km, rel=1e-3)
    assert lt.TrackManager.env_km(tr, 20.0) == pytest.approx(0.5 * a * lt.GATE_DT_MAX_S ** 2)
    rn = (0, 0.01, 1000.0, 0.0, 8.8, 0.074, False, 0.0)              # (tid, dur, r0, vr, t0, gate, cluster, t_ref)
    assert lt.TrackManager.run_gate(rn, 8.8) == pytest.approx(0.074 + 3.797, rel=1e-3)


def test_nis_detects_burn():
    """T3 (M2, D5): a constant-velocity target updated every second for 120 s (range 1 m, across 15 m): few false
    manoeuvre detections (the 99 % test: 1 % expected, at most 4 of 120 here); then a burn of 80 m/s2 along the line
    of sight:
    detected at the first update after its start, the covariance inflated and the noise raised for the hold time."""
    from radar.loop import track as lt
    tm = _bare_tm()
    rng = np.random.default_rng(7)
    x0 = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    tr = _trk(0, x0, np.diag([1e-6, 2.25e-4, 2.25e-4, 1e-8, 1e-6, 1e-6]), 0.0)
    tm.tracks[0] = tr

    def update(t, pos):
        tm._advance(tr, t)
        r = float(np.linalg.norm(pos))
        st_deg = math.degrees(0.015 / r)
        d = pos / r
        e1 = np.cross(d, [0.0, 0.0, 1.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        dm = d + math.radians(st_deg) * (rng.standard_normal() * e1 + rng.standard_normal() * e2)
        tm._update_pos(tr, dm / np.linalg.norm(dm), r + 0.001 * rng.standard_normal(), st_deg, 0.001)
        tr.t_assoc = t
    for k in range(1, 121):
        update(float(k), x0[0:3] + x0[3:6] * k)
    false = sum(1 for e in tm.events if e["event"] == "manoeuvre")
    assert tm.n_manoeuvre <= 4 and false <= 4
    n0 = tm.n_manoeuvre
    acc = np.array([0.08, 0.0, 0.0])                                  # 80 m/s2 along the line of sight from 120 s
    update(121.0, x0[0:3] + x0[3:6] * 121.0 + 0.5 * acc)
    assert tm.n_manoeuvre == n0 + 1 and lt.TrackManager.manoeuvring(tr, 121.0)
    assert tr.nis[-1][0] > lt._chi2_ppf(lt.MANOEUVRE_P, 3)         # (the statistic kept: before the inflation;
    #   61 here: 40 m off with the noise and the prediction's covariance; the former bound 100 was a guess, never run)
    assert not lt.TrackManager.manoeuvring(tr, 121.0 + lt.MANOEUVRE_HOLD_S + 0.1)


def test_duplicate_tracks_merge_keep_older():
    """T4 (M4, D6, D7, D13): two tracks on one object: still two after 2 CMS cycles, one after 3: the older number,
    its classes, the younger's identity taken only because the older's is pending; the younger dropped 'merged into
    T0' (the journal's event), the older's 'merged' event; the CMS forgets the younger and withdraws the separation
    cue the pair raised."""
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    a.cms_probs, b.cms_probs, b.cms_identity = {"SHIP": 0.96}, {"SHIP": 0.5, "RV": 0.5}, "hostile"
    tm.tracks = {0: a, 1: b}
    tm.cms.t_sep = {0: 0.5, 1: 0.5}
    tm.cms.sep_mates = {0: {1}, 1: {0}}
    tm.cms.seen = {0, 1}
    for t0 in (1.0, 2.0):
        tm._merge_duplicates(t0)
        assert set(tm.tracks) == {0, 1}
    tm._merge_duplicates(3.0)
    assert set(tm.tracks) == {0}
    kept = tm.tracks[0]
    assert kept.cms_probs == {"SHIP": 0.96} and kept.cms_identity == "hostile" and kept.merged == [(1, 3.0)]
    ev = [e for e in tm.events if e["event"] == "dropped"]
    assert len(ev) == 1 and ev[0]["track"] == 1 and ev[0]["why"] == "merged into T0" and ev[0]["merged_into"] == 0
    assert any(e["event"] == "merged" and e["track"] == 0 for e in tm.events)
    assert not tm.cms.t_sep and 1 not in tm.cms.seen
    # the data link (user, 16 December 2026): the younger's "drop" names the kept track, then the kept track's state
    # after the merge, at the merge's instant (no navigation here: the ship frame)
    assert [(m["kind"], m["track"]) for m in tm.link] == [("drop", 1), ("state", 0)]
    assert tm.link[0]["merged_into"] == 0 and tm.link[1]["t_s"] == tm.link[1]["t_est_s"] == 3.0
    x3, _p3 = tm._predict(kept, 3.0)             # (its estimate extrapolated to the sent instant)
    assert np.allclose(tm.link[1]["r_km"], x3[0:3]) and np.allclose(tm.link[1]["v_kms"], x3[3:6])
    assert tm.link[1]["frame"] == "ship"


def test_parallel_objects_not_merged():
    """T5 (M4, D8): two objects 400 m apart with the same velocity, each updated in Ku (range 1 m, across 15 m): two
    tracks for 120 CMS cycles; two uncertain tracks updated by two plots of one look (resolved by the radar) are not
    merged while that look is within the last track_merge_cycles CMS periods (then, no longer resolved, they are)."""
    tm = _bare_tm()
    p = np.diag([1e-6, 2.25e-4, 2.25e-4, 1e-8, 1e-8, 1e-8])
    xa = np.array([500.0, 0.0, 0.0, -2.0, 0.3, 0.0])
    xb = xa + np.array([0.0, 0.4, 0.0, 0.0, 0.0, 0.0])
    tm.tracks = {0: _trk(0, xa, p, 0.0), 1: _trk(1, xb, p, 0.0)}
    for k in range(1, 121):
        for tr, x in ((tm.tracks[0], xa), (tm.tracks[1], xb)):         # (each held by its own updates)
            tr.t, tr.t_assoc, tr.x, tr.p = float(k), float(k), x + np.r_[x[3:6] * k, 0, 0, 0], p.copy()
        tm._merge_duplicates(float(k))
    assert set(tm.tracks) == {0, 1} and tm.n_merged == 0
    tm2 = _bare_tm()
    big = np.diag([1.0, 1.0, 1.0, 1e-4, 1e-4, 1e-4])
    tm2.tracks = {0: _trk(0, xa, big, 0.0), 1: _trk(1, xb, big, 0.0)}
    tm2._by_look(_plot(0.5, xa[0:3], look_id=42), 0)
    tm2._by_look(_plot(0.5, xb[0:3], look_id=42), 1)
    assert (0, 1) in tm2.no_merge
    for k in range(1, 4):                                             # (blocked while the look is recent)
        tm2._merge_duplicates(float(k))
    assert set(tm2.tracks) == {0, 1} and not tm2.merge_streak
    for k in range(4, 12):                                            # (no longer resolved: the block lapses)
        tm2._merge_duplicates(float(k))
    assert set(tm2.tracks) == {0}


def test_confirmed_plot_near_track_updates_it():
    """T6 (M3, D9): a confirmed plot inside a live track's gate (2 s after its last update) updates it and opens
    nothing; a plot within track_split_window_s of the track's last update by another plot is not re-offered (the
    radar resolved two objects: a new track, its parent link later, TM-3)."""
    from radar.loop import track as lt
    tm = _bare_tm()
    x = np.array([500.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    tm.tracks = {0: _trk(0, x, np.diag([1e-6, 2.5e-3, 2.5e-3, 1e-6, 1e-4, 1e-4]), 10.0)}
    tm._tid = 1
    j = _plot(12.0, [500.01, 0.01, 0.0], look_id=7)
    assert tm.open(j, 12.1) is None
    assert set(tm.tracks) == {0} and tm._tid == 1 and tm.n_reoffered == 1
    assert tm.tracks[0].n_upd == 1 and tm.tracks[0].t_assoc == pytest.approx(12.0)
    assert [e["event"] for e in tm.events] == ["plot re-offered"]
    j2 = _plot(12.3, [500.01, 0.01, 0.0], look_id=8, jid=2)
    assert tm._resolved(tm.tracks[0], j2)                            # (updated 0.3 s before by another plot)
    assert not tm._resolved(tm.tracks[0], _plot(12.0 + lt.SPLIT_WINDOW_S + 0.2, [500.0, 0.0, 0.0], 9, 3))


def test_lost_track_reacquired_keeps_number():
    """D10: a lost track's prediction is kept track_gate_dt_max_s (not shown: not in the live tracks); a confirmed plot
    in its gate takes its number back ('re-acquired'), the CMS keeping its memory meanwhile; after the time, forgotten."""
    from radar.loop import track as lt
    tm = _bare_tm()
    x = np.array([800.0, 0.0, 0.0, -1.0, 0.0, 0.0])
    tr = _trk(3, x, np.diag([1e-6, 2.5e-3, 2.5e-3, 1e-6, 1e-4, 1e-4]), 17.0)
    tr.cms_identity = "hostile"
    tm.tracks = {3: tr}
    tm._tid = 4
    tm.cms.manoeuvred[3] = True
    tm._end(tr, 20.0, "lost", "missed updates")
    assert 3 in tm.coast and not tm.tracks
    tm.cms.held = set(tm.coast)
    tm.cms.evaluate(21.0, [])
    assert tm.cms.manoeuvred.get(3)                                   # (memory kept while the radar keeps it)
    j = _plot(24.0, [800.0 - 7.0, 0.05, 0.0], look_id=11)
    tm.open(j, 24.1)
    assert set(tm.tracks) == {3} and tm._tid == 4 and tm.tracks[3].cms_identity == "hostile"
    assert tm.events[-1]["event"] == "re-acquired" and tm.n_reacquired == 1 and not tm.coast
    tm._end(tm.tracks[3], 30.0, "lost", "missed updates")
    tm._prune_coast(30.0 + lt.GATE_DT_MAX_S + 0.1)
    assert not tm.coast


def test_track_held_through_8g_burn(plan_s2, tmp_path, monkeypatch):
    """T1 (M1 + M2): a target 300 km away burning 80 m/s2 across for 10 s while its track is held at L2 in Ku (8.8 s
    between updates): one track, no loss, no other opening, its number kept."""
    mission, res = plan_s2
    _force_level(monkeypatch, 2)
    p0 = 300.0 * _dir(40.0)
    v0 = -0.3 * _dir(40.0)
    acc = 0.08 * _dir(130.0, 0.0)                                     # across the line of sight
    t1, t2 = 30.0, 40.0

    def burning(t):
        tb = min(max(t - t1, 0.0), t2 - t1)
        x = p0 + v0 * t + 0.5 * acc * tb * tb + acc * tb * max(t - t2, 0.0)
        v = v0 + acc * tb
        r = float(np.linalg.norm(x))
        return x / r, r, 1e3 * float(x @ v) / r
    f, _p = _engines(res, mission, tmp_path, burning)
    rf = f.run_to(90.0, 1.0)
    ev = rf.track_events
    assert len([e for e in ev if e["event"] == "opened"]) == 1
    assert not [e for e in ev if e["event"] in ("lost", "dropped")]
    assert len(rf.tracks) == 1 and rf.tracks[0]["track"] == 0


@pytest.mark.skip(reason="TM-2 (ownship compensation, D12): not implemented yet")
def test_own_burn_keeps_fast_track():
    """T7 (TM-2): a track at L9 held through a 65 m/s2 own burn of 6 s: no loss."""


@pytest.mark.skip(reason="TM-3 (separations, parent / child, D11): not implemented yet")
def test_launch_opens_children_not_duplicates():
    """T8 (TM-3): one parent, 5 children resolved in range in one look: 6 tracks, the parent's number kept."""


def test_no_face_direction_not_updated_no_miss():
    """Observability (user, 13 December 2026): a direction no face can point at (88.7 deg off F0, el -63.7 deg, the
    Player's NE0005) has no face by the planner's rule (radar.plan.optimizer.face_of, the Ku scan limit, the eps
    window, the structure mask); a Ku track there gets no look, no miss, enters 'not observable' (an event, the
    snapshot's field) and leaves it with the same number when the direction is observable again."""
    from types import SimpleNamespace
    from radar.loop import track as lt
    from radar.rf import radar_model as rm
    el, az = math.radians(-63.7), math.radians(0.5)
    d_bad = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    f_ku = float(rm.BAND_KU.usable_lo_ghz)
    assert lt.observable_face(d_bad, "Ku", f_ku, (-90.0, 90.0))[0] == -1
    assert lt.observable_face(d_bad, "S", float(rm.BAND_S.usable_lo_ghz), (-90.0, 90.0))[0] == -1
    d_ok = _dir(10.0, 5.0)
    face, w = lt.observable_face(d_ok, "Ku", f_ku, (-90.0, 90.0))
    assert face >= 0 and w > 0.5
    assert lt.observable_face(d_ok, "Ku", f_ku, (10.0, 90.0))[0] == -1          # (below the mission's eps window)
    tm = _bare_tm()
    tm.eps_win = (-90.0, 90.0)
    tr = _trk(5, np.r_[400.0 * d_bad, 0.0, 0.0, 0.0], np.diag([1e-6, 1e-4, 1e-4, 1e-8, 1e-6, 1e-6]), 0.0, level=6)
    tr.mode = "ku"
    tm.tracks = {5: tr}
    sc = SimpleNamespace(f_ku=f_ku)
    assert tm._observable(tr, d_bad, sc, 1.0)[0] == -1 and tr.unobs and tr.misses == 0
    assert tm.events[-1]["event"] == "not observable" and tm.n_unobs == 1
    tm._observable(tr, d_bad, sc, 2.0)
    assert tm.n_unobs == 1                                             # (one entry, one event)
    assert tm._observable(tr, d_ok, sc, 3.0)[0] >= 0 and not tr.unobs
    assert tm.events[-1]["event"] == "observable" and set(tm.tracks) == {5}


def test_ship_turn_keeps_track_and_velocity(plan_s2, tmp_path):
    """D12 attitude part (user, 13 December 2026): the tracks are held in inertial axes centred on the ship (each
    measure turned with the radar's navigation at its instant, each prediction turned back to the ship's axes at the
    look's instant: radar.loop.confirm.ConfirmManager.rot). A ship turning at 10 deg/s for 3 s past a target fixed
    in inertial axes: one track, no second opening, no loss, its velocity estimate kept."""
    from radar.plan import optimizer as mo
    from radar.loop.interface import Echo, RadarInputs
    from radar.loop import fastengine as fe
    mission, res = plan_s2
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}
    faces = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]
    t1, t2, rate = 30.0, 33.0, -10.0                                   # (deg/s about the ship's z: the target stays
                                                                       # in the volume, phi 21 -> 51 deg)

    def yaw_deg(t):
        return rate * (min(max(t, t1), t2) - t1)

    def m_ship(t):                                                     # ship -> inertial
        a = math.radians(yaw_deg(t))
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])

    def nav_many(ts):
        ts = np.atleast_1d(np.asarray(ts, float))
        return np.array([m_ship(t) for t in ts]), np.zeros((len(ts), 3)), np.zeros((len(ts), 3))

    def oracle(lk):
        u_in, r, vr = _fixed(lk.t_s)
        u = m_ship(lk.t_s).T @ u_in                                     # the target seen in the ship's axes
        d = np.asarray(lk.dir_ship, float)
        if np.degrees(np.arccos(np.clip(d @ u, -1.0, 1.0))) > 3.0 * lk.hpbw_deg:
            return []
        _n, e_u, _e_v = faces[lk.face]
        a_h = e_u - (e_u @ d) * d
        a_h /= np.linalg.norm(a_h)
        a_v = np.cross(d, a_h)
        return [Echo(look_id=lk.look_id, range_km=r, range_rate_mps=vr,
                     off_u_deg=float(np.degrees(np.arctan((u @ a_h) / (u @ d)))),
                     off_v_deg=float(np.degrees(np.arctan((u @ a_v) / (u @ d)))), rcs_dbsm=15.0)]
    inputs = RadarInputs(plan=plan, nav=lambda t: {}, oracle=oracle, nav_many=nav_many)
    f = fe.FastEngine(inputs, mission, seed=4, tables_path=str(tmp_path / "t.tables.pkl"))
    f.p_fa[:] = 0.0
    rf = f.run_to(80.0, 1.0)
    ev = rf.track_events
    assert len([e for e in ev if e["event"] == "opened"]) == 1
    assert not [e for e in ev if e["event"] in ("lost", "dropped")]
    assert len(rf.tracks) == 1
    tr = rf.tracks[0]
    u_in, _r, _vr = _fixed(80.0)
    v_true_ship = m_ship(80.0).T @ (-0.3 * u_in)                        # (the snapshot: ship axes at its instant)
    assert np.linalg.norm(np.asarray(tr["v_kmps"]) - v_true_ship) <= 3.0 * tr["char"]["sigma_speed_kmps"] + 0.05


# ---------------------------------------------------------------------------------------------------------------------
# MANUAL-ID (user, 14 December 2026): the operator's classification of a track (TAC DISP right-click menu)

def _report(tid, level=4):
    from cms import cms
    ch = {"rcs_s": (-8.0, 3.5, 10), "rcs_ku": (-8.0, 3.5, 10), "speed_kmps": 7.0, "sigma_speed_kmps": 0.01,
          "manoeuvre_z": 0.0}
    return cms.TrackReport(tid, (500.0, 0.0, 0.0), (-7.0, 0.0, 0.0), 0.1, {}, level, ch, 60.0)


def test_manual_identity_overrides_cms_and_removal_restores():
    """The operator's identity overrides the CMS's own in the threat scoring (hostile scores above the CMS's
    default, friendly below), the verdict flagged manual with the CMS's own kept; removed: the CMS's identity and
    score back; a dropped track (neither reported nor held) loses it; an identity outside the menu is refused."""
    from cms import cms
    c = cms.ProvisionalCMS()
    own = c.evaluate(0.0, [_report(1)])[1]
    assert not own.manual and own.identity == cms.DEFAULT_IDENTITY
    c.set_manual(1, "hostile")
    v = c.evaluate(1.0, [_report(1)])[1]
    assert v.manual and v.identity == "hostile" and v.system_identity == cms.DEFAULT_IDENTITY
    assert v.score > own.score
    c.set_manual(1, "friendly")
    assert c.evaluate(2.0, [_report(1)])[1].score < own.score
    c.set_manual(1, None)
    back = c.evaluate(3.0, [_report(1)])[1]
    assert not back.manual and back.identity == cms.DEFAULT_IDENTITY and back.score == pytest.approx(own.score)
    c.set_manual(1, "suspect")
    c.evaluate(4.0, [_report(2)])                                    # (track 1 dropped: not reported, not held)
    assert 1 not in c.manual
    with pytest.raises(ValueError):
        c.set_manual(2, "pending")


def test_manual_identity_on_tracks_and_merge_rule():
    """TrackManager.set_manual shows the identity at once ('M' flag in the snapshot row's "manual"); a removal shows the
    CMS's own; a level answer computed before a change does not undo it; a merge: the kept track keeps its manual
    identity, else takes the merged one's (and the CMS's map follows); the merged one loses it."""
    from cms import cms
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    tm.tracks = {0: a, 1: b}
    assert not tm.set_manual(7, "hostile")
    assert tm.set_manual(1, "hostile") and b.cms_identity == "hostile" and b.manual
    tm._schedule = lambda k, kind, pl: None
    tm._set_mode = lambda tr, t0, k, out: None
    tm.due_ev = {5: [("level", {1: cms.Verdict(b.level, identity="pending")})]}   # (computed before the change)
    tm.flush(5)
    assert b.cms_identity == "hostile" and b.manual
    for t0 in (1.0, 2.0, 3.0):
        tm._merge_duplicates(t0)
    assert set(tm.tracks) == {0} and a.cms_identity == "hostile" and a.manual
    assert tm.cms.manual == {0: "hostile"}
    tm2 = _bare_tm()
    a2, b2 = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    tm2.tracks = {0: a2, 1: b2}
    tm2.set_manual(0, "friendly")
    tm2.set_manual(1, "hostile")
    for t0 in (1.0, 2.0, 3.0):
        tm2._merge_duplicates(t0)
    assert a2.cms_identity == "friendly" and tm2.cms.manual == {0: "friendly"}
    assert tm2.set_manual(0, "") and not a2.manual and a2.cms_identity == tm2.cms.system_identity(0) == "pending"


def test_operator_actions_journal_round_trip(tmp_path):
    """The operator's actions recorded with their instants: saved and loaded; a headless replay applies each at its
    instant, not before (the engine stopped there); a seek keeps those of instants up to its own; the radar journal
    (version 8, op.kind / op.value) keeps the actions applied and reads an older journal with none."""
    from types import SimpleNamespace
    from radar.loop import journal as lj
    from radar.loop import operator as lop
    log = lop.OperatorLog()
    log.record(12.5, 0, "hostile")
    log.record(30.0, 0, "")
    log.record(20.0, 1, "neutral")
    assert [e["t_s"] for e in log.entries] == [12.5, 20.0, 30.0]
    assert log.state_at(25.0) == {0: "hostile", 1: "neutral"} and log.state_at(31.0) == {1: "neutral"}
    fp = str(tmp_path / "m.operator.json")
    assert lop.path_of(str(tmp_path / "m.json")) == fp
    log.save(fp)
    back = lop.OperatorLog.load(fp)
    assert back.entries == log.entries
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    tm.tracks = {0: _trk(0, x, np.eye(6) * 1e-3, 0.0)}
    eng = SimpleNamespace(t=12.0, cm=SimpleNamespace(tm=tm))
    assert back.next_at(eng.t) == 12.5
    assert back.apply_due(eng) == [] and not tm.tracks[0].manual          # (not before its instant)
    eng.t = 12.5
    done = back.apply_due(eng)
    assert [(d["track"], d["kind"], d["value"], d["t_applied_s"]) for d in done] == [(0, "identity", "hostile", 12.5)]
    assert tm.tracks[0].manual and tm.cms.manual == {0: "hostile"}
    eng.t = 30.0
    done += back.apply_due(eng)                                       # (track 1 absent: skipped)
    assert [(d["track"], d["value"]) for d in done] == [(0, "hostile"), (0, "")] and not tm.cms.manual
    back.truncate(20.0)
    assert [e["t_s"] for e in back.entries] == [12.5, 20.0]
    jp = str(tmp_path / "m.radar.npz")
    lj.write(jp, {}, [], [], operator=done)
    got = lj.read(jp)["operator"]
    assert [(g["t_s"], g["track"], g["kind"], g["value"]) for g in got] == [(12.5, 0, "identity", "hostile"),
                                                                             (30.0, 0, "identity", "")]
    lj.write(jp, {}, [], [])
    assert lj.read(jp)["operator"] == []


# ---------------------------------------------------------------------------------------------------------------------
# MANUAL-CHAR (user, 14 December 2026): the operator's characterisation (class) of a track (TAC DISP right-click menu)

def test_manual_class_overrides_cms_and_removal_restores():
    """The classes offered are the CMS's (the target library minus cms.class_excluded, each with a class weight); the
    operator's class replaces the CMS's probabilities (that class at 1.0) in the verdict and the threat score (RV
    scores above DEBRIS), the CMS's own kept (system_probs); removed: the CMS's probabilities and score back; the
    identity untouched; a dropped track loses it; a class outside the menu (an excluded one) is refused."""
    from cms import cms
    from cms import threat as th
    names = cms.manual_classes()
    assert names and not set(names) & cms.CLASS_EXCLUDED and set(names) <= set(th.class_weights())
    assert names == tuple(c.name for c in cms.class_library())
    c = cms.ProvisionalCMS()
    own = c.evaluate(0.0, [_report(1)])[1]
    assert not own.class_manual and own.class_probs and len(own.class_probs) == len(names)
    c.set_manual_class(1, "RV")
    rv = c.evaluate(1.0, [_report(1)])[1]
    assert rv.class_manual and rv.class_probs == {"RV": 1.0} and rv.system_probs == pytest.approx(own.class_probs)
    assert not rv.manual and rv.identity == own.identity
    c.set_manual_class(1, "DEBRIS")
    deb = c.evaluate(2.0, [_report(1)])[1]
    assert deb.class_probs == {"DEBRIS": 1.0} and rv.score > deb.score
    c.set_manual_class(1, None)
    back = c.evaluate(3.0, [_report(1)])[1]
    assert not back.class_manual and back.class_probs == pytest.approx(own.class_probs)
    assert back.score == pytest.approx(own.score) and c.system_probs(1) == pytest.approx(own.class_probs)
    c.set_manual_class(1, "SHIP")
    c.evaluate(4.0, [_report(2)])                                    # (track 1 dropped: not reported, not held)
    assert 1 not in c.manual_class and c.system_probs(1) is None
    for bad in sorted(cms.CLASS_EXCLUDED) + ["NOT_A_CLASS"]:
        with pytest.raises(ValueError):
            c.set_manual_class(2, bad)


def test_manual_class_on_tracks_and_merge_rule():
    """TrackManager.set_manual_class shows the class at once (class_probs {class: 1.0}, "class_manual" in the snapshot
    row), independent of the identity; a level answer computed before a change does not undo it; a merge: the kept
    track keeps its manual class, else takes the merged one's (the CMS's map follows), the merged one loses it; a
    removal shows the CMS's own probabilities (None before any evaluation)."""
    from cms import cms
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    tm.tracks = {0: a, 1: b}
    assert not tm.set_manual_class(7, "RV")
    assert tm.set_manual_class(1, "RV") and b.cms_probs == {"RV": 1.0} and b.class_manual and not b.manual
    tm._schedule = lambda k, kind, pl: None
    tm._set_mode = lambda tr, t0, k, out: None
    tm.due_ev = {5: [("level", {1: cms.Verdict(b.level, class_probs={"GENERIC": 1.0}, identity="pending")})]}
    tm.flush(5)                                                       # (computed before the change)
    assert b.cms_probs == {"RV": 1.0} and b.class_manual
    for t0 in (1.0, 2.0, 3.0):
        tm._merge_duplicates(t0)
    assert set(tm.tracks) == {0} and a.cms_probs == {"RV": 1.0} and a.class_manual
    assert tm.cms.manual_class == {0: "RV"}
    tm2 = _bare_tm()
    a2, b2 = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    tm2.tracks = {0: a2, 1: b2}
    tm2.set_manual_class(0, "SHIP")
    tm2.set_manual_class(1, "RV")
    tm2.set_manual(0, "hostile")
    for t0 in (1.0, 2.0, 3.0):
        tm2._merge_duplicates(t0)
    assert a2.cms_probs == {"SHIP": 1.0} and tm2.cms.manual_class == {0: "SHIP"}
    assert tm2.set_manual_class(0, "") and not a2.class_manual and a2.cms_probs is None
    assert a2.manual and a2.cms_identity == "hostile"                 # (the identity untouched)


def test_operator_actions_both_kinds_round_trip(tmp_path):
    """Classifications and characterisations in one log: state per kind; saved (version 2) and loaded; a version 1
    file (identities only) still read; replayed headless each at its instant on its own setter; the radar journal
    (version 8) keeps both kinds; an unknown kind refused."""
    import json as _json
    from types import SimpleNamespace
    from radar.loop import journal as lj
    from radar.loop import operator as lop
    log = lop.OperatorLog()
    log.record(10.0, 0, "RV", "class")
    log.record(12.0, 0, "hostile")
    log.record(20.0, 0, "", "class")
    assert log.state_at(15.0, "class") == {0: "RV"} and log.state_at(15.0) == {0: "hostile"}
    assert log.state_at(25.0, "class") == {} and log.state_at(25.0, "identity") == {0: "hostile"}
    fp = str(tmp_path / "m.operator.json")
    log.save(fp)
    with open(fp, encoding="utf-8") as fh:
        assert _json.load(fh)["version"] == lop.OPERATOR_FILE_VERSION == 7
    back = lop.OperatorLog.load(fp)
    assert back.entries == log.entries
    v1 = str(tmp_path / "v1.operator.json")
    with open(v1, "w", encoding="utf-8") as fh:
        _json.dump({"version": 1, "actions": [{"t_s": 5.0, "track": 3, "identity": "suspect"}]}, fh)
    assert lop.OperatorLog.load(v1).entries == [{"t_s": 5.0, "track": 3, "kind": "identity", "value": "suspect"}]
    with pytest.raises(ValueError):
        log.record(1.0, 0, "RV", "speed")
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    tm.tracks = {0: _trk(0, x, np.eye(6) * 1e-3, 0.0)}
    eng = SimpleNamespace(t=9.0, cm=SimpleNamespace(tm=tm))
    assert back.apply_due(eng) == [] and not tm.tracks[0].class_manual       # (not before its instant)
    eng.t = 12.0
    done = back.apply_due(eng)
    assert [(d["kind"], d["value"]) for d in done] == [("class", "RV"), ("identity", "hostile")]
    assert tm.tracks[0].class_manual and tm.tracks[0].manual and tm.cms.manual_class == {0: "RV"}
    eng.t = 20.0
    done += back.apply_due(eng)
    assert not tm.tracks[0].class_manual and tm.tracks[0].manual and not tm.cms.manual_class
    jp = str(tmp_path / "m.radar.npz")
    lj.write(jp, {}, [], [], operator=done)
    got = lj.read(jp)["operator"]
    assert [(g["t_s"], g["kind"], g["value"]) for g in got] == [(10.0, "class", "RV"), (12.0, "identity", "hostile"),
                                                                (20.0, "class", "")]
    assert lj.JOURNAL_VERSION == 17                    # (RTT-5a: the live events in op.*; RTT-5a3: remove; DW-5d; data link; uplink; UL-LEVEL; DL-SIGV; ORT-H)


def test_radar_journal_version_7_still_read(tmp_path):
    """A version 7 radar journal (op.identity, identities only) is still read: its actions as kind "identity"."""
    from radar.loop import journal as lj
    jp = str(tmp_path / "m.radar.npz")
    lj.write(jp, {}, [], [], operator=[{"t_s": 4.0, "track": 2, "kind": "identity", "value": "neutral"}])
    with np.load(jp, allow_pickle=False) as z:
        d = {k: z[k] for k in z.files if k not in ("op.kind", "op.value")}
    d["journal_version"] = np.array(7)
    d["op.identity"] = np.array(["neutral"], "U16")
    with open(jp, "wb") as fh:
        np.savez(fh, **d)
    assert lj.read(jp)["operator"] == [{"t_s": 4.0, "track": 2, "kind": "identity", "value": "neutral"}]


def test_ort_given_by_the_launch_correlation():
    """ORT (user, 16 December 2026, O1-O9, option A): a track the CMS sees first, born at most cms.ort_window_s after an
    ownship launch, closer than ort_range_km, opening, on the block's side, is an own RV track, at most n per launch
    (birth order); its verdict fixed: ort_level (a Ku level below the top), no score, friendly, class ort_class, never
    dropped; the operator's classification and characterisation refused; merged with another track it ends (O7)."""
    from cms import cms, threat as th
    assert 3 < cms.ORT_LEVEL < th.n_levels() - 1
    c = cms.ProvisionalCMS()
    ch = {"rcs_s": (-8.0, 3.5, 10), "rcs_ku": (-8.0, 3.5, 10), "speed_kmps": 1.0, "sigma_speed_kmps": 0.01,
          "manoeuvre_z": 0.0}
    out_v = (1.0, 1.0, 0.0)

    def rp(tid, r, v=out_v, age=5.0):
        return cms.TrackReport(tid, r, v, 0.1, {}, 4, ch, age)
    launches = [{"t_s": 10.0, "n": 2, "block": "+Y"}]
    reps = [rp(0, (50.0, 30.0, 0.0)),                       # born 15 s: ORT
            rp(1, (50.0, -30.0, 0.0)),                      # the other side of the block: not
            rp(2, (400.0, 10.0, 0.0)),                      # too far
            rp(3, (60.0, 40.0, 0.0), v=(-1.0, -1.0, 0.0)),  # closing
            rp(4, (40.0, 20.0, 0.0), age=8.0),              # born 12 s: ORT, the first in birth order
            rp(5, (45.0, 25.0, 0.0), age=1.0)]              # born 19 s: no room left (n = 2)
    v = c.evaluate(20.0, reps, launches)
    assert set(c.ort) == {0, 4}
    for tid in (0, 4):
        assert v[tid].ort and v[tid].level == cms.ORT_LEVEL and math.isnan(v[tid].score) and not v[tid].drop
        assert v[tid].identity == "friendly" and v[tid].class_probs == {cms.ORT_CLASS: 1.0}
    assert not v[1].ort and v[1].identity == "pending"
    c.set_manual(0, "hostile")
    c.set_manual_class(0, "DEBRIS")
    assert 0 not in c.manual and 0 not in c.manual_class
    v = c.evaluate(25.0, reps + [rp(6, (30.0, 10.0, 0.0), age=1.0)], launches)   # (born 24 s: no room left)
    assert set(c.ort) == {0, 4} and v[0].level == cms.ORT_LEVEL
    assert v[0].ort_info == "provisional (launch t = 10.0 s)"
    auto = cms.ProvisionalCMS()                             # (block auto: the side not checked)
    auto.evaluate(20.0, [rp(1, (50.0, -30.0, 0.0))], [{"t_s": 10.0, "n": 1, "block": "auto"}])
    assert set(auto.ort) == {1}
    c.merged(4, 1)                                          # (O7: an ORT merged with another track ends)
    c.merged(0, 5)
    assert not c.ort and c.ort_taken[(10.0, 0)] == 0        # (ORT-H P3: the launch's places given back)


def test_ort_hybrid_provisional_confirmed_withdrawn():
    """ORT-H (user, 16 December 2026, P1-P5, A1-A3): the launch window gives a provisional ORT at first sight; the
    tracker's association with an own RV's link object confirms it (its launch's place given back) or makes one of a
    track never given (A1, a re-born track); a provisional ORT associated with another link object is withdrawn (A2);
    a confirmed one whose link stops sending stays one, one that no longer matches is provisional again (A3); a
    provisional one never confirmed after an own RV's motor burn then cms.ort_confirm_cycles CMS cycles is withdrawn
    (P5 option b), the reason kept."""
    from cms import cms
    c = cms.ProvisionalCMS()
    ch = {"rcs_s": (-8.0, 3.5, 10), "rcs_ku": (-8.0, 3.5, 10), "speed_kmps": 1.0, "sigma_speed_kmps": 0.01,
          "manoeuvre_z": 0.0}

    def rp(tid, r, age):
        return cms.TrackReport(tid, r, (1.0, 1.0, 0.0), 0.1, {}, 4, ch, age)
    la = [{"t_s": 10.0, "n": 1, "block": "auto"}]
    a, b, far = rp(0, (50.0, 30.0, 0.0), 5.0), rp(1, (60.0, 30.0, 0.0), 1.0), rp(7, (500.0, 0.0, 0.0), 1.0)
    c.evaluate(20.0, [a], la)
    assert c.ort_state(0) == "provisional" and c.ort_taken[(10.0, 0)] == 1
    c.link_own = {0: (5, True, True)}
    v = c.evaluate(21.0, [a, b, far], la)                   # (A1: confirmed, its place given back: b takes it)
    assert v[0].ort_info == "confirmed (LNK 05)" and c.ort_state(1) == "provisional" and not c.is_ort(7)
    assert c.ort_taken[(10.0, 0)] == 1
    c.link_own = {0: (5, True, True), 7: (6, True, True), 1: (2, False, True)}
    v = c.evaluate(22.0, [a, b, far], la)                   # (A1: a track out of the window; A2: a friend's link)
    assert c.ort_state(7) == "confirmed" and v[7].ort and not c.is_ort(1) and not v[1].ort
    assert "not an own RV" in c.ort_ended[1] and c.ort_taken[(10.0, 0)] == 0
    c.link_own = {7: (6, True, False)}                      # (A3: 7's link gone, 0 no longer matches)
    v = c.evaluate(23.0, [a, b, far], la)
    assert c.ort_state(7) == "confirmed" and v[0].ort_info == "provisional (LNK 05 no longer matches)"
    lim = cms.ORT_CONFIRM_S                                 # (P5 option b: an own RV's burn, then the cycles)
    assert lim == cms.ORT_BURN_S + cms.ORT_CONFIRM_CYCLES * cms.CMS_PERIOD_S and cms.ORT_BURN_S > 10.0
    c.evaluate(23.0 + lim - 0.5, [a, b, far], la)
    assert c.ort_state(0) == "provisional"
    v = c.evaluate(23.0 + lim, [a, b, far], la)             # (P5: never confirmed again)
    assert not c.is_ort(0) and not v[0].ort and "never associated" in c.ort_ended[0] and c.ort_state(7) == "confirmed"


def test_ort_in_ku_operator_refused_and_merge_ends_it():
    """ORT on the tracks: the CMS's verdict makes the track an own RV track ('own RV track' event): always in Ku, the
    operator's AT choice cleared and his classification, characterisation and AT refused; merged with a track that is
    not an ORT, the kept one is no longer one (O7) and takes no identity from it."""
    from cms import cms
    from radar.loop import track as lt
    tm = _bare_tm()
    x = np.array([100.0, 20.0, 0.0, 1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.3, 0.2, 0.0, 0.001, 0.0, 0.0]), p, 0.0)
    tm.tracks = {0: a, 1: b}
    a.at_op = "prohibit"
    tm.cms.ort[0] = (0.0, 0)
    tm._schedule = lambda k, kind, pl: None
    tm._set_mode = lambda tr, t0, k, out: None
    fixed = {cms.ORT_CLASS: 1.0}
    tm.due_ev = {5: [("level", {0: cms.Verdict(cms.ORT_LEVEL, "", math.nan, fixed, "friendly", False, "friendly",
                                               False, fixed, True)})]}
    tm.flush(5)
    assert a.ort and a.level == cms.ORT_LEVEL and a.cms_identity == "friendly" and a.at_op == ""
    assert any(e["event"] == "own RV track" for e in tm.events)
    tm.due_ev = {6: [("level", {0: cms.Verdict(cms.ORT_LEVEL, "", math.nan, fixed, "friendly", False, "friendly",
                                               False, fixed, True, ort_info="confirmed (LNK 03)")})]}
    tm.flush(6)                                             # (ORT-H D2: the state's change an event)
    assert [e["why"] for e in tm.events if e["event"] == "ORT confirmed"] == ["confirmed (LNK 03)"]
    assert a.ort_info == "confirmed (LNK 03)"
    assert lt.TrackManager._mode_for(tm, a, 0.05) == "ku"
    assert not tm.set_manual(0, "hostile") and not tm.set_manual_class(0, "DEBRIS")
    assert not tm.set_active_tracking(0, "prohibit", 0.05)
    for t0 in (1.0, 2.0, 3.0):
        tm._merge_duplicates(t0)
    assert set(tm.tracks) == {0} and not a.ort and not tm.cms.is_ort(0)
    assert any(e["event"] == "own RV track ended" for e in tm.events)


def test_datalink_sends_identity_class_and_ort_end_changes():
    """Data link I1-I5 (user, 16 December 2026): a CMS verdict that changes the identity or the most probable class
    sends the track's state at its cycle, one that changes neither sends nothing (probabilities moved, same first
    class); an operator's identity or class sends it at the action's instant (not when unchanged, not without an
    instant); an ORT's start sends a "drop", its end the state at once."""
    from cms import cms
    tm = _bare_tm()
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.0, 500.0, 0.0, 0.0, 0.0, 0.0]), p, 0.0)
    tm.tracks = {0: a, 1: b}
    tm._schedule = lambda k, kind, pl: None
    tm._set_mode = lambda tr, t0, k, out: None

    def verdict(k, tid, **kw):
        tm.due_ev = {k: [("level", {tid: cms.Verdict(tm.tracks[tid].level, **kw)})]}
        tm.flush(k)
        return tm.drain_link()

    got = verdict(5, 0, identity="unknown", class_probs={"SHIP": 0.6, "RV": 0.4})            # (I1: both changed)
    assert [(m["kind"], m["track"], m["t_s"], m["identity"], m["cls"]) for m in got] == \
        [("state", 0, 0.05, "unknown", "SHIP")] and got[0]["t_est_s"] == 0.05
    assert verdict(6, 0, identity="unknown", class_probs={"SHIP": 0.55, "RV": 0.45}) == []   # (same first class)
    got = verdict(7, 0, identity="unknown", class_probs={"RV": 0.7, "SHIP": 0.3})
    assert [(m["t_s"], m["cls"]) for m in got] == [(0.07, "RV")]
    assert tm.set_manual(0, "hostile", 0.2) and [(m["t_s"], m["identity"]) for m in tm.drain_link()] == [(0.2, "hostile")]
    assert tm.set_manual(0, "hostile", 0.25) and tm.drain_link() == []                         # (unchanged)
    assert tm.set_manual_class(0, "DEBRIS", 0.3) and [(m["t_s"], m["cls"]) for m in tm.drain_link()] == [(0.3, "DEBRIS")]
    assert tm.set_manual_class(0, "", None) and tm.drain_link() == []                         # (no instant: none)
    fixed = {cms.ORT_CLASS: 1.0}
    tm.cms.ort[1] = (0.0, 0)
    got = verdict(40, 1, identity="friendly", class_probs=fixed, system_identity="friendly", system_probs=fixed,
                  ort=True)
    assert [(m["kind"], m["track"]) for m in got] == [("drop", 1)] and b.ort
    del tm.cms.ort[1]
    got = verdict(50, 1, identity="friendly", class_probs=fixed)                              # (I3: the same view)
    assert [(m["kind"], m["track"], m["t_s"], m["identity"]) for m in got] == [("state", 1, 0.5, "friendly")]
    assert not b.ort


def test_ort_own_launches_from_the_scenario_run():
    """ORT: the radar's inputs give the CMS the ownship's launches made up to t (the fire control's log: instant,
    number, block), the cancelled ones left out (sim/radar_run.own_launches)."""
    from sim.radar_run import own_launches
    sc = {"ship": {"launches": [{"t_s": 30.0, "n": 1, "target": "X"},
                                {"t_s": 10.0, "n": 2, "target": "X", "block": "+Y"},
                                {"t_s": 20.0, "n": 1, "target": "X", "cancelled": True}]}}
    assert own_launches(sc, 25.0) == [{"t_s": 10.0, "n": 2, "block": "+Y"}]
    assert own_launches(sc, 30.0)[-1] == {"t_s": 30.0, "n": 1, "block": "auto"}
    assert own_launches({"ship": {}}, 100.0) == []


def test_datalink_messages_played_equal_headless(plan_s2, tmp_path):
    """Data link (user, 16 December 2026, D1-D10): the tracker publishes a track's state at its opening and at each
    update, at the decision instant; the same messages played (0.05 s steps) and headless (1 s), in both engines; a
    vanished target's track ends with a "drop"; the picture received after the latency; the journal (version 12)
    reads them back; the receivers are the friendly objects and the ownship's RVs."""
    from radar.loop import datalink as dl
    from radar.loop import engine as le
    from radar.loop import journal as lj
    from sim import datalink as sdl
    mission, res = plan_s2
    f, p = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    played = []
    while f.t < 80.0 - 1e-9:
        played += f.advance(le.PLAY_STEP_S).datalink
    f2, _p = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    head = f2.run_to(80.0, 1.0).datalink
    assert played == head == p.run_to(80.0, 1.0).datalink
    states = [m for m in head if m["kind"] == "state"]
    drops = [m for m in head if m["kind"] == "drop"]
    assert len(states) >= 8 and {m["track"] for m in states} == {states[0]["track"]}
    assert all(m["frame"] == "ship" and m["t_est_s"] == m["t_s"] for m in states)   # (no orbit in the nav;
    #                                                       the state extrapolated to the sent instant)
    assert len(drops) == 1 and drops[0]["t_s"] > 30.0 and head[-1] is drops[0] and drops[0]["merged_into"] == -1
    u, r, _vr = _fixed(states[-1]["t_est_s"])
    assert np.linalg.norm(np.asarray(states[-1]["r_km"]) - r * u) < 5.0
    pic = dl.LinkPicture(latency_s=2.0)
    pic.push(head)
    t1 = states[0]["t_s"]
    assert pic.at(t1 + 1.0) == {} and set(pic.at(t1 + 2.0)) == {states[0]["track"]}
    assert pic.summary(drops[0]["t_s"] + 2.0)[0] == 0
    jp = str(tmp_path / "dl.radar.npz")
    lj.write(jp, {}, [], [], datalink=head)
    back = lj.read(jp)["datalink"]
    assert [(m["t_s"], m["track"], m["kind"]) for m in back] == [(m["t_s"], m["track"], m["kind"]) for m in head]
    assert back[0]["r_km"] == states[0]["r_km"] and back[0]["identity"] == states[0]["identity"]
    assert back[-1]["kind"] == "drop" and back[-1]["merged_into"] == -1
    sc = {"objects": [{"id": "A", "identity": "friendly"}, {"id": "B", "identity": "hostile"},
                      {"id": "S", "class": "SHIP", "identity": "friendly", "launches": [{"n": 1, "t_s": 5.0}]}],
          "groups": [{"id": "G", "identity": "friendly", "n": 2}],
          "ship": {"launches": [{"n": 2, "t_s": 3.0}]}}
    assert sdl.receivers(sc) == ["A", "S", "G#0", "G#1", "ship/RV#0", "ship/RV#1"]
    assert not sdl.receives(sc, "S/RV#0") and not sdl.receives(sc, "ship") and not sdl.receives(sc, "B")


def test_rv_feed_messages_played_equal_headless(plan_s2, tmp_path):
    """RV-0.1/RV-3 (user, 17 December 2026): the tracker publishes an engaged track's state (the D4 extrapolation,
    _state_msg shared with the data link's) at each 1 s CMS cycle, the same messages played (0.05 s steps) and
    headless (1 s) in both engines; nothing while no track is engaged; the track's loss a "drop" (RV-4); the
    journal (version 19) reads them back."""
    from radar.loop import engine as le
    from radar.loop import journal as lj
    mission, res = plan_s2
    f, p = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    while f.t < 10.0 - 1e-9:                     # (the track opens; then the engaged set is pushed, as the sim does)
        f.advance(le.PLAY_STEP_S)
    tid = next(iter(f.cm.tm.tracks))
    f2, p2 = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    f2.run_to(10.0, 1.0)
    p2.run_to(10.0, 1.0)
    for eng in (f, f2, p2):
        eng.cm.tm.set_rv_engaged({tid})
    played = []
    while f.t < 80.0 - 1e-9:
        played += f.advance(le.PLAY_STEP_S).rv_link
    assert f2.run_to(80.0, 1.0).rv_link == played == p2.run_to(80.0, 1.0).rv_link
    states = [m for m in played if m["kind"] == "state"]
    drops = [m for m in played if m["kind"] == "drop"]
    assert states and all(m["track"] == tid for m in played)
    assert len(drops) == 1 and drops[0]["track"] == tid and drops[0]["merged_into"] == -1   # (RV-4: lost, no echo)
    ts = [m["t_s"] for m in played]
    assert ts == sorted(ts) and all(abs(m["t_s"] - round(m["t_s"])) < 1e-9 for m in states)
    assert all(abs(m["t_est_s"] - m["t_s"]) < 1e-9 for m in states)
    u, r, _vr = _fixed(states[-1]["t_est_s"])
    assert np.linalg.norm(np.asarray(states[-1]["r_km"]) - r * u) < 5.0
    f3, _q = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    assert f3.run_to(20.0, 1.0).rv_link == []            # (nothing while no track is engaged)
    jp = str(tmp_path / "rv.radar.npz")
    lj.write(jp, {}, [], [], rv_link=played)
    back = lj.read(jp)["rv_link"]
    assert back[:len(states)] == states and len(back) == len(played)
    assert back[-1]["kind"] == "drop" and back[-1]["merged_into"] == -1 and back[-1]["t_s"] == drops[0]["t_s"]


def test_rv_feed_history_covers_the_truth_lead(plan_s2, tmp_path):
    """RV-3: an unengaged track keeps a ring buffer of its recent states (RV_HIST_LEN); priming RvSource with it
    before a live launch lets the truth guide the RV from its launch while the readers' truth view is still stale
    (TruthStream.inject recomputes the 10 s look-ahead before the caller refreshes the view)."""
    from sim.rv_link import RvSource, LEAD_S
    from radar.loop.track import RV_HIST_LEN
    from truth import live_events as lev
    from truth import scenario as scn
    from truth.stream import TruthStream
    mission, res = plan_s2
    f, _p = _engines(res, mission, tmp_path, _fixed)
    f.run_to(20.0, 1.0)
    tm = f.cm.tm
    tid = next(iter(tm.tracks))
    hist = tm.rv_history(tid)
    assert len(hist) == RV_HIST_LEN and all(m["track"] == tid for m in hist)
    assert [m["t_s"] for m in hist] == [20.0 - RV_HIST_LEN + 1 + k for k in range(RV_HIST_LEN)]

    sc = scn.normalise({
        "meta": {"name": "rv-prime", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 120.0},
        "central_body": "sun",
        "ship": {"orbit": {"type": "elements", "a_km": 1.496e8, "e": 0.0, "i_deg": 0.0, "raan_deg": 0.0,
                           "argp_deg": 0.0, "nu_deg": 0.0}},
        "objects": [{"id": "K1", "class": "SHIP", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0,
                                                            "eps_deg": 90.0, "v_close_mps": 2000.0}}]})
    stream = TruthStream(sc)
    stream.advance_to(35.0)                                    # the truth's 10 s look-ahead at radar t = 25 s
    view = {"tr": stream.truth()}                              # the readers' view (no RV yet)
    rv_src = RvSource(lambda: stream.sc)
    stream.set_target_supply(rv_src.supply, rv_src.lost)
    rv_src.push(hist)                                          # RadarPlayer.prime_rv_feed at the live launch
    t_eff = 26.0
    stream.inject(lev.event(1, "launch", 25.0, t_eff,
                            {"n": 1, "target": {"source": "track", "id": tid}, "block": "-Y"}))
    k0 = int(stream.sim.rv_rows[0])
    assert stream.sim.spawned[k0] and float(stream.sim.rv_w[k0, 0]) != 0.0   # slewing during the rebuild
    view["tr"] = stream.truth()                                # world._view() after inject
    assert rv_src.supply("ship/RV#0", t_eff + LEAD_S) is not None


def test_rv_picture_freshness_and_extrapolation():
    """RV-3 / RV-0.2: RvPicture gives the truth the latest feed message sent by t - sim.stream.lead_s (the truth's
    lead over the radar), extrapolated to the consumption instant t at constant velocity (the tracker's state
    prediction model, radar/loop/track.py _predict); nothing before the first message; reset empties it."""
    from infra.params import P
    from sim.rv_link import RvPicture
    lead = float(P.get("sim.stream.lead_s"))
    pic = RvPicture()
    assert pic.state(7, 100.0) is None
    pic.push([{"t_s": 10.0, "track": 7, "kind": "state", "t_est_s": 10.0,
               "r_km": [1000.0, 0.0, 0.0], "v_kms": [-1.0, 0.5, 0.0]}])
    assert pic.state(7, 10.0 + lead - 0.5) is None                 # (not yet sent at t - lead)
    r, v = pic.state(7, 10.0 + lead)                               # (carried the lead to the consumption instant)
    assert np.allclose(r, [1000.0 - lead, 0.5 * lead, 0.0], atol=1e-12) and np.allclose(v, [-1.0, 0.5, 0.0])
    r, _v = pic.state(7, 10.0 + lead + 5.0)                        # (15 s past t_est_s, at constant velocity)
    assert np.allclose(r, [1000.0 - lead - 5.0, 0.5 * (lead + 5.0), 0.0], atol=1e-9)
    pic.push([{"t_s": 20.0, "track": 7, "kind": "state", "t_est_s": 20.0,
               "r_km": [990.0, 5.0, 0.0], "v_kms": [-1.0, 0.5, 0.0]}])
    r, _v = pic.state(7, 20.0 + lead)
    assert np.allclose(r, [990.0 - lead, 5.0 + 0.5 * lead, 0.0], atol=1e-12)
    r, _v = pic.state(7, 20.0 + lead - 0.5)                        # the newer message is not usable yet: use t = 10 s
    assert np.allclose(r, [1000.0 - (10.0 + lead - 0.5), 0.5 * (10.0 + lead - 0.5), 0.0], atol=1e-12)
    pic.reset()
    assert pic.state(7, 100.0) is None


def test_rv_engaged_own_rvs_in_flight():
    """RV-3: the engaged tracks come from the ownship's own launch log only: its track-sourced launches made up to
    t; a truth target needs no feed, a cancelled launch and an enemy ship's launch none, and no truth record is read."""
    from sim.rv_link import RvSource
    sc = {"ship": {"launches": [
        {"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}},
        {"t_s": 10.0, "n": 1, "target": "K1"},
        {"t_s": 15.0, "n": 1, "target": {"source": "track", "id": 8}, "cancelled": True}]},
        "objects": [{"id": "S1", "launches": [{"t_s": 1.0, "n": 1, "target": {"source": "track", "id": 9}}]}]}
    src = RvSource(lambda: sc)
    assert src.engaged(4.0) == set()
    assert src.engaged(5.0) == {7} and src.engaged(30.0) == {7}


def test_rv_picture_merge_alias_lost_and_reacquisition():
    """RV-4: a "drop" with merged_into redirects the track to the kept number (M4, the alias chains followed); a
    "drop" with merged_into -1 arms the self-destruction: the last state goes on being extrapolated (RV-0.3) and
    lost_deadline is the drop + the lead + rv.lost_selfdestruct_s (the truth's clock); a "state" newer than the
    drop (D10: a reacquisition takes the number back) cancels it; reset empties all of it."""
    from infra.params import P
    from sim import rv_link as rvl
    lead = float(P.get("sim.stream.lead_s"))
    pic = rvl.RvPicture()
    pic.push([{"t_s": 10.0, "track": 7, "kind": "state", "t_est_s": 10.0, "r_km": [100.0, 0.0, 0.0],
               "v_kms": [-1.0, 0.0, 0.0]},
              {"t_s": 12.0, "track": 3, "kind": "state", "t_est_s": 12.0, "r_km": [50.0, 0.0, 0.0],
               "v_kms": [0.0, 1.0, 0.0]}])
    pic.push([{"t_s": 20.0, "track": 7, "kind": "drop", "merged_into": 3}])
    r, v = pic.state(7, 12.0 + lead + 2.0)                         # a merge: answered by the kept track's state
    assert np.allclose(r, [50.0, lead + 2.0, 0.0]) and np.allclose(v, [0.0, 1.0, 0.0])
    assert pic.lost_deadline(7) is None                            # a merge is not a loss
    pic.push([{"t_s": 25.0, "track": 3, "kind": "drop", "merged_into": 9},
              {"t_s": 26.0, "track": 9, "kind": "state", "t_est_s": 26.0, "r_km": [20.0, 0.0, 0.0],
               "v_kms": [0.0, 0.0, 1.0]}])
    r, _v = pic.state(7, 26.0 + lead)                              # the chain followed (7 -> 3 -> 9)
    assert np.allclose(r, [20.0, 0.0, lead])
    pic.push([{"t_s": 40.0, "track": 9, "kind": "drop", "merged_into": -1}])
    assert pic.lost_deadline(7) == 40.0 + lead + rvl.LOST_SELFDESTRUCT_S    # the loss reaches through the chain
    r, _v = pic.state(7, 40.0 + lead + 10.0)                       # the window: the last state extrapolated on
    assert r is not None and np.allclose(r, [20.0, 0.0, lead + 24.0])
    pic.push([{"t_s": 50.0, "track": 9, "kind": "state", "t_est_s": 50.0, "r_km": [10.0, 0.0, 0.0],
               "v_kms": [0.0, 0.0, 1.0]}])
    assert pic.lost_deadline(7) is None                            # (D10: the number taken back)
    r, _v = pic.state(7, 50.0 + lead)
    assert np.allclose(r, [10.0, 0.0, lead])
    pic.reset()
    assert pic.lost_deadline(7) is None and pic.state(7, 100.0) is None


def test_rv_source_merge_selfdestruct_and_engaged():
    """RV-4: RvSource.engaged resolves a merged target to the kept track's number from the own launch log only;
    RvSource.lost answers the RV's self-destruct instant (None while the target is live, merged, or re-acquired)."""
    from sim import rv_link as rvl
    src = rvl.RvSource(lambda: {"ship": {"launches": [
        {"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}},
        {"t_s": 10.0, "n": 1, "target": "K1"}]}})
    src.push([{"t_s": 10.0, "track": 7, "kind": "state", "t_est_s": 10.0, "r_km": [1e3, 0.0, 0.0],
               "v_kms": [-1.0, 0.0, 0.0]}])
    assert src.engaged(30.0) == {7} and src.lost("ship/RV#0") is None
    src.push([{"t_s": 20.0, "track": 7, "kind": "drop", "merged_into": 3}])
    assert src.engaged(30.0) == {3}                                # the kept number fed
    assert src.lost("ship/RV#0") is None                           # a merge is not a loss
    src.push([{"t_s": 30.0, "track": 3, "kind": "drop", "merged_into": -1}])
    assert src.lost("ship/RV#0") == 30.0 + rvl.LEAD_S + rvl.LOST_SELFDESTRUCT_S
    assert src.engaged(120.0) == {3}


def test_rv_feed_drop_on_track_end(plan_s2, tmp_path):
    """RV-4: an engaged track's end is published once on the radar -> RV feed as a "drop" (merged_into the kept
    track at a merge, else -1), whatever DATALINK UP (the feed is the ship's own); the journal (version 19) reads
    the drops back."""
    from radar.loop import engine as le
    from radar.loop import journal as lj
    mission, res = plan_s2
    f, p = _engines(res, mission, tmp_path, _fixed, until_s=30.0)
    while f.t < 10.0 - 1e-9:
        f.advance(le.PLAY_STEP_S)
    p.run_to(10.0, 1.0)
    for tm, kept in ((f.cm.tm, 9), (p.cm.tm, -1)):
        tid = next(iter(tm.tracks))
        tm.set_rv_engaged({tid})
        tm.link_up = False                                         # (the datalink's drop stays off with it)
        tr = tm.tracks[tid]
        if kept >= 0:
            tm._end(tr, 40.0, "dropped", "merged into T9", merged_into=kept)
        else:
            tm._end(tr, 40.0, "lost", "no associated detection")
        assert [m for m in tm.drain_rv() if m["kind"] == "drop"] == \
               [{"t_s": 40.0, "track": tid, "kind": "drop", "merged_into": kept}]
        assert not [m for m in tm.link if m["kind"] == "drop"]     # (DATALINK UP off: the datalink's none)
    msgs = [{"t_s": 11.0, "track": 0, "kind": "state", "t_est_s": 11.0, "frame": "ship",
             "r_km": [1.0, 2.0, 3.0], "v_kms": [0.1, 0.2, 0.3], "sigma_r_km": 0.1, "sigma_deg": 0.2,
             "sigma_v_kms": 0.3, "identity": "pending", "cls": ""},
            {"t_s": 40.0, "track": 0, "kind": "drop", "merged_into": 9}]
    jp = str(tmp_path / "rv19.radar.npz")
    lj.write(jp, {}, [], [], rv_link=msgs)
    back = lj.read(jp)["rv_link"]
    assert back[0] == msgs[0] and len(back) == 2
    assert back[1]["kind"] == "drop" and back[1]["merged_into"] == 9 and back[1]["t_s"] == 40.0
    assert math.isnan(back[1]["t_est_s"]) and back[1]["frame"] == ""
    assert all(math.isnan(a) for a in back[1]["r_km"])


def test_uplink_friendly_positions_reach_the_ship():
    """Uplink (user, 16 December 2026, U1-U9): each friendly object sends its own position to the ship at every
    multiple of datalink.uplink_period_s (a link number, never a truth id; the ship and a hostile never send); the
    noise is seeded by the instant and the sender, so the messages do not depend on how the play is cut; a sender
    that stops existing ends with a "drop"; the picture received after the latency; the journal (version 14) reads
    them back."""
    from types import SimpleNamespace
    from radar.loop import datalink as dl
    from radar.loop import journal as lj
    from sim import datalink as sdl
    sc = {"meta": {"seed": 7}, "objects": [{"id": "A", "identity": "friendly"}, {"id": "B", "identity": "hostile"},
                                          {"id": "C", "identity": "friendly"}],
          "ship": {"launches": [{"n": 1, "t_s": 3.0}]}}
    assert sdl.senders(sc) == ["A", "C", "ship/RV#0"] and sdl.receivers(sc)[-1] == "ship/RV#0"   # (ORT-H E1)
    ts = np.arange(0.0, 21.0)
    r = np.zeros((len(ts), 5, 3))
    v = np.zeros_like(r)
    for row, x0 in ((0, 0.0), (1, 100.0), (2, 200.0), (3, 300.0), (4, 10.0)):      # rows: ship, A, B, C, own RV
        r[:, row, 0] = x0 + 2.0 * ts
        v[:, row, 0] = 2.0
    r[ts < 3.0, 4] = np.nan                                              # (the own RV fired at 3 s)
    truth = SimpleNamespace(ids=["ship", "A", "B", "C", "ship/RV#0"], t_s=ts, r_km=r, v_kms=v, complete=True,
                            readable=lambda t, step=False: t, t_appear_s=np.array([0.0, 0.0, 0.0, 0.0, 3.0]),
                            t_impact_s=np.array([np.inf, 8.0, np.inf, np.inf, np.inf]))   # A ends at t = 8 s
    src = sdl.UplinkSource(lambda: (sc, truth))
    whole = src.messages_to(20.0)
    cut = sdl.UplinkSource(lambda: (sc, truth))
    cut.reset(-1e-6)
    pieces = []
    for t in (0.3, 4.6, 4.7, 11.0, 20.0):
        pieces += cut.messages_to(t)
    assert pieces == whole                                              # (the same whatever the cut)
    states = [m for m in whole if m["kind"] == "state"]
    drops = [m for m in whole if m["kind"] == "drop"]
    assert {m["sender"] for m in whole} == {1, 2, 3} and all(m["identity"] == "friendly" for m in states)
    own = [m for m in states if m["sender"] == 3]                        # (ORT-H E1, E2: the own RV, from its launch)
    assert own[0]["t_s"] == 3.0 and all(m["own"] is True and m["level"] == sdl.OWN_RV_LEVEL for m in own)
    assert all(m["level"] == sdl.UL_LEVEL and "own" not in m for m in states if m["sender"] != 3)   # (UL-LEVEL N1)
    assert [m["t_s"] for m in states if m["sender"] == 2] == [float(k) for k in range(21)]    # (from t = 0, 1 s apart)
    assert len(drops) == 1 and drops[0]["sender"] == 1 and drops[0]["t_s"] == 8.0
    assert all(m["t_s"] < drops[0]["t_s"] for m in states if m["sender"] == 1)
    last = [m for m in states if m["sender"] == 2][-1]
    err = np.asarray(last["r_km"]) - np.array([300.0 + 2.0 * last["t_s"], 0.0, 0.0])
    assert 0.0 < np.linalg.norm(err) < 10.0 * sdl.UL_SIGMA_R_KM and last["frame"] == "inertial"
    pic = dl.UplinkPicture(latency_s=2.0)
    pic.push(whole)
    assert pic.at(1.0) == {} and set(pic.at(2.0)) == {1, 2} and pic.summary(2.0) == (2, 0.0)
    assert set(pic.at(20.0 + 2.0)) == {2, 3}                            # (A dropped)
    jp = "uplink.radar.npz"
    import os
    import tempfile
    jp = os.path.join(tempfile.mkdtemp(), jp)
    lj.write(jp, {}, [], [], uplink=whole)
    back = lj.read(jp)["uplink"]
    assert back == whole
    assert lj.read(jp)["datalink"] == []


def _ul_msg(n, x, t, dr=(0.0, 0.0, 0.0), identity="friendly"):
    return {"t_s": float(t), "sender": n, "kind": "state", "frame": "inertial",
            "r_km": [float(a) for a in np.asarray(x[0:3], float) + dr], "v_kms": [float(a) for a in x[3:6]],
            "sigma_r_km": 0.01, "sigma_v_kms": 1e-4, "identity": identity}


def _corr_tm():
    tm = _bare_tm()
    tm._ship_state = lambda t: (np.zeros(3), np.zeros(3))          # (the navigation: the ship at the origin)
    x = np.array([1000.0, 0.0, 0.0, -1.0, 0.5, 0.0])
    p = np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4])
    a, b = _trk(0, x, p, 0.0), _trk(1, x + np.array([0.0, 500.0, 0.0, 0.0, 0.0, 0.0]), p, 0.0)
    tm.tracks = {0: a, 1: b}
    return tm, x


def test_uplink_objects_are_associated_with_their_radar_track():
    """UL-CORR (user, 16 December 2026, C1-C6): a link object whose state matches a live track (chi-square, 6 dof) for 3
    consecutive CMS cycles is associated with it (an event "linked", the track's identity the link's through the CMS's
    own identity), one-to-one on the best chi-square; the operator's identity still overrides; a pair far apart is
    never associated; 5 failed cycles break it, the link's drop too; a merged track hands its link to the kept one."""
    from cms import cms
    tm, x = _corr_tm()
    tm.push_uplink([_ul_msg(1, x, 0.0, dr=(0.3, 0.2, 0.0)), _ul_msg(2, x + np.array([0, 2000.0, 0, 0, 0, 0]), 0.0)])
    for t0 in (1.0, 2.0):
        tm._correlate(t0, {})
        assert tm.corr == {}                                       # (C2: not yet)
    n_, m_, thr_, _dp, _dv, st_, cy_ = tm.corr_test[0][:7]            # (the diagnosis of the Info: best link, chi-square, streak)
    assert (n_, st_, cy_) == (1, 2, 3) and m_ < thr_ and tm.corr_why == "" and tm.corr_test[1][1] is None
    tm._correlate(3.0, {})
    assert tm.corr == {0: 1}                                       # (link 2 matches no track)
    ev = [e for e in tm.events if e["event"] == "linked"]
    assert len(ev) == 1 and ev[0]["track"] == 0 and ev[0]["why"] == "LNK 01"
    assert tm.cms.linked == {0: "friendly"}
    # the friend knows better: the state kept (sent, shown) is the link's, with its sigmas, not the radar's estimate
    want = x[0:3] + np.array([0.3, 0.2, 0.0]) + 3.0 * x[3:6]
    xv, pv = tm._view(tm.tracks[0], 3.0)
    assert np.allclose(xv[0:3], want, atol=1e-9) and np.allclose(xv[3:6], x[3:6]) and pv[0, 0] < 1e-3
    xr, pr = tm._predict(tm.tracks[0], 3.0)                        # (the radar's own filter goes on, for the test)
    assert pr[0, 0] > 0.2 and not np.allclose(xr[0:3], want, atol=1e-6)
    tm._publish(tm.tracks[0], 3.0)
    assert np.allclose(tm.drain_link()[-1]["r_km"], want, atol=1e-9)
    xm, pm = tm._view(tm.tracks[1], 3.0)                           # (an unassociated track: the radar's)
    assert np.allclose(xm, tm._predict(tm.tracks[1], 3.0)[0])
    rp = cms.TrackReport(0, (1000.0, 0.0, 0.0), (-1.0, 0.5, 0.0), 0.5, {"SHIP": 1.0}, 2)
    assert tm.cms.evaluate(3.0, [rp])[0].identity == "friendly"
    tm.cms.manual[0] = "hostile"                                   # (the operator's overrides the link's)
    assert tm.cms.evaluate(3.0, [rp])[0].identity == "hostile"
    # C3: the link's state moves away: 4 failed cycles keep the association, the 5th breaks it
    tm.push_uplink([_ul_msg(1, x + np.array([0, 50.0, 0, 0, 0, 0]), 3.5)])
    for t0 in (4.0, 5.0, 6.0, 7.0):
        tm._correlate(t0, {})
        assert tm.corr == {0: 1}
    tm._correlate(8.0, {})
    assert tm.corr == {} and any(e["event"] == "link ended" for e in tm.events) and tm.cms.linked == {}


def test_uplink_association_one_to_one_follows_drop_and_merge():
    """UL-CORR C4: two links near one track: the best chi-square one is associated, never both; a "drop" ends the
    association; the link of a merged track goes to the kept track (never a link twice)."""
    tm, x = _corr_tm()
    tm.push_uplink([_ul_msg(1, x, 0.0, dr=(0.4, 0.0, 0.0)), _ul_msg(2, x, 0.0, dr=(0.1, 0.0, 0.0))])
    for t0 in (1.0, 2.0, 3.0):
        tm._correlate(t0, {})
    assert tm.corr == {0: 2}                                       # (the nearer one, once)
    tm.push_uplink([{"t_s": 3.2, "sender": 2, "kind": "drop"}])
    tm._correlate(4.0, {})
    assert 0 not in tm.corr or tm.corr[0] != 2
    assert any(e["event"] == "link ended" and e["why"].endswith("link gone") for e in tm.events)
    # a merge hands the link over
    tm.corr, tm.corr_miss = {1: 5}, {1: 0}
    tm._merge(tm.tracks[0], tm.tracks[1], 5.0)
    assert tm.corr == {0: 5}


def test_link_identity_is_kept_after_the_link_stops_sending():
    """UL-KEEP (user, 16 December 2026, K1-K9): a track associated with a link object keeps the identity the link gave
    once the link stops sending (K1), for the track's life (K3), the radar's state back (link_state gone); lost when it
    no longer matches a link still sending (K2); a new link's identity replaces it (K4); the operator's still overrides
    (K5); a merge gives the kept track the absorbed one's when it has none (K6); the track's end clears it."""
    from cms import cms
    tm, x = _corr_tm()
    tm.push_uplink([_ul_msg(1, x, 0.0, dr=(0.3, 0.2, 0.0), identity="neutral")])
    for t0 in (1.0, 2.0, 3.0):
        tm._correlate(t0, {})
    assert tm.corr == {0: 1} and tm.cms.linked == {0: "neutral"}
    tm.push_uplink([{"t_s": 3.2, "sender": 1, "kind": "drop"}])
    for t0 in (4.0, 50.0, 500.0):                                  # (K1, K3: kept, no expiry)
        tm._correlate(t0, {})
        assert tm.corr == {} and tm.cms.linked == {0: "neutral"} and 0 not in tm.link_state
    assert tm.link_ident[0] == ("neutral", 1, 0.0)
    rp = cms.TrackReport(0, (1000.0, 0.0, 0.0), (-1.0, 0.5, 0.0), 0.5, {"SHIP": 1.0}, 2)
    assert tm.cms.evaluate(500.0, [rp])[0].identity == "neutral"
    tm.cms.manual[0] = "hostile"                                   # (K5)
    assert tm.cms.evaluate(500.0, [rp])[0].identity == "hostile"
    tm.cms.manual.pop(0)
    assert tm.cms.evaluate(500.0, [rp])[0].identity == "neutral"
    # K4: another link associated: its identity replaces the kept one
    def at(t, dy=0.0):                                             # (the track's state carried to t, dy km off)
        return np.concatenate([x[0:3] + t * x[3:6] + np.array([0.0, dy, 0.0]), x[3:6]])
    tm.tracks[0] = _trk(0, at(500.0), np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4]), 500.0)   # (a fresh update: the
    #                                                              covariance grown over 500 s would pass anything)
    tm.push_uplink([_ul_msg(2, at(500.0), 500.0, identity="friendly")])
    for t0 in (501.0, 502.0, 503.0):
        tm._correlate(t0, {})
    assert tm.corr.get(0) == 2 and tm.cms.linked[0] == "friendly"
    # K2: the link still sending, the track no longer matches: the identity goes
    tm.push_uplink([_ul_msg(2, at(503.5, 50.0), 503.5)])
    for t0 in (504.0, 505.0, 506.0, 507.0, 508.0):
        tm._correlate(t0, {})
    assert tm.corr == {} and 0 not in tm.link_ident and 0 not in tm.cms.linked
    # K6: a merge: the kept track without one takes the absorbed one's; the end of a track clears it
    tm.link_ident = {1: ("neutral", 7, 400.0)}
    tm._merge(tm.tracks[0], tm.tracks[1], 509.0)
    assert tm.link_ident == {0: ("neutral", 7, 400.0)}
    tm._end(tm.tracks[0], 510.0, "dropped", "test")
    assert tm.link_ident == {}


def test_link_level_is_imposed_while_the_association_lives():
    """UL-LEVEL (user, 16 December 2026, N1-N10): a track associated with a link object takes the level the link's
    message carries (no hysteresis, no low-threat cut: N3, N4), bounded below the top level (N5), read as sent whatever
    the sender (no level sent: none imposed); back to the computed level when the link stops sending (N7)."""
    from cms import cms
    tm, x = _corr_tm()
    tm.push_uplink([_ul_msg(1, x, 0.0, dr=(0.3, 0.2, 0.0)) | {"level": 2}])
    for t0 in (1.0, 2.0, 3.0):
        tm._correlate(t0, {})
    assert tm.corr == {0: 1} and tm.link_level == {0: (2, 1)} and tm.cms.link_level == {0: 2}
    rp = cms.TrackReport(0, (1000.0, 0.0, 0.0), (-1.0, 0.5, 0.0), 0.5, {"SHIP": 1.0}, 7)
    v = tm.cms.evaluate(3.0, [rp])[0]
    assert v.level == 2 and v.link_level and v.drop == "" and 0 not in tm.cms.low_since
    tm.cms.link_level = {0: 99}                                    # (N5: never the top level nor L10)
    from cms import threat as th
    assert tm.cms.evaluate(3.0, [rp])[0].level == th.n_levels() - 2
    tm.push_uplink([_ul_msg(1, x, 3.5, dr=(0.3, 0.2, 0.0))])      # (a message without a level: none imposed)
    tm._correlate(4.0, {})
    assert tm.corr == {0: 1} and tm.link_level == {} and tm.cms.link_level == {}
    assert not tm.cms.evaluate(4.0, [rp])[0].link_level
    tm.push_uplink([_ul_msg(1, x, 4.5, dr=(0.3, 0.2, 0.0)) | {"level": 5},
                    {"t_s": 4.8, "sender": 1, "kind": "drop"}])
    tm._correlate(5.0, {})                                         # (N7: the link gone, the level computed again)
    assert tm.corr == {} and tm.link_level == {} and tm.cms.link_level == {}
    v = tm.cms.evaluate(5.0, [rp])[0]
    assert not v.link_level and tm.cms.linked == {0: "friendly"}    # (the identity kept, UL-KEEP)


def test_datalink_state_carries_the_velocity_sigma(tmp_path):
    """DL-SIGV (user, 16 December 2026, V1-V5): a "state" message carries sigma_v_kms = sqrt(trace(P_vv) / 3) of the
    state sent; the radar journal (version 16) reads it back; a journal before version 16 reads NaN."""
    import math
    from radar.loop import journal as lj
    tm, x = _corr_tm()
    p = tm.tracks[0].p
    p[3:6, 3:6] = np.diag([4e-6, 1e-6, 1e-6])
    tm._publish(tm.tracks[0], 0.0)
    m = tm.drain_link()[-1]
    assert m["sigma_v_kms"] == pytest.approx(math.sqrt(6e-6 / 3.0))
    jp = str(tmp_path / "v.radar.npz")
    lj.write(jp, {}, [], [], datalink=[m])
    assert lj.read(jp)["datalink"][0]["sigma_v_kms"] == pytest.approx(m["sigma_v_kms"])
    d = dict(np.load(jp))
    d.pop("dl.sigma_v_kms")
    d["journal_version"] = np.array(15)
    np.savez(jp, **d)
    assert math.isnan(lj.read(jp)["datalink"][0]["sigma_v_kms"])


def test_datalink_up_off_sends_nothing_and_on_sends_every_live_track():
    """DATALINK UP (user, 16 December 2026): off, the tracker sends no state and no drop; on again, the state of every
    live track at once (an ORT never)."""
    tm, x = _corr_tm()
    tm._publish(tm.tracks[0], 1.0)
    assert [(m["kind"], m["track"]) for m in tm.drain_link()] == [("state", 0)]
    tm.set_link_up(False, 2.0)
    tm._publish(tm.tracks[0], 2.0)
    tm._drop(1, 2.0)
    tm._end(tm.tracks[1], 2.5, "dropped", "test")
    assert tm.drain_link() == []
    tm.tracks[0].ort = True
    tm.tracks[1] = _trk(1, x, np.eye(6), 0.0)
    tm.set_link_up(True, 3.0)
    assert [(m["kind"], m["track"], m["t_s"]) for m in tm.drain_link()] == [("state", 1, 3.0)]   # (the ORT not sent)


def test_datalink_dwn_off_drops_the_uplink_and_the_associations():
    """DATALINK DWN (user, 16 December 2026): off, the ship holds none of the friendly objects' messages: the
    picture is emptied, the tracker's associations end at its next CMS cycle; the identity the link gave is kept
    (UL-KEEP K1, user 16 December 2026)."""
    import threading
    from types import SimpleNamespace
    from radar.loop import datalink as dl
    from radar.loop.player import RadarPlayer
    tm, x = _corr_tm()
    msgs = [_ul_msg(1, x, 0.0, dr=(0.3, 0.2, 0.0))]
    tm.push_uplink(msgs)
    for t0 in (1.0, 2.0, 3.0):
        tm._correlate(t0, {})
    assert tm.corr == {0: 1} and tm.cms.linked == {0: "friendly"}
    pl = RadarPlayer.__new__(RadarPlayer)
    pl._lock = threading.RLock()
    pl._eng = SimpleNamespace(cm=SimpleNamespace(tm=tm), t=3.0)
    pl._link, pl._uplink = dl.LinkPicture(), dl.UplinkPicture()
    pl._uplink.push(msgs)
    assert pl._uplink.at(3.0)
    pl.set_datalink(True, False)
    assert pl._uplink.at(3.0) == {} and tm.ul.at(3.0) == {} and pl._dl_down is False
    tm._correlate(4.0, {})
    assert tm.corr == {} and tm.cms.linked == {0: "friendly"}
    assert any(e["event"] == "link ended" for e in tm.events)
    pl.set_datalink(False, False)                                       # (UP off: the tracker mutes)
    assert tm.link_up is False
    pl.set_datalink(True, True)
    assert tm.link_up is True and [m["kind"] for m in tm.drain_link()] == ["state", "state"]


def test_link_test_diagnosis_says_why_no_pair_was_tested():
    """UL-CORR diagnosis (the track's Info "link test"): no message, no inertial state and no navigation orbit each have
    their reason; a track far from every link says "too far" with its distances."""
    tm, x = _corr_tm()
    tm._correlate(1.0, {})
    assert tm.corr_why == "no friendly message received"
    tm.push_uplink([{**_ul_msg(1, x, 0.0), "frame": "ship"}])
    tm._correlate(2.0, {})
    assert tm.corr_why == "no uplink state in inertial axes"
    tm.push_uplink([_ul_msg(2, x + np.array([0, 3000.0, 0, 0, 0, 0]), 2.5)])
    tm._ship_state = lambda t: None
    tm._correlate(3.0, {})
    assert tm.corr_why == "no navigation orbit of the ship"
    tm._ship_state = lambda t: (np.zeros(3), np.zeros(3))
    tm._correlate(4.0, {})
    n_, m_, thr_, dp, _dv, _st, _cy = tm.corr_test[0][:7]
    assert tm.corr_why == "" and m_ is None and dp > 400.0


def test_link_association_allows_for_the_radar_pointing_bias():
    """UL-CORR (user's screenshot, 16 December 2026): a settled track (sigma 10 m) 0.6 km across the line of sight from its
    link, the order of the radar's residual pointing bias (bias_mrad 0.5 per axis: 0.5 km at 1000 km), is associated; 20 km
    across is not."""
    for off, linked in ((0.6, True), (20.0, False)):
        tm = _bare_tm()
        tm._ship_state = lambda t: (np.zeros(3), np.zeros(3))
        x = np.array([1000.0, 0.0, 0.0, -1.0, 0.0, 0.0])
        tm.tracks = {0: _trk(0, x, np.diag([1e-4] * 3 + [1e-8] * 3), 0.0)}
        tm.push_uplink([_ul_msg(1, x, 0.0, dr=(0.0, off, 0.0))])
        for t0 in (1.0, 2.0, 3.0):
            tm._correlate(t0, {})
        assert (tm.corr == {0: 1}) is linked


def test_link_association_allows_for_the_radars_poor_velocity():
    """UL-CORR (user's screenshot, 16 December 2026: dv 7 m/s, filter sigma ~1 m/s): a settled track whose velocity is 7 m/s
    off its link's is associated (the velocity floor link_corr_vel_floor_mps); 200 m/s off is not."""
    for dv, linked in ((0.007, True), (0.2, False)):
        tm = _bare_tm()
        tm._ship_state = lambda t: (np.zeros(3), np.zeros(3))
        x = np.array([1000.0, 0.0, 0.0, -1.0, 0.0, 0.0])
        tm.tracks = {0: _trk(0, x, np.diag([1e-4] * 3 + [1e-12] * 3), 0.0)}
        xl = x + np.array([0, 0, 0, 0.0, dv, 0.0])
        tm.push_uplink([_ul_msg(1, xl, 0.0)])
        for t0 in (1.0, 2.0, 3.0):
            tm._correlate(t0, {})
        assert (tm.corr == {0: 1}) is linked


# ---- track losses of TEST_MOON_MASS_RAID (user, 20 December 2026, MODEL_VERSION 6.72.0)

def test_a_track_updated_lately_is_not_lost_on_its_covariance_alone():
    """tool.loop.track_lost_fresh_periods: a Ku track whose predicted angular sigma is over the loss threshold is kept
    when its last update is less than one period of its level old, lost when the update is older."""
    from types import SimpleNamespace
    from radar.loop import track as lt
    tm = _bare_tm()
    tm.cm.secs = {"S01": SimpleNamespace(f_ku=14.0, f_s=3.0)}
    tm._period = lambda tr: 4.0
    x = np.array([100.0, 0.0, 0.0, -1.0, 0.0, 0.0])
    p = np.diag([1e-6, 25.0, 25.0, 1e-6, 1e-4, 1e-4])                  # (an angular sigma of a few degrees)
    tr = _trk(7, x, p, 10.0, level=4)
    tr.mode = "ku"
    tm.tracks = {7: tr}
    assert lt.LOST_FRESH_PERIODS > 0.0
    assert not tm._lost_by_uncertainty(tr, x, p, 10.5)                  # (0.5 s after its update: found again)
    assert 7 in tm.tracks
    assert tm._lost_by_uncertainty(tr, x, p, 15.0)                      # (5 s, more than its 4 s period)
    assert 7 not in tm.tracks


def test_a_track_seen_in_ku_and_lost_in_s_falls_back_to_ku():
    """tool.loop.track_ku_fallback: a track in TWS with no S association for track_misses_lost revisits goes to Ku
    (ku_hold) when it has had a Ku update, whatever its level says; one never seen in Ku is lost as before."""
    from radar.loop import track as lt
    tm = _bare_tm()
    tm._sec = lambda sid: (None, 0.0, 0.0, 2.0)                         # (a volume revisiting every 2 s)
    tm._period = lambda tr: 8.8                                         # (the period of its level)
    tm._in_volume = lambda tr, t: True
    tr = _trk(5, [800.0, 0, 0, -1.0, 0, 0], np.eye(6) * 1e-6, 0.0, level=2)
    tr.ku_seen, tr.ku_hold = True, False
    assert lt.TrackManager._mode_for(tm, tr, 0.0) == "tws"
    tr.ku_hold = True
    assert lt.TrackManager._mode_for(tm, tr, 0.0) == "ku"               # (the level says TWS, the hold says Ku)
    tr.at_op = "prohibit"
    assert lt.TrackManager._mode_for(tm, tr, 0.0) == "tws"              # (the operator's choice first)


def test_a_level_goes_down_only_after_the_hold():
    """threat.hold_down_s: a level that the score asks to lower is kept until the lower level has held that long; a
    score back up resets the clock."""
    from cms import cms
    from infra.params import P
    hd = float(P.get("threat.hold_down_s"))
    assert hd > 0.0
    c = cms.ProvisionalCMS()
    lv = lambda t, level: c.evaluate(t, [_report(1, level=level)])[1].level
    assert lv(0.0, 9) == 9                                              # (the score asks for less: held)
    assert lv(hd * 0.5, 9) == 9
    assert lv(hd + 0.1, 9) < 9                                          # (held long enough: down)


def test_a_guided_rv_seen_nose_on_is_an_rv_and_a_decoy_stays_a_decoy():
    """cms.class_rv_*: the RV the CMS expects is the nose-on RV of FR_truth (S -2.8 / Ku +1.8 dBsm, little fluctuation):
    the RCS the radar measured on TEST_MOON_MASS_RAID's RVs (20 December 2026 replay) is classed RV from the first look
    to twelve, one at the decoy's -8.7 dBsm is still a decoy."""
    from cms import cms
    lib = cms.class_library()
    rv = {c.name: c for c in lib}["RV"]
    assert rv.rcs_db == {"S": -2.8, "Ku": 1.8} and rv.sd_db == 2.0 and rv.fluct_sd_db == {"S": 0.3, "Ku": 1.0}
    for n in (1, 3, 8, 12):
        seen = cms.classify({"rcs_s": (-2.8, 0.4, n), "rcs_ku": (1.8, 1.0, n)}, lib, False)
        assert max(seen, key=seen.get) == "RV" and seen["RV"] > 0.8 and seen["DECOY"] < 0.05
        seen = cms.classify({"rcs_s": (-2.9, 1.2, n), "rcs_ku": (1.6, 1.5, n)}, lib, False)
        assert max(seen, key=seen.get) == "RV"
        dec = cms.classify({"rcs_s": (-8.7, 1.0, n), "rcs_ku": (-8.7, 1.0, n)}, lib, False)
        assert max(dec, key=dec.get) == "DECOY"
