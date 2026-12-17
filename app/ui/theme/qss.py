#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QSS -- the Qt stylesheet of the mission-software look (v2), built from tokens.py, and the small images it needs (the
arrows of the combos and spin boxes, the check mark), drawn at start into cache/ui/theme/ (no image file kept in git,
no SVG plugin needed). The rules and the reference image each comes from: Rationalised_UI_spec.md section 11.

  top band      the menu bar as a row of boxed function keys (FILE TOOLS HELP), the tool's page title on its right
                (chrome.install_menu_bar)
  soft key      every push / tool button: flat, square, 1 px frame, legend in capitals (chrome.Legends); engaged:
                green fill; primary (role="primary"): green frame and fill; danger (role="danger"): red frame
  boxed value   black box, light frame, monospace green value; cyan frame while it is typed in
  steppers      the spin boxes' and combos' arrows as bare small triangles in a thin column, no raised button
  check box     a black square lit green when checked (an annunciator)
  switch        ui/common/controls.Toggle: square track in its view's colour (theme.apply sets the shape)
  panel         black, 1 px frame, its title in a grey strip across its top (a page's title band), capitals
  page keys     the RMP's modes (tabs): boxed keys, the page shown green-filled
  tables        black, monospace, column heads in small grey capitals on the band
  status band   the status bar's cells framed (an annunciator strip); their font unchanged (a label's width is
                computed before it joins the bar)
  scroll bars   6 px bars, no arrows, no track
"""
from __future__ import annotations

from . import tokens as T


_IMAGES: dict = {}           # _images()'s result, kept for the process (HMI SIZE builds the sheet again)


def _images() -> dict:
    """{name: path} of the images the sheet uses, drawn once per process into cache/ui/theme/ (again at the next start:
    a changed token shows then)."""
    if _IMAGES:
        return _IMAGES
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
    from infra.paths import cache_path

    out = {}

    def save(name: str, draw) -> None:
        path = cache_path("ui", "theme", f"v2_{name}.png")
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
            pts = [QPointF(8, 5), QPointF(8, 19), QPointF(17, 12)] if right else \
                [QPointF(4, 16), QPointF(20, 16), QPointF(12, 7)] if up else \
                [QPointF(4, 8), QPointF(20, 8), QPointF(12, 17)]
            p.drawPolygon(QPolygonF(pts))
        return draw

    def check(p):
        pen = QPen(QColor(T.FIELD), 3.4)
        pen.setCapStyle(Qt.SquareCap)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 7)]))

    save("down", arrow(T.TEXT_2, False))
    save("down_hi", arrow(T.TEXT, False))
    save("down_off", arrow(T.TEXT_3, False))
    save("up", arrow(T.TEXT_2, True))
    save("up_hi", arrow(T.TEXT, True))
    save("up_off", arrow(T.TEXT_3, True))
    save("right", arrow(T.TEXT_2, False, right=True))
    save("check", check)
    _IMAGES.update(out)
    return _IMAGES


def stylesheet(scale: float = 1.0) -> str:
    """The application's sheet; scale: the HMI's size (HMI SIZE, user 13 December 2026), every point size and every
    length over 1 px multiplied by it (the 1 px frames and rules kept)."""
    sheet = _sheet()
    if abs(scale - 1.0) < 1e-9:
        return sheet
    import re

    def pt(m) -> str:
        return f"{float(m.group(1)) * scale:.2f}pt"

    def px(m) -> str:
        v = int(m.group(2))
        return f"{m.group(1)}{v if v <= 1 else max(1, round(v * scale))}px"
    sheet = re.sub(r"(\d+(?:\.\d+)?)pt\b", pt, sheet)
    return re.sub(r"(-?)(\d+)px\b", px, sheet)


def _sheet() -> str:
    img = _images()
    key = ", ".join(f'"{f}"' for f in T.FONT_KEY)
    mono = ", ".join(f'"{f}"' for f in T.FONT_MONO)
    h, r = T.CONTROL_H, T.RADIUS
    return f"""
/* ---------------------------------------------------------------- base */
QWidget {{ color: {T.TEXT}; selection-background-color: {T.SELECT_FILL}; selection-color: {T.TEXT}; }}
QMainWindow, QDialog {{ background: {T.BEZEL}; }}
QToolTip {{ background: {T.FIELD}; color: {T.TEXT}; border: 1px solid {T.LINE_2}; padding: 4px 6px;
    font-family: {mono}; }}
