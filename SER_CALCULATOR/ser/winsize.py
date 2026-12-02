"""WINSIZE -- the opening size of the tool's windows (main window, materials editor; user 2 Dec 2026)."""
from __future__ import annotations

from PyQt5.QtWidgets import QApplication

WINDOW_PX = (2560, 1440)


def show_sized(w) -> None:
    """The window opens at 2560 x 1440 (user, 2 Dec 2026), centred on its screen, cut to the screen's free area
    (task bar, title bar: on a 1440 px high screen it is as high as it can be); on a screen of lower resolution than
    2560 x 1440 it opens maximised."""
    scr = (w.screen() if hasattr(w, "screen") else None) or QApplication.primaryScreen()
    full, free = scr.geometry(), scr.availableGeometry()
    W, H = WINDOW_PX
    if full.width() < W or full.height() < H:
        w.showMaximized()
        return
    w.resize(min(W, free.width()), min(H, free.height()))
    w.show()
    QApplication.processEvents()                      # the frame (title bar, borders) is known once shown
    fr, cl = w.frameGeometry(), w.geometry()
    ex_w, ex_h = fr.width() - cl.width(), fr.height() - cl.height()
    w.resize(min(W, free.width() - ex_w), min(H, free.height() - ex_h))
    fr = w.frameGeometry()
    fr.moveCenter(free.center())
    w.move(fr.topLeft())
