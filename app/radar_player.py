#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_PLAYER -- entry point of the Radar Mission Player (RMPv2 R5-min; user, 10 December 2026: a dedicated application
that plays, from the radar's point of view, a work file prepared in the Scenario Editor then the mission preparation;
ui/gui/player_window.py). One application for the three tools: V2.
Usage: python radar_player.py [work_file.json]
Without a terminal: double-click "Radar Mission Player.bat".
"""
from __future__ import annotations

import os
import sys

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from ui import theme                       # (first: it takes --classic-ui out of sys.argv before QApplication reads it)
from ui.common.app_boot import install_error_dialog, prefer_high_performance_gpu, set_app_id

ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons", "radar_mission_player.ico")   # (its own, user 11 Dec 2026)
APP_ID = "TLW.RadarMissionPlayer"


def main() -> int:
    install_error_dialog("Radar Mission Player")
    prefer_high_performance_gpu()
    set_app_id(APP_ID)                     # (its own taskbar entry, else grouped under Python's)
    app = QApplication(sys.argv)
    theme.apply(app)                       # the rationalised look, or the former one: RADAR_THEME=classic
    app.setWindowIcon(QIcon(ICON))
    from ui.common import controls as uc
    app._wheel = uc.wheel_scrolls_page(app)
    from ui.gui.player_window import PlayerWindow
    win = PlayerWindow(sys.argv[1] if len(sys.argv) > 1 else None)
    win.show_default()
    rc = app.exec_()
    uc.exit_now(rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
