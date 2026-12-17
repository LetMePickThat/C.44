"""Phase RTT (Documentation/truth/Realtime_truth_specification.md): the truth propagated while the scenario plays."""
import os

import numpy as np

from sim import document
from truth import propagate as prop
from truth.stream import StreamWorker, TruthStream

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _scenario(name="TEST_MOON_RV_ATTACK"):
    return document.load(os.path.join(APP, "scenarios", name + ".json")).scenario


def _same(a, b):
    """Two truths equal to the bit (record, attitudes, events)."""
    for f in ("t_s", "r_km", "v_kms", "att_q", "t_appear_s", "t_impact_s", "t_pn_start_s", "miss_km"):
        assert np.array_equal(getattr(a, f), getattr(b, f), equal_nan=True), f
    assert a.ids == b.ids and a.att_ids == b.att_ids


def test_stream_in_chunks_equals_propagate():
    """RTT-1 task 1: the stream advanced 1 s at a time gives propagate()'s truth to the bit; the record covers each
    instant asked (t_avail >= t) and never lags it by a whole record interval after advance_to."""
    sc = _scenario()
    ref = prop.propagate(sc)
    st = TruthStream(sc)
    assert st.t_avail == 0.0 and not st.done
    t = 0.0
    while not st.done:
        t += 1.0
        got = st.advance_to(t)
        assert got >= min(t, st.duration) - 1e-9
        assert st.truth().t_s[-1] == got
    _same(st.truth(), ref)


def test_stream_seek_back_then_on_equals_propagate():
    """RTT-1 task 1: a seek back restores the last checkpoint at or before the instant (epoch bumped, the record
    after it dropped), the run goes on with the same bits; a seek forward advances."""
    sc = _scenario()
    ref = prop.propagate(sc)
    st = TruthStream(sc)
    st.advance_to(300.0)
    ck_t = st.checkpoint_t(123.4)
    assert ck_t is not None and ck_t <= 123.4
    st.seek(123.4)
    assert st.epoch == 1 and st.t_avail >= 123.4 - 1e-9 and st.t_avail < 300.0
    st.seek(st.duration)                                   # forward: no restore
    assert st.epoch == 1 and st.done
    _same(st.truth(), ref)


def test_reader_on_the_former_record_after_a_seek_back():
    """User, 15 December 2026 (the Player: "'NoneType' object has no attribute 'T'"): a reader still holding the
    record of before a seek back (its views, as the Player's between two growths) reads the ship's attitude at every
    instant it holds: the seek no longer empties the record after the checkpoint; the run then goes on to the same
    bits."""
    sc = _scenario()
    ref = prop.propagate(sc)
    st = TruthStream(sc)
    st.advance_to(300.0)
    old = st.truth()
    st.seek(123.4)
    for t in np.linspace(0.0, float(old.t_s[-1]) - 1e-6, 50):
        assert old.attitude("ship", float(t)) is not None, t
    st.seek(st.duration)
    _same(st.truth(), ref)


def test_dynamic_world_bodies_added_equal_the_scenario_holding_them():
    """DW-1 (dynamic world, user 15 December 2026): bodies added during the play, rows the run did not have (an RV
    launch of the ownship, a ship with a Singer manoeuvre appearing from the ship's frame, a group of debris around
    it): the stream that takes them in at their instants gives, to the bit, the truth of the scenario holding them
    from the start (the past copied row by row, the new rows empty before their appearance, the Singer state of a
    new row as if it had been there); the record grows (no capacity given in advance)."""
    from truth import live_events as le
    sc = _scenario()
    evs = [le.event(1, "launch", 120.0, 120.0, {"n": 2, "target": "OBJ-1"}),
           le.event(2, "object", 130.0, 130.0, {
               "id": "NEW-SHIP", "class": "SHIP", "manoeuvres": [{"type": "singer"}],
               "state": {"type": "relative", "range_km": 400.0, "phi_deg": 30.0, "eps_deg": 10.0,
                         "v_close_mps": 1500.0}}),
           le.event(3, "group", 150.0, 150.0, {"id": "DEB", "class": "DEBRIS", "n": 4, "around": "NEW-SHIP",
                                               "pos_sigma_m": 200.0, "vel_sigma_mps": 20.0})]
    s = sc
    for e in evs:
        assert le.check(s, e) == []
        s = le.apply(s, e)
    ref = prop.propagate(s)
    st = TruthStream(sc)
    assert len(st.sim.t_log) < st.sim.n_log_full            # (the record's first capacity: one chunk)
    st.advance_to(100.0)
    for e in evs:
        st.inject(e)
    st.seek(st.duration)
    _same(st.truth(), ref)
    sim = st.sim
    assert sim.idx["NEW-SHIP"] in sim.sing                    # (the Singer state of a new row checked)
    bad = le.event(4, "object", 200.0, 200.0, {"id": "ABS", "class": "ST", "state": {
        "type": "state", "r_km": [2000.0, 0.0, 0.0], "v_kms": [0.0, 1.5, 0.0]}})
    assert any("relative state" in x for x in le.check(st.sc, bad))
    dup = le.event(5, "object", 200.0, 200.0, dict(evs[1]["item"]))
    assert le.check(st.sc, dup)                               # (an id already in the run)


