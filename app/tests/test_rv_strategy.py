import contextlib
import math
from types import SimpleNamespace

import numpy as np


def _bare_tm():
    from radar.loop import track as lt
    tm = lt.TrackManager(
        SimpleNamespace(rng=np.random.default_rng(1), q=0.01),
        {"global": {}, "sectors": []},
    )
    tm.secs = {"S01": {}}
    tm.cms_cycle = 10 ** 9
    tm._mode_for = lambda tr, t: "tws"
    tm.link = []
    return tm


def _trk(tid, x, p, t, level=2):
    from radar.loop import track as lt
    return lt.Track(tid, "S01", float(t), np.asarray(x, float), np.asarray(p, float), 5.66e-3,
                    "GENERIC", level, t_assoc=float(t), t_born=float(t))


def test_ort_confirmed_link_change_updates_key_and_event():
    from cms import cms

    c = cms.ProvisionalCMS()
    ch = {"rcs_s": (-8.0, 3.5, 10), "rcs_ku": (-8.0, 3.5, 10), "speed_kmps": 1.0,
          "sigma_speed_kmps": 0.01, "manoeuvre_z": 0.0}
    rp = cms.TrackReport(0, (50.0, 30.0, 0.0), (1.0, 1.0, 0.0), 0.1, {}, 4, ch, 5.0)
    c.ort[0] = ("lnk", 3)
    c.link_own = {0: (3, True, True)}
    c.evaluate(20.0, [rp], [])
    assert c.ort_info(0) == "confirmed (LNK 03)"
    c.link_own = {0: (5, True, True)}
    v = c.evaluate(21.0, [rp], [])
    assert c.ort_state(0) == "confirmed" and v[0].ort_info == "confirmed (LNK 05)"

    tm = _bare_tm()
    x = np.array([100.0, 20.0, 0.0, 1.0, 0.5, 0.0])
    a = _trk(0, x, np.diag([0.25, 0.25, 0.25, 1e-4, 1e-4, 1e-4]), 0.0)
    a.ort, a.ort_info, a.level = True, "confirmed (LNK 03)", cms.ORT_LEVEL
    tm.tracks = {0: a}
    tm.cms.ort[0] = ("lnk", 3)
    tm._schedule = lambda k, kind, pl: None
    tm._set_mode = lambda tr, t0, k, out: None

    def verdict(info):
        fixed = {cms.ORT_CLASS: 1.0}
        return cms.Verdict(cms.ORT_LEVEL, "", math.nan, fixed, "friendly", False, "friendly", False,
                           fixed, True, ort_info=info)

    tm.due_ev = {5: [("level", {0: verdict("confirmed (LNK 03)")})]}
    tm.flush(5)
    assert not [e for e in tm.events if e["event"] == "ORT confirmed"]
    tm.cms.ort[0] = ("lnk", 5)
    tm.due_ev = {6: [("level", {0: verdict("confirmed (LNK 05)")})]}
    tm.flush(6)
    assert [e["why"] for e in tm.events if e["event"] == "ORT confirmed"] == ["confirmed (LNK 05)"]
    tm.due_ev = {7: [("level", {0: verdict("confirmed (LNK 05)")})]}
    tm.flush(7)
    assert len([e for e in tm.events if e["event"] == "ORT confirmed"]) == 1


def test_uplink_drop_for_removed_sender_is_once_and_replayable():
    from sim import datalink as sdl

    sc = {"meta": {"seed": 7}, "ship": {"launches": []},
          "objects": [{"id": "A", "identity": "friendly"}, {"id": "C", "identity": "friendly"}]}
    ts = np.arange(0.0, 6.0)
    r = np.zeros((len(ts), 3, 3))
    v = np.zeros_like(r)
    truth = SimpleNamespace(ids=["ship", "A", "C"], t_s=ts, r_km=r, v_kms=v, complete=True,
                            readable=lambda t, step=False: t, t_appear_s=np.zeros(3),
                            t_impact_s=np.full(3, np.inf))
    src = sdl.UplinkSource(lambda: (sc, truth))
    assert src.messages_to(2.0)
    src.reset(2.0)                                      # seek before the removal is replayed
    sc["objects"] = [o for o in sc["objects"] if o["id"] != "A"]
    rest = src.messages_to(4.0)
    drops = [m for m in rest if m["kind"] == "drop"]
    assert drops == [{"t_s": 3.0, "sender": 1, "kind": "drop"}]
    src.reset(2.0)
    assert src.messages_to(4.0) == rest                  # the same messages after a seek and replay
    assert not [m for m in src.messages_to(5.0) if m["kind"] == "drop"]


