#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
THEME -- the look of the three tools' windows (Scenario Editor, Radar Mission Preparation, Radar Mission Player): the
rationalised look (Documentation/game_ui/Rationalised_UI_spec.md) or the former one ("classic"), chosen at start:

  RADAR_THEME=classic          (environment variable)  the former look, nothing changed
  --classic-ui                 (on the command line)   the same; taken out of sys.argv before the tool reads it
  otherwise                    the rationalised look

  chart(key), mark(colour)  the charts' frame colours and their data colours as drawn (user 9.2-2)
  apply(app)        the palette, the fonts, the stylesheet, the switches' colours and shape, the legends in
                    capitals; nothing in the classic look. Called by each tool right after its QApplication.
  rationalised()    True in the rationalised look (the windows add their menu bar, etc.)
  pick(classic, key)  an inline style of the code: the former one in the classic look, its rationalised
                    counterpart (INLINE[key]) else; the few inline styles of the tools go through it, so both
                    looks stay available from one code.

The 3D views' colours (bodies, tracks, identities, beams, volumes, background) are not the theme's: they never change.
"""
from __future__ import annotations

import os
import sys

from . import tokens as T

_ARG = "--classic-ui"
CLASSIC = os.environ.get("RADAR_THEME", "").strip().lower() == "classic" or _ARG in sys.argv
if _ARG in sys.argv:                               # (the tools read sys.argv[1] as a file)
    sys.argv[:] = [a for a in sys.argv if a != _ARG]

# the tools' inline styles, mission look (the classic ones stay where they are written)
_KEY = ", ".join(f'"{f}"' for f in T.FONT_KEY)
INLINE = {
    "header": f"#header {{background: {T.BAND}; border-bottom: 1px solid {T.LINE}}}",
    "mode_tabs": "",                                       # (the application's sheet styles the tabs as page keys)
    "primary": (f"QToolButton {{background: {T.SELECT_FILL}; color: {T.TEXT}; border: 1px solid {T.SELECT};"
                f" border-radius: 0; padding: 3px 12px; font-family: {_KEY}}}"
                f" QToolButton:hover {{background: {T.SELECT_HOVER}}}"
                f" QToolButton:disabled {{background: {T.DISPLAY}; color: {T.TEXT_3}; border-color: {T.LINE}}}"
                f" QToolButton::menu-button {{border-left: 1px solid {T.SELECT}; width: 18px}}"),
    "danger": (f"QPushButton {{background: {T.DISPLAY}; color: {T.WARNING}; border: 1px solid {T.WARNING};"
               f" border-radius: 0; padding: 2px 10px}}"
               f" QPushButton:hover {{background: {T.WARNING_FILL}}}"
               f" QPushButton:disabled {{color: {T.TEXT_3}; border-color: {T.LINE}}}"),
    "warning_banner": (f"background: {T.WARNING_FILL}; color: {T.WARNING}; border: 1px solid {T.WARNING};"
                       f" font-family: {_KEY}; padding: 6px;"),
    "invalid_field": f"background: {T.WARNING_FILL}; border: 1px solid {T.WARNING};",
    "note": f"color: {T.TEXT_2}",
    # (an annunciator lit in the status band: its colour, its frame)
    "valid": f"color: {T.SELECT}; border: 1px solid {T.SELECT}; background: {T.FIELD};",
    "invalid": f"color: {T.WARNING}; border: 1px solid {T.WARNING}; background: {T.WARNING_FILL};",
}


def rationalised() -> bool:
    return not CLASSIC


def pick(classic: str, key: str) -> str:
    """The inline style `classic` in the classic look, INLINE[key] in the rationalised one."""
    return classic if CLASSIC else INLINE[key]


def chart(key: str):
    """A colour of the charts' frame (paper, ink, grid...): their former light paper in the classic look, the
    display's black else (user 9.2-2). CLASSIC_CHART holds the former values."""
    return CLASSIC_CHART[key] if CLASSIC else T.CHART[key]


def mark(colour: str) -> str:
    """A data colour of a chart as drawn: itself, or in the mission look its lighter twin when it falls under 3:1 on
    the black (tokens.CHART_MARKS)."""
    return colour if CLASSIC else T.CHART_MARKS.get(colour, colour)


CLASSIC_CHART = {"paper": "#ffffff", "ink": "#222222", "label": "#000000", "muted": "#777777", "axis": "#555555",
                 "grid": "#e4e4e4", "row_line": "#dddddd", "ceiling": "#999999", "cursor": "#000000",
                 "band_empty": "#eeeeee", "covered": (255, 90), "hatch": "#555555"}


def tint_text() -> str:
    """The text of a tinted value box: unchanged in the classic look, the values' light grey else (green on a tint
    of red or orange would not read)."""
    return "" if CLASSIC else f"color: {T.TEXT};"


