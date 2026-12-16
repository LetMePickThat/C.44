"""The launch cells' inventory (Documentation/game_ui/Cells_panel.md; user, 13 December 2026; truth/cells.py)."""
import pytest

from truth import cells

GOOD = {"packs": {"A1-D2": {"type": "RV", "booster": True},
                  "I1-L2": {"type": "RV", "booster": True},
                  "I3-L4": {"type": "RV"}},
        "cells": {"B1": {"state": "fault"}, "J3": {"count": 2}, "K3": {"state": "in_use"},
                  "L3": {"state": "empty"}, "M1": {"type": "RV", "booster": True, "state": "assigned"}}}


def _errors(block):
    err = []
    cells.check(block, "ship.cells", err)
    return err


def test_cell_ids_and_their_positions():
    """256 cells A-P x 1-16 (user, 16 December 2026), 32 packs of 4 x 2 named by their first and last cell, magazine
    1 = A-H."""
    assert len(cells.CELL_IDS) == len(set(cells.CELL_IDS)) == 256
    assert cells.CELL_IDS[0] == "A1" and cells.CELL_IDS[-1] == "P16"
    assert len(cells.PACK_IDS) == 32
    assert all(sum(cells.pack_of(c) == p for c in cells.CELL_IDS) == 8 for p in cells.PACK_IDS)
    assert cells.pack_of("B5") == "A5-D6" and cells.pack_of("K4") == "I3-L4" and cells.pack_of("P8") == "M7-P8"
    assert cells.pack_of("K12") == "I11-L12" and cells.pack_of("P16") == "M15-P16"
    assert cells.magazine_of("H16") == 1 and cells.magazine_of("I1") == 2


def test_good_block():
    assert _errors(GOOD) == []
    inv = cells.build(GOOD)
    assert (inv["A2"].type, inv["A2"].booster, inv["A2"].count, inv["A2"].state, inv["A2"].places) == \
        ("RV", True, 2, "loaded", 2)
    assert inv["P16"].type is None and inv["P16"].state == "empty"
    assert _errors({}) == []


@pytest.mark.parametrize("block, word", [
    ({"cells": {"Q1": {"type": "RV"}}}, "not a cell"),
    ({"cells": {"A17": {"type": "RV"}}}, "not a cell"),
    ({"packs": {"B1-E2": {"type": "RV"}}}, "not a pack"),
    ({"cells": {"A1": {"type": "RV", "count": 5}}}, "count"),
    ({"cells": {"A1": {"type": "RV", "count": 0}}}, "count"),
    ({"cells": {"A1": {"type": "RV", "booster": True, "count": 3}}}, "booster"),
    ({"cells": {"A1": {"type": "INT"}}}, "type"),
    ({"cells": {"A1": {"type": "RV", "state": "gone"}}}, "state"),
    ({"cells": {"A1": {"state": "fault"}}}, "type"),
    ({"cells": {"A1": {"type": "interceptor"}}}, "type"),
    ({"packs": {"A1-D2": {"type": "RV", "state": "fault"}}}, "not known"),
    ({"default": {"type": "RV"}}, "not known"),
])
def test_bad_block(block, word):
    err = _errors(block)
    assert err and word in " ".join(err)


def test_a_cell_overrides_its_packs_loading():
    """A cell of a boosted pack loaded with three stacked RVs (user, 13 December 2026: K+ or 3 x K per cell)."""
    block = {"packs": {"I1-L2": {"type": "RV", "booster": True}}, "cells": {"I1": {"booster": False, "count": 3}}}
    assert _errors(block) == []
    assert cells.build(block)["I1"].stacked and cells.build(block)["J1"].booster


