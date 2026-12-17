#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHROME -- what the three tools share around their work area in the rationalised look (Rationalised_UI_spec.md
sections 6 and 7):

  install_menu_bar   one menu bar, the same top-level menus in the same order in the three tools:
                     File | Tools | Help. File keeps the commands each window already puts in its File menu (the
                     window still fills it), tidied: the same names for the same actions, their shortcuts shown,
                     About moved to Help, Parameters to Tools, Exit added last (Ctrl+Q). The bar is shown in the
                     pause menu (PauseMenu, Esc; user 13 December 2026), never on top of the window.
  PauseMenu          the pause menu's box; each window says whether a file is open with set_loaded(window, name).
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
from PyQt5.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QGroupBox, QHeaderView, QLabel, QMainWindow, QMenu, QMenuBar,
                             QMessageBox, QRadioButton, QShortcut, QTabBar, QWidget)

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


def _symbol_set_menu(tools) -> None:
    """Tools > Symbol set (user, 15 December 2026): the tactical symbols' set (assets/symbols/<set>), switched in
    every open 3D view at once; tool.display.symbol_set at start."""
    from PyQt5.QtWidgets import QActionGroup
    try:
        from ui.common import view3d as v3
    except Exception:  # noqa: BLE001 -- a tool without 3D views: no entry
        return
    if len(v3.SYMBOL_SETS) < 2:
        return
    sub = tools.addMenu("Symbol set")
    group = QActionGroup(sub)
    group.setExclusive(True)
    acts = {}
    for name in v3.SYMBOL_SETS:
        a = sub.addAction(name)
        a.setCheckable(True)
        group.addAction(a)
        acts[name] = a

    def pick(name: str) -> None:
        if name == v3.symbol_set():
            return
        v3.set_symbol_set(name)
        for w in QApplication.topLevelWidgets():
            for v in [w] + w.findChildren(QWidget):
                if hasattr(v, "reload_symbols"):
                    try:
                        v.reload_symbols()
                    except Exception:  # noqa: BLE001 -- a view not ready: redrawn at its next frame
                        pass
    for name, a in acts.items():
        a.triggered.connect(lambda _c=False, n=name: pick(n))
    sub.aboutToShow.connect(lambda: acts[v3.symbol_set()].setChecked(True))


def show_maximized(window) -> None:
    """The window maximized on its screen at start. (User, 15 December 2026: the Player opened "maximized" on part of
    a 5120 x 1440 screen only: maximized before its layout settled, it kept its content's size. The screen's work
    area given first, then maximized.)"""
    scr = window.screen() if hasattr(window, "screen") and window.screen() is not None else QApplication.primaryScreen()
    if scr is not None:
        window.setGeometry(scr.availableGeometry())
    window.showMaximized()


def _native_full(window, on: bool, geo) -> bool:
    """Windows: the window's frame taken off (on) or given back in place, its native window kept (no flash); geo, the
    screen's rectangle (Qt's logical pixels). False elsewhere (the caller uses Qt's frameless flag)."""
    import sys
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u32.SetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
    hwnd = wintypes.HWND(int(window.winId()))
    GWL_STYLE, WS_CAPTION, WS_THICKFRAME = -16, 0x00C00000, 0x00040000
    SWP = 0x0020 | 0x0004 | 0x0200 | 0x0010            # FRAMECHANGED, NOZORDER, NOOWNERZORDER, NOACTIVATE
    if on:
        rect = wintypes.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(rect))
        style = u32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        window._native_saved = (style, (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top))
        u32.SetWindowLongPtrW(hwnd, GWL_STYLE, style & ~(WS_CAPTION | WS_THICKFRAME))
        k = window.devicePixelRatioF()
        x, y = round(geo.x() * k), round(geo.y() * k)
        w, h = round(geo.width() * k), round(geo.height() * k) + 1      # (one pixel more: no exclusive mode)
        u32.SetWindowPos(hwnd, None, x, y, w, h, SWP)
        return True
    saved = getattr(window, "_native_saved", None)
    if saved is None:
        return True
    style, (x, y, w, h) = saved
    u32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)
    u32.SetWindowPos(hwnd, None, x, y, w, h, SWP)        # (the window as it was: maximized stays maximized)
    window._native_saved = None
    return True


