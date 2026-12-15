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
    assert rounds_left(sc) == 5 and rounds_left({"ship": {}}) is None
    t = [42.0]
    dlg = LaunchDialog(sc, lambda: t[0], 600.0, target="G#1")
    got = []
    dlg.applied.connect(lambda k, tr, it: got.append((k, tr, it)))
    assert dlg.target.currentData() == "G#1" and dlg.n.maximum() == 5
    dlg.n.setValue(2)
    dlg.block.setCurrentText("-Y")
    t[0] = 50.0                                          # ("now" read at Apply)
    dlg._apply()
    assert got == [("launch", 50.0, {"n": 2, "target": "G#1", "block": "-Y"})]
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
    assert LaunchDialog(sc, 0.0, 600.0).n.maximum() == 128
