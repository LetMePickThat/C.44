"""6.4-DI DI-4d1: track file, virtual volume of a track and its cost (radar/track/trackfile.py), on track files written by the
test (never a reference of the radar's performance: regression detection only)."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from infra import mission as md  # noqa: E402
from radar.rf import radar_model as rm  # noqa: E402
from cms import threat as th  # noqa: E402
from radar.track import trackfile as tf  # noqa: E402
from radar.track import tracking as trk  # noqa: E402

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


def test_peak_holds_only_the_remaining_reserve_with_a_track_file():
    """DI-4j (user, 9 December 2026, option b): with a track file, a volume's peak holds max(0, n_targets_peak - live
    tracks born in it); a track cut by the admission (_cut) gives its place back; the fast estimate does the same."""
    from radar.estimate import cost_estimate as ce
    secs = [_cap_sector(n_targets_peak=3), _cap_sector(id="S03", n_targets_peak=1)]
    doc = {"format": tf.FORMAT, "t_s": 0.0, "tracks": [_track(id="A", origin_volume="S02"),
                                                       _track(id="B", origin_volume="S02"),
                                                       _track(id="C", origin_volume="S02", _cut="lack"),
                                                       _track(id="D", origin_volume="S03"),
                                                       _track(id="E", origin_volume="S03")]}
    assert md.live_tracks_by_origin(doc) == {"S02": 2.0, "S03": 2.0}
    m = {"global": {}, "sectors": [dict(s) for s in secs], "_track_file": doc}
    md.normalise_tracking(m)
    assert m["sectors"][0]["tracking"][0]["n_targets"] == pytest.approx(1.0)      # 3 - 2 live (C cut)
    assert m["sectors"][1]["tracking"] == []                                     # 1 - 2 -> no reserve left
    assert m["sectors"][0]["n_targets_peak"] == 3                                # the operator's value untouched
    plain = {"global": {}, "sectors": [dict(s) for s in secs]}
    md.normalise_tracking(plain)
    assert plain["sectors"][0]["tracking"][0]["n_targets"] == pytest.approx(3.0)  # no file: the whole peak
    fast = ce._with_peak([dict(s) for s in secs], doc)
    assert fast[0]["tracking"][0]["n_targets"] == pytest.approx(1.0) and fast[1]["tracking"] == []
    assert ce._with_peak([dict(s) for s in secs])[0]["tracking"][0]["n_targets"] == pytest.approx(3.0)


def test_budget_with_a_track_file():
    """The tracks of a track file add their loads to their faces; a track beyond the domain of interest is dropped
    (a track file written by the test, not a reference of the radar's performance)."""
    from radar.plan import optimizer as mo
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
    from radar.plan import scheduler as sch
    res2 = dict(res, tracking=withf)
    cls = [c for c in sch._classes(near["face"], m, res2)["Ku"] if c.label.startswith("track ")]
    assert len(cls) == 1 and cls[0].kind == "update" and cls[0].prio[0] == 3 and cls[0].prio < (3, 1)
    assert cls[0].period == pytest.approx(near["period_s"]) and cls[0].rho == pytest.approx(near["tk"])
    assert not [c for k in range(4) if k != near["face"] for c in sch._classes(k, m, res2)["Ku"]
                if c.label.startswith("track ")]
    out = sch.schedule(m, res2)
    assert str(near["face"]) in out["faces"]


# ----------------------------------------------------------------------------- DI-4e: the exact slice
def _row(id_, level, face=0, e=0.0, tk=0.1, cps=1.0, designated=False, kept=True, why=None):
    return {"id": id_, "level": level, "face": face, "e": e, "tk": tk, "cost_per_threat": cps,
            "designated": designated, "kept": kept, "cut_reason": why}


def test_admission_order_and_lack_of_resources():
    """DI-3c: protected first, then the higher level, then the lower cost / S; what the plan leaves is taken first;
    beyond it a protected track (or any with realloc_mode PRIO_TRACK) degrades the search, the others are cut."""
    from radar.track import exact_slice as xs
    plan = {"global": {"face_elec_avail_kW": 1000.0},
            "tracking": {"faces": {str(k): {"total_energy": 0.0, "total_ku_time": 0.5, "cap_MW": 10.0}
                                   for k in range(4)}}}
    m = {"global": {"load_ceiling": 0.8}, "sectors": []}
    rows = [_row("low", 2, tk=0.2, cps=1.0), _row("high", 7, tk=0.2, cps=5.0), _row("cheap2", 2, tk=0.05, cps=0.1),
            _row("prot", 3, tk=0.35, designated=True), _row("gone", 5, kept=False, why=th.OUT_OF_DOMAIN)]
    adm = {a["id"]: a for a in xs.admit(rows, plan, m)}
    order = [a["id"] for a in xs.admit(rows, plan, m) if a["id"] != "gone"]
    assert order == ["prot", "high", "cheap2", "low"]
    assert adm["prot"]["admitted"] and adm["prot"]["reason"].startswith("protected")   # 0.5 + 0.35 > 0.8
    assert not adm["high"]["admitted"] and adm["high"]["reason"] == xs.LACK
    assert not adm["low"]["admitted"] and not adm["gone"]["admitted"] and adm["gone"]["reason"] == th.OUT_OF_DOMAIN
    m2 = {"global": {"load_ceiling": 0.8, "realloc_mode": "PRIO_TRACK"}, "sectors": []}
    adm2 = {a["id"]: a for a in xs.admit(rows, plan, m2)}
    assert adm2["high"]["admitted"] and "PRIO_TRACK" in adm2["high"]["reason"]


def test_exact_slice_end_to_end():
    """The slice of a track file written by the test: the plan in force, the admission, the search planned again
    under the tracks and the complete verdict with a row per track (test inputs, not a reference)."""
    import math as _m
    from radar.track import exact_slice as xs
    m = {"global": {}, "sectors": [_cap_sector(n_targets_peak=1)]}
    u = (_m.cos(_m.radians(20)) * _m.cos(_m.radians(90)), _m.cos(_m.radians(20)) * _m.sin(_m.radians(90)),
         _m.sin(_m.radians(20)))
    doc = {"format": tf.FORMAT, "t_s": 100.0, "tracks": [
        {"id": "IN", "origin_volume": "S02", "r_km": [300 * x for x in u], "v_kmps": [-5 * x for x in u],
         "class_probs": {"KKV": 1.0}, "identity": "hostile"},
        {"id": "BELOW", "origin_volume": "S02", "r_km": [0.0, 0.0, -400.0], "v_kmps": [0.0, 0.0, 1.0],
         "class_probs": {"DEBRIS": 1.0}}]}
    out = xs.exact_slice(m, doc, workers=1)
    adm = {a["id"]: a for a in out["admission"]}
    assert adm["IN"]["admitted"] and adm["IN"]["reason"] == "unused resources"
    assert not adm["BELOW"]["admitted"] and adm["BELOW"]["reason"].startswith("unreachable")
    rows = {r["object"].split()[1]: r for r in out["verdict"]["constraints"] if r["object"].startswith("track ")
            and r["quantity"] == "track held"}
    assert rows["IN"]["state"] == "OK" and rows["BELOW"]["state"] == "ALERT"
    tr = {t["id"]: t for t in out["tracks"]}
    k = str(tr["IN"]["face"])
    assert out["result"]["tracking"]["faces"][k]["track_file_ku_time"] == pytest.approx(tr["IN"]["tk"])
    dem = [d for d in out["result"]["power_allocation"]["rule"]["demands"] if d["label"] == "track IN"]
    lv = tr["IN"]["level"]
    assert th.protected(lv)                                        # a closing hostile KKV: protected, may degrade
    assert len(dem) == 1 and dem[0]["tier"] == f"P3 track L{lv}" and out["tracks_partly_served"] == []
    assert "_track_file" not in m                                  # the caller's mission untouched


def test_track_tiers_of_the_allocation():
    from radar.plan import allocation as al
    n = th.n_levels()
    assert al.tier_name((3, -1 - 7)) == "P3 track L7"
    assert al.tier_name((4, al.TRACK_AFTER_SEARCH + n - 1 - 2)) == "P4' track L2 (after the search)"
    assert (3, -1 - 9) < (3, -1 - 2) < (3, 0) and (4, 2) < (4, al.TRACK_AFTER_SEARCH) < (5, 0)


# ----------------------------------------------------------------------------- DI-4f: the fast estimate
def test_fast_track_cost_follows_the_exact_one():
    """The fast estimate of a track (the exact update with the T_sys of its direction and the volume's jammer, on a
    grid rounded up, the filter state on a range rounded down) stays at or above the exact cost of the slice and close
    to it; measured 1.00-1.21 on eight cases of mission_example (9 December 2026), +1 .. +13 % on S02 from 100 to
    500 km at L0 / L6 / L9 after SINC-d (10 December 2026)."""
    from radar.estimate import cost_estimate as ce
    m = md.load_mission(MISSION)
    origin = m["sectors"][0]
    pw = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
    t = _track()
    x = tf.track_cost(t, origin, trk.KU_REF_GHZ, pw, -90.0, 90.0, None, level=6)
    f = ce.fast_track_cost(t, origin, 6, pw)
    assert f["reachable"] and f["face"] == x["face"] and f["level_served"] == x["level_served"]
    assert 0.99 <= f["cost"] / x["cost"] <= 1.3
    g = ce.fast_track_cost(dict(t, r_km=[v * 1.004 for v in t["r_km"]]), origin, 6, pw)
    assert g["cost"] == pytest.approx(f["cost"], rel=0.05)            # a neighbouring cell of the table
    assert not ce.fast_track_cost(_track(r_km=[0.0, 0.0, -900.0]), origin, 6, pw)["reachable"]


def test_track_file_in_the_fast_estimate():
    """The tracks of a track file in the fast estimate's allocation: the same levels, cut-offs and tiers as the
    exact slice; the volumes with n_targets_peak get their peak bracket."""
    from radar.plan import allocation as al
    from radar.estimate import cost_estimate as ce
    sec = _cap_sector(n_targets_peak=2)
    pk = ce._with_peak([sec])[0]
    assert pk["tracking"][0][md.PEAK_KEY] and "tracking" not in sec          # (a copy)
    u = (0.0, math.cos(math.radians(20)), math.sin(math.radians(20)))
    R = th.di_radius_km(None)
    doc = {"format": tf.FORMAT, "t_s": 0.0, "tracks": [
        {"id": "IN", "origin_volume": "S02", "r_km": [300 * x for x in u], "v_kmps": [-5 * x for x in u],
         "class_probs": {"KKV": 1.0}, "identity": "hostile"},
        {"id": "MILD", "origin_volume": "S02", "r_km": [400 * x for x in u], "v_kmps": [0.1, 0.0, 0.0],
         "class_probs": {"DEBRIS": 1.0}, "identity": "unknown"},
        {"id": "FAR", "origin_volume": "S02", "r_km": [R * 1.1 * x for x in u], "v_kmps": [0.0, 0.0, 0.0],
         "class_probs": {"KKV": 1.0}}]}
    pw = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
    dem, rows = ce.track_file_demands(doc, [pk], {}, pw)
    by = {r["id"]: r for r in rows}
    assert by["FAR"]["cut_reason"] == th.OUT_OF_DOMAIN and by["IN"]["kept"]
    tiers = {d.label: d.tier for d in dem}
    assert tiers["track IN"] == (3, -1 - by["IN"]["level"])                  # protected: may degrade the search
    if by["MILD"]["kept"] and by["MILD"].get("mode") != "tws":          # (a TWS track asks nothing of the allocation)
        assert tiers["track MILD"][0] == 4 and tiers["track MILD"][1] >= al.TRACK_AFTER_SEARCH
    dem2, _ = ce.track_file_demands(doc, [pk], {"realloc_mode": "PRIO_TRACK"}, pw)
    assert all(d.tier[0] == 3 for d in dem2)