def test_rv_counting_and_summary_in_rounds():
    """Stacked cells hold up to 4 rounds, booster cells 2 (user, 16 December 2026); left = loaded and assigned; start =
    the scenario's counts."""
    inv = cells.build(GOOD)
    assert inv["I3"].stacked and inv["I3"].count == inv["I3"].places == 4
    assert inv["J3"].count == 2 and inv["J3"].places == 4
    assert not inv["I1"].stacked and inv["I1"].count == inv["I1"].places == 2
    # K+: (A1-D2 8 cells + I1-L2 8 + M1) x 2 = 34 at start, B1 (fault) not left = 32; K: 8 cells, 7 x 4 + 2 (J3) = 30
    # at start, K3 (in use) and L3 (empty) not left = 22
    assert cells.summary(inv) == ["K+ 32 / 34 (17 cells x2)", "K 22 / 30 (8 cells x4)"]


def test_default_loadout():
    """User, 16 December 2026: rows 1-8 K+ (two per cell), rows 9-16 K (four per cell), every cell full."""
    block = cells.default_block()
    assert _errors(block) == [] and len(block["packs"]) == 32
    inv = cells.build(block)
    assert inv["P8"].booster and inv["P8"].count == 2 and inv["A9"].stacked and inv["A9"].count == 4
    assert cells.summary(inv) == ["K+ 256 / 256 (128 cells x2)", "K 512 / 512 (128 cells x4)"]


def test_positions_in_the_drawn_layout():
    """Every cell inside the panel, no overlap; packs apart more than cells, the magazines apart more than packs."""
    pytest.importorskip("PyQt5")
    from ui.common.cells_panel import layout
    width = 560                                   # (cells 20 px at least since 13 December 2026: the grid ~460 px)
    s, pos, grid_h, labels = layout(width, 12)
    assert len(set(pos.values())) == 256 and grid_h == pos["A16"][1] + s
    assert all(4 <= x and x + s <= width - 4 for x, _y in pos.values())
    gap = pos["B1"][0] - pos["A1"][0] - s
    pack = pos["E1"][0] - pos["D1"][0] - s
    assert 0 < gap < pack < pos["I1"][0] - pos["H1"][0] - s
    assert pos["A3"][1] - pos["A2"][1] - s > pos["A2"][1] - pos["A1"][1] - s > 0
    assert labels[0] < pos["A1"][0] and pos["H1"][0] < labels[1] < pos["I1"][0]


