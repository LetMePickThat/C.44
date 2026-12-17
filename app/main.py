#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAIN -- entry point of the mission-preparation tool: opens the main window (ui/common/main_window.py) on an empty mission,
or on the mission file given on the command line; the window imports / exports missions itself; the results open
once a calculation finishes. The scenario is a separate tool: scenario_tool.py.
Usage: python main.py [mission.json | mission.csv]   (--new, kept for old shortcuts, is the same as no argument)
Without a terminal: double-click "Radar Mission Preparation.bat" (installs the packages on first start, then runs this file
with pythonw, i.e. without a console window).
"""
from __future__ import annotations

import os
import sys

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from infra import mission as md
from ui.common.app_boot import install_error_dialog, prefer_high_performance_gpu, set_app_id
from ui.common.main_window import MainWindow

ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons", "radar_mission_preparation.ico")
APP_ID = "TLW.RadarMissionPreparation"


def main() -> int:
    install_error_dialog()
    prefer_high_performance_gpu()
    set_app_id(APP_ID)                     # its own taskbar entry, with its icon (else grouped under Python's)
    app = QApplication(sys.argv)
    from ui import theme
    theme.apply(app)                       # the rationalised look, or the former one: RADAR_THEME=classic
    app.setWindowIcon(QIcon(ICON))         # the window's title bar and the taskbar (user, 10 November 2026)
    from ui.common import controls as uc
    app._wheel = uc.wheel_scrolls_page(app)   # the wheel scrolls the page, never changes a value (user)
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    path = arg if arg and arg != "--new" else None     # a single mission file, or a former mission / scenario file
    win = MainWindow(md.empty_mission(), path)
    from ui.theme.chrome import show_maximized
    show_maximized(win)                    # maximised on its screen, as the Scenario Editor and the Player (user, 13 Dec 2026)
    rc = app.exec_()
    from ui.common import controls as _uc
    _uc.exit_now(rc)          # (no waiting for a calculation still running: user, 29 November 2026)
    return rc


if __name__ == "__main__":
    sys.exit(main())