def tint_base() -> tuple:
    """(r, g, b) a tinted box is mixed over: white in the classic look, the value boxes' black else."""
    return (255, 255, 255) if CLASSIC else T.rgb(T.FIELD)


def _load_fonts() -> None:
    """The prototype's font files (assets/fonts/) registered with Qt."""
    import glob
    import os
    from PyQt5.QtGui import QFontDatabase
    from .vtk_font import FONT_DIR
    for f in sorted(glob.glob(os.path.join(FONT_DIR, "*.ttf"))):
        QFontDatabase.addApplicationFont(f)


def _font_family(candidates) -> str:
    from PyQt5.QtGui import QFontDatabase
    have = set(QFontDatabase().families())
    return next((f for f in candidates if f in have), candidates[-1])


def _palette():
    from PyQt5.QtGui import QColor, QPalette
    pal = QPalette()
    roles = {
        QPalette.Window: T.BG_1, QPalette.WindowText: T.TEXT, QPalette.Base: T.FIELD,
        QPalette.AlternateBase: T.FIELD_ALT, QPalette.ToolTipBase: T.BG_0, QPalette.ToolTipText: T.TEXT,
        QPalette.Text: T.TEXT, QPalette.Button: T.BG_3, QPalette.ButtonText: T.TEXT, QPalette.BrightText: T.WARNING,
        QPalette.Highlight: T.SELECT_FILL, QPalette.HighlightedText: T.TEXT, QPalette.Link: T.FOCUS,
        QPalette.Light: T.LINE_2, QPalette.Midlight: T.BG_4, QPalette.Mid: T.LINE, QPalette.Dark: T.BG_0,
        QPalette.Shadow: "#000000", QPalette.PlaceholderText: T.TEXT_3,
    }
    for role, colour in roles.items():
        pal.setColor(role, QColor(colour))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.HighlightedText):
        pal.setColor(QPalette.Disabled, role, QColor(T.TEXT_3))
    pal.setColor(QPalette.Disabled, QPalette.Base, QColor(T.BG_1))
    pal.setColor(QPalette.Disabled, QPalette.Button, QColor(T.BG_2))
    return pal


_look_applied = False                                # apply() ran in the rationalised look (look_applied)


def look_applied() -> bool:
    """True once apply() has put the rationalised look on the application (never in the classic look): the explicit
    look accessor of the 3D views' options panel (ui/common/view3d.mission_look; audit 3, 17 December 2026: apply()
    set view3d's module values before)."""
    return _look_applied


def apply(app) -> None:
    """The rationalised look on the application (nothing in the classic look). Before the first window is built."""
    if CLASSIC:
        return
    from . import chrome, vtk_font
    _load_fonts()
    vtk_font.install()                              # the 3D views' texts too (user, 13 December 2026)
    app.setStyle(_style())                          # Fusion: draws from the palette (the native style ignores most of it)
    app.setPalette(_palette())
    global _hmi
    _hmi = _stored_hmi()                            # (HMI SIZE, kept between sessions: user 13 December 2026)
    _set_fonts(app)
    from ui.common import controls as uc             # the switches
    uc.Toggle.OFF_COLOR = _qcolor(T.TOGGLE_OFF)     # (on: the view's colour, as before -- user 9.2-1)
    uc.Toggle.SQUARE = True                         # a square track and knob, as the soft keys
    global _look_applied                            # the 3D views' options panel in the mission look (view3d.mission_look:
    _look_applied = True                            # no box round a pair, the columns of keys close together and flush
    #   with the titles, "UI SIZE" one key; user, 13 December 2026)
    uc.Toggle.BUTTON = True                         # coloured keys, as Truth / Radar / Both (user, 13 December 2026)
    app._legends = chrome.Legends(app, polish=False)
    app.installEventFilter(app._legends)


# ---- HMI SIZE (user, 13 December 2026): the whole HMI but the 3D view at one scale -- the application's font and
# sheet, every standard key and fixed-size widget, the RADAR STATUS panels, the columns' widths; applied live. The 3D
# view's own texts (VTK, tokens.VIEW_TEXT_PX) and its TAC DISP SIZE (view3d.UiSize) do not change with it.
HMI_SCALES = (0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0)
_hmi = 1.0
_hmi_fits: list = []                                 # [(weak reference to a widget, fit(widget))]
_fitting = False                                     # set_hmi_scale is calling the fits
_SETTINGS = ("C44", "Radar HMI")                     # (QSettings, as the mission preparation's own)


def hmi_scale() -> float:
    """The HMI's scale (1.0 in the classic look: HMI SIZE is the rationalised look's only)."""
    return 1.0 if CLASSIC else _hmi


def _stored_hmi() -> float:
    try:
        from PyQt5.QtCore import QSettings
        v = float(QSettings(*_SETTINGS).value("hmi_scale", 1.0))
    except (TypeError, ValueError):
        v = 1.0
    return min(HMI_SCALES, key=lambda x: abs(x - v))