def test_launches_consume_the_cells_in_order():
    """DW-4 L4 (user, 16 December 2026): each launch takes its rounds from the first loaded cells (A1, B1, ... P1,
    A2, ...), a cell emptied by its last round; the cells at an instant follow the launches up to it (a seek back
    gives them back); a live launch asking more rounds than are left is refused; no cells block: no limit (L5)."""
    from truth import live_events as le
    block = {"packs": {"A1-D2": {"type": "RV", "booster": True}, "E1-H2": {"type": "RV"}},
             "cells": {"B1": {"state": "fault"}}}
    sc = {"meta": {"duration_s": 600.0}, "ship": {"cells": block, "launches": [
        {"t_s": 10.0, "n": 2, "target": "X"}, {"t_s": 50.0, "n": 3, "target": "X"}]}, "objects": []}
    c0 = cells.state_at(sc, 5.0)
    assert cells.rounds_left(c0) == 7 * 2 + 8 * 4           # (A1-D2 8 boosted x2, B1 faulty; E1-H2 8 stacked x4)
    c1 = cells.state_at(sc, 20.0)
    assert c1["A1"].state == "empty" and c1["B1"].state == "fault" and c1["C1"].count == 2
    c2 = cells.state_at(sc)
    assert cells.rounds_left(c2) == 46 - 5 and c2["C1"].state == "empty" and c2["D1"].count == 1   # (row 1 first)
    assert c2["E1"].count == 4 and c2["A2"].state == "loaded"
    taken = cells.consume(cells.state_at(sc), 100)
    assert len(taken) == 41 and taken.count("F1") == 4
    ev = le.event(1, "launch", 100.0, 100.0, {"n": 42, "target": "X"})
    full = dict(sc, objects=[{"id": "X", "class": "SHIP", "state": {"type": "relative", "range_km": 100.0,
                                                                   "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 0.0}}])
    assert any("VLS: 41 round(s) left" in e for e in le._check_spawn(full, ev))
    assert cells.state_at({"ship": {"launches": sc["ship"]["launches"]}}) is None      # (L5: no inventory)


def test_panel_follows_the_cells_at_the_instant():
    """DW-4 L8 (user, 16 December 2026): the panel shows the cells at the instant played (state_at), repainted only
    when they changed; back before a launch, its rounds are back."""
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.cells_panel import CellsPanel
    sc = {"ship": {"cells": {"packs": {"A1-D2": {"type": "RV", "booster": True}}},
                   "launches": [{"t_s": 10.0, "n": 3, "target": "X"}]}}
    p = CellsPanel()
    p.set_scenario(sc)
    p.set_cells(cells.state_at(sc, 20.0))
    assert p.cells["A1"].state == "empty" and p.cells["B1"].count == 1 and p.cells["C1"].count == 2
    p.set_cells(cells.state_at(sc, 5.0))
    assert p.cells["A1"].state == "loaded" and cells.rounds_left(p.cells) == 16


def test_launch_preparation_holds_its_places():
    """User, 16 December 2026 (P1-P8): a launch leaves sim.rv_launch.prep_delay_s after its authorisation (a live one:
    t_auth_s; a scripted one: t_s less the delay); meanwhile its places are in preparation (Cell.preparing, shown
    amber), no longer left, given back by a seek before it; at its departure they are taken."""
    from truth import live_events as le, rv_launch as kl
    d = kl.RV.prep_delay_s
    assert d == 1.0
    t_auth, t_dep = le.launch_times(12.2, 0.1)
    assert t_auth == 12.2 and abs(t_dep - 13.2) < 1e-9
    sc = {"ship": {"cells": {"packs": {"A1-D2": {"type": "RV", "booster": True}}},
                   "launches": [{"t_s": 10.0, "n": 3, "target": "X"},
                                {"t_s": 30.0, "n": 1, "target": "X", "t_auth_s": 25.0}]}}
    assert cells.state_at(sc, 10.0 - d - 0.1)["A1"].preparing == 0
    c = cells.state_at(sc, 10.0 - d / 2)
    assert (c["A1"].count, c["A1"].preparing, c["B1"].count, c["B1"].preparing) == (2, 2, 2, 1)
    assert cells.rounds_left(c) == 16 - 3 and cells.summary(c)[0].startswith("K+ 13 / 16")
    c = cells.state_at(sc, 10.0)
    assert c["A1"].state == "empty" and c["B1"].count == 1 and c["B1"].preparing == 0
    c = cells.state_at(sc, 26.0)                            # (live: from its authorisation)
    assert c["B1"].preparing == 1 and cells.rounds_left(c) == 12
    assert cells.rounds_left(cells.state_at(sc)) == 12
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.cells_panel import CellsPanel
    p = CellsPanel()
    p.set_scenario(sc)
    p.set_cells(cells.state_at(sc, 9.5))
    assert p.cells["A1"].preparing == 2 and "in preparation\t2" in p.info_text("A1")
    p.grab()                                                # (drawn with places in preparation)


def test_cells_panel_shrinks_to_a_short_column():
    """User, 16 December 2026 (in a window the Player ran past the screen, its playback bar under the task bar): the
    panel's height is between the one at the cells' least side (its minimum) and the one the width allows (its most,
    its size hint); given less than its most, the cells shrink to the largest side that fits, never below the least."""
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from ui.common.cells_panel import CellsPanel
    p = CellsPanel()
    p.resize(p.decided_width(), 2000)
    p._fit()                                                # (the width's most height known, then given)
    p.resize(p.decided_width(), 2000)
    p._fit()
    lo, hi = p.minimumHeight(), p.maximumHeight()
    assert lo < hi and p.sizeHint().height() == hi
    full = p._geo[0]
    p.resize(p.decided_width(), (lo + hi) // 2)
    p._fit()
    assert p._least_side() <= p._geo[0] < full
    p.resize(p.decided_width(), hi)
    p._fit()
    assert p._geo[0] == full
    p.grab()
