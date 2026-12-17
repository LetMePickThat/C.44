# Cells panel: specification

User, 13 December 2026. Work order: `Cells_panel_handoff.md`. Values the handoff fixes are not marked; values proposed
here are marked **[D]**: accepted by the user on 13 December 2026, the demo scenario dropped, the drawing's proportions
and colours taken from the user's prototype image.

The panel is a display of the ship's launch cells in the Radar Mission Player: the player follows the inventory of
the cells during a scenario. The loadout is read from the scenario; since DW-4 (16 December 2026) the ownship's
launches consume it (section 7b) and the Player launches RVs (section 7c).

**Input:** the optional `ship.cells` block of the scenario. **Outputs:** the panel, and the detail of a clicked cell in
the Info box. Nothing is written, and the radar and the simulation do not read the block.

## 0. Progress

| Step | Content | State |
|---|---|---|
| V0 | This specification | done |
| V1 | Inventory model (ids, positions, counts, `truth/cells.py`) and its tests | done |
| V2 | Scenario check of `ship.cells` and its tests | done |
| V3 | Colour tokens, drawn panel (`ui/common/cells_panel.py`) | done |
| V4 | Player: box above RADAR STATUS, data path, click to Info | done |
| V5 | Demo scenario | dropped (user, 13 December 2026); a demo loadout was then put in TEST_MOON_MASS_RAID (section 6) |
| V6 | Colour page, final specification | done |
| DW-4 | The cells a ship state, launches from the Player (L1-L9), 1 s preparation (P1-P8), 256 cells, default loadout | done 16 December 2026 |

Work branch: `vls-panel`, merged into `main` on 13 December 2026 (`6e0a1af`). Tests (`tests/test_cells.py`): 17
passed on 14 December 2026 (after the VLS -> cells rename). Checked by eye only, offscreen: the panel at three widths,
its place in the Player and the Info rows of a clicked cell. The panel has not been seen with a scenario opened and
the radar running.

## 1. Layout

- A box titled "VLS" in the Player's right column, between Info and RADAR STATUS (`CellsPanel.box`; the shown texts
  "VLS" and "NO VLS DATA" kept for now after the code's VLS -> cells rename, user 14 December 2026).
- Two magazines side by side. Magazine 1: columns A-D and E-H. Magazine 2: columns I-L and M-P.
- A pack is 4 columns x 2 rows (rows 1-2, 3-4, ... 15-16). A magazine holds 16 packs, the ship 32.
- 256 cells (user, 16 December 2026: the ship has 256 tubes; the columns unchanged, the rows 1-16 instead of 1-8).
  A cell's id is its column letter then its row: `B5`, `K12`. A pack's id is its first and last cell:
  `A1-D2`, `I3-L4` **[D]**.
- Column letters above each magazine, row numbers 1-16 on its left. Gaps between packs, a wider one between the
  magazines. Square cells on black.
- Proportions of the prototype image, in cell sides (s): 0.13 s between cells, 0.78 s between packs across,
  0.45 s between packs down (the gap between the magazines since narrowed, section 4). s from the width, 14 to 32 px
  at HMI SIZE 100 % **[D]** (superseded: section 4). The type code is sized to the cell (not below 7 px; no code in a
  smaller cell).
- The height depends on the width only (and on the number of summary lines). The panel does not narrow below the
  grid at 14 px (about 325 px at HMI SIZE 100 %) (superseded: its least side is `CELL_MIN` = 24 px x HMI SIZE,
  section 4).

## 2. Scenario block