def test_endless_play_equals_a_bounded_run_cut_at_the_same_instant():
    """DW-5a (dynamic world, user 16 December 2026, F1 F3 F4 F5): a scenario without an end date (meta.duration_s
    null) is valid; its stream advances with no bound (records, steps, the other bodies' grid grown by doubling) and
    gives, to the bit, the truth of the same scenario bounded at the instant reached, a live launch included and a
    seek back then on; the grid grown holds the bits of a grid sized for the span; a run to the end and an
    instant's upper bound are refused or lifted accordingly."""
    import copy
    import math
    from truth import live_events as le, scenario as scn
    sc = copy.deepcopy(_scenario())
    sc["meta"]["duration_s"] = None
    assert scn.validate(sc) == [] and scn.endless(sc) and scn.duration(sc) == math.inf
    t_cut = 400.0
    ev = le.event(1, "launch", 120.0, 120.0, {"n": 2, "target": "OBJ-1"})
    assert le.check(sc, ev) == []
    late = le.event(2, "launch", 1.0e7, 1.0e7, {"n": 1, "target": "OBJ-1"})
    assert not any("instant" in x for x in le.check(sc, late))          # (F5: no upper bound)
    st = TruthStream(sc)
    assert st.duration == math.inf and st.sim.n_log_full == math.inf
    st.advance_to(100.0)
    st.inject(ev)
    st.advance_to(t_cut)
    st.seek(200.0)                                                   # (back to a checkpoint, then on again)
    st.advance_to(t_cut)
    assert not st.done
    got = st.truth()
    bounded = copy.deepcopy(sc)                       # (bounded at the states' instant reached: miss_km is a running
    bounded["meta"]["duration_s"] = st.t_sim          #  minimum, the record lags the states by up to one log step)
    ref = prop.propagate(le.apply(bounded, ev))
    n = min(len(got.t_s), len(ref.t_s))
    assert n >= len(ref.t_s) - 1 and ref.t_s[n - 1] >= t_cut
    for f in ("t_s", "r_km", "v_kms", "att_q"):
        assert np.array_equal(getattr(got, f)[:n], getattr(ref, f)[:n], equal_nan=True), f
    for f in ("t_appear_s", "t_impact_s", "t_pn_start_s", "miss_km"):
        assert np.array_equal(getattr(got, f), getattr(ref, f), equal_nan=True), f
    assert got.ids == ref.ids and got.att_ids == ref.att_ids
    try:
        prop.LiveSim(sc).run()
        assert False, "a run to the end of an endless scenario must be refused"
    except ValueError:
        pass
    tb = st.sim.third
    if tb is not None and len(tb.mu):
        assert tb.t_cover > t_cut                                    # (grown past its first chunk)
        sized = prop.ThirdBodies(tb.central, tb.epoch, tb.t_cover)
        k = min(len(tb.pos), len(sized.pos))
        assert np.array_equal(tb.pos[:k], sized.pos[:k])


def test_endless_play_setup_and_headless_end(tmp_path, monkeypatch):
    """DW-5b (dynamic world, user 16 December 2026, F1 F4): the radar's setup of a work file whose scenario has no end
    date: refused without the truth stream (no whole run to journal), accepted with it (duration math.inf, the run
    meta's duration None so that it stays plain JSON); its world answers as the same scenario bounded (navigation
    messages before and after the bounded end's lead); a headless run refused without its end instant."""
    import copy
    import json
    import math
    import shutil
    from radar.estimate import rules
    from sim import radar_run as rr
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: {"sectors": [], "verdict": {"state": "OK"},
                                                                    "planner": {"kind": kind}})
    src = str(tmp_path / "TEST_MOON_RV_ATTACK.json")
    shutil.copy(os.path.join(APP, "scenarios", "TEST_MOON_RV_ATTACK.json"), src)
    paths = {}
    for name, dur in (("endless", None), ("bounded", 300.0)):
        doc = document.load(src)
        doc.scenario = copy.deepcopy(doc.scenario)
        doc.scenario["meta"]["duration_s"] = dur
        paths[name] = str(tmp_path / f"{name}.json")
        document.save(paths[name], doc, check=False)
    try:
        rr.prepare(paths["endless"], model="light_online", stream=False)
        assert False, "an endless scenario needs the truth stream"
    except rr.RadarRunError as exc:
        assert "no end date" in str(exc)
    a = rr.prepare(paths["endless"], model="light_online", stream=True)
    b = rr.prepare(paths["bounded"], model="light_online", stream=True)
    assert a.duration_s == math.inf and a.world.duration == math.inf and not a.world.done
    assert a.inputs.meta["duration_s"] is None and "Infinity" not in json.dumps(a.inputs.meta, default=str)
    assert b.inputs.meta["duration_s"] == 300.0
    a.world.ensure(250.0)
    b.world.ensure(250.0)
    for t in (10.0, 120.0, 250.0):
        ma, mb = a.inputs.nav(t), b.inputs.nav(t)
        assert ma.keys() == mb.keys()
        for k in ma:
            assert np.array_equal(np.asarray(ma[k]), np.asarray(mb[k])), (t, k)
    try:
        rr.run(paths["endless"], model="light_online", stream=True)
        assert False, "a headless run of an endless scenario needs its end instant"
    except rr.RadarRunError as exc:
        assert "t_end_s" in str(exc)


def test_endless_scenario_editor_preview_is_bounded():
    """DW-5c C2 (user, 16 December 2026): the Scenario Editor's approximate preview of a scenario without an end date
    covers its first tool.editor.endless_preview_s, the same truth as the preview of the scenario bounded there; the
    scenario edited keeps its null duration."""
    import copy
    from sim import preview as pv
    sc = copy.deepcopy(_scenario("TEST_MOON_BASIC"))
    sc["meta"]["duration_s"] = None
    p = pv.preview_sim(sc)
    assert p.done and p.duration == pv.ENDLESS_PREVIEW_S and sc["meta"]["duration_s"] is None
    got = p.truth()
    assert abs(float(got.t_s[-1]) - pv.ENDLESS_PREVIEW_S) < 1e-9
    bounded = copy.deepcopy(sc)
    bounded["meta"]["duration_s"] = pv.ENDLESS_PREVIEW_S
    _same(got, pv.preview(bounded))


def test_endless_headless_run_to_the_last_instant_played(tmp_path, monkeypatch):
    """DW-5d (user, 16 December 2026, F8a-F8c): the operator log keeps the last instant played (a running maximum,
    brought back by a seek), its file version 7 carries it and a version 6 file reads without it; a headless run of a
    scenario without an end date, given no t_end_s, stops at the operator file's last instant played; its radar
    journal (version 11) has meta.duration_s None and meta.t_end_s that instant."""
    import copy
    import json
    import shutil
    from radar.estimate import rules
    from radar.loop import journal as lj, operator as lop
    from sim import radar_run as rr
    log = lop.OperatorLog()
    assert log.t_played_s is None
    log.played(100.0)
    log.played(50.0)
    assert log.t_played_s == 100.0
    log.truncate(80.0)
    assert log.t_played_s == 80.0
    old = tmp_path / "old.operator.json"
    old.write_text(json.dumps({"version": 6, "actions": []}), encoding="utf-8")
    assert lop.OperatorLog.load(str(old)).t_played_s is None
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: {"sectors": [], "verdict": {"state": "OK"},
                                                                    "planner": {"kind": kind}})
    src = str(tmp_path / "TEST_MOON_RV_ATTACK.json")
    shutil.copy(os.path.join(APP, "scenarios", "TEST_MOON_RV_ATTACK.json"), src)
    doc = document.load(src)
    doc.scenario = copy.deepcopy(doc.scenario)
    doc.scenario["meta"]["duration_s"] = None
    wp = str(tmp_path / "endless.json")
    document.save(wp, doc, check=False)
    played = lop.OperatorLog(t_played_s=6.0)
    op = str(tmp_path / "endless.operator.json")
    played.save(op)
    d = json.loads(open(op, encoding="utf-8").read())
    assert d["version"] == lop.OPERATOR_FILE_VERSION == 7 and d["t_played_s"] == 6.0
    rp, _sp = rr.run(wp, model="light_online", stream=True, operator=op)
    jr = lj.read(rp)
    assert jr["meta"]["duration_s"] is None and abs(float(jr["meta"]["t_end_s"]) - 6.0) < 1e-9
    assert lj.JOURNAL_VERSION == 17


