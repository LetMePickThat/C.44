#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QSS -- the Qt stylesheet of the rationalised look, built from tokens.py, and the small images it needs (the arrows of
the combos and spin boxes, the check mark), drawn at start into cache/ui/theme/ (no image file kept in git, no SVG
plugin needed). One control set (Rationalised_UI_spec.md section 5):

  button        raised grey, 1 px border, square corners; hover lighter; pressed darker; checked green (SELECT)
  primary       role="primary" (the window's main action): green fill, green border, bold
  danger        role="danger" (Remove, Delete): red text and border on the panel colour, filled red on hover
  value box     black (FIELD), monospace, grey border; cyan border while it has the focus
  combo         a value box with its arrow
  check box     a black square; filled green when checked (an annunciator lit)
  switch        ui/suite/controls.Toggle, its colours set by theme.apply (not by this sheet)
  group box     a thin frame, its title a legend in capitals (uppercased by chrome.Legends)
  tabs          flat; the selected one lit by a green line on top
  menus         a menu bar on BG_0; menus on BG_2, the item under the pointer green-filled
"""
from __future__ import annotations

import os

from . import tokens as T


def _images() -> dict:
    """{name: path} of the images the sheet uses, drawn once into cache/ui/theme/."""
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
    from infra.paths import cache_path

    out = {}

    def save(name: str, draw) -> None:
        path = cache_path("ui", "theme", f"{name}.png")
        pm = QPixmap(24, 24)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        draw(p)
        p.end()
        pm.save(path)
        out[name] = path.replace("\\", "/")

    def arrow(colour: str, up: bool, right: bool = False):
        def draw(p):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            pts = [QPointF(9, 5), QPointF(9, 19), QPointF(17, 12)] if right else \
                [QPointF(5, 15), QPointF(19, 15), QPointF(12, 7)] if up else \
                [QPointF(5, 9), QPointF(19, 9), QPointF(12, 17)]
            p.drawPolygon(QPolygonF(pts))
        return draw

    def check(p):
        pen = QPen(QColor(T.FIELD), 3.2)
        pen.setCapStyle(Qt.SquareCap)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 7)]))

    save("down", arrow(T.TEXT_2, False))
    save("down_off", arrow(T.TEXT_3, False))
    save("up", arrow(T.TEXT_2, True))
    save("up_off", arrow(T.TEXT_3, True))
    save("right", arrow(T.TEXT_2, False, right=True))
    save("check", check)
    return out


def stylesheet() -> str:
    img = _images()
    ui = ", ".join(f'"{f}"' for f in T.FONT_UI)
    mono = ", ".join(f'"{f}"' for f in T.FONT_MONO)
    h, r = T.CONTROL_H, T.RADIUS
    return f"""
/* ---------------------------------------------------------------- base */
QWidget {{ color: {T.TEXT}; selection-background-color: {T.SELECT_FILL}; selection-color: {T.TEXT}; }}
QMainWindow, QDialog {{ background: {T.BG_1}; }}
QToolTip {{ background: {T.BG_0}; color: {T.TEXT}; border: 1px solid {T.LINE_2}; padding: 4px 6px; }}
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled {{ color: {T.TEXT_3}; }}
QLabel#section_title {{ color: {T.TEXT_2}; font-size: {T.LEGEND_PT}pt; font-weight: 600; letter-spacing: 1px;
    padding-top: 4px; }}

/* ---------------------------------------------------------------- menus */
QMenuBar {{ background: {T.BG_0}; border-bottom: 1px solid {T.LINE}; padding: 1px 2px; }}
QMenuBar::item {{ background: transparent; padding: 4px 10px; color: {T.TEXT}; }}
QMenuBar::item:selected {{ background: {T.BG_3}; }}
QMenuBar::item:pressed {{ background: {T.SELECT_FILL}; color: {T.TEXT}; }}
QMenu {{ background: {T.BG_2}; border: 1px solid {T.LINE_2}; padding: 3px 0; }}
QMenu::item {{ padding: 5px 28px 5px 26px; }}
QMenu::item:selected {{ background: {T.SELECT_FILL}; color: {T.TEXT}; }}
QMenu::item:disabled {{ color: {T.TEXT_3}; }}
QMenu::item:selected:disabled {{ background: transparent; }}
QMenu::separator {{ height: 1px; background: {T.LINE}; margin: 3px 8px; }}
QMenu::section {{ color: {T.TEXT_2}; padding: 4px 10px; font-size: {T.LEGEND_PT}pt; }}
QMenu::right-arrow {{ image: url({img['right']}); width: 12px; height: 12px; }}
QMenu::icon {{ padding-left: 6px; }}

