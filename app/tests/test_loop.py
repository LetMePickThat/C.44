"""Radar in the loop (roadmap step 6.4, Documentation/Radar_in_the_loop_specification.md)."""
import ast
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LOOP = os.path.join(os.path.dirname(HERE), "loop")


def test_loop_never_imports_the_world():
    """6.4-1 b (decisions I4, I5): the radar's package imports nothing of sim/ (the world gives it functions)."""
    bad = []
    for name in sorted(os.listdir(LOOP)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(LOOP, name), encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), name)
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""]
            bad += [f"{name}: {m}" for m in mods if m == "sim" or m.startswith("sim.")]
    assert not bad, bad


def test_interface_types():
    """6.4-1 b: a look checks its fields; an echo carries measurable quantities only (no id, no class)."""
    from dataclasses import fields
    from loop import interface as itf
    assert itf.INTERFACE_VERSION == 1
    lk = itf.Look(look_id=0, t_s=1.5, face=2, band="S", dir_ship=(0.0, 0.6, 0.8), freq_ghz=2.8, pol="V",
                  waveform="W1", hpbw_deg=1.2)
    assert lk.face == 2
    for bad in ({"band": "X"}, {"pol": "C"}, {"face": 4}, {"dir_ship": (0.0, 1.0, 1.0)}, {"freq_ghz": 0.0}):
        kw = dict(look_id=0, t_s=0.0, face=0, band="S", dir_ship=(0.0, 0.0, 1.0), freq_ghz=2.8, pol="V",
                  waveform="W1", hpbw_deg=1.0)
        kw.update(bad)
        with pytest.raises(ValueError):
            itf.Look(**kw)
    names = {f.name for f in fields(itf.Echo)}
    assert not names & {"id", "oid", "object_id", "cls", "class_", "identity", "classes"}
    assert itf.Echo(look_id=0, range_km=10.0, range_rate_mps=-5.0, off_u_deg=0.1, off_v_deg=0.0,
                    rcs_dbsm=-10.0).snr_db is None


def test_plan_select_compare_rebuild(tmp_path):
    """6.4-1 c (I1, I6, I7): the kept calculation at t_nav_s is selected (none, or the mission changed: refused with a
    message); the rebuilt result must equal the kept one (floats within the tolerance, "_" keys left out); the plan is
    cached next to the mission and read back without a new calculation."""
    import copy
    import math
    from loop import plan as lp
    kept = {"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.8}, "load": 0.5, "ok": True}],
            "verdict": {"state": "OK"}, "_computed_local": "06 Dec 18:00"}
    entries = [{"exact": kept, "t_s": 10.0, "mission_sig": "abc", "mission": {"sectors": []}},
               {"exact": {"x": 1}, "t_s": 20.0, "mission_sig": "abc", "mission": {}}]
    assert lp.select(entries, 10.0, "abc") is entries[0]
    with pytest.raises(lp.PlanError, match="no exact calculation kept at t = 30 s"):
        lp.select(entries, 30.0, "abc")
    with pytest.raises(lp.PlanError, match="the mission changed"):
        lp.select(entries, 10.0, "other")
    same = {"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.8 * (1 + 1e-12)}, "load": 0.5, "ok": True,
                         "_plan": object()}], "verdict": {"state": "OK"}}
    assert lp.compare(same, kept) == []
    assert lp.compare({"a": [1.0, float("nan")]}, {"a": [1.0, float("nan")]}) == []
    diff = lp.compare({"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.9}, "load": 0.5, "ok": False}],
                       "verdict": {"state": "NOK"}, "extra": 1}, kept)
    assert len(diff) == 4 and any("freq_ghz" in d for d in diff) and any("verdict/state" in d for d in diff)
    assert not math.isclose(2.9, 2.8)
    path = lp.cache_path(str(tmp_path / "m.json"), "abcdef0123456789xyz", 10.0)
    assert path.endswith("m.plan_abcdef0123456789_10.000.pkl")
    calls = []

    def run(mission, keep_plans=False, progress_cb=None):
        calls.append(keep_plans)
        return copy.deepcopy(same)
    p =lp.rebuild(entries[0], path, run)
    assert calls == [True] and p["result"]["sectors"][0]["id"] == "S01" and p["t_s"] == 10.0
    assert lp.rebuild(entries[0], path, run)["mission_sig"] == "abc" and calls == [True]      # (from the cache)
    with pytest.raises(lp.PlanError, match="differs from the kept exact calculation"):
        lp.rebuild(entries[0], None, lambda m, keep_plans=False, progress_cb=None: {"sectors": [], "verdict": {}})
