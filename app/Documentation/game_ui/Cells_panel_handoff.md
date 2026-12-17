# Cells panel: work order (handoff)

User, 13 December 2026. This page lists everything decided for the cells panel so that another model can carry out the
work. It is the work order, not the final spec: the spec to write is `Documentation/game_ui/Cells_panel.md` (item 9).

**Status (14 December 2026): done and merged** (13 December 2026). Where the work departs from this order, the spec
`Cells_panel.md` rules: the block is `ship.cells` (not `ownship.cells`), the demo file `TEST_MOON_CELLS_DEMO.json`
was dropped (a demo loadout in `TEST_MOON_MASS_RAID` instead), the RV drawing simplified (K+ / three K quadrants),
the module renamed `ui/common/cells_panel.py` (VLS -> cells, 14 December 2026: class `CellsPanel`, tokens
`CELLS_FILL` / `CELLS_EDGE`, tests `tests/test_cells.py`; the shown texts "VLS" and "NO VLS DATA" kept for now).

Context: RADARv6 is a simulation game of a fictional spaceship (never built, no real-world target). The launch cells
(vertical launch system) panel is a display of the ship's launch cells: the player follows the inventory of the
cells during a scenario. No launcher or weapon model exists in the code yet. This work covers the display and a
static inventory read from the scenario, with hooks so that a later model can change the cells' states.

## 1. Where

- **Application:** the Player (`app/radar_player.py` -> `app/ui/gui/player_window.py` + `app/ui/common/sim_view.py`).
- **Place:** the right column, ABOVE the RADAR STATUS panel. Today the right column holds the Info box, then RADAR
  STATUS (`sim_view.py`, around `self.info_panel`; `ui/common/radar_status.py`, `radar_schematic.py`).
- **Box:** titled "VLS", in a group box like RADAR STATUS's.

## 2. Layout (the user's prototype image)

- **Two magazines side by side.**
  - Magazine 1: columns A B C D | E F G H.
  - Magazine 2: columns I J K L | M N O P.
- **In each magazine,** two columns of packs (A-D and E-H, I-L and M-P), each column 4 packs stacked vertically.
- **A pack** is 2 rows x 4 cells. The rows are 1-2, 3-4, 5-6 and 7-8.
- **Labels:** column letters on top of each magazine, row numbers 1-8 on the left of each magazine.
- **Gaps:** a visible gap between packs, vertically and horizontally, and a wider gap between the two magazines.
- **Cells:** 16 columns x 8 rows = 128. A cell's id is its letter followed by its row: "B5", "K3".
- **Look of a cell:** square, on black. A loaded cell has a dark green fill and a lighter green border, as in the
  prototype.

## 3. Values validated by the user (13 December 2026)

1. **Cell states and colours**, all taken from `app/ui/theme/tokens.py`, none written by hand:

   | State | Look | Token |
   |---|---|---|
   | loaded | dark green fill, green border (prototype) | add cells tokens next to `DATA` |
   | empty | grey border, no fill | `LINE_2` |
   | in use / leaving the cell | amber | `CAUTION` |
   | fault / unavailable | red | `WARNING` |
   | assigned to a target | cyan border | `FOCUS` |

2. **Type in the cell:** a short code of 2-3 letters, e.g. "INT" or "RV".
3. **Summary per type** under the magazines, e.g. "INT 96 / 112" (left / loaded at start).
4. **Data source:** the inventory is described in the scenario's ownship section (an optional `cells` block: a type
   per pack by default, overrides per cell). Without it, the panel shows "NO VLS DATA". Nothing changes the cells
   during the play yet.
5. **Click on a cell:** its detail in the Info box (id, magazine, pack, type, state, count).
6. **Demo:** a demo scenario showing every state, before any model drives the cells.

## 4. Additional rule: RV loading

- **Two loadings.** An RV is loaded either 1 per cell, with its optional booster, or 3 stacked in one cell, when the
  booster is not fitted.
- **Data per cell:** the type, whether a booster is fitted, and a count. The count is 1, or 1-3 for stacked RVs; a
  later model will lower it.
- **Drawing:**
  - an RV cell with a booster shows "RV" and a booster mark;
  - a cell of stacked RVs shows "RV" and 3 small stacked pips, filled for those left and hollow for those gone.
- **Summary:** it counts rounds, not cells, e.g. "RV 40 / 48 (16 cells x 3)". The exact notation is to propose.

## 5. Scenario format

- **Where:** `app/truth/scenario.py` checks every field at load (`scn.load`). Add an optional `ownship.cells` block,
  checked as strictly as the other fields.
