"""The launch cells' inventory (Documentation/game_ui/Cells_panel.md; user, 13 December 2026; truth/cells.py)."""
import pytest

from truth import cells

GOOD = {"packs": {"A1-D2": {"type": "KKV", "booster": True},
                  "I1-L2": {"type": "KKV", "booster": True},
                  "I3-L4": {"type": "KKV"}},
        "cells": {"B1": {"state": "fault"}, "J3": {"count": 2}, "K3": {"state": "in_use"},
                  "L3": {"state": "empty"}, "M1": {"type": "KKV", "booster": True, "state": "assigned"}}}


def _errors(block):
    err = []
    cells.check(block, "ship.cells", err)
    return err


def test_cell_ids_and_their_positions():
    """128 cells A-P x 1-8, 16 packs of 4 x 2 named by their first and last cell, magazine 1 = A-H."""
    assert len(cells.CELL_IDS) == len(set(cells.CELL_IDS)) == 128
    assert cells.CELL_IDS[0] == "A1" and cells.CELL_IDS[-1] == "P8"
    assert len(cells.PACK_IDS) == 16
    assert all(sum(cells.pack_of(c) == p for c in cells.CELL_IDS) == 8 for p in cells.PACK_IDS)
    assert cells.pack_of("B5") == "A5-D6" and cells.pack_of("K4") == "I3-L4" and cells.pack_of("P8") == "M7-P8"
    assert cells.magazine_of("H8") == 1 and cells.magazine_of("I1") == 2


def test_good_block():
    assert _errors(GOOD) == []
    inv = cells.build(GOOD)
    assert (inv["A2"].type, inv["A2"].booster, inv["A2"].count, inv["A2"].state, inv["A2"].places) == \
        ("KKV", True, 1, "loaded", 1)
    assert inv["P8"].type is None and inv["P8"].state == "empty"
    assert _errors({}) == []


@pytest.mark.parametrize("block, word", [
    ({"cells": {"Q1": {"type": "KKV"}}}, "not a cell"),
    ({"cells": {"A9": {"type": "KKV"}}}, "not a cell"),
    ({"packs": {"B1-E2": {"type": "KKV"}}}, "not a pack"),
    ({"cells": {"A1": {"type": "KKV", "count": 4}}}, "count"),
    ({"cells": {"A1": {"type": "KKV", "count": 0}}}, "count"),
    ({"cells": {"A1": {"type": "KKV", "booster": True, "count": 2}}}, "booster"),
    ({"cells": {"A1": {"type": "INT"}}}, "type"),
    ({"cells": {"A1": {"type": "KKV", "state": "gone"}}}, "state"),
    ({"cells": {"A1": {"state": "fault"}}}, "type"),
    ({"cells": {"A1": {"type": "interceptor"}}}, "type"),
    ({"packs": {"A1-D2": {"type": "KKV", "state": "fault"}}}, "not known"),
    ({"default": {"type": "KKV"}}, "not known"),
])
def test_bad_block(block, word):
    err = _errors(block)
    assert err and word in " ".join(err)


def test_a_cell_overrides_its_packs_loading():
    """A cell of a boosted pack loaded with three stacked KKVs (user, 13 December 2026: K+ or 3 x K per cell)."""
    block = {"packs": {"I1-L2": {"type": "KKV", "booster": True}}, "cells": {"I1": {"booster": False, "count": 3}}}
    assert _errors(block) == []
    assert cells.build(block)["I1"].stacked and cells.build(block)["J1"].booster


def test_kkv_counting_and_summary_in_rounds():
    """Stacked cells hold up to 3 rounds, booster cells 1; left = loaded and assigned; start = the scenario's counts."""
    inv = cells.build(GOOD)
    assert inv["I3"].stacked and inv["I3"].count == inv["I3"].places == 3
    assert inv["J3"].count == 2 and inv["J3"].places == 3
    assert not inv["I1"].stacked and inv["I1"].places == 1
    # K+: A1-D2 8 cells + I1-L2 8 + M1 = 17 at start, B1 (fault) not left = 16; K: 8 cells, 7 x 3 + 2 (J3) = 23 at
    # start, K3 (in use) and L3 (empty) not left = 17
    assert cells.summary(inv) == ["K+ 16 / 17", "K 17 / 23 (8 cells x3)"]


def test_positions_in_the_drawn_layout():
    """Every cell inside the panel, no overlap; packs apart more than cells, the magazines apart more than packs."""
    pytest.importorskip("PyQt5")
    from ui.common.cells_panel import layout
    width = 560                                   # (cells 20 px at least since 13 December 2026: the grid ~460 px)
    s, pos, grid_h, labels = layout(width, 12)
    assert len(set(pos.values())) == 128 and grid_h == pos["A8"][1] + s
    assert all(4 <= x and x + s <= width - 4 for x, _y in pos.values())
    gap = pos["B1"][0] - pos["A1"][0] - s
    pack = pos["E1"][0] - pos["D1"][0] - s
    assert 0 < gap < pack < pos["I1"][0] - pos["H1"][0] - s
    assert pos["A3"][1] - pos["A2"][1] - s > pos["A2"][1] - pos["A1"][1] - s > 0
    assert labels[0] < pos["A1"][0] and pos["H1"][0] < labels[1] < pos["I1"][0]