def install_menu_bar(window: QMainWindow, file_menu: QMenu, about: Callable[[], None],
                     params: Optional[Callable[[], None]] = None,
                     place: Optional[Callable[[QMenuBar], None]] = None) -> QMenuBar:
    """The window's function keys: File (file_menu, filled by the window on aboutToShow), Tools, Help. place: puts the
    bar in the window's left column (user, 13 December 2026: the room above given to the 3D view), else the window's
    menu bar. No page title (user, 13 December 2026: the tool's name, with no action, removed)."""
    bar = QMenuBar()
    file_menu.setTitle("&File")
    file_menu.aboutToShow.connect(lambda: _tidy_file_menu(file_menu))      # (after the window's own filling)
    bar.addMenu(file_menu)
    tools = bar.addMenu("&Tools")
    if params is None:
        def params() -> None:
            from ui.common.params_window import ParamsWindow
            ParamsWindow(window).exec_()
    tools.addAction("Parameters...", params)
    # full screen (user, 13 December 2026): Tools > Full Screen and F11, both ways; back to the window as it was
    full = tools.addAction("Full Screen\tF11")
    full.setCheckable(True)

    # (not showFullScreen: an OpenGL window covering the whole screen is switched by Windows to an exclusive mode
    # where the 3D view went black and the screen with it, user 13 December 2026; a borderless window one pixel
    # taller than the screen instead, as Qt advises for OpenGL windows. On Windows its frame is taken off in place
    # (the window's style), not with Qt's frameless flag: that flag re-creates the window, the desktop or a white
    # frame flashed at each switch, user 13 December 2026)
    def is_full() -> bool:
        return bool(getattr(window, "_full_on", False))

    def set_full(on: bool) -> None:
        if on and not is_full():
            scr = window.screen() if hasattr(window, "screen") else None
            geo = (scr or QApplication.primaryScreen()).geometry()
            if not _native_full(window, True, geo):
                window._windowed = (window.isMaximized(), window.geometry())
                window.setWindowFlag(Qt.FramelessWindowHint, True)
                window.showNormal()
                window.setGeometry(geo.adjusted(0, 0, 0, 1))
                window.show()
            window._full_on = True
        elif not on and is_full():
            window._full_on = False
            if not _native_full(window, False, None):
                was_max, geo = getattr(window, "_windowed", (True, None))
                window.setWindowFlag(Qt.FramelessWindowHint, False)
                if was_max:
                    window.showMaximized()
                else:
                    window.showNormal()
                    if geo is not None:
                        window.setGeometry(geo)
        full.setChecked(is_full())
    full.toggled.connect(set_full)
    tools.aboutToShow.connect(lambda: full.setChecked(is_full()))
    QShortcut(QKeySequence(Qt.Key_F11), window, activated=lambda: set_full(not is_full()),
              context=Qt.ApplicationShortcut)
    fps = tools.addAction("FPS counter")            # (the 3D views' frame rate, off at start: user 13 December 2026)
    fps.setCheckable(True)

    def show_fps(on: bool) -> None:
        try:
            from ui.common import sim_view
            sim_view.FPS_SHOWN[0] = bool(on)
        except ImportError:                          # (a tool without 3D views)
            pass
        for w in QApplication.topLevelWidgets():
            for v in [w] + w.findChildren(QWidget):
                if hasattr(v, "set_fps_visible"):
                    v.set_fps_visible(on)
    fps.toggled.connect(show_fps)
    tools.aboutToShow.connect(lambda: fps.setChecked(_fps_on()))
    _symbol_set_menu(tools)
    helpm = bar.addMenu("&Help")
    helpm.addAction("About...", about)
    QShortcut(QKeySequence("Ctrl+Q"), window, activated=window.close)
    PauseMenu(window, bar)                           # (the keys in the pause menu, Esc: user 13 December 2026)
    if place is not None:
        place(bar)
    return bar


def _fps_on() -> bool:
    try:
        from ui.common import sim_view
        return bool(sim_view.FPS_SHOWN[0])
    except ImportError:                              # (a tool without 3D views)
        return False


def rule_handles(split, view) -> None:
    """The dividing lines drawn by the columns, not by the splitter's handles (user, 13 December 2026: the INFO rule
    stopped short of the handle's line, the left columns' rules met theirs): a column left of the view has its line
    on its right edge, one right of the view on its left edge, so every panel's top rule touches its dividing line;
    the handles stay (to drag) with no line."""
    from . import tokens as T
    split.setStyleSheet("QSplitter::handle { background: %s; border: none; }" % T.SURFACE)
    iv = split.indexOf(view)
    for i in range(split.count()):
        if i == iv:
            continue
        w = split.widget(i)
        name = w.objectName() or f"rule_col_{id(w)}"
        w.setObjectName(name)
        w.setAttribute(Qt.WA_StyledBackground, True)
        side = "right" if i < iv else "left"
        w.setStyleSheet(w.styleSheet() + f" #{name} {{ border: none; border-{side}: 1px solid {T.LINE_2}; }}")


