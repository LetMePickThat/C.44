#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cells -- the ship's launch cells: ids, positions and the static inventory of the scenario's optional "ship.cells"
block (Documentation/game_ui/Cells_panel.md; user, 13 December 2026). No launcher or weapon model: nothing here changes a cell
during the play, and neither the radar nor the simulation reads it.

  cells    16 columns A-P x 8 rows = 128; a cell's id is its column letter then its row ("B5");
  packs    4 columns x 2 rows, 16 of them, named by their first and last cell ("A1-D2");
  magazines  1: columns A-H, 2: columns I-P.
  loads    (user, 13 December 2026) a cell holds KKVs only: one boosted KKV ("K+") or three stacked KKVs without
           booster ("K"); type "KKV" is the only type.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

COLUMNS = "ABCDEFGHIJKLMNOP"
ROWS = 8
PACK_COLS, PACK_ROWS = 4, 2
STATES = ("loaded", "empty", "in_use", "fault", "assigned")
LEFT_STATES = ("loaded", "assigned")       # the states whose rounds are counted as left
KKV = "KKV"
STACK = 3                                  # KKVs stacked in one cell without booster
PACK_KEYS = ("type", "booster", "count")
CELL_KEYS = PACK_KEYS + ("state",)

CELL_IDS = tuple(f"{c}{r}" for r in range(1, ROWS + 1) for c in COLUMNS)


def pack_of(cell: str) -> str:
    """The pack of a cell: its first and last cell."""
    col, row = COLUMNS.index(cell[0]), int(cell[1:]) - 1
    c0, r0 = col - col % PACK_COLS, row - row % PACK_ROWS
    return f"{COLUMNS[c0]}{r0 + 1}-{COLUMNS[c0 + PACK_COLS - 1]}{r0 + PACK_ROWS}"


PACK_IDS = tuple(dict.fromkeys(pack_of(c) for c in CELL_IDS))


def magazine_of(cell: str) -> int:
    """1 (columns A-H) or 2 (columns I-P)."""
    return 1 + COLUMNS.index(cell[0]) // (2 * PACK_COLS)


@dataclass
class Cell:
    """A cell: its load (type None: never loaded), its rounds now and at the scenario's start, its state."""
    type: Optional[str] = None
    booster: bool = False
    count: int = 0
    state: str = "empty"
    start: int = 0

    @property
    def stacked(self) -> bool:
        return self.type == KKV and not self.booster

    @property
    def present(self) -> int:
        """The rounds in the cell: none when it is empty."""
        return 0 if self.state == "empty" else self.count

    @property
    def places(self) -> int:
        return STACK if self.stacked else 1 if self.type else 0


def _merged(pack: dict, cell: dict) -> dict:
    """A cell's keys over its pack's; a cell naming another type takes nothing from the pack."""
    if "type" in cell and cell["type"] != pack.get("type"):
        return dict(cell)
    return {**pack, **cell}


def _check_entry(e, keys: Tuple[str, ...], tag: str, err: List[str]) -> bool:
    """The values of one pack or cell entry; False: unusable."""
    if not isinstance(e, dict):
        err.append(f"{tag}: a dict is needed")
        return False
    n = len(err)
    bad = sorted(set(e) - set(keys))
    if bad:
        err.append(f"{tag}: keys not known: {', '.join(bad)}")
    if "type" in e and e["type"] != KKV:
        err.append(f"{tag}: type must be {KKV} (the only load: user, 13 December 2026)")
    if "booster" in e and not isinstance(e["booster"], bool):
        err.append(f"{tag}: booster must be true or false")
    c = e.get("count", 1)
    if not isinstance(c, int) or isinstance(c, bool) or not 1 <= c <= STACK:
        err.append(f"{tag}: count must be an integer 1 to {STACK}")
    if "state" in e and e["state"] not in STATES:
        err.append(f"{tag}: state must be one of {', '.join(STATES)}")
    return len(err) == n


def _check_load(m: dict, tag: str, err: List[str]) -> None:
    """A cell's load once merged."""
    kind = m.get("type")
    if kind is None:
        if "booster" in m or "count" in m or m.get("state", "empty") != "empty":
            err.append(f"{tag}: a type is needed (no booster, count or state other than empty without one)")
        return
    if "booster" in m and kind != KKV:
        err.append(f"{tag}: booster is for {KKV} only")
    if m.get("count", 1) != 1:
        if kind != KKV:
            err.append(f"{tag}: count must be 1 for a type other than {KKV}")
        elif m.get("booster"):
            err.append(f"{tag}: count must be 1 when a booster is fitted")


def check(block, tag: str, err: List[str]) -> None:
    """Every problem of a "cells" block, appended to err."""
    if not isinstance(block, dict):
        err.append(f"{tag}: a dict is needed (packs, cells)")
        return
    bad = sorted(set(block) - {"packs", "cells"})
    if bad:
        err.append(f"{tag}: keys not known: {', '.join(bad)}")
    n = len(err)
    sections = {}
    for name, ids, keys in (("packs", PACK_IDS, PACK_KEYS), ("cells", CELL_IDS, CELL_KEYS)):
        sec = block.get(name, {})
        if not isinstance(sec, dict):
            err.append(f"{tag}.{name}: a dict is needed")
            continue
        sections[name] = sec
        for key, e in sec.items():
            if key not in ids:
                what = "pack ('A1-D2' to 'M7-P8')" if name == "packs" else "cell (A-P, 1-8)"
                err.append(f"{tag}.{name}: '{key}' is not a {what}")
            else:
                _check_entry(e, keys, f"{tag}.{name}.{key}", err)
    if len(err) != n:
        return
    for key, e in sections["packs"].items():
        _check_load(e, f"{tag}.packs.{key}", err)
    for key, e in sections["cells"].items():
        _check_load(_merged(sections["packs"].get(pack_of(key), {}), e), f"{tag}.cells.{key}", err)


def build(block: dict) -> Dict[str, Cell]:
    """The 128 cells of a checked block."""
    packs, cells = block.get("packs", {}), block.get("cells", {})
    out = {}
    for cid in CELL_IDS:
        m = _merged(packs.get(pack_of(cid), {}), cells.get(cid, {}))
        kind = m.get("type")
        if kind is None:
            out[cid] = Cell()
            continue
        booster = bool(m.get("booster", False))
        count = m.get("count", STACK if kind == KKV and not booster else 1)
        out[cid] = Cell(kind, booster, count, m.get("state", "loaded"), count)
    return out


def summary(cells: Dict[str, Cell]) -> List[str]:
    """One line per load (user, 13 December 2026): "K+" the boosted KKVs, "K" the stacked ones: rounds left / rounds
    at the start, and for K its cells."""
    lines = []
    for code, mine in (("K+", [c for c in cells.values() if c.type == KKV and c.booster]),
                       ("K", [c for c in cells.values() if c.stacked])):
        if not mine:
            continue
        left = sum(c.count for c in mine if c.state in LEFT_STATES)
        line = f"{code} {left} / {sum(c.start for c in mine)}"
        if code == "K":
            line += f" ({len(mine)} cells x{STACK})"
        lines.append(line)
    return lines
