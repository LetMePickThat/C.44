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
| Electrical power into the transmitters | the table's unnamed row | #604A7B | `radar_schematic.C_POWER` |
| S band RF, transmitters to processing | the values' green, darker | #2F9A62 | `C_RF_S` |
| Ku band RF, transmitters to processing | cyan, darker | #2F95AA | `C_RF_KU` |
| Data: echoes, detections, confirmations | the frames' grey (`LINE_2`) | #6C7279 | `C_FLOW` |

## 3. Blocks, values and states

These come from the mission-look theme (`tokens`).

| Use | Token | Hex |
|---|---|---|
| Background | `SURFACE` | #000000 |
| Block frames | `LINE_2` | #6C7279 |
| Legends | `TEXT_2` | #9CA2A8 |
| Plain text | `TEXT` | #E6E8EA |
| Off or no data | `TEXT_3` | #5B6066 |
| Live value, normal state | `DATA` | #5FE39A |
| Ku values, the Ku share of the track bar | `FOCUS` | #4FC6DC |
| Warning: amber | `CAUTION` | #F0B23A |
| Alarm: red | `WARNING` | #FF5A52 |
| Empty part of a bar | (schematic) | #15181B |

The thresholds for amber and red are the RADAR STATUS table's. They are listed in the module docstring of
`ui/common/radar_schematic.py`.

## 4. Open points

- The coolant's Medium Blue is dark on black. The user will judge in the Player whether the COOLING label must
  change; the line keeps the table's colour in any case.
