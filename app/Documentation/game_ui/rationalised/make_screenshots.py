#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAKE_SCREENSHOTS -- before / after captures of the three tools' windows for the rationalised UI prototype
(Documentation/game_ui/Rationalised_UI_spec.md).

  python make_screenshots.py before        every capture with the former look   -> before_*.png
  python make_screenshots.py after         every capture with the rationalised look -> after_*.png
  python make_screenshots.py after_v2      every capture with the mission-software look (v2) -> after_v2_*.png
                                           (the same windows, plus "charts": the profile and the scheduler's
                                           timeline drawn on SYNTHETIC data, no computation, to check their colours)
  python make_screenshots.py one APP STATE OUT.png    one capture (used by the two above, one process each)

Each capture opens a real window for a few seconds (the 3D view needs a real OpenGL window: an offscreen platform
grabs a blank page), at a fixed size, then grabs it. Nothing heavy is started: the fast estimate is paused, the
Player's radar is not started (its controls are shown on the work file's mission alone), no calculation runs.
The work file used is scenarios/TEST_MOON_KKV_ATTACK.json; it is read, never written.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
KKV = os.path.join(APP, "scenarios", "TEST_MOON_KKV_ATTACK.json")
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
V2_ONLY = [("charts", "synthetic", "charts")]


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
    if app_name == "charts":
        _charts(app, out)
        return
    if app_name == "scenario":
        from ui.gui.scenario_window import ScenarioWindow
        win = ScenarioWindow(KKV if state.startswith("kkv") else None)
    elif app_name == "prep":
        from infra import mission as md
        from ui.common.main_window import MainWindow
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
            from ui.common.params_window import ParamsWindow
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
        from ui.common import controls as uc
        uc.exit_now(0)
    QTimer.singleShot(8000, snap)
    app.exec_()


def _charts(app, out: str) -> None:
    """The profile's timeline and the scheduler's Gantt on synthetic data (illustration of the colours only: no
    profile, no replay computed), one above the other, grabbed off screen (plain QWidgets, no 3D view)."""
    import math
    from PyQt5.QtWidgets import QVBoxLayout, QWidget
    from ui.common.profile_tab import Timeline
    from ui.common.timeline_window import Gantt, search_colors
    n = 60
    ts = [10.0 * i for i in range(n)]
    states = lambda k: ["held" if (i + 7 * k) % 23 < 15 else "degraded" if (i + 7 * k) % 23 < 20 else "lost"
                        for i in range(n)]
    prof = {"t_s": ts, "duration_s": ts[-1], "load_ceiling": 0.9,
            "volumes": {f"S0{k + 1}": {"state": states(k), "hole": [0.3 * (1 + math.sin(i / 5 + k)) / 2
                                                                     for i in range(n)]} for k in range(3)},
            "faces": {str(f): {r: [0.5 + 0.45 * math.sin(i / (6 + f) + j) for i in range(n)]
                               for j, r in enumerate(("energy", "S time", "Ku time"))} for f in range(4)},
            "events": [{"t_s": 150.0, "object": "S01", "what": "lost", "flagged": True}]}
    tl = Timeline()
    tl.set_profile(prof)
    tl.set_cursor(300.0)
    tl.set_exact_marks([(150.0, True, 0), (420.0, False, 1)])
    g = Gantt()
    kinds = ("cal", "search", "confirm", "init", "update", "burn_through", "search")
    rows = []
    for k in range(8):
        ev = []
        t = 0.0
        for i in range(400):
            kind = kinds[(i * 3 + k) % len(kinds)]
            d = 0.004 + 0.003 * ((i + k) % 4)
            ev.append((t, d, f"S0{1 + i % 3}", kind, (2 if kind == "search" else 3,), t, i % 37 == 0, None))
            t += d + 0.002
        rows.append({"name": f"F{k // 2 + 1} {'S' if k % 2 == 0 else 'Ku'}", "events": ev,
                     "starts": [e[0] for e in ev], "pauses": [(0.3 + 0.1 * k, 0.05)], "focus": k < 2})
    g.set_rows(rows, search_colors(["S01", "S02", "S03"]), 2.0)
    g.t1 = 1.0
    page = QWidget()
    v = QVBoxLayout(page)
    v.addWidget(tl, 3)
    v.addWidget(g, 2)
    page.resize(1600, 950)
    page.show()
    from PyQt5.QtCore import QTimer

    def snap():
        page.grab().save(out)
        print("saved", out)
        app.quit()
    QTimer.singleShot(800, snap)
    app.exec_()


def _all(prefix: str, classic: bool) -> None:
    env = dict(os.environ)
    env["RADAR_THEME"] = "classic" if classic else "rationalised"
    for app_name, state, stem in SHOTS + (V2_ONLY if prefix == "after_v2" else []):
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
    elif sys.argv[1] == "after_v2":
        _all("after_v2", False)
    else:
        _all("after", False)
