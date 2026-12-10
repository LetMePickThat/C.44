"""Radar Suite (suite/): built from a blank page, independent of the former tools (user, 10 December 2026)."""
import ast
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
FORMER = ("gui", "main", "scenario_tool", "radar_player")      # the former tools and their entry points


def _suite_files():
    out = [os.path.join(APP, "radar_suite.py")]
    for root, _dirs, files in os.walk(os.path.join(APP, "suite")):
        out += [os.path.join(root, f) for f in files if f.endswith(".py")]
    return sorted(out)


def test_suite_never_imports_the_former_tools():
    """G0': no import of gui/ nor of the former tools' entry points in suite/ and radar_suite.py."""
    bad = []
    for path in _suite_files():
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), path)
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                mods = [node.module or ""]
            bad += [f"{os.path.relpath(path, APP)}: {m}" for m in mods
                    if any(m == f or m.startswith(f + ".") for f in FORMER)]
    assert not bad, bad


def test_suite_loads_nothing_of_the_former_tools():
    """G0': the window built (offscreen) on a work file, not one module of gui/ nor of the former entry points is
    loaded, even indirectly through core/, sim/ or loop/."""
    code = ("import os, sys; os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "from PyQt5.QtWidgets import QApplication\n"
            "app = QApplication(sys.argv)\n"
            "from suite.window import SuiteWindow\n"
            "w = SuiteWindow(os.path.join('scenarios', 'KKV test.json'))\n"
            "for i in range(3): w.show_layer(i)\n"
            f"former = {FORMER!r}\n"
            "print(sorted(m for m in sys.modules if any(m == f or m.startswith(f + '.') for f in former)))\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=APP, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1] == "[]", out.stdout


def test_document_in_memory_states(tmp_path):
    """G1: the steps' states computed from memory -- KKV test ready; a mission edit makes the plan stale and blocks
    the play (go to Mission), undone it is ready again; a scenario edit is seen by the scenario and the plan; a new
    document blocks the play (go to Scenario); KKV test itself is never written."""
    import copy
    import shutil
    from suite.document import BLOCK, OK, WARN, WorkDocument
    src = os.path.join(APP, "scenarios", "KKV test.json")
    work = str(tmp_path / "KKV test.json")
    shutil.copyfile(src, work)
    wd = WorkDocument()
    st = wd.states()
    assert st[2].level == BLOCK and st[2].go_to == 0
    wd.open(work)
    assert not wd.modified() and [s.level for s in wd.states()] == [OK, OK, OK]
    m = copy.deepcopy(wd.doc.mission)
    m["global"]["_probe"] = 1
    wd.set_section("mission", m)
    st = wd.states()
    assert wd.modified("mission") and st[1].level == WARN and "stale" in st[1].text
    assert st[2].level == BLOCK and st[2].go_to == 1
    del m["global"]["_probe"]
    wd.set_section("mission", m)
    assert not wd.modified() and [s.level for s in wd.states()] == [OK, OK, OK]
    sc = copy.deepcopy(wd.doc.scenario)
    sc["meta"]["duration_s"] = float(sc["meta"]["duration_s"]) + 1.0
    wd.set_section("scenario", sc)
    st = wd.states()
    assert st[0].level == WARN and st[1].level == WARN and st[2].level == BLOCK


def test_document_saves_whole_and_atomic(tmp_path):
    """G1 value 2: Save writes every section in one write (read back equal), no temporary file left; the file name is
    part of the plan's signature, so a copy saved under another name has its plan stale (as the radar run reads it)."""
    import json
    import shutil
    from sim import document as sd
    from suite.document import OK, WARN, WorkDocument
    src = os.path.join(APP, "scenarios", "KKV test.json")
    work = str(tmp_path / "KKV test.json")
    shutil.copyfile(src, work)
    wd = WorkDocument()
    wd.open(work)
    wd.save()
    assert not os.path.exists(work + ".tmp") and not wd.modified()
    with open(work, encoding="utf-8") as fh:
        back = json.load(fh)
    assert back == json.loads(json.dumps(sd.to_json(wd.doc)))
    assert [s.level for s in wd.states()] == [OK, OK, OK]
    other = str(tmp_path / "other name.json")
    wd.save(other)
    assert wd.path == other and wd.states()[1].level == WARN


def test_view_body_sphere():
    """G2: the central body's sphere at its mean radius, its north pole on the pole of sim/scenario.equator_axes, its
    texture coordinates in [0, 1]."""
    import numpy as np
    from sim import scenario as scn
    from suite.view3d import _body_mesh
    axes = scn.equator_axes("moon")
    mesh = _body_mesh("moon", 1737.4, axes)
    r = np.linalg.norm(mesh.points, axis=1)
    assert np.allclose(r, 1737.4, rtol=1e-5)
    top = mesh.points[np.argmax(mesh.points @ axes[:, 2])]
    assert np.allclose(top / 1737.4, axes[:, 2], atol=1e-4)
    uv = np.asarray(mesh.active_texture_coordinates)
    assert uv.min() >= 0.0 and uv.max() <= 1.0


def test_scenario_layer_defaults_are_valid():
    """G3: a new scenario is valid; so is every default the editor inserts (orbits, manoeuvres aimed at an object,
    attitudes, an object, a group, a launch) -- validated by sim/scenario.validate."""
    import copy
    from sim import scenario as scn
    from suite import scenario_layer as sl
    sc = sl.new_scenario()
    assert scn.validate(sc) == []
    sc["objects"].append({"id": "OBJ-1", "class": "SHIP", "identity": "pending", "t_appear_s": 0.0,
                          "state": sl.orbit_default("relative", sc), "manoeuvres": [], "launches": []})
    sc["groups"].append({"id": "GRP-1", "class": "DECOY", "identity": "pending", "n": 5, "around": "ship",
                         "pos_sigma_m": 100.0, "vel_sigma_mps": 1.0, "t_appear_s": 0.0, "manoeuvres": []})
    assert scn.validate(sc) == []
    for kind in ("elements", "state", "relative"):
        s = copy.deepcopy(sc)
        s["objects"][0]["state"] = sl.orbit_default(kind, s)
        assert scn.validate(s) == [], kind
    for kind in scn._MAN_TYPES:
        s = copy.deepcopy(sc)
        m = sl.manoeuvre_default(kind, s)
        if "target" in m:
            m["target"] = "OBJ-1"
        s["ship"]["manoeuvres"].append(m)
        assert scn.validate(s) == [], kind
    for kind in ("fixed", "prograde", "target"):
        s = copy.deepcopy(sc)
        a = sl.attitude_default(kind, s)
        if kind == "target":
            a["id"] = "OBJ-1"
        s["ship"]["attitude"].append({"t_s": 10.0, "rate_dps": 1.0, "attitude": a})
        assert scn.validate(s) == [], kind
    s = copy.deepcopy(sc)
    s["ship"]["launches"].append({"t_s": 10.0, "n": 1, "target": "OBJ-1", "block": "auto"})
    assert scn.validate(s) == []
