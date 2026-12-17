"""Tests of the global scenario simulator (roadmap phase 6): scenario format and loading (pass S1), the scenario
editor's form logic (pass S5, without a window)."""
import copy
import json
import os
import time

import pytest

from infra.params import P
from truth import scenario as scn


def _base() -> dict:
    return {"meta": {"name": "t", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 600.0},
            "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 0.0,
                               "argp_deg": 0.0, "nu_deg": 0.0}},
            "objects": [{"id": "K1", "class": "RV",
                         "state": {"type": "relative", "range_km": 1000.0, "phi_deg": 0.0, "eps_deg": 0.0,
                                   "v_close_mps": 5000.0},
                         "manoeuvres": [{"type": "pn", "start_range_km": 100.0}]}],
            "groups": [{"id": "G1", "class": "DECOY", "n": 5, "around": "K1", "pos_sigma_m": 500.0,
                        "vel_sigma_mps": 5.0}]}


def test_valid_scenario_and_defaults():
    """S1: a complete scenario is valid; the defaults come from [sim] (step, PN constant) and the format."""
    sc = _base()
    assert scn.validate(sc) == []
    n = scn.normalise(sc)
    assert n["meta"]["step_s"] == P.get("sim.step_s") and n["meta"]["seed"] == 1
    assert n["central_body"] == "earth" and n["ship"]["attitude"] == [{"t_s": 0.0, "attitude": {"type": "prograde",
                                                                                                 "roll_deg": 0.0}}]
    assert n["objects"][0]["manoeuvres"][0]["n"] == P.get("sim.pn_n")
    assert n["objects"][0]["state"]["frame"] == "ship" and n["objects"][0]["state"]["v_transverse_mps"] == [0.0, 0.0]
    assert n["groups"][0]["t_appear_s"] == 0.0
    assert n["objects"][0]["identity"] == n["groups"][0]["identity"] == "pending"   # default identity
    n["groups"][0]["identity"] = "hostile"
    assert scn.identity_of(n, "x#0", n["groups"][0]["id"]) == "hostile"            # a member: its group's
    assert scn.identity_of(n, n["objects"][0]["id"]) == "pending"
    assert sc["meta"].get("step_s") is None                 # normalise works on a copy
    b = scn.bodies()["earth"]
    assert b["mu_km3_s2"] == pytest.approx(398600.4418) and b["r_eq_km"] > b["radius_km"] > 0 and b["j2"] > 0


@pytest.mark.parametrize("edit, words", [
    (lambda s: s["meta"].update(epoch_utc="yesterday"), "ISO 8601"),
    (lambda s: s.update(central_body="vulcan"), "unknown"),   # (any body of the simulator is valid, Mars too)
    (lambda s: s["objects"].append(copy.deepcopy(s["objects"][0])), "used twice"),
    (lambda s: s["objects"][0].update({"class": "XX"}), "class must be"),
    (lambda s: s["objects"][0]["state"].update(range_km=-1.0), "range_km must be > 0"),
    (lambda s: s["objects"][0]["manoeuvres"].append({"type": "pn"}), "either start_range_km or t_s"),
    (lambda s: s["objects"][0]["manoeuvres"].append({"type": "impulse", "t_s": 1e6, "dv_mps": [0, 0, 1]}), "t_s must lie"),
    (lambda s: s["groups"][0].update(n=0), "n must be an integer"),
    (lambda s: s["objects"][0].update(identity="foe"), "identity must be"),
    (lambda s: s["groups"][0].update(identity="ally"), "identity must be"),
    (lambda s: s["groups"][0].update(around="nobody"), "around must name"),
    (lambda s: s["ship"].update(attitude=[{"t_s": 0.0, "attitude": {"type": "target", "id": "ghost"}}]),
     "not an object"),
    (lambda s: s["ship"].update(orbit={"type": "elements", "a_km": 7000.0, "e": 1.2, "i_deg": 0, "raan_deg": 0,
                                       "argp_deg": 0, "nu_deg": 0}), "closed orbits"),
    (lambda s: s["ship"].update(attitude=[{"t_s": 0.0, "attitude": {"type": "prograde"}},
                                          {"t_s": 5.0, "rate_dps": 2.0, "attitude": {"type": "radial_in"}},
                                          {"t_s": 1.0, "rate_dps": 2.0, "attitude": {"type": "normal+"}}]),
     "increase strictly"),
    (lambda s: s["ship"].update(attitude=[{"t_s": 0.0, "attitude": {"type": "prograde"}},
                                          {"t_s": 5.0, "rate_dps": 90.0, "attitude": {"type": "radial_in"}}]),
     "rate_dps must lie"),
    (lambda s: s["ship"].update(attitude=[{"t_s": 3.0, "attitude": {"type": "prograde"}}]), "at t_s = 0"),
    (lambda s: s["objects"].append(
        {"id": "D1", "class": "DEBRIS", "attitude": [{"t_s": 0.0, "attitude": {"type": "prograde"}}],
         "state": {"type": "relative", "range_km": 10.0, "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 0.0}}),
     "fly waypoints"),
])
def test_invalid_scenarios_are_explained(edit, words):
    """S1: each problem gives a clear message naming the element."""
    sc = _base()
    edit(sc)
    err = scn.validate(sc)
    assert any(words in e for e in err), err


def test_load_save_roundtrip(tmp_path):
    """S1: save then load gives the normalised scenario; the mission path becomes absolute; a bad file is refused
    with every problem listed."""
    sc = _base()
    sc["mission"] = "mission.json"
    p = tmp_path / "s.json"
    scn.save(sc, str(p))
    got = scn.load(str(p))
    assert got["mission"] == os.path.normpath(str(tmp_path / "mission.json"))
    assert got["objects"][0]["id"] == "K1" and got["format_version"] == scn.FORMAT_VERSION
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"meta": {}}), encoding="utf-8")
    with pytest.raises(scn.ScenarioError) as exc:
        scn.load(str(bad))
    assert "epoch_utc" in str(exc.value) and "ship" in str(exc.value)   # (DW-5 F1: no duration_s = no end date)


def test_save_as_keeps_the_source_mission(tmp_path):
    """E1-E2, E5 (user, 16 December 2026): the Scenario Editor's "save as" to a new file takes the open file's mission
    (its watch volumes) with the scenario, not its computed sections; a save to the same file, or with a mission
    given, is unchanged."""
    from sim import document
    src, dst = str(tmp_path / "base.json"), str(tmp_path / "copy.json")
    mission = {"global": {"eps_min_deg": -90.0, "eps_max_deg": 90.0, "face_elec_mw": 0.0},
               "sectors": [{"id": "V1"}, {"id": "V2"}]}
    sc = _base()
    with open(src, "w", encoding="utf-8") as fh:
        json.dump({"format_version": document.FORMAT_VERSION, "mission": mission, "scenario": sc,
                   "results": {"kept": [1]}, "mission_plans": {"x": 1}}, fh)
    sc2 = copy.deepcopy(sc)
    sc2["objects"] = sc2["objects"][:0]
    document.save_sections(dst, {"scenario": sc2}, check=False, source=src)
    with open(dst, encoding="utf-8") as fh:
        got = json.load(fh)
    assert [s["id"] for s in got["mission"]["sectors"]] == ["V1", "V2"] and got["scenario"]["objects"] == []
    assert "results" not in got and "mission_plans" not in got
    document.save_sections(src, {"scenario": sc2}, check=False, source=src)      # (the same file: as before)
    with open(src, encoding="utf-8") as fh:
        assert json.load(fh)["results"] == {"kept": [1]}
    other = str(tmp_path / "other.json")
    document.save_sections(other, {"scenario": sc2}, check=False)                 # (no source: an empty mission)
    with open(other, encoding="utf-8") as fh:
        assert json.load(fh)["mission"]["sectors"] == []


def test_scenario_editor_forms(tmp_path):
    """S5: the editor builds, adds and removes elements and manoeuvres, switches an orbit type, keeps one form per
    page (no stale widgets) and writes a JSON that reads back identical."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication, QComboBox
    app = QApplication.instance() or QApplication([])
    from ui.common.scenario_tab import ActionList, FormWidget, ScenarioTab
    tab = ScenarioTab(view=False)
    assert tab.messages.item(0).text() == "Scenario valid"
    tab.add_object()
    tab.add_group()
    assert [o["id"] for o in tab.sc["objects"]] == ["RV-1", "OBJ-1"] and tab.sc["groups"][0]["id"] == "GRP-1"
    tab.tree.setCurrentItem(tab.n_obj.child(0))
    ml = tab.form_holder.findChild(ActionList)
    for t in ("impulse", "burn", "singer", "pn"):
        ml._add_manoeuvre(t)
    ml.select(1)                                      # (the random manoeuvre first, the impulse next)
    ml._remove()
    assert [m["type"] for m in tab.sc["objects"][0]["manoeuvres"]] == ["burn", "singer", "pn"]
    tab.tree.setCurrentItem(tab.n_ship)
    tab.form_holder.findChildren(QComboBox)[0].setCurrentText("state")
    assert tab.sc["ship"]["orbit"]["type"] == "state"
    assert len(tab.form_holder.findChildren(FormWidget)) == 4      # name, orbit, waypoint time, waypoint attitude
    tab.tree.setCurrentItem(tab.n_obj.child(0))
    tab.delete()
    assert [o["id"] for o in tab.sc["objects"]] == ["OBJ-1"]
    tab.sc["groups"][0]["around"] = "OBJ-1"
    p = str(tmp_path / "e.json")
    scn.save(tab.sc, p)                               # (the window writes it in the single mission file)
    with open(p, encoding="utf-8") as fh:
        assert json.load(fh) == tab.sc
    app.processEvents()


def test_scenario_editor_rcs_file():
    """Step F (F3): the form of an object and of a group offers its RCS file: the class's default (shown with its
    model, FR for an RV), every table of assets/truth/rcs, or the class's approximate model ("none"); the default writes no
    key, the others the key rcs_file, and the scenario stays valid."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication, QComboBox
    app = QApplication.instance() or QApplication([])
    from ui.common.scenario_tab import ScenarioTab
    tab = ScenarioTab(view=False)
    tab.add_object()
    tab.add_group()
    for node, o in ((tab.n_obj.child(0), tab.sc["objects"][0]), (tab.n_grp.child(0), tab.sc["groups"][0])):
        tab.tree.setCurrentItem(node)
        box = next(c for c in tab.form_holder.findChildren(QComboBox)
                   if any("class default" in c.itemText(k) for k in range(c.count())))
        items = [box.itemText(k) for k in range(box.count())]
        if o["class"] == "RV":
            assert items[0] == "class default (FR)"
        assert "FR" in items and "class model (approximate)" in items and "rcs_file" not in o
        box.setCurrentText("class model (approximate)")
        assert o["rcs_file"] == "none"
        box.setCurrentText("FR")
        assert o["rcs_file"] == "FR"
        assert tab.messages.item(0).text() == "Scenario valid"
        box.setCurrentIndex(0)
        assert "rcs_file" not in o
    app.processEvents()


def test_scenario_editor_launches():
    """Phase 6, E1 (E1-1, E1-3 to E1-5): the ownship and a SHIP object launch RVs from their action list ("+ launch":
    1 RV at the playback time, toward the first object / the ownship, block auto for the ownship only); the targets
    offered are every row the validation accepts but the launcher and its own RVs; another class keeps its launches
    shown, refused by the validation, until removed."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication, QPushButton
    app = QApplication.instance() or QApplication([])
    from ui.common.scenario_tab import ActionList, ScenarioTab

    def actions(tab):
        ml = tab.form_holder.findChild(ActionList)
        return ml, [b.text() for b in ml.findChildren(QPushButton)]

    tab = ScenarioTab(view=False)
    tab.tree.setCurrentItem(tab.n_ship)
    ml, buttons = actions(tab)
    assert "+ launch" in buttons
    ml._add_launch()
    assert tab.sc["ship"]["launches"] == [{"t_s": 0.0, "n": 1, "target": "RV-1", "block": "auto"}]
    assert tab.messages.item(0).text() == "Scenario valid"
    assert ml.table.item(ml._row_of(tab.sc["ship"]["launches"][0]), 2).text() == "1 x RV -> RV-1, block auto"
    tab.add_object()
    tab.sc["objects"][1]["class"] = "SHIP"
    tab._rebuild_tree(select=("objects", 1))
    ml, buttons = actions(tab)
    assert "+ launch" in buttons
    ml._add_launch()
    enemy = tab.sc["objects"][1]
    assert enemy["launches"] == [{"t_s": 0.0, "n": 1, "target": "ship"}]             # no block for an enemy
    offered = tab.launch_targets("OBJ-1")
    assert {"ship", "RV-1", "ship/RV#0"} <= set(offered) and "OBJ-1" not in offered
    assert "OBJ-1/RV#0" not in offered and "ship/RV#0" not in tab.launch_targets("ship")
    from ui.common.sim_view import shown_ship_name
    assert tab._names()["ship/RV#0"] == shown_ship_name(tab.sc) + "/RV#0"
    assert tab.messages.item(0).text() == "Scenario valid"
    enemy["class"] = "DECOY"                                                       # E1-5: kept, refused, removable
    tab._rebuild_tree(select=("objects", 1))
    tab._validate()
    ml, buttons = actions(tab)
    assert "+ launch" not in buttons and enemy["launches"]
    assert any("launch" in tab.messages.item(k).text() for k in range(tab.messages.count()))
    ml.select(ml._row_of(enemy["launches"][0]))
    ml._remove()
    assert "launches" not in enemy and tab.messages.item(0).text() == "Scenario valid"
    app.processEvents()


def test_scenario_editor_launches_in_the_tree():
    """Phase 6, E1-2: each launch is a child of its ship in the Elements tree (time, count, target by its name),
    following the edits without rebuilding the tree; choosing it shows its ship's form with the launch's line
    selected; Delete on it removes that launch; E1-6: a launched RV picked in the 3D view chooses its launch."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ui.common.scenario_tab import ActionList, ScenarioTab
    tab = ScenarioTab(view=False)
    tab.tree.setCurrentItem(tab.n_ship)
    ml = tab.form_holder.findChild(ActionList)
    ml._add_launch()
    ml._add_launch()
    las = tab.sc["ship"]["launches"]
    assert tab.n_ship.childCount() == 2 and tab.n_ship.child(0).text(0) == "Launch 0 s: 1 x RV -> RV-1"
    assert tab.tree.currentItem() is tab.n_ship and tab.form_holder.findChild(ActionList) is ml   # form kept
    las[1]["n"], las[1]["t_s"] = 16, 5.0
    tab._changed()
    assert tab.n_ship.child(1).text(0) == "Launch 5 s: 16 x RV -> RV-1"
    tab.tree.setCurrentItem(tab.n_ship.child(1))
    ml = tab.form_holder.findChild(ActionList)
    assert ml.owner is tab.sc["ship"] and ml.current is las[1]
    tab.add_object()
    tab.sc["objects"][1].update({"class": "SHIP", "launches": [{"t_s": 1.0, "n": 2, "target": "ship"}]})
    tab._changed(rebuild=("objects", 1))
    item = tab.n_obj.child(1)
    from ui.common.sim_view import shown_ship_name
    assert item.childCount() == 1 and item.child(0).text(0) == f"Launch 1 s: 2 x RV -> {shown_ship_name(tab.sc)}"
    tab._pick_from_view("ship/RV#9")                           # E1-6: the 9th RV comes from the second launch
    assert tab.tree.currentItem() is tab.n_ship.child(1)
    assert tab.form_holder.findChild(ActionList).current is las[1]
    tab._pick_from_view("OBJ-1/RV#1")
    assert tab.tree.currentItem() is item.child(0)
    tab.tree.setCurrentItem(tab.n_ship.child(0))
    tab.delete()
    assert [la["n"] for la in tab.sc["ship"]["launches"]] == [16] and tab.n_ship.childCount() == 1
    app.processEvents()

# ----------------------------------------------------------------------------- propagation (pass S2)
import dataclasses  # noqa: E402
import math  # noqa: E402

import numpy as np  # noqa: E402

from radar.rf import radar_model as rm  # noqa: E402
from truth import propagate as prop  # noqa: E402

MU = 398600.4418


def _orbit_sc(duration: float, objects=None, groups=None, step: float = 1.0) -> dict:
    sc = {"meta": {"name": "p", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": duration, "step_s": step},
          "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0,
                             "argp_deg": 0.0, "nu_deg": 0.0}},
          "objects": objects or [], "groups": groups or []}
    assert scn.validate(sc) == []
    return scn.normalise(sc)


def _no_j2(monkeypatch):
    """Pure two-body motion: no J2 and no attraction of the other bodies."""
    orig = prop.Body.of
    monkeypatch.setattr(prop.Body, "of", classmethod(lambda cls, n: dataclasses.replace(orig(n), j2=0.0)))
    monkeypatch.setattr(prop, "THIRD_BODY", False)


def test_two_body_period_and_energy(monkeypatch):
    """C1-C2: without J2 a circular orbit closes after 2 pi sqrt(a^3 / mu) (RK4 at 1 s: within 1 m) and the energy
    holds; elements -> state gives |r| = a, |v| = sqrt(mu / a)."""
    _no_j2(monkeypatch)
    T = 2 * math.pi * math.sqrt(7000.0 ** 3 / MU)
    sc = _orbit_sc(T)
    sc["meta"]["step_s"] = T / math.ceil(T)
    tr = prop.propagate(sc)
    r0, r1 = tr.r_km[0, 0], tr.r_km[-1, 0]
    assert np.linalg.norm(r0) == pytest.approx(7000.0) and np.linalg.norm(tr.v_kms[0, 0]) == pytest.approx(
        math.sqrt(MU / 7000.0))
    assert np.linalg.norm(r1 - r0) < 1e-3
    e = 0.5 * np.einsum("ij,ij->i", tr.v_kms[:, 0], tr.v_kms[:, 0]) - MU / np.linalg.norm(tr.r_km[:, 0], axis=1)
    assert np.ptp(e) / abs(e[0]) < 1e-10


def test_j2_nodal_regression():
    """C1: the node regresses at -3/2 n J2 (Re / p)^2 cos i (secular rate of the Earth's J2)."""
    b = prop.Body.of("earth")
    tr = prop.propagate(_orbit_sc(6 * 3600.0, step=2.0))

    def node(r, v):
        h = np.cross(r, v)
        return math.atan2(h[0], -h[1])

    w0, w1 = node(tr.r_km[0, 0], tr.v_kms[0, 0]), node(tr.r_km[-1, 0], tr.v_kms[-1, 0])
    n = math.sqrt(MU / 7000.0 ** 3)
    rate = -1.5 * n * b.j2 * (b.r_eq_km / 7000.0) ** 2 * math.cos(math.radians(51.6))
    assert (w1 - w0) / (6 * 3600.0) == pytest.approx(rate, rel=0.02)


def test_impulse_and_burn_change_the_velocity(monkeypatch):
    """C3: an impulse adds its dv at t_s (rtn: along track); a burn adds a x duration, the step split at its edges."""
    _no_j2(monkeypatch)
    o = lambda m: {"id": "A", "class": "GENERIC", "manoeuvres": [m],                  # noqa: E731
                   "state": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0,
                             "argp_deg": 0.0, "nu_deg": 0.0}}
    tr = prop.propagate(_orbit_sc(10.0, [o({"type": "impulse", "t_s": 3.3, "dv_mps": [0.0, 10.0, 0.0]})], step=1.0))
    dv = np.linalg.norm(tr.v_kms[-1, 1]) - np.linalg.norm(tr.v_kms[-1, 0])
    assert dv * 1e3 == pytest.approx(10.0, rel=1e-3)
    tr = prop.propagate(_orbit_sc(10.0, [o({"type": "burn", "t_s": 2.5, "duration_s": 4.25, "accel_mps2": [0, 0, 2.0],
                                             "frame": "inertial"})], step=1.0))
    # the burning object drifts ~20 m from the ship: the gravity gradient adds ~2e-4 m/s
    assert (tr.v_kms[-1, 1, 2] - tr.v_kms[-1, 0, 2]) * 1e3 == pytest.approx(8.5, abs=5e-4)


def test_relative_state_groups_and_impact():
    """P6, P10, P11: a relative object starts range_km from the ship along its direction, closing at v_close; a group
    draws its members around the reference (seeded, same draw twice); an object aimed at the Earth impacts."""
    rel = {"id": "R", "class": "RV", "t_appear_s": 5.0,
           "state": {"type": "relative", "range_km": 500.0, "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 3000.0,
                     "frame": "inertial"}}
    grp = {"id": "G", "class": "DECOY", "n": 50, "around": "R", "t_appear_s": 5.0, "pos_sigma_m": 1000.0,
           "vel_sigma_mps": 10.0}
    down = {"id": "D", "class": "DEBRIS", "state": {"type": "state", "r_km": [6400.0, 0.0, 0.0], "v_kms": [-5.0, 0.0, 0.0]}}
    sc = _orbit_sc(20.0, [rel, down], [grp])
    tr = prop.propagate(sc)
    j = int(np.flatnonzero(tr.t_s == 5.0)[0])
    i = tr.row("R")
    assert not tr.exists()[j - 1, i] and tr.exists()[j, i]
    d = tr.r_km[j, i] - tr.r_km[j, 0]
    assert np.linalg.norm(d) == pytest.approx(500.0, rel=1e-6) and d[0] / 500.0 == pytest.approx(1.0, abs=1e-6)
    assert ((tr.v_kms[j, i] - tr.v_kms[j, 0]) @ d / 500.0) * 1e3 == pytest.approx(-3000.0, rel=1e-6)
    m = [k for k, g in enumerate(tr.group_of) if g == "G"]
    off = (tr.r_km[j, m] - tr.r_km[j, i]) * 1e3
    assert off.std() == pytest.approx(1000.0, rel=0.25)
    assert np.array_equal(prop.propagate(sc).r_km, tr.r_km, equal_nan=True)
    k = tr.row("D")
    assert 0.0 < tr.t_impact_s[k] < 20.0 and not tr.exists()[-1, k]


def test_singer_statistics():
    """C4: the drawn Singer acceleration has the class's intensity (the velocity spread grows accordingly)."""
    o = [{"id": f"S{k}", "class": "RV", "manoeuvres": [{"type": "singer"}],
          "state": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0, "argp_deg": 0.0,
                    "nu_deg": 0.0}} for k in range(200)]
    tr = prop.propagate(_orbit_sc(2.0, o, step=0.1))
    t = rm.TARGETS["RV"]
    s = math.sqrt(t.accel_max_mps2 ** 2 / 3.0 * (1.0 + 4.0 * prop.tm.P_MAX - prop.tm.P0))
    dv = (tr.v_kms[-1, 1:] - tr.v_kms[-1, 0]) * 1e3                   # ~ a x 2 s while tau >> 2 s
    assert dv.std() / 2.0 == pytest.approx(s, rel=0.15)


def test_pn_intercepts_the_ship():
    """C5: an RV closing from 300 km with a 200 m/s transverse error and PN from 200 km passes within a few metres;
    without guidance it misses by ~ 200 m/s x range / v_close."""
    def sc(pn: bool) -> dict:
        o = {"id": "K", "class": "RV", "manoeuvres": [{"type": "pn", "start_range_km": 200.0}] if pn else [],
             "state": {"type": "relative", "range_km": 300.0, "phi_deg": 40.0, "eps_deg": 10.0, "v_close_mps": 8000.0,
                       "v_transverse_mps": [200.0, 0.0], "frame": "inertial"}}
        return _orbit_sc(60.0, [o], step=0.01)
    tr = prop.propagate(sc(True))
    k = tr.row("K")
    assert tr.t_pn_start_s[k] == pytest.approx(12.5, abs=0.5) and tr.miss_km[k] < 0.01
    free = prop.propagate(sc(False))
    d = np.linalg.norm(free.r_km[:, k] - free.r_km[:, 0], axis=1)
    assert np.nanmin(d) > 5.0


def test_pnr_frame_and_node_preview():
    """The manoeuvre node (user, 29 October 2026): the pnr frame (X along v, Y along r x v, Z = X x Y) and the
    one-body preview of an impulse and a burn, which keeps within a metre of the full propagation over 900 s."""
    r, v = np.array([7000.0, 0.0, 0.0]), np.array([0.3, 7.5, 0.4])
    m = prop.pnr_matrix(r, v)
    assert np.allclose(m.T @ m, np.eye(3)) and np.allclose(m[:, 0], v / np.linalg.norm(v))
    assert np.allclose(m[:, 1], np.cross(r, v) / np.linalg.norm(np.cross(r, v))) and m[:, 2] @ r > 0.0
    man = [{"type": "impulse", "t_s": 100.0, "dv_mps": [50.0, 20.0, -30.0], "frame": "pnr"},
           {"type": "burn", "t_s": 300.0, "duration_s": 40.0, "accel_mps2": [0.5, 0.0, 0.2], "frame": "pnr"}]
    sc = _orbit_sc(900.0, step=0.1)
    sc["ship"]["orbit"]["e"] = 0.05
    sc["ship"]["manoeuvres"] = man
    assert scn.validate(sc) == []
    sc = scn.normalise(sc)
    tr = prop.propagate(sc)
    third = prop.ThirdBodies(tr.body.name, scn.epoch(sc), 900.0) if prop.THIRD_BODY else None
    k = int(np.searchsorted(tr.t_s, 50.0))
    ts, rr, _vv, pre = prop.preview_path(tr.body, third, tr.r_km[k, 0], tr.v_kms[k, 0], float(tr.t_s[k]), 900.0,
                                         sc["ship"]["manoeuvres"], 5.0)
    assert ts[-1] == pytest.approx(900.0) and np.linalg.norm(rr[-1] - tr.r_km[-1, 0]) < 1e-3
    assert all(p is not None for p in pre)
    r100 = geo.states_at(tr, 100.0 - 1e-6)[0][0]
    assert np.linalg.norm(pre[0][0] - r100) < 1e-3       # the state just before the impulse


def test_ship_manoeuvres():
    """The ship takes manoeuvres as any object (user, 29 October 2026): an impulse changes its velocity from its
    time on (before it, the path is the free one); its pn needs a target other than itself, bounded by the class
    sim.ship_manoeuvre_class (1 g), and nulls the line of sight's turn."""
    o = {"id": "T", "class": "SHIP", "state": {"type": "relative", "range_km": 50.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                               "v_close_mps": 800.0, "v_transverse_mps": [50.0, 0.0]}}

    def run(man):
        sc = _orbit_sc(60.0, [copy.deepcopy(o)], step=0.1)
        sc["ship"]["manoeuvres"] = man
        assert scn.validate(sc) == []
        return prop.propagate(scn.normalise(sc))
    free = run([])
    imp = run([{"type": "impulse", "t_s": 10.0, "dv_mps": [0.0, 10.0, 0.0], "frame": "rtn"}])
    k = np.searchsorted(imp.t_s, 9.95)
    assert np.allclose(imp.r_km[:k, 0], free.r_km[:k, 0], atol=1e-9)
    assert np.linalg.norm(imp.v_kms[-1, 0] - free.v_kms[-1, 0]) * 1e3 == pytest.approx(10.0, rel=0.01)
    pn = run([{"type": "pn", "t_s": 0.0, "target": "T"}])

    def turn(t):
        u = (t.r_km[:, 1] - t.r_km[:, 0]) / np.linalg.norm(t.r_km[:, 1] - t.r_km[:, 0], axis=1)[:, None]
        return np.degrees(np.arccos(np.clip(u[0] @ u[-1], -1.0, 1.0)))
    assert turn(pn) < 0.1 * turn(free)
    acc = np.linalg.norm(np.diff(pn.v_kms[:, 0] - free.v_kms[:, 0], axis=0), axis=1) / np.diff(pn.t_s) * 1e3
    assert 0.0 < acc.max() <= 9.80665 * (1 + 1e-6)
    # crashed by its own manoeuvre (user, 29 October 2026): the run ends at the ship's impact, nothing spawns after
    crash = _orbit_sc(600.0, [dict(copy.deepcopy(o), id="LATE", t_appear_s=500.0)])
    crash["ship"]["manoeuvres"] = [{"type": "impulse", "t_s": 10.0, "dv_mps": [-3000.0, 0.0, 0.0], "frame": "pnr"}]
    tr = prop.propagate(scn.normalise(crash))
    assert np.isfinite(tr.t_impact_s[0]) and tr.t_s[-1] == pytest.approx(tr.t_impact_s[0]) and tr.t_s[-1] < 500.0
    assert np.isfinite(tr.r_km[-1, 0]).all() and not np.isfinite(tr.r_km[:, tr.row("LATE")]).any()
    geo.geometry(scn.normalise(crash), tr)              # (the geometry of a run cut short)
    sc = _orbit_sc(60.0, [copy.deepcopy(o)])
    for bad in ({"type": "pn", "t_s": 0.0}, {"type": "pn", "t_s": 0.0, "target": "ship"}):
        sc["ship"]["manoeuvres"] = [bad]
        assert any("pn target" in e for e in scn.validate(sc))


# ----------------------------------------------------------------------------- attitudes by waypoints (pass S3a)
from truth import attitude as att  # noqa: E402


def _att_sc(duration: float, wps: list, objects=None, step: float = 0.1) -> dict:
    sc = _orbit_sc(duration, objects, step=step)
    sc["ship"]["attitude"] = wps
    assert scn.validate(sc) == []
    return scn.normalise(sc)


def _nose_off_deg(m: np.ndarray, los: np.ndarray) -> float:
    """Angle (deg) between the nose (Z) of an attitude and a direction."""
    return math.degrees(math.acos(float(np.clip(m[:, 2] @ los / np.linalg.norm(los), -1.0, 1.0))))


def _fixed(yaw: float = 0.0, frame: str = "inertial") -> dict:
    return {"type": "fixed", "frame": frame, "yaw_deg": yaw, "pitch_deg": 0.0, "roll_deg": 0.0}


