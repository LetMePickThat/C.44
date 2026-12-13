#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHROME -- what the three tools share around their work area in the rationalised look (Rationalised_UI_spec.md
sections 6 and 7):

  install_menu_bar   one menu bar, the same top-level menus in the same order in the three tools:
                     File | Tools | Help. File keeps the commands each window already puts in its File menu (the
                     window still fills it), tidied: the same names for the same actions, their shortcuts shown,
                     About moved to Help, Parameters to Tools, Exit added last (Ctrl+Q).
  Legends            the panels' titles (group boxes) and the options' section titles shown as legends in
                     capitals, as on the reference displays; the text the code holds is not changed for the
                     group boxes' logic (only how it is drawn).
"""
from __future__ import annotations

from typing import Callable, Optional

from PyQt5.QtCore import QEvent, QObject
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QGroupBox, QLabel, QMainWindow, QMenu, QShortcut

# the same action, the same name, its shortcut shown (the window keeps its own QShortcut for the keys)
LABELS = {"Open mission...": "Open...", "Mission Settings...": "Mission settings..."}
SHORTCUTS = {"New": "Ctrl+N", "New...": "Ctrl+N", "Open...": "Ctrl+O", "Save": "Ctrl+S",
             "Save as...": "Ctrl+Shift+S"}
MOVED = ("About...", "Parameters...")              # out of File: to Help and Tools


def _tidy_file_menu(menu: QMenu) -> None:
    """After the window filled its File menu: names, shortcuts, About / Parameters out, Exit last."""
    for act in list(menu.actions()):
        text = act.text().split("\t")[0]
        if text in MOVED or text == "Exit":
            menu.removeAction(act)
            continue
        text = LABELS.get(text, text)
        key = SHORTCUTS.get(text)
        act.setText(f"{text}\t{key}" if key else text)
    acts = menu.actions()                           # no leading, trailing or doubled separators
    prev_sep = True
    for act in acts:
        if act.isSeparator() and prev_sep:
            menu.removeAction(act)
            continue
        prev_sep = act.isSeparator()
    acts = menu.actions()
    if acts and acts[-1].isSeparator():
        menu.removeAction(acts[-1])
    menu.addSeparator()
    window = menu.parent()
    menu.addAction("Exit\tCtrl+Q", window.close)


def install_menu_bar(window: QMainWindow, file_menu: QMenu, about: Callable[[], None],
                     params: Optional[Callable[[], None]] = None) -> None:
    """The window's menu bar: File (file_menu, filled by the window on aboutToShow), Tools, Help."""
    bar = window.menuBar()
    file_menu.setTitle("&File")
    file_menu.aboutToShow.connect(lambda: _tidy_file_menu(file_menu))      # (after the window's own filling)
    bar.addMenu(file_menu)
    tools = bar.addMenu("&Tools")
    if params is None:
        def params() -> None:
            from ui.suite.params_window import ParamsWindow
            ParamsWindow(window).exec_()
    tools.addAction("Parameters...", params)
    helpm = bar.addMenu("&Help")
    helpm.addAction("About...", about)
    QShortcut(QKeySequence("Ctrl+Q"), window, activated=window.close)


class Legends(QObject):
    """Group box titles and section titles (QLabel named "section_title") drawn in capitals, the trailing colon
    dropped: set when the widget is polished, and again before a paint if the code changed the title since."""

    def eventFilter(self, obj, event) -> bool:
        et = event.type()
        if et in (QEvent.Polish, QEvent.Paint, QEvent.Show):
            if isinstance(obj, QGroupBox):
                t = obj.title()
                if t and t != t.upper():
                    obj.setTitle(t.upper())
            elif isinstance(obj, QLabel) and obj.objectName() == "section_title":
                t = obj.text()
                u = t.rstrip(":").upper()
                if t != u:
                    obj.setText(u)
        return False
