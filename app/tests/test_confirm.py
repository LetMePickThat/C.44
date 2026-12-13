"""Radar skeleton gap E (user, 10 December 2026): the Ku confirmation played in the loop with a real queue
(radar/loop/confirm.py, the injection into the schedulers, the fast engine's scheduling ahead and its return to a cycle)."""
from __future__ import annotations

import copy
import json

import numpy as np
import pytest


@pytest.fixture(scope="module")
def plan_s2():
    from infra import mission as md
    from radar.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0, frame="ship")
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    return mission, res


def _inputs(res, targets=(), rcs_dbsm=15.0):
    """A world of point targets (unit direction in the ship frame, range km at t = 0, range rate m/s), answered
    geometrically: off-axis angles in the oracle's local axes, the range moving with the range rate."""
    from radar.plan import optimizer as mo
    from radar.loop.interface import Echo, RadarInputs
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}
    faces = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]
    tg = [(np.asarray(u, float) / np.linalg.norm(u), float(r), float(vr)) for u, r, vr in targets]

    def oracle(lk):
        d = np.asarray(lk.dir_ship, float)
        out = []
        for u, r0, vr in tg:
            if np.degrees(np.arccos(np.clip(d @ u, -1.0, 1.0))) > 3.0 * lk.hpbw_deg:
                continue
            _n, e_u, _e_v = faces[lk.face]
            a_h = e_u - (e_u @ d) * d
            a_h /= np.linalg.norm(a_h)
            a_v = np.cross(d, a_h)
            out.append(Echo(look_id=lk.look_id, range_km=r0 + vr * 1e-3 * lk.t_s, range_rate_mps=vr,
                            off_u_deg=float(np.degrees(np.arctan((u @ a_h) / (u @ d)))),
                            off_v_deg=float(np.degrees(np.arctan((u @ a_v) / (u @ d)))), rcs_dbsm=rcs_dbsm))
        return out
    return RadarInputs(plan=plan, nav=lambda t: {}, oracle=oracle)


TARGET = ((0.8, 0.3, 0.1), 300.0, -300.0)


def test_schedulers_inject_alike_and_come_back(plan_s2):
    """A task injected at a cycle gives the same events in the Python and fast schedulers; the fast scheduler
    advanced ahead, brought back (restore) and advanced again gives what it gave without the detour."""
    from radar.plan import scheduler as sch
    from radar.loop import fastsched as fs
    from radar.loop import schedule as ls
    mission, res = plan_s2
    m = sch.mission_for_replay(mission, res)
    a = ls.OnlineScheduler(m, res, seed=3)
    b = fs.FastScheduler(m, res, seed=3, base=copy.deepcopy(a))
    c = fs.FastScheduler(m, res, seed=3, base=copy.deepcopy(a))
    ea = a.advance(0.5)
    eb = b.events_as_objects(b.advance(0.5))
    snap = c.snapshot()
    c.advance(1.3)
    c.restore(snap)
    ec = c.events_as_objects(c.advance(0.5))
    for s_ in (a, b, c):
        s_.inject(0, "Ku", 0.5, (2, 0), 1.0, 0.03, "confirmation x", 7)
        s_.inject(0, "S", 0.5, (2, 0), 1.0, 0.02, "confirmation x", 8)
    ea += a.advance(1.5)
    eb += b.events_as_objects(b.advance(1.5))
    ec += c.events_as_objects(c.advance(1.5))
    key = [(e.t_s, e.face, e.band, e.kind, e.job) for e in ea]
    assert key == [(e.t_s, e.face, e.band, e.kind, e.job) for e in eb] == [(e.t_s, e.face, e.band, e.kind, e.job)
                                                                          for e in ec]
    assert sorted(e.job for e in ea if e.kind == "confirm") == [7, 8]


def test_true_target_confirmed_and_engines_equal(plan_s2, tmp_path, monkeypatch):
    """A strong target is confirmed every time it is detected (its plot forgotten at once: every revisit confirms
    again), within the volume's required latency; without false alarms the fast and Python engines give the same
    looks, detections, confirmation looks and confirmations."""
    from radar.loop import confirm as lc
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    monkeypatch.setattr(lc, "KNOWN_MEMORY_RR", 0.0)
    from radar.loop import track as lt                          # (gap F: no track, every revisit confirmed again)
    monkeypatch.setattr(lt.TrackManager, "associate", lambda self, job: False)
    monkeypatch.setattr(lt.TrackManager, "open", lambda self, j, t_dec: None)
    mission, res = plan_s2
    tp = str(tmp_path / "t.tables.pkl")
    f = fe.FastEngine(_inputs(res, [TARGET]), mission, seed=4, tables_path=tp)
    p = le.Engine(_inputs(res, [TARGET]), mission, seed=4, tables_path=tp)
    assert f.cm.active and f.cm.secs["S01"].stages[0] in ("touch", "ku1", "ku7")
    f.p_fa[:] = 0.0
    p.outcome.fa = {}
    rf, rp = f.run_to(70.0, 0.37), p.run_to(70.0, 1.0)
    assert rf.confirm and rf.confirm == rp.confirm
    assert [(d.look_id, d.job) for d in rf.detections] == [(d.look_id, d.job) for d in rp.detections]
    assert rf.looks == rp.looks and rf.conf_looks == rp.conf_looks
    ok = [c for c in rf.confirm if c["status"] == "confirmed"]
    assert len(ok) >= 0.95 * len(rf.confirm) and len(rf.confirm) >= 2
    assert all(c["latency_s"] <= c["required_s"] for c in ok)
    # the confirmation tasks really ran in the queue: their events carry their stage
    assert any(e.kind == "confirm" and e.job >= 0 for e in rp.events)