class PauseMenu(QObject):
    """The pause menu (user, 13 December 2026): File / Tools / Help no longer on screen; they are in a box at the
    window's centre, in the look of the 3D view's centre notice (black, a 1 px grey frame), shown and hidden by Esc,
    shown while no file is open. It does not pause the play. A native child window of the main window, raised over
    the 3D view (a separate top-level window showed the view through it). Whether a file is open, and its name: told
    by the window (set_loaded); a window that never told it is read from its title (" - <file>" after the tool's name,
    the former rule: wrong for a title holding " - " of its own, as the mission preparation's "- V<version>")."""

    WIDTH_CHARS = 44

    def __init__(self, window, bar: QMenuBar):
        super().__init__(window)
        from PyQt5.QtWidgets import QFrame, QLabel, QVBoxLayout
        from . import tokens as T
        self.window = window
        box = QFrame(window)
        box.setObjectName("pause_menu")
        box.setAttribute(Qt.WA_NativeWindow)
        box.setAttribute(Qt.WA_StyledBackground, True)
        box.setStyleSheet(f"#pause_menu {{ background: {T.SURFACE}; border: 1px solid {T.LINE_2}; }}")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setStyleSheet(f"color: {T.TEXT_2}; background: transparent;")
        lay.addWidget(self.title)
        bar.setProperty("pause_menu", True)
        bar.setStyleSheet("QMenuBar { border: none; background: transparent; }")
        lay.addWidget(bar, 0, Qt.AlignHCenter)
        self.box, self.bar = box, bar
        self._user_shown: Optional[bool] = None       # (Esc's choice once a file is open)
        self._told = False                            # set_loaded was called: _name says, not the title
        self._name: Optional[str] = None              # the open file's name shown in the title, None: no file
        QShortcut(QKeySequence(Qt.Key_Escape), window, activated=self.toggle, context=Qt.WindowShortcut)
        window.windowTitleChanged.connect(lambda _t: self.refresh())
        window.installEventFilter(self)
        window._pause_menu = self
        self.refresh()

    def set_loaded(self, name: Optional[str]) -> None:
        """The window's file: its name (shown in the box's title), None or "" for no file (WAITING FOR MISSION FILE,
        the box shown)."""
        self._told = True
        self._name = name or None
        self.refresh()

    def loaded(self) -> bool:
        if self._told:
            return self._name is not None
        return " - " in self.window.windowTitle()

    def _file_name(self) -> str:
        if self._told:
            return self._name or ""
        return self.window.windowTitle().split(" - ", 1)[1] if self.loaded() else ""

    def toggle(self) -> None:
        self._user_shown = not self.box.isVisible()
        self.refresh()

    def refresh(self) -> None:
        loaded = self.loaded()
        if not loaded:
            self._user_shown = None
        name = self._file_name() if loaded else ""
        self.title.setText(f"PAUSED - {name}".upper() if loaded else "WAITING FOR MISSION FILE")
        show = (not loaded) if self._user_shown is None else self._user_shown
        if loaded and self._user_shown is None:
            show = False
        self.box.setVisible(show)
        if show:
            self.place()
            self.box.raise_()

    def place(self) -> None:
        fm = self.title.fontMetrics()
        w = max(self.box.sizeHint().width(), fm.horizontalAdvance("M" * self.WIDTH_CHARS) + 24)
        h = self.box.sizeHint().height()
        self.box.setFixedSize(w, h)
        c = self.window.rect().center()
        self.box.move(c.x() - w // 2, c.y() - h // 2)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.window and event.type() in (QEvent.Resize, QEvent.Show) and self.box.isVisible():
            self.place()
            self.box.raise_()
        return False


def set_loaded(window, name: Optional[str]) -> None:
    """The window's pause menu told the open file's name (None: no file); nothing without a pause menu (classic)."""
    menu = getattr(window, "_pause_menu", None)
    if menu is not None:
        menu.set_loaded(name)


def keys_on_column(split, bar: Optional[QMenuBar] = None):
    """The split's first column in a holder that stays shown when the column itself is hidden before a file is
    opened; shown again, the column takes back the width it needs from the view. bar: no longer placed (the function
    keys are in the pause menu since 13 December 2026, install_menu_bar), kept for the callers."""
    from PyQt5.QtWidgets import QVBoxLayout, QWidget
    holder = QWidget()
    lay = QVBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    hidden = split.widget(0).isHidden()
    old = split.replaceWidget(0, holder)
    lay.addWidget(old, 1)
    lay.addStretch(0)                                # (the keys stay on top while the column is hidden)
    old.setHidden(hidden)                            # (the column as it was; the holder always shown)
    holder.setVisible(True)

    def fit(*_a) -> None:                           # shown again: at least the width it needs
        shown = old.isVisibleTo(holder)
        sizes = split.sizes()
        need = holder.sizeHint().width()
        iv = max(range(len(sizes)), key=lambda i: sizes[i]) if sizes else 0   # (the view: the widest)
        if shown and split.isVisible() and iv > 0 and sizes[0] < need < sizes[0] + sizes[iv]:
            sizes[iv] -= need - sizes[0]                     # shown again: at least the width it needs, taken
            sizes[0] = need                                  # from the view
            split.setSizes(sizes)
    holder._keys_fit = _Watch(old, fit)             # (kept alive with the holder)
    fit()
    return holder


def rule(vertical: bool = False):
    """A 1 px dividing line in the rules' grey (tokens.LINE_2): across a column (horizontal) or between two."""
    from PyQt5.QtWidgets import QFrame
    from ui.theme import tokens as tk
    line = QFrame()
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
    line.setStyleSheet(f"QFrame {{ border: none; background: {tk.LINE_2}; }}")
    return line


def column_foot(holder, hint: Optional[str], lines) -> Optional[QLabel]:
    """The foot of the left column, as the Player's (user, 13 December 2026: no status bar; the state and its progress
    bar on one line, a 1 px grey rule above, no file name: it is in the window's title). holder: the column
    (keys_on_column); lines: rows of (widget, stretch). hint: a start hint on its own line until a file is opened;
    None for none (user, 13 December 2026: the start hints removed, the rule just above the remaining lines). Returns
    the hint's label (the window hides it once a file is opened), None without one; a foot with no line at all is not
    built (no rule either)."""
    from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
    if not hint and not lines:
        return None
    line_above = rule()
    foot = QWidget()
    fl = QVBoxLayout(foot)
    fl.setContentsMargins(4, 4, 4, 4)
    fl.setSpacing(2)
    label = None
    if hint:
        label = QLabel(hint)
        label.setWordWrap(True)
        fl.addWidget(label)
    for row in lines:
        line = QHBoxLayout()
        line.setSpacing(6)
        for w, stretch in row:
            if isinstance(w, QLabel):
                w.setWordWrap(False)
                if stretch and hasattr(w, "set_elide"):   # (a long state cut to the column, never widening it:
                    w.set_elide(True)                     # user, 13 December 2026)
            line.addWidget(w, stretch)
        if not any(stretch for _w, stretch in row):
            line.addStretch(1)                       # (an indicator alone: at its text's width)
        fl.addLayout(line)
    holder.layout().addWidget(line_above)
    holder.layout().addWidget(foot)
    return label


class _Watch(QObject):
    """Calls back when the watched widget is shown or hidden."""

    def __init__(self, widget, callback) -> None:
        super().__init__(widget)
        self._cb = callback
        widget.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:
        if event.type() in (QEvent.Show, QEvent.Hide, QEvent.ShowToParent, QEvent.HideToParent):
            self._cb()
        return False


def _caps(widget, on: bool) -> None:
    """The widget's font in capitals (drawn only) or not; nothing when it already is."""
    f = widget.font()
    want = QFont.AllUppercase if on else QFont.MixedCase
    if f.capitalization() != want:
        f.setCapitalization(want)
        widget.setFont(f)


def _standard_size(b) -> None:
    """The standard key (user, 13 December 2026): every push / tool button at the view keys' size (controls.
    std_key_size); a sub-option key (property "sub_key") half its width; a longer legend by half keys. Left alone:
    the buttons inside spin boxes, tab, menu and status bars (indicators), dock titles and file dialogs, the arrows, and those flagged
    "std_skip"."""
    from PyQt5.QtWidgets import (QAbstractSpinBox, QDockWidget, QFileDialog, QPushButton, QStatusBar,
                                 QToolButton)
    from ui.common import controls as uc
    if not isinstance(b, (QPushButton, QToolButton)) or b.property("std_skip"):
        return
    if isinstance(b, QToolButton) and b.arrowType() != Qt.NoArrow:
        return
    p = b.parentWidget()
    while p is not None:
        if isinstance(p, (QAbstractSpinBox, QTabBar, QMenuBar, QDockWidget, QFileDialog, QStatusBar)):
            return
        p = p.parentWidget()
    fm = b.fontMetrics()
    size = uc.std_key_size()
    w = uc.sub_key_w() if b.property("sub_key") else uc.std_width_for(fm, b.text().upper())
    h = round(size.height() * float(b.property("key_height_factor") or 1.0))   # (U1-U2: the "3D view" keys)
    if b.minimumSize() != b.maximumSize() or b.width() != w or b.height() != h:
        b.setFixedSize(w, h)


def dark_title_bar(window) -> None:
    """Windows 10 / 11 (user, 13 December 2026: the windows' title bars black, as the rest of the HMI): the system's
    dark title bar (DWMWA_USE_IMMERSIVE_DARK_MODE), and on Windows 11 a black caption, white caption text and a grey
    border (DWMWA_CAPTION_COLOR / TEXT_COLOR / BORDER_COLOR); nothing elsewhere or when the system refuses."""
    import sys
    if sys.platform != "win32":
        return
    try:
        from ctypes import wintypes
        hwnd = wintypes.HWND(int(window.winId()))

        def put(attr: int, value: int) -> None:
            _dwm_set(hwnd, attr, value)

        def colorref(hex_: str) -> int:                # #rrggbb -> 0x00bbggrr
            r, g, b = int(hex_[1:3], 16), int(hex_[3:5], 16), int(hex_[5:7], 16)
            return r | (g << 8) | (b << 16)
        from . import tokens as T
        put(20, 1)                                     # immersive dark mode (19 on early Windows 10 builds)
        put(19, 1)
        put(35, colorref(T.SURFACE))                   # caption colour (Windows 11)
        put(36, colorref(T.TEXT))                      # caption text
        put(34, colorref(T.LINE_2))                    # border
        window.setProperty("dark_title", True)
    except Exception:
        pass


def _dwm_set(hwnd, attr: int, value: int) -> None:
    """Windows: one DWM attribute of a window (an int value): DwmSetWindowAttribute."""
    import ctypes
    v = ctypes.c_int(value)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, ctypes.c_uint(attr), ctypes.byref(v), ctypes.sizeof(v))