/* ---------------------------------------------------------------- buttons */
QPushButton, QToolButton {{ background: {T.BG_3}; color: {T.TEXT}; border: 1px solid {T.LINE_2};
    border-radius: {r}px; padding: 2px {T.PAD_X}px; min-height: {h - 6}px; }}
QToolButton[autoRaise="true"] {{ background: transparent; border-color: transparent; }}
QPushButton:hover, QToolButton:hover {{ background: {T.BG_4}; border-color: {T.TEXT_2}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {T.BG_0}; }}
QPushButton:checked, QToolButton:checked {{ background: {T.SELECT_FILL}; border-color: {T.SELECT}; color: {T.TEXT}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {T.FOCUS}; }}
QPushButton:disabled, QToolButton:disabled {{ background: {T.BG_2}; color: {T.TEXT_3}; border-color: {T.LINE}; }}
QPushButton:default {{ border-color: {T.SELECT}; }}
QPushButton[role="primary"], QToolButton[role="primary"] {{ background: {T.SELECT_FILL}; border: 1px solid {T.SELECT};
    color: {T.TEXT}; font-weight: 600; }}
QPushButton[role="primary"]:hover, QToolButton[role="primary"]:hover {{ background: {T.SELECT_HOVER}; }}
QPushButton[role="primary"]:disabled, QToolButton[role="primary"]:disabled {{ background: {T.BG_2};
    border-color: {T.LINE}; color: {T.TEXT_3}; }}
QPushButton[role="danger"], QToolButton[role="danger"] {{ background: {T.BG_2}; border: 1px solid {T.WARNING};
    color: {T.WARNING}; }}
QPushButton[role="danger"]:hover, QToolButton[role="danger"]:hover {{ background: {T.WARNING_FILL}; }}
QPushButton[role="danger"]:disabled, QToolButton[role="danger"]:disabled {{ border-color: {T.LINE};
    color: {T.TEXT_3}; background: {T.BG_2}; }}
QToolButton::menu-indicator {{ image: url({img['down']}); width: 10px; height: 10px;
    subcontrol-position: right center; subcontrol-origin: padding; right: 2px; }}
QToolButton[popupMode="1"] {{ padding-right: 18px; }}
QToolButton::menu-button {{ border: none; border-left: 1px solid {T.LINE_2}; width: 16px; }}
QToolButton::menu-arrow {{ image: url({img['down']}); width: 10px; height: 10px; }}

/* ---------------------------------------------------------------- value boxes */
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{ background: {T.FIELD}; color: {T.TEXT};
    border: 1px solid {T.LINE_2}; border-radius: {r}px; }}
QLineEdit, QAbstractSpinBox {{ font-family: {mono}; padding: 1px 4px; min-height: {h - 6}px; }}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {T.FOCUS}; }}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{ color: {T.TEXT_3}; border-color: {T.LINE};
    background: {T.BG_1}; }}
QLineEdit:read-only {{ background: {T.BG_1}; }}
QAbstractSpinBox {{ padding-right: 16px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 15px;
    background: {T.BG_3}; border-left: 1px solid {T.LINE_2}; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: {r}px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: {r}px; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {T.BG_4}; }}
QAbstractSpinBox::up-arrow {{ image: url({img['up']}); width: 9px; height: 9px; }}
QAbstractSpinBox::down-arrow {{ image: url({img['down']}); width: 9px; height: 9px; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: url({img['up_off']}); }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: url({img['down_off']}); }}
QComboBox {{ padding: 1px 20px 1px 6px; min-height: {h - 6}px; }}
QComboBox:hover {{ border-color: {T.TEXT_2}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 18px;
    border-left: 1px solid {T.LINE}; }}
QComboBox::down-arrow {{ image: url({img['down']}); width: 10px; height: 10px; }}
QComboBox::down-arrow:disabled {{ image: url({img['down_off']}); }}
QComboBox QAbstractItemView {{ background: {T.BG_2}; border: 1px solid {T.LINE_2};
    selection-background-color: {T.SELECT_FILL}; outline: 0; }}

/* ---------------------------------------------------------------- check boxes, radio buttons */
QCheckBox, QRadioButton {{ spacing: 6px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 12px; height: 12px; background: {T.FIELD};
    border: 1px solid {T.LINE_2}; }}
QCheckBox::indicator {{ border-radius: 1px; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {T.TEXT_2}; }}
QCheckBox::indicator:focus {{ border-color: {T.FOCUS}; }}
QCheckBox::indicator:checked {{ background: {T.SELECT}; border-color: {T.SELECT}; image: url({img['check']}); }}
QRadioButton::indicator:checked {{ background: {T.SELECT}; border: 3px solid {T.FIELD};
    outline: 1px solid {T.SELECT}; }}
