#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAKE_SCREENSHOTS -- before / after captures of the three tools' windows for the rationalised UI prototype
(Documentation/game_ui/Rationalised_UI_spec.md).

  python make_screenshots.py before        every capture with the former look   -> before_*.png
  python make_screenshots.py after         every capture with the rationalised look -> after_*.png
  python make_screenshots.py one APP STATE OUT.png    one capture (used by the two above, one process each)

Each capture opens a real window for a few seconds (the 3D view needs a real OpenGL window: an offscreen platform
grabs a blank page), at a fixed size, then grabs it. Nothing heavy is started: the fast estimate is paused, the
Player's radar is not started (its controls are shown on the work file's mission alone), no calculation runs.
The work file used is scenarios/KKV test.json; it is read, never written.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
KKV = os.path.join(APP, "scenarios", "KKV test.json")
SIZE = (1600, 950)
SHOTS = [                       # (app, state, file stem)
    ("scenario", "empty", "scenario_start"),
    ("scenario", "kkv", "scenario_kkv"),
    ("scenario", "kkv_menu", "scenario_menu"),
    ("prep", "empty", "prep_start"),
    ("prep", "kkv", "prep_kkv"),
    ("prep", "kkv_profile", "prep_profile"),
    ("prep", "kkv_results", "prep_results"),
    ("prep", "kkv_menu", "prep_menu"),
    ("prep", "params", "prep_params"),
    ("player", "empty", "player_start"),
    ("player", "kkv", "player_kkv"),
    ("player", "kkv_menu", "player_menu"),
]


def _one(app_name: str, state: str, out: str) -> None:
    sys.path.insert(0, APP)
    os.chdir(APP)
    from PyQt5.QtCore import QTimer, QPoint
    from PyQt5.QtGui import QPainter, QPixmap
    from PyQt5.QtWidgets import QApplication, QMenu
    app = QApplication(sys.argv)
    try:
        from ui import theme
        theme.apply(app)
    except ImportError:
        pass
    from radar.estimate import background
    background.pause_estimate(True)                   # (nothing computed behind the capture)
    extra = {}
    if app_name == "scenario":
        from ui.gui.scenario_window import ScenarioWindow
        win = ScenarioWindow(KKV if state.startswith("kkv") else None)
    elif app_name == "prep":
        from infra import mission as md
        from ui.suite.main_window import MainWindow
        win = MainWindow(md.empty_mission(), KKV if state.startswith("kkv") else None)
    else:
        from ui.gui.player_window import PlayerWindow
        win = PlayerWindow(None)
        if state.startswith("kkv"):                   # the controls on the mission, the radar not started
            from sim import document
            sc, mission, _st = document.playable(KKV)
            win.path = KKV
            if hasattr(win, "file_label"):
                win.file_label.setText(os.path.basename(KKV))
            win.setWindowTitle(f"{win.windowTitle()} - {os.path.basename(KKV)}")
            win.statusBar().clearMessage()
            win.view.set_controls_visible(True)
            win.view.set_mission(mission)
            win.view.set_view("ship")
    win.resize(*SIZE)
    win.move(20, 20)
    win.show()
    if state in ("kkv_profile", "kkv_results"):        # (once the file and its kept results are open)
        QTimer.singleShot(5000, lambda: win.modes.setCurrentIndex(1 if state == "kkv_profile" else 2))

    def menu_widget():
        """The window's File menu: the menu bar's first menu, or the header's File button's menu."""
        bar = win.menuWidget() if hasattr(win, "menuWidget") else None
        from PyQt5.QtWidgets import QMenuBar
        if isinstance(bar, QMenuBar) and bar.actions():
            return bar, bar.actions()[0].menu()
        return None, win.menu

    def open_menu():
        bar, menu = menu_widget()
        if bar is not None:
            bar.setActiveAction(bar.actions()[0])
        else:
            menu.aboutToShow.emit()
            menu.popup(win.mapToGlobal(QPoint(8, 30)))
        extra["menu"] = menu

    if state.endswith("_menu"):
        QTimer.singleShot(5000, open_menu)
    if state == "params":
        def params():
            from ui.suite.params_window import ParamsWindow
            dlg = ParamsWindow(win)
            dlg.resize(900, 700)
            dlg.show()
            extra["dlg"] = dlg
        QTimer.singleShot(2500, params)

    def snap():
        if "dlg" in extra:
            extra["dlg"].grab().save(out)
        else:
            pm = win.grab()
            menu = extra.get("menu")
            if menu is not None and menu.isVisible():          # the popup drawn over the window's capture
                p = QPainter(pm)
                p.drawPixmap(win.mapFromGlobal(menu.pos()), menu.grab())
                p.end()
            pm.save(out)
        print("saved", out)
        from ui.suite import controls as uc
        uc.exit_now(0)
    QTimer.singleShot(8000, snap)
    app.exec_()


def _all(prefix: str, classic: bool) -> None:
    env = dict(os.environ)
    env["RADAR_THEME"] = "classic" if classic else "rationalised"
    for app_name, state, stem in SHOTS:
        out = os.path.join(HERE, f"{prefix}_{stem}.png")
        t0 = time.time()
        subprocess.run([sys.executable, os.path.abspath(__file__), "one", app_name, state, out], env=env,
                       timeout=120)
        print(f"{stem}: {time.time() - t0:.1f} s")


if __name__ == "__main__":
    if sys.argv[1] == "one":
        _one(*sys.argv[2:5])
    elif sys.argv[1] == "before":
        _all("before", True)
    else:
        _all("after", False)