def test_attitude_conventions():
    """Axes of the user: Z roll axis, XZ the horizontal; yaw about Y (nose toward +X), pitch about X (nose up toward
    +Y), roll about Z (+X wing down); the orbital reference X = -R, Y = N, Z = T; prograde with roll 0 is the orbital
    reference on a circular orbit, X in the orbital plane."""
    z, x = np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])
    assert np.allclose(att.euler(90.0, 0.0, 0.0) @ z, [1.0, 0.0, 0.0])
    assert np.allclose(att.euler(0.0, 90.0, 0.0) @ z, [0.0, 1.0, 0.0])
    assert np.allclose(att.euler(0.0, 0.0, 90.0) @ x, [0.0, -1.0, 0.0])
    r, v = prop.elements_to_state({"a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0, "argp_deg": 10.0,
                                   "nu_deg": 40.0}, MU)
    ref = att.orbital_reference(r, v)
    rr, t, n = att.orbital_axes(r, v)
    assert np.allclose(ref[:, 0], -rr) and np.allclose(ref[:, 1], n) and np.allclose(ref[:, 2], t)
    assert np.allclose(att.target_attitude({"type": "prograde", "roll_deg": 0.0}, r, v, None), ref, atol=1e-9)
    assert np.allclose(att.target_attitude(_fixed(0.0, "orbital"), r, v, None), ref)
    nrm = att.target_attitude({"type": "normal+", "roll_deg": 0.0}, r, v, None)
    assert np.allclose(nrm[:, 2], n) and abs(nrm[:, 0] @ n) < 1e-12 and np.allclose(nrm[:, 0], t)


def test_slew_is_the_trapezoid(monkeypatch):
    """G1: a 60 deg slew at 10 deg/s with the ship's angular acceleration a (repointing.accel_max_dps2, 7.9 deg/s2 since
    13 December 2026) lasts 60 / 10 + 10 / a from t_s, the rate stays at most
    rate_dps, then the attitude is held (the attitudes recorded every 0.1 s here: the record step, 1 s by default,
    would hide the slew's timing)."""
    monkeypatch.setattr(prop, "LOG_STEP_S", 0.1)
    tr = prop.propagate(_att_sc(12.0, [{"t_s": 0.0, "attitude": _fixed()},
                                       {"t_s": 1.0, "rate_dps": 10.0, "attitude": _fixed(60.0)}]))
    goal = att.euler(60.0, 0.0, 0.0)
    ts = np.arange(0.0, 12.0, 0.1)
    err = np.array([att.angle_deg(goal, tr.attitude("ship", t)) for t in ts])
    t_done = ts[np.argmax(err < 0.05)]
    from infra.params import P
    assert t_done == pytest.approx(1.0 + 60.0 / 10.0 + 10.0 / float(P.get("repointing.accel_max_dps2")), abs=0.3)
    rate = -np.diff(err) / 0.1
    assert rate.max() <= 10.0 + 1e-6 and abs(err[ts <= 1.0]).max() == pytest.approx(60.0, abs=1e-6)
    assert err[-1] < att.REACHED_TOL_DEG and not tr.att_events


def test_target_tracking_unfinished_slew_and_ship_frame_state():
    """G1-G2: the ship turns its nose toward a target and follows it; a slew still running when the next waypoint
    starts is logged; a relative state in the ship frame is resolved with the ship's attitude."""
    obj = {"id": "T", "class": "SHIP", "state": {"type": "relative", "range_km": 200.0, "phi_deg": 0.0, "eps_deg": 0.0,
                                                  "v_close_mps": 0.0, "v_transverse_mps": [300.0, 0.0],
                                                  "frame": "inertial"}}
    tr = prop.propagate(_att_sc(30.0, [{"t_s": 0.0, "attitude": _fixed()},
                                       {"t_s": 1.0, "rate_dps": 20.0, "attitude": {"type": "target", "id": "T"}}],
                                [obj]))
    i = tr.row("T")
    for t in (20.0, 29.0):
        k = int(np.flatnonzero(tr.t_s == t)[0])
        los = tr.r_km[k, i] - tr.r_km[k, 0]
        assert _nose_off_deg(tr.attitude("ship", t), los) < att.HOLD_TOL_DEG
    tr = prop.propagate(_att_sc(10.0, [{"t_s": 0.0, "attitude": _fixed()},
                                       {"t_s": 1.0, "rate_dps": 1.0, "attitude": _fixed(170.0)},
                                       {"t_s": 5.0, "rate_dps": 1.0, "attitude": _fixed(0.0)}]))
    ev = [e for e in tr.att_events if e["kind"] == "slew not finished"]
    assert len(ev) == 1 and ev[0]["t_s"] == pytest.approx(5.0) and ev[0]["error_deg"] > 160.0
    rel = {"id": "R", "class": "DEBRIS", "t_appear_s": 2.0,
           "state": {"type": "relative", "range_km": 100.0, "phi_deg": 0.0, "eps_deg": 90.0, "v_close_mps": 0.0}}
    tr = prop.propagate(_att_sc(3.0, [{"t_s": 0.0, "attitude": _fixed(90.0)}], [rel]))
    k = int(np.flatnonzero(tr.t_s == 2.0)[0])
    d = tr.r_km[k, tr.row("R")] - tr.r_km[k, 0]
    assert np.allclose(d / 100.0, [1.0, 0.0, 0.0], atol=1e-6)        # ship +Z = ICRF +X after a 90 deg yaw


def test_object_flies_waypoints_toward_the_ship(monkeypatch):
    """G2 bis: an RV flies waypoints too (its own agility since D1-Q5); aimed at "ship", its nose follows the ship."""
    from truth import rv_pointing as kpt       # the perfect aim (no pointing jitter, section 9)
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    k = {"id": "K", "class": "RV",
         "state": {"type": "relative", "range_km": 300.0, "phi_deg": 30.0, "eps_deg": 10.0, "v_close_mps": 5000.0,
                   "frame": "inertial"},
         "attitude": [{"t_s": 0.0, "attitude": _fixed()},
                      {"t_s": 0.5, "rate_dps": 30.0, "attitude": {"type": "target", "id": "ship"}}]}
    tr = prop.propagate(_att_sc(20.0, [{"t_s": 0.0, "attitude": {"type": "prograde"}}], [k]))
    j = tr.row("K")
    kk = int(np.flatnonzero(tr.t_s == 15.0)[0])
    los = tr.r_km[kk, 0] - tr.r_km[kk, j]
    assert "K" in tr.att_ids and _nose_off_deg(tr.attitude("K", 15.0), los) < att.HOLD_TOL_DEG


# ----------------------------------------------------------------------------- geometry (pass S3b)
from radar.rf import environment as env  # noqa: E402
from radar.plan import optimizer as opt  # noqa: E402
from radar.rf import frames  # noqa: E402
from truth import ephemeris as eph  # noqa: E402
from truth import geometry as geo  # noqa: E402


def test_face_of_rule():
    """G3: a face normal is owned by its face at theta 0; (u, v, w) rebuild the direction in the owner's frame; the
    sphere raster of the tool uses the same rule."""
    for k, pk in enumerate(opt.FACE_PHI):
        n = np.array(opt.face_frame(pk)[0])
        o, w, u, v = opt.face_of(n[0], n[1], n[2])
        assert int(o) == k and float(w) == pytest.approx(1.0) and abs(float(u)) < 1e-12 and abs(float(v)) < 1e-12
    d = np.random.default_rng(3).standard_normal((2000, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    o, w, u, v = opt.face_of(d[:, 0], d[:, 1], d[:, 2])
    for k, pk in enumerate(opt.FACE_PHI):
        n, eu, ev = (np.array(a) for a in opt.face_frame(pk))
        s = o == k
        assert np.allclose(u[s, None] * eu + v[s, None] * ev + w[s, None] * n, d[s], atol=1e-12)
    assert np.isnan(u[o < 0]).all() and (w[o < 0] == 0.0).all()
    sp = opt.Sphere(res_deg=3.0)
    p, e = np.radians(sp.phi), np.radians(sp.eps)
    assert np.array_equal(sp.owner, opt.face_of(np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e))[0])


def test_hermite_states_between_records(monkeypatch):
    """G4: the cubic Hermite between the 1-s records stays within 1 m of the truth at every 0.1-s step (ship in orbit,
    RV under proportional navigation)."""
    o = {"id": "K", "class": "RV", "manoeuvres": [{"type": "pn", "start_range_km": 200.0}],
         "state": {"type": "relative", "range_km": 300.0, "phi_deg": 40.0, "eps_deg": 10.0, "v_close_mps": 8000.0,
                   "v_transverse_mps": [200.0, 0.0], "frame": "inertial"}}
    sc = _orbit_sc(40.0, [o], step=0.1)
    tr = prop.propagate(sc)
    monkeypatch.setattr(prop, "LOG_STEP_S", 0.1)
    ref = prop.propagate(sc)
    err = 0.0
    for k, t in enumerate(ref.t_s):
        r, _ = geo.states_at(tr, float(t))
        ok = np.isfinite(ref.r_km[k, :, 0])
        err = max(err, float(np.nanmax(np.linalg.norm(r[ok] - ref.r_km[k, ok], axis=1))))
    assert err * 1e3 < 1.0


def test_aspect_rcs_direction_and_structure(monkeypatch):
    """G5-G7: an RV closing on the ship (nose on its relative velocity) is seen nose on, its RCS the class table at 0
    deg plus its offset; its direction in the ship frame is the one it was placed at; the structure loss is the face's
    blockage table; a GENERIC points its nose along its inertial velocity; a DEBRIS tumbles at its rotation rate; drawn
    offsets are reproducible and within the truncation."""
    from truth import rv_pointing as kpt       # the perfect aim (no pointing jitter, section 9)
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    objs = [{"id": "K", "class": "RV", "rcs_offset_db": 1.5, "rcs_file": "none",
             "state": {"type": "relative", "range_km": 500.0, "phi_deg": 45.0, "eps_deg": 5.0, "v_close_mps": 3000.0}},
            {"id": "G", "class": "GENERIC",
             "state": {"type": "relative", "range_km": 800.0, "phi_deg": 200.0, "eps_deg": 20.0, "v_close_mps": 500.0,
                       "v_transverse_mps": [300.0, -100.0]}},
            {"id": "D", "class": "DEBRIS",
             "state": {"type": "relative", "range_km": 100.0, "phi_deg": 120.0, "eps_deg": -10.0, "v_close_mps": 0.0}}]
    sc = _orbit_sc(40.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr, np.array([0.0, 4.0, 36.0]))
    k, gi, d = (g.ids.index(x) for x in ("K", "G", "D"))
    assert g.aspect_deg[0, k] < 0.01 and g.range_rate_mps[0, k] == pytest.approx(-3000.0, abs=1.0)
    tgt = rm.target_for_sector({"id": "K", "target_type": "RV"})
    # (a relative object starts from the ship's point, the apertures are 59 m from it: nose on within 0.01 deg)
    assert g.rcs_s_dbsm[0, k] == pytest.approx(tgt.aspect_table_db(g.f_s_ghz)[0] + 1.5, abs=1e-3)
    assert g.rcs_ku_dbsm[0, k] == pytest.approx(tgt.aspect_table_db(g.f_ku_ghz)[0] + 1.5, abs=1e-3)
    assert np.allclose(g.dir_ship[0, k], frames.unit(45.0, 5.0), atol=2e-4)
    assert g.range_km[0, k] == pytest.approx(500.0, abs=0.07)
    for j in (k, gi, d):
        if g.face[0, j] >= 0:
            f, _ = env.blockage(int(g.face[0, j]), g.dir_ship[0, j][None, :], "S")
            assert g.block_f[0, j] == pytest.approx(float(f[0]))
            assert g.masked[0, j] == (g.block_loss_db[0, j] > env.BLOCK_MASK_DB)
    r, v = geo.states_at(tr, 4.0)
    j = tr.row("G")
    want = math.degrees(math.acos(float(v[j] @ (r[0] - r[j]) / np.linalg.norm(v[j]) / np.linalg.norm(r[0] - r[j]))))
    assert g.aspect_deg[1, gi] == pytest.approx(want, abs=0.01)         # (seen from the apertures)
    assert rm.TARGETS["DEBRIS"].rotation_dps == pytest.approx(10.0)
    assert g.aspect_deg[2, d] == pytest.approx(g.aspect_deg[0, d], abs=0.5)     # one turn in 36 s
    lim = geo.RCS_TRUNC_SIGMAS * np.array([rm.target_for_sector({"id": x, "target_type": c}).rcs_spread_db
                                           for x, c in zip(g.ids, g.classes)])
    assert g.rcs_offset_db[k] == 1.5 and (np.abs(g.rcs_offset_db) <= lim + 1e-12).all()
    assert np.array_equal(geo.geometry(sc, tr, np.array([0.0])).rcs_offset_db, g.rcs_offset_db)


def test_rcs_truth_table():
    """Step F (F-1 to F-4): the FR truth table (assets/truth/rcs, SER_CALCULATOR/tools/export_truth.py) holds the radar's S
    and Ku bands on a 0.5 deg grid; sigma(psi) is PV at psi 0, PH at 90 deg and cos^2 PV + sin^2 PH + 2 sin cos C
    between; linear in power between two frequencies; aspect(): a direction to the radar along the body +Z is el 0 az
    0, +X az 90, +Y el 90, the field along the body Y at the nose psi 0 (V), along X psi 90 deg (H)."""
    from truth import rcs_truth as rt
    assert "FR" in rt.models() and rt.class_files().get("RV") == "FR"
    t = rt.table("FR")
    assert t.step == 0.5 and t.el[0] == -90.0 and t.el[-1] == 90.0 and t.az[0] == 0.0 and t.az[-1] == 359.5
    f, pv, ph, c = t.bands["Ku"]
    assert f[0] * 1e-9 <= 13.5 and f[-1] * 1e-9 >= 14.5
    i0 = int(np.argmin(np.abs(t.el)))
    one = np.array([1.0])
    for psi, want in ((0.0, pv[i0, 0, 1]), (math.pi / 2, ph[i0, 0, 1])):
        assert t.sigma_m2("Ku", f[1] * 1e-9, 0 * one, 0 * one, psi * one)[0] == pytest.approx(float(want), rel=1e-5)
    p = math.radians(30.0)
    want = math.cos(p) ** 2 * pv[i0, 0, 1] + math.sin(p) ** 2 * ph[i0, 0, 1] + 2 * math.sin(p) * math.cos(p) * c[i0, 0, 1]
    assert t.sigma_m2("Ku", f[1] * 1e-9, 0 * one, 0 * one, p * one)[0] == pytest.approx(float(want), rel=1e-5)
    mid = 0.5 * (f[1] + f[2]) * 1e-9
    assert t.sigma_m2("Ku", mid, 0 * one, 0 * one, 0 * one)[0] == pytest.approx(0.5 * float(pv[i0, 0, 1] + pv[i0, 0, 2]), rel=1e-5)
    # bilinear in el / az, az wrapping: half way between 359.5 and 0 deg
    e_ = np.array([0.25])
    want = 0.25 * float(pv[i0, -1, 1] + pv[i0, 0, 1] + pv[i0 + 1, -1, 1] + pv[i0 + 1, 0, 1])
    assert t.sigma_m2("Ku", f[1] * 1e-9, e_, np.array([359.75]), 0 * one)[0] == pytest.approx(want, rel=1e-5)
    eye = np.eye(3)[None]
    for d, e, el, az, psi in (((0, 0, 1), (0, 1, 0), 0.0, 0.0, 0.0), ((0, 0, 1), (1, 0, 0), 0.0, 0.0, 90.0),
                              ((1, 0, 0), (0, 1, 0), 0.0, 90.0, 0.0), ((0, 1, 0), (0, 0, -1), 90.0, None, None)):
        a = rt.aspect(eye, np.array([d], float), np.array([e], float))
        assert a[0][0] == pytest.approx(el, abs=1e-9)
        if az is not None:
            assert a[1][0] == pytest.approx(az, abs=1e-9) and math.degrees(a[2][0]) == pytest.approx(psi, abs=1e-9)


def test_geometry_reads_the_rcs_files(monkeypatch):
    """Step F (F-2, F-6, F-7): an RV reads its RCS from its class's file (FR) by its full attitude: nose on the ship,
    the RCS is the table at the nose for the angle of the transmitted field (the owner face's e_v) from its V (body
    Y); a roll of 90 deg swaps V and H; no class offset, the scenario's rcs_offset_db added; rcs_file "none" gives
    the class model back; an unknown rcs_file is refused (the perfect aim: no pointing jitter)."""
    from truth import rcs_truth as rt
    from truth import rv_pointing as kpt
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    base = {"class": "RV", "state": {"type": "relative", "range_km": 50.0, "phi_deg": 0.0, "eps_deg": 0.0,
                                      "v_close_mps": 0.0}}
    objs = [dict(base, id="A", attitude=[{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 0.0}}]),
            dict(base, id="B", attitude=[{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 90.0}}]),
            dict(base, id="C", rcs_offset_db=2.0,
                 attitude=[{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 0.0}}]),
            dict(base, id="N", rcs_file="none"),
            dict(base, id="W", rcs_file="none",
                 attitude=[{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 30.0}}]),
            dict(base, id="S", **{"class": "SHIP"})]
    sc = _orbit_sc(2.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr, np.array([1.0]))
    a, b, c, n = (g.ids.index(x) for x in "ABCN")
    assert g.rcs_file[a] == "FR" and g.rcs_file[n] == "" and g.rcs_offset_db[a] == 0.0 and g.rcs_offset_db[c] == 2.0
    assert g.aspect_deg[0, a] < 0.1                     # (aimed at the centre of gravity, seen from the apertures)
    m = tr.attitude("A", 1.0)
    r, _v = geo.states_at(tr, 1.0)
    los = r[tr.row("A")] - (r[0] + tr.attitude("ship", 1.0) @ geo.ARRAY_KM)
    los /= np.linalg.norm(los)
    fo = int(g.face[0, a])
    ev = tr.attitude("ship", 1.0) @ np.array(opt.face_frame(opt.FACE_PHI[fo])[2] if fo >= 0 else (0, 0, 1.0))
    ev = ev - (ev @ los) * los
    ev /= np.linalg.norm(ev)
    psi = math.atan2(float(ev @ m[:, 0]), float(ev @ m[:, 1]))          # nose on: V = body Y, H = body X
    t = rt.table("FR")
    el, az, _p = rt.aspect(m[None], -los[None], ev[None])
    for band, f, got in (("S", g.f_s_ghz, g.rcs_s_dbsm), ("Ku", g.f_ku_ghz, g.rcs_ku_dbsm)):
        want = t.dbsm(band, f, el, az, np.array([psi]))[0]
        assert got[0, a] == pytest.approx(want, abs=1e-6)
        assert got[0, c] == pytest.approx(got[0, a] + 2.0, abs=1e-6)
        mb = tr.attitude("B", 1.0)
        psi_b = math.atan2(float(ev @ mb[:, 0]), float(ev @ mb[:, 1]))
        assert abs(abs(math.degrees(psi_b - psi)) % 180.0 - 90.0) < 0.1
        el_b, az_b, p_b = rt.aspect(mb[None], -los[None], ev[None])         # (B sits where A does)
        assert math.degrees(p_b[0]) == pytest.approx(math.degrees(psi_b), abs=0.01)
        assert got[0, b] == pytest.approx(t.dbsm(band, f, el_b, az_b, p_b)[0], abs=1e-6)
    # el / az of the radar in the body frame (user, 6 December 2026): the ones read in the table (A), given for a
    # class model with a full attitude (W; N too: a standalone RV flies the attitude type thrust, D1), none for a
    # class model knowing its nose only (S, a ship without attitude); the preview agrees
    assert g.aspect_el_deg[0, a] == pytest.approx(el[0], abs=1e-9) and g.aspect_az_deg[0, a] == pytest.approx(az[0], abs=1e-9)
    cos_asp = math.cos(math.radians(g.aspect_el_deg[0, a])) * math.cos(math.radians(g.aspect_az_deg[0, a]))
    assert math.degrees(math.acos(min(1.0, cos_asp))) == pytest.approx(g.aspect_deg[0, a], abs=1e-6)
    w = g.ids.index("W")
    r_w = r[tr.row("W")] - (r[0] + tr.attitude("ship", 1.0) @ geo.ARRAY_KM)
    r_w /= np.linalg.norm(r_w)
    el_w, az_w, _p = rt.aspect(tr.attitude("W", 1.0)[None], -r_w[None], geo._frame_of_nose(-r_w[None])[..., 0])
    assert g.aspect_el_deg[0, w] == pytest.approx(el_w[0], abs=1e-9) and g.aspect_az_deg[0, w] == pytest.approx(az_w[0], abs=1e-9)
    s_ = g.ids.index("S")
    assert np.isfinite(g.aspect_el_deg[0, n]) and np.isnan(g.aspect_el_deg[0, s_]) and np.isnan(g.aspect_az_deg[0, s_])
    lz = geo.lazy_geometry(sc, tr)
    kz = int(np.argmin(np.abs(lz.t_s - 1.0)))
    for j in (a, w, n, s_):
        assert np.allclose([lz.aspect_el_deg[kz][j], lz.aspect_az_deg[kz][j]],
                           [g.aspect_el_deg[0, j], g.aspect_az_deg[0, j]], atol=1e-9, equal_nan=True)
    tgt = rm.target_for_sector({"id": "N", "target_type": "RV"})
    assert g.rcs_s_dbsm[0, n] == pytest.approx(tgt.aspect_table_db(g.f_s_ghz)[0] + g.rcs_offset_db[n], abs=0.05)
    bad = {"meta": {"name": "p", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 2.0, "step_s": 0.1},
           "ship": sc["ship"], "objects": [dict(base, id="X", rcs_file="NOPE")], "groups": []}
    assert any("rcs_file must be one of" in e for e in scn.validate(bad))


def test_rv_pointing_jitter_in_geometry(monkeypatch, tmp_path):
    """RV pointing jitter, J4 (user, 6 December 2026): an RV aiming at OWNSHIP no longer shows one frozen aspect:
    its angle off the nose oscillates (0.71 deg per axis, 1 sigma) and its RCS read in the FR table varies; the same
    at every run; Truth.attitude and the geometry agree; the preview's geometry gives the same; the trajectory is
    unchanged; a journal keeps the terms; jitter = false gives the perfect aim back."""
    from truth import engine
    from truth import rv_pointing as kpt
    objs = [{"id": "A", "class": "RV", "state": {"type": "relative", "range_km": 50.0, "phi_deg": 0.0,
                                                  "eps_deg": 0.0, "v_close_mps": 0.0},
             "attitude": [{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 0.0}}]}]
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr, np.arange(0.0, 20.0, 0.05))   # (finer than the record: the jitter is a function of t)
    a = g.ids.index("A")
    asp = g.aspect_deg[:, a]
    assert np.isfinite(asp).all() and 0.3 < float(np.std(asp)) and float(np.max(asp)) < 6.0
    assert len(np.unique(np.round(g.rcs_ku_dbsm[:, a], 3))) > 20
    assert float(np.ptp(g.rcs_ku_dbsm[:, a])) > 0.1
    g2 = geo.geometry(sc, prop.propagate(sc), g.t_s)
    assert np.array_equal(g2.aspect_deg[:, a], asp) and np.array_equal(g2.rcs_s_dbsm[:, a], g.rcs_s_dbsm[:, a])
    lz = geo.lazy_geometry(sc, tr)
    kz = int(np.argmin(np.abs(lz.t_s - 7.3)))
    t = float(lz.t_s[kz])                               # a recorded instant (the preview's)
    k = int(np.argmin(np.abs(g.t_s - t)))
    assert g.t_s[k] == pytest.approx(t, abs=1e-9)
    r, _v = geo.states_at(tr, t)
    los = r[tr.row("A")] - (r[0] + tr.attitude("ship", t) @ geo.ARRAY_KM)
    los /= np.linalg.norm(los)
    nose = tr.attitude("A", t)[:, 2]
    assert math.degrees(math.acos(min(1.0, float(-los @ nose)))) == pytest.approx(asp[k], abs=1e-6)
    assert lz.aspect_deg[kz][a] == pytest.approx(asp[k], abs=1e-9)
    assert lz.rcs_ku_dbsm[kz][a] == pytest.approx(g.rcs_ku_dbsm[k, a], abs=1e-9)
    path = str(tmp_path / "j.npz")
    engine.save_journal(path, sc, tr, g)
    _sc, tr2, _g, _n, _m = engine.load_journal(path)
    assert np.array_equal(tr2.att_jit, tr.att_jit)
    assert tr2.attitude("A", t) == pytest.approx(tr.attitude("A", t), abs=1e-12)
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    tr0 = prop.propagate(sc)
    assert np.array_equal(tr0.r_km, tr.r_km) and np.array_equal(tr0.att_q, tr.att_q)    # the flight unchanged
    g0 = geo.geometry(sc, tr0)
    assert float(np.max(g0.aspect_deg[:, a])) < 0.1

def test_occultation_and_shadow():
    """G7-G8: an object on the far side of the Earth is occulted by it, a near one is not; a ship behind the Earth
    from the Sun is in the umbra (the whole solar disk hidden), on the Sun side it is lit."""
    r0, v0 = prop.elements_to_state({"a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0, "argp_deg": 0.0,
                                     "nu_deg": 0.0}, MU)
    objs = [{"id": "FAR", "class": "ST", "state": {"type": "state", "r_km": list(-r0), "v_kms": list(-v0)}},
            {"id": "NEAR", "class": "ST", "state": {"type": "relative", "range_km": 100.0, "phi_deg": 0.0,
                                                    "eps_deg": 0.0, "v_close_mps": 0.0}}]
    sc = _orbit_sc(2.0, objs)
    g = geo.geometry(sc, prop.propagate(sc))
    assert g.occulted_by[0, g.ids.index("FAR")] == geo.BODIES.index("earth")
    assert g.occulted_by[0, g.ids.index("NEAR")] == -1
    T = eph.centuries_tt(scn.epoch(sc), 0.0)
    su = eph.sun_icrf_km(T)
    su /= np.linalg.norm(su)
    side = np.cross(su, [0.0, 0.0, 1.0])
    side /= np.linalg.norm(side)
    vc = math.sqrt(MU / 7000.0)
    for sign, want in ((-1.0, 1.0), (1.0, 0.0)):
        s = _orbit_sc(2.0)
        s["ship"]["orbit"] = {"type": "state", "r_km": list(sign * 7000.0 * su), "v_kms": list(vc * side)}
        gg = geo.geometry(s, prop.propagate(s))
        assert gg.ship_shadow[0] == pytest.approx(want)
        assert gg.body_radius_deg[0, 0] == pytest.approx(0.27, abs=0.01)


def test_ephemerides_against_meeus():
    """G8: Meeus, examples 25.a (Sun, 1992 October 13.0 TD: longitude 199.90988 deg, R 0.99766 AU) and 47.a (Moon,
    1992 April 12.0 TD: longitude 133.162655 deg, latitude -3.229126 deg, distance 368409.7 km); the precession
    matrix is the identity at J2000 and a rotation."""
    T = (2448908.5 - 2451545.0) / 36525.0
    lon, lat, d = eph.sun_ecliptic(T)
    assert lon == pytest.approx(199.90988, abs=2e-5) and d / eph.AU_KM == pytest.approx(0.99766, abs=1e-5)
    T = (2448724.5 - 2451545.0) / 36525.0
    lon, lat, d = eph.moon_ecliptic(T)
    assert lon == pytest.approx(133.162655, abs=1e-4) and lat == pytest.approx(-3.229126, abs=3e-3)
    assert d == pytest.approx(368409.7, abs=0.5)
    assert np.allclose(eph.precession_to_j2000(0.0), np.eye(3))
    m = eph.precession_to_j2000(0.5)
    assert np.allclose(m @ m.T, np.eye(3), atol=1e-12)


# ----------------------------------------------------------------------------- navigation, sky, journal (pass S4)
from radar.rf import sky as skym  # noqa: E402
from truth import engine  # noqa: E402
from sim import run as simrun  # noqa: E402

MISSION = os.path.join(os.path.dirname(__file__), "missions", "mission_example.json")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_navigation_without_errors_is_the_truth():
    """N1: without errors the message at t is the truth (attitude, state), every 1 / nav_rate_hz; the angular rate is
    the slew's (10 deg/s cruise about the ship's Y axis)."""
    sc = _att_sc(10.0, [{"t_s": 0.0, "attitude": _fixed()},
                        {"t_s": 1.0, "rate_dps": 10.0, "attitude": _fixed(60.0)}])
    tr = prop.propagate(sc)
    nav = engine.Navigation(sc, tr)
    ts = nav.times(0.0, 1.0)
    assert len(ts) == int(engine.NAV_RATE_HZ) + 1 and ts[1] == pytest.approx(1.0 / engine.NAV_RATE_HZ)
    msg = nav.message(4.23)
    assert frames.validate_nav([msg]) == []
    m = frames.quat_to_matrix(msg["q_ship_to_icrf"])
    assert att.angle_deg(m, tr.attitude("ship", 4.23)) < 1e-9
    r, v = geo.states_at(tr, 4.23)
    assert np.allclose(msg["r_km"], r[0], atol=1e-12) and np.allclose(msg["v_kms"], v[0], atol=1e-15)
    w = np.array(msg["w_ship_dps"])
    assert np.linalg.norm(w) == pytest.approx(10.0, rel=1e-3) and abs(abs(w[1]) - 10.0) < 0.01


def test_navigation_errors_statistics_and_latency():
    """N2-N3: with meta.nav_errors the attitude and rate errors are white with the sigmas of [repointing], the
    position and velocity offsets constant over the run, the message stamped t describes t - nav_latency_s; the same
    seed gives the same stream."""
    sc = _att_sc(30.0, [{"t_s": 0.0, "attitude": {"type": "prograde"}}])
    sc["meta"]["nav_errors"] = True
    tr = prop.propagate(sc)
    nav = engine.Navigation(sc, tr)
    ts = nav.times(1.0, 21.0)
    da, dw, dr = [], [], []
    for t in ts:
        m, w, r, _ = nav.state(float(t))
        tt = float(t) - engine.NAV_LATENCY_S
        da.append(att.rotvec(tr.attitude("ship", tt).T @ m))
        dw.append(w - engine.ship_rate_dps(tr, tt))
        dr.append(r - geo.states_at(tr, tt)[0][0])
    da, dw, dr = np.array(da), np.array(dw), np.array(dr)
    assert da.std(axis=0) == pytest.approx([engine.ATT_SIGMA_RAD] * 3, rel=0.1)
    assert dw.std(axis=0) == pytest.approx([engine.RATE_SIGMA_DPS] * 3, rel=0.1)
    assert np.allclose(dr, dr[0], atol=1e-12) and np.allclose(dr[0], nav.dr_km)
    assert 0.0 < np.linalg.norm(nav.dr_km) * 1e3 < 5.0 * engine.POS_SIGMA_KM * 1e3
    assert engine.Navigation(sc, tr).message(5.0) == nav.message(5.0)


