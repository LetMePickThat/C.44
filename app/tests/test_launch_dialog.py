"""The ownship's launch dialog (DW-4 L2, user 16 December 2026; ui/common/launch_dialog.py)."""
import pytest


def _sc():
    rel = {"type": "relative", "range_km": 100.0, "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 0.0}
    return {"meta": {"duration_s": 600.0},
            "ship": {"cells": {"packs": {"A1-D2": {"type": "RV", "booster": True}}},
                     "launches": [{"t_s": 10.0, "n": 3, "target": "E"}]},
            "objects": [{"id": "E", "class": "SHIP", "state": rel, "launches": [{"t_s": 20.0, "n": 2, "target": "ship"}]},
                        {"id": "D", "class": "DEBRIS", "state": rel}],
            "groups": [{"id": "G", "n": 2, "around": "E"}]}


def test_launch_dialog_values_targets_and_rounds():
    """Targets: objects, group members, the other ships' RVs (never the ownship's); default the selected body; the
    rounds left after every launch of the run; Apply emits the live event's (kind, t asked, item), refused beyond the
    rounds left; no cells block: no limit."""
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.launch_dialog import LaunchDialog, launch_targets, rounds_left
    sc = _sc()
    assert launch_targets(sc) == ["E", "D", "G#0", "G#1", "E/RV#0", "E/RV#1"]
    assert rounds_left(sc) == 8 * 2 - 3 and rounds_left({"ship": {}}) is None    # (two K+ per cell: user 16 Dec 2026)
    t = [42.0]
    dlg = LaunchDialog(sc, lambda: t[0], 600.0, target="G#1")
    got = []
    dlg.applied.connect(lambda k, tr, it: got.append((k, tr, it)))
    assert dlg.target.currentData() == "G#1" and dlg.n.maximum() == 13
    dlg.n.setValue(2)
    assert not hasattr(dlg, "block")                   # (no block asked: user, 16 December 2026)
    t[0] = 50.0                                          # ("now" read at Apply)
    dlg._apply()
    assert got == [("launch", 50.0, {"n": 2, "target": "G#1", "block": "auto"})]
    dlg2 = LaunchDialog(sc, 42.0, 600.0, target="ship")  # (not a target: the first one)
    assert dlg2.target.currentData() == "E"
    dlg2.left = 1
    dlg2.n.setValue(2)
    dlg2.now.setChecked(False)
    dlg2.t.setValue(120.0)
    dlg2.applied.connect(lambda k, tr, it: got.append((k, tr, it)))
    dlg2._apply()
    assert len(got) == 1 and "1 round(s) left" in dlg2.status.text()
    dlg2.left = None
    dlg2._apply()
    assert got[-1] == ("launch", 120.0, {"n": 2, "target": "E", "block": "auto"})
    sc.pop("groups")
    sc["ship"].pop("cells")
    assert LaunchDialog(sc, 0.0, 600.0).n.maximum() == 1024         # (256 cells of four K: user 16 Dec 2026)


def test_launch_key_in_ownship_manoeuvres():
    """DW-4 L1 (user, 16 December 2026: the key in the left column): OWNSHIP MANOEUVRES' "Launch..." enabled with the
    live truth, opens the dialog on the view's selection, its Apply sent as the panel's add_requested."""
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.live_events_panel import LiveEventsPanel
    p = LiveEventsPanel(lambda: 30.0, lambda: 600.0, sc=_sc, selected=lambda: "D")
    assert not p.bt_launch.isEnabled()
    p.set_enabled(True)
    assert p.bt_launch.isEnabled()
    got = []
    p.add_requested.connect(lambda k, tr, it: got.append((k, tr, it)))
    p.bt_launch.click()
    dlg = p.launch_dialog
    assert dlg is not None and dlg.target.currentData() == "D"
    p.open_launch("E")                                   # (one at a time: the open one takes the target)
    assert p.launch_dialog is dlg and dlg.target.currentData() == "E"
    dlg._apply()
    assert got == [("launch", 30.0, {"n": 1, "target": "E", "block": "auto"})]
    p.set_enabled(False)
    assert not p.bt_launch.isEnabled()


def test_launch_entry_in_a_truth_objects_right_click(monkeypatch):
    """DW-4 L1 (user, 16 December 2026): a truth object's right click offers "Launch RV at <object>" when the Player
    offers launches and the object is a launch target (never the ownship); "Define as target" only with another body
    selected, as before; the entry chosen emits launch_requested(object)."""
    pytest.importorskip("PyQt5")
    from types import SimpleNamespace
    import numpy as np
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ui.common import sim_view as svw
    menus = []

    def fake(key, target=True, launch=False):
        menus.append((key, target, launch))
    v = SimpleNamespace(truth=object(), read_only=False, launch_offered=True, selected=None, sc=_sc(),
                        _tactical=lambda: False, _pick=lambda x, y: picked[0], _target_menu=fake,
                        _rows_of=lambda k: None if k is None else np.array([0 if k == "OWNSHIP" else 1]))
    v.launch_targets = lambda: svw.SimView.launch_targets(v)
    picked = ["D"]
    svw.SimView._on_right_click(v, 0.0, 0.0)
    picked[0] = "OWNSHIP"
    svw.SimView._on_right_click(v, 0.0, 0.0)           # (the ownship: not a target, nothing selected: no menu)
    v.selected, picked[0] = "OWNSHIP", "E"
    svw.SimView._on_right_click(v, 0.0, 0.0)
    v.launch_offered = False
    svw.SimView._on_right_click(v, 0.0, 0.0)
    v.selected = None
    svw.SimView._on_right_click(v, 0.0, 0.0)           # (no launch offered, nothing selected: no menu)
    app.processEvents()
    assert menus == [("D", False, True), ("E", True, True), ("E", True, False)]

    class Menu:                                          # (QMenu without its exec_ loop: the launch entry chosen)
        def __init__(self, _parent):
            self.acts = []

        def addAction(self, text):
            self.acts.append(text)
            return text

        def exec_(self, _pos):
            return next(a for a in self.acts if a.startswith("Launch RV at"))
    monkeypatch.setattr(svw, "QMenu", Menu)
    got = []
    w = SimpleNamespace(launch_requested=SimpleNamespace(emit=got.append), define_target=lambda k: got.append(None))
    svw.SimView._target_menu(w, "G#1", False, True)
    assert got == ["G#1"]
