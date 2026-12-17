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
                        _tactical=lambda: False, _radar_shows_tracks=lambda: False,
                        _pick=lambda x, y: picked[0], _target_menu=fake,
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


def test_launch_dialog_track_targets_grouped():
    """RV-5: the dialog's targets grouped by source — the live radar tracks first (a track target the reference
    {"source": "track", "id": the number}), then the truth bodies (a plain name), a separator between; the truth
    group only with the TRUTH view's key (truth_on); a right-clicked track preselected; Apply emits the live
    launch with the reference; no target (the separator, an empty list): refused."""
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.launch_dialog import LaunchDialog
    from ui.common.sim_view import track_name
    sc = _sc()
    tracks = [(track_name(0), 0), (track_name(1), 1)]
    dlg = LaunchDialog(sc, 42.0, 600.0, tracks=tracks, track=1)
    texts = [dlg.target.itemText(i) for i in range(dlg.target.count())]
    assert texts == [track_name(0), track_name(1), "", "E", "D", "G#0", "G#1", "E/RV#0", "E/RV#1"]
    assert dlg.target.currentData() == {"source": "track", "id": 1}
    got = []
    dlg.applied.connect(lambda k, tr, it: got.append((k, tr, it)))
    dlg._apply()
    assert got == [("launch", 42.0, {"n": 1, "target": {"source": "track", "id": 1}, "block": "auto"})]
    for i in range(dlg.target.count()):                  # the truth entries: a plain name as before
        if dlg.target.itemText(i) == "G#1":
            dlg.target.setCurrentIndex(i)
    assert dlg.target.currentData() == "G#1"
    dlg2 = LaunchDialog(sc, 42.0, 600.0, tracks=tracks, truth_on=False)
    assert [dlg2.target.itemText(i) for i in range(dlg2.target.count())] == [track_name(0), track_name(1)]
    dlg3 = LaunchDialog(sc, 42.0, 600.0, tracks=tracks)
    dlg3.target.setCurrentIndex(2)                       # (the separator)
    dlg3._apply()
    assert not got[1:] and "no target" in dlg3.status.text()
    dlg4 = LaunchDialog(None, 42.0, 600.0, tracks=[], truth_on=False)
    assert dlg4.target.count() == 0 and "No target" in dlg4.status.text()


def test_launch_track_entry_in_tracks_right_click(monkeypatch):
    """RV-5 (KVL-2): a track's right-click menu (TAC DISP, RADAR DATA) offers "Launch RV at T0xx", enabled only
    while launches are offered and a round is left; the entry chosen emits the track's number (the launch window
    opens on it)."""
    pytest.importorskip("PyQt5")
    from types import SimpleNamespace
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from ui.common import sim_view as svw
    from ui.common import launch_dialog as ld

    class Act:
        def __init__(self, text):
            self.text, self.enabled = text, True

        def setCheckable(self, _c):
            pass

        def setChecked(self, _c):
            pass

        def setEnabled(self, on):
            self.enabled = on

    class Menu:
        made = []

        def __init__(self, *_a):
            self.acts = []
            Menu.made.append(self)

        def addSection(self, text):
            pass

        def addSeparator(self):
            pass

        def addAction(self, text):
            self.acts.append(Act(text))
            return self.acts[-1]

        def addMenu(self, _title):
            return Menu()

        def exec_(self, _pos):
            return self.acts[0]                      # (the launch entry chosen)

    monkeypatch.setattr(svw, "QMenu", Menu)
    got = []
    v = SimpleNamespace(sc=_sc(), launch_offered=True, _track_rows={"<track>0": {}},
                        launch_track_requested=SimpleNamespace(emit=got.append))

    def main(start):                                     # (the latest launch menu: submenus follow in Menu.made)
        return next(m for m in reversed(Menu.made[start:])
                    if m.acts and m.acts[0].text.startswith("Launch RV at"))

    n = len(Menu.made)
    svw.SimView._classify_menu(v, 0)
    assert got == [[0]]
    fire = main(n).acts[0]
    assert fire.text.startswith("Launch RV at") and fire.enabled
    v.launch_offered = False
    svw.SimView._classify_menu(v, 0)
    assert not main(n).acts[0].enabled
    v.launch_offered = True
    monkeypatch.setattr(ld, "rounds_left", lambda sc: 0)
    svw.SimView._classify_menu(v, 0)
    assert not main(n).acts[0].enabled


def test_open_launch_tracks_functional():
    """RV-5: the panel's open_launch_tracks opens the dialog on the live tracks (the clicked one preselected), its
    Apply the panel's add_requested with the track reference; one at a time with the other launch window."""
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.live_events_panel import LiveEventsPanel
    from ui.common.sim_view import track_name
    p = LiveEventsPanel(lambda: 30.0, lambda: 600.0, sc=_sc, selected=lambda: None,
                        tracks=lambda: [0, 1], truth_on=lambda: False)
    p.set_enabled(True)
    got = []
    p.add_requested.connect(lambda k, tr, it: got.append((k, tr, it)))
    p.open_launch_tracks([1])
    dlg = p.launch_dialog
    assert dlg is not None
    assert [dlg.target.itemText(i) for i in range(dlg.target.count())] == [track_name(0), track_name(1)]
    assert dlg.target.currentData() == {"source": "track", "id": 1}
    p.open_launch_tracks([1])                            # (one at a time: the open one brought forward)
    assert p.launch_dialog is dlg
    dlg._apply()
    assert got == [("launch", 30.0, {"n": 1, "target": {"source": "track", "id": 1}, "block": "auto"})]
    assert p.launch_dialog is None                       # (Apply closed it)
    p.open_launch_tracks([0])                            # (a new window, the clicked track preselected)
    assert p.launch_dialog is not dlg
    assert p.launch_dialog.target.currentData() == {"source": "track", "id": 0}