def test_dynamic_world_in_shared_generations():
    """DW-2 (dynamic world, G4): a shared record with its geometry, whose time axis grows and which takes rows added
    during the play: each change a new generation; a reader in another process follows it (the new ids, the whole
    record); the geometry kept by object id equals the geometry of the scenario holding the bodies from the start."""
    import multiprocessing as mp
    from truth import geometry as geo, live_events as le, shared
    sc = _scenario()
    evs = [le.event(1, "launch", 120.0, 120.0, {"n": 2, "target": "OBJ-1"}),
           le.event(2, "group", 150.0, 150.0, {"id": "DEB", "class": "DEBRIS", "n": 3, "around": "OBJ-1",
                                               "pos_sigma_m": 200.0, "vel_sigma_mps": 20.0})]
    full = le.apply_all(sc, evs)
    ref = prop.propagate(full)
    st = TruthStream(sc, with_geometry=True)
    rec = shared.SharedRecord(st)
    try:
        with mp.get_context("spawn").Pool(1) as pool:
            st.advance_to(100.0)
            g1 = rec.gen
            assert g1 > 1                                     # (the record grew past its first chunk)
            seen = pool.apply(shared.probe, (rec.spec(),))
            assert seen["header"]["gen"] == g1 and "DEB#0" not in seen["ids"]
            for e in evs:
                st.inject(e)
            st.advance_to(st.duration)
            assert rec.gen > g1
            seen = pool.apply(shared.probe, (rec.spec(),))
            tr, g = st.truth(), st.geometry()
            assert seen["ids"] == ref.ids and seen["complete"]
            assert seen["r_sum"] == float(np.nansum(ref.r_km))
            assert seen["geo_n"] == len(g.t_s) and seen["range_sum"] == float(np.nansum(g.range_km))
        _same(tr, ref)
        gr = geo.geometry(full, ref)
        assert g.ids == gr.ids
        for k in ("exists", "range_km", "range_rate_mps", "face", "rcs_s_dbsm", "ship_m", "occulted_by"):
            assert np.array_equal(getattr(g, k), getattr(gr, k), equal_nan=True), k
    finally:
        del tr, g
        rec.close()


def test_world_with_bodies_added_answers_as_the_scenario_holding_them(tmp_path, monkeypatch):
    """DW-3 (dynamic world, user 15 December 2026, played = headless): the radar's world on a stream given bodies
    during the play (the engine at 140 s; an RV launch at 150 s, a group of debris at 170 s) answers the radar exactly
    as the world of a work file whose scenario holds them from the start: navigation, surfaces and the oracle's
    answers (the added bodies' echoes included) before and after."""
    import shutil
    from radar.estimate import rules
    from radar.loop.interface import Look
    from sim import radar_run as rr
    from truth import geometry as geo, live_events as le
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: {"sectors": [], "verdict": {"state": "OK"},
                                                                    "planner": {"kind": kind}})
    wp = str(tmp_path / "TEST_MOON_RV_ATTACK.json")
    shutil.copy(os.path.join(APP, "scenarios", "TEST_MOON_RV_ATTACK.json"), wp)
    b = rr.prepare(wp, model="light_online", stream=True)
    w = b.world
    w.ensure(140.0)
    evs = [le.event(1, "launch", 150.0, 150.0, {"n": 2, "target": "OBJ-1"}),
           le.event(2, "group", 170.0, 170.0, {"id": "DEB", "class": "DEBRIS", "n": 3, "around": "OBJ-1",
                                               "pos_sigma_m": 300.0, "vel_sigma_mps": 15.0})]
    for ev in evs:
        w.stream.inject(ev)
    w._view()
    doc = document.load(wp)
    doc.scenario = w.stream.sc
    wp2 = str(tmp_path / "held.json")
    document.save(wp2, doc, check=False)
    c = rr.prepare(wp2, model="light_online", stream=True)

    def looks(t):
        tr = c.world.truth
        r, _v = geo.states_at(tr, t)
        m = geo._ship_m(tr, t)
        out = []
        for j in range(1, len(tr.ids)):
            if np.all(np.isfinite(r[j])):
                d = m.T @ (r[j] - r[0])
                out.append(Look(look_id=len(out), t_s=float(t), face=len(out) % 4, band="S",
                                dir_ship=tuple(float(x) for x in d / np.linalg.norm(d)), freq_ghz=2.8, pol="V",
                                waveform="W", hpbw_deg=3.0))
        return out

    seen = 0
    for t in np.arange(100.0, 320.0, 7.3):
        w.ensure(float(t))
        c.world.ensure(float(t))
        assert w.truth.ids == c.world.truth.ids
        assert b.inputs.nav(t) == c.inputs.nav(t), t
        assert b.inputs.surfaces_at(t) == c.inputs.surfaces_at(t), t
        lks = looks(float(t))
        got = b.inputs.oracle_many(lks)
        assert got == c.inputs.oracle_many(lks), t
        seen += len(lks)
    assert seen > 0
    oracle = next(r for r in w.readers if hasattr(r, "set_world"))
    assert {"ship/RV#0", "DEB#2"} <= set(oracle.ids)
    assert any(oid.startswith(("ship/RV#", "DEB#")) for _l, _e, oid in oracle.scoring)   # (their echoes given)
    from radar.loop import operator as lop                    # (the headless replay: kept in the operator file)
    log = lop.OperatorLog()
    for ev in evs:
        log.record_event(ev)
    p = str(tmp_path / "ops.json")
    log.save(p)
    assert lop.OperatorLog.load(p).events() == evs