def test_sky_and_mission_at_t():
    """N4-N9: the sky at t is a valid mission sky (Sun, Earth, Moon, galactic frame, the stand-off jammer at its range),
    the Earth's angular radius and surface Doppler of a circular orbit; the mission at t passes the mission-preparation
    checks with no sky / navigation alert."""
    sh = {"id": "EW", "class": "SHIP", "jammer": "SOJ_SHIP",
          "state": {"type": "relative", "range_km": 900.0, "phi_deg": 30.0, "eps_deg": 40.0, "v_close_mps": 0.0}}
    sc = _orbit_sc(5.0, [sh])
    sc["mission"] = MISSION
    tr = prop.propagate(sc)
    sky = engine.sky_at(sc, tr, 2.0)
    assert skym.validate(sky) == []
    b = {x["id"]: x for x in sky["bodies"]}
    assert {"SUN", "EARTH"} <= set(b) and b["SUN"]["type"] == "sun" and b["EARTH"]["type"] == "earth"
    assert b["EARTH"]["angular_radius_deg"] == pytest.approx(math.degrees(math.asin(6371.0 / 7000.0)), abs=0.05)
    assert abs(b["EARTH"]["closing_mps"]) < 20.0
    assert b["EARTH"]["closing_spread_mps"] == pytest.approx(7546.0 * 6371.0 / 7000.0, rel=0.01)
    assert sky["jammers"][0]["id"] == "EW" and sky["jammers"][0]["range_km"] == pytest.approx(900.0, rel=1e-3)
    m, alerts = engine.mission_at(sc, tr, 2.0)
    assert frames.validate(m) == [] and not [a for a in alerts if "deg from" in a]
    assert m["global"]["nav"][0]["central_body"] == "earth" and m["global"]["sky"] == sky


def test_radar_drift_meter():
    """RMPv2 R5-min M18: at t_nav the world has not moved from the plan (attitude 0 deg, every face's sky gap 0 dB);
    later, the attitude turned is the angle between the two attitudes and a face without a look has no gap."""
    from truth import radar_drift as rd
    sc = _orbit_sc(20.0, [])
    tr = prop.propagate(sc)
    meter = rd.DriftMeter(sc, tr, 2.0, -25.0)
    looks = {f: [(tuple(rd._FRAMES[f][0]), "S", 3.0), (tuple(rd._FRAMES[f][0]), "Ku", 15.0)] for f in range(3)}
    assert meter.attitude_deg(2.0) == pytest.approx(0.0, abs=1e-6)
    at_nav = meter.sky_db(2.0, looks)
    assert all(at_nav[f] == pytest.approx(0.0, abs=1e-9) for f in range(3)) and at_nav[3] is None
    m0, m1 = tr.attitude("ship", 2.0), tr.attitude("ship", 15.0)
    want = math.degrees(math.acos(np.clip((np.trace(m0.T @ m1) - 1.0) / 2.0, -1.0, 1.0)))
    assert meter.attitude_deg(15.0) == pytest.approx(want, abs=1e-5)
    later = meter.sky_db(15.0, looks)
    assert all(np.isfinite(later[f]) for f in range(3)) and later[3] is None


def test_journal_roundtrip_and_summary(tmp_path):
    """N10-N13: a run writes the journal and the summary next to the scenario; the journal reads back the scenario,
    the truth (exactly), the geometry (float32) and the 100 Hz navigation; the summary agrees with the geometry."""
    o = {"id": "K", "class": "RV", "state": {"type": "relative", "range_km": 50.0, "phi_deg": 45.0, "eps_deg": 5.0,
                                              "v_close_mps": 3000.0}}
    sc = _orbit_sc(20.0, [o], step=0.1)
    sc["meta"]["log_nav"] = True
    path = str(tmp_path / "run1.json")
    scn.save(sc, path)
    s = simrun.run(path)
    npz, js = engine.journal_paths(path)
    assert os.path.exists(npz) and json.load(open(js, encoding="utf-8"))["name"] == s["name"]
    sc2, tr, g, nav, meta = engine.load_journal(npz)
    ref = prop.propagate(scn.load(path))
    assert sc2["meta"]["name"] == sc["meta"]["name"] and meta["params_hash"] == engine.params_hash()
    assert np.array_equal(tr.r_km, ref.r_km, equal_nan=True) and tr.ids == ref.ids and tr.att_ids == ref.att_ids
    g_ref = geo.geometry(scn.load(path), ref)
    assert np.allclose(g.range_km, g_ref.range_km, rtol=1e-6, equal_nan=True)
    assert np.array_equal(g.face, g_ref.face) and g.ids == g_ref.ids
    assert len(nav["t_s"]) == int(20.0 * engine.NAV_RATE_HZ) + 1
    assert np.allclose(nav["r_km"][-1], ref.r_km[-1, 0])
    k = g.ids.index("K")
    ok = s["objects"][k]
    assert ok["range_min_km"] == pytest.approx(float(np.nanmin(g.range_km[:, k])), abs=1e-3)   # summary in m
    w = engine._weights(g.t_s)
    assert sum(ok["time_per_face_s"].values()) + ok["time_no_face_s"] == pytest.approx(float(w[g.exists[:, k]].sum()))


# ----------------------------------------------------------------------------- waypoint editor (W), 3D views and playback (S6, S7)
def _qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_manoeuvre_node():
    """The manoeuvre node (user, 29 October 2026): the impulse chosen in the box shows its node on its body's path;
    a handle held pulled changes the delta-v along its axis, the box shows it; a time typed in the box moves the node;
    the node dragged along the path changes the time; the body's planned trajectory follows at once."""
    app = _qt()
    from ui.common.scenario_tab import ActionList, ScenarioTab
    from ui.common import maneuver_node as mn
    tab = ScenarioTab()
    k = {"id": "K", "class": "RV", "manoeuvres": [{"type": "impulse", "t_s": 20.0, "dv_mps": [0.0, 0.0, 0.0],
                                                    "frame": "pnr"}],
         "state": {"type": "relative", "range_km": 300.0, "phi_deg": 40.0, "eps_deg": 10.0, "v_close_mps": 100.0}}
    sc = _orbit_sc(60.0, [k], step=0.1)
    tab._set_scenario(sc, None)
    v = tab.preview
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, prop.propagate(sc), geo.geometry(sc, prop.propagate(sc)), "test")
    tab.tree.setCurrentItem(tab.n_obj.child(0))
    ml = tab.form_holder.findChild(ActionList)
    ml.select(0)
    node, m = v.node, tab.sc["objects"][0]["manoeuvres"][0]
    assert node.target["m"] is m and v.truth.ids[node.row()] == "K" and node._screen is not None
    path0 = v._dyn[mn.NAME + "path"][1].points.copy()
    e = next(x for x in node._screen["ends"] if x["axis"] == 0 and x["sign"] > 0)      # prograde +, to its stop
    assert node._press(e["x"], e["y"])
    stop = mn.PULL_F * mn.NODE_PX * v.ui_scale
    node._move(e["x"] + e["sx"] * stop, e["y"] + e["sy"] * stop)
    node._drag["last"] -= 0.5                           # held 0.5 s
    node._tick()
    node._release(0.0, 0.0)
    assert m["dv_mps"][0] == pytest.approx(0.5 * mn.DV_RATE, rel=0.05) and abs(m["dv_mps"][1]) < 1e-9
    assert np.allclose([b.value() for b in ml.form.widgets["dv_mps"][1].boxes], m["dv_mps"], atol=1e-3)
    assert not np.allclose(v._dyn[mn.NAME + "path"][1].points[-1], path0[-1])
    ml.form.widgets["t_s"][1].setValue(30.0)            # the box -> the node
    c = node._preview()
    assert m["t_s"] == 30.0 and c["node"] is not None
    assert np.linalg.norm(c["node"][0] - geo.states_at(v.truth, 30.0)[0][v.truth.row("K")]) < 0.05
    s = node._screen                                    # the node dragged along its path
    assert node._press(s["cx"], s["cy"])
    base = node._drag["base"]
    j = len(base["t"]) // 2
    node._move(*node._display(base["pts"][j]))
    node._release(0.0, 0.0)
    assert m["t_s"] == pytest.approx(float(base["t"][j]), abs=0.5)
    assert scn.validate(tab.sc) == []

    class _Click:                                       # a click in the view, far from every body: on nothing
        def GetEventPosition(self):
            return (1, 1)

        def GetRepeatCount(self):
            return 0

        def GetShiftKey(self):                          # (B1 box selection: the click reads the modifiers)
            return 0

        def GetControlKey(self):
            return 0
    v._on_click(_Click(), None)
    assert node.target is None and ml.table.currentRow() == -1 and ml.form is None
    v.plotter.camera.Azimuth(10.0)                      # a camera change after: no former node drawn (no error)
    v._on_camera()
    ml.select(0)                                        # chosen again, then another element of the tree
    assert node.target is not None
    tab.tree.setCurrentItem(tab.n_ship)
    assert node.target is None
    v.plotter.close()
    app.processEvents()


def test_multitracks():
    """Multitracks (user, 29 October 2026): objects of one identity and class within MULTITRACK_PX of one another on
    screen are drawn as one symbol with a doubled outline, their number under it, one data box; another identity
    stays apart; a zoom in splits them; a click on one shows its members in the Info box."""
    app = _qt()
    from ui.common import sim_view as sv
    objs = [{"id": f"K{k}", "class": "RV", "identity": "hostile",
             "state": {"type": "relative", "range_km": 500.0 + 0.2 * k, "phi_deg": 30.0, "eps_deg": 10.0,
                       "v_close_mps": 0.0}} for k in range(4)]
    objs.append({"id": "F", "class": "RV", "identity": "friendly",
                 "state": {"type": "relative", "range_km": 500.3, "phi_deg": 30.0, "eps_deg": 10.0, "v_close_mps": 0.0}})
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    v = sv.SimView()
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    cl = v._multitracks(*v._mt_input)
    assert [(c["ident"], c["cls"], len(c["k"])) for c in cl] == [("hostile", "RV", 4)]
    assert sv.DYN + "sym_multi_hostile_RV.png" in v._dyn and v._lab[sv.DYN + "mt_n_hostile"]._last == ["4"]
    assert any(b.startswith("4 x RV") for b in v._lab[sv.DYN + "labels"]._last)
    assert len(v._screen_src[sv.DYN + "planned"][1]) == 2   # one path for the multitrack, one for F (not one per
    # member; the path's counts: it is drawn dashed)
    v.set_view("global")                        # (the lines of sight removed with their switch, user 13 Dec 2026)
    v.set_time(5.0)
    key = next(iter(v._mt_click))
    v.select(key)
    assert v.info.toPlainText().startswith("name	4 x RV") and "K3	" in v.info.toPlainText()
    v.select("K1")                                      # a member selected: the square around its multitrack
    assert np.allclose(v._sel_pt, v._mt_of["K1"])
    c = cl[0]["q"]
    cam = v.plotter.camera                              # zoomed in under MULTITRACK_OFF_KM: no multitrack for symbols
    cam.SetFocalPoint(*c)                               # within MULTITRACK_PX on screen, without data boxes...
    u = (np.asarray(cam.GetPosition()) - c) / np.linalg.norm(np.asarray(cam.GetPosition()) - c)
    d = 0.4 * sv.MULTITRACK_OFF_KM / (2.0 * np.tan(np.radians(0.5 * cam.GetViewAngle())))
    cam.SetPosition(*(c + d * u))
    v.plotter.renderer.ResetCameraClippingRange()
    xy, _ok = v._display_xy(np.array([geo.states_at(tr, 5.0)[0][tr.row(f"K{k}")] for k in range(2)]))
    v.cb_object_labels.setChecked(False)
    assert np.linalg.norm(xy[0] - xy[1]) < sv.MULTITRACK_PX and v._multitracks(*v._mt_input) == []
    v.cb_object_labels.setChecked(True)                 # ... but their boxes would overlap: one (user, 8 November 2026)
    assert [len(c_["k"]) for c_ in v._multitracks(*v._mt_input)] == [4]
    c = cl[0]["q"]                                      # zoomed in close: the multitrack splits
    cam.SetFocalPoint(*c)
    cam.SetPosition(*(c + 0.05 * (np.asarray(cam.GetPosition()) - c) / np.linalg.norm(np.asarray(cam.GetPosition()) - c)))
    v.plotter.renderer.ResetCameraClippingRange()
    v._draw_frame()
    split = v._multitracks(*v._mt_input)                # the four apart: only those whose boxes still overlap together
    bw, bh = v._mt_box_px(v._mt_input[0][v._mt_input[0] > 0])
    xy, _ok = v._display_xy(v._mt_input[1])
    assert all(len(c_["k"]) < 4 for c_ in split)
    for c_ in split:
        d = np.abs(xy[c_["k"]][:, None] - xy[c_["k"]][None])
        hit = (d[..., 0] < bw) & (d[..., 1] < bh)
        np.fill_diagonal(hit, False)
        assert hit.any(axis=1).all()                    # (each member's box on another's: a chain is one group)
    v.cb_object_labels.setChecked(False)                # without data boxes: none
    v._draw_frame()
    assert v._multitracks(*v._mt_input) == [] and not v._mt_click
    v.plotter.close()
    app.processEvents()


def test_grouping_toggle():
    """Display option "grouping" (user, 6 December 2026): on (default), close objects of one identity and class form
    a multitrack; off, every object keeps its own symbol and no multitrack is formed; greyed without the symbols;
    each view keeps its own setting."""
    app = _qt()
    from ui.common import sim_view as sv
    objs = [{"id": f"K{k}", "class": "RV", "identity": "hostile",
             "state": {"type": "relative", "range_km": 500.0 + 0.2 * k, "phi_deg": 30.0, "eps_deg": 10.0,
                       "v_close_mps": 0.0}} for k in range(4)]
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    v = sv.SimView()
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    assert v.cb_grouping.isChecked() and v.cb_grouping.isEnabled() and v._mt_click
    v.cb_grouping.setChecked(False)
    assert not v._mt_click and v._mt_input is None and not v._mt_of
    multi = v._dyn.get(sv.DYN + "sym_multi_hostile_RV.png")
    assert multi is None or not multi[2].GetVisibility()           # (the multitrack symbol hidden)
    assert v._dyn[sv.DYN + "sym_hostile_RV.png"][0] == 4          # (the four on their own)
    v.set_view("ship")                                  # VIEW-COMMON (14 Dec 2026): off there too
    assert not v.cb_grouping.isChecked()
    v.set_view("global")
    assert not v.cb_grouping.isChecked()
    v.cb_grouping.setChecked(True)
    assert v._mt_click
    v.cb_symbols.setChecked(False)
    assert not v.cb_grouping.isEnabled() and not v._mt_click
    v.cb_symbols.setChecked(True)
    assert v.cb_grouping.isEnabled() and v._mt_click
    v.plotter.close()
    app.processEvents()


def test_tactical_display_mode():
    """TAC DISP (user, 14 December 2026): VIEW-TOGGLES, TRUTH, RADAR DATA and TAC DISP three independent keys (any
    combination, never none; the Player starts with TAC DISP alone, tool.display.view_*_on; RADAR DATA and TAC DISP
    greyed until the radar runs); the truth's objects by TRUTH alone, the plots and tracks with RADAR DATA or TAC DISP,
    the symbols with TAC DISP; a track's symbol follows its own adopted identity ("pending"
    by default) and the CMS's most probable class from tool.display.tactical_class_min_prob on (the identity frame
    alone below it), never the truth; close tracks of one identity and class form a multitrack."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    from ui.common import view3d as v3
    thr = sv.TACTICAL_CLASS_MIN_PROB
    assert thr == float(P.get("tool.display.tactical_class_min_prob"))

    def name(t, multi=False):
        p = v3.track_symbol(t, thr, multi)
        return os.path.basename(p) if p else None
    assert name({"class_probs": {"RV": max(thr, 0.8)}}) == "pending_RV.png"
    assert name({"class_probs": {"RV": 0.99 * thr}}) == "frame_pending.png"
    assert name({"class_probs": {"RV": max(thr, 0.8)}, "identity": "hostile"}) == "hostile_RV.png"
    assert name({"identity": "suspect"}) == "frame_suspect.png"            # (no CMS answer yet)
    assert name({"class_probs": {"RV": max(thr, 0.8)}}, multi=True) == "multi_pending_RV.png"
    assert v3.tactical_symbol_path("nobody", "RV") is None                 # no file at all: the caller's dot
    v = sv.SimView()
    keys = v.radar_view_buttons
    assert list(keys) == ["truth", "radar", "tactical"] and keys["tactical"].text() == "TAC DISP"
    assert v.view_keys == {"truth": True, "radar": False, "tactical": False}          # (a view without the radar)
    assert keys["truth"].isEnabled() and not keys["tactical"].isEnabled() and not keys["radar"].isEnabled()
    assert sv.VIEW_KEYS_AT_START == {"truth": bool(P.get("tool.display.view_truth_on")),
                                     "radar": bool(P.get("tool.display.view_radar_data_on")),
                                     "tactical": bool(P.get("tool.display.view_tac_disp_on"))}
    v.set_view_keys(sv.VIEW_KEYS_AT_START)                                 # (the Player's start)
    assert all(keys[k].isChecked() == on for k, on in sv.VIEW_KEYS_AT_START.items())
    v.set_view_keys({"truth": False, "radar": False, "tactical": True})
    assert not v._radar_shows_truth() and not v._radar_shows_tracks()      # (before the radar runs: nothing)
    assert v.set_view_key("tactical", False) and keys["tactical"].isChecked()        # (the last key stays on)
    radar = v.radar
    v.radar = types.SimpleNamespace(active=True)                           # (the predicates only: no frame drawn)
    try:
        assert not v._radar_shows_truth() and v._radar_shows_plots()      # (TACDISP-PLOTS: plots by their keys)
        assert v._radar_shows_tracks() and v._tactical()
        v.set_view_key("radar", True)                                      # (both: the tracks once, as symbols)
        assert v._radar_shows_plots() and v._radar_shows_tracks() and v._tactical()
        assert not v.set_view_key("tactical", False)
        assert not v._radar_shows_truth() and v._radar_shows_plots() and v._radar_shows_tracks() and not v._tactical()
        v.set_view_key("truth", True)                                      # (overlaid, the former Both)
        assert v._radar_shows_truth() and v._radar_shows_plots() and not v._tactical()
        v.set_view_key("radar", False)
        assert v._radar_shows_truth() and not v._radar_shows_plots() and not v._radar_shows_tracks()
        assert v.view_keys == {"truth": True, "radar": False, "tactical": False}
    finally:
        v.radar = radar
    # the symbols drawn for tracks (their own fields only) at the places of four close objects
    objs = [{"id": f"K{k}", "class": "RV", "identity": "hostile",
             "state": {"type": "relative", "range_km": 500.0 + 0.2 * k, "phi_deg": 30.0, "eps_deg": 10.0,
                       "v_close_mps": 0.0}} for k in range(4)]
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    rows, pts = v._mt_input
    p0 = pts[rows > 0][:4]
    trs = [{"track": 1, "class_probs": {"RV": 0.9}}, {"track": 2, "class_probs": {"RV": 0.9}},
           {"track": 3, "class_probs": {"RV": 0.9}}, {"track": 4, "identity": "hostile", "class_probs": {"RV": 0.1}}]
    cl = v._track_clusters(p0, ["pending"] * 3 + ["hostile"], ["RV"] * 3 + [None])
    assert [(c["ident"], c["cls"], len(c["k"])) for c in cl] == [("pending", "RV", 3)]
    v._used = set()
    dots = v._track_symbols(trs, p0)
    assert not dots.any() and v._dyn[sv.DYN + "sym_trk_multi_pending_RV.png"][0] == 1    # (tracks: tag "trk_")
    assert v._dyn[sv.DYN + "sym_trk_frame_hostile.png"][0] == 1 and v._lab[sv.DYN + "mt_n_trk_pending"]._last == ["3"]
    v.cb_grouping.setChecked(False)
    v._used = set()
    dots = v._track_symbols(trs, p0)
    assert not dots.any() and v._dyn[sv.DYN + "sym_trk_pending_RV.png"][0] == 3
    v.plotter.close()
    app.processEvents()


def test_radar_keys_at_start_and_tactical_plots():
    """TACDISP-PLOTS (user, 14 December 2026): the radar display keys start as tool.display.radar_* say (S and Ku plots
    off, their datablocks on, beams and false alarms off); in TAC DISP the S and Ku plots follow their own keys, a
    datablock only with its band's plots."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    from radar.loop.player import Plot
    v = sv.SimView()
    keys = {"beams": v.bt_beams, "s_plots": v.bt_s_plots, "ku_plots": v.bt_ku_plots, "s_plot_data": v.bt_plot_data,
            "ku_plot_data": v.bt_ku_data, "false_alarms": v.bt_show_fa}
    for k, b in keys.items():
        assert b.isChecked() == bool(P.get(f"tool.display.radar_{k}")) == sv.RADAR_KEYS_AT_START[k], k
    sc = _orbit_sc(20.0, step=0.1)
    tr = prop.propagate(sc)
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    u = (1.0, 0.0, 0.0)
    plots = [(Plot(4.9, 0, "S", 300.0, -100.0, u, (300.0, 0.0, 0.0), False, 1), 1.0),
             (Plot(4.9, 0, "Ku", 310.0, -100.0, u, (310.0, 0.0, 0.0), False, -3, track=1), 1.0)]
    radar = v.radar
    v.radar = types.SimpleNamespace(active=True, plots_at=lambda t: plots, confirmed=lambda p: True,
                                    tracks=lambda: [], plot_status=lambda p: "confirmed")
    try:
        v.view_keys = {"truth": False, "radar": False, "tactical": True}

        def drawn():
            v._used = set()
            v._draw_detections()
            n = {}
            for sfx, band in (("", "S"), ("_ku", "Ku")):
                e = v._dyn.get(f"{sv.DYN}radar_plots_confirmed{sfx}")
                n[band] = e[0][0] if e is not None and e[2].GetVisibility() else 0
            lab = {b: f"{sv.DYN}radar_plot_data_{b}_pending" in v._used for b in ("S", "Ku")}
            return n, lab
        def setk(b, on):                                                   # (no frame drawn: the fake radar)
            b.blockSignals(True)
            b.setChecked(on)
            b.blockSignals(False)
        setk(v.bt_s_plots, True)
        setk(v.bt_ku_plots, False)
        setk(v.bt_plot_data, True)
        setk(v.bt_ku_data, True)
        n, lab = drawn()
        assert n == {"S": 1, "Ku": 0} and lab == {"S": True, "Ku": False}
        setk(v.bt_s_plots, False)
        setk(v.bt_ku_plots, True)
        n, lab = drawn()
        assert n == {"S": 0, "Ku": 1} and lab == {"S": False, "Ku": True}
        setk(v.bt_ku_data, False)
        assert drawn()[1] == {"S": False, "Ku": False}
    finally:
        v.radar = radar
    v.plotter.close()
    app.processEvents()


def test_plots_keep_the_ship_frame_of_their_instant(monkeypatch):
    """PLOT-FRAME (user, 14 December 2026): a plot detected before OWNSHIP turns (60 deg slew from t = 1 s) is placed
    with the ship's position and attitude of its own instant: in the global view its drawn point does not move as the
    shown time advances; in the ship view it is turned from the ship's axes of its instant to the shown ones."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    from radar.loop.player import Plot
    monkeypatch.setattr(prop, "LOG_STEP_S", 0.1)
    sc = _att_sc(12.0, [{"t_s": 0.0, "attitude": _fixed()}, {"t_s": 1.0, "rate_dps": 10.0, "attitude": _fixed(60.0)}])
    tr = prop.propagate(sc)
    v = sv.SimView()
    v.plotter.ren_win.SetSize(600, 400)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    u = np.array([0.6, 0.0, 0.8])
    plot = Plot(0.5, 0, "S", 300.0, 0.0, tuple(u), tuple(300.0 * u), False, 1)
    q = (sv.sgeo.ARRAY_KM + 300.0 * u)[None, :]
    radar = v.radar
    v.radar = types.SimpleNamespace(active=True, plots_at=lambda t: [(plot, 1.0)], confirmed=lambda p: True,
                                    tracks=lambda: [], plot_status=lambda p: "confirmed")
    try:
        v.view_keys = {"truth": False, "radar": True, "tactical": False}
        for b in (v.bt_s_plots, v.bt_show_fa):
            b.blockSignals(True)
            b.setChecked(True)
            b.blockSignals(False)
        got = []
        for t in (3.0, 9.0):                           # (global view: placed at its instant, fixed in ICRF)
            v.t = t
            v._used = set()
            v._draw_detections()
            got.append(np.asarray(v._dyn[f"{sv.DYN}radar_plots_confirmed"][1].points, float)[0].copy())
        assert np.allclose(got[0], got[1], atol=1e-6)
        assert np.allclose(got[0], v._ship_points(q, 0.5)[0], atol=1e-6)
        assert not np.allclose(got[0], v._ship_points(q, 9.0)[0], atol=1.0)    # (the ship turned 60 deg meanwhile)
    finally:
        v.radar = radar
    v.set_view("ship")
    rot = tr.attitude("ship", 0.5).T @ tr.attitude("ship", 9.0)
    p_ship = v._ship_points_of(q, np.array([0.5]), 9.0)
    assert np.allclose(p_ship, v._ship_points(q @ rot, 9.0), atol=1e-9)
    assert not np.allclose(p_ship, v._ship_points(q, 9.0), atol=1.0)
    v.plotter.close()
    app.processEvents()


def test_option_pairs_grey_their_second_key():
    """OPT-PAIRS (user, 14 December 2026): RDR VLMS | VLM DATA, S PLTS | S DATA, KU PLTS | KU DATA each on one line, the
    main key on the left; SHIP AXES | ARR ZONES first in the SHIP section. A main key off greys its second key, whose
    state is kept and applies again with the main key back on; the radar's keys greyed besides while no radar runs."""
    app = _qt()
    from ui.common import sim_view as sv
    v = sv.SimView()
    ship = dict(v._categories)["Ship"]
    kids = [w.findChildren(type(v.cb_axes)) for w in ship[:4] if not isinstance(w, tuple)]
    assert [k[0] if k else None for k in kids] == [v.cb_axes, v.cb_zones, v.cb_volumes, v.cb_volume_labels]
    radar = [w for w in dict(v._categories)["Radar"] if not isinstance(w, tuple)]
    order = [w.findChildren(type(v.cb_axes))[0] for w in radar]
    for main, sub in ((v.bt_s_plots, v.bt_plot_data), (v.bt_ku_plots, v.bt_ku_data)):
        assert order.index(sub) == order.index(main) + 1 and order.index(main) % 2 == 0     # (one line, main left)
    for main, sub in ((v.cb_volumes, v.cb_volume_labels), (v.bt_s_plots, v.bt_plot_data),
                      (v.bt_ku_plots, v.bt_ku_data)):
        main.setChecked(True)
        sub.setChecked(True)
        assert sub.isEnabled() or main is not v.cb_volumes        # (the radar's: greyed by their row, no radar)
        main.setChecked(False)
        assert not sub.isEnabled() and sub.isChecked()           # (greyed, its state kept)
        main.setChecked(True)
        assert sub.isChecked()
    for w in v._radar_opts:                                      # (the radar runs: the rows enabled)
        w.setEnabled(True)
    assert v.bt_plot_data.isEnabled() and v.bt_ku_data.isEnabled()
    v.bt_s_plots.setChecked(False)
    assert not v.bt_plot_data.isEnabled() and v.bt_ku_data.isEnabled()
    v.plotter.close()
    app.processEvents()


def test_view_options_common():
    """VIEW-COMMON (user, 14 December 2026): the display options are common to the global, ship and orbital views, the
    three durations included (30 s at start); a change in one holds in the others; the ship axes (and the button
    colour) stay each view's own (tool.display.view_<mode>)."""
    app = _qt()
    from ui.common import sim_view as sv
    assert set(sv.VIEW_OWN_KEYS) == {"ship_axes"}
    for mode, prof in sv.VIEW_PROFILES.items():
        assert {k: prof[k] for k in sv.VIEW_COMMON} == sv.VIEW_COMMON, mode
        assert prof["ship_axes"] == bool(P.get(f"tool.display.view_{mode}.ship_axes"))
    assert all(float(P.get(f"tool.display.view_common.{k}")) == 30.0
               for k in ("duration_s", "orbit_duration_s", "track_vel_duration_s"))
    sc = _orbit_sc(20.0, step=0.1)
    tr = prop.propagate(sc)
    v = sv.SimView()
    v.plotter.ren_win.SetSize(600, 400)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    assert v.view_mode == "global" and v.cb_volumes.isChecked() == bool(sv.VIEW_COMMON["mission_volumes"])
    v.cb_volumes.setChecked(not v.cb_volumes.isChecked())
    v.sp_dur.setValue(42.0)
    v.set_view("ship")
    assert v.cb_volumes.isChecked() != bool(sv.VIEW_COMMON["mission_volumes"])          # (the common option held)
    assert v.sp_dur.value() == 42.0                                                     # (the duration too)
    assert v.cb_axes.isChecked() == bool(sv.VIEW_PROFILES["ship"]["ship_axes"])          # (the axes the view's own)
    v.cb_axes.setChecked(not v.cb_axes.isChecked())
    v.set_view("orbital")
    assert v.cb_volumes.isChecked() != bool(sv.VIEW_COMMON["mission_volumes"]) and v.sp_dur.value() == 42.0
    assert v.cb_axes.isChecked() == bool(sv.VIEW_PROFILES["orbital"]["ship_axes"])
    v.set_view("ship")
    assert v.cb_axes.isChecked() != bool(sv.VIEW_PROFILES["ship"]["ship_axes"])
    v.plotter.close()
    app.processEvents()


def test_tree_and_view_selection():
    """The editor's tree and the 3D view choose the same body (user, 29 October 2026): a click on an object, on a
    group's member or on OWNSHIP chooses it (its group) in the tree, the view keeping the member clicked; a choice
    in the tree selects the body in the view."""
    app = _qt()
    from ui.common.scenario_tab import ScenarioTab
    from ui.common.sim_view import OWNSHIP
    tab = ScenarioTab()
    objs = [{"id": "A", "class": "RV", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 30.0,
                                                   "eps_deg": 10.0, "v_close_mps": 0.0}}]
    grp = [{"id": "G", "class": "DECOY", "n": 3, "around": "A", "pos_sigma_m": 50000.0, "vel_sigma_mps": 0.0}]
    sc = _orbit_sc(20.0, objs, grp, step=0.1)
    tab._set_scenario(sc, None)
    v = tab.preview
    v.plotter.ren_win.SetSize(900, 700)
    tr = prop.propagate(sc)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.cb_symbols.setChecked(False)                      # (no multitrack: every body its own target)
    v.set_time(5.0)
    r = geo.states_at(tr, 5.0)[0]

    def click(oid):
        xy = v._display_xy(r[tr.row(oid)][None])[0][0]

        class _C:
            def GetEventPosition(self):
                return tuple(xy)

            def GetRepeatCount(self):
                return 0

            def GetShiftKey(self):                      # (B1 box selection: the click reads the modifiers)
                return 0

            def GetControlKey(self):
                return 0
        v._on_click(_C(), None)
    click("A")
    assert tab.tree.currentItem() is tab.n_obj.child(0) and v.selected == "A"
    click("G#2")
    assert tab.tree.currentItem() is tab.n_grp.child(0) and v.selected == "G#2"   # the member clicked kept
    click("ship")
    assert tab.tree.currentItem() is tab.n_ship and v.selected == OWNSHIP
    tab.tree.setCurrentItem(tab.n_obj.child(0))         # the tree -> the view
    assert v.selected == "A"
    v.plotter.close()
    app.processEvents()