def _set_fonts(app) -> None:
    from PyQt5.QtGui import QFont
    from ui.common import controls as uc
    from . import qss
    font = QFont(_font_family(T.FONT_UI))
    font.setPointSizeF(T.FONT_PT * _hmi)
    app.setFont(font)
    uc.std_key_changed()                            # (the standard key measured again at the new font)
    app.setStyleSheet(qss.stylesheet(_hmi))


def on_hmi(widget, fit) -> None:
    """fit(widget) called again each time the HMI's size changes (a size the code fixed at build from the standard
    key or the font); called once now too."""
    import weakref
    fit(widget)
    if not _fitting:                                 # (the widgets gone: their fits too; not while set_hmi_scale walks
        _hmi_fits[:] = [(ref, f) for ref, f in _hmi_fits if ref() is not None]   # the list)
    _hmi_fits.append((weakref.ref(widget), fit))


def set_hmi_scale(scale: float) -> None:
    """The HMI at this scale, live: the font and the sheet, then every key of every window at the standard size,
    then the sizes registered with on_hmi (the columns' fits last). Kept for the next session."""
    global _hmi
    if CLASSIC:
        return
    from PyQt5.QtCore import QSettings
    from PyQt5.QtWidgets import QAbstractButton, QApplication, QCheckBox, QRadioButton
    from ui.common import controls as uc
    from . import chrome
    app = QApplication.instance()
    _hmi = min(HMI_SCALES, key=lambda x: abs(x - scale))
    QSettings(*_SETTINGS).setValue("hmi_scale", _hmi)
    _set_fonts(app)
    for top in app.topLevelWidgets():
        for w in [top] + top.findChildren(QAbstractButton):
            if isinstance(w, uc.Toggle):
                if w.BUTTON:
                    k = uc.std_key_size()
                    w.setFixedSize(k.width() * (2 if w.main_pair else 1), k.height())
            elif isinstance(w, QAbstractButton) and not isinstance(w, (QCheckBox, QRadioButton)):
                chrome._standard_size(w)
    global _fitting
    alive = []
    _fitting = True
    try:
        for ref, fit in _hmi_fits:
            w = ref()
            if w is None:
                continue
            try:
                fit(w)
            except RuntimeError:                     # (its Qt object deleted)
                continue
            alive.append((ref, fit))
    finally:
        _fitting = False
    _hmi_fits[:] = alive


def _style():
    """Fusion, its media icons (play, pause, ...) redrawn in the text colour: its own are black, lost on a dark button."""
    from PyQt5.QtCore import QPointF, QRectF, Qt
    from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap, QPolygonF
    from PyQt5.QtWidgets import QProxyStyle, QStyle, QStyleFactory, QWidget

    def icon(draw) -> QIcon:
        ic = QIcon()
        for colour, mode in ((T.TEXT, QIcon.Normal), (T.TEXT_3, QIcon.Disabled)):
            pm = QPixmap(32, 32)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            draw(p)
            p.end()
            ic.addPixmap(pm, mode)
        return ic

    def tri(p, x0=9.0, x1=25.0):
        p.drawPolygon(QPolygonF([QPointF(x0, 6), QPointF(x1, 16), QPointF(x0, 26)]))

    drawn = {
        QStyle.SP_MediaPlay: lambda p: tri(p),
        QStyle.SP_MediaPause: lambda p: (p.drawRect(QRectF(8, 7, 6, 18)), p.drawRect(QRectF(18, 7, 6, 18))),
        QStyle.SP_MediaStop: lambda p: p.drawRect(QRectF(8, 8, 16, 16)),
        QStyle.SP_MediaSkipForward: lambda p: (tri(p, 7, 21), p.drawRect(QRectF(21, 6, 4, 20))),
        QStyle.SP_MediaSkipBackward: lambda p: (p.drawPolygon(QPolygonF([QPointF(25, 6), QPointF(11, 16),
                                                                         QPointF(25, 26)])),
                                                p.drawRect(QRectF(7, 6, 4, 20))),
    }

    class Style(QProxyStyle):
        def standardIcon(self, which, option=None, widget=None):
            if which in drawn:
                if which not in self._cache:
                    self._cache[which] = icon(drawn[which])
                return self._cache[which]
            return super().standardIcon(which, option, widget)

        def polish(self, arg):
            out = super().polish(arg)              # (the QWidget, QApplication and QPalette overloads)
            if isinstance(arg, QWidget):
                from . import chrome
                chrome.polish(arg)                 # the look set at polish time (no longer in the app-wide filter)
            return out

    st = Style(QStyleFactory.create("Fusion"))
    st._cache = {}
    return st


def _qcolor(c: str):
    from PyQt5.QtGui import QColor
    return QColor(c)