def test_launch_lines_cancelled_before_they_fire():
    """DW-4 L7 (user, 16 December 2026): a launch of the ownship is a LINE (kind "launch"); taken away before it
    fires (REMOVE) it stays in the run cancelled: its RVs never leave, the RVs of a later launch keep their numbers,
    no round is taken; once fired it can no longer be taken away."""
    import numpy as np
    from truth import cells as cl, live_events as le
    sc = _scenario()
    st = TruthStream(sc)
    st.advance_to(100.0)
    st.inject(le.event(1, "launch", 200.0, 200.0, {"n": 2, "target": "OBJ-1"}))
    st.inject(le.event(2, "launch", 119.0, 120.0, {"n": 1, "target": "OBJ-1", "t_auth_s": 119.0}))   # (P2: authorised
                                                                                                    #  1 s before)
    st.advance_to(150.0)
    lns = [x for x in le.lines(st.base_sc, st.events) if x["kind"] == "launch"]
    assert [x["t_s"] for x in lns] == [120.0, 200.0]
    first = next(x for x in lns if x["t_s"] == 200.0)
    rm = le.remove_event(3, first, 200.0)
    assert le.check_remove(st.base_sc, st.events, rm) == []
    st.inject(rm)
    fired = next(x for x in le.lines(st.base_sc, st.events) if x["kind"] == "launch")
    assert le.check_remove(st.base_sc, st.events, le.remove_event(4, fired, 150.0))       # (already fired)
    st.advance_to(st.duration)
    tr = st.truth()
    assert "ship/RV#0" in tr.ids and "ship/RV#2" in tr.ids
    k0, k2 = tr.ids.index("ship/RV#0"), tr.ids.index("ship/RV#2")
    assert np.isnan(tr.r_km[:, k0]).all()                                          # (cancelled: never left)
    assert np.isfinite(tr.r_km[-1, k2]).all()                                       # (the later launch's RV, number kept)
    inv_sc = dict(st.sc, ship=dict(st.sc["ship"], cells={"packs": {"A1-D2": {"type": "RV", "booster": True}}}))
    assert cl.rounds_left(cl.state_at(inv_sc)) == 8 * 2 - 1                         # (the cancelled one takes none)



def test_live_launch_event_carries_a_target_reference():
    """RV-1/RV-3: a live launch event's target may be a reference {"source": "truth", "id"} or {"source": "track",
    "id": the number}: checked against the scenario (an empty list), applied (the launch appended, the scenario
    valid), the LINE carries the reference, a REMOVE before it fires keeps it cancelled; a "manual" reference is
    refused at the check (reserved, RV-8)."""
    from truth import live_events as le
    from truth import scenario as scn
    sc = _scenario()
    ref = {"source": "truth", "id": "OBJ-1"}
    ev = le.event(1, "launch", 120.0, 120.0, {"n": 2, "target": ref})
    assert le.check(sc, ev) == []
    s = le.apply(sc, ev)
    assert scn.target_ref(s["ship"]["launches"][-1]) == ("truth", "OBJ-1")
    ln = next(x for x in le.lines(s, [ev]) if x["kind"] == "launch" and x["ref"] == {"src": "live", "id": 1})
    assert ln["item"]["target"] == ref and ln["t_s"] == 120.0
    rm = le.remove_event(2, ln, 120.0)
    assert le.check_remove(sc, [ev], rm) == []
    s = le.apply_all(sc, [ev, rm])
    assert s["ship"]["launches"][-1]["cancelled"] is True and scn.validate(s) == []
    ev_t = le.event(3, "launch", 130.0, 130.0, {"n": 1, "target": {"source": "track", "id": 7}})
    assert le.check(sc, ev_t) == [] and scn.validate(le.apply(sc, ev_t)) == []
    bad = le.event(4, "launch", 140.0, 140.0, {"n": 1, "target": {"source": "manual", "id": "M-1"}})
    assert "reserved, not implemented yet (RV-8)" in " | ".join(le.check(sc, bad))



def test_launch_effective_instant_as_the_manoeuvres():
    """DW-4 L3 (user, 16 December 2026): a live launch is authorised at the effective instant a manoeuvre asked at the
    same time would get (le.effective_t: the first step boundary at or after both the asked instant and the engine's
    horizon) and leaves sim.rv_launch.prep_delay_s later on a step (P2); its line shows the departure, its RV does
    not exist before it."""
    import numpy as np
    from truth import live_events as le, rv_launch as kl
    sc = _scenario()
    step = float(sc["meta"]["step_s"])
    for t_req, horizon in ((100.03, 102.2), (104.04, 102.2)):
        t_eff = le.effective_t(t_req, horizon, step)
        t_auth, t_dep = le.launch_times(t_eff, step)
        assert t_auth == t_eff and abs(t_dep - (t_eff + kl.RV.prep_delay_s)) < step / 2
        assert abs(t_dep / step - round(t_dep / step)) < 1e-6
    t_eff = le.effective_t(100.03, 102.2, step)
    t_auth, t_dep = le.launch_times(t_eff, step)
    ev = le.event(1, "launch", 100.03, t_dep, {"n": 1, "target": "OBJ-1", "t_auth_s": t_auth})
    assert le.check(sc, ev) == []
    st = TruthStream(sc)
    st.advance_to(100.0)
    st.inject(ev)
    ln = next(x for x in le.lines(st.base_sc, st.events) if x["kind"] == "launch")
    assert ln["t_s"] == t_dep
    st.advance_to(st.duration)
    tr = st.truth()
    k = tr.ids.index("ship/RV#0")
    seen = np.isfinite(tr.r_km[:, k, 0])
    assert seen.any() and tr.t_s[seen].min() >= t_dep - 1e-9