def test_manoeuvre_mark_selects_everywhere():
    """A click on a manoeuvre's mark on a path (user, 8 November 2026) chooses its body in the tree, its line in the
    action list and shows its node; a group's manoeuvre is marked on its first member; an appearance's mark chooses
    the body only."""
    app = _qt()
    from ui.common.scenario_tab import ActionList, ScenarioTab
    from ui.common.sim_view import OWNSHIP
    tab = ScenarioTab()
    objs = [{"id": "A", "class": "RV", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 30.0,
                                                   "eps_deg": 10.0, "v_close_mps": 0.0},
             "manoeuvres": [{"type": "impulse", "t_s": 8.0, "dv_mps": [1.0, 0.0, 0.0], "frame": "pnr"},
                            {"type": "impulse", "t_s": 14.0, "dv_mps": [0.0, 1.0, 0.0], "frame": "pnr"}]}]
    grp = [{"id": "G", "class": "DECOY", "n": 3, "around": "A", "pos_sigma_m": 50000.0, "vel_sigma_mps": 0.0,
            "t_appear_s": 2.0,
            "manoeuvres": [{"type": "impulse", "t_s": 12.0, "dv_mps": [0.0, 0.0, 1.0], "frame": "pnr"}]}]
    sc = _orbit_sc(20.0, objs, grp, step=0.1)
    sc["ship"]["manoeuvres"] = [{"type": "impulse", "t_s": 16.0, "dv_mps": [0.5, 0.0, 0.0], "frame": "pnr"}]
    tab._set_scenario(sc, None)
    v = tab.preview
    v.plotter.ren_win.SetSize(900, 700)
    tr = prop.propagate(tab.sc)
    v.show_run(tab.sc, tr, geo.geometry(tab.sc, tr), "test")
    v.cb_symbols.setChecked(False)
    v.set_time(1.0)
    refs = dict(zip(v._markers[2], v._marker_refs))
    assert refs["A impulse"] in (("objects", "A", 0), ("objects", "A", 1))
    assert refs["G#0 impulse"] == ("groups", "G", 0) and refs["ship impulse"] == ("ship", "ship", 0)

    def click_mark(label, t_mark):
        k = next(j for j, (x, t) in enumerate(zip(v._markers[2], v._markers[0])) if x == label and t == t_mark)
        xy = v._display_xy(v._markers[1][k][None])[0][0]

        class _C:
            def GetEventPosition(self):
                return tuple(xy)

            def GetRepeatCount(self):
                return 0

            def GetShiftKey(self):                      # (B1 box selection: the click reads the modifiers)
                return 0

            def GetControlKey(self):
                return 0
        v._on_click(_C(), None)
        app.processEvents()

    def shown():
        ml = tab.form_holder.findChild(ActionList)
        return ml.current, v.node.target["m"] if v.node.target is not None else None
    click_mark("A impulse", 14.0)
    assert tab.tree.currentItem() is tab.n_obj.child(0)
    assert shown() == (tab.sc["objects"][0]["manoeuvres"][1],) * 2
    click_mark("G#0 impulse", 12.0)
    assert tab.tree.currentItem() is tab.n_grp.child(0) and v.selected == "G#0"
    assert shown() == (tab.sc["groups"][0]["manoeuvres"][0],) * 2
    click_mark("ship impulse", 16.0)
    assert tab.tree.currentItem() is tab.n_ship and v.selected == OWNSHIP
    assert shown() == (tab.sc["ship"]["manoeuvres"][0],) * 2
    click_mark("G#1 appears", 2.0)                      # a body's event: the body only
    assert tab.tree.currentItem() is tab.n_grp.child(0) and v.selected == "G#1"
    v.plotter.close()
    app.processEvents()


def test_labels_behind_the_camera_blank():
    """A label whose point lies behind the camera is not drawn (user, 8 November 2026: vtkLabeledDataMapper drew it
    mirrored onto the screen, data boxes of bodies out of sight piled up in the sky); it comes back in front."""
    import pyvista as pv
    from ui.common.sim_view import _Labels
    p = pv.Plotter(off_screen=True, window_size=(400, 300))
    p.camera.position, p.camera.focal_point, p.camera.up = (0.0, 0.0, 10.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    lab = _Labels(p, "#ffffff", 12, box=True)
    lab.set(np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 20.0]]), ["front", "behind"])
    p.ren_win.Render()                                    # (pyvista renders nothing before a show)
    assert [lab.texts.GetValue(i) for i in range(2)] == ["front", ""] and lab._last == ["front", "behind"]
    p.camera.position = (0.0, 0.0, 30.0)                 # both in front now
    p.ren_win.Render()                                    # (pyvista renders nothing before a show)
    assert [lab.texts.GetValue(i) for i in range(2)] == ["front", "behind"]
    p.close()


def test_event_marks_follow_the_classification():
    """The events' marks on the paths are in their body's colour (its identity) and follow a change of
    classification, which needs no propagation (user, 29 October 2026)."""
    app = _qt()
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from ui.common import sim_view as sv
    o = {"id": "K", "class": "RV", "identity": "hostile", "t_appear_s": 5.0,
         "manoeuvres": [{"type": "impulse", "t_s": 10.0, "dv_mps": [1.0, 0.0, 0.0], "frame": "pnr"}],
         "state": {"type": "relative", "range_km": 300.0, "phi_deg": 30.0, "eps_deg": 10.0, "v_close_mps": 0.0}}
    sc = _orbit_sc(20.0, [o], step=0.1)
    tr = prop.propagate(sc)
    v = sv.SimView()
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    def marks():
        a = v._dyn[sv.DYN + "markers"][2]
        if not a.GetVisibility():
            return []
        a.GetMapper().Update()                          # the data as drawn (the pipeline runs at the render)
        return vtk_to_numpy(a.GetMapper().GetInput().GetPointData().GetArray("rgb")).tolist()
    assert marks() == [list(sv._rgb(sv.IDENTITY_COLORS["hostile"]))] * 2      # appears, impulse
    new = copy.deepcopy(sc)
    new["objects"][0]["identity"] = "friendly"
    v.set_scenario(new)
    assert v._mode is None and marks() == [list(sv._rgb(sv.IDENTITY_COLORS["friendly"]))] * 2   # (no run again)
    v.set_time(7.0)                                     # a past event's mark goes (user): the impulse's stays
    assert len(marks()) == 1 and v._lab[sv.DYN + "markers_lbl"]._last == ["K impulse"]
    v.set_time(12.0)
    assert marks() == []
    v.plotter.close()
    app.processEvents()


def test_equatorial_orbit():
    """A new central body puts the ship on a circular orbit in its equatorial plane, at 1.5 equatorial radii."""
    for name, b in scn.bodies().items():
        o = scn.equatorial_orbit(name)
        r, v = prop.elements_to_state(o, b["mu_km3_s2"])
        axes = scn.equator_axes(name)
        ra, dec = np.radians(b["pole_ra_deg"]), np.radians(b["pole_dec_deg"])
        pole = np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])
        assert np.linalg.norm(r) == pytest.approx(1.5 * b["r_eq_km"])
        h = axes @ np.cross(r, v)
        assert h / np.linalg.norm(h) == pytest.approx(-pole if name in ("venus", "uranus") else pole, abs=1e-9)
        assert axes @ axes.T == pytest.approx(np.eye(3), abs=1e-12) and np.linalg.det(axes) == pytest.approx(1.0)
    assert np.array_equal(scn.equator_axes("earth"), np.eye(3))


def test_state_to_elements():
    """P73: the state of elements gives them back; circular and equatorial orbits by the conventions of the docstring."""
    o = {"a_km": 7000.0, "e": 0.1, "i_deg": 120.0, "raan_deg": 40.0, "argp_deg": 300.0, "nu_deg": 77.0}
    el = prop.state_to_elements(*prop.elements_to_state(o, 398600.0), 398600.0)
    assert all(el[k] == pytest.approx(x, abs=1e-8) for k, x in o.items())
    o = {"a_km": 7000.0, "e": 0.0, "i_deg": 0.0, "raan_deg": 0.0, "argp_deg": 0.0, "nu_deg": 33.0}
    el = prop.state_to_elements(*prop.elements_to_state(o, 398600.0), 398600.0)
    assert el["i_deg"] == pytest.approx(0.0) and el["nu_deg"] == pytest.approx(33.0)


def test_action_list():
    """W1-W3: the attitude waypoints and the manoeuvres read as one chronological list (time, type, parameters), the
    waypoints sorted by time in the scenario (the first without a slew rate); an object of class RV flies waypoints
    on demand (toward the ship by default) and goes back to its class attitude without them."""
    app = _qt()
    from ui.common.scenario_tab import ActionList, FormWidget, ScenarioTab
    tab = ScenarioTab(view=False)
    tab.tree.setCurrentItem(tab.n_ship)
    wl = tab.form_holder.findChild(ActionList)
    wl._add_attitude()
    wl._add_attitude()
    assert [w["t_s"] for w in tab.sc["ship"]["attitude"]] == [0.0, 10.0, 20.0]
    form = wl.form_area.itemAt(0).widget()
    assert isinstance(form, FormWidget)
    form.widgets["t_s"][1].setValue(5.0)                 # the last point moved before the second
    ts = [w["t_s"] for w in tab.sc["ship"]["attitude"]]
    assert ts == [0.0, 5.0, 10.0] and "rate_dps" not in tab.sc["ship"]["attitude"][0]
    assert all("rate_dps" in w for w in tab.sc["ship"]["attitude"][1:])
    assert scn.validate(tab.sc) == []
    wl._add_manoeuvre("impulse")                         # at the playback time, 0 here
    wl.form.widgets["t_s"][1].setValue(7.0)              # placed between the waypoints, still selected
    wl._add_manoeuvre("singer")
    wl._add_manoeuvre("pn")
    cell = lambda r, c: wl.table.item(r, c).text()       # noqa: E731
    assert [cell(r, 0) for r in range(wl.table.rowCount())] == ["-", "0", "5", "7", "10", "-"]
    assert [cell(r, 1) for r in range(wl.table.rowCount())] == ["Random manoeuvres", "Attitude", "Attitude", "Impulse",
                                                                "Attitude", "Homing guidance"]
    # the ship's guidance toward the first target offered, never itself (a choice since 14 December 2026)
    assert cell(2, 2) == "prograde, 5 deg/s" and cell(5, 2) == "below 100 km, toward RV-1"
    assert tab.sc["ship"]["manoeuvres"][-1]["target"] == "RV-1"
    wl.select(3)
    wl.form.widgets["t_s"][1].setValue(20.0)             # the line follows its time, the form stays
    assert wl.table.currentRow() == 4 and wl.current["type"] == "impulse" and wl.form is not None
    for r in (5, 4, 3, 2, 1, 0, 0):                      # all removed but the ship's initial attitude
        wl.select(r)
        wl._remove()
    assert [w["t_s"] for w in tab.sc["ship"]["attitude"]] == [0.0] and tab.sc["ship"]["manoeuvres"] == []
    tab.add_object()                                    # RV-1
    tab.tree.setCurrentItem(tab.n_obj.child(0))
    wl = tab.form_holder.findChild(ActionList)
    o = tab.sc["objects"][0]
    wl._add_attitude()
    assert o["attitude"][0] == {"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 0.0}}
    assert scn.validate(tab.sc) == []
    wl._remove()
    assert "attitude" not in o and scn.validate(tab.sc) == []
    app.processEvents()


def test_sim_view_offscreen(tmp_path):
    """S6-S7: the view shows a propagated run in both views (Earth, Moon and Sun at their places, trajectories,
    objects, the linked mission's volumes; no lines of sight since 13 December 2026), centres on a body (OWNSHIP or an object) and zooms,
    lists the events, plays and steps, informs on an object and the ship, computes in the background and replays a
    journal."""
    app = _qt()
    from ui.common.sim_view import CENTRAL, DYN, OWNSHIP, VIEW_COLORS, VIEW_PROFILES, VOL, SimView
    objs = [{"id": "K", "class": "RV", "t_appear_s": 2.0, "manoeuvres": [{"type": "pn", "start_range_km": 30.0}],
             "state": {"type": "relative", "range_km": 60.0, "phi_deg": 45.0, "eps_deg": 5.0, "v_close_mps": 4000.0}},
            {"id": "D", "class": "DEBRIS", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 200.0,
                                                     "eps_deg": -10.0, "v_close_mps": 0.0}}]
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr)
    v = SimView()
    from infra import mission as cm
    v.set_mission(cm.load_mission(MISSION))           # D: the mission being edited, drawn in the ship view
    v.show_run(sc, tr, g, "test")
    assert not v.cb_di.isChecked() and "di_sphere" not in v._dyn      # INT DOM off at start (user, 15 Dec 2026)
    v.cb_di.setChecked(True)
    e = v._dyn["di_sphere"]
    from cms import threat as _th
    assert e[2].GetVisibility() and abs(float(np.linalg.norm(e[1].points - np.asarray(e[1].points).mean(axis=0), axis=1).max()) - _th.di_radius_km(v.mission)) < 1e-6 * _th.di_radius_km(v.mission) + 1e-3
    v.cb_di.setChecked(False)
    assert not e[2].GetVisibility()
    names = list(v.plotter.actors)
    assert DYN + "planned" in names and DYN + "planned_ship" in names
    import gc                             # UI size: the events' texts follow it, their dots keep their size
    gc.collect()
    tp = v._lab[DYN + "markers_lbl"].mapper.GetLabelTextProperty()
    f0, p0 = tp.GetFontSize(), v._dyn[DYN + "markers"][2].GetProperty().GetPointSize()
    v.set_ui_scale(1)
    assert tp.GetFontSize() > f0 and v._dyn[DYN + "markers"][2].GetProperty().GetPointSize() == p0
    v.set_ui_scale(-1)
    v.cb_events.setChecked(False)                       # "events" off: neither the marks nor their texts
    assert not v._dyn[DYN + "markers"][2].GetVisibility() and not v._lab[DYN + "markers_lbl"].actor.GetVisibility()
    v.cb_events.setChecked(True)
    assert v._dyn[DYN + "markers"][2].GetVisibility() and v._lab[DYN + "markers_lbl"].actor.GetVisibility()
    # the star background under the scene (its own renderer, layer 0), no constellation lines (user, 12 December 2026)
    assert v.sky.ren.GetLayer() == 0 and v.plotter.renderer.GetLayer() == 1 and v.sky.star_actors
    # the skybox off at start in every view (user, 13 December 2026: radar_system.toml skybox = false)
    assert not v.sky.star_actors[0].GetVisibility() and not v.sky.line_actor.GetVisibility()
    v.tg_sky.setChecked(True)                                          # the skybox switched on: the stars, no lines
    assert v.sky.star_actors[0].GetVisibility() and not v.sky.line_actor.GetVisibility()
    v.tg_sky.setChecked(False)                                        # plain background
    assert not v.sky.star_actors[0].GetVisibility() and not v.sky.line_actor.GetVisibility()
    assert any(n.startswith(DYN + "sym_") for n in names)              # the objects drawn by their symbols
    # the planned trajectories from t to the run's end, the trails of their chosen duration, the orbital vectors
    v.set_time(10.0)
    pl = v._dyn[DYN + "planned_ship"][1]
    assert np.allclose(pl.points[0], geo.states_at(tr, 10.0)[0][0]) and np.allclose(
        pl.points[-1], geo.states_at(tr, v.duration())[0][0])
    v.cb_trails.setChecked(True)                        # (off in the global profile, user 30 October 2026)
    v.sp_trail.setValue(5.0)
    assert DYN + "trails" not in v._dyn                 # no truth trail: the trails are the radar tracks' (user, 13 Dec)
    v.cb_planned.setChecked(False)
    assert not v.plotter.actors[DYN + "planned"].GetVisibility()
    v.cb_orbit.setChecked(True)
    v.sp_orbit.setValue(5.0)
    vel = v._dyn[DYN + "vel"][1].points                 # OWNSHIP's free fall (no manoeuvre here): its run path
    assert np.allclose(vel[0], geo.states_at(tr, 10.0)[0][0])
    assert np.linalg.norm(vel[v._dyn[DYN + "vel"][1].lines[0] - 1] - geo.states_at(tr, 15.0)[0][0]) < 1e-3
    v.cb_planned.setChecked(True)
    v.cb_orbit.setChecked(False)
    v.sp_trail.setValue(60.0)
    v.set_time(0.0)
    assert {"body_earth", "body_earth_atm", "body_moon", "body_sun"} <= set(names)
    # a celestial body selected: its orbit and those of the bodies orbiting it (user, 29 October 2026)
    from ui.common.sim_view import BODY_SEL
    def orbits():                                       # the orbits drawn: one actor each (its part near t)
        return sorted(n[len(DYN) + 6:-5] for n, e in v._dyn.items()
                      if n.startswith(DYN + "orbit_") and n.endswith("_near") and e[2].GetVisibility())
    # the orbits go with CEL OBJS (user, 13 December 2026: "celestial labels" and "all orbits" removed): on, every
    # shown body's orbit; off, none (the central body alone drawn)
    from ui.common.sim_view import BODY_PARENT
    assert v.cb_bodies.isChecked()                      # (on in the global profile, user 13 December 2026)
    assert len(orbits()) == len([b for b in BODY_PARENT if b in v._bodies_shown()])
    v.select(BODY_SEL + "Sun")                          # the Earth's orbit around the Sun passes through the Earth
    near = v._dyn[DYN + "orbit_earth_near"][1].points
    assert np.linalg.norm(near - v._bodies_at()["earth"], axis=1).min() < 1.0     # (km: its part near t)
    v.select(None)
    v.cb_bodies.setChecked(False)
    assert orbits() == [] and not v._actor("body_sun").GetVisibility()
    v.cb_bodies.setChecked(True)
    v.set_centre("Jupiter")                             # a click on a moon beside its planet: the planet (user)
    cam = v.plotter.camera
    f = np.asarray(cam.GetFocalPoint())
    u = np.asarray(cam.GetPosition()) - f
    cam.SetPosition(*(f + 5e8 * u / np.linalg.norm(u)))    # (far: Io a few px from Jupiter)
    v.plotter.renderer.ResetCameraClippingRange()
    io_xy = v.node._display(v._bodies_at()["io"])
    assert v._body_under(*io_xy) not in ("Jupiter", "Io")   # (hidden about the Earth: never picked)
    v.set_centre(CENTRAL)
    assert v._sun_light.positional and np.allclose(v._sun_light.position, v._bodies_at()["sun"])   # the Sun's light
    assert v._actor("body_jupiter").GetProperty().GetLighting() and not v._actor("body_sun").GetProperty().GetLighting()
    body_names = v._lab.get(DYN + "planet_lbl")         # the bodies' names follow CEL OBJS (user, 13 December 2026)
    v.cb_bodies.setChecked(False)
    assert body_names is None or not body_names.actor.GetVisibility()
    v.cb_bodies.setChecked(True)
    assert DYN + "sun" not in names                                    # no Sun arrow (the Sun is drawn)
    atm = v.plotter.actors["body_earth_atm"].user_matrix                 # the halo on the Earth, a bit larger
    assert np.allclose(atm[:3, 3], v.plotter.actors["body_earth"].user_matrix[:3, 3])
    u = v.plotter.actors["body_moon"].user_matrix
    assert np.linalg.norm(u[:3, 3]) == pytest.approx(np.linalg.norm(eph.moon_icrf_km(
        eph.centuries_tt(scn.epoch(sc), v.t))), rel=1e-9)                # the Moon at its true place
    T = eph.centuries_tt(scn.epoch(sc), v.t)
    assert np.allclose(v.plotter.actors["body_sun"].user_matrix[:3, 3], eph.sun_icrf_km(T), rtol=1e-9)   # 1 AU
    v.set_centre("Sun")
    assert np.allclose(v.plotter.camera.GetFocalPoint(), eph.sun_icrf_km(T), rtol=1e-9)
    v.set_centre(OWNSHIP)
    r0 = geo.states_at(tr, v.t)[0][0]
    assert np.allclose(v.plotter.camera.GetFocalPoint(), r0, atol=1e-3)
    d0 = v.plotter.camera.GetDistance()
    v.zoom(2.0)
    assert v.plotter.camera.GetDistance() == pytest.approx(d0 / 2.0, rel=1e-6)
    v.set_centre(CENTRAL)
    assert np.allclose(v.plotter.camera.GetFocalPoint(), 0.0, atol=1e-6)
    v._select(OWNSHIP)
    assert "altitude" in v.info.toPlainText()
    texts = [x for _t, x in v.events]
    assert any("K appears" in x for x in texts) and any("terminal guidance" in x for x in texts)
    assert len(v.slider._marks) == len(v.events) and v.slider._clusters()        # L4: marks on the slider
    v.set_view("ship")                           # ship view
    assert not v.tg_sky.isChecked() and v.cb_bodies.isChecked()  # the ship profile (skybox off at start: 13 Dec)
    v.cb_axes.setChecked(True)
    rings = v.cb_rings.isChecked()
    v.set_view("orbital")                                # VIEW-COMMON (user, 14 December 2026): the ship axes each
    assert v.cb_axes._on_color.name() == VIEW_COLORS["orbital"]       # view's own, the rest (durations too) common
    v.sp_dur.setValue(45.0)                              # one duration (user, 13 December 2026; 30 s at start)
    v.cb_rings.setChecked(not rings)                     # a common option changed in the orbital view
    v.set_view("ship")
    assert v.cb_axes.isChecked() and v.sp_dur.value() == 45.0
    assert v.cb_rings.isChecked() == (not rings)         # ... holds in the ship view
    v.set_view("global")
    assert v.cb_rings.isChecked() == (not rings) and v.cb_axes.isChecked() == VIEW_PROFILES["global"]["ship_axes"]
    v.cb_rings.setChecked(rings)
    v.set_view("orbital")
    assert v.sp_dur.value() == 45.0 and v.cb_rings.isChecked() == rings
    v.set_time(10.0)                                     # Recenter, orbital view: the ship, from the zenith, 0 deg up
    v.set_centre("K")
    v.plotter.camera.Roll(30.0)
    d_o = v.plotter.camera.GetDistance()
    v.recentre()
    assert v.centre == CENTRAL and np.allclose(v.plotter.camera.GetFocalPoint(), 0.0, atol=1e-9)
    assert np.allclose(v.plotter.camera.GetPosition(), [0.0, 0.0, d_o], rtol=1e-9)
    assert np.allclose(v.plotter.camera.GetViewUp(), [1.0, 0.0, 0.0], atol=1e-9)
    v.set_view("ship")
    v.set_time(10.0)
    names = list(v.plotter.actors)
    # no array-object lines (lines of sight): removed with their switch (user, 13 December 2026, 23f7516)
    assert DYN + "los" not in names and not hasattr(v, "cb_los") and any(n.startswith(VOL) for n in names)
    v.cb_vectors.setChecked(True)
    assert DYN + "nose" in v.plotter.actors
    box = v._lab[DYN + "labels"]._last    # the data boxes: name, altitude, orbital speed (+ range, Vc, CPA)
    assert not any(b.split("\n")[0] == v.own_name() for b in box)   # (no box for OWNSHIP: user, 15 Dec 2026)
    kb = [b for b in box if b.startswith("K\n")]
    assert kb and kb[0].startswith("K\naltitude ") and "\nclosing speed " in kb[0] and "\nclosest distance " in kb[0]
    jk, kk = v.g.ids.index("K"), v._k()                 # full: RCS S and Ku (dBsm, m2) and aspect at the record nearest t
    s_db, ku_db = float(v.g.rcs_s_dbsm[kk][jk]), float(v.g.rcs_ku_dbsm[kk][jk])
    assert f"\nRCS S {s_db:.1f} dBsm ({10.0 ** (s_db / 10.0):.3g} m²)" in kb[0]
    assert f"\nRCS Ku {ku_db:.1f} dBsm ({10.0 ** (ku_db / 10.0):.3g} m²)" in kb[0]
    el_k, az_k = (float(x[jk]) for x in v._el_az(kk))  # el / az when known, else the angle off the nose
    want = f"el {el_k:.1f} / az {az_k:.1f} deg" if np.isfinite(el_k) else f"{float(v.g.aspect_deg[kk][jk]):.1f} deg"
    assert kb[0].endswith(f"\naspect {want}")
    v.tg_object_full.setChecked(False)                 # partial: the id, the range and the closing speed only
    kb = [b for b in v._lab[DYN + "labels"]._last if b.startswith("K\n")]
    assert kb and kb[0].split("\n")[1].startswith("range ") and kb[0].split("\n")[2].startswith("closing speed ")
    assert kb[0].count("\n") == 2
    v.tg_object_full.setChecked(True)
    t_c, d_c, _ok = v._cpa_all()          # the boxes' closest approach agrees with the Info box's finer one
    fine = v._cpa(tr.row("K"), v.g.ids.index("K"))
    assert t_c[v.g.ids.index("K")] == pytest.approx(fine[0], abs=0.05)
    k_part = np.array(v._screen_pts["K"])  # range projection "full": the copies only, in the rings' plane
    v.tg_proj_full.setChecked(True)
    k_full = np.array(v._screen_pts["K"])
    assert abs(k_full[2]) < 1e-9 and np.linalg.norm(k_full) == pytest.approx(np.linalg.norm(k_part), rel=1e-9)
    assert not v.plotter.actors[DYN + "proj_arcs"].GetVisibility()
    v.tg_proj_full.setChecked(False)
    assert v.plotter.actors[DYN + "proj_arcs"].GetVisibility()
    v.select("K")                         # as the scenario tool's tree does: the square around it, its Info
    sq, cam = v._dyn[DYN + "select"][1].points.mean(axis=0), np.asarray(v.plotter.camera.GetPosition())
    q = v._screen_pts["K"]                    # on its line of sight (drawn nearer by the model's radius, 30 Oct 2026)
    assert np.allclose((sq - cam) / np.linalg.norm(sq - cam), (q - cam) / np.linalg.norm(q - cam), atol=1e-9)
    assert abs(np.linalg.norm(q - sq) - v._model_r_km) < 1e-6
    assert v.info.toPlainText().startswith("name	K")
    v.select(None)
    assert not v.plotter.actors[DYN + "select"].GetVisibility()
    cam = v.plotter.camera                # the axes keep their size on screen through a zoom (no new frame)
    if v.cb_axes.isChecked():
        L0 = np.linalg.norm(v._dyn[DYN + "ship_axes"][1].points[3])
        v.zoom(2.0)
        assert np.linalg.norm(v._dyn[DYN + "ship_axes"][1].points[3]) == pytest.approx(L0 / 2.0, rel=1e-6)
    v.set_centre("K")                     # Recentre, ship view: back to the view at start, zoom and roll undone
    v.zoom(2.0)
    cam.Roll(30.0)
    v.recentre()
    assert v.centre == CENTRAL and np.allclose(cam.GetFocalPoint(), 0.0, atol=1e-9)
    p_home, up_home = np.array(cam.GetPosition()), np.array(cam.GetViewUp())
    assert np.allclose(up_home, [0.0, 0.0, 1.0], atol=1e-9)
    v._ship_home()
    assert np.allclose(cam.GetPosition(), p_home, rtol=1e-9)
    v.set_centre("K")                   # ship view centred on an object
    assert np.allclose(v.plotter.camera.GetFocalPoint(), v._screen_pts["K"], atol=1e-9)
    v.set_centre(CENTRAL)
    from ui.common import sim_view as sv_
    # 1:1 scale (the only one, user 29 October 2026): an object at its true range (km) from the ship
    v.set_time(10.0)
    r, _ = geo.states_at(tr, 10.0)
    assert np.linalg.norm(v._screen_pts["K"]) == pytest.approx(np.linalg.norm(r[tr.row("K")] - r[0]), rel=1e-9)
    assert any(n.startswith(VOL) for n in v.plotter.actors) and DYN + "ship_axes" in v.plotter.actors
    v.cb_bodies.setChecked(True)                         # celestial objects at 1:1: the Moon at its true range
    # (its place as drawn: a body under the mark size is a dot, its sphere not placed; user 12 December 2026)
    c_moon = v._planets_drawn["moon"][0]
    T = eph.centuries_tt(scn.epoch(sc), 10.0)
    assert np.linalg.norm(c_moon) == pytest.approx(np.linalg.norm(eph.moon_icrf_km(T) - r[0]), rel=1e-6)
    sun_dot = v._lab.get(DYN + "planet_lbl")             # its sphere, or its dot and name when under 3 px (user)
    assert v.plotter.actors[DYN + "sbody_sun"].GetVisibility() or (
        sun_dot is not None and sun_dot.actor.GetVisibility() and "Sun" in sun_dot._last)
    # a camera move keeps the spheres placed at this instant (user, 12 December 2026: the Moon vanished)
    shown = {b: v.plotter.actors[DYN + "sbody_" + b].GetVisibility() for b in v._sbody_placed}
    v.plotter.camera.Azimuth(30.0)
    v._planet_marks()
    assert shown and all(v.plotter.actors[DYN + "sbody_" + b].GetVisibility() == on for b, on in shown.items())
    v.cb_bodies.setChecked(False)
    assert not v.plotter.actors[DYN + "sbody_sun"].GetVisibility()
    # mouse rotation as a turntable: azimuth about the ship's Z, elevation about the screen's horizontal, one rate and
    # no roll wherever the drag starts
    iren =v.plotter.iren.interactor
    v.plotter.ren_win.SetSize(900, 700)                 # offscreen: the window has no size of its own
    w, h = v.plotter.ren_win.GetSize()
    assert w > 0 and h > 0
    cam = v.plotter.camera

    def drag(p0, p1, button="Right"):                   # the scenario tool turns the view by the right button
        iren.SetEventInformation(int(p0[0]), int(p0[1]), 0, 0)
        iren.InvokeEvent(f"{button}ButtonPressEvent")
        for a in np.linspace(0.0, 1.0, 6)[1:]:
            iren.SetEventInformation(int(p0[0] + a * (p1[0] - p0[0])), int(p0[1] + a * (p1[1] - p0[1])), 0, 0)
            iren.InvokeEvent("MouseMoveEvent")
        iren.InvokeEvent(f"{button}ButtonReleaseEvent")
        from ui.common import camera_util
        camera_util.flush_turn(v.plotter.iren.style)    # the glide's end at once
    p_left = np.array(cam.GetPosition())
    drag((0.3 * w, 0.5 * h), (0.6 * w, 0.5 * h), "Left")    # a plain left drag leaves the camera alone
    assert np.allclose(cam.GetPosition(), p_left)
    def look():                                         # the line of sight, the screen's horizontal
        fwd = np.array(cam.GetDirectionOfProjection())
        s = np.cross(fwd, cam.GetViewUp())               # (the view up may not be normal to fwd at the start)
        return fwd, s / np.linalg.norm(s)

    def angle(a, b):
        return math.degrees(math.acos(np.clip(a @ b, -1, 1)))
    d0, s0 = look()
    drag((0.97 * w, 0.4 * h), (0.97 * w, 0.6 * h))      # at the edge of the view: elevation only, the usual rate
    d1, s1 = look()
    px = int(0.6 * h) - int(0.4 * h)
    assert angle(d0, d1) == pytest.approx(sv_.TURN_DEG_PX * px, abs=0.3)        # (a pixel of rounding)
    assert angle(s0, s1) < 1e-6 and abs(s1[2]) < 1e-9
    # azimuth spokes every 45 deg in the rings' plane, from the ship's centre, labelled 0..315 deg
    v._draw_frame()
    spk = v._dyn[DYN + "spokes"]
    assert spk[2].GetVisibility() and len(spk[1].points) == 16
    ends = spk[1].points[8:]
    assert np.allclose(ends[:, 2], 0.0) and np.allclose(spk[1].points[:8], 0.0)
    ang = np.degrees(np.arctan2(ends[:, 1], ends[:, 0])) % 360.0
    assert np.allclose(ang, np.arange(0.0, 360.0, 45.0), atol=1e-6)
    assert v._lab[DYN + "spokes_lbl"]._last == [f"{a}°" for a in range(0, 360, 45)]
    # the rotations turn about the ship's centre, the centre of the rings; "Recentre" undoes a pan
    assert np.allclose(cam.GetFocalPoint(), 0.0, atol=1e-9)
    ring = v._dyn[DYN + "rings"][1].points
    assert np.allclose(ring[:sv_.RING_POINTS - 1].mean(axis=0), 0.0, atol=1e-6 * np.abs(ring).max())
    lbl = v._lab[DYN + "rings_lbl"]                     # each ring's value at the azimuths 0 and 180
    assert np.allclose(lbl._pts[0::2, 0], -lbl._pts[1::2, 0]) and (lbl._pts[0::2, 0] > 0.0).all()
    assert lbl._last[0::2] == lbl._last[1::2]
    c_h, r_h = lbl._pts[0] * [1.0, 0.0, 0.0], 0.2 * lbl._pts[0, 0]     # a body cutting a ring: its hidden part dotted
    v._planets_drawn = {"test": (c_h, r_h)}
    v._update_rings()
    arcs = v._screen_src[DYN + "rings_hidden"][0]
    assert len(arcs) and (np.linalg.norm(arcs - c_h, axis=1) > 0.999 * r_h).all()     # in front of the body
    assert v._dyn[DYN + "rings_hidden"][2].GetVisibility()
    in_body = v._in_front(c_h[None])                    # a projection inside a body: shown in front of it
    assert np.linalg.norm(in_body[0] - c_h) > 0.999 * r_h
    v._planets_drawn = {}
    v._update_rings()
    assert not len(v._screen_src[DYN + "rings_hidden"][0])
    pan = np.array([0.3, -0.2, 0.1])                    # a pan: the camera and its focal point moved together
    cam.SetFocalPoint(*(np.array(cam.GetFocalPoint()) + pan))
    cam.SetPosition(*(np.array(cam.GetPosition()) + pan))
    v.recentre()
    assert np.allclose(cam.GetFocalPoint(), 0.0, atol=1e-9) and np.allclose(v.plotter._pivot, 0.0)
    d1, s1 = look()
    drag((0.97 * w, 0.9 * h), (0.97 * w - 200, 0.9 * h))   # in a corner: azimuth only, the usual rate
    d2, s2 = look()
    assert angle(s1, s2) == pytest.approx(sv_.TURN_DEG_PX * 200.0, abs=0.5) and abs(s2[2]) < 1e-9
    assert d2[2] == pytest.approx(d1[2], abs=1e-9)
    drag((0.5 * w, 0.95 * h), (0.5 * w, 0.05 * h))         # far: stopped at the pole, the view not turned over
    drag((0.5 * w, 0.95 * h), (0.5 * w, 0.05 * h))
    assert np.allclose(look()[0], [0.0, 0.0, -1.0], atol=1e-6) and abs(look()[1][2]) < 1e-6
    v.recentre()
    v._select("K")
    assert "range" in v.info.toPlainText() and "radar cross section (S band)" in v.info.toPlainText()
    v.step(1)
    assert v.t == pytest.approx(11.0)
    v.toggle_play()
    v._wall -= 0.1
    v._tick()
    v.toggle_play()
    assert v.t > 11.0 and not v.timer.isActive()
    v.set_view("global")
    v.pending = scn.normalise(sc)
    v.propagate()                                       # the scenario editor: its preview at the next turn
    t_end = time.perf_counter() + 60.0
    while v._mode != "preview" and time.perf_counter() < t_end:
        app.processEvents()
    assert v._mode == "preview" and v.status.text().startswith("preview (approximate)")
    assert isinstance(v.g, geo.LazyGeometry) and v.truth.t_s[-1] == pytest.approx(20.0)
    v.stop_background()
    npz = str(tmp_path / "j.npz")
    engine.save_journal(npz, sc, tr, g)
    sc2, tr2, g2, _n, _m = engine.load_journal(npz)
    v.show_run(sc2, tr2, g2, "journal")
    assert v.g.ids == g.ids
    app.processEvents()


