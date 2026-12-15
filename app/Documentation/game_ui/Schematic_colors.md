# Colours of the ship's technical schematics

User, 13 December 2026. Every technical schematic of the ship (the Player's RADAR STATUS schematic, and any later
synoptic) takes its colours from this page. In the code they come from `ui/theme/tokens.py`; never write a colour
by hand in a schematic.

## 1. Fluids: the commodity table

Every fluid line takes its commodity's colour, from the user's "Common Commodity Colors" table
(`tokens.COMMODITY_COLORS`). The coolant is drawn as water (`tokens.COOLANT_COLOR`).

| Commodity | Key | Colour name | Hex |
|---|---|---|---|
| Air | `air` | Light Steel Blue | #B0C4DE |
| Ammonia | `ammonia` | Light Pink | #FFB6C1 |
| Freon | `freon` | Aquamarine | #7FFFD4 |
| Helium | `helium` | Tan | #D2B48C |
| Hydraulic fluid | `hydraulic` | Salmon | #FA8072 |
| Hydrazine | `hydrazine` | – | #FFEC75 |
| Monomethylhydrazine | `mmh` | – | #FFD42A |
| Hydrogen | `hydrogen` | Khaki | #F0E68C |
| Nitrogen | `nitrogen` | Pale Turquoise | #AFEEEE |
| Nitrogen tetroxide | `n2o4` | – | #338000 |
| Oxygen | `oxygen` | Pale Green | #98FB98 |
| Water, and the coolant | `water` | Medium Blue | #0000CD |
| (unnamed) | `other` | – | #604A7B |

## 2. Lines that are not fluids

These lines carry no fluid, so the table gives them no colour. The user approved these choices on
13 December 2026.

| Line | Colour | Hex | Code |
|---|---|---|---|
| Electrical power: the POWER bus, its feeds into the faces, the power into the transmitters (user, 15 December 2026; was the table's unnamed row #604A7B) | `COMMODITY_COLORS["electric"]` (added to the table's dict, not in the user's table), D | #E6C84A | `radar_schematic.C_POWER` |
| S band RF, transmitters to processing | the values' green, darker | #2F9A62 | `C_RF_S` |
| Ku band RF, transmitters to processing | cyan, darker | #2F95AA | `C_RF_KU` |
| Data: echoes, detections, confirmations | the frames' grey (`LINE_2`) | #6C7279 | `C_FLOW` |

## 3. Blocks, values and states

These come from the mission-look theme (`tokens`).

| Use | Token | Hex |
|---|---|---|
| Background | `SURFACE` | #000000 |
| Block frames | `LINE_2` | #6C7279 |
| Secondary frames and rules (the ALL FACES column, the trends' base lines, the rule under the tracker) | `LINE` | #383C41 |
| Legends | `TEXT_2` | #9CA2A8 |
| Plain text | `TEXT` | #E6E8EA |
| Off or no data | `TEXT_3` | #5B6066 |
| Live value, normal state | `DATA` | #5FE39A |
| Ku values, the Ku share of the track bar | `FOCUS` | #4FC6DC |
| Warning: amber | `CAUTION` | #F0B23A |
| Alarm: red | `WARNING` | #FF5A52 |
| Empty part of a bar | (schematic) | #15181B |

The thresholds for amber and red are listed in the module docstring of `ui/common/radar_schematic.py` (the load
thresholds in `radar_system.toml`, `[tool.display] status_*`).

## 4. Cells panel

The launch cells (`ui/common/cells_panel.py`, specification `Cells_panel.md`). User, 13 December 2026, harmonised with
the rest of the HMI the same day: a loaded cell has a lit key's colours, every cell frame is 1 px, the labels are legends.

| Use | Token | Hex |
|---|---|---|
| Loaded cell: fill (a lit key's fill, `SELECT_FILL`) | `CELLS_FILL` | #17542D |
| Loaded cell: border (a lit key's border, `SELECT`) | `CELLS_EDGE` | #3FD581 |
| Empty cell: border | `LINE_2` | #6C7279 |
| Cell in use: border, fill | `CAUTION`, `CAUTION_FILL` | #F0B23A, #3A2B0C |
| Cell at fault: border, fill | `WARNING`, `WARNING_FILL` | #FF5A52, #3D1412 |
| Cell assigned to a target: border, fill (dark cyan, 13 December 2026) | `FOCUS`, `FOCUS_FILL` | #4FC6DC, #114A5C |
| "K+" and the quadrants' "K" | `TEXT` | #E6E8EA |
| Column letters and row numbers (legends) | `TEXT_2` | #9CA2A8 |
| "K+" of an empty cell | `TEXT_3` | #5B6066 |
| "NO VLS DATA" | `TEXT_2` | #9CA2A8 |

## 5. Open points

- The coolant's Medium Blue is dark on black. The user will judge in the Player whether the COOLING label must
  change; the line keeps the table's colour in any case.
- RADAR STATUS's TABLE view, which wrote its amber and red by hand (`#FF8C00`, `#FF4040`), was removed on 15
  December 2026 (unused): the schematic, which follows this page, is RADAR STATUS's only view.
