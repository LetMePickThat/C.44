#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOOK -- the display raster and the inline styles the three tools' windows share (Mission Preparation, Scenario Editor,
Radar Mission Player). Moved out of ui/common/main_window.py (17 December 2026) so the Player and the Scenario Editor
no longer import the whole Mission Preparation window for them; main_window re-exports them.
"""
from __future__ import annotations

from infra.params import P
from ui import theme

GRID_RES_DEG = P.get("tool.display.grid_res_deg")   # direction-sphere raster of the 3D views and the fast estimate (shared by both tabs)
MODE_STYLE = theme.pick("QTabBar {qproperty-drawBase: 0} QTabBar::tab {padding: 5px 14px; border: 1px solid #c8c8c8;"
                        " background: #f6f6f6; margin-right: -1px}"
                        " QTabBar::tab:selected {background: #2b579a; color: white; border-color: #2b579a}"
                        " QTabBar::tab:hover:!selected {background: #e6e6e6}", "mode_tabs")
HEADER_STYLE = theme.pick("#header {border-bottom: 1px solid #d0d0d0}", "header")
PRIMARY_STYLE = theme.pick("QToolButton {background: #2b579a; color: white; border-radius: 3px; padding: 4px 12px;"
                           " font-weight: bold} QToolButton:disabled {background: #a0a8b8}", "primary")
