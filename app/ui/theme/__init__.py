#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
THEME -- the look of the three tools' windows (Scenario Editor, Radar Mission Preparation, Radar Mission Player): the
rationalised look (Documentation/game_ui/Rationalised_UI_spec.md) or the former one ("classic"), chosen at start:

  RADAR_THEME=classic          (environment variable)  the former look, nothing changed
  --classic-ui                 (on the command line)   the same; taken out of sys.argv before the tool reads it
  otherwise                    the rationalised look

  apply(app)        the palette, the fonts, the stylesheet, the switches' and overlays' colours, the legends in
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

# the tools' inline styles, rationalised (the classic ones stay where they are written)
INLINE = {
    "header": f"#header {{background: {T.BG_0}; border-bottom: 1px solid {T.LINE}}}",
    "mode_tabs": "",                                       # (the application's sheet styles the tabs)
    "primary": (f"QToolButton {{background: {T.SELECT_FILL}; color: {T.TEXT}; border: 1px solid {T.SELECT};"
                f" border-radius: {T.RADIUS}px; padding: 3px 12px; font-weight: 600}}"
                f" QToolButton:hover {{background: {T.SELECT_HOVER}}}"
                f" QToolButton:disabled {{background: {T.BG_2}; color: {T.TEXT_3}; border-color: {T.LINE}}}"
                f" QToolButton::menu-button {{border-left: 1px solid {T.SELECT}; width: 18px}}"),
    "danger": (f"QPushButton {{background: {T.BG_2}; color: {T.WARNING}; border: 1px solid {T.WARNING};"
               f" border-radius: {T.RADIUS}px; padding: 2px 10px}}"
               f" QPushButton:hover {{background: {T.WARNING_FILL}}}"
               f" QPushButton:disabled {{color: {T.TEXT_3}; border-color: {T.LINE}}}"),
    "caution_banner": (f"background: {T.CAUTION_FILL}; color: {T.CAUTION}; border: 1px solid {T.CAUTION};"
                       f" font-weight: 600; padding: 6px;"),
    "warning_banner": (f"background: {T.WARNING_FILL}; color: {T.WARNING}; border: 1px solid {T.WARNING};"
                       f" font-weight: 600; padding: 6px;"),
    "invalid_field": f"background: {T.WARNING_FILL}; border: 1px solid {T.WARNING};",
    "note": f"color: {T.TEXT_2}",
    "valid": f"color: {T.SELECT}; font-weight: 600;",
    "invalid": f"color: {T.WARNING}; font-weight: 600;",
}


def rationalised() -> bool:
    return not CLASSIC


def pick(classic: str, key: str) -> str:
    """The inline style `classic` in the classic look, INLINE[key] in the rationalised one."""
    return classic if CLASSIC else INLINE[key]


def tint_base() -> tuple:
    """(r, g, b) a tinted box is mixed over: white in the classic look, the value boxes' black else."""
    return (255, 255, 255) if CLASSIC else T.rgb(T.FIELD)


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


def apply(app) -> None:
    """The rationalised look on the application (nothing in the classic look). Before the first window is built."""
    if CLASSIC:
        return
    from PyQt5.QtGui import QFont
    from . import chrome, qss
    app.setStyle(_style())                          # Fusion: draws from the palette (the native style ignores most of it)
    app.setPalette(_palette())
    font = QFont(_font_family(T.FONT_UI))
    font.setPointSizeF(T.FONT_PT)
    app.setFont(font)
    app.setStyleSheet(qss.stylesheet())
    from ui.suite import controls as uc             # the switches and the panels over the 3D views
    uc.Toggle.ON_COLOR, uc.Toggle.OFF_COLOR = _qcolor(T.TOGGLE_ON), _qcolor(T.TOGGLE_OFF)
    uc.OVERLAY_STYLES["dark"] = T.OVERLAY
    app._legends = chrome.Legends(app)
    app.installEventFilter(app._legends)


def _style():
    """Fusion, its media icons (play, pause, ...) redrawn in the text colour: its own are black, lost on a dark button."""
    from PyQt5.QtCore import QPointF, QRectF, Qt
    from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap, QPolygonF
    from PyQt5.QtWidgets import QProxyStyle, QStyle, QStyleFactory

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

    st = Style(QStyleFactory.create("Fusion"))
    st._cache = {}
    return st


def _qcolor(c: str):
    from PyQt5.QtGui import QColor
    return QColor(c)