def plain_message_box(box) -> None:
    """A message box as a plain square (user, 13 December 2026): no icon, no title bar, a 1 px frame in the grey of the
    HMI's rules (tokens.LINE_2), square corners on Windows 11; moved by dragging its body. A normal window with its
    title taken off (CustomizeWindowHint without WindowTitleHint), not a frameless one: over the 3D view a frameless
    box showed the view through it (user, 13 December 2026, twice)."""
    from PyQt5.QtGui import QPixmap
    box.setIcon(QMessageBox.NoIcon)
    box.setIconPixmap(QPixmap())
    plain_dialog(box)


def plain_dialog(box) -> None:
    """A dialog as the pause menu and the message boxes (user, 15 December 2026): no title bar, square corners, a 1 px
    frame in tokens.LINE_2 on tokens.SURFACE; moved by dragging its body (plain_message_box's window, any QDialog)."""
    box.setProperty("plain_box", True)
    flags = (box.windowFlags() | Qt.Dialog | Qt.CustomizeWindowHint) & ~Qt.WindowTitleHint & \
        ~Qt.WindowSystemMenuHint & ~Qt.WindowCloseButtonHint & ~Qt.WindowContextHelpButtonHint
    box.setWindowFlags(flags & ~Qt.FramelessWindowHint)
    box.setAttribute(Qt.WA_StyledBackground, True)
    box.setAutoFillBackground(True)


