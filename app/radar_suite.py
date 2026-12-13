#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_SUITE -- entry point of Radar Suite (ui/suite/): three layers Scenario / Mission / Play on one work file, built
from a blank page (user, 10 December 2026: independent of the former tools, which may not ship in the final product;
nothing here imports ui/gui/ nor main.py).
Usage: python radar_suite.py [work_file.json]
Without a terminal: double-click "Radar Suite.bat".
"""
from __future__ import annotations

import sys

from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from ui.suite import app as sa


def main() -> int:
    sa.install_error_dialog()
    sa.prefer_high_performance_gpu()
    sa.set_app_id()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(sa.ICON))
    wheel = sa.WheelScrollsPage(app)
    app.installEventFilter(wheel)
    from ui.suite.window import SuiteWindow
    win = SuiteWindow(sys.argv[1] if len(sys.argv) > 1 else None)
    win.show_default()
    rc = app.exec_()
    sa.exit_now(rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