# ----------------------------------------------------------------------------- the other bodies (O1-O5)
def test_third_body_attraction(monkeypatch):
    """O1-O3: the Moon and the Sun pull a low-orbit object by ~1e-6 m/s2 (tidal 2 mu r / d^3 along their line), the
    differential term vanishes at the centre, the gridded positions match the ephemeris within 1 m; a high orbit
    drifts by kilometres in a day under them, and the propagation without them is the old one."""
    from datetime import datetime, timezone
    ep = datetime(2050, 1, 1, tzinfo=timezone.utc)
    tb = prop.ThirdBodies("earth", ep, 3600.0)
    for t in (0.0, 1234.5, 3599.0):
        T = eph.centuries_tt(ep, t)
        assert np.allclose(tb.positions(t), [eph.moon_icrf_km(T), eph.sun_icrf_km(T)] +
                           ([eph.planet_icrf_km(p, T) for p in eph.PLANETS] if prop.PLANETS_GRAVITY else []) +
                           ([eph.satellite_icrf_km(m, T) for m in eph.MOON_NAMES] if prop.MOONS_GRAVITY else []),
                           atol=1e-3)
    assert np.allclose(tb.accel(np.zeros((1, 3)), 0.0), 0.0, atol=1e-20)
    rm_ = tb.positions(0.0)[0]
    u = rm_ / np.linalg.norm(rm_)
    moon_only = prop.ThirdBodies("earth", ep, 3600.0)
    moon_only.mu = np.r_[tb.mu[0], np.zeros(len(tb.mu) - 1)]
    a_moon = float(np.linalg.norm(moon_only.accel(7000.0 * u[None, :], 0.0)[0]))
    assert a_moon == pytest.approx(2.0 * tb.mu[0] * 7000.0 / np.linalg.norm(rm_) ** 3, rel=0.03)
    a_all = 1e3 * float(np.linalg.norm(tb.accel(7000.0 * u[None, :], 0.0)[0]))
    assert 1e-7 < a_all < 1e-5
    geo_orbit = {"type": "elements", "a_km": 42164.0, "e": 0.0, "i_deg": 0.1, "raan_deg": 0.0, "argp_deg": 0.0,
                 "nu_deg": 0.0}
    sc = _orbit_sc(86400.0, step=10.0)
    sc["ship"]["orbit"] = geo_orbit
    with_tb = prop.propagate(sc)
    monkeypatch.setattr(prop, "THIRD_BODY", False)
    without = prop.propagate(sc)
    drift = float(np.linalg.norm(with_tb.r_km[-1, 0] - without.r_km[-1, 0]))
    assert 1.0 < drift < 200.0


def test_planets():
    """The planets (user, 29 October 2026): JPL approximate elements within 0.2 % of the known distances at three
    close approaches; each one pulls the objects (sim.planets_gravity), by far less than the Sun."""
    from datetime import datetime, timezone

    def T(y, m, d):
        return eph.centuries_tt(datetime(y, m, d, tzinfo=timezone.utc), 0.0)
    for name, date, km in (("mars", (2003, 8, 27), 55.76e6), ("mars", (2018, 7, 31), 57.59e6),
                           ("jupiter", (2022, 9, 26), 591.0e6)):
        assert np.linalg.norm(eph.planet_icrf_km(name, T(*date))) == pytest.approx(km, rel=2e-3)
    for p in eph.PLANETS:                                # within their perihelion and aphelion
        a, e = eph.PLANET_ELEMENTS[p][0][:2]
        r = np.linalg.norm(eph.planet_helio_icrf_km(p, 0.5)) / eph.AU_KM
        assert a * (1 - e) * 0.99 < r < a * (1 + e) * 1.01
    ep = datetime(2050, 1, 1, tzinfo=timezone.utc)
    tb = prop.ThirdBodies("earth", ep, 600.0)
    if prop.PLANETS_GRAVITY:
        assert tb.names[2:2 + len(eph.PLANETS)] == eph.PLANETS
        x = np.array([[7000.0, 0.0, 0.0]])
        sun_only = prop.ThirdBodies("earth", ep, 600.0)
        sun_only.mu = np.r_[0.0, tb.mu[1], np.zeros(len(tb.mu) - 2)]
        planets = prop.ThirdBodies("earth", ep, 600.0)
        planets.mu = np.r_[0.0, 0.0, tb.mu[2:]]               # (and the moons, sim.moons_gravity)
        assert 0.0 < np.linalg.norm(planets.accel(x, 0.0)) < 1e-4 * np.linalg.norm(sun_only.accel(x, 0.0))


def test_major_moons():
    """The major moons (user, 29 October 2026): JPL mean elements; their mean longitude rates read the table's period
    right (Jupiter's: the mean anomaly's, the others: sidereal; Phobos, Deimos, Triton from their IAU synchronous
    rotation) within 1e-3 deg/day of the known mean motions; the Laplace resonance of Io, Europa and Ganymede holds
    near 180 deg; Phobos' shape model in its body frame (its long axis X), its X toward Mars; they pull the objects
    (sim.moons_gravity)."""
    known = {"io": 203.4890, "europa": 101.3747, "ganymede": 50.3176, "callisto": 21.5711, "mimas": 381.9945,
             "enceladus": 262.7319, "titan": 22.5770, "phobos": 1128.8446, "triton": 61.2573, "ariel": 142.8356}
    for n, lam in known.items():
        assert sum(eph._precession(n)) == pytest.approx(lam, abs=1e-3)
    from datetime import datetime, timezone
    T = eph.centuries_tt(datetime(2050, 1, 1, tzinfo=timezone.utc), 0.0)
    frame = eph._plane(eph._radec(268.1, 64.5))

    def lon(n, t):
        x = frame.T @ eph.satellite_planetocentric_km(n, t)
        return np.radians(np.degrees(np.arctan2(x[1], x[0])))
    z = np.mean([np.exp(1j * (lon("io", T + d) - 3 * lon("europa", T + d) + 2 * lon("ganymede", T + d)))
                 for d in np.linspace(0, 7.155588 / 36525, 60)])
    assert abs(np.degrees(np.angle(z)) % 360 - 180.0) < 20.0
    for n in eph.MOON_NAMES:                             # within their periapsis and apoapsis
        el = eph._MOONS[n]
        r = np.linalg.norm(eph.satellite_planetocentric_km(n, T))
        assert el["a_km"] * (1 - el["e"]) * 0.999 < r < el["a_km"] * (1 + el["e"]) * 1.001
    from ui.common import sim_view as sv
    mesh = sv._phobos_mesh()
    if mesh is not None:
        ext = np.ptp(mesh.points, axis=0)
        assert ext[0] > ext[1] > ext[2] and 20.0 < ext[0] < 30.0      # long axis X, short Z (its pole)
    if prop.MOONS_GRAVITY:
        tb = prop.ThirdBodies("earth", datetime(2050, 1, 1, tzinfo=timezone.utc), 600.0)
        assert tb.names[-len(eph.MOON_NAMES):] == eph.MOON_NAMES


def test_any_central_body():
    """Any celestial body as the scenario's central body (user, 30 October 2026): the others pull (the Earth among
    them), a low orbit around Europa stays near circular under Jupiter's tide, the geometry adds the central body
    and its planet as occulters, the mission exports with its navigation around it."""
    for central, alt in (("europa", 100.0), ("jupiter", 2.0e5), ("sun", 1.0e8)):
        R = scn.bodies()[central]["radius_km"]
        sc = {"meta": {"name": central, "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 1200.0, "step_s": 1.0},
              "central_body": central, "mission": os.path.abspath(MISSION),
              "ship": {"orbit": {"type": "elements", "a_km": R + alt, "e": 0.0, "i_deg": 30.0, "raan_deg": 0.0,
                                 "argp_deg": 0.0, "nu_deg": 0.0}}, "objects": [], "groups": []}
        assert scn.validate(sc) == []
        sc = scn.normalise(sc)
        tr = prop.propagate(sc)
        assert tr.body.name == central and "earth" in prop.ThirdBodies(central, scn.epoch(sc), 60.0).names
        r = np.linalg.norm(tr.r_km[:, 0], axis=1)
        assert np.all(np.abs(r - (R + alt)) < 1e-3 * (R + alt))
        g = geo.geometry(sc, tr)
        assert g.body_names[:3] == ["sun", "earth", "moon"] and (central == "sun" or central in g.body_names)
        if central == "europa":
            assert "jupiter" in g.body_names
        m, _alerts = engine.mission_at(sc, tr, 600.0)
        nav = m["global"]["nav"]
        assert nav[0]["central_body"] == central and frames.validate_nav(nav) == []


def test_box_selection_of_tracks():
    """Box selection (user, 15 December 2026, B1-B9): the tracks drawn inside a left-drag box selected (a multitrack's
    symbol inside brings its members), one track as a click, several under one key with a square each and the
    "N TRACKS" Info; the track menu for several: checked when every track has the entry, enabled when any can."""
    app = _qt()  # noqa: F841 -- (kept alive while the view lives)
    from ui.common import sim_view as sv
    rows = [{"manual": True, "identity": "hostile"}, {"manual": True, "identity": "hostile"}]
    ent = sv.operator_menu_entries_many(rows)
    hostile = next(e for e in ent["Classification"] if e[1] == "hostile")
    assert hostile[2] and hostile[3]
    ent = sv.operator_menu_entries_many(rows + [{}])
    assert not next(e for e in ent["Classification"] if e[1] == "hostile")[2]
    assert next(e for e in ent["Classification"] if e[1] == "")[3]          # (removal: some can)
    assert sv.selected_tracks(sv.TRACKS_SEL + "3|7") == [sv.TRACK_SEL + "3", sv.TRACK_SEL + "7"]
    assert sv.selected_tracks(sv.TRACK_SEL + "4") == [sv.TRACK_SEL + "4"] and sv.selected_tracks("ALPHA") == []
    v = sv.SimView()
    v.plotter.ren_win.SetSize(800, 600)                 # (offscreen: no size until shown)
    ren = v.plotter.renderer

    def disp(w):
        ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
        ren.WorldToDisplay()
        return ren.GetDisplayPoint()[:2]
    foc = np.asarray(v.plotter.camera.GetFocalPoint(), float)
    right = np.cross(np.asarray(v.plotter.camera.GetDirectionOfProjection()), np.asarray(v.plotter.camera.GetViewUp()))
    d = 0.05 * v.plotter.camera.GetDistance()
    pts = {sv.TRACK_SEL + str(k): foc + (k - 2) * d * right for k in range(5)}
    v._track_pts = pts
    v._trk_clusters = [(pts[sv.TRACK_SEL + "4"], [sv.TRACK_SEL + "4", sv.TRACK_SEL + "9"])]
    xs = [disp(pts[sv.TRACK_SEL + str(k)])[0] for k in range(5)]
    y = disp(foc)[1]
    got = v.tracks_in_box((xs[0] - 3, y - 3), (xs[1] + 3, y + 3))
    assert got == [sv.TRACK_SEL + "0", sv.TRACK_SEL + "1"]
    assert v.tracks_in_box((xs[3] + 3, y - 3), (xs[4] + 3, y + 3)) == [sv.TRACK_SEL + "4", sv.TRACK_SEL + "9"]
    assert v.tracks_in_box((xs[0] - 3, y + 20), (xs[4] + 3, y + 40)) == []
    v._show_box((10, 10), (120, 80))
    assert all(a.GetVisibility() for _p, a in v._box_actors)
    v._show_box(None, None)
    assert not any(a.GetVisibility() for _p, a in v._box_actors)
    v.selected = sv.TRACKS_SEL + "0|1"
    v._draw_selection()
    assert v._sel_pt.shape == (2, 3)
    # one body alone in the box (no track): selected as a click (user, 15 December 2026)
    import types
    sel = []
    v.select = sel.append
    v._pick_points = lambda: dict(pts, **{"OBJ-1": foc + 0.5 * d * right, sv.OWNSHIP: foc - 4 * d * right})
    assert v.bodies_in_box((xs[2] + 3, y - 3), (xs[3] - 3, y + 3)) == ["OBJ-1"]
    ev = types.SimpleNamespace(GetEventPosition=lambda: (xs[3] - 3, y + 3))
    v._box0, v._boxing = (xs[2] + 3, y - 3), True
    v._track_pts = {}
    v._on_box_release(ev, None)
    assert sel == ["OBJ-1"]


def test_track_trails_smoothed_and_decimated(monkeypatch):
    """Track trails (user, 15 December 2026, T1-T4): one point every TRAIL_STEP_S, each the centred mean of the
    estimates over TRAIL_SMOOTH_S (a 1 km step of the tracker spread over the window, never a jump), ended at the
    track's drawn place; the attitude read once per estimate, not per point and frame."""
    import types
    from ui.common import sim_view as sv
    calls = [0]

    class Truth:
        def attitude(self, who, t):
            calls[0] += 1
            return np.eye(3)
    monkeypatch.setattr(sv.sgeo, "states_at", lambda tr, t: (np.zeros((1, 3)), None))
    monkeypatch.setattr(sv.sgeo, "states_at_many", lambda tr, ts, rows=None: (np.zeros((len(ts), 1, 3)),
                                                                              np.zeros((len(ts), 1, 3))))   # (OWNSHIP's row alone)

    class W:
        def __init__(self, v):
            self.v = v

        def value(self):
            return self.v

        def isChecked(self):
            return self.v
    v = types.SimpleNamespace(sp_dur=W(30.0), cb_trails=W(True), cb_proj=W(False), tg_proj_full=W(False),
                              truth=Truth(), t_known=lambda: 1e9, _global=lambda: False,
                              _ship_to_view=lambda t: np.eye(3), _trk_hist=None)
    got = {}
    v._poly = lambda name, pts, **k: got.update(pts=np.asarray(pts), lines=k.get("lines"))
    draw = types.MethodType(sv.SimView._draw_track_trails, v)
    t = 0.0
    while t <= 40.0 + 1e-9:                        # 10 estimates a second, a 1 km step at 35 s
        r = np.array([100.0 + (1.0 if t >= 35.0 else 0.0), 0.0, 0.0])
        draw([dict(track=1, t_s=t, r_km=r, identity="hostile")], t, np.eye(3), {1: sv.sgeo.ARRAY_KM + r})
        t = round(t + 0.1, 6)
    pts = got["pts"]
    assert len(pts) <= 30.0 / sv.TRAIL_STEP_S + 2
    x = pts[:, 0] - sv.sgeo.ARRAY_KM[0]
    assert np.max(np.abs(np.diff(x))) < 0.5        # (the step spread: no jump of the whole km)
    assert abs(x[-1] - 101.0) < 1e-9               # (ended at the drawn place)
    assert calls[0] <= 401 + 2                      # (once per estimate)


def test_identity_colours_match_the_symbology():
    """The objects' colours by classification are the identity frames' colours of the symbology."""
    import importlib.util
    from ui.common.sim_view import IDENTITY_COLORS
    spec = importlib.util.spec_from_file_location("gen_symbols", os.path.join(ROOT, "tools", "gen_symbols.py"))
    sym = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sym)
    assert set(IDENTITY_COLORS) == set(scn.IDENTITIES)
    assert all(IDENTITY_COLORS[k].lower() == sym.IDENTITIES[k][1].lower() for k in IDENTITY_COLORS)


def test_ship_name():
    """The ship is named (default OWNSHIP), renamable without propagating; no object may take its name."""
    from ui.common.sim_view import _renaming
    sc = scn.normalise(_base())
    assert sc["ship"]["name"] == scn.ship_name(sc) == "OWNSHIP"
    new = copy.deepcopy(sc)
    new["ship"]["name"] = "ALPHA"
    assert scn.validate(new) == [] and _renaming(sc, new) == {}
    new["objects"][0]["id"] = "ALPHA"
    assert any("the ship's name" in e for e in scn.validate(new))
    new["ship"]["name"] = " "
    assert any("name must be" in e for e in scn.validate(new))


def test_no_propagation_for_non_physical_changes():
    """A renaming, a classification (identity) or the scenario's name: no propagation; a characterisation (class),
    a value of the dynamics: propagation."""
    from ui.common.sim_view import _renaming
    old = scn.normalise(_base())
    new = copy.deepcopy(old)
    new["objects"][0]["identity"] = "hostile"
    new["groups"][0]["identity"] = "friendly"
    new["meta"]["name"] = "other"
    assert _renaming(old, new) == {}
    new["objects"][0]["id"] = "RENAMED"
    new["groups"][0]["around"] = "RENAMED"              # (the group drawn around it follows: a valid scenario)
    assert _renaming(old, new) == {old["objects"][0]["id"]: "RENAMED"}
    cls = copy.deepcopy(old)
    cls["objects"][0]["class"] = "DECOY" if old["objects"][0]["class"] != "DECOY" else "DEBRIS"
    assert _renaming(old, cls) is None
    dyn = copy.deepcopy(old)
    dyn["objects"][0]["t_appear_s"] = float(dyn["objects"][0]["t_appear_s"]) + 1.0
    assert _renaming(old, dyn) is None


def test_geometry_seen_from_the_apertures():
    """The ship turns about its centre of gravity: range and range rate are the apertures', 59.3 m ahead on +Z."""
    objs = [{"id": "T", "class": "ST", "state": {"type": "relative", "range_km": 100.0, "phi_deg": 0.0, "eps_deg": 0.0,
                                                 "v_close_mps": 0.0}}]
    sc = _orbit_sc(20.0, objs, step=0.1)
    tr = prop.propagate(sc)
    t = 10.0
    r, v = geo.states_at(tr, t)
    m, w = tr.attitude("ship", t), np.radians(geo.ship_rate_dps(tr, t))
    d = np.array([0.0, 0.0, 0.059298])
    ra, va = geo.array_state(tr, t, r[0], v[0])
    assert np.allclose(ra, r[0] + m @ d) and np.allclose(va, v[0] + m @ np.cross(w, d))
    g = geo.geometry(sc, tr, np.array([t]))
    los = r[1] - ra
    assert g.range_km[0, 0] == pytest.approx(np.linalg.norm(los))
    assert g.range_rate_mps[0, 0] == pytest.approx(1e3 * (los / np.linalg.norm(los)) @ (v[1] - va))


def test_lunar_interception_scenario_loads():
    """The lunar scenario (scenarios/TEST_MOON_INTERCEPTION.json, user 29 October 2026): OWNSHIP in a low circular orbit;
    SHIP_1 on an orbit at 20 deg of OWNSHIP's plane, passing it near 900 s; 20 RV fired by SHIP_1 at 300 s with a
    5000 m/s impulse and terminal guidance on OWNSHIP; OWNSHIP's answer 15 s later, 15 friendly RV launched around
    it at 6500 m/s with terminal guidance on SHIP_1 (pn target). Every RV reaches its target (miss < 1 m)."""
    sc = scn.load(os.path.join(os.path.dirname(__file__), "..", "scenarios", "TEST_MOON_INTERCEPTION.json"))
    assert sc["central_body"] == "moon" and sc["ship"]["orbit"]["e"] == pytest.approx(0.0, abs=1e-12)   # (P73 axes)
    tr = prop.propagate(sc)
    i1 = tr.row("SHIP_1")
    h0, h1 = np.cross(tr.r_km[0, 0], tr.v_kms[0, 0]), np.cross(tr.r_km[0, i1], tr.v_kms[0, i1])
    assert math.degrees(math.acos(h0 @ h1 / np.linalg.norm(h0) / np.linalg.norm(h1))) == pytest.approx(20.0, abs=0.01)
    assert np.nanmin(np.linalg.norm(tr.r_km[:, i1] - tr.r_km[:, 0], axis=1)) < 0.1     # the pass near 900 s
    g1, g2 = sc["groups"]
    imp1 = next(m for m in g1["manoeuvres"] if m["type"] == "impulse")
    imp2 = next(m for m in g2["manoeuvres"] if m["type"] == "impulse")
    assert g1["n"] == 20 and g1["class"] == "RV" and g1["t_appear_s"] == 300.0
    assert np.linalg.norm(imp1["dv_mps"]) == pytest.approx(5000.0, abs=0.01)
    assert g2["n"] == 15 and g2["around"] == "ship" and g2["identity"] == "friendly" and g2["t_appear_s"] == 315.0
    assert np.linalg.norm(imp2["dv_mps"]) == pytest.approx(6500.0, abs=0.01)
    assert next(m for m in g2["manoeuvres"] if m["type"] == "pn")["target"] == "SHIP_1"
    for grp in ("RV#", "RV_OS#"):
        rows = [i for i, x in enumerate(tr.ids) if x.startswith(grp)]
        assert np.isfinite(tr.miss_km[rows]).all() and tr.miss_km[rows].max() < 1e-3
    bad = copy.deepcopy(sc)                              # a pn target must exist and not be the row itself
    next(m for m in bad["groups"][1]["manoeuvres"] if m["type"] == "pn")["target"] = "RV_OS#3"
    assert any("pn target" in e for e in scn.validate(bad))


def test_load_propagates_and_problems_block_play():
    """A scenario created or opened is previewed at once whatever its size (the scenario editor's preview, user 8
    November 2026), not with problems; while the validation fails Play is greyed and Space does nothing; a closing
    window stops the preview to come (user, 30 October 2026)."""
    app = _qt()
    from ui.common.scenario_tab import ScenarioTab
    from ui.common.scenario_tab import new_scenario as scn_tab_new
    tab = ScenarioTab()
    v = tab.preview
    tab._set_scenario(scn_tab_new(), None)
    assert v._live and v.preview_timer.isActive()
    v.stop_background()
    assert not v.preview_timer.isActive() and v.calc is None
    tab.sc["objects"].append({"id": "BAD", "class": "NOPE"})
    tab._validate()
    assert not v._valid and not v.bt_play.isEnabled()
    v.sc = tab.sc
    v.toggle_play()
    assert not v._playing
    v._live = False
    tab._set_scenario(tab.sc, None)
    assert not v._live and not v.preview_timer.isActive()   # (with problems: nothing computed)


def test_read_only_view_has_no_own_clock():
    """Bug of 6 December 2026 (user: paused, the scenario went on in the mission preparation): the global view of the
    preparation (SimView read only, its playback bar hidden) has neither a Space shortcut nor a clock of its own; its
    instant is the preparation's playback."""
    app = _qt()                                         # (kept: a QApplication dropped at once kills the process)
    from PyQt5.QtWidgets import QShortcut
    from ui.common import sim_view as sv
    v = sv.SimView(read_only=True)
    v.sc = {}                                           # (a run shown: the guard, not the missing scenario, refuses)
    v.toggle_play()
    assert not v._playing and not v.timer.isActive()
    assert not [s for s in v.findChildren(QShortcut) if s.key().toString() == "Space"]
    e = sv.SimView()
    assert [s for s in e.findChildren(QShortcut) if s.key().toString() == "Space"]   # (the editor keeps it)


def test_window_closes_during_the_playback():
    """No frame after the window's close: the playback's timer would draw without a render window (user, 30 October
    2026)."""
    app = _qt()
    from ui.gui.scenario_window import ScenarioWindow
    from ui.common.scenario_tab import new_scenario as scn_tab_new
    w = ScenarioWindow()
    v = w.scenario.preview
    w.scenario._set_scenario(scn_tab_new(), None)
    app.processEvents()
    t_end = time.perf_counter() + 120.0
    while v.truth is None and time.perf_counter() < t_end:     # the preview shown
        app.processEvents()
    v.toggle_play()
    assert v._playing and v.timer.isActive()
    w.close()
    assert not v._playing and not v.timer.isActive()
    app.processEvents()


def test_labels_in_double_precision():
    """The labels' points in double precision: in single, 31 m steps at the Moon's range shook them when zoomed in."""
    app = _qt()
    from ui.common import sim_view as sv
    from vtkmodules.vtkCommonCore import VTK_DOUBLE
    v = sv.SimView()
    lab = sv._Labels(v.plotter, "#ffffff", 15)
    lab.set(np.array([[384400.001, 0.0, 0.0]]), ["x"])
    assert lab.points.GetDataType() == VTK_DOUBLE and lab.points.GetPoint(0)[0] == 384400.001
    v.plotter.close()


def test_main_window_fits_the_screen(monkeypatch):
    """The main window starts at tool.display.window_size (2560 x 1440) on a screen large enough, cut to the available
    area in a direction that does not fit (5120 x 1440 with its task bar), maximised when neither fits (1920 x 1080);
    never larger than the screen."""
    app = _qt()
    from PyQt5.QtCore import QRect, Qt
    from infra import mission as md
    from ui.common import main_window as mw

    class _Screen:
        def __init__(self, r):
            self.r = r

        def availableGeometry(self):
            return self.r
    win = mw.MainWindow(md.empty_mission())
    for rect, fits, size, maxi in ((QRect(0, 0, 3840, 2100), True, mw.WINDOW_SIZE, False),
                                   (QRect(0, 0, 5120, 1369), False, (2560, 1369 - mw.FRAME_MARGIN[1]), False),
                                   (QRect(0, 0, 1920, 1040), False, None, True)):
        win.showNormal()
        monkeypatch.setattr(win, "screen", lambda r=rect: _Screen(r))
        assert win.show_default() == fits
        app.processEvents()
        assert bool(win.windowState() & Qt.WindowMaximized) == maxi
        if size is not None:
            assert (win.width(), win.height()) == size
        assert win.width() <= rect.width() and win.height() <= rect.height()
    win.close()


