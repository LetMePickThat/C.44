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
