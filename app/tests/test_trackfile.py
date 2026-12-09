"""6.4-DI DI-4d1: track file, virtual volume of a track and its cost (core/trackfile.py), on track files written by the
test (never a reference of the radar's performance: regression detection only)."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core import mission as md                      # noqa: E402
from core import radar_model as rm                  # noqa: E402
from core import threat as th                       # noqa: E402
from core import trackfile as tf                    # noqa: E402
from core import tracking as trk                    # noqa: E402

MISSION = os.path.join(os.path.dirname(__file__), "missions", "mission_example.json")


def _track(**kw):
    t = {"id": "T1", "origin_volume": "S01", "r_km": [800.0, 100.0, 50.0], "v_kmps": [-3.0, 0.0, 0.0],
         "class_probs": {"KKV": 0.6, "DEBRIS": 0.1, "ST": 0.3}}
    t.update(kw)
    return t


def test_track_file_round_trip_and_validation(tmp_path):
    m = md.load_mission(MISSION)
    doc = {"format": tf.FORMAT, "t_s": 12.5, "tracks": [_track(), _track(id="T2", identity="hostile", level=7)]}
    p = tmp_path / "tracks.json"
    tf.save_tracks(str(p), doc)
    back = tf.load_tracks(str(p))
    assert back == doc and tf.validate_tracks(back, m) == []
    bad = {"format": tf.FORMAT, "t_s": 0.0,
           "tracks": [_track(id="A", r_km=[0.0, 0.0, 0.0]), _track(id="A"), _track(id="B", origin_volume="NOPE"),
                      _track(id="C", class_probs={"UFO": 1.0}), _track(id="D", identity="enemy"),
                      _track(id="E", level=th.n_levels()), _track(id="F", v_kmps=[1.0, 2.0])]}
    errs = " | ".join(tf.validate_tracks(bad, m))
    for word in ("ship's position", "used twice", "NOPE", "UFO", "enemy", "level", "v_kmps"):
        assert word in errs
    assert tf.validate_tracks({"format": "other"}) and tf.validate_tracks({"format": tf.FORMAT, "t_s": 0.0})


def test_sizing_class_is_the_smallest_plausible_rcs():
    f = trk.KU_REF_GHZ
    rcs = {c: rm.TARGETS[c].rcs_at(f) for c in ("KKV", "DEBRIS", "ST")}
    p_min = th.P.get("threat.p_min")
    # DEBRIS below p_min: not plausible, the smallest plausible of KKV / ST sizes the look
    probs = {"KKV": 0.6, "DEBRIS": p_min * 0.5, "ST": 1.0 - 0.6 - p_min * 0.5}
    assert tf.sizing_class(probs, f) == min(("KKV", "ST"), key=rcs.get)
    assert tf.sizing_class({"KKV": 0.5, "DEBRIS": 0.5}, f) == min(("KKV", "DEBRIS"), key=rcs.get)
    assert tf.sizing_class({"ST": 1.0}, f) == "ST"
    with pytest.raises(ValueError):
        tf.sizing_class({"UFO": 1.0}, f)


def test_virtual_volume_of_a_track():
    m = md.load_mission(MISSION)
    origin = m["sectors"][0]
    lp = th.level_params(6)
    t = _track()
    v = tf.virtual_volume(t, origin, lp, trk.KU_REF_GHZ)
    d = tf.direction(t["r_km"])
    assert v["shape"] == "cap" and v["phi0_deg"] == pytest.approx(d["phi_deg"])
    assert v["eps0_deg"] == pytest.approx(d["eps_deg"]) and v["radius_deg"] >= lp.angle_zone_deg / 2.0
    assert "phi_min_deg" not in v and v["target_type"] == tf.sizing_class(t["class_probs"], trk.KU_REF_GHZ)
    b, = v["tracking"]
    assert b["n_targets"] == 1.0 and b["rr_s"] == pytest.approx(lp.period_s)
    assert b["r_min_km"] == b["r_max_km"] == pytest.approx(math.dist(t["r_km"], (0.0, 0.0, 0.0)))
    assert v["range_km"] == origin["range_km"]                    # the origin volume's settings kept


def test_cost_of_a_track_grows_with_its_level():
    """The same track at L6 and at the top level: a shorter period and finer accuracies cost more; a track with no
    face (straight below the ship) is unreachable at no computing cost."""
    m = md.load_mission(MISSION)
    origin = m["sectors"][0]
    pw = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
    args = (origin, trk.KU_REF_GHZ, pw, -90.0, 90.0, m["global"].get("sky"))
    c6 = tf.track_cost(_track(), *args, level=6, mission_global=m["global"])
    c9 = tf.track_cost(_track(), *args, level=th.n_levels() - 1, mission_global=m["global"])
    for c in (c6, c9):
        assert c["reachable"] and c["face"] == 0 and 0.0 < c["cost"] == max(c["e"], c["tk"]) < 1.0
        assert c["e"] > 0.0 and c["tk"] > 0.0
    assert c9["cost"] > c6["cost"] and c9["period_s"] < c6["period_s"]
    low = tf.track_cost(_track(r_km=[0.0, 0.0, -1000.0]), *args, level=6)
    assert not low["reachable"] and low["cost"] == math.inf and low["face"] == -1


# ----------------------------------------------------------------------------- DI-4d2
def _cap_sector(**kw):
    s = {"id": "S02", "shape": "cap", "phi0_deg": 90, "eps0_deg": 20, "radius_deg": 15, "rcs_m2": 0.135,
         "swerling": 1, "range_km": 500, "rr_target_s": 5, "v_close_min_mps": 10000, "v_close_max_mps": 25000}
    s.update(kw)
    return s


def test_former_brackets_migrate_to_the_peak(tmp_path):
    """DI-3f: a mission file with AT range brackets read as n_targets_peak (their sum) at the default peak level, the
    largest p_discrimination and the shortest rr_min_s kept; the derived bracket is never saved."""
    import json
    old = [{"r_min_km": 0, "r_max_km": 200, "n_targets": 3, "rr_s": 2, "angle_zone_deg": 0.2, "range_acc_m": 10,
            "vr_acc_mps": 5, "p_discrimination": 0.9, "rr_min_s": 0.5},
           {"r_min_km": 200, "r_max_km": 500, "n_targets": 2, "rr_s": 4, "angle_zone_deg": 0.3, "range_acc_m": 20,
            "vr_acc_mps": 8, "p_discrimination": 0.95, "rr_min_s": 0.3}]
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"global": {}, "sectors": [_cap_sector(tracking=old)]}), encoding="utf-8")
    m = md.load_mission(str(p))
    sec = m["sectors"][0]
    assert sec["n_targets_peak"] == 5.0 and sec["p_discrimination"] == 0.95 and sec["track_rr_min_s"] == 0.3
    lp = th.level_params(th.P.get("threat.peak_level"))
    b, = sec["tracking"]
    assert b[md.PEAK_KEY] and b["n_targets"] == 5.0 and b["rr_s"] == pytest.approx(lp.period_s)
    assert b["angle_zone_deg"] == pytest.approx(lp.angle_zone_deg) and b["r_max_km"] == 500.0
    assert b["rr_min_s"] == pytest.approx(min(0.3, lp.period_s)) and b["p_discrimination"] == 0.95
    assert md.validate_mission(m) == []
    q = tmp_path / "saved.json"
    md.save_mission_json(str(q), m)
    saved = json.loads(q.read_text(encoding="utf-8"))
    assert saved["sectors"][0]["tracking"] == [] and saved["sectors"][0]["n_targets_peak"] == 5.0
    assert md.load_mission(str(q))["sectors"][0]["tracking"] == sec["tracking"]


def test_peak_bracket_follows_the_level_and_the_count():
    m = {"global": {}, "sectors": [_cap_sector(n_targets_peak=2, peak_level=th.n_levels() - 1),
                                   _cap_sector(id="S03", n_targets_peak=0)]}
    md.normalise_tracking(m)
    top = th.level_params(th.n_levels() - 1)
    assert m["sectors"][0]["tracking"][0]["rr_s"] == pytest.approx(top.period_s)
    assert m["sectors"][1]["tracking"] == []
    bad = _cap_sector(n_targets_peak=-1, peak_level=th.n_levels(), track_rr_min_s=0)
    errs = " | ".join(md.validate_tracking(bad, "S02"))
    assert "n_targets_peak" in errs and "peak_level" in errs and "track_rr_min_s" in errs
    both = _cap_sector(n_targets_peak=1, tracking=[{"r_min_km": 0, "r_max_km": 100, "n_targets": 1, "rr_s": 1,
                                                     "angle_zone_deg": 0.2, "range_acc_m": 10, "vr_acc_mps": 5}])
    assert any("together" in e for e in md.validate_tracking(both, "S02"))


def test_budget_with_a_track_file():
    """The tracks of a track file add their loads to their faces; a track beyond the domain of interest is dropped
    (a track file written by the test, not a reference of the radar's performance)."""
    from core import optimizer as mo
    m = {"global": {}, "sectors": [_cap_sector(n_targets_peak=1)]}
    res = mo.run(m, workers=1)
    assert m["sectors"][0]["tracking"][0][md.PEAK_KEY]           # normalised in place by the run
    import math as _m
    u = (_m.cos(_m.radians(20)) * _m.cos(_m.radians(90)), _m.cos(_m.radians(20)) * _m.sin(_m.radians(90)),
         _m.sin(_m.radians(20)))
    R = th.di_radius_km(m)
    doc = {"format": tf.FORMAT, "t_s": 0.0, "tracks": [
        {"id": "IN", "origin_volume": "S02", "r_km": [300 * x for x in u], "v_kmps": [-5 * x for x in u],
         "class_probs": {"KKV": 1.0}, "identity": "hostile"},
        {"id": "FAR", "origin_volume": "S02", "r_km": [R * 1.2 * x for x in u], "v_kmps": [5 * x for x in u],
         "class_probs": {"KKV": 1.0}, "designated": True}]}
    plain = trk.budget(m, res)
    withf = trk.budget(dict(m, _track_file=doc), res)
    rep = withf["track_file"]
    assert plain["track_file"] is None and rep["n_kept"] == 1 and rep["n_cut"] == 1
    far = next(r for r in rep["tracks"] if r["id"] == "FAR")
    near = next(r for r in rep["tracks"] if r["id"] == "IN")
    assert far["cut_reason"] == th.OUT_OF_DOMAIN and near["kept"] and near["reachable"]
    k = str(near["face"])
    assert near["tk"] > 0.0 and withf["faces"][k]["track_file_ku_time"] == pytest.approx(near["tk"])
    assert withf["faces"][k]["total_ku_time"] == pytest.approx(plain["faces"][k]["total_ku_time"] + near["tk"])
    # DI-4d3: the kept track is a P3 update class of its face, ranked by its level, scheduled with the others
    from core import scheduler as sch
    res2 = dict(res, tracking=withf)
    cls = [c for c in sch._classes(near["face"], m, res2)["Ku"] if c.label.startswith("track ")]
    assert len(cls) == 1 and cls[0].kind == "update" and cls[0].prio[0] == 3 and cls[0].prio < (3, 1)
    assert cls[0].period == pytest.approx(near["period_s"]) and cls[0].rho == pytest.approx(near["tk"])
    assert not [c for k in range(4) if k != near["face"] for c in sch._classes(k, m, res2)["Ku"]
                if c.label.startswith("track ")]
    out = sch.schedule(m, res2)
    assert str(near["face"]) in out["faces"]