def test_shared_selection():
    """5.5 E1 (user, 13 November 2026, Q1-Q5): one selection for the window: a volume chosen in the preparation's list
    is the one of the Results (verdict tree, per-sector table) and back; a face (its load column) is the verdict's
    face branch; the selected volume's outline is drawn thick; setting the same selection again emits nothing."""
    app = _qt()
    from infra import mission as md
    from ui.common import main_window as mw
    from ui.common.scene_view import sector_actor_names
    here = os.path.dirname(__file__)
    m = md.load_mission(os.path.join(here, "missions", "mission_synthetic_mix.json"))
    win = mw.MainWindow(m)
    sel = win.selection
    seen = []
    sel.changed.connect(lambda k, i: seen.append((k, i)))
    sel.set("sector", "KV")
    sel.set("sector", "KV")
    assert seen == [("sector", "KV")] and win.prep.list_sectors.currentRow() == 1
    win.prep.list_sectors.setCurrentRow(0)
    assert sel.get() == ("sector", "FWD")
    res = json.loads(open(os.path.join(here, "snapshots", "mission_synthetic_mix.json"), encoding="utf-8").read())["run"]
    win._open_results(m, res)
    r = win.results
    assert r.tree_verdict.currentItem().text(0) == "FWD"
    r.table_sectors.selectRow(2)
    assert sel.get() == ("sector", "SHIPW") and win.prep.list_sectors.currentRow() == 2
    win.prep.view._load_cols[1].on_click(1)
    assert sel.get() == ("face", "1") and r.tree_verdict.currentItem().text(0) == "F2"
    assert [c.selected for c in win.prep.view._load_cols.values()] == [False, True, False, False]
    win.show()
    app.processEvents()
    sel.set("sector", "KV")
    a = win.prep.view.plotter.renderer.actors.get(sector_actor_names("KV")[1])
    assert a is None or a.GetProperty().GetLineWidth() == 5.0
    win.prep.confirm_discard = lambda: True        # (no "save the changes?" box in a test)
    win.close()


def test_scenario_tab_layout():
    """R1-R6, B14: the Scenario tab: the options column (the form under the tree), the column of the information and
    the 3D view; the view's controls in the playback bar, the events as marks on its slider; its files, main action and status handed to the window (menu, header,
    status bar)."""
    app = _qt()
    from ui.common.scenario_tab import ScenarioTab
    from ui.common.scenario_tab import new_scenario as scn_tab_new
    from ui.common.sim_view import OWNSHIP
    tab = ScenarioTab()
    assert not tab.loaded and not tab.left_col.isHidden()   # every element shown at start (user, 13 December 2026)
    tab._set_scenario(scn_tab_new(), None)                                    # (New: after its properties dialog)
    from infra.params import P
    assert tab.loaded and not tab.left_col.isHidden() and not tab.preview.view_panel.isHidden()
    assert [tab.tree.topLevelItem(i).text(0) for i in range(tab.tree.topLevelItemCount())] == [
        P.get("ownship.name"), "Objects", "Groups"]                            # the ship by its name (ownship.name)
    assert tab._split.count() == 4 and tab._split.widget(0) is tab.left_col   # (Info on the right: user 13 Dec 2026)
    assert tab._split.widget(1) is tab.preview.side_panel and tab._split.widget(3) is tab.preview.info_panel
    assert tab.preview.info_panel.isAncestorOf(tab.preview.info)
    assert tab.preview.view_panel.isAncestorOf(tab.preview.view_buttons["ship"])            # the view's options under the Info
    assert tab.preview.side_panel.isAncestorOf(tab.preview.view_panel)
    assert tab.primary_action() is None and not hasattr(tab.preview, "bt_prop")   # L5: no Propagate (removed 17 Dec 2026)
    assert [c[0] for c in tab.file_commands()] == ["New...", "Open...", "Save", "Save as...", "Scenario properties...",
                                                   "Export mission at t...", "Record run...", "Open run..."]
    assert tab.status in tab.status_widgets() and tab.preview.progress in tab.status_widgets()
    assert not tab.preview.cb_vectors.isEnabled() and not tab.preview.cb_vectors.isVisibleTo(tab.preview.view_panel)   # ship view only
    assert tab.preview.view_panel.isAncestorOf(tab.preview.cb_object_labels)          # layers as switches, no menu
    tab.preview.set_view("ship")
    assert tab.preview.cb_vectors.isEnabled() and tab.preview.cb_vectors.isVisibleTo(tab.preview.view_panel)
    tab.preview.set_view("global")
    assert "valid" in tab.status.text()
    tab.sc["objects"][0]["class"] = "NOPE"
    tab._validate()
    assert "problem" in tab.status.text() and tab.messages.count() >= 1
    tab.sc["objects"][0]["class"] = "RV"
    tab._validate()
    sc = scn.normalise(tab.sc)
    tr = prop.propagate(sc)
    tab.preview.show_run(sc, tr, geo.geometry(sc, tr), "test")
    tab.preview._select(OWNSHIP)
    assert "altitude" in tab.preview.info.toPlainText()
    tab.preview._select("")
    assert not tab.preview.info.toPlainText()
    app.processEvents()


def test_document_formats(tmp_path):
    """Phase 6 merge, step A: the single mission file (sections mission and scenario); a mission alone (JSON, CSV) and
    a scenario naming its mission file open converted; saving writes the single format, read back identical."""
    from sim import document as doc
    d = doc.load(MISSION)                                                  # a mission alone
    assert d.scenario is None and d.mission["sectors"] and doc.kind(json.load(open(MISSION, encoding="utf-8"))) == "mission"
    csv_path = MISSION.replace(".json", ".csv")
    assert doc.load(csv_path).scenario is None
    sc = _orbit_sc(20.0)
    sc_file = tmp_path / "s.json"
    raw = {k: v for k, v in sc.items()}
    raw["mission"] = os.path.relpath(MISSION, tmp_path)
    sc_file.write_text(json.dumps(raw), encoding="utf-8")
    d2 = doc.load(str(sc_file))                                            # a scenario: its mission embedded
    assert d2.scenario is not None and "mission" not in d2.scenario
    assert [s["id"] for s in d2.mission["sectors"]] == [s["id"] for s in d.mission["sectors"]]
    out = tmp_path / "m.json"
    doc.save(str(out), d2)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format_version"] == doc.FORMAT_VERSION and set(data) == {"format_version", "mission", "scenario"}
    d3 = doc.load(str(out))
    assert d3.mission == d2.mission and d3.scenario == d2.scenario
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"format_version": 99, "mission": {}}), encoding="utf-8")
    with pytest.raises(doc.DocumentError):
        doc.load(str(bad))


def test_kept_exact_calculations():
    """5.7 F1 (user, 29 November 2026): every exact calculation kept with the mission. M1 the same instant of the
    same mission replaced, of an edited mission both kept, another instant added; M2 no cap; M3 stale ones kept and
    said so; M4 the last made shown first; the former single-calculation section read as a list of one."""
    from ui.common import kept_results as kr

    def e(t, sig, tag):
        return {"exact": {"tag": tag}, "computed": tag, "t_s": t, "mission_sig": sig, "mission": {}}

    old = e(10.0, "A", "old")                                              # the former format: the entry itself
    assert kr.entries(old) == [old] and kr.entries(None) == [] and kr.entries({"kept": [{"no": "exact"}]}) == []
    s = kr.add(old, e(20.0, "A", "t20"))                                   # another instant: added
    assert [x["computed"] for x in kr.entries(s)] == ["old", "t20"]
    s2 = kr.add(s, e(10.0 + 1e-9, "A", "t10bis"))                          # same instant, same mission: replaced, last
    assert [x["computed"] for x in kr.entries(s2)] == ["t20", "t10bis"] and kr.entries(s) != kr.entries(s2)
    s3 = kr.add(s2, e(10.0, "B", "edited"))                                # same instant, mission edited: both kept
    assert [x["computed"] for x in kr.entries(s3)] == ["t20", "t10bis", "edited"]
    assert kr.last_index(s3) == 2 and kr.last_index(None) is None          # M4
    none = kr.add(kr.add(None, e(None, "A", "n1")), e(None, "A", "n2"))   # no scenario: one instant
    assert [x["computed"] for x in kr.entries(none)] == ["n2"]
    many = None
    for i in range(25):                                                    # M2: no cap
        many = kr.add(many, e(float(i), "A", str(i)))
    assert len(kr.entries(many)) == 25
    assert kr.label(kr.entries(s3)[2], "B").endswith("current") and kr.label(kr.entries(s3)[0], "B").endswith("stale")
    assert kr.markers(s3, "B") == [(20.0, False, 0), (10.0 + 1e-9, False, 1), (10.0, True, 2)]   # M3: stale marked
    with pytest.raises(ValueError):
        kr.add(s3, {"t_s": 1.0})
    # (user, 11 December 2026) the type of plan: kept side by side at one instant, replaced only by the same type; the
    # mission's signature leaves the type asked out (a calculation just made is current against the mission edited)
    k = None
    for kind, tag in (("EXACT", "ref"), ("LIGHT", "light1"), ("RULES", "std"), ("LIGHT", "light2")):
        k = kr.add(k, {"exact": {"planner": {"kind": kind}}, "computed": tag, "t_s": 5.0, "mission_sig": "A",
                       "mission": {}})
    assert [x["computed"] for x in kr.entries(k)] == ["ref", "std", "light2"]
    from sim import document as sd
    m = {"global": {"face_elec_mw": 2.0}, "sectors": []}
    assert all(sd.mission_signature(dict(m, **{"global": dict(m["global"], planner=kind)})) == sd.mission_signature(m)
               for kind in ("EXACT", "RULES", "LIGHT"))


def test_kept_exact_calculations_marks_on_the_profile():
    """5.7 F1: the Profile timeline draws a mark per kept exact calculation and a click on it gives its index (a click
    elsewhere still picks an instant)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtCore import QEvent, QPoint, Qt
    from PyQt5.QtGui import QMouseEvent
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ui.common import profile_tab as pt
    tl = pt.Timeline()
    tl.resize(800, 300)
    tl.set_profile({"t_s": [0.0, 50.0, 100.0], "duration_s": 100.0, "volumes": {}, "faces": {}, "events": []})
    tl.set_exact_marks([(50.0, True, 3)])
    got, picked = [], []
    tl.exact_picked.connect(got.append)
    tl.picked.connect(picked.append)
    tl.grab()                                                              # paints (marks included) without error

    def click(x, y):
        tl.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPoint(int(x), int(y)), Qt.LeftButton,
                                       Qt.LeftButton, Qt.NoModifier))

    click(tl._x(50.0), 2)
    assert got == [3] and picked == []
    click(tl._x(20.0), 2)                                                  # top band, far from the mark: an instant
    click(tl._x(50.0), 100)                                                # below the band: an instant
    assert got == [3] and len(picked) == 2 and abs(picked[1] - 50.0) < 1.0
    app.processEvents()


def test_document_navigation_from_the_scenario():
    """Step B: with a scenario, the mission computed carries the navigation of the scenario's ship at t_nav_s (its
    orbit state at that instant); without one, the mission as typed."""
    from sim import document as doc
    from infra import mission as cm
    mission = cm.load_mission(MISSION)
    m0, _ = doc.mission_for_calc(doc.Document(dict(mission, t_nav_s=5.0)))
    assert "t_nav_s" not in m0 and m0.get("global", {}).get("nav") == mission.get("global", {}).get("nav")
    sc = _orbit_sc(20.0)
    d = doc.Document(dict(mission, t_nav_s=10.0), sc)
    m, _alerts = doc.mission_for_calc(d)
    nav = m["global"]["nav"][0]
    tr = prop.propagate(sc)
    r10 = geo.states_at(tr, 10.0)[0][0]
    assert np.allclose(nav["r_km"], r10, atol=1e-3) and "t_nav_s" not in m
    with pytest.raises(doc.DocumentError):
        doc.mission_for_calc(doc.Document(dict(mission, t_nav_s=50.0), sc))


def test_encounter_nodes_and_closest_approach():
    """P70: two circular orbits 20 deg apart, at one speed: nodes half a period apart, the planes' angle, and the closest
    approach at the same instant (at the second node, where the two bodies meet)."""
    from truth import encounter as enc
    ts = np.linspace(0.0, 6000.0, 6001)
    w, inc = 2.0 * math.pi / 6000.0, math.radians(20.0)
    a = 2000.0 * np.c_[np.cos(w * ts), np.sin(w * ts), 0.0 * ts]
    b = 2000.0 * np.c_[np.cos(w * ts), math.cos(inc) * np.sin(w * ts), math.sin(inc) * np.sin(w * ts)]
    va, vb = np.gradient(a, ts, axis=0), np.gradient(b, ts, axis=0)
    n_a, n_b = enc.orbit_normal(a, va), enc.orbit_normal(b, vb)
    assert enc.angle_deg(n_a[10], n_b[10]) == pytest.approx(20.0)
    nodes = enc.crossings(ts, a, n_b)
    assert [round(c.t_s) for c in nodes] == [0, 3000] and [c.ascending for c in enc.next_nodes(nodes, 1.0)] == [True]
    c = enc.closest_approach(ts, a, va, b, vb, 1000.0)
    assert c.t_s == pytest.approx(3000.0, abs=1e-3) and c.range_km == pytest.approx(0.0, abs=1e-6) and c.reached


def test_affected_rows():
    """The rows an edit touches (user, 8 November 2026): the edited body, the rows that read it (PN target, relative
    state, group reference), followed until none is left; an attitude aimed at a body moves no path. The others keep
    their paths to the bit; the whole run (None) for a change of the run's own settings."""
    from sim import live
    import numpy as np

    def deb(i, nu, **kw):
        return {"id": f"D{i}", "class": "DEBRIS", **kw, "state": {"type": "elements", "a_km": 7100.0, "e": 0.0,
                "i_deg": 51.6, "raan_deg": 30.0, "argp_deg": 0.0, "nu_deg": nu}}
    rv = {"id": "K", "class": "RV", "manoeuvres": [{"type": "pn", "start_range_km": 30.0}],
           "state": {"type": "relative", "range_km": 60.0, "phi_deg": 45.0, "eps_deg": 5.0, "v_close_mps": 4000.0}}
    sc = _orbit_sc(300.0, [deb(1, 2.0), deb(2, 4.0), rv], step=0.1)
    sc["ship"]["attitude"] = [{"t_s": 0.0, "attitude": {"type": "target", "id": "D2", "roll_deg": 0.0}}]
    sc = scn.normalise(sc)
    base = prop.propagate(sc)

    def edit(change):
        new = copy.deepcopy(sc)
        change(new)
        return scn.normalise(new)
    imp = [{"type": "impulse", "t_s": 100.0, "dv_mps": [20.0, 0.0, 0.0], "frame": "pnr"}]
    d1 = edit(lambda s: s["objects"][0].__setitem__("manoeuvres", imp))
    assert live.affected_rows(sc, d1) == ({"D1"}, {"D1"})
    ship = edit(lambda s: s["ship"].__setitem__("manoeuvres", imp))
    assert live.affected_rows(sc, ship) == ({"ship", "K"}, {"ship", "K"})
    d2 = edit(lambda s: s["objects"][1].__setitem__("manoeuvres", imp))     # aimed at by the ship: its attitude
    # only; K's relative state reads the ship's attitude (frame "ship"): counted, though it appeared before the edit
    # (the rule does not look at the times: on the safe side)
    assert live.affected_rows(sc, d2) == ({"D2", "K"}, {"D2", "K", "ship"})
    for new in (d1, ship, d2):
        paths, _atts = live.affected_rows(sc, new)
        tr = prop.propagate(new)
        keep = [i for i, oid in enumerate(tr.ids) if oid not in paths]
        moved = [i for i, oid in enumerate(tr.ids) if oid in paths]
        assert np.array_equal(tr.r_km[:, keep], base.r_km[:, keep], equal_nan=True)
        assert not np.allclose(tr.r_km[-1, moved], base.r_km[-1, moved])
    assert live.affected_rows(sc, edit(lambda s: s["objects"][0].__setitem__("identity", "friendly"))) == (set(), set())
    assert live.affected_rows(sc, edit(lambda s: s["meta"].__setitem__("step_s", 0.2))) is None


def test_rv_launch_parameters():
    """Phase 6, A1: [sim.rv_launch] is read and checked at load time; derived values of the flight (burn time
    12.2 s, 300 m/s of DACS during the burn, 79.06 g at most, NISO layout 128 cells per block, 0.80 m gap, 17.20 m
    used along a 17.40 m deck); an inconsistent file is refused with a clear message."""
    from infra.params import ParamError
    from truth import rv_launch as kl
    k = kl.RV
    g = 9.80665
    assert k.motor_accel_mps2 == pytest.approx(25 * g) and k.dacs_accel_mps2 == pytest.approx(75 * g)
    assert k.burn_time_s == pytest.approx(3000.0 / (25 * g)) and 12.2 < k.burn_time_s < 12.3
    assert k.dacs_in_burn_mps == pytest.approx(300.0)
    assert k.max_resultant_mps2 / g == pytest.approx(79.0569, abs=1e-4)
    assert (k.sets_per_block, k.cells_per_set, k.cells_per_block) == (16, 8, 128)
    assert k.gap_across_m == pytest.approx(0.80) and k.length_used_m == pytest.approx(17.20)

    def getter(**over):
        return lambda key: over.get(key.rsplit(".", 1)[1], P.get(key))
    for over, word in (({"dacs_reserve_mps": 1200.0}, "reserve"), ({"motor_dv_mps": 0.0}, "motor_dv_mps"),
                       ({"niso_cells_across": 5}, "deck width"), ({"niso_cells_along": 3}, "set pitch"),
                       ({"niso_sets_along": 9}, "deck length"), ({"niso_sets_across": 2.5}, "whole number"),
                       ({"niso_deck_z_max_m": -110.0}, "must exceed")):
        with pytest.raises(ParamError, match=word):
            kl.load(getter(**over))
    assert kl.load(getter(dacs_reserve_mps=1000.0)).dacs_in_burn_mps == 0.0   # the whole budget kept: allowed


def test_rv_launches_format():
    """Phase 6, B1: the "launches" of the ownship and of a SHIP object are validated and normalised; the launched
    RVs get ids from the launcher's stable id ("ship/RV#<k>", "<id>/RV#<k>", k over the launches in list order);
    any target is allowed except the launcher and its own RVs (an enemy ship may fire at the ownship's RVs);
    block for the ownship only; a renamed SHIP takes its RV ids along in the targets."""
    sc = _base()
    sc["objects"].append({"id": "S1", "class": "SHIP", "identity": "hostile",
                          "state": {"type": "relative", "range_km": 500.0, "phi_deg": 10.0, "eps_deg": 0.0,
                                    "v_close_mps": 0.0},
                          "launches": [{"t_s": 5.0, "n": 2, "target": "ship"},
                                       {"t_s": 20.0, "n": 1, "target": "ship/RV#1"}]})
    sc["ship"]["launches"] = [{"t_s": 10.0, "n": 3, "target": "S1"}, {"t_s": 12.0, "n": 1, "target": "S1/RV#0",
                                                                      "block": "-Y"}]
    assert scn.validate(sc) == []
    assert [(kid, owner, j) for kid, owner, j, _la in scn.launched_rvs(sc)] == [
        ("ship/RV#0", "ship", 0), ("ship/RV#1", "ship", 1), ("ship/RV#2", "ship", 2), ("ship/RV#3", "ship", 0),
        ("S1/RV#0", "S1", 0), ("S1/RV#1", "S1", 1), ("S1/RV#2", "S1", 0)]
    assert scn.launcher_of("S1/RV#2") == "S1" and scn.launcher_of("ship/RV#0") == "ship"
    assert scn.launcher_of("S1") is None and scn.launcher_of("G1#2") is None
    n = scn.normalise(sc)
    assert [la["block"] for la in n["ship"]["launches"]] == ["auto", "-Y"]
    assert "block" not in n["objects"][1]["launches"][0] and n["objects"][0].get("launches") is None

    def errs(change):
        s = copy.deepcopy(sc)
        change(s)
        return " | ".join(scn.validate(s))
    assert "launcher itself" in errs(lambda s: s["ship"]["launches"][0].__setitem__("target", "ship"))
    assert "launcher itself" in errs(lambda s: s["ship"]["launches"][0].__setitem__("target", "ship/RV#3"))
    assert "launcher itself" in errs(lambda s: s["objects"][1]["launches"][0].__setitem__("target", "S1"))
    assert "unknown" in errs(lambda s: s["ship"]["launches"][0].__setitem__("target", "S1/RV#9"))
    assert errs(lambda s: s["ship"]["launches"][0].__setitem__("target", "G1#4")) == ""      # a group member
    assert errs(lambda s: s["objects"][1]["launches"][0].__setitem__("target", "K1")) == ""  # any object
    assert "target is needed" in errs(lambda s: s["ship"]["launches"][0].pop("target"))
    assert "integer >= 1" in errs(lambda s: s["ship"]["launches"][0].__setitem__("n", 0))
    assert "[0, duration]" in errs(lambda s: s["ship"]["launches"][0].__setitem__("t_s", 900.0))
    assert "ownship only" in errs(lambda s: s["objects"][1]["launches"][0].__setitem__("block", "+Y"))
    assert "block must be" in errs(lambda s: s["ship"]["launches"][0].__setitem__("block", "+X"))
    assert "keys not known" in errs(lambda s: s["ship"]["launches"][0].__setitem__("salvo", 2))
    assert "only the classes SHIP" in errs(lambda s: s["objects"][0].__setitem__("launches", []))
    assert "may not contain '/'" in errs(lambda s: s["objects"][0].__setitem__("id", "K/1"))
    s = copy.deepcopy(sc)
    s["objects"][1]["id"] = "S9"
    scn.rename_refs(s, "S1", "S9")
    assert [la["target"] for la in s["ship"]["launches"]] == ["S9", "S9/RV#0"] and scn.validate(s) == []


def test_rv_launches_target_reference_format():
    """RV-1/RV-3 (user, 16 December 2026: RVs on targets of every information source): a launch's target may be a
    reference {"source": "truth" | "track" | "manual", "id"}; a plain name stays a truth target (the test scenarios
    unchanged); a truth id passes the same checks as a plain name (the launcher itself and its own RVs refused, an
    unknown id refused, a rename followed); "track" (RV-3) takes the track number (an integer), no existence check
    (the RV waits for the track); "manual" is reserved, refused until RV-8; a malformed reference refused with a
    clear message."""
    sc = _base()
    sc["objects"].append({"id": "S1", "class": "SHIP", "identity": "hostile",
                          "state": {"type": "relative", "range_km": 500.0, "phi_deg": 10.0, "eps_deg": 0.0,
                                    "v_close_mps": 0.0},
                          "launches": [{"t_s": 5.0, "n": 2, "target": {"source": "truth", "id": "ship"}}]})
    sc["ship"]["launches"] = [{"t_s": 10.0, "n": 3, "target": {"source": "truth", "id": "S1"}},
                              {"t_s": 12.0, "n": 1, "target": {"source": "track", "id": 7}}]
    assert scn.validate(sc) == []
    assert scn.target_ref(sc["ship"]["launches"][0]) == ("truth", "S1")
    assert scn.target_ref(sc["ship"]["launches"][1]) == ("track", 7)
    assert scn.target_ref(sc["objects"][1]["launches"][0]) == ("truth", "ship")
    assert scn.target_ref({"target": "S1"}) == ("truth", "S1") and scn.target_ref({"target": 3}) == (None, None)

    def errs(change):
        s = copy.deepcopy(sc)
        change(s)
        return " | ".join(scn.validate(s))
    assert "launcher itself" in errs(lambda s: s["ship"]["launches"][0].__setitem__(
        "target", {"source": "truth", "id": "ship"}))
    assert "unknown" in errs(lambda s: s["ship"]["launches"][0].__setitem__(
        "target", {"source": "truth", "id": "S9"}))
    assert "must be a name or a reference" in errs(lambda s: s["ship"]["launches"][0].__setitem__(
        "target", {"source": "track", "id": "T-1"}))
    assert "must be a name or a reference" in errs(lambda s: s["ship"]["launches"][0].__setitem__(
        "target", {"source": "track", "id": -1}))
    assert "reserved, not implemented yet (RV-8)" in errs(lambda s: s["objects"][1]["launches"][0].__setitem__(
        "target", {"source": "manual", "id": "M-1"}))
    for bad in ({"source": "radar", "id": "T-1"}, {"source": "truth"}, {"source": "truth", "id": ""},
                {"source": "truth", "id": "S1", "extra": 1}, {"id": "S1", "src": "truth"}):
        assert "must be a name or a reference" in errs(lambda s, b=bad: s["ship"]["launches"][0].__setitem__(
            "target", b))
    assert "a target is needed" in errs(lambda s: s["ship"]["launches"][0].__setitem__("target", 3))
    s = copy.deepcopy(sc)
    s["objects"][1]["id"] = "S9"
    scn.rename_refs(s, "S1", "S9")
    assert s["ship"]["launches"][0]["target"] == {"source": "truth", "id": "S9"} and scn.validate(s) == []


def test_rv_launch_truth_reference_is_bit_equal_to_a_plain_name():
    """RV-1: a launch on a truth target written as a reference {"source": "truth", "id"} propagates exactly like the
    same launch on the plain name (record equal to the bit); the record's target is the resolved truth id in both
    cases (G10: the test scenarios keep their plain names, unchanged)."""

    def sc_with(target):
        sc = _base()
        sc["meta"]["duration_s"] = 60.0
        sc["groups"] = []
        sc["objects"][0]["manoeuvres"] = []
        sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                     "v_close_mps": 2000.0}
        sc["ship"]["launches"] = [{"t_s": 5.0, "n": 2, "target": target, "block": "-Y"}]
        return scn.normalise(sc)

    a = prop.propagate(sc_with("K1"))
    b = prop.propagate(sc_with({"source": "truth", "id": "K1"}))
    assert np.array_equal(a.r_km, b.r_km, equal_nan=True) and np.array_equal(a.v_kms, b.v_kms, equal_nan=True)
    assert a.ids == b.ids and a.rv == b.rv and a.rv["ship/RV#0"]["target"] == "K1"


def test_rv_guidance_on_a_supplied_target_state():
    """RV-2: a launched RV of source "track" guides on the target state the supplier gives at each sub-step start
    (RV-3 will feed it from the radar's data link), not on the truth: while the supplier knows no target the RV is
    held (nose kept, no PN); once known (here a point appearing at t = 8 s, held 5 km aside K1's truth path) it
    intercepts the supplied point (miss of metres to it, kilometres to the truth K1)."""
    sc = _base()
    sc["meta"]["duration_s"] = 90.0
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}, "block": "-Y"}]
    sc = scn.normalise(sc)
    sim = prop.LiveSim(sc)
    k0 = int(sim.rv_rows[0])
    assert sim.rv_ext[k0] and sim.rv_tgt[k0] == -1
    k1 = sim.idx["K1"]
    off = np.array([0.0, 5.0, 0.0])                              # the supplied point: K1's state, 5 km aside

    def supply(kid, t):
        if t < 8.0:                                              # the target unknown before t = 8 s
            return None
        return sim.x[k1, :3] + off, sim.x[k1, 3:].copy()

    sim.set_target_supply(supply)
    sim.advance_to(6.0)
    assert not sim.pn_on[k0] and np.isnan(sim.rv_t_po[k0])       # no target known yet: held, no PN
    sim.run()
    tr = sim.truth()
    r = tr.rv["ship/RV#0"]
    i, j = tr.ids.index("ship/RV#0"), tr.ids.index("K1")
    closest_k1 = np.nanmin(np.linalg.norm((tr.r_km[:, i] - tr.r_km[:, j]) * 1e3, axis=1))
    assert r["launched"] and r["miss_distance_m"] is not None and r["miss_distance_m"] < 50.0
    assert closest_k1 > 2000.0                                   # intercepted the supplied point, not the truth K1


def test_rv_guided_on_a_manoeuvring_track_feed():
    """RV-3 end-to-end (LiveSim + RvSource): an ownship RV launched on a track keeps receiving updates after its
    pitch-over ends (miss_distance_m is then a float, not the end of the run) and intercepts a target manoeuvring
    mid-flight, while the radar lags the truth by sim.stream.lead_s."""
    from sim import rv_link as rvl
    from truth import geometry as geo
    sc = _base()
    sc["central_body"] = "sun"                                 # negligible gravity: no orbital-curvature extrapolation error
    sc["meta"]["duration_s"] = 120.0
    sc["ship"]["orbit"] = {"type": "elements", "a_km": 1.496e8, "e": 0.0, "i_deg": 0.0, "raan_deg": 0.0,
                           "argp_deg": 0.0, "nu_deg": 0.0}
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = [{"type": "burn", "t_s": 25.0, "duration_s": 5.0,
                                       "accel_mps2": [5.0, 0.0, 0.0], "frame": "inertial"}]
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["ship"]["launches"] = [{"t_s": 7.0, "n": 1, "target": {"source": "track", "id": 7}, "block": "-Y"}]
    sim = prop.LiveSim(scn.normalise(sc))
    k0, k1 = int(sim.rv_rows[0]), sim.idx["K1"]
    rv_src = rvl.RvSource(lambda: sim.sc)
    sim.set_target_supply(rv_src.supply, rv_src.lost)
    t_radar, fed = 0.0, []
    while sim.t < 120.0 - 1e-9:
        while t_radar <= sim.t - rvl.LEAD_S + 1e-9:
            r, v = geo.states_at(sim.truth(), t_radar)
            rv_src.push([{"t_s": float(t_radar), "track": 7, "kind": "state", "t_est_s": float(t_radar),
                          "r_km": list(r[k1]), "v_kms": list(v[k1])}])   # the track's buffer predates the launch
            if rv_src.engaged(t_radar):
                fed.append(t_radar)
            t_radar += 1.0
        sim.advance_to(sim.t + 0.25)
    r = sim.truth().rv["ship/RV#0"]
    assert r["pitchover_end_time_s"] is not None and r["pn_done"], f"rec={r}"
    assert fed and fed[-1] > 30.0                                # fed past the pitch-over and the manoeuvre
    assert r["miss_distance_m"] < 10.0, f"miss={r['miss_distance_m']} po={r['pitchover_end_time_s']}"


