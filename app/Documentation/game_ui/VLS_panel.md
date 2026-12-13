# VLS panel: specification

User, 13 December 2026. Work order: `VLS_panel_handoff.md`. Values the handoff fixes are not marked; values proposed
here are marked **[D]**: accepted by the user on 13 December 2026, the demo scenario dropped, the drawing's proportions
and colours taken from the user's prototype image.

The panel is a display of the ship's launch cells in the Radar Mission Player: the player follows the inventory of
the cells during a scenario. No launcher or weapon model exists. The inventory is static, read from the scenario;
hooks let a later model change the cells.

**Input:** the optional `ship.vls` block of the scenario. **Outputs:** the panel, and the detail of a clicked cell in
the Info box. Nothing is written, and the radar and the simulation do not read the block.

## 0. Progress

| Step | Content | State |
|---|---|---|
| V0 | This specification | done |
| V1 | Inventory model (ids, positions, counts, `truth/vls.py`) and its tests | done |
| V2 | Scenario check of `ship.vls` and its tests | done |
| V3 | Colour tokens, drawn panel (`ui/common/vls_panel.py`) | done |
| V4 | Player: box above RADAR STATUS, data path, click to Info | done |
| V5 | Demo scenario | dropped (user, 13 December 2026) |
| V6 | Colour page, final specification | done |

Work branch: `vls-panel`, to be merged into `main`. Tests (`tests/test_vls.py`) are written, not run: the user runs
the battery after this work. Checked by eye only, offscreen: the panel at three widths, its place in the Player and
the Info rows of a clicked cell. The panel has not been seen with a scenario opened and the radar running.

## 1. Layout

- A box titled "VLS" in the Player's right column, between Info and RADAR STATUS.
- Two magazines side by side. Magazine 1: columns A-D and E-H. Magazine 2: columns I-L and M-P.
- A pack is 4 columns x 2 rows (rows 1-2, 3-4, 5-6, 7-8). A magazine holds 8 packs, the ship 16.
- 128 cells. A cell's id is its column letter then its row: `B5`, `K3`. A pack's id is its first and last cell:
  `A1-D2`, `I3-L4` **[D]**.
- Column letters above each magazine, row numbers 1-8 on its left. Gaps between packs, a wider one between the
  magazines. Square cells on black.
- Proportions of the prototype image, in cell sides (s): 0.13 s between cells, 0.78 s between packs across,
  0.45 s between packs down. s from the width, 14 to 32 px at HMI SIZE 100 % **[D]**. The type code is sized to the
  cell (not below 7 px; no code in a smaller cell).
- The height depends on the width only (and on the number of summary lines). The panel does not narrow below the
  grid at 14 px (about 325 px at HMI SIZE 100 %).

## 2. Scenario block

Optional, under `ship` (the handoff's "ownship section") **[D]**:

```json
"vls": {
  "packs": {
    "A1-D2": {"type": "INT"},
    "I1-L2": {"type": "KKV", "booster": true},
    "I3-L4": {"type": "KKV"}
  },
  "cells": {
    "B5": {"state": "fault"},
    "J3": {"count": 2}
  }
}
```

- Keys of a pack or of a cell: `type`, `booster`, `count`; a cell may also give `state`. A cell's keys replace its
  pack's.
- A cell that gives another type than its pack takes nothing from the pack. A cell named nowhere has no type and is empty.
- `type`: a code of 2 or 3 capital letters **[D]** (e.g. `INT`, `KKV`).
- `booster`: true or false (default false); on `KKV` only.
- `count`: integer 1 to 3; 1 when a booster is fitted and for every type but `KKV` **[D]**. Default: 3 for a `KKV`
  without booster (stacked) **[D]**, else 1.
- `state`: `loaded`, `empty`, `in_use`, `fault`, `assigned`. Default: `loaded` with a type, else `empty`. A state
  other than `empty` needs a type **[D]**.
- Any other key, an unknown cell or pack id, or a bad value rejects the scenario with a message.

A KKV without booster is in a stacked cell (3 places); with a booster it is alone in its cell.

## 3. States and colours

All colours are tokens of `ui/theme/tokens.py`.

| State | Look | Tokens | Counted as left |
|---|---|---|---|
| `loaded` | dark green fill, green border | `VLS_FILL` = `SELECT_FILL` #17542d, `VLS_EDGE` = `SELECT` #3fd581 (a lit key, harmonised 13 Dec 2026; frames 1 px, labels TEXT_2) | yes |
| `empty` | grey border, no fill; code greyed if it has a type | `LINE_2`, `TEXT_3` | no |
| `in_use` | amber border and dark amber fill **[D]** | `CAUTION`, `CAUTION_FILL` | no **[D]** |
| `fault` | red border and dark red fill **[D]** | `WARNING`, `WARNING_FILL` | no **[D]** |
| `assigned` | loaded fill, cyan border | `VLS_FILL`, `FOCUS` | yes |

## 4. KKV drawing and summary

- With booster: `KKV` and a small filled triangle under it **[D]**.
- Stacked: `KKV` and 3 small pips in a row under it **[D]**, filled for the rounds left, hollow for the others.
- Summary under the magazines, one line per type: rounds left / rounds loaded at start. "At start" is the sum of the
  scenario's counts of the typed cells, whatever their state. For KKV the loadings follow in cells **[D]**:
  `INT 108 / 112`, `KKV 27 / 32 (8 x3, 8 +B)`.

## 5. Info box

A cell has no selection outline. A click on a cell shows: cell, magazine, pack, type, state, rounds (left / places), booster. A click on a body in
the 3D view replaces it.

## 6. Demo scenario

None (user, 13 December 2026). Existing scenarios have no `vls` block and show "NO VLS DATA".

## 7. Hooks for a later model

`set_state(cell, state)` and `set_count(cell, n)` on the panel (`PlayerWindow.vls`), then a repaint. An `empty` cell
shows and reports no round, whatever its count. Loading another scenario resets the
inventory.

## 8. Open points

- The block has no effect on the physics but is part of the scenario's fingerprint: adding it to a mission makes its
  mission plans stale (the Player then plays with RULES LIGHT online and says so).
- The right column's height: with the VLS box (about 220 px at 420 px wide), the Info box is shorter, more so with
  RADAR STATUS running. To judge in the Player.
- No scenario has a `ship.vls` block (no demo): the panel shows "NO VLS DATA" until one is added (section 2).