- **Schema to propose, compact.** For example: a default loadout per pack, then overrides per cell id with
  {type, booster, count, state}, the states given at start for the demo.
- **Checks:**
  - cell ids valid (A-P, 1-8);
  - count within 1-3, and 1 when a booster is fitted;
  - booster only on RV;
  - known states only.
- **Rejects:** a bad block is rejected with a clear message, like the other fields.

## 6. Display

- **Drawing:** QPainter in one widget, in the style of `ui/common/radar_schematic.py` / `radar_status.py`.
- **HMI SIZE:** it must follow the HMI SIZE scale (`ui/theme`: `set_hmi_scale`, `hmi_scale()`, `on_hmi` registry;
  see how `radar_status.py` and `radar_schematic.py` handle it). Fonts come from the app font.
- **Width:** it fits the right column's width; the cells shrink with the width, down to a sensible minimum.
- **Height:** fixed for a given width, so it does not move the panels under it.
- **Hooks for a later model:** `set_state(cell, state)`, `set_count(cell, n)`, then a repaint (since replaced by `set_cells(inv)`, DW-4 L8; removed 17 December 2026).
- **Data path:** read the scenario's `cells` block when a scenario is loaded (find how SimView / truth get ownship);
  reset it when another scenario is opened.
- **Colours:** add the panel's colours to `Documentation/game_ui/Schematic_colors.md` (new section "Cells panel").

## 7. Demo scenario

- **New file** `app/scenarios/TEST_MOON_CELLS_DEMO.json`: a copy of `TEST_MOON_RV_ATTACK.json` plus a `cells` block
  showing every state and both RV loadings. The naming rule is `TEST_<BODY>_<SUBJECT>`.
- **Existing test scenarios:** do not edit them.

## 8. Tests (fast tier, named; write them, do not run them: the user runs the battery after this work)

- `cells` schema validation: good block, and bad cases (unknown cell id, count out of range, booster on a non-RV,
  unknown state).
- Cell ids and their positions in the layout (magazine, pack, row, column).
- RV counting: stacked cells, booster cells, and the summary in rounds.

## 9. Documentation to write

`app/Documentation/game_ui/Cells_panel.md`, the final spec, covering:
- the layout;
- the schema;
- the states and colours;
- the RV loading;
- the hooks for a later model;
- the open points.

## 10. Working rules of the project (to follow)

- **Language:** the user is French. Reply in French; code, docs and comments are in English.
- **Explain before coding:** give the purpose, inputs and outputs, then wait for the user's OK.
- **Values:** ask the user for every new value; propose values marked [D] rather than choose them silently.
- **Tests:** never run tests without asking.
- **Heavy runs:** one at a time.
- **UI checks:** the user tests the UI by hand. Do only light checks: build the window offscreen, keeping a reference
  to it (VTK crashes at teardown otherwise), and make small grabs for your own iteration. Do not run GUI verification
  scripts beyond that.
- **Scratch scripts:** outside the repo, `if __name__ == "__main__":` guard, absolute C:/ paths.
- **Git:**
  - commit with `git -c user.name="LMPT" -c user.email="72825026+LetMePickThat@users.noreply.github.com" commit`,
    with no Co-Authored-By trailer;
  - push with `GIT_TERMINAL_PROMPT=0 git push origin main`, small commits, pushed often;
  - never stage `app/.testmondata*` or the scenarios' derived files (`*.radar_progress.txt`, plans, caches).
- **Files not to touch for this work:**
  - `app/radar/*`, `app/sim/*`;
  - the RMP files (`ui/common/main_window.py`, `prep_tab.py`, `results_tab.py`, `profile_tab.py`, `scene_view.py`);
  - `ui/theme/chrome.py`'s `column_foot`.

  Other work may be running on them. Keep edits to `sim_view.py` and `player_window.py` small.

## 11. Files to read first

- `app/ui/gui/player_window.py`: the window, its columns, the fit of the column widths.
- `app/ui/common/sim_view.py`: the right column (`info_panel`, `status_box`), the Info table.
- `app/ui/common/radar_status.py`, `app/ui/common/radar_schematic.py`: a drawn panel, HMI SIZE, its box.
- `app/ui/theme/tokens.py`, `app/ui/theme/__init__.py`: colours, fonts, HMI SIZE.
- `app/truth/scenario.py`: the scenario's checks.
- `app/Documentation/game_ui/Schematic_colors.md`: the colour rules of the ship's schematics.