def test_other_bodies_launch_from_the_scenario_only():
    """DW-4 L9 (user, 16 December 2026): no Player key for the other bodies' launches: a live launch is always the
    ownship's (appended to ship.launches, its RVs "ship/RV#k"); an enemy ship's launches are the scenario's (engine
    only), unchanged by a live launch and taking no round of the ownship's cells."""
    import copy
    from truth import cells as cl, live_events as le
    sc = _scenario()
    enemy = next(o for o in sc["objects"] if o.get("launches"))
    before = copy.deepcopy(enemy["launches"])
    s2 = le.apply(sc, le.event(1, "launch", 100.0, 101.0, {"n": 2, "target": "OBJ-1", "t_auth_s": 100.0}))
    assert next(o for o in s2["objects"] if o["id"] == enemy["id"])["launches"] == before
    assert len(s2["ship"].get("launches", [])) == len(sc["ship"].get("launches", [])) + 1
    no_own = dict(sc, ship=dict(sc["ship"], launches=[]))          # (the enemy's launches alone)
    assert cl.rounds_left(cl.state_at(no_own)) == cl.rounds_left(cl.build(sc["ship"]["cells"]))
    tr = TruthStream(sc)
    tr.advance_to(tr.duration)
    assert any(i.startswith(enemy["id"] + "/RV#") for i in tr.truth().ids)

def test_warm_up_compiles_the_propagation_kernels():
    """RTT-1 task 2: the warm-up at load goes through every kernel of the propagation, serial and parallel (no
    compilation left for the play); a second call does nothing."""
    import pytest
    from truth import fast, stream
    if not fast.USE_NUMBA:
        pytest.skip("numba off: nothing to compile")
    stream.warm_up(force=True)
    for name in ("gravity", "gravity_par", "rk4_step", "rv_control_all", "rv_control_par", "thrust_attitude_all",
                 "thrust_attitude_par", "pn_command", "pn_update_all", "impacts", "fleet_step_all", "quats_of",
                 "grid_at3", "pointing"):
        assert getattr(fast, name).signatures, name
    assert stream.warm_up() == 0.0


def test_worker_keeps_the_lead_and_stops():
    """RTT-1 task 3: the worker keeps the record sim.stream.lead_s ahead of the played instant (not more than one
    chunk beyond), follows the played instant, no lag once there, stops cleanly; run to the end through it, the
    truth equals propagate()'s to the bit."""
    import time
    sc = _scenario()
    ref = prop.propagate(sc)
    w = StreamWorker(TruthStream(sc)).start()
    try:
        def wait_for(cond, timeout=30.0):
            t0 = time.perf_counter()
            while not cond():
                assert time.perf_counter() - t0 < timeout and w.error is None
                time.sleep(0.01)
        wait_for(lambda: w.stream.t_avail >= w.lead_s - 1e-9)
        time.sleep(0.1)
        assert w.stream.t_avail <= w.lead_s + w.chunk_s + 1e-9 and not w.lag
        w.set_play(100.0)
        wait_for(lambda: w.stream.t_avail >= 110.0 - 1e-9)
        assert not w.lag
        w.seek(50.0)
        assert w.stream.epoch == 1
        wait_for(lambda: w.stream.t_avail >= 60.0 - 1e-9)
        w.set_play(w.stream.duration)
        wait_for(lambda: w.stream.done)
    finally:
        w.stop()
    assert not w.alive and w.error is None
    _same(w.stream.truth(), ref)


def test_geometry_block_by_block_equals_whole():
    """RTT-1 task 4: the geometry computed for each new block of records (1 s) as the stream advances equals the
    geometry of the whole record computed at once (the journal's), field by field; a seek back drops the geometry
    after the checkpoint and computes it again."""
    import dataclasses
    from truth import geometry as geo
    sc = _scenario()
    whole = geo.geometry(sc, prop.propagate(sc))
    st = TruthStream(sc, with_geometry=True)
    t, seeked = 0.0, False
    while not st.done:
        t += 1.0
        st.advance_to(t)
        if t == 200.0 and not seeked:
            st.seek(77.0)
            t, seeked = 77.0, True
    g = st.geometry()
    for f in dataclasses.fields(whole):
        a, b = getattr(g, f.name), getattr(whole, f.name)
        if isinstance(b, np.ndarray):
            assert a.shape == b.shape and np.array_equal(a, b, equal_nan=True), f.name
        else:
            assert a == b, f.name


def test_stream_surfaces_equal_the_whole_table():
    """RTT-1 task 5: the surfaces table made from the stream's geometry as it grows (seek back included) gives the
    same rows as the table of the whole run (sim/radar_run._surfaces_at_fn) at every sample."""
    from sim import radar_run as rr
    sc = _scenario()
    whole = rr._surfaces_at_fn(sc, prop.propagate(sc))
    st = TruthStream(sc, with_geometry=True)
    srf = rr.StreamSurfaces(st)
    t, seeked = 0.0, False
    while not st.done:
        t += 1.0
        st.advance_to(t)
        srf.update()
        if t == 150.0 and not seeked:
            st.seek(40.0)
            t, seeked = 40.0, True
    srf.update()
    assert len(srf.table) == int(st.duration) + 1
    for k in range(len(srf.table)):
        assert srf.at(float(k)) == whole(float(k)), k


def test_read_guard_past_the_record():
    """RTT-1 task 6: an incomplete truth (a stream's) is read up to its last record (states, attitudes) and
    strictly before it for a read over the step that starts there (the ship's rate); past it the readers raise
    TruthAhead, or bound the instant in the clamp mode; a complete truth (propagate, a stream at its end) reads as
    before."""
    import pytest
    from truth import geometry as geo
    sc = _scenario()
    st = TruthStream(sc)
    st.advance_to(100.0)
    tr = st.truth()
    last = float(tr.t_s[-1])
    assert not tr.complete and last > 100.0
    geo.states_at(tr, last)
    tr.attitude("ship", last)
    geo.ship_rate_dps(tr, last - 0.5)
    for read in (lambda: geo.states_at(tr, last + 0.5), lambda: geo.ship_rate_dps(tr, last),
                 lambda: tr.attitude("ship", last + 1.0), lambda: geo.ship_states_many(tr, np.array([10.0, last + 1.0]))):
        with pytest.raises(prop.TruthAhead):
            read()
    try:
        prop.AHEAD_MODE = "clamp"
        r, _v = geo.states_at(tr, last + 5.0)
        r0, _v0 = geo.states_at(tr, last - 1e-6)                # (bounded just before the last record)
        assert np.array_equal(r, r0, equal_nan=True)
    finally:
        prop.AHEAD_MODE = "raise"
    assert st.ensure(last) and st.truth().t_s[-1] > last
    st.advance_to(st.duration)
    full = st.truth()
    assert full.complete
    geo.states_at(full, float(full.t_s[-1]))
    geo.states_at(prop.propagate(sc), float(full.t_s[-1]))


