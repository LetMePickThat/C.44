#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cells -- the ship's launch cells: ids, positions and the static inventory of the scenario's optional "ship.cells"
block (Documentation/game_ui/Cells_panel.md; user, 13 December 2026). DW-4 L4 (user, 16 December 2026): the cells
are a state of the ship: each launch of the ownship takes its rounds from the first loaded cells (state_at, consume),
a launch asking more rounds than are left is refused (truth/live_events.py); no cells block: no limit. The radar never
reads them.

  cells    16 columns A-P x 16 rows = 256 (user, 16 December 2026: 256 cells, rows 1-16, was 1-8); a cell's id is
           its column letter then its row ("B5", "K12");
  packs    4 columns x 2 rows, 32 of them, named by their first and last cell ("A1-D2");
  magazines  1: columns A-H, 2: columns I-P.
  loads    (user, 13 December 2026) a cell holds RVs only: boosted RVs ("K+") or stacked RVs without booster
           ("K"); type "RV" is the only type. User, 16 December 2026: two K+ or four K per cell (one K+ or three K
           before).
  default  (user, 16 December 2026) default_block(): rows 1-8 K+, rows 9-16 K, every cell full (256 K+, 512 K); the
           scenarios carry it, a new scenario of the editor too; a scenario without a cells block has no inventory.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

COLUMNS = "ABCDEFGHIJKLMNOP"
ROWS = 16                                  # (user, 16 December 2026: 256 cells; 8 before)
PACK_COLS, PACK_ROWS = 4, 2
STATES = ("loaded", "empty", "in_use", "fault", "assigned")
LEFT_STATES = ("loaded", "assigned")       # the states whose rounds are counted as left
RV = "RV"
STACK = 4                                  # RVs stacked in one cell without booster (K; user 16 Dec 2026: 3 before)
BOOSTED = 2                                # boosted RVs in one cell (K+; user 16 Dec 2026: 1 before)
DEFAULT_K_PLUS_ROWS = 8                    # default loadout: rows 1 to this K+, the others K (user, 16 Dec 2026)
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
    preparing: int = 0                     # (user 16 Dec 2026, P5) its last rounds taken by a launch not left yet

    @property
    def stacked(self) -> bool:
        return self.type == RV and not self.booster

    @property
    def present(self) -> int:
        """The rounds in the cell: none when it is empty."""
        return 0 if self.state == "empty" else self.count

    @property
    def places(self) -> int:
        return STACK if self.stacked else BOOSTED if self.type == RV else 1 if self.type else 0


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
    if "type" in e and e["type"] != RV:
        err.append(f"{tag}: type must be {RV} (the only load: user, 13 December 2026)")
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
    if "booster" in m and kind != RV:
        err.append(f"{tag}: booster is for {RV} only")
    if m.get("count", 1) != 1:
        if kind != RV:
            err.append(f"{tag}: count must be 1 for a type other than {RV}")
        elif m.get("booster") and m.get("count", 1) > BOOSTED:
            err.append(f"{tag}: count must be 1 to {BOOSTED} when a booster is fitted")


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
                what = f"pack ('{PACK_IDS[0]}' to '{PACK_IDS[-1]}')" if name == "packs" else f"cell (A-P, 1-{ROWS})"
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
    """The cells (len(CELL_IDS)) of a checked block."""
    packs, cells = block.get("packs", {}), block.get("cells", {})
    out = {}
    for cid in CELL_IDS:
        m = _merged(packs.get(pack_of(cid), {}), cells.get(cid, {}))
        kind = m.get("type")
        if kind is None:
            out[cid] = Cell()
            continue
        booster = bool(m.get("booster", False))
        count = m.get("count", (BOOSTED if booster else STACK) if kind == RV else 1)
        out[cid] = Cell(kind, booster, count, m.get("state", "loaded"), count)
    return out


