#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TOKENS -- the colours, fonts and sizes of the windows' chrome in the mission-software look (v2)
(Documentation/game_ui/Rationalised_UI_spec.md, sections 4 and 11). One place to change them; the stylesheet (qss.py),
the QPalette, the charts and the few inline styles of the tools are all built from these. The 3D views' own colours are
not here: they belong to the views (sim_view, scene_view) and do not change with the look.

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
BEZEL = "#141618"         # window background, splitter handles: the console's frame round the displays
BAND = "#25282c"          # top band, status band, panels' title strips, table headers (Orion's page title band)
KEY = "#2b2f33"           # a soft key at rest
KEY_HOVER = "#3a3f44"     # ... under the pointer
DISPLAY = "#050606"       # panels: the display's black
FIELD = "#000000"         # boxed values (spin boxes, line edits), lists, tables
FIELD_ALT = "#0a0b0c"     # alternate rows of tables and lists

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
FOCUS = "#4fc6dc"         # keyboard focus, the box being edited (cyan)
CAUTION = "#f0b23a"       # amber
CAUTION_FILL = "#3a2b0c"
WARNING = "#ff5a52"       # red
WARNING_FILL = "#3d1412"

# --------------------------------------------------------------------------------------------- typography
# Bahnschrift: the DIN 1451 sans shipped with Windows 10 and 11 (road signs, cockpit legends); its SemiCondensed cut
# for the legends and keys in capitals (they stay as wide as the former mixed-case words). Consolas: Windows'
# monospace, for every value (boxes, tables, lists, status cells): the digits keep their column, as on the MFDs.
FONT_UI = ("Bahnschrift", "Segoe UI", "DejaVu Sans")
FONT_KEY = ("Bahnschrift SemiCondensed", "Bahnschrift", "Segoe UI", "DejaVu Sans")
FONT_MONO = ("Consolas", "Cascadia Mono", "DejaVu Sans Mono")
FONT_PT = 9.0             # body text
KEY_PT = 9.0              # soft keys' legends (capitals)
LEGEND_PT = 8.5           # panels' and sections' legends (capitals)
MONO_PT = 9.0             # values

# --------------------------------------------------------------------------------------------- sizes (px)
CONTROL_H = 24            # keys, boxes, combos
RADIUS = 0                # square corners: no pills, no bubbles
PAD_X = 10                # a key's legend from its edges
TITLE_H = 18              # a panel's title strip

# the switches (ui/suite/controls.Toggle): the off track (the on track keeps its view's colour, user 9.2-1)
TOGGLE_OFF = "#3d4248"

# the panels drawn over a 3D view (ui/suite/controls.Overlay): (background, edge, text)
OVERLAY = ("#050606", LINE_2, TEXT)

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


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two colours."""
    def lum(c):
        out = []
        for v in rgb(c):
            s = v / 255.0
            out.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
