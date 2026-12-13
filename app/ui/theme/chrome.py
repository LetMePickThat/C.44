#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHROME -- what the three tools share around their work area in the rationalised look (Rationalised_UI_spec.md
sections 6 and 7):

  install_menu_bar   one menu bar, the same top-level menus in the same order in the three tools:
                     File | Tools | Help. File keeps the commands each window already puts in its File menu (the
                     window still fills it), tidied: the same names for the same actions, their shortcuts shown,
                     About moved to Help, Parameters to Tools, Exit added last (Ctrl+Q).
                     v2: the menu bar drawn as the top band of function keys, the tool's name on its right as
                     the page title (Orion's title band: the page shown, lit green).
  Legends            the panels' titles (group boxes) and the options' section titles shown as legends in
                     capitals, as on the reference displays; v2: the soft keys' legends (buttons), the page keys
                     (tabs), the function keys (menu bar) and the column heads (headers) drawn in capitals by their
                     font (QFont.AllUppercase): the text the code holds is never changed; a key whose legend holds
                     a value (a digit: "t = 330 s", "x100") keeps it as written.
"""
from __future__ import annotations

from typing import Callable, Optional

from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtGui import QFont, QIcon, QKeySequence
from PyQt5.QtWidgets import (QAbstractButton, QCheckBox, QGroupBox, QHeaderView, QLabel, QMainWindow, QMenu, QMenuBar,
                             QRadioButton, QShortcut, QTabBar)

# the same action, the same name, its shortcut shown (the window keeps its own QShortcut for the keys)
LABELS = {"Open mission...": "Open...", "Mission Settings...": "Mission settings..."}
SHORTCUTS = {"New": "Ctrl+N", "New...": "Ctrl+N", "Open...": "Ctrl+O", "Save": "Ctrl+S",
             "Save as...": "Ctrl+Shift+S"}
MOVED = ("About...", "Parameters...")              # out of File: to Help and Tools


def _no_icons(menu: QMenu) -> None:
    """The menu's and its sub-menus' items without their icons."""
    for act in menu.actions():
        if not act.icon().isNull():
            act.setIcon(QIcon())
        if act.menu() is not None:
            _no_icons(act.menu())


def _tidy_file_menu(menu: QMenu) -> None:
    """After the window filled its File menu: names, shortcuts, About / Parameters out, Exit last; no desktop icons
    (v2: a system page lists commands, not file and folder pictures)."""
    _no_icons(menu)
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
            from ui.common.params_window import ParamsWindow
            ParamsWindow(window).exec_()
    tools.addAction("Parameters...", params)
    helpm = bar.addMenu("&Help")
    helpm.addAction("About...", about)
    QShortcut(QKeySequence("Ctrl+Q"), window, activated=window.close)
    page = QLabel()                                 # the page title: the tool's name, right of the function keys
    page.setObjectName("page_title")
    _set_page_title(page, window.windowTitle())
    window.windowTitleChanged.connect(lambda t: _set_page_title(page, t))
    bar.setCornerWidget(page, Qt.TopRightCorner)


def _set_page_title(label: QLabel, window_title: str) -> None:
    """The tool's name (the window's title before its first " - ": not the file, not the version) in capitals."""
    label.setText(window_title.split(" - ")[0].strip().upper())


def _caps(widget, on: bool) -> None:
    """The widget's font in capitals (drawn only) or not; nothing when it already is."""
    f = widget.font()
    want = QFont.AllUppercase if on else QFont.MixedCase
    if f.capitalization() != want:
        f.setCapitalization(want)
        widget.setFont(f)


class Legends(QObject):
    """Group box titles and section titles (QLabel named "section_title") drawn in capitals, the trailing colon
    dropped: set when the widget is polished, and again before a paint if the code changed the title since. The keys'
    legends (buttons, tabs, menu bar, column heads) in capitals by their font (module docstring)."""

    def eventFilter(self, obj, event) -> bool:
        et = event.type()
        if et in (QEvent.Polish, QEvent.Paint, QEvent.Show):
            if isinstance(obj, QAbstractButton) and not isinstance(obj, (QCheckBox, QRadioButton)):
                _caps(obj, not any(c.isdigit() for c in obj.text()))
            elif isinstance(obj, (QTabBar, QMenuBar, QHeaderView)):
                if et == QEvent.Polish:
                    _caps(obj, True)
            elif isinstance(obj, QGroupBox):
                t = obj.title()
                if t and t != t.upper():
                    obj.setTitle(t.upper())
            elif isinstance(obj, QLabel) and obj.objectName() == "section_title":
                t = obj.text()
                u = t.rstrip(":").upper()
                if t != u:
                    obj.setText(u)
        return False