QLabel {{ color: {T.TEXT}; }}
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled {{ color: {T.TEXT_3}; }}
QLabel#section_title {{ color: {T.TEXT_2}; font-family: {key}; font-size: {T.LEGEND_PT}pt; letter-spacing: 1px;
    font-weight: normal; padding-top: 6px; }}

/* ---------------------------------------------------------------- top band: the function keys (menu bar) */
QMenuBar {{ background: {T.BAND}; border-bottom: 1px solid {T.LINE_2}; padding: 3px 4px; spacing: 4px;
    font-family: {key}; font-size: {T.KEY_PT}pt; }}
QMenuBar::item {{ background: {T.KEY}; color: {T.TEXT}; border: 1px solid {T.LINE_2}; padding: 3px 22px;
    min-width: 40px; }}
QMenuBar::item:selected {{ background: {T.KEY_HOVER}; border-color: {T.TEXT_2}; }}
QMenuBar::item:pressed {{ background: {T.SELECT_FILL}; border-color: {T.SELECT}; }}

/* ---------------------------------------------------------------- menus: a framed page */
QMenu {{ background: {T.DISPLAY}; border: 1px solid {T.LINE_2}; padding: 2px 0; font-family: {mono};
    font-size: {T.MONO_PT}pt; }}
QMenu::item {{ padding: 5px 28px 5px 22px; color: {T.TEXT}; border: 1px solid transparent; }}
QMenu::item:selected {{ background: {T.SELECT_FILL}; border-color: {T.SELECT}; color: {T.TEXT}; }}
QMenu::item:disabled {{ color: {T.TEXT_3}; }}
QMenu::item:selected:disabled {{ background: transparent; border-color: transparent; }}
QMenu::separator {{ height: 1px; background: {T.LINE}; margin: 3px 0; }}
QMenu::section {{ color: {T.TEXT_2}; background: {T.BAND}; padding: 3px 10px; font-family: {key}; }}
QMenu::right-arrow {{ image: url({img['right']}); width: 12px; height: 12px; }}
QMenu::indicator {{ width: 10px; height: 10px; left: 6px; background: {T.FIELD}; border: 1px solid {T.LINE_2}; }}
QMenu::indicator:checked {{ background: {T.SELECT}; border-color: {T.SELECT}; }}
QMenu::icon {{ padding-left: 6px; }}

/* ---------------------------------------------------------------- soft keys */
QPushButton, QToolButton {{ background: {T.KEY}; color: {T.TEXT}; border: 1px solid {T.LINE_2};
    border-radius: {r}px; padding: 2px {T.PAD_X}px; min-height: {h - 6}px; font-family: {key};
    font-size: {T.KEY_PT}pt; }}
QToolButton[autoRaise="true"] {{ background: transparent; border-color: transparent; }}
QPushButton:hover, QToolButton:hover {{ background: {T.KEY_HOVER}; border-color: {T.TEXT_2}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {T.FIELD}; }}
QPushButton:checked, QToolButton:checked {{ background: {T.SELECT_FILL}; border-color: {T.SELECT}; color: {T.TEXT}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {T.FOCUS}; }}
QPushButton:disabled, QToolButton:disabled {{ background: {T.DISPLAY}; color: {T.TEXT_3}; border-color: {T.LINE}; }}
QPushButton:default {{ border-color: {T.SELECT}; }}
QPushButton[role="primary"], QToolButton[role="primary"] {{ background: {T.SELECT_FILL}; border: 1px solid {T.SELECT};
    color: {T.TEXT}; }}
QPushButton[role="primary"]:hover, QToolButton[role="primary"]:hover {{ background: {T.SELECT_HOVER}; }}
QPushButton[role="primary"]:disabled, QToolButton[role="primary"]:disabled {{ background: {T.DISPLAY};
    border-color: {T.LINE}; color: {T.TEXT_3}; }}
QPushButton[role="danger"], QToolButton[role="danger"] {{ background: {T.DISPLAY}; border: 1px solid {T.WARNING};
    color: {T.WARNING}; }}
QPushButton[role="danger"]:hover, QToolButton[role="danger"]:hover {{ background: {T.WARNING_FILL}; }}
QPushButton[role="danger"]:disabled, QToolButton[role="danger"]:disabled {{ border-color: {T.LINE};
    color: {T.TEXT_3}; background: {T.DISPLAY}; }}
QToolButton::menu-indicator {{ image: url({img['down']}); width: 9px; height: 9px;
    subcontrol-position: right center; subcontrol-origin: padding; right: 2px; }}
