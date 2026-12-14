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
