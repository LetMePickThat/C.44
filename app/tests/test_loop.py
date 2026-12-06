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