QToolButton[popupMode="1"] {{ padding-right: 18px; }}
QToolButton::menu-button {{ border: none; border-left: 1px solid {T.LINE_2}; width: 16px; }}
QToolButton::menu-arrow {{ image: url({img['down']}); width: 9px; height: 9px; }}

/* ---------------------------------------------------------------- boxed values */
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{ background: transparent; color: {T.TEXT};
    border: none; border-bottom: 1px solid {T.LINE_2}; border-radius: 0; font-family: {mono};
    font-size: {T.MONO_PT}pt; }}
QLineEdit, QAbstractSpinBox {{ color: {T.DATA}; padding: 1px 4px; min-height: {h - 6}px; }}
QPlainTextEdit, QTextEdit {{ border: none; }}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus {{ border-bottom: 1px solid {T.FOCUS}; }}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{ color: {T.TEXT_3};
    border-bottom: 1px solid {T.LINE}; }}
QLineEdit:read-only {{ color: {T.TEXT}; border-bottom: 1px solid transparent; }}
QAbstractSpinBox {{ padding-right: 13px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 12px;
    background: transparent; border: none; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; }}
QAbstractSpinBox::up-arrow {{ image: url({img['up']}); width: 8px; height: 8px; }}
QAbstractSpinBox::down-arrow {{ image: url({img['down']}); width: 8px; height: 8px; }}
QAbstractSpinBox::up-arrow:hover {{ image: url({img['up_hi']}); }}
QAbstractSpinBox::down-arrow:hover {{ image: url({img['down_hi']}); }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: url({img['up_off']}); }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: url({img['down_off']}); }}
QComboBox {{ padding: 1px 18px 1px 6px; min-height: {h - 6}px; }}
QComboBox:hover {{ border-bottom: 1px solid {T.TEXT_2}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 16px;
    border: none; }}
QComboBox::down-arrow {{ image: url({img['down']}); width: 9px; height: 9px; }}
QComboBox::down-arrow:hover {{ image: url({img['down_hi']}); }}
QComboBox::down-arrow:disabled {{ image: url({img['down_off']}); }}
QComboBox QAbstractItemView {{ background: {T.DISPLAY}; border: 1px solid {T.LINE_2};
    selection-background-color: {T.SELECT_FILL}; outline: 0; }}

/* ---------------------------------------------------------------- check boxes, radio buttons: annunciators */
QCheckBox, QRadioButton {{ spacing: 6px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 12px; height: 12px; background: {T.FIELD};
    border: 1px solid {T.LINE_2}; }}
QCheckBox::indicator {{ border-radius: 0; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {T.TEXT}; }}
QCheckBox::indicator:focus {{ border-color: {T.FOCUS}; }}
QCheckBox::indicator:checked {{ background: {T.SELECT}; border-color: {T.SELECT}; image: url({img['check']}); }}
QRadioButton::indicator:checked {{ background: {T.SELECT}; border: 3px solid {T.FIELD};
    outline: 1px solid {T.SELECT}; }}
QCheckBox::indicator:disabled {{ background: {T.DISPLAY}; border-color: {T.LINE}; }}
QCheckBox::indicator:checked:disabled {{ background: {T.TEXT_3}; border-color: {T.TEXT_3}; }}

/* ---------------------------------------------------------------- panels: no box (user, 13 December 2026, on the Orion
   pages: the work areas divided by lines only); a zone is a dividing line on top, its legend set on the line
   (option A, user 13 December 2026: no underline) */
QGroupBox {{ background: transparent; border: none; border-top: 1px solid {T.LINE_2}; border-radius: 0;
    margin-top: 8px; padding: 16px 3px 3px 3px; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 8px; top: 0px;
    padding: 0 4px; background: {T.SURFACE}; color: {T.TEXT}; border: none;
    font-family: {key}; font-size: {T.LEGEND_PT}pt; letter-spacing: 1px; }}