def test_shared_record_read_from_another_process():
    """RTT-1 task 7: the stream's record and geometry moved into shared memory; another process maps them and sees
    the same record so far (header, positions, attitudes, geometry), then the whole run; the stream gives the same
    truth as propagate() through the shared arrays."""
    import multiprocessing as mp
    from truth import shared
    sc = _scenario()
    ref = prop.propagate(sc)
    st = TruthStream(sc, with_geometry=True)
    rec = shared.SharedRecord(st)
    try:
        st.advance_to(250.0)
        with mp.get_context("spawn").Pool(1) as pool:
            seen = pool.apply(shared.probe, (rec.spec(),))
            tr, g = st.truth(), st.geometry()
            assert seen["header"]["j_log"] == len(tr.t_s) and not seen["complete"]
            assert seen["t_last"] == float(tr.t_s[-1])
            assert seen["r_sum"] == float(np.nansum(tr.r_km)) and seen["q_sum"] == float(np.nansum(tr.att_q))
            assert seen["geo_n"] == len(g.t_s) and seen["range_sum"] == float(np.nansum(g.range_km))
            st.advance_to(st.duration)
            seen = pool.apply(shared.probe, (rec.spec(),))
            assert seen["complete"] and seen["t_last"] == float(ref.t_s[-1])
        _same(st.truth(), ref)
    finally:
        rec.close()


def test_world_on_the_stream_answers_as_the_journal(tmp_path, monkeypatch):
    """RTT-3: the radar's world on a truth stream (sim.radar_run.StreamWorld, prepare(stream=True), no journal)
    answers the radar exactly as the world on the journal: navigation messages, oracle answers to looks pointed at
    the bodies (RCS drawn with the session seed; the journal's oracle given the geometry in double precision: the
    journal keeps it in float32, the stream's is not rounded), surfaces and the mission at t, the record advanced
    only as far as needed; after a seek back the same answers; the play let advance only as far as the record allows (TRUTH LAG)
    and as far as asked once the worker caught up."""
    import json
    import shutil
    import time
    from radar.estimate import rules
    from radar.loop.interface import Look
    from sim import radar_run as rr
    from truth import geometry as geo
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: {"sectors": [], "verdict": {"state": "OK"},
                                                                    "planner": {"kind": kind}})
    wp = str(tmp_path / "TEST_MOON_RV_ATTACK.json")
    shutil.copy(os.path.join(APP, "scenarios", "TEST_MOON_RV_ATTACK.json"), wp)
    a = rr.prepare(wp, model="light_online")
    a.oracle.g = geo.geometry(a.oracle.sc, a.oracle.truth)          # (not the journal's float32 geometry)
    b = rr.prepare(wp, model="light_online", stream=True)
    w = b.world
    assert a.world is None and w is not None and not w.truth.complete and b.duration_s == a.duration_s
    assert w.stream.t_avail < 0.1 * a.duration_s                    # (only the lead computed at the start)
    ma, mb = rr.mission_at_fn(a, deep=False), rr.mission_at_fn(b, deep=False)

    def looks(t):
        tr = a.oracle.truth
        r, _v = geo.states_at(tr, t)
        m = geo._ship_m(tr, t)
        out = []
        for j in range(1, len(tr.ids)):
            if np.all(np.isfinite(r[j])):
                d = m.T @ (r[j] - r[0])
                out.append(Look(look_id=len(out), t_s=float(t), face=len(out) % 4, band="S",
                                dir_ship=tuple(float(x) for x in d / np.linalg.norm(d)), freq_ghz=2.8, pol="V",
                                waveform="W", hpbw_deg=3.0))
        return out

    def same_at(t):
        w.ensure(t)
        assert w.readable_to >= t - 1e-9
        assert a.inputs.nav(t) == b.inputs.nav(t)
        assert a.inputs.surfaces_at(t) == b.inputs.surfaces_at(t)
        lks = looks(t)
        assert a.inputs.oracle_many(lks) == b.inputs.oracle_many(lks)
        return len(lks)

    seen = sum(same_at(float(t)) for t in np.arange(0.0, a.duration_s - 1.0, 13.7))
    assert seen > 0
    for t in (0.0, 0.5 * a.duration_s):
        assert json.dumps(ma(t), default=str, sort_keys=True) == json.dumps(mb(t), default=str, sort_keys=True)
    w.seek(40.0)                                                    # (back: the stream's checkpoint before 40 s)
    assert w.stream.t_avail < 0.5 * a.duration_s
    for t in (40.0, 61.3):
        same_at(t)
    w.start_worker()
    try:
        got = w.allow(a.duration_s)
        assert got < a.duration_s and w.lag
        t_go = min(120.0, a.duration_s - 5.0)
        t0 = time.time()
        while w.allow(t_go) < t_go and time.time() - t0 < 60.0:
            time.sleep(0.01)
        assert w.allow(t_go) == t_go and not w.lag
    finally:
        w.stop()


def test_view_follows_a_live_record():
    """RTT-4: the Player's view on the record of a stream that grows (the display's look-ahead record): shown while
    incomplete (the slider the scenario's length, the run not over), every frame drawn in the global and the ship
    view without a read past the record (AHEAD_MODE raise), its growth taken with the scene and the instant kept and
    the farthest range never shrinking; complete, the run's own end again."""
    from test_sim import _qt
    app = _qt()                                                     # (kept: the views need it alive)
    from ui.common.sim_view import SimView
    sc = _scenario()
    dur = float(sc["meta"]["duration_s"])
    st = TruthStream(sc, with_geometry=True)
    st.advance_to(60.0)
    v = SimView()
    v.show_run(sc, st.truth(), st.geometry(), "truth (live)")
    assert not v._run_complete() and v.duration() == dur and v.span() == dur

    def frames(ts):
        for view in ("global", "ship"):
            v.set_view(view)
            for t in ts:
                v.set_time(float(t))
    frames((0.0, 25.0, 55.0))
    r_far = v._r_far
    st.advance_to(0.6 * dur)
    v.set_time(40.0)
    v.grow_run(st.truth(), st.geometry())
    assert v.t == 40.0 and v._r_far >= r_far
    frames((40.0, 0.5 * dur))
    st.advance_to(dur)
    v.grow_run(st.truth(), st.geometry())
    assert v._run_complete() and v.duration() == min(dur, float(st.truth().t_s[-1]))
    frames((v.duration(),))
    v.plotter.close()
    assert app is not None