QCheckBox::indicator:disabled {{ background: {T.BG_1}; border-color: {T.LINE}; }}
QCheckBox::indicator:checked:disabled {{ background: {T.TEXT_3}; border-color: {T.TEXT_3}; }}

/* ---------------------------------------------------------------- panels */
QGroupBox {{ background: {T.BG_2}; border: 1px solid {T.LINE}; border-radius: 0; margin-top: 16px;
    padding: 6px 4px 4px 4px; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 6px; top: 1px; padding: 0 2px;
    color: {T.TEXT_2}; font-size: {T.LEGEND_PT}pt; font-weight: 600; }}
QGroupBox QGroupBox {{ background: {T.BG_1}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QSplitter::handle {{ background: {T.BG_0}; }}
QSplitter::handle:horizontal {{ width: 4px; }}
QSplitter::handle:vertical {{ height: 4px; }}
QSplitter::handle:hover {{ background: {T.LINE_2}; }}
QFrame[frameShape="4"], QFrame[frameShape="5"] {{ color: {T.LINE}; }}

/* ---------------------------------------------------------------- lists, tables, trees */
QAbstractItemView {{ background: {T.FIELD}; alternate-background-color: {T.FIELD_ALT}; border: 1px solid {T.LINE};
    gridline-color: {T.LINE}; selection-background-color: {T.SELECT_FILL}; selection-color: {T.TEXT}; outline: 0; }}
QAbstractItemView::item:hover {{ background: {T.BG_3}; }}
QAbstractItemView::item:selected {{ background: {T.SELECT_FILL}; color: {T.TEXT}; }}
QHeaderView {{ background: {T.BG_2}; border: none; }}
QHeaderView::section {{ background: {T.BG_2}; color: {T.TEXT_2}; border: none; border-right: 1px solid {T.LINE};
    border-bottom: 1px solid {T.LINE}; padding: 3px 6px; }}
QTableCornerButton::section {{ background: {T.BG_2}; border: none; }}

/* ---------------------------------------------------------------- tabs */
QTabWidget::pane {{ border: 1px solid {T.LINE}; top: -1px; background: {T.BG_1}; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: {T.BG_0}; color: {T.TEXT_2}; border: 1px solid {T.LINE}; border-bottom: none;
    padding: 5px 16px; margin-right: 2px; border-top: 2px solid transparent; }}
QTabBar::tab:hover:!selected {{ color: {T.TEXT}; background: {T.BG_2}; }}
QTabBar::tab:selected {{ background: {T.BG_1}; color: {T.TEXT}; border-top: 2px solid {T.SELECT}; }}
QTabBar::tab:disabled {{ color: {T.TEXT_3}; }}

/* ---------------------------------------------------------------- bars */
QStatusBar {{ background: {T.BG_0}; color: {T.TEXT_2}; border-top: 1px solid {T.LINE}; }}
QStatusBar::item {{ border: none; border-right: 1px solid {T.LINE}; }}
QStatusBar QLabel {{ color: {T.TEXT_2}; padding: 0 6px; }}
QProgressBar {{ background: {T.FIELD}; border: 1px solid {T.LINE_2}; border-radius: {r}px; color: {T.TEXT};
    text-align: center; min-height: 12px; }}
QProgressBar::chunk {{ background: {T.SELECT_FILL}; border-right: 1px solid {T.SELECT}; }}
QScrollBar:vertical {{ background: {T.BG_1}; width: 11px; margin: 0; border: none; }}
QScrollBar:horizontal {{ background: {T.BG_1}; height: 11px; margin: 0; border: none; }}
QScrollBar::handle {{ background: {T.LINE_2}; border-radius: 0; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:vertical {{ margin: 2px 3px; }}
QScrollBar::handle:horizontal {{ margin: 3px 2px; }}
QScrollBar::handle:hover {{ background: {T.TEXT_2}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QSlider::groove:horizontal {{ height: 4px; background: {T.FIELD}; border: 1px solid {T.LINE_2}; }}
QSlider::sub-page:horizontal {{ background: {T.SELECT_FILL}; border: 1px solid {T.SELECT}; }}
QSlider::handle:horizontal {{ background: {T.TEXT}; border: 1px solid {T.BG_0}; width: 8px; margin: -7px 0;
    border-radius: 1px; }}
QSlider::handle:horizontal:hover {{ background: {T.FOCUS}; }}
QSlider::handle:horizontal:disabled {{ background: {T.TEXT_3}; }}

/* ---------------------------------------------------------------- the window's header line (modes) */
#header {{ background: {T.BG_0}; border-bottom: 1px solid {T.LINE}; }}
QMessageBox QLabel {{ color: {T.TEXT}; }}
"""