QGroupBox QGroupBox {{ border-top: none; padding-top: 12px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QSplitter::handle {{ background: {T.SURFACE}; }}
QSplitter::handle:horizontal {{ border-left: 1px solid {T.LINE_2}; }}
QSplitter::handle:vertical {{ border-top: 1px solid {T.LINE_2}; }}
QSplitter::handle:horizontal {{ width: 5px; }}
QSplitter::handle:vertical {{ height: 5px; }}
QSplitter::handle:hover {{ background: {T.LINE_2}; }}
QFrame[frameShape="4"], QFrame[frameShape="5"] {{ color: {T.LINE}; }}

/* ---------------------------------------------------------------- lists, tables, trees: data in monospace */
QAbstractItemView {{ background: transparent; alternate-background-color: {T.FIELD_ALT}; border: none;
    gridline-color: {T.LINE}; selection-background-color: {T.SELECT_FILL}; selection-color: {T.TEXT}; outline: 0;
    font-family: {mono}; font-size: {T.MONO_PT}pt; }}
QAbstractItemView::item:hover {{ background: {T.KEY}; }}
QAbstractItemView::item:selected {{ background: {T.SELECT_FILL}; color: {T.TEXT}; }}
QHeaderView {{ background: {T.BAND}; border: none; }}
QHeaderView::section {{ background: transparent; color: {T.TEXT}; border: none; border-bottom: 1px solid {T.TEXT_2};
    margin-right: 8px; padding: 2px 2px; font-family: {key}; font-size: {T.LEGEND_PT}pt; }}
QTableCornerButton::section {{ background: {T.BAND}; border: none; }}

/* ---------------------------------------------------------------- page keys (tabs) */
QTabWidget::pane {{ border: none; border-top: 1px solid {T.LINE_2}; top: -1px; background: {T.BEZEL}; }}
QTabBar {{ qproperty-drawBase: 0; font-family: {key}; font-size: {T.KEY_PT}pt; }}
QTabBar::tab {{ background: {T.KEY}; color: {T.TEXT}; border: 1px solid {T.LINE_2}; padding: 3px 18px;
    margin: 2px 4px 2px 0; min-width: 90px; }}
QTabBar::tab:hover:!selected {{ background: {T.KEY_HOVER}; border-color: {T.TEXT_2}; }}
QTabBar::tab:selected {{ background: {T.SELECT_FILL}; color: {T.TEXT}; border-color: {T.SELECT}; }}
QTabBar::tab:disabled {{ color: {T.TEXT_3}; border-color: {T.LINE}; }}
QTabBar::close-button {{ subcontrol-position: right; }}

/* ---------------------------------------------------------------- status band: annunciator cells */
QStatusBar {{ background: {T.BAND}; color: {T.TEXT_2}; border-top: 1px solid {T.LINE_2}; min-height: 24px; }}
QStatusBar::item {{ border: none; margin: 0 2px; }}
QStatusBar QLabel {{ background: transparent; color: {T.TEXT}; border: none; border-right: 1px solid {T.LINE_2};
    padding: 1px 10px; margin: 2px 0; }}
QStatusBar QPushButton, QStatusBar QToolButton {{ margin: 2px 0; padding: 0 8px; min-height: 16px; }}
QProgressBar {{ background: {T.FIELD}; border: 1px solid {T.LINE_2}; border-radius: {r}px; color: {T.TEXT};
    text-align: center; min-height: 12px; font-family: {mono}; }}
QProgressBar::chunk {{ background: {T.SELECT_FILL}; border-right: 1px solid {T.SELECT}; }}

/* ---------------------------------------------------------------- scroll bars: thin, functional */
QScrollBar:vertical {{ background: transparent; width: 7px; margin: 0; border: none; }}
QScrollBar:horizontal {{ background: transparent; height: 7px; margin: 0; border: none; }}
QScrollBar::handle {{ background: {T.LINE_2}; border-radius: 0; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:vertical {{ margin: 1px 1px 1px 2px; }}
QScrollBar::handle:horizontal {{ margin: 2px 1px 1px 1px; }}
QScrollBar::handle:hover {{ background: {T.TEXT_2}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

/* ---------------------------------------------------------------- slider (the playback's time) */
QSlider::groove:horizontal {{ height: 4px; background: {T.FIELD}; border: 1px solid {T.LINE_2}; }}
QSlider::sub-page:horizontal {{ background: {T.SELECT_FILL}; border: 1px solid {T.SELECT}; }}
QSlider::handle:horizontal {{ background: {T.TEXT}; border: 1px solid {T.FIELD}; width: 6px; margin: -7px 0;
    border-radius: 0; }}
QSlider::handle:horizontal:hover {{ background: {T.FOCUS}; }}
QSlider::handle:horizontal:disabled {{ background: {T.TEXT_3}; }}

/* ---------------------------------------------------------------- the window's header line (the RMP's pages) */
#header {{ background: {T.BAND}; border-bottom: 1px solid {T.LINE}; }}
QMessageBox {{ background: {T.DISPLAY}; }}
QMessageBox QLabel {{ color: {T.TEXT}; background: transparent; }}
QDialog QDialogButtonBox {{ border-top: 1px solid {T.LINE}; padding-top: 6px; }}
"""