# ---------------------------------------------------------------------- RTT-5a: the ownship's live events
def _impulse(eid=1, t=150.0):
    from truth import live_events as le
    return le.event(eid, "manoeuvre", t, t, {"type": "impulse", "dv_mps": [3.0, -1.0, 0.5], "frame": "pnr"})


def _waypoint(eid=2, t=170.0):
    from truth import live_events as le
    return le.event(eid, "attitude", t, t, {"rate_dps": 5.0,
                                            "attitude": {"type": "fixed", "frame": "orbital", "yaw_deg": 40.0,
                                                         "pitch_deg": -10.0, "roll_deg": 15.0}})


def test_live_events_keep_the_past_and_equal_the_scenario_holding_them():
    """RTT-5a (A13 1-2, B test 5): an impulse then an attitude waypoint injected while the stream runs ahead of them:
    the record before each event unchanged to the bit, the run to the end the run of the scenario holding both from
    the start (to the bit), epoch bumped at each injection."""
    from truth import live_events as le
    sc = _scenario()
    st = TruthStream(sc)
    st.advance_to(220.0)
    before = st.truth()
    t_ref, r_ref, q_ref = before.t_s.copy(), before.r_km.copy(), before.att_q.copy()
    ev1, ev2 = _impulse(), _waypoint()
    got = st.inject(ev1)
    assert st.epoch == 1 and got >= 220.0 - 1e-9
    st.inject(ev2)
    assert st.epoch == 2 and [e["id"] for e in st.events] == [1, 2]
    tr = st.truth()
    j = int(np.searchsorted(t_ref, ev1["t_s"], side="right"))          # records at or before the first event
    assert np.array_equal(tr.t_s[:j], t_ref[:j])
    assert np.array_equal(tr.r_km[:j], r_ref[:j], equal_nan=True)
    assert np.array_equal(tr.att_q[:j], q_ref[:j], equal_nan=True)
    assert not np.array_equal(tr.r_km[j:len(t_ref)], r_ref[j:], equal_nan=True)   # the impulse moved the ship
    st.advance_to(st.duration)
    _same(st.truth(), prop.propagate(le.apply_all(sc, [ev1, ev2])))


def test_live_event_dropped_by_a_seek_back_or_cancelled():
    """RTT-5a (A13 4, B11): a seek back before a live event drops it, a cancel removes one not played yet; both
    end on propagate() of the scenario without them (to the bit)."""
    sc = _scenario()
    ref = prop.propagate(sc)
    st = TruthStream(sc)
    st.advance_to(200.0)
    st.inject(_impulse())
    st.seek(100.0)
    assert st.events == []
    st.seek(st.duration)
    _same(st.truth(), ref)
    st2 = TruthStream(sc)
    st2.advance_to(120.0)
    st2.inject(_waypoint(t=170.0))
    st2.cancel(2)
    assert st2.events == []
    st2.seek(st2.duration)
    _same(st2.truth(), ref)


def test_live_event_checks():
    """RTT-5a (B1, B4, B7 option c, B8): the events refused, with their reason; no bound on a burn's acceleration."""
    from truth import live_events as le
    sc = _scenario()
    burn = {"type": "burn", "duration_s": 20.0, "accel_mps2": [0.0, 0.0, 200.0], "frame": "pnr"}
    assert le.check(sc, le.event(1, "manoeuvre", 100.0, 100.0, burn)) == []
    sc2 = le.apply(sc, le.event(1, "manoeuvre", 100.0, 100.0, burn))
    assert "overlaps" in le.check(sc2, le.event(2, "manoeuvre", 110.0, 110.0, burn))[0]
    assert le.check(sc2, le.event(2, "manoeuvre", 120.0, 120.0, burn)) == []
    pn = {"type": "pn", "t_s": 0.0}
    assert le.check(sc, le.event(3, "manoeuvre", 100.0, 100.0, pn))
    aim = {"rate_dps": 5.0, "attitude": {"type": "target", "id": "ship"}}
    assert le.check(sc, le.event(4, "attitude", 100.0, 100.0, aim))
    fast_wp = {"rate_dps": 1e3, "attitude": {"type": "prograde"}}
    assert le.check(sc, le.event(5, "attitude", 100.0, 100.0, fast_wp))
    assert le.check(sc, le.event(6, "attitude", 0.0, 0.0, {"rate_dps": 5.0, "attitude": {"type": "prograde"}}))
    assert abs(le.effective_t(10.03, 12.2, 0.1) - 12.2) < 1e-9          # V7: the engine's horizon, on a step
    assert abs(le.effective_t(13.04, 12.2, 0.1) - 13.1) < 1e-9          # an asked instant later: its step


def test_live_manoeuvre_from_a_node_draft_edited():
    """RTT-5a2 (N4, N5, N8): a node draft back to an event (zero vector refused), passing the checks; an event edited
    (cancelled, the new one added) ends on the run of the scenario holding the new one alone (to the bit)."""
    import pytest
    from truth import live_events as le
    sc = _scenario()
    m = le.draft({"type": "burn", "frame": "pnr"}, 150.0)
    with pytest.raises(ValueError):
        le.from_draft(m)                                  # (N4: a zero vector)
    m["accel_mps2"] = [0.5, 0.0, -0.2]                    # (as the node's handles leave it)
    m["t_s"] = 160.0                                      # (its ring dragged)
    t_req, item = le.from_draft(m)
    assert t_req == 160.0 and item == {"type": "burn", "frame": "pnr", "accel_mps2": [0.5, 0.0, -0.2],
                                       "duration_s": 10.0}
    assert le.draft(item, t_req) == m                     # (the round trip: the dialog's boxes and the node agree)
    old, new = _impulse(), le.event(3, "manoeuvre", t_req, t_req, item)
    assert le.check(sc, new) == []
    st = TruthStream(sc)
    st.advance_to(140.0)
    st.inject(old)
    st.cancel(old["id"])                                  # (N5: Apply on an edited event)
    st.inject(new)
    assert [e["id"] for e in st.events] == [3]
    st.advance_to(st.duration)
    _same(st.truth(), prop.propagate(le.apply_all(sc, [new])))