def _cell_scenario(launches, with_cells=True):
    ship = {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 0.0,
                       "raan_deg": 0.0, "argp_deg": 0.0, "nu_deg": 0.0}, "launches": launches}
    if with_cells:
        ship["cells"] = {"packs": {"A1-D2": {"type": "RV", "booster": True}}}
    return {"meta": {"epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 100.0},
            "ship": ship, "objects": [{"id": "X", "class": "SHIP", "state": {
                "type": "relative", "range_km": 100.0, "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 0.0}}]}


def test_cells_validation_rejects_excess_scripted_launches():
    from truth import scenario as scn
    sc = _cell_scenario([{"t_s": 10.0, "n": 15, "target": "X"},
                         {"t_s": 20.0, "n": 2, "target": "X"}])
    assert "ship.launches[1]: VLS: 1 round(s) left, 2 asked" in scn.validate(sc)


def test_cells_validation_allows_exact_inventory_and_preparation():
    from truth import cells
    from truth import scenario as scn
    sc = _cell_scenario([{"t_s": 10.0, "n": 16, "target": "X", "t_auth_s": 5.0}])
    assert not [e for e in scn.validate(sc) if "VLS" in e]
    inv = cells.state_at(sc, 5.5)
    assert cells.rounds_left(inv) == 0 and sum(c.preparing for c in inv.values()) == 16
    assert cells.rounds_left(cells.state_at(sc)) == 0
    cancelled = _cell_scenario([{"t_s": 10.0, "n": 99, "target": "X", "cancelled": True}])
    unlimited = _cell_scenario([{"t_s": 10.0, "n": 99, "target": "X"}], with_cells=False)
    assert not [e for e in scn.validate(cancelled) if "VLS" in e]
    assert not [e for e in scn.validate(unlimited) if "VLS" in e]


def test_rv_target_cache_validates_in_place_target_edit():
    from sim.rv_link import RvSource
    la = {"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}}
    sc = {"ship": {"launches": [la]}}
    src = RvSource(lambda: sc)
    assert src._target_track("ship/RV#0") == 7
    la["target"]["id"] = 8
    assert src._target_track("ship/RV#0") == 8


def test_rv_feed_horizon_releases_when_guidance_over():
    from sim.rv_link import RvSource, LEAD_S
    la = {"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}}
    src = RvSource(lambda: {"ship": {"launches": [la]}})
    src.publish(20.0)
    over = {"ship/RV#0": None}
    src.set_rv_over(lambda kid: over[kid])
    assert src.feed_horizon() == 20.0 + LEAD_S
    over["ship/RV#0"] = 25.0
    assert src.feed_horizon() is None
    assert src.engaged(20.0) == {7}                     # the tracker's set is deliberately unchanged


def test_stream_world_rv_over_reads_only_current_state():
    from sim.radar_run import StreamWorld
    sim = SimpleNamespace(idx={"ship/RV#0": 0}, t_impact=np.array([np.nan]), rv_t_sd=np.array([np.nan]),
                          pn_done=np.array([False]), t=12.0)
    sim.rv_record = lambda: (_ for _ in ()).throw(AssertionError("rv_over must not build the whole record"))
    world = StreamWorld.__new__(StreamWorld)
    world.stream = SimpleNamespace(sim=sim)
    world.worker = None
    world._nolock = contextlib.nullcontext()
    assert world.rv_over("ship/RV#0") is None
    assert world.rv_over("ship/RV#9") is None                 # (an unknown id: still in flight)
    sim.pn_done = np.array([True])
    assert world.rv_over("ship/RV#0") == 12.0
    sim.t_impact = np.array([10.0])
    assert world.rv_over("ship/RV#0") == 10.0
    sim.t_impact, sim.pn_done = np.array([np.nan]), np.array([False])
    sim.rv_t_sd = np.array([11.0])
    assert world.rv_over("ship/RV#0") == 11.0
    sim.rv_t_sd = np.array([13.0])                            # (a self-destruct later than the truth's instant: not reached)
    assert world.rv_over("ship/RV#0") is None


def _two_rv_source(targets):
    from sim.rv_link import RvSource
    las = [{"t_s": 5.0 + k, "n": 1, "target": {"source": "track", "id": tid}} for k, tid in enumerate(targets)]
    return RvSource(lambda: {"ship": {"launches": las}})


def test_rv_feed_horizon_holds_while_one_of_two_rvs_flies():
    from sim.rv_link import LEAD_S
    src = _two_rv_source([7, 9])
    src.publish(20.0)
    over = {"ship/RV#0": None, "ship/RV#1": None}
    src.set_rv_over(lambda kid: over[kid])
    assert src.feed_horizon() == 20.0 + LEAD_S
    over["ship/RV#0"] = 25.0                                   # the first is over, the second still flies
    assert src.feed_horizon() == 20.0 + LEAD_S
    assert src.in_flight(20.0) == {9}
    over["ship/RV#1"] = 26.0
    assert src.feed_horizon() is None
    assert src.engaged(20.0) == {7, 9}                         # the tracker's set is unchanged


def test_rv_feed_horizon_two_rvs_on_one_track_counted_per_rv():
    from sim.rv_link import LEAD_S
    src = _two_rv_source([7, 7])
    src.publish(20.0)
    over = {"ship/RV#0": 25.0, "ship/RV#1": None}
    src.set_rv_over(lambda kid: over[kid])
    assert src.feed_horizon() == 20.0 + LEAD_S                 # one RV on the track 7 still needs the feed
    over["ship/RV#1"] = 27.0
    assert src.feed_horizon() is None


def test_rv_feed_horizon_not_yet_launched_rv_does_not_hold():
    from sim.rv_link import LEAD_S
    src = _two_rv_source([7, 9])                               # launches at 5 s and 6 s
    src.publish(5.5)
    over = {"ship/RV#0": 5.4, "ship/RV#1": None}
    src.set_rv_over(lambda kid: over[kid])
    assert src.feed_horizon() is None                          # the second is not launched at the radar's 5.5 s
    src.publish(6.0)
    assert src.feed_horizon() == 6.0 + LEAD_S


def test_rv_feed_horizon_unknown_end_keeps_the_gate():
    from sim.rv_link import LEAD_S
    src = _two_rv_source([7])
    src.publish(20.0)
    src.set_rv_over(lambda kid: None)
    assert src.feed_horizon() == 20.0 + LEAD_S


def _rv_scenario():
    from truth import scenario as scn
    sc = {"meta": {"name": "rv-sd", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 130.0},
          "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 0.0,
                              "raan_deg": 0.0, "argp_deg": 0.0, "nu_deg": 0.0},
                   "launches": [{"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}, "block": "-Y"}]},
          "objects": [{"id": "K1", "class": "SHIP", "state": {
              "type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0, "v_close_mps": 2000.0}}],
          "groups": []}
    return scn.normalise(sc)


def test_self_destruct_existence_between_records():
    from sim import rv_link as rvl
    from truth import geometry as geo
    from truth import propagate as prop
    sim = prop.LiveSim(_rv_scenario())
    k0 = int(sim.rv_rows[0])
    src = rvl.RvSource(lambda: sim.sc)
    sim.set_target_supply(src.supply, src.lost)
    sim.advance_to(6.0)
    src.push([{"t_s": 20.0, "track": 7, "kind": "drop", "merged_into": -1}])
    deadline = 20.0 + rvl.LEAD_S + rvl.LOST_SELFDESTRUCT_S
    sim.advance_to(deadline + 5.0)
    assert not sim.active[k0]
    tr = sim.truth()
    i = tr.ids.index("ship/RV#0")
    sd = float(sim.rv_t_sd[k0])
    valid = np.flatnonzero(np.isfinite(tr.r_km[:, i, 0]) & (tr.t_s <= sd + 1e-9))
    gone = np.flatnonzero(~np.isfinite(tr.r_km[:, i, 0]) & (tr.t_s >= sd - 1e-9))
    assert len(valid) and len(gone)
    t0, t1 = float(tr.t_s[valid[-1]]), float(tr.t_s[gone[0]])
    probe = min(t1, max(sd, 0.5 * (t0 + t1)))
    r_probe, _ = geo.states_at(tr, probe)
    assert np.isnan(r_probe[i, 0]), f"RV still exists after self-destruction at {probe}"