def test_rv_lost_track_self_destructs():
    """RV-4/RV-0.3: an RV whose target track is dropped (merged_into -1) with no reacquisition self-destructs
    rv.lost_selfdestruct_s (60 s) after the drop, the truth's clock carrying the lead (the drop + lead + 60 s);
    a "state" newer than the drop (D10: a reacquisition) cancels it. The RV is held here (the feed sends nothing
    before the drop): the kill is the lost deadline's, not the guidance's."""
    from sim import rv_link as rvl
    sc = _base()
    sc["meta"]["duration_s"] = 130.0
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": {"source": "track", "id": 7}, "block": "-Y"}]
    sc = scn.normalise(sc)

    def run(reacquire):
        sim = prop.LiveSim(sc)
        k0 = int(sim.rv_rows[0])
        rv_src = rvl.RvSource(lambda: sim.sc)
        sim.set_target_supply(rv_src.supply, rv_src.lost)
        sim.advance_to(6.0)
        assert sim.active[k0] and np.isnan(sim.rv_t_po[k0])      # held: the feed has sent nothing yet
        rv_src.push([{"t_s": 20.0, "track": 7, "kind": "drop", "merged_into": -1}])
        deadline = 20.0 + rvl.LEAD_S + rvl.LOST_SELFDESTRUCT_S
        assert rv_src.lost("ship/RV#0") == deadline
        if reacquire:
            k1 = sim.idx["K1"]
            off = np.array([0.0, 5.0, 0.0])
            rv_src.push([{"t_s": 25.0, "track": 7, "kind": "state", "t_est_s": 25.0,
                          "r_km": list(sim.x[k1, :3] + off), "v_kms": list(sim.x[k1, 3:])}])
            assert rv_src.lost("ship/RV#0") is None              # (D10: the number taken back)
        sim.advance_to(deadline - 5.0)
        assert sim.active[k0] and np.isnan(sim.rv_t_sd[k0])
        sim.advance_to(deadline + 5.0)
        return sim, k0

    sim, k0 = run(False)
    assert not sim.active[k0]                                    # self-destructed at its deadline
    r = sim.truth().rv["ship/RV#0"]
    assert r["self_destruct_time_s"] is not None
    assert abs(r["self_destruct_time_s"] - (20.0 + rvl.LEAD_S + rvl.LOST_SELFDESTRUCT_S)) < sim.dt + 1e-9
    assert r["launched"] and r["miss_distance_m"] is None
    sim2, k0b = run(True)
    assert sim2.active[k0b] and sim2.truth().rv["ship/RV#0"]["self_destruct_time_s"] is None


def test_pn_and_attitude_target_launched_rv():
    """Phase 6 (user, 14 December 2026): a pn manoeuvre of the ship, an object or a group, and an attitude of type
    "target", may aim at a launched RV "<launcher>/RV#<k>" (an RV of the same side too), never at the row itself nor
    one of its own RVs; an attitude waypoint not before the RV's launch; the editor offers the launched RVs (shown
    names) as pn and attitude targets, the row's own excluded."""
    sc = _base()
    sc["objects"][0]["identity"] = "hostile"
    sc["objects"].append({"id": "S1", "class": "SHIP", "identity": "hostile",
                          "state": {"type": "relative", "range_km": 500.0, "phi_deg": 10.0, "eps_deg": 0.0,
                                    "v_close_mps": 0.0},
                          "launches": [{"t_s": 5.0, "n": 2, "target": "ship"}],
                          "attitude": [{"t_s": 0.0, "attitude": {"type": "prograde"}},
                                       {"t_s": 20.0, "rate_dps": 5.0,
                                        "attitude": {"type": "target", "id": "ship/RV#1"}}]})
    sc["ship"]["launches"] = [{"t_s": 10.0, "n": 2, "target": "S1"}]
    sc["ship"]["manoeuvres"] = [{"type": "pn", "start_range_km": 50.0, "target": "S1/RV#0"}]
    sc["ship"]["attitude"] = [{"t_s": 0.0, "attitude": {"type": "prograde"}},
                              {"t_s": 30.0, "rate_dps": 5.0, "attitude": {"type": "target", "id": "S1/RV#1"}}]
    sc["objects"][0]["manoeuvres"] = [{"type": "pn", "start_range_km": 100.0, "target": "S1/RV#1"}]  # same side
    sc["groups"][0]["manoeuvres"] = [{"type": "pn", "start_range_km": 100.0, "target": "ship/RV#0"}]
    assert scn.validate(sc) == []

    def errs(change):
        s = copy.deepcopy(sc)
        change(s)
        return " | ".join(scn.validate(s))
    assert "pn target" in errs(lambda s: s["ship"]["manoeuvres"][0].__setitem__("target", "ship/RV#0"))    # own RV
    assert "pn target" in errs(lambda s: s["ship"]["manoeuvres"][0].__setitem__("target", "ship"))
    assert "pn target" in errs(lambda s: s["objects"][1].__setitem__(
        "manoeuvres", [{"type": "pn", "t_s": 10.0, "target": "S1/RV#0"}]))                               # own RV
    assert "pn target" in errs(lambda s: s["objects"][0]["manoeuvres"][0].__setitem__("target", "S1/RV#9"))
    assert "pn target" in errs(lambda s: s["groups"][0]["manoeuvres"][0].__setitem__("target", "G1#2"))
    assert "pn target" in errs(lambda s: s["groups"][0]["manoeuvres"][0].__setitem__("target", "G1/RV#0"))
    assert "not an object" in errs(lambda s: s["ship"]["attitude"][1]["attitude"].__setitem__("id", "ship/RV#0"))
    assert "not an object" in errs(lambda s: s["objects"][1]["attitude"][1]["attitude"].__setitem__("id", "S1/RV#0"))
    assert "not an object" in errs(lambda s: s["ship"]["attitude"][1]["attitude"].__setitem__("id", "S1/RV#7"))
    assert "appears at" in errs(lambda s: s["ship"]["attitude"][1].__setitem__("t_s", 4.0))   # before its launch

    app = _qt()
    from ui.common.scenario_tab import ActionList, ScenarioTab
    from ui.common.sim_view import shown_ship_name
    tab = ScenarioTab(view=False)
    tab.tree.setCurrentItem(tab.n_ship)
    tab.form_holder.findChild(ActionList)._add_launch()                          # ship/RV#0 toward RV-1
    tab.add_object()
    enemy = tab.sc["objects"][1]
    enemy["class"] = "SHIP"
    enemy["launches"] = [{"t_s": 0.0, "n": 1, "target": "ship"}]                 # OBJ-1/RV#0
    tab._rebuild_tree(select=("objects", 1))
    ml = tab.form_holder.findChild(ActionList)
    assert "ship/RV#0" in ml.pn_targets() and "OBJ-1/RV#0" not in ml.pn_targets() and "OBJ-1" not in ml.pn_targets()
    assert "ship/RV#0" in ml.targets() and "OBJ-1/RV#0" not in ml.targets()
    tab.tree.setCurrentItem(tab.n_ship)
    ml = tab.form_holder.findChild(ActionList)
    ml._add_manoeuvre("pn")
    box = ml.form.widgets["target"][1]
    items = [box.itemText(k) for k in range(box.count())]
    own_rv = shown_ship_name(tab.sc) + "/RV#0"
    assert "OBJ-1/RV#0" in items and own_rv not in items and shown_ship_name(tab.sc) not in items
    assert "OBJ-1/RV#0" in ml.targets() and "ship/RV#0" not in ml.targets()
    box.setCurrentText("OBJ-1/RV#0")
    assert tab.sc["ship"]["manoeuvres"][-1]["target"] == "OBJ-1/RV#0"
    assert tab.messages.item(0).text() == "Scenario valid"
    app.processEvents()


def test_rv_launches_live_changes():
    """Phase 6, B2: an edit of the launches restarts the live run at the launch time of the first RV it touches,
    compared RV by RV (a launch inserted before another renumbers the RVs after it); a rename of the ship changes
    nothing; affected_rows takes the launched RVs and not their launcher."""
    from sim import live
    sc = _base()
    sc["objects"].append({"id": "S1", "class": "SHIP", "state": {"type": "relative", "range_km": 500.0,
                                                                  "phi_deg": 10.0, "eps_deg": 0.0, "v_close_mps": 0.0},
                          "launches": [{"t_s": 30.0, "n": 2, "target": "ship"}]})
    sc["ship"]["launches"] = [{"t_s": 10.0, "n": 2, "target": "S1"}, {"t_s": 40.0, "n": 1, "target": "K1"}]
    base = scn.normalise(sc)

    def edit(change):
        s = copy.deepcopy(base)
        change(s)
        return s
    ship_l = lambda s: s["ship"]["launches"]
    assert live.first_change(base, edit(lambda s: ship_l(s).append({"t_s": 50.0, "n": 1, "target": "S1",
                                                                    "block": "auto"}))) == 50.0
    assert live.first_change(base, edit(lambda s: ship_l(s)[1].__setitem__("target", "S1"))) == 40.0
    assert live.first_change(base, edit(lambda s: ship_l(s)[0].__setitem__("block", "-Y"))) == 10.0
    assert live.first_change(base, edit(lambda s: ship_l(s).insert(0, {"t_s": 100.0, "n": 1, "target": "S1",
                                                                       "block": "auto"}))) == 10.0   # renumbered
    assert live.first_change(base, edit(lambda s: s["objects"][1]["launches"][0].__setitem__("n", 3))) == 30.0
    assert live.first_change(base, edit(lambda s: s["ship"].__setitem__("name", "NISO"))) is None
    paths, _atts = live.affected_rows(base, edit(lambda s: ship_l(s)[1].__setitem__("target", "S1")))
    assert paths == {"ship/RV#2"}
    paths, _atts = live.affected_rows(base, edit(lambda s: s["objects"][1]["launches"][0].__setitem__("n", 3)))
    assert paths == {"S1/RV#0", "S1/RV#1", "S1/RV#2"}             # the same launch, its n changed
    paths, _atts = live.affected_rows(base, edit(lambda s: s["objects"][1]["state"].__setitem__("range_km", 600.0)))
    assert {"S1", "S1/RV#0", "S1/RV#1", "ship/RV#0", "ship/RV#1"} <= paths and "ship" not in paths


def test_rv_launch_rows_and_cells(monkeypatch):
    """Phase 6, C1: the launched RVs are rows after every object and group member; they appear at t_s + 0.5 s per
    16 (the sets in parallel); the ownship's in a cell of the block (auto: the target's side; a full block hands
    over to the other), at the cell on the ship's attitude from its centre of gravity; an enemy ship's at its centre;
    identity of the launcher; a checkpoint taken up gives the same run (the nominal ejection: no dispersion)."""
    import numpy as np
    from truth import rv_launch as kl
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    from radar.rf import environment as env
    from truth import rv_launch as kl
    from truth import propagate as prop
    rel = lambda phi: {"type": "relative", "range_km": 200.0, "phi_deg": phi, "eps_deg": 0.0, "v_close_mps": 0.0}
    sc = _base()
    sc["meta"]["duration_s"] = 40.0
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"] += [{"id": "UP", "class": "SHIP", "identity": "hostile", "state": rel(90.0),
                       "launches": [{"t_s": 3.0, "n": 2, "target": "ship"}]},
                      {"id": "DOWN", "class": "SHIP", "state": rel(-90.0)}]
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": "UP"}, {"t_s": 5.0, "n": 1, "target": "DOWN"},
                              {"t_s": 10.0, "n": 130, "target": "UP", "block": "+Y"}]
    assert scn.validate(sc) == []
    sc = scn.normalise(sc)
    rows = prop.LiveSim.row_specs(sc)
    ids = [w.id for w in rows]
    assert ids[:7] == ["ship", "K1", "UP", "DOWN", "G1#0", "G1#1", "G1#2"]
    assert ids[9:12] == ["ship/RV#0", "ship/RV#1", "ship/RV#2"] and ids[-2:] == ["UP/RV#0", "UP/RV#1"]
    t_app = {w.id: w.t_appear for w in rows}
    assert t_app["ship/RV#2"] == 10.0 and t_app["ship/RV#17"] == 10.0 and t_app["ship/RV#18"] == 10.5
    assert t_app["ship/RV#131"] == 10.0 + (129 // 16) * 0.5 and t_app["UP/RV#1"] == 3.0
    sim = prop.LiveSim(sc).run()
    i = sim.idx
    assert (sim.rv_block[i["ship/RV#0"]], sim.rv_block[i["ship/RV#1"]]) == (1, -1)          # auto: target's side
    blk = sim.rv_block[[i[f"ship/RV#{k}"] for k in range(2, 132)]]
    assert (blk == 1).sum() == 127 and (blk == -1).sum() == 3      # +Y full after 1 + 127, the rest on -Y
    assert sim.rv_cell[i["ship/RV#2"]] == 1 and sim.rv_cell[i["ship/RV#131"]] == 3   # -Y: RV#1 in cell 0
    tr = sim.truth()
    at = prop.LiveSim(sc)                                            # C2: the states at the launch instants
    at.advance_to(3.0)
    k0 = at.idx["UP/RV#0"]
    d = 1e3 * (at.x[k0, :3] - at.x[at.idx["UP"], :3])
    axis, om = at._hull(at.idx["UP"])
    assert abs(np.linalg.norm(d) - kl.RV.enemy_launch_radius_m) < 1e-6 and abs(d @ axis) < 1e-6   # 10 m, mid-length
    assert d @ (at.x[0, :3] - at.x[at.idx["UP"], :3]) > 0.0                   # on the target's side
    dv = 1e3 * (at.x[k0, 3:] - at.x[at.idx["UP"], 3:])
    assert np.allclose(dv, np.cross(om, d) + 75.0 * d / 10.0, atol=1e-6)     # w x r + 75 m/s along the normal
    assert np.allclose(at.rv_nose[k0], d / 10.0)
    at.advance_to(10.0)
    m = at.flyers[0].m
    for k in (2, 20):
        kid = f"ship/RV#{k}"
        q = at.idx[kid]
        if k == 20:
            assert not at.spawned[q]                                 # the second salvo leaves 0.5 s later
            at.advance_to(10.5)
            m = at.flyers[0].m
        b, c = at.rv_block[q], at.rv_cell[q]
        rel = kl.niso_cell(b, c) + env.ARRAY_FROM_CG_M
        assert np.allclose(1e3 * m.T @ (at.x[q, :3] - at.x[0, :3]), rel, atol=1e-6)     # at its cell
        dv = 1e3 * (at.x[q, 3:] - at.x[0, 3:])
        normal = m[:, 1] * b
        assert np.allclose(dv, np.cross(at.flyers[0].w, m @ rel) + 75.0 * normal, atol=1e-6)
        assert np.allclose(at.rv_nose[q], normal)
    assert np.isnan(tr.r_km[int(np.searchsorted(tr.t_s, 2.0)), i["UP/RV#0"]]).all()          # not before 3 s
    assert scn.identity_of(sc, "UP/RV#1") == "hostile" and scn.identity_of(sc, "ship/RV#0") == "friendly"
    again = prop.LiveSim(sc)
    again.advance_to(25.0)
    again.restore(again.checkpoint_before(15.0))
    again.run()
    assert np.array_equal(again.truth().r_km, tr.r_km, equal_nan=True)
    assert np.array_equal(again.rv_cell, sim.rv_cell) and np.array_equal(again.rv_block, sim.rv_block)


def test_rv_launch_dispersion_ejection_speed(monkeypatch):
    """Launch dispersion, step 1 (user, 6 December 2026): the RVs of one enemy salvo (one launch point, one instant)
    leave at ejection speeds drawn around eject_speed_mps (eject_speed_sigma_mps, from the scenario seed and the RV's
    id: the same at every run), so their paths differ; dispersion = false gives the one nominal speed back."""
    from truth import rv_launch as kl
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, ignition_sigma_s=0.0))   # (all still coasting at 1.1 s)
    sc = _base()
    sc["meta"]["duration_s"] = 2.0
    sc["groups"] = []
    sc["objects"] = [{"id": "E", "class": "SHIP", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0,
                                                           "eps_deg": 90.0, "v_close_mps": 0.0},
                      "launches": [{"t_s": 1.0, "n": 4, "target": "ship"}]}]
    assert scn.validate(sc) == []
    sc = scn.normalise(sc)

    def speeds():
        s = prop.LiveSim(sc)
        s.advance_to(1.1)                                          # (launched at 1 s, coasting to its ignition)
        e = s.idx["E"]
        out = []
        for k in range(4):
            i = s.idx[f"E/RV#{k}"]
            out.append(1e3 * float(np.linalg.norm(s.x[i, 3:] - s.x[e, 3:])))
        return np.array(out)
    v = speeds()
    assert np.allclose(v, speeds())                                # reproducible
    assert np.ptp(v) > 0.05 and np.all(np.abs(v - kl.RV.eject_speed_mps) < 4 * kl.RV.eject_speed_sigma_mps + 0.5)
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    v0 = speeds()
    assert np.ptp(v0) < 1e-6


def test_rv_launch_dispersion_ejection_direction(monkeypatch):
    """Launch dispersion, step 2 (user, 6 December 2026): the RVs of one enemy salvo leave in directions tilted from
    the launch normal (eject_dir_sigma_deg per axis), their noses along them (tip-off), from the one launch point;
    without dispersion, one direction for all."""
    from truth import rv_launch as kl
    sc = _base()
    sc["meta"]["duration_s"] = 2.0
    sc["groups"] = []
    sc["objects"] = [{"id": "E", "class": "SHIP", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0,
                                                           "eps_deg": 90.0, "v_close_mps": 0.0},
                      "launches": [{"t_s": 1.0, "n": 8, "target": "ship"}]}]
    sc = scn.normalise(sc)

    def dirs():
        s = prop.LiveSim(sc)
        s.advance_to(1.1)
        e = s.idx["E"]
        out, noses, pos = [], [], []
        for k in range(8):
            i = s.idx[f"E/RV#{k}"]
            dv = s.x[i, 3:] - s.x[e, 3:]
            out.append(dv / np.linalg.norm(dv))
            noses.append(s.rv_nose[i])                          # (its nose at the ejection)
        return np.array(out), np.array(noses)
    d, n = dirs()
    ang = np.degrees(np.arccos(np.clip(d @ d.mean(0) / np.linalg.norm(d.mean(0)), -1, 1)))
    assert ang.max() > 0.5 and ang.max() < 5 * kl.RV.eject_dir_sigma_deg
    assert np.all(np.einsum("ij,ij->i", d, n) > 0.995)                   # noses along the ejection (tip-off;
    # the velocity also has the launcher's rotation w x r and 0.1 s of differential gravity)
    an = np.degrees(np.arccos(np.clip(n @ n.mean(0) / np.linalg.norm(n.mean(0)), -1, 1)))
    assert an.max() > 0.5
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    d0, _n0 = dirs()
    assert np.allclose(d0, d0[0], atol=1e-9)


def test_rv_launch_dispersion_ignition_delay(monkeypatch):
    """Launch dispersion, step 3 (user, 6 December 2026): each launched RV ignites after its own delay, drawn around
    ignition_delay_s (ignition_sigma_s, at least 10 % of the nominal), its burn its delta-v over its own motor
    acceleration (step 4); the record gives
    it; without dispersion, the nominal delay for all."""
    from truth import rv_launch as kl
    sc = _base()
    sc["meta"]["duration_s"] = 20.0
    sc["groups"] = []
    sc["objects"] = [{"id": "E", "class": "SHIP", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0,
                                                           "eps_deg": 90.0, "v_close_mps": 0.0},
                      "launches": [{"t_s": 1.0, "n": 8, "target": "ship"}]}]
    sc = scn.normalise(sc)

    def delays():
        s = prop.LiveSim(sc)
        s.advance_to(3.0)
        rec = s.rv_record()
        out = []
        for k in range(8):
            r = rec[f"E/RV#{k}"]
            out.append(r["ignition_time_s"] - r["launch_time_s"])
            i = s.idx[f"E/RV#{k}"]
            assert s.rv_t_end[i] - s.rv_t_ign[i] == pytest.approx(kl.RV.motor_dv_mps / s.rv_g[i])
        return np.array(out)
    d = delays()
    assert np.allclose(d, delays())
    assert np.ptp(d) > 0.02 and d.min() >= 0.1 * kl.RV.ignition_delay_s - 1e-12
    assert np.all(np.abs(d - kl.RV.ignition_delay_s) < 5 * kl.RV.ignition_sigma_s)
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    assert np.allclose(delays(), kl.RV.ignition_delay_s)


def test_rv_launch_dispersion_motor_accel(monkeypatch):
    """Launch dispersion, step 4 (user, 6 December 2026): each launched RV's main motor has its own acceleration,
    drawn around motor_accel_mps2 (motor_accel_sigma_pct, not clipped), its delta-v fixed: the burn lasts
    motor_dv_mps / that acceleration, the record gives the full delta-v after burn-out; the same at every run;
    without dispersion, the nominal acceleration and burn time for all."""
    from truth import rv_launch as kl
    sc = _base()
    sc["meta"]["duration_s"] = 20.0
    sc["groups"] = []
    sc["objects"] = [{"id": "E", "class": "SHIP", "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0,
                                                           "eps_deg": 90.0, "v_close_mps": 0.0},
                      "launches": [{"t_s": 1.0, "n": 8, "target": "ship"}]}]
    sc = scn.normalise(sc)
    k0 = kl.RV

    def accels():
        s = prop.LiveSim(sc)
        s.advance_to(16.0)                            # every burn over (ignition < 1.5 s, burn < 12.7 s)
        rec = s.rv_record()
        g = []
        for k in range(8):
            kid = f"E/RV#{k}"
            i, r = s.idx[kid], rec[kid]
            g.append(s.rv_g[i])
            assert s.rv_g[i] == prop.motor_accel_mps2(s.seed, kid)
            assert s.rv_t_end[i] - s.rv_t_ign[i] == pytest.approx(k0.motor_dv_mps / s.rv_g[i])
            assert r["motor_end_time_s"] - r["ignition_time_s"] == pytest.approx(prop.burn_time_s(s.seed, kid))
            assert r["motor_dv_used_mps"] == pytest.approx(k0.motor_dv_mps)
        return np.array(g)
    g = accels()
    assert np.array_equal(g, accels())
    assert np.ptp(g) > 0.005 * k0.motor_accel_mps2
    assert np.all(np.abs(g / k0.motor_accel_mps2 - 1.0) < 0.05 * k0.motor_accel_sigma_pct)
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    assert np.allclose(accels(), k0.motor_accel_mps2)
    with pytest.raises(kl.ParamError):
        kl.load(lambda key: 40.0 if key.endswith(".motor_accel_sigma_pct") else P.get(key))

def test_rv_pointing_jitter_law():
    """RV pointing jitter, J2 (user, 6 December 2026): per RV and per axis the seeker's and the attitude control's
    sums of sines (0.5 deg each, 1 sigma): RMS sqrt(0.5^2 + 0.5^2) deg per axis over a long time, frequencies in
    0.2-2 Hz, the same at every call, another RV another draw; the quaternion turns the attitude in the body frame;
    jitter = false: no rotation; bad values refused at load time."""
    from radar.rf import frames
    from infra.params import ParamError
    from truth import rv_pointing as kp
    k = kp.KP
    tm = kp.terms(7, "E/RV#0")
    m = 2 * k.n_sines
    assert tm.shape == (3, m, 3) and np.array_equal(tm, kp.terms(7, "E/RV#0"))
    assert not np.allclose(tm, kp.terms(7, "E/RV#1")) and not np.allclose(tm, kp.terms(8, "E/RV#0"))
    f = tm[..., 1] / (2 * math.pi)
    assert f.min() >= k.f_min_hz and f.max() <= k.f_max_hz
    t = np.arange(0.0, 2000.0, 0.01)
    w = np.degrees(kp.rotvec(tm, t))                     # (n_t, 3)
    assert w.shape == (len(t), 3)
    want = math.hypot(k.seeker_sigma_deg, k.attitude_sigma_deg)
    assert np.allclose(np.sqrt(np.mean(w * w, axis=0)), want, rtol=0.03)
    assert np.abs(w).max() < 2.0 * math.sqrt(2.0 * k.n_sines) * want
    q = np.array([0.9, 0.1, -0.3, 0.2]) / np.linalg.norm([0.9, 0.1, -0.3, 0.2])
    dq = kp.quats(tm, np.array([3.7]))[0]
    rv = kp.rotvec(tm, np.array([3.7]))[0]
    a = np.linalg.norm(rv)
    rot = frames.quat_to_matrix(np.r_[math.cos(a / 2), math.sin(a / 2) * rv / a])
    assert np.allclose(frames.quat_to_matrix(kp.apply(q, dq)), frames.quat_to_matrix(q) @ rot, atol=1e-12)
    assert np.isnan(kp.apply(np.full(4, np.nan), dq)).all()
    off = dataclasses.replace(k, jitter=False)
    assert np.allclose(kp.rotvec(kp.terms(7, "E/RV#0", off), t[:100]), 0.0)
    assert np.allclose(kp.quats(kp.terms(7, "E/RV#0", off), t[:3]), [1.0, 0.0, 0.0, 0.0])
    for key, bad in (("f_min_hz", 3.0), ("n_sines", 0), ("seeker_sigma_deg", -1.0), ("jitter", 1)):
        with pytest.raises(ParamError):
            kp.load(lambda name, key=key, bad=bad: bad if name.endswith("." + key) else P.get(name))

def test_rv_launch_pitchover_and_burn(monkeypatch):
    """Phase 6, C3: a launched RV slews from its ejection toward the predicted intercept point within its agility
    (360 deg/s, 360 deg/s2), ignites 10 / 75 s after its launch, thrusts 25 g along its real nose for 12.24 s
    (3 km/s), its pitch-over ending at 0.01 deg under thrust; the steps are cut at turn_step_s while it turns; a
    checkpoint taken up in the burn gives the same run (the nominal flight: no dispersion)."""
    import math
    import numpy as np
    from truth import rv_launch as kl
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    from truth import propagate as prop
    k = kl.RV
    sc = _base()
    sc["meta"]["duration_s"] = 30.0
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}                # ahead of the ship (its nose, prograde)
    sc["groups"] = []
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": "K1", "block": "-Y"}]   # ejected sideways: ~90 deg
    sc = scn.normalise(sc)
    sim = prop.LiveSim(sc)
    i, tg = sim.idx["ship/RV#0"], sim.idx["K1"]
    assert math.isclose(sim.rv_t_ign[i], 5.0 + 10.0 / 75.0) and math.isclose(sim.rv_t_end[i] - sim.rv_t_ign[i],
                                                                             3000.0 / (25 * 9.80665))
    w_max, ts, v_rel, dacs = 0.0, [], {}, {}
    while sim.step():
        if sim.active[i]:
            w_max = max(w_max, float(np.linalg.norm(sim.rv_w[i])))
            v_rel[round(sim.t, 6)] = sim.x[i, 3:] - sim.x[0, 3:]
            dacs[round(sim.t, 6)] = float(sim.rv_dacs[i])
        ts.append(sim.t)
    assert w_max <= math.radians(360.0) + 1e-12
    t_po = sim.rv_t_po[i]
    assert sim.rv_t_ign[i] < t_po < sim.rv_t_ign[i] + 2.0                       # bang-bang: < 1 s per 90 deg
    # after the pitch-over the nose stays on the intercept direction: the relative velocity grows by 25 g x time
    t_a, t_b = math.ceil(t_po * 10) / 10 + 0.1, math.floor(sim.rv_t_end[i] * 10) / 10
    gained = 1e3 * np.linalg.norm(v_rel[round(t_b, 6)] - v_rel[round(t_a, 6)])
    assert abs(gained - k.motor_accel_mps2 * (t_b - t_a)) < 0.01 * k.motor_accel_mps2 * (t_b - t_a)
    # burn-out: no more motor; only the DACS of the guidance (C4) and the gravity difference change the velocity
    t_c = math.ceil(sim.rv_t_end[i] * 10) / 10 + 0.1
    spent = dacs[round(t_c + 2.0, 6)] - dacs[round(t_c, 6)]
    assert 1e3 * np.linalg.norm(v_rel[round(t_c + 2.0, 6)] - v_rel[round(t_c, 6)]) < spent + 1.0
    again = prop.LiveSim(sc)
    again.advance_to(12.0)
    again.restore(again.checkpoint_before(11.0))
    again.run()
    assert np.array_equal(again.truth().r_km, sim.truth().r_km, equal_nan=True)
    assert again.rv_t_po[i] == t_po


def test_rv_control_compiled_matches_numpy():
    """RTT-1a (user, 14 December 2026): the launched RVs' control in one compiled call (truth/fast.rv_control_all)
    gives the per-RV numpy loop's run to rounding: a salvo of 4 RVs on a target at 2 g (pitch-over, PN, DACS budget
    emptied), positions within 1 mm, the same pitch-over / PN start times, DACS spent and impacts."""
    import numpy as np
    from truth import fast
    from truth import propagate as prop
    if not fast.USE_NUMBA:
        pytest.skip("numba off: one path only")
    sc = _base()
    sc["meta"]["duration_s"] = 90.0
    sc["groups"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["objects"][0]["manoeuvres"] = [{"type": "burn", "t_s": 0.0, "duration_s": 90.0,
                                       "accel_mps2": [0.0, 0.0, 2.0 * 9.80665], "frame": "rtn"}]
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 4, "target": "K1", "block": "-Y"}]
    sc = scn.normalise(sc)
    runs = {}
    try:
        for flag in (True, False):
            prop.LiveSim.rv_compiled = flag
            runs[flag] = prop.LiveSim(sc).run()
    finally:
        prop.LiveSim.rv_compiled = True
    a, b = runs[True], runs[False]
    ta, tb = a.truth(), b.truth()
    assert ta.r_km.shape == tb.r_km.shape
    assert np.array_equal(np.isnan(ta.r_km), np.isnan(tb.r_km))
    assert np.nanmax(np.abs(ta.r_km - tb.r_km)) < 1e-6                         # km: 1 mm
    kr = a.rv_rows
    assert len(kr) == 4
    assert np.allclose(a.rv_t_po[kr], b.rv_t_po[kr], equal_nan=True)
    assert np.allclose(a.t_pn[kr], b.t_pn[kr], equal_nan=True)
    assert np.allclose(a.rv_dacs[kr], b.rv_dacs[kr], atol=1e-6)
    assert np.allclose(ta.t_impact_s, tb.t_impact_s, equal_nan=True)


