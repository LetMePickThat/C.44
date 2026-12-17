#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TOKENS -- the colours, fonts and sizes of the windows' chrome in the mission-software look (v2)
(Documentation/game_ui/Rationalised_UI_spec.md, sections 4 and 11). One place to change them; the stylesheet (qss.py),
the QPalette, the charts and the few inline styles of the tools are all built from these. The 3D views' own colours
mostly stay in the views (sim_view, scene_view); the few shared ones are gathered at the end (VIEW_*, SKY_LINE, the
RADAR STATUS schematic's BAR_TRACK / RF_*), and they do not change with the look either.

v2 (the user, 13 December 2026: "too much like a computer application, not enough like mission software embedded in
a ship"): a black display surface in a neutral grey bezel, as the reference displays (Orion, F-35, Virginia-class,
A400M); no blue tint left in the greys.

Roles:
  bezel / band / key  the window's frame (BEZEL), the title strips and bands (BAND), the soft keys (KEY)
  display / field     the black of the display (DISPLAY: panels, lists) and of the boxed values (FIELD)
  text levels         TEXT (values, commands), TEXT_2 (legends, labels), TEXT_3 (disabled)
  DATA                green: a live value in its box (Orion's boxed values, the Virginia-class page)
  SELECT              green: what is selected, engaged, on (the soft key lit, the page shown)
  FOCUS               cyan: where the keyboard is, the value being typed (F-35's data-entry keys)
  CAUTION / WARNING   amber / red: kept for states that need attention; never decoration
"""
from __future__ import annotations

# --------------------------------------------------------------------------------------------- surfaces
# (user, 13 December 2026: one plain background, no nested boxes in shades of grey; the work areas divided by lines
# and frames) -- every surface is the display's black; only the pointer's hover lights a key
SURFACE = "#000000"
BEZEL = SURFACE           # window background, splitter handles
BAND = SURFACE            # top band, status band, table headers (divided by a line, no fill)
KEY = SURFACE             # a soft key at rest: its frame only
KEY_HOVER = "#1c1f22"     # ... under the pointer
DISPLAY = SURFACE         # panels
FIELD = SURFACE           # boxed values (spin boxes, line edits), lists, tables: their frame only
FIELD_ALT = SURFACE       # alternate rows (none: one plain background)

# the v1 names, still used by the inline styles and kept for the merge (same roles)
BG_0, BG_1, BG_2, BG_3, BG_4 = BAND, BEZEL, DISPLAY, KEY, KEY_HOVER

# --------------------------------------------------------------------------------------------- lines
LINE = "#383c41"          # frames of panels, separators, grid lines
LINE_2 = "#6c7279"        # frames of keys and boxed values at rest (Orion's boxes: a light frame on black)

# --------------------------------------------------------------------------------------------- text levels
TEXT = "#e6e8ea"          # values and commands
TEXT_2 = "#9ca2a8"        # legends, labels, status text
TEXT_3 = "#5b6066"        # disabled

# --------------------------------------------------------------------------------------------- meaning
SELECT = "#3fd581"        # selected / on / engaged (green)
SELECT_FILL = "#17542d"   # a selected key's fill, the page shown (Orion: "Norm", "Flight.Abort")
SELECT_HOVER = "#1f6c3a"  # ... under the pointer
DATA = "#5fe39a"          # a live value in its box (green, as the references' values)
CELLS_FILL = SELECT_FILL  # a loaded launch cell: the lit key's fill (cells panel harmonised with the HMI, user 13 Dec 2026)
CELLS_EDGE = SELECT       # ... its border: the lit key's
FOCUS = "#4fc6dc"         # keyboard focus, the box being edited (cyan)
CAUTION = "#f0b23a"       # amber
CAUTION_FILL = "#3a2b0c"
WARNING = "#ff5a52"       # red
WARNING_FILL = "#3d1412"
FOCUS_FILL = "#114a5c"     # a dark cyan fill (a launch cell assigned: user 13 December 2026, the cyan border alone too faint)
ALARM_BLUE = "#4a8cff"     # a tactical alarm (the ALARMS column: user 13 December 2026) [D]
ALARM_BLUE_FILL = "#10264a"

# --------------------------------------------------------------------------------------------- typography
# (user, 13 December 2026: Lucida Console in 10 and 14 points, as the NASA study of the Orion displays' legibility
# under vibration of 13 November 2008, which used it to reproduce the Orion display design; a Windows system font,
# not shipped: DejaVu Sans Mono, shipped in assets/fonts/, stands in where it is missing)
FONT_UI = ("Lucida Console", "DejaVu Sans Mono")
FONT_KEY = FONT_UI
FONT_MONO = FONT_UI
FONT_PT = 10.0            # body text
KEY_PT = 10.0             # soft keys' legends (capitals)
LEGEND_PT = 10.0          # panels' and sections' legends (capitals)
MONO_PT = 10.0            # values
# every text of the 3D views (data blocks of objects, plots and tracks, names, rings, marks, volume labels): one
# size, the values' 10 pt in VTK's pixels at 96 dpi (user, 13 December 2026: the blocks were 11 to 16 px)
VIEW_TEXT_PX = round(MONO_PT * 96.0 / 72.0)

# --------------------------------------------------------------------------------------------- sizes (px)
CONTROL_H = 24            # keys, boxes, combos
RADIUS = 0                # square corners: no pills, no bubbles
PAD_X = 3                 # a key's legend from its edges (3: 14 capitals in the standard key, user 13 Dec 2026)

# the switches (ui/common/controls.Toggle): the off track (the on track keeps its view's colour, user 9.2-1)
TOGGLE_OFF = "#3d4248"

# --------------------------------------------------------------------------------------------- charts (user 9.2-2)
# the profile (RMP Profile tab) and the scheduler's timeline drawn on the display's black; their data colours are the
# code's own, a mark below 3:1 on the black lightened in its hue (CHART_MARKS)
CHART = {
    "paper": FIELD, "ink": TEXT, "label": TEXT_2, "muted": "#7d838a", "axis": "#8a9096", "grid": "#1f2326",
    "row_line": "#24282c", "ceiling": "#8a9096", "cursor": TEXT, "band_empty": "#1a1d20",
    "covered": (40, 175),         # the coverage band: grey level at a full hole, at full coverage
    "hatch": "#8a9096",
}
CHART_MARKS = {"#2b579a": "#5b8fe0"}    # the flagged instants (2.9:1 on the black; 6.5:1 lightened, same hue)


def rgb(hex_colour: str) -> tuple:
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---- technical schematics of the ship (user, 13 December 2026): every fluid line drawn in its commodity's colour
# ("Common Commodity Colors", the user's table); the coolant is drawn as water; "other" is the table's unnamed row
COMMODITY_COLORS = {
    "air": "#B0C4DE",                  # Light Steel Blue
    "ammonia": "#FFB6C1",              # Light Pink
    "freon": "#7FFFD4",                # Aquamarine
    "helium": "#D2B48C",               # Tan
    "hydraulic": "#FA8072",            # Salmon
    "hydrazine": "#FFEC75",
    "mmh": "#FFD42A",                  # monomethylhydrazine
    "hydrogen": "#F0E68C",             # Khaki
    "nitrogen": "#AFEEEE",             # Pale Turquoise
    "n2o4": "#338000",                 # nitrogen tetroxide
    "oxygen": "#98FB98",               # Pale Green
    "water": "#0000CD",                # Medium Blue
    "other": "#604A7B",
    "electric": "#E6C84A",             # electrical power lines (not in the user's table; D, 15 December 2026)
}
COOLANT_COLOR = COMMODITY_COLORS["water"]   # (the coolant drawn as water, user 13 December 2026)

# ---- the 3D views' and the RADAR STATUS schematic's shared colours (audit 3, M4, 17 December 2026: gathered here from
# the modules, same values; not changed by the look)
VIEW_MUTED = "#9aa0aa"     # 3D views: muted frames and outlines (view3d.MUTED_COLOR, scene_view.FACE_OUTLINE_COLOR)
VIEW_TEXT = "#e6e6e6"      # 3D views: light texts on the black of space (view3d.TEXT_COLOR; not TEXT, #e6e8ea)
BAR_TRACK = "#15181b"      # RADAR STATUS: a bar's empty track (radar_schematic.C_TRACK)
RF_S = "#2f9a62"           # RADAR STATUS: the S band's RF line (radar_schematic.C_RF_S, Schematic_colors.md)
RF_KU = "#2f95aa"          # RADAR STATUS: the Ku band's RF line (radar_schematic.C_RF_KU)
SKY_LINE = "#5b7bb0"       # star background: the constellation lines (sky.LINE_COLOR)
