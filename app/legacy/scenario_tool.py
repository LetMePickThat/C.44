#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO_TOOL -- entry point of the scenario tool, separate from the mission preparation (user, 29 October 2026):
opens the scenario window (ui/gui/scenario_window.py) on a new scenario, or on the scenario file given on the command
line.
Usage: python scenario_tool.py [scenario.json]
Without a terminal: double-click "Scenario Editor.bat".
"""
from __future__ import annotations

# LEGACY copy (user, 13 December 2026): the three tools' UI as it was before the mission-software look, kept as a
# backup; its own ui/ first, the app's segments (truth, radar, cms, sim, infra) from the folder above
import os as _os, sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_HERE, _os.path.dirname(_HERE)]

import os
import sys

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from main import install_error_dialog, prefer_high_performance_gpu
from ui.gui.scenario_window import ScenarioWindow

ICON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icons", "scenario_editor.ico")
APP_ID = "TLW.ScenarioEditor"


def set_app_id() -> None:
    """The tool's own entry in the taskbar, with its icon (else Windows groups it under Python's). Best effort."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001 -- only the taskbar's icon is lost
        pass


def main() -> int:
    install_error_dialog("Scenario Editor")
    prefer_high_performance_gpu()
    set_app_id()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(ICON))         # the window's title bar and the taskbar (user, 30 October 2026)
    from ui.common import controls as uc
    app._wheel = uc.wheel_scrolls_page(app)   # the wheel scrolls the page, never changes a value (user, 10 Nov 2026)
    win = ScenarioWindow(sys.argv[1] if len(sys.argv) > 1 else None)
    win.show_default()                     # maximised on its screen
    rc = app.exec_()
    from ui.common import controls as _uc
    _uc.exit_now(rc)          # (no waiting for a calculation still running: user, 29 November 2026)
    return rc


if __name__ == "__main__":
    sys.exit(main())