def test_false_alarms_rejected_and_play_equals_headless(plan_s2, tmp_path):
    """The S false alarms (many: x200) are rejected (no target there: only a Ku false alarm in the gate could confirm
    one, Pfa x cells); the fast engine played by 0.05 s steps gives exactly its headless run (1 s steps): the return
    to a cycle does not depend on the display step."""
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    mission, res = plan_s2
    tp = str(tmp_path / "t.tables.pkl")

    def make():
        e = fe.FastEngine(_inputs(res, [TARGET]), mission, seed=6, tables_path=tp)
        e.p_fa[:] *= 200.0
        return e
    a = make()
    steps = []
    while a.t < 12.0 - 1e-12:
        steps.append(a.advance(le.PLAY_STEP_S))
    played = fe.FastStep.merge(steps, a.sched)
    head = make().run_to(12.0, 1.0)
    assert played.confirm == head.confirm and played.looks == head.looks and played.conf_looks == head.conf_looks
    assert [(d.look_id, d.job) for d in played.detections] == [(d.look_id, d.job) for d in head.detections]
    fa = [c for c in head.confirm if c["false_alarm"]]
    assert len(fa) > 100
    assert sum(c["status"] == "confirmed" for c in fa) <= 0.01 * len(fa)


def test_known_plot_not_confirmed_again_and_merge(plan_s2, tmp_path):
    """E15: a target confirmed is not confirmed again at its next revisits (its detections flagged -2); E14: the
    detections of one face and cycle close in range and angle make one confirmation."""
    from radar.loop import fastengine as fe
    mission, res = plan_s2
    tp = str(tmp_path / "t.tables.pkl")
    f = fe.FastEngine(_inputs(res, [TARGET]), mission, seed=4, tables_path=tp)
    f.p_fa[:] = 0.0
    r = f.run_to(70.0, 1.0)
    assert sum(c["status"] == "confirmed" for c in r.confirm) == 1
    assert any(d.job == -2 for d in r.detections)
    jobs = [d.job for d in r.detections if d.job >= 0]
    assert len(set(jobs)) == len(r.confirm)


def test_confirmation_echoes_eclipsed_by_the_slots(plan_s2, tmp_path):
    """The confirmation looks' echoes follow the search's eclipse rule (B3): an echo returning in a common slot of
    its band is lost and counted; a face always deaf confirms nothing. The Ku looks take their time on air in the
    queue (pulses x pulse length x margin), as the plan's Ku TX time."""
    from radar.loop import fastengine as fe
    mission, res = plan_s2
    tp = str(tmp_path / "t.tables.pkl")
    f = fe.FastEngine(_inputs(res, [TARGET]), mission, seed=4, tables_path=tp)
    f.p_fa[:] = 0.0
    sc = f.cm.secs["S01"]
    wf = next(t for t in res["tracking"]["sectors"] if t["id"] == "S01")["ku_confirm_wf"]
    assert sc.ku_look_s == pytest.approx(wf["n_pulses"] * wf["tau_us"] * 1e-6 * 10.0 ** (sc.m_ku_db / 10.0))
    # pulse trains (12 December 2026): an echo inside its own look's train is deaf only in its pulses, the slots'
    # rule (the hook) applies after the train; trains off here so that every confirmation echo goes through the hook
    f.cm._train = lambda j, sc_: (0.0, 0.0, 0.0)
    for s_ in f.cm.secs.values():
        s_.ku_train = (0.0, 0.0, 0.0)
    f.cm.eclipsed = lambda band, t_rx: True                       # the confirmations' echoes only
    r = f.run_to(40.0, 1.0)
    assert r.confirm and all(c["status"] == "rejected" for c in r.confirm if not c["false_alarm"])
    assert int(np.sum(r.conf_eclipsed)) > 0