def _plain_box_frame(box) -> None:
    """Windows 11: the box's border in the rules' grey, square corners (once shown: its window exists)."""
    import sys
    if sys.platform != "win32":
        return
    try:
        from ctypes import wintypes
        from PyQt5.QtGui import QColor
        from . import tokens as T
        hwnd = wintypes.HWND(int(box.winId()))
        c = QColor(T.LINE_2)
        for attr, val in ((33, 1), (34, c.red() | (c.green() << 8) | (c.blue() << 16))):   # corner, border colour
            _dwm_set(hwnd, attr, val)
    except Exception:
        pass


def _paint_plain_box(box) -> None:
    """A plain box's background (tokens.SURFACE) and its 1 px frame (tokens.LINE_2), painted by hand."""
    from PyQt5.QtGui import QColor, QPainter
    from . import tokens as T
    p = QPainter(box)
    r = box.rect()
    p.fillRect(r, QColor(T.SURFACE))
    p.setPen(QColor(T.LINE_2))
    p.drawRect(r.adjusted(0, 0, -1, -1))
    p.end()


def _drag_box(box, event) -> bool:
    """A frameless box moved by its body (left button)."""
    et = event.type()
    if et == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
        box._drag_at = event.globalPos() - box.frameGeometry().topLeft()
    elif et == QEvent.MouseMove and getattr(box, "_drag_at", None) is not None and event.buttons() & Qt.LeftButton:
        box.move(event.globalPos() - box._drag_at)
        return True
    elif et == QEvent.MouseButtonRelease:
        box._drag_at = None
    return False