def test_scenario_manoeuvres_removed_cut_short_or_replaced_live():
    """RTT-5a3 (M4-M7, M9): the lines of the run (the scenario's own and the live ones); the scenario's burn taken away
    before it starts, replaced by a live impulse, cut short while under way: each run equal to the bit to the scenario
    written that way; a seek back before a removal drops it; the removals refused (executed, not the item named, gone
    already)."""
    import copy
    import pytest
    from truth import live_events as le
    sc = _scenario()
    keys = [ln["key"] for ln in le.lines(sc, [])]
    assert keys == ["plan:attitude:0", "plan:manoeuvres:0"]
    burn = le.lines(sc, [])[1]
    assert burn["end_s"] == 256.0 and burn["item"]["type"] == "burn"
    no_burn = copy.deepcopy(sc)
    no_burn["ship"]["manoeuvres"] = []
    # taken away before it starts, then replaced by a live impulse (M5)
    st = TruthStream(sc)
    st.advance_to(200.0)
    before = st.truth()
    t_ref, r_ref = before.t_s.copy(), before.r_km.copy()
    rm = le.remove_event(1, burn, 250.0)
    assert le.check_remove(sc, [], rm) == []
    st.inject(rm)
    j = int(np.searchsorted(t_ref, 250.0, side="right"))
    assert np.array_equal(st.truth().r_km[:j], r_ref[:j], equal_nan=True)   # (the record before it unchanged)
    imp = _impulse(eid=2, t=260.0)
    st.inject(imp)
    assert [ln["key"] for ln in le.lines(sc, st.events)] == ["plan:attitude:0", "live:2"]
    st.advance_to(st.duration)
    _same(st.truth(), prop.propagate(le.apply(no_burn, imp)))
    # cut short while under way (M4 as amended)
    st2 = TruthStream(sc)
    st2.advance_to(255.0)
    cut = le.remove_event(1, burn, 253.0)
    assert le.check_remove(sc, [], cut) == []
    st2.inject(cut)
    ln = next(x for x in le.lines(sc, st2.events) if x["key"] == "plan:manoeuvres:0")
    assert ln["end_s"] == 253.0
    st2.advance_to(st2.duration)
    short = copy.deepcopy(sc)
    short["ship"]["manoeuvres"][0]["duration_s"] = 3.0
    _same(st2.truth(), prop.propagate(short))
    # a seek back before the removal drops it
    st3 = TruthStream(sc)
    st3.advance_to(200.0)
    st3.inject(le.remove_event(1, burn, 250.0))
    st3.seek(150.0)
    assert st3.events == []
    st3.seek(st3.duration)
    _same(st3.truth(), prop.propagate(sc))
    # refusals (M4, M6)
    wp0 = le.lines(sc, [])[0]
    assert "already executed" in le.check_remove(sc, [], le.remove_event(1, wp0, 10.0))[0]
    assert "already executed" in le.check_remove(sc, [], le.remove_event(1, burn, 257.0))[0]
    wrong = le.remove_event(1, burn, 250.0)
    wrong["item"]["t_s"] = 240.0
    assert "not the one named" in le.check_remove(sc, [], wrong)[0]
    wrong = le.remove_event(1, burn, 250.0)
    wrong["item"]["type"] = "impulse"
    assert "not the one named" in le.check_remove(sc, [], wrong)[0]
    assert "no item" in le.check_remove(sc, [rm], le.remove_event(3, burn, 250.0))[0]
    with pytest.raises(ValueError):
        TruthStream(sc).inject(le.remove_event(1, burn, 257.0))


def test_world_with_live_events_answers_as_the_scenario_holding_them(tmp_path, monkeypatch):
    """RTT-5a (A13 3, played = headless): the radar's world on a stream given two live events during the play (the
    engine at 140 s, the events at 150 and 170 s) answers the radar exactly as the world of a work file whose scenario
    holds them from the start (what the headless run replays, sim/radar_run.run with the operator actions):
    navigation messages, surfaces and oracle answers before and after the events; the operator log keeps them as
    truth actions (file version 3) that the engine's replay passes over."""
    import shutil
    from radar.estimate import rules
    from radar.loop import operator as lop
    from radar.loop.interface import Look
    from sim import radar_run as rr
    from truth import geometry as geo
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: {"sectors": [], "verdict": {"state": "OK"},
                                                                    "planner": {"kind": kind}})
    wp = str(tmp_path / "TEST_MOON_RV_ATTACK.json")
    shutil.copy(os.path.join(APP, "scenarios", "TEST_MOON_RV_ATTACK.json"), wp)
    b = rr.prepare(wp, model="light_online", stream=True)
    w = b.world
    w.ensure(140.0)
    evs = [_impulse(t=150.0), _waypoint(t=170.0)]
    for ev in evs:
        w.stream.inject(ev)
    w._view()
    doc = document.load(wp)
    doc.scenario = w.stream.sc
    wp2 = str(tmp_path / "held.json")
    document.save(wp2, doc, check=False)
    c = rr.prepare(wp2, model="light_online", stream=True)

    def looks(t):
        tr = c.world.truth
        r, _v = geo.states_at(tr, t)
        m = geo._ship_m(tr, t)
        out = []
        for j in range(1, len(tr.ids)):
            if np.all(np.isfinite(r[j])):
                d = m.T @ (r[j] - r[0])
                out.append(Look(look_id=len(out), t_s=float(t), face=len(out) % 4, band="S",
                                dir_ship=tuple(float(x) for x in d / np.linalg.norm(d)), freq_ghz=2.8, pol="V",
                                waveform="W", hpbw_deg=3.0))
        return out

    seen = 0
    for t in np.arange(100.0, 320.0, 7.3):
        w.ensure(float(t))
        c.world.ensure(float(t))
        assert b.inputs.nav(t) == c.inputs.nav(t), t
        assert b.inputs.surfaces_at(t) == c.inputs.surfaces_at(t), t
        lks = looks(float(t))
        assert b.inputs.oracle_many(lks) == c.inputs.oracle_many(lks), t
        seen += len(lks)
    assert seen > 0
    log = lop.OperatorLog()
    for ev in evs:
        log.record_event(ev)
    p = str(tmp_path / "ops.json")
    log.save(p)
    back = lop.OperatorLog.load(p)
    assert back.events() == evs and back.next_at(0.0) is None
    assert back.apply_due(type("E", (), {"t": 1e9})()) == []
    back.truncate(160.0)
    assert [e["id"] for e in back.events()] == [1]
