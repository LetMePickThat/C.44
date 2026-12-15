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