_MOUSE_EVENTS = frozenset((QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.MouseButtonRelease))
_LEGEND_EVENTS = frozenset((QEvent.Paint, QEvent.Show, QEvent.Resize)) | _MOUSE_EVENTS
_POLISHED = "legends_polished"                       # (property: polish() done on this widget)


def polish(obj) -> None:
    """The look set once when a widget is polished (the first time only: a style sheet set later polishes the widget
    again, a size the code set since is then kept, as with the former Polish event): a message box made plain (no
    icon, no title bar, a square grey frame: user 13 December 2026), the keys' legends in capitals and at the standard
    size, the tab / menu bars' and headers' in capitals, group box and section titles in capitals. Called by the
    application's proxy style (ui/theme/__init__._style, Style.polish); Legends(polish=True) calls it at the Polish
    event instead."""
    if obj.property(_POLISHED):
        return
    obj.setProperty(_POLISHED, True)
    if isinstance(obj, QMessageBox) and not obj.property("plain_box"):
        plain_message_box(obj)
    _legend(obj, QEvent.Polish)


def _legend(obj, et) -> None:
    """A key's legend in capitals (and at the standard size when polished or shown), a tab / menu bar's or a header's
    in capitals (polished), a group box's or a section title's text in capitals."""
    if isinstance(obj, QAbstractButton) and not isinstance(obj, (QCheckBox, QRadioButton)):
        _caps(obj, not any(c.isdigit() for c in obj.text()))
        if et in (QEvent.Polish, QEvent.Show):          # (again when shown: a size the code set since)
            _standard_size(obj)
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


class Legends(QObject):
    """Group box titles and section titles (QLabel named "section_title") drawn in capitals, the trailing colon
    dropped: set when the widget is polished (polish()), and again before a paint if the code changed the title since.
    The keys' legends (buttons, tabs, menu bar, column heads) in capitals by their font (module docstring). The plain
    boxes painted and dragged, every window's title bar dark. An application-wide filter: every event of every object
    passes here, so the event's type is tested first (the few it acts on). polish: True, the Polish event handled here
    too (polish()); False when the application's proxy style calls polish() (ui/theme/__init__._style)."""

    def __init__(self, parent=None, polish: bool = True) -> None:
        super().__init__(parent)
        self._events = _LEGEND_EVENTS | {QEvent.Polish} if polish else _LEGEND_EVENTS

    def eventFilter(self, obj, event) -> bool:
        et = event.type()
        if et not in self._events:
            return False
        if et in _MOUSE_EVENTS:                      # (only a plain box's own body: dragged)
            return _drag_box(obj, event) if obj.property("plain_box") else False
        if et == QEvent.Polish:
            if isinstance(obj, QWidget):
                polish(obj)
            return False
        if obj.property("plain_box"):
            if et == QEvent.Paint:                  # its own background and frame, whatever the style (user, 13 Dec
                _paint_plain_box(obj)               # 2026: the 3D view showed through the box)
                return True
            if et in (QEvent.Show, QEvent.Resize):  # (the whole box again once laid out at its final size)
                obj.update()
            if et == QEvent.Show:
                obj.setProperty("dark_title", True)  # (no title bar to darken)
                _plain_box_frame(obj)
        if et == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow() and not obj.property("dark_title"):
            dark_title_bar(obj)                     # (every window and dialog: user 13 December 2026)
        if et in (QEvent.Paint, QEvent.Show):
            _legend(obj, et)
        return False
