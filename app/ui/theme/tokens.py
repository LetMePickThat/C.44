#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TOKENS -- the colours, fonts and sizes of the windows' chrome in the rationalised look
(Documentation/game_ui/Rationalised_UI_spec.md, section 4). One place to change them; the stylesheet (qss.py), the
QPalette and the few inline styles of the tools are all built from these. The 3D views' own colours are not here:
they belong to the views (sim_view, scene_view) and do not change with the look.

Roles, after the reference displays (Orion, F-35, A400M, Virginia-class, IRIS):
  background levels   BG_0 deepest (menu bar, status bar, value boxes' surround) .. BG_4 hover
  text levels         TEXT (values, commands), TEXT_2 (legends, labels), TEXT_3 (disabled)
  SELECT              green: what is selected, engaged, on (the soft key lit, the mode chosen)
  FOCUS               cyan: where the keyboard is, and the editable value being typed
  CAUTION / WARNING   amber / red: kept for states that need attention; never decoration
"""
from __future__ import annotations

# --------------------------------------------------------------------------------------------- background levels
BG_0 = "#0b0d10"          # menu bar, status bar, the frame round the 3D views
BG_1 = "#14171b"          # window background
BG_2 = "#1a1e23"          # panels (group boxes), menus, tab bar
BG_3 = "#242a31"          # raised controls: buttons at rest
BG_4 = "#2e353e"          # hover on a raised control
FIELD = "#07090b"         # value boxes (spin boxes, line edits, lists, tables): black, as an MFD's boxed values
FIELD_ALT = "#0d1013"     # alternate rows of tables and lists

# --------------------------------------------------------------------------------------------- lines
LINE = "#30363f"          # frames, separators, group boxes
LINE_2 = "#4b5562"        # control borders (buttons, boxes) at rest

# --------------------------------------------------------------------------------------------- text levels
TEXT = "#dde2e7"          # values and commands
TEXT_2 = "#99a2ad"        # legends, labels, status text
TEXT_3 = "#59626d"        # disabled

# --------------------------------------------------------------------------------------------- meaning
SELECT = "#3fd581"        # selected / on / engaged (green)
SELECT_FILL = "#173d28"   # a selected control's fill
SELECT_HOVER = "#1f5134"  # ... under the pointer
FOCUS = "#4fc6dc"         # keyboard focus, the box being edited (cyan)
CAUTION = "#f0b23a"       # amber
CAUTION_FILL = "#3a2b0c"
WARNING = "#ff5a52"       # red
WARNING_FILL = "#3d1412"

# --------------------------------------------------------------------------------------------- typography
# Bahnschrift: the DIN 1451 sans shipped with Windows 10 and 11 (road signs, cockpit legends). Consolas: Windows'
# monospace, for the values typed in boxes (digits keep their column). Fallbacks when they are missing.
FONT_UI = ("Bahnschrift", "Segoe UI", "DejaVu Sans")
FONT_MONO = ("Consolas", "Cascadia Mono", "DejaVu Sans Mono")
FONT_PT = 9.0             # body text, commands
LEGEND_PT = 8.5           # legends in capitals (group titles, section titles)

# --------------------------------------------------------------------------------------------- sizes (px)
CONTROL_H = 24            # buttons, boxes, combos
RADIUS = 2                # every control (square-ish: no pills, no bubbles)
PAD_X = 10                # a button's text from its edges

# the switches (ui/suite/controls.Toggle): track colours
TOGGLE_ON = SELECT
TOGGLE_OFF = "#3c444f"

# the panels drawn over a 3D view (ui/suite/controls.Overlay): (background, edge, text)
OVERLAY = ("#0e1114", LINE_2, TEXT)


def rgb(hex_colour: str) -> tuple:
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
