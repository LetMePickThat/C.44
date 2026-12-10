#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_SUITE -- entry point of Radar Suite, the Scenario Editor, the mission preparation and the Radar Mission Player
in one application with three layers (a development trial, user 10 December 2026; gui/suite_window.py). The three
tools stay as they are.
Usage: python radar_suite.py [work_file.json]
Without a terminal: double-click "Radar Suite.bat".
"""
from __future__ import annotations

import os
import sys

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from main import install_error_dialog, prefer_high_performance_gpu

ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons", "radar_mission_preparation.ico")
APP_ID = "TLW.RadarSuite"


def set_app_id() -> None:
    """The tool's own entry in the taskbar (else Windows groups it under Python's). Best effort."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001 -- only the taskbar's icon is lost
        pass


def main() -> int:
    install_error_dialog("Radar Suite")
    prefer_high_performance_gpu()
    set_app_id()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(ICON))
    from gui import controls as uc
    app._wheel = uc.wheel_scrolls_page(app)
    from gui.suite_window import SuiteWindow
    win = SuiteWindow(sys.argv[1] if len(sys.argv) > 1 else None)
    win.show_default()
    rc = app.exec_()
    uc.exit_now(rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