def summary(cells: Dict[str, Cell]) -> List[str]:
    """One line per load (user, 13 December 2026): "K+" the boosted RVs, "K" the stacked ones: rounds left / rounds
    at the start, and their cells (user, 16 December 2026: K+ too)."""
    lines = []
    for code, mine in (("K+", [c for c in cells.values() if c.type == RV and c.booster]),
                       ("K", [c for c in cells.values() if c.stacked])):
        if not mine:
            continue
        left = sum(c.count - c.preparing for c in mine if c.state in LEFT_STATES)
        line = f"{code} {left} / {sum(c.start for c in mine)}"
        line += f" ({len(mine)} cells x{STACK if code == 'K' else BOOSTED})"
        lines.append(line)
    return lines


# ------------------------------------------------------------------ DW-4 L4 (user, 16 December 2026): the cells a ship state
def default_block() -> dict:
    """The default loadout (user, 16 December 2026): the packs of rows 1 to DEFAULT_K_PLUS_ROWS boosted (two K+ per
    cell), the others stacked (four K per cell), every cell full."""
    return {"packs": {p: ({"type": RV, "booster": True} if int(p.split("-")[0][1:]) <= DEFAULT_K_PLUS_ROWS
                          else {"type": RV}) for p in PACK_IDS}}


def rounds_left(cells: Dict[str, Cell]) -> int:
    """The rounds that can still be launched: those of the loaded cells (an assigned, in-use or faulty cell's are
    not taken by a launch), less those in preparation (P7)."""
    return sum(c.count - c.preparing for c in cells.values() if c.type == RV and c.state == "loaded")


def consume(cells: Dict[str, Cell], n: int) -> List[str]:
    """n rounds taken from the first loaded cells in the cells' order (A1, B1, ... P1, A2, ... P16), in place; a cell
    whose last round leaves goes empty. Returns the cells taken, one id per round (fewer when the cells run out)."""
    out: List[str] = []
    for cid in CELL_IDS:
        c = cells[cid]
        while len(out) < n and c.type == RV and c.state == "loaded" and c.count > c.preparing:
            c.count -= 1
            out.append(cid)
            if c.count == 0:
                c.state = "empty"
        if len(out) >= n:
            break
    return out


def launches_of(sc: dict) -> List[dict]:
    """The ownship's launches of a scenario (the scripted ones and those added live), in time order."""
    return sorted((sc.get("ship") or {}).get("launches", []), key=lambda la: float(la["t_s"]))


def prep_start(la: dict) -> float:
    """(User, 16 December 2026) The instant a launch's preparation starts: its authorisation (t_auth_s, a live launch,
    P2), else its departure less sim.rv_launch.prep_delay_s (a scripted launch, P3)."""
    if "t_auth_s" in la:
        return float(la["t_auth_s"])
    from truth import rv_launch as kl
    return float(la["t_s"]) - kl.RV.prep_delay_s


def state_at(sc: dict, t: Optional[float] = None) -> Optional[Dict[str, Cell]]:
    """The ship's cells after its launches up to t (every launch: None), each launch taking its rounds at its
    instant (consume); None when the scenario has no cells block (no inventory: launches without limit, L5). A
    function of the scenario run and the instant: a seek back gives the cells back with the launches it drops (L8).
    (User, 16 December 2026, P5-P8) A launch in preparation at t (prep_start <= t < its departure) has its rounds
    marked in preparation (Cell.preparing), not taken yet, no longer left."""
    block = (sc.get("ship") or {}).get("cells")
    if block is None:
        return None
    cells = build(block)
    held = []
    for la in launches_of(sc):
        if la.get("cancelled"):                                # (L7: a launch taken away takes no round)
            continue
        if t is not None and float(la["t_s"]) > float(t) + 1e-9:
            if prep_start(la) <= float(t) + 1e-9:              # (P5: in preparation, its rounds held)
                held.append(int(la.get("n", 1)))
            continue
        consume(cells, int(la.get("n", 1)))
    for n in held:
        for cid in consume(cells, n):                          # (taken, then given back as in preparation)
            c = cells[cid]
            c.count += 1
            c.preparing += 1
            c.state = "loaded"
    return cells