Optional, under `ship` (the handoff's "ownship section") **[D]**:

```json
"cells": {
  "packs": {
    "A1-D2": {"type": "RV", "booster": true},
    "I1-L2": {"type": "RV", "booster": true},
    "I3-L4": {"type": "RV"}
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
- `type`: `RV`, the only load (user, 13 December 2026).
- `booster`: true or false (default false); on `RV` only.
- `count`: integer 1 to 4 for an `RV` without booster (stacked), 1 to 2 with a booster (user, 16 December 2026; 1 to
  3 and 1 before), 1 for every other type. Default: the cell full, 4 stacked or 2 boosted.
- `state`: `loaded`, `empty`, `in_use`, `fault`, `assigned`. Default: `loaded` with a type, else `empty`. A state
  other than `empty` needs a type **[D]**.
- Any other key, an unknown cell or pack id, or a bad value rejects the scenario with a message.

A cell holds four RVs without booster (stacked, "K") or two with a booster ("K+") (user, 16 December 2026).

## 3. States and colours

All colours are tokens of `ui/theme/tokens.py`.

| State | Look | Tokens | Counted as left |
|---|---|---|---|
| `loaded` | dark green fill, green border | `CELLS_FILL` = `SELECT_FILL` #17542d, `CELLS_EDGE` = `SELECT` #3fd581 (a lit key, harmonised 13 Dec 2026; frames 1 px, labels TEXT_2) | yes |
| `empty` | grey border, no fill; code greyed if it has a type | `LINE_2`, `TEXT_3` | no |
| `in_use` | amber border and dark amber fill **[D]** | `CAUTION`, `CAUTION_FILL` | no **[D]** |
| `fault` | red border and dark red fill **[D]** | `WARNING`, `WARNING_FILL` | no **[D]** |
| `assigned` | dark cyan fill, cyan border (13 Dec 2026: the border alone too faint) | `FOCUS_FILL` #114a5c, `FOCUS` | yes |
| in preparation (a place, not a cell state; P1-P8) | amber fill and frame on the places a launch not left yet will empty | `CAUTION_FILL`, `CAUTION` | no |

## 4. Loads, drawing and summary (simplified by the user, 13 December 2026)

- A cell holds RVs only (`type` must be `RV`): TWO boosted RVs ("K+", `booster: true`) or FOUR stacked RVs without
  booster ("K") (user, 16 December 2026; one K+ or three K before).
- K+ cell: two halves side by side, divided by a 1 px line, each a place: green (its state's fill) with its "K+"
  while it holds its round, its "K+" greyed once the round is gone **[D]** (16 December 2026, C3).
- K cell: the cell divided in four quadrants by 1 px lines, each a place, green with its "K" while it holds its
  round, empty once the round is gone **[D]** (C2; the bottom-right quadrant was always empty with three K).
- "K+" and "K" in one size (the quadrant's). A cell's state other than loaded (in use, fault, assigned) is its next
  round's, the last place still loaded: only that place takes the state's fill and frame, the cell stays a loaded
  cell **[D]** (user, 13 December 2026: the colour on the K's quadrant only; K+ halves alike since 16 December).
- The gap between the two magazines narrowed (2.4 -> 0.8 cell sides) to widen the cells.
- Cell side 1.5 x a standard key's height (32 px at HMI SIZE 100 %, following HMI SIZE; user 13 December 2026;
  before: 24 to 40 px, raised from 14-32 so that a quadrant holds a readable K); the Player's right column takes the
  panel's width at that side when there is room (`decided_width`). On a narrow screen (14 December 2026,
  `Rationalised_UI_spec.md` 13.1) the side shrinks toward `CELL_MIN` = 24 px x HMI SIZE (`least_width`) instead of
  the cells being cut.
- Summary under the magazines, one line per load: rounds left / rounds at start and the cells, e.g.
  `K+ 256 / 256 (128 cells x2)`, `K 512 / 512 (128 cells x4)` (the default loadout).

## 5. Info box

A cell has no selection outline. A click on a cell shows: cell, magazine, pack, type, state, rounds (left / places),
booster. A click on a body in the 3D view replaces it.

## 6. Demo scenario

Default loadout (user, 16 December 2026; `truth/cells.default_block`): rows 1-8 K+ (A1-P8, two per cell), rows 9-16 K
(A9-P16, four per cell), every cell full: 256 K+ and 512 K. Every scenario of `scenarios/` carries it (the demo loadout
of TEST_MOON_MASS_RAID, every state and partly spent K cells, replaced), and a new scenario of the editor starts with
it. A scenario without a `cells` block has no inventory (L5): the grid drawn empty with "NO VLS DATA", no limit.

## 7. Hooks for a later model

`set_cells(inv)` on the panel (`PlayerWindow.cells`, since DW-4 L8: the cells at the instant played, `truth/cells.state_at`;
the former `set_state` / `set_count` were removed 17 December 2026), repainted when they changed. An `empty` cell
shows and reports no round, whatever its count. Loading another scenario resets the
inventory.

## 7b. The cells a ship state (DW-4, user 16 December 2026)

- L4: each launch of the ownship (scripted in the scenario or added live) takes its rounds from the first loaded cells
  in the cells' order (A1, B1, ... P1, A2, ... P16): a K+ cell one round, a K cell three; a cell whose last round leaves
  goes `empty`; assigned, in-use and faulty cells are not taken (`truth/cells.state_at`, `consume`, `rounds_left`).
  A live launch asking more rounds than are left after every launch of the run is refused (`VLS: k round(s) left`).
- L5: a scenario without a `cells` block has no inventory: launches without limit, "NO VLS DATA" shown.
- The cells at an instant are a function of the scenario run and the instant: a seek back gives the rounds of the
  launches it drops back (L8).
- L8 in the Player: the panel shows the cells at the instant played (`CellsPanel.set_cells`, from
  `PlayerWindow._cells_now` at each refresh of the live record), repainted only when they changed.
- Preparation (user, 16 December 2026, P1-P8): a launch leaves `sim.rv_launch.prep_delay_s` (1 s) after its
  authorisation. A live launch is authorised at its effective instant and leaves that long after (`t_auth_s` and
  `t_s` of its line, `truth/live_events.launch_times`); a scripted launch's `t_s` is its departure, prepared from
  `t_s` - 1 s. Meanwhile the places it will empty are in preparation (`Cell.preparing`, the cell's last rounds):
  drawn amber with an amber frame (the in-use state's colours), no longer counted as left, the Info's "in
  preparation" row; cancelling the launch (possible until it leaves) or a seek before its authorisation gives them
  back.
- The propagation still places each RV in its own physical cell of the deck blocks +Y / -Y (`truth/rv_launch`),
  apart from this inventory (L6: to unify later).
- L3: a live launch is authorised at the effective instant a manoeuvre asked at the same time gets
  (`live_events.effective_t`), then leaves after the preparation.
- L9: only the ownship launches from the Player; the other bodies' launches are the scenario's (Scenario Editor),
  flown by the engine, and never take the ownship's rounds.

## 7c. Launching from the Player (DW-4 L1, L2, L7; user 16 December 2026)

- Two ways in, offered with the live truth and the radar ready: the key "Launch..." in OWNSHIP MANOEUVRES' row
  (Add / Edit / Cancel / Launch; the dialog on the view's selection) and "Launch RV at <object>" on a truth object's
  right click (TRUTH view; never the ownship nor its own RVs). One dialog at a time; asked again it comes forward
  with the new target.
- The dialog (`ui/common/launch_dialog.py`, not modal): the number of RVs (at most the rounds left; no cells block:
  up to 1024), the target among the bodies an ownship launch may aim at (objects, group members, the other ships'
  RVs), now (read at Apply) or later. No block choice: the system picks it (`block` "auto"). Apply refused only
  for no target or more RVs than rounds left; the engine checks the rest.
- A launch is a line of OWNSHIP MANOEUVRES ("LAUNCH n RV -> target", at its departure, its mark on the path),
  cancellable until it leaves; cancelled it stays in the run marked so (its RVs never leave, the later RVs keep
  their numbers, no round taken).
- Its RVs become own RV tracks (ORT) for the CMS: `Documentation/tracking/Tracking_domain_specification.md`,
  section 8.

## 8. Open points

- The block has no effect on the physics but is part of the scenario's fingerprint: adding it to a mission makes its
  mission plans stale (the Player then plays with RULES LIGHT online and says so).
- The right column's height: with the cells box (at the decided side, 32 px at HMI SIZE 100 %: about 670 px wide and
  370 px high with two summary lines; it was about 220 px high at 420 px wide before the cells grew, 13 December
  2026), the Info box is shorter, more so with RADAR STATUS running. To judge in the Player.
- L6, to unify later: one cell id from the panel to the physical deck cell the RV leaves from (today the panel's
  order A1, B1, ... and the propagation's deck blocks are two counts).
- Every scenario carries the default loadout (section 6): the states in use, fault and assigned are shown by none
  of them any more (16 December 2026).