def test_rk4_with_held_thrust_compiled_matches_numpy(monkeypatch):
    """RTT-1a task 4 (user, 15 December 2026): a step with the launched RVs' motor running goes through the compiled
    RK4 (fast.rk4_step with the held accelerations); the same run as the numpy step (_accel) on a salvo of 4 RVs."""
    import numpy as np
    from truth import fast
    from truth import propagate as prop
    if not fast.USE_NUMBA:
        pytest.skip("numba off: one path only")
    sc = _base()
    sc["meta"]["duration_s"] = 60.0
    sc["groups"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 4, "target": "K1", "block": "-Y"}]
    sc = scn.normalise(sc)
    new = prop.LiveSim(sc).run().truth()
    orig = prop.LiveSim._held_accel
    monkeypatch.setattr(prop.LiveSim, "_held_accel",
                        lambda self, t0, act: False if self._burning(t0, act) else orig(self, t0, act))
    old = prop.LiveSim(sc).run().truth()
    assert np.array_equal(np.isnan(new.r_km), np.isnan(old.r_km))
    assert np.nanmax(np.abs(new.r_km - old.r_km)) < 1e-6                       # km: 1 mm (the same bits measured)


def test_rv_launch_guidance_and_dacs():
    """Phase 6, C4: the proportional navigation of a launched RV starts at the end of its pitch-over; the DACS spends
    at most 1000 - 700 = 300 m/s during the burn and 1000 m/s in all; a target at constant velocity is hit (miss
    below 1 m), the guidance ends when the range opens; a target accelerating 2 g throughout empties the budget;
    a checkpoint taken up during the guidance gives the same run."""
    import math
    import numpy as np
    from truth import rv_launch as kl
    from truth import propagate as prop
    k = kl.RV

    def scenario(acc_mps2):
        sc = _base()
        sc["meta"]["duration_s"] = 90.0
        sc["groups"] = []
        sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                     "v_close_mps": 2000.0}            # ahead of the ship
        sc["objects"][0]["manoeuvres"] = ([{"type": "burn", "t_s": 0.0, "duration_s": 90.0,
                                            "accel_mps2": [0.0, 0.0, acc_mps2], "frame": "rtn"}] if acc_mps2 else [])
        sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": "K1", "block": "-Y"}]
        return scn.normalise(sc)

    def fly(sc):
        sim = prop.LiveSim(sc)
        i = sim.idx["ship/RV#0"]
        in_burn = None
        while sim.step():
            if in_burn is None and sim.t >= sim.rv_t_end[i] - 1e-9:
                in_burn = float(sim.rv_dacs[i])                 # the DACS spent up to the burn-out
        return sim, i, in_burn

    sim, i, in_burn = fly(scenario(0.0))
    assert math.isfinite(sim.rv_t_po[i]) and sim.t_pn[i] == sim.rv_t_po[i]          # PN from the pitch-over end
    assert sim.rv_t_po[i] < sim.rv_t_end[i]
    assert in_burn <= k.dacs_in_burn_mps + 1e-9 and sim.rv_dacs[i] <= k.dacs_dv_mps + 1e-9
    assert sim.pn_done[i] and sim.miss[i] < 1e-3                               # hit: below 1 m, then the range opens
    tr = sim.truth()
    assert tr.t_pn_start_s[sim.idx["ship/RV#0"]] == sim.t_pn[i] and tr.miss_km[i] == sim.miss[i]

    hard, j, in_burn = fly(scenario(2.0 * 9.80665))
    assert in_burn <= k.dacs_in_burn_mps + 1e-9
    assert abs(hard.rv_dacs[j] - k.dacs_dv_mps) < 1e-6                       # the budget spent, no more
    assert hard.miss[j] > 1.0                                                  # 2 g for ~50 s: out of reach

    again = prop.LiveSim(scenario(0.0))
    again.advance_to(35.0)
    again.restore(again.checkpoint_before(25.0))                               # in the guidance, after burn-out
    again.run()
    assert np.array_equal(again.truth().r_km, tr.r_km, equal_nan=True)
    assert again.miss[i] == sim.miss[i] and again.rv_dacs[i] == sim.rv_dacs[i]


def test_rv_launch_truth_record(monkeypatch):
    """Phase 6, C5: Truth gives the record of each launched RV (point C7): launch, ignition, end of pitch-over, end
    of burn (None until reached), motor delta-v spent (3 km/s after burn-out), DACS spent and budget empty, miss
    distance = miss_km x 1000; an RV whose launcher is gone is not launched; the record survives the journal's JSON
    and a checkpoint taken up (the nominal flight: no dispersion)."""
    import json
    import math
    from truth import rv_launch as kl
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    import numpy as np
    from truth import engine
    from truth import rv_launch as kl
    from truth import propagate as prop
    k = kl.RV
    sc = _base()
    sc["meta"]["duration_s"] = 90.0
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    sc["objects"].append({"id": "LOW", "class": "SHIP",       # 1000 km from the Earth's centre: impacted at once
                          "state": {"type": "relative", "range_km": 6000.0, "phi_deg": 180.0, "eps_deg": 0.0,
                                    "v_close_mps": 0.0, "frame": "inertial"},      # (the ship on +X, nu = 0)
                          "launches": [{"t_s": 20.0, "n": 1, "target": "ship"}]})
    sc["ship"]["launches"] = [{"t_s": 5.0, "n": 1, "target": "K1", "block": "-Y"}]
    sc = scn.normalise(sc)
    sim = prop.LiveSim(sc)
    i = sim.idx["ship/RV#0"]
    sim.advance_to(10.0)                                                      # in the burn
    r = sim.truth().rv["ship/RV#0"]
    assert r["launcher"] == "ship" and r["target"] == "K1" and r["block"] == -1 and r["cell"] == 0 and r["launched"]
    assert r["launch_time_s"] == 5.0 and math.isclose(r["ignition_time_s"], 5.0 + 10.0 / 75.0)
    assert r["pitchover_end_time_s"] == sim.rv_t_po[i] and r["motor_end_time_s"] is None
    assert math.isclose(r["motor_dv_used_mps"], k.motor_accel_mps2 * (10.0 - r["ignition_time_s"]))
    assert r["miss_distance_m"] is not None or not sim.pn_on[i]
    sim.run()
    tr = sim.truth()
    r = tr.rv["ship/RV#0"]
    assert r["motor_end_time_s"] == sim.rv_t_end[i] and math.isclose(r["motor_dv_used_mps"], k.motor_dv_mps)
    assert r["dacs_dv_used_mps"] == sim.rv_dacs[i] and not r["dacs_budget_empty"]
    assert r["miss_distance_m"] == 1e3 * tr.miss_km[i] and r["miss_distance_m"] < 1.0
    low = tr.rv["LOW/RV#0"]
    assert not low["launched"] and low["launch_time_s"] is None and low["motor_dv_used_mps"] == 0.0
    assert "rv" in engine._TRUTH_LISTS and json.loads(json.dumps(tr.rv, default=float)) == tr.rv
    again = prop.LiveSim(sc)
    again.advance_to(30.0)
    again.restore(again.checkpoint_before(25.0))
    again.run()
    assert again.truth().rv == tr.rv


def _rv_engagement(n: int = 1, enemy: bool = False, duration: float = 90.0) -> dict:
    """A launch scenario of the RV tests (C6): K1 300 km ahead of the ship (its nose, prograde), closing at 2 km/s,
    not manoeuvring; NISO fires n RVs at it, or K1 (made a SHIP) fires one at NISO."""
    sc = _base()
    sc["meta"]["duration_s"] = duration
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = []
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    if enemy:
        sc["objects"][0]["class"] = "SHIP"
        sc["objects"][0]["launches"] = [{"t_s": 5.0, "n": 1, "target": "ship"}]
    else:
        sc["ship"]["launches"] = [{"t_s": 5.0, "n": n, "target": "K1"}]
    return scn.normalise(sc)


def test_rv_launch_numpy_equals_numba(monkeypatch):
    """Phase 6, C6: a scenario with launched RVs gives the same paths with the compiled kernels (sim.use_numba) and
    with the numpy code (the records to the bit on the desktop, the miss distances to rounding)."""
    import numpy as np
    from truth import fast
    from truth import propagate as prop
    if not fast.USE_NUMBA:
        pytest.skip("numba not installed or sim.use_numba false")
    sc = _rv_engagement(n=3)
    a = prop.LiveSim(sc).run()
    monkeypatch.setattr(fast, "USE_NUMBA", False)
    b = prop.LiveSim(sc).run()
    ra, rb = a.truth().r_km, b.truth().r_km
    assert np.array_equal(np.isnan(ra), np.isnan(rb))
    assert np.allclose(ra, rb, rtol=0.0, atol=1e-9, equal_nan=True)            # (1 um)
    for k in range(3):
        i = a.idx[f"ship/RV#{k}"]
        assert abs(a.miss[i] - b.miss[i]) < 1e-9 and a.rv_t_po[i] == b.rv_t_po[i]
        assert abs(a.rv_dacs[i] - b.rv_dacs[i]) < 1e-6


def test_rv_launch_enemy_intercepts_the_ship():
    """Phase 6, C6: an RV launched by an enemy ship at the ownship ("ship") ejects from its 10 m point, flies its
    pitch-over, burn and guidance, and hits NISO's centre of gravity (miss below 1 m), its DACS within budget."""
    from truth import rv_launch as kl
    from truth import propagate as prop
    sim = prop.LiveSim(_rv_engagement(enemy=True)).run()
    r = sim.truth().rv["K1/RV#0"]
    assert r["launched"] and r["block"] is None and r["pitchover_end_time_s"] is not None
    assert r["miss_distance_m"] < 1.0 and r["dacs_dv_used_mps"] <= kl.RV.dacs_dv_mps
    assert sim.pn_tgt[sim.idx["K1/RV#0"]] == 0


def test_rv_launch_live_edit_resumes_as_a_full_run():
    """Phase 6, C6: an edit of the launches while the run goes on (a launch added later, a target changed) takes the
    run up from the last checkpoint before the change (sim/live.resume) and gives the same truth as a full run of the
    edited scenario."""
    import copy
    import numpy as np
    from sim import live
    from truth import propagate as prop
    sc = _rv_engagement(n=2)
    for change in (lambda s: s["ship"]["launches"].append({"t_s": 32.0, "n": 1, "target": "K1", "block": "auto"}),
                   lambda s: s["ship"]["launches"][0].__setitem__("n", 3)):
        sim = prop.LiveSim(sc).run()
        new = copy.deepcopy(sc)
        change(new)
        t = live.first_change(sc, new)
        assert t is not None and t > 0.0
        resumed = live.resume(sim, new)
        assert resumed.t <= t
        resumed.run()
        full = prop.LiveSim(new).run()
        assert [w.id for w in resumed.rows] == [w.id for w in full.rows]
        assert np.array_equal(resumed.truth().r_km, full.truth().r_km, equal_nan=True)
        assert resumed.truth().rv == full.truth().rv


def test_rv_launch_attitude_in_truth():
    """Phase 6, D1 (Q1): the attitude of a launched RV (rv_m) is recorded in Truth (att_ids, att_q) from its launch;
    the geometry's nose (G5) is its body Z, no longer its velocity relative to the ship; a checkpoint taken up gives
    the same recorded attitudes."""
    import numpy as np
    from truth import geometry as sgeo
    from truth import propagate as prop
    sc = _rv_engagement()
    sim = prop.LiveSim(sc).run()
    tr = sim.truth()
    kid = "ship/RV#0"
    i = sim.idx[kid]
    assert kid in tr.att_ids
    q = tr.att_q[:, tr.att_ids.index(kid)]
    born = tr.t_s >= tr.t_appear_s[i] - 1e-9
    alive = born & np.isfinite(tr.r_km[:, i, 0])
    assert np.isnan(q[~born]).all() and np.isfinite(q[alive]).all() and alive.sum() > 10
    assert np.allclose(np.linalg.norm(q[alive], axis=1), 1.0)
    g = sgeo.geometry(sc, tr)
    j = g.ids.index(kid)
    seen = 0
    for n, t in enumerate(g.t_s):
        m = tr.attitude(kid, float(t))
        if m is None or not np.isfinite(g.nose_ship[n, j, 0]):
            continue
        want = sgeo._ship_m(tr, float(t)).T @ m[:, 2]
        assert np.allclose(g.nose_ship[n, j], want, atol=1e-9)
        seen += 1
    assert seen > 10
    again = prop.LiveSim(sc)
    again.advance_to(35.0)
    again.restore(again.checkpoint_before(12.0))                               # in the burn
    again.run()
    assert np.array_equal(again.truth().att_q, tr.att_q, equal_nan=True)


def test_rv_launch_in_the_editor_preview(monkeypatch):
    """Phase 6, E1 follow-up (user, 6 December 2026, option a): the editor's preview flies the launched RVs (pitch-over,
    motor, DACS, guidance at fine steps up to their burn-out): a NISO salvo and an enemy RV hit as in the real
    computation (miss below 1 m), pitch-over end within a step, DACS spent within 15 %; the salvo previews quickly
    (the nominal flight: no dispersion)."""
    import time
    from truth import rv_launch as kl
    monkeypatch.setattr(kl, "RV", dataclasses.replace(kl.RV, dispersion=False))
    from sim import preview as pv
    from truth import propagate as prop
    for n, enemy in ((16, False), (1, True)):
        sc = _rv_engagement(n=n, enemy=enemy)
        t0 = time.perf_counter()
        p = pv.preview_sim(sc)
        p.run()
        took = time.perf_counter() - t0
        real = prop.LiveSim(sc).run().truth().rv
        for kid, a in p.truth().rv.items():
            b = real[kid]
            assert a["miss_distance_m"] is not None and a["miss_distance_m"] < 1.0
            assert abs(a["pitchover_end_time_s"] - b["pitchover_end_time_s"]) <= 0.1 + 1e-9
            assert abs(a["dacs_dv_used_mps"] - b["dacs_dv_used_mps"]) <= 0.15 * b["dacs_dv_used_mps"] + 1.0
        assert took < 5.0


def _standalone_rv(manoeuvres: list, duration: float = 60.0) -> dict:
    """D1 (Q2-Q4): K1, a standalone RV 300 km ahead of the ship closing at 2 km/s, with the given manoeuvres."""
    sc = _base()
    sc["meta"]["duration_s"] = duration
    sc["groups"] = []
    sc["objects"][0]["manoeuvres"] = manoeuvres
    sc["objects"][0]["state"] = {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0}
    return scn.normalise(sc)


def test_standalone_rv_attitude_thrust(monkeypatch):
    """Phase 6, D1 (Q2-Q4): a standalone RV without waypoints flies the attitude type thrust: it starts with its nose
    on its velocity relative to the ship; under a burn its nose turns onto the burn's direction (RV agility, rate
    never above slew_rate_dps); below rv_launch.thrust_min_mps2 (0.1 m/s2) and without target its attitude is held;
    with a pn manoeuvre not started its seeker is on its target; the paths are those without the attitude (V1); numpy
    = numba and a checkpoint taken up give the same recorded attitudes."""
    from truth import rv_pointing as kpt       # the perfect aim (no pointing jitter, section 9)
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    import math
    import numpy as np
    from truth import fast
    from truth import geometry as sgeo
    from truth import rv_launch as kl
    from truth import propagate as prop

    def nose(tr, t):
        return tr.attitude("K1", t)[:, 2]

    def ang(a, b):
        return math.degrees(math.acos(float(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1.0, 1.0))))

    burn = [{"type": "burn", "t_s": 10.0, "duration_s": 20.0, "accel_mps2": [0.0, 5.0, 0.0], "frame": "rtn"}]
    sim = prop.LiveSim(_standalone_rv(burn))
    i = sim.idx["K1"]
    assert sim.thr_rows.tolist() == [i]
    w_max = 0.0
    while sim.step():
        w_max = max(w_max, float(np.linalg.norm(sim.rv_w[i])))
    assert math.degrees(w_max) <= kl.RV.slew_rate_dps + 1e-9 and w_max > 0.0
    tr = sim.truth()
    assert "K1" in tr.att_ids
    assert ang(nose(tr, 0.0), tr.v_kms[0, i] - tr.v_kms[0, 0]) < 1e-9           # starts on the relative velocity
    k = int(np.flatnonzero(np.isclose(tr.t_s, 20.0))[0])
    want = prop.frame_matrix("rtn", tr.r_km[k, i], tr.v_kms[k, i], sim.axes) @ np.array([0.0, 5.0, 0.0])
    assert ang(nose(tr, 20.0), want) < 0.01                                     # on the burn's direction
    assert ang(nose(tr, 40.0), nose(tr, 59.0)) < 1e-9                           # no thrust, no target: held
    g = sgeo.geometry(_standalone_rv(burn), tr)                                # the geometry reads it (G5)
    q = int(np.flatnonzero(np.isclose(g.t_s, 20.0))[0])
    assert np.allclose(g.nose_ship[q, g.ids.index("K1")], sgeo._ship_m(tr, 20.0).T @ nose(tr, 20.0), atol=1e-9)

    bare = prop.LiveSim(_standalone_rv(burn))                                  # the same paths without attitude
    bare.thr_rows = bare.thr_rows[:0]
    bare.run()
    assert np.array_equal(bare.truth().r_km, tr.r_km, equal_nan=True)

    weak = prop.LiveSim(_standalone_rv([dict(burn[0], accel_mps2=[0.0, 0.09, 0.0])])).run().truth()
    assert ang(nose(weak, 0.0), nose(weak, 50.0)) < 1e-9                        # below 0.1 m/s2: held

    seek = prop.LiveSim(_standalone_rv([{"type": "pn", "start_range_km": 1.0, "target": "ship"}])).run().truth()
    k = int(np.flatnonzero(np.isclose(seek.t_s, 20.0))[0])
    assert ang(nose(seek, 20.0), seek.r_km[k, 0] - seek.r_km[k, i]) < 0.01     # seeker on the target

    sc = _standalone_rv(burn + [{"type": "pn", "start_range_km": 250.0, "target": "ship"}])
    a = prop.LiveSim(sc).run()
    again = prop.LiveSim(sc)
    again.advance_to(35.0)
    again.restore(again.checkpoint_before(15.0))
    again.run()
    assert np.array_equal(again.truth().att_q, a.truth().att_q, equal_nan=True)
    if fast.USE_NUMBA:
        monkeypatch.setattr(fast, "USE_NUMBA", False)
        b = prop.LiveSim(sc).run()
        assert np.allclose(a.truth().att_q, b.truth().att_q, rtol=0.0, atol=1e-9, equal_nan=True)


def test_rv_waypoints_use_the_rv_agility(monkeypatch):
    """Phase 6, D1 (Q5): an RV flying waypoints is bounded by the RV agility (sim.rv_launch.slew_rate_dps,
    slew_accel_dps2: 360 deg/s, 360 deg/s2), a SHIP by the ownship's repointing.*: a 180 deg turn asked at 300 deg/s is
    valid for an RV only, flown faster than the ship's bound and never above 360 deg/s; rate_dps above 360 refused;
    numpy = numba."""
    from truth import rv_pointing as kpt       # the perfect aim (no pointing jitter, section 9)
    monkeypatch.setattr(kpt, "KP", dataclasses.replace(kpt.KP, jitter=False))
    import math
    from truth import fast
    from truth import rv_launch as kl
    from infra.params import P

    def sc(cls, rate):
        k = {"id": "K", "class": cls,
             "state": {"type": "relative", "range_km": 300.0, "phi_deg": 30.0, "eps_deg": 10.0, "v_close_mps": 5000.0,
                       "frame": "inertial"},
             "attitude": [{"t_s": 0.0, "attitude": _fixed()},
                          {"t_s": 1.0, "rate_dps": rate, "attitude": _fixed(yaw=180.0)}]}
        return {"meta": {"name": "p", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 6.0, "step_s": 0.1},
                "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 30.0,
                                   "argp_deg": 0.0, "nu_deg": 0.0},
                         "attitude": [{"t_s": 0.0, "attitude": {"type": "prograde"}}]},
                "objects": [k], "groups": []}                       # (not validated here: some are refused)

    assert att.limits("RV") == (kl.RV.slew_rate_dps, kl.RV.slew_accel_dps2) == (360.0, 360.0)
    assert att.limits("SHIP") == att.limits() == (P.get("repointing.rate_max_dps"), P.get("repointing.accel_max_dps2"))
    assert scn.validate(sc("RV", 300.0)) == []
    assert any("rate_dps must lie in ]0, 360]" in e for e in scn.validate(sc("RV", 400.0)))
    assert any("repointing.rate_max_dps" in e for e in scn.validate(sc("SHIP", 300.0)))

    def turned(tr):
        return [_nose_off_deg(tr.attitude("K", t), tr.attitude("K", 0.0)[:, 2]) for t in (1.0, 2.0, 3.0)]
    a = prop.propagate(scn.normalise(sc("RV", 300.0)))
    off = turned(a)
    # 180 deg at 360 deg/s2 (peak ~255 deg/s, below the 300 asked): about 1.4 s, ~150 deg after 1 s (a SHIP at
    # 15 deg/s2 would need ~7 s)
    assert off[0] < 1e-6 and 120.0 < off[1] < 180.0 and abs(off[2] - 180.0) < 1e-3
    sim = prop.LiveSim(scn.normalise(sc("RV", 300.0)))
    j = sim.idx["K"]
    w_max = 0.0
    while sim.step():
        w_max = max(w_max, float(np.linalg.norm(sim.flyers[j].w)))
    assert 30.0 < math.degrees(w_max) <= 360.0 + 1e-9
    if fast.USE_NUMBA:
        monkeypatch.setattr(fast, "USE_NUMBA", False)
        b = prop.propagate(scn.normalise(sc("RV", 300.0)))
        assert np.allclose(a.att_q, b.att_q, rtol=0.0, atol=1e-9, equal_nan=True)


def test_track_menu_classification_and_characterisation():
    """MANUAL-CHAR (user, 14 December 2026): the TAC DISP track menu's two submenus (no window): Classification (the
    manual identities, then their removal) and Characterisation (the CMS's classes, the excluded ones left out, then
    their removal), the manual one checked, each removal enabled only when manual; the class tag and the Info line
    say "M" for a class given by hand; the menu's choice goes to the radar's characterise / classify."""
    from types import SimpleNamespace
    from cms import cms
    from ui.common import sim_view as sv
    row = {"track": 3, "identity": "hostile", "manual": True, "class_probs": {"RV": 1.0}, "class_manual": True}
    m = sv.operator_menu_entries(row)
    assert list(m) == [sv.AT_ENTRIES, "Classification", "Characterisation"]   # (AT entries at the top, 15 Dec 2026)
    assert [v for _t, v, _c, _e in m["Classification"]] == list(cms.MANUAL_IDENTITIES) + [""]
    assert [v for _t, v, _c, _e in m["Characterisation"]] == list(cms.manual_classes()) + [""]
    assert not set(cms.CLASS_EXCLUDED) & {v for _t, v, _c, _e in m["Characterisation"]}
    assert [v for _t, v, c, _e in m["Characterisation"] if c] == ["RV"] and m["Characterisation"][-1][3]
    assert [v for _t, v, c, _e in m["Classification"] if c] == ["hostile"] and m["Classification"][-1][3]
    cms_row = {"track": 3, "identity": "pending", "class_probs": {"RV": 0.82, "DECOY": 0.18}}
    m2 = sv.operator_menu_entries(cms_row)
    assert not any(c for _t, _v, c, _e in m2["Characterisation"]) and not m2["Characterisation"][-1][3]
    assert not m2["Classification"][-1][3]
    assert sv._class_tag(row) == " RV M" and sv._class_tag(cms_row) == " RV 0.82"
    assert sv._char_text(row) == "RV M (operator)" and sv._char_text(cms_row) == "RV 0.82 (CMS)"
    assert sv._char_text({}) == "pending (CMS)"
    sent = []
    radar = SimpleNamespace(characterise=lambda tid, c: sent.append(("char", tid, c)),
                            classify=lambda tid, i: sent.append(("id", tid, i)))
    view = SimpleNamespace(radar=radar)
    sv.SimView.characterise_track(view, 3, "SHIP")
    sv.SimView.characterise_track(view, 3, "")
    sv.SimView.classify_track(view, 3, "neutral")
    assert sent == [("char", 3, "SHIP"), ("char", 3, None), ("id", 3, "neutral")]


def test_ort_track_menu_greyed_and_info():
    """ORT (user, 16 December 2026, O4-O6 / O9): an own RV track's menu has every entry greyed (identity, class and
    active tracking the system's); its Info says its class is the system's."""
    from ui.common import sim_view as sv
    row = {"track": 4, "identity": "friendly", "class_probs": {"RV": 1.0}, "ort": True, "level": 6, "mode": "ku"}
    m = sv.operator_menu_entries(row)
    assert all(not e and not c for entries in m.values() for _t, _v, c, e in entries)
    assert sv._char_text(row) == "RV (system: ORT)"
    assert any(e for _t, _v, _c, e in sv.operator_menu_entries(dict(row, ort=False))["Classification"])


def test_tac_disp_shows_the_friendly_objects_received_through_the_link():
    """Uplink display (user, 16 December 2026, V1-V9): in TAC DISP the friendly objects' messages received through the
    data link are drawn as the friendly frame with their link number, at the received state carried to the instant
    shown (ICRF -> the ship's axes -> the view); a "drop" draws nothing; not in RADAR DATA alone; the truth is not read."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    v = sv.SimView()
    sc = _orbit_sc(20.0, step=0.1)
    tr = prop.propagate(sc)
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    t = float(min(v.t, v.t_known()))
    r_s, v_s = geo.states_at(v.truth, t)
    m = v.truth.attitude("ship", t)
    ship_pts = np.array([[0.0, 0.0, 10.0], [3.0, 4.0, 5.0]])
    msgs = {1: {"t_s": t, "sender": 1, "kind": "state", "frame": "inertial", "r_km": list(r_s[0] + m @ ship_pts[0]),
                "v_kms": [0.0, 0.0, 0.0], "identity": "friendly"},
            2: {"t_s": t - 2.0, "sender": 2, "kind": "state", "frame": "inertial",
                "r_km": list(r_s[0] + m @ ship_pts[1] - 2.0 * np.array([0.5, 0.0, 0.0])),
                "v_kms": [0.5, 0.0, 0.0], "identity": "friendly"},
            3: {"t_s": t, "sender": 3, "kind": "drop"}}
    nums, p = v._uplink_places(msgs, t)
    assert nums == [1, 2]                                                 # (the drop draws nothing)
    assert np.allclose(p, v._ship_points(ship_pts, v.t), atol=1e-6)       # (message 2 carried by its velocity)
    v.set_view_keys({"truth": False, "radar": False, "tactical": True})
    radar = v.radar
    try:
        v.radar = types.SimpleNamespace(active=True, uplink=lambda: msgs)     # (_draw_uplink alone: no frame drawn)
        v._used = set()
        v._draw_uplink()
        assert v._dyn[sv.DYN + "sym_link_frame_friendly.png"][0] == 2
        assert v._lab[sv.DYN + "uplink_labels"]._last == ["LNK 01", "LNK 02"]
        v.view_keys = {"truth": False, "radar": True, "tactical": False}     # (RADAR DATA alone: no symbol)
        v._used = set()
        v._draw_uplink()
        assert v._lab[sv.DYN + "uplink_labels"]._last == []
    finally:
        v.radar = radar
    v.plotter.close()
    app.processEvents()


def test_tac_disp_link_objects_are_selectable_and_show_their_message_in_info():
    """UL-INFO (user, 16 December 2026): a friendly object received through the data link is pickable in TAC DISP,
    selected it gets a square and its Info lists its last message (link number, instant, age, frame, position and
    velocity with sigmas, identity, range, azimuth / elevation, relative speed); once dropped: no longer held."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    v = sv.SimView()
    sc = _orbit_sc(20.0, step=0.1)
    tr = prop.propagate(sc)
    v.plotter.ren_win.SetSize(900, 700)
    v.show_run(sc, tr, geo.geometry(sc, tr), "test")
    v.set_time(5.0)
    t = float(min(v.t, v.t_known()))
    r_s, v_s = geo.states_at(v.truth, t)
    m = v.truth.attitude("ship", t)
    msgs = {1: {"t_s": t - 1.0, "sender": 1, "kind": "state", "frame": "inertial",
                "r_km": list(r_s[0] - v_s[0] + m @ np.array([0.0, 0.0, 10.0])), "v_kms": list(v_s[0]),   # (1 s old)
                "sigma_r_km": 0.05, "sigma_v_kms": 0.001, "identity": "friendly"}}
    v.set_view_keys({"truth": False, "radar": False, "tactical": True})
    radar = v.radar
    try:
        v.radar = types.SimpleNamespace(active=True, uplink=lambda: msgs)
        v._used = set()
        v._draw_uplink()
        assert f"{sv.LINK_SEL}1" in v._pick_points()
        v.selected = f"{sv.LINK_SEL}1"                  # (select() would draw a whole frame: no radar here)
        v._draw_selection()
        assert v._sel_pt is not None and len(v._sel_pt) == 1
        v._show_info()
        txt = v.info.toPlainText()
        for label in ("LNK 01", "1.0 s ago", "inertial", "friendly (sent)", "sigma 0.050 km", "range\t10.0 km",
                      "azimuth / elevation", "relative speed"):
            assert label in txt, label
        msgs[1] = {"t_s": t, "sender": 1, "kind": "drop"}
        v._show_info()
        assert "no longer held" in v.info.toPlainText()
    finally:
        v.radar = radar
    v.plotter.close()
    app.processEvents()


def test_datalink_up_and_dwn_buttons_follow_the_radar_and_send_their_states():
    """DATALINK UP / DWN (user, 16 December 2026): two keys in the playback bar, on at start, greyed until the radar
    runs; a click sends both states to the radar; nothing is sent while it does not run."""
    import types
    app = _qt()
    from ui.common import sim_view as sv
    v = sv.SimView()
    sent = []
    v.radar = types.SimpleNamespace(active=True, set_datalink=lambda up, dn: sent.append((up, dn)))
    assert set(v.dl_buttons) == {"up", "down"} and all(b.isChecked() and not b.isEnabled() for b in v.dl_buttons.values())
    v.dl_buttons["up"].click()
    assert sent == []                                                   # (the radar does not run: nothing sent)
    v.dl_buttons["up"].setChecked(True)
    v._radar_on = True
    v.dl_buttons["down"].setEnabled(True)
    v.dl_buttons["down"].click()
    assert sent == [(True, False)]
    v._radar_hidden()
    assert not any(b.isEnabled() for b in v.dl_buttons.values())
    v.plotter.close()
    app.processEvents()
