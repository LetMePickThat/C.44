#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONTROLS -- the commands of the window where they act (B14, user, 29 October 2026, replaces the ribbon B13): small
tool buttons, a "Layers" drop-down of display toggles, and panels drawn over a 3D view (anchored to one of its
corners, native windows so they stay above the OpenGL one).
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PyQt5.QtCore import QEvent, QObject, QRect, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPalette, QPen
from PyQt5.QtWidgets import (QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QMenu, QMessageBox, QSlider,
                             QSizePolicy, QStyle, QStyleOptionSlider, QTableWidget, QTableWidgetItem, QToolButton, QToolTip,
                             QWidget, QWidgetAction)

OVERLAY_GAP = 8                                   # px between an overlay and the view's edges
OVERLAY_STYLES = {                                # (background, edge, text) of an overlay on a dark / light view
    "dark": ("#161d33", "#3a4566", "#e6e6e6"),
    "light": ("#ffffff", "#c8c8c8", "#202020"),
}


def std_icon(widget: QWidget, name: Optional[str]):
    """A standard Qt icon by its QStyle name (e.g. "SP_DialogSaveButton"), or None."""
    if not name:
        return None
    return widget.style().standardIcon(getattr(QStyle, name))


# the attributions of the textures of the Earth, the Moon and the Sun (assets/textures), shown by File > About
TEXTURE_ATTRIBUTIONS = ("Creative Commons Attribution 4.0 International", "NASA")
MODEL_ATTRIBUTIONS = (                            # the ship's model, the moons' shape models (user, 29 October 2026)
    "Ship model: Theo Bouvier (https://www.artstation.com/theo_bouvier)",
    "Phobos, Deimos: NASA/JPL-Caltech",
    "Thomas, P., Joseph, J., and Ansty, T., Saturn Small Moon Shape Models V1.0. "
    "urn:nasa:pds:saturn_satellite_shape_models::1.0. NASA Planetary Data System, 2018",
    "Stooke, P., Small Body Shape Models. EAR-A-5-DDR-STOOKE-SHAPE-MODELS-V2.0. NASA Planetary Data System, 2002",
    "Schenk, P. (2010) New Moons – First Global Topographic Maps of (Saturn's) Icy Moons")


def file_title(path, modified: bool) -> str:
    """The document's name as both tools show it (title bar, status bar; pass V3, user 10 November 2026): its file
    name, "(not saved)" before a first save, " *" when it has unsaved changes."""
    import os
    return (os.path.basename(path) if path else "(not saved)") + (" *" if modified else "")


def confirm_discard(parent: QWidget, tool: str, modified: bool, save: Optional[Callable[[], object]] = None,
                    is_modified: Optional[Callable[[], bool]] = None) -> bool:
    """Before New, Open, an import or closing the window (pass V3): True when the action may go on. User, 11 November
    2026: "Save the changes?" (Save / Don't save / Cancel) instead of "Discard the unsaved changes?" (Yes / No); Save
    saves first (the action goes on only once saved: a save dialog cancelled stops it)."""
    if not modified:
        return True
    buttons = (QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel) if save is not None else         (QMessageBox.Discard | QMessageBox.Cancel)
    box = QMessageBox(QMessageBox.Question, tool, f"Save the changes to the {tool.lower()}?", buttons, parent)
    box.setDefaultButton(QMessageBox.Save if save is not None else QMessageBox.Cancel)
    if save is not None:
        box.button(QMessageBox.Save).setText("Save")
    box.button(QMessageBox.Discard).setText("Don't save")
    answer = box.exec_()
    if answer == QMessageBox.Discard:
        return True
    if answer == QMessageBox.Save and save is not None:
        save()
        return not (is_modified() if is_modified is not None else False)
    return False


class _WheelScrollsPage(QObject):
    """The wheel never changes a value (user, 10 November 2026: scrolling the mission preparation's long columns kept
    changing the spin box or list under the pointer): over a spin box, a list or a slider it scrolls the page that
    holds it, as anywhere else; the values change by the keyboard, the arrows or the mouse."""

    def eventFilter(self, obj, event) -> bool:
        if event.type() != QEvent.Wheel or not isinstance(obj, (QAbstractSpinBox, QComboBox, QSlider)):
            return False
        w = obj.parentWidget()
        while w is not None and not isinstance(w, QAbstractScrollArea):
            w = w.parentWidget()
        if w is not None:
            QApplication.sendEvent(w.viewport(), event)   # (the page scrolls)
        return True                                       # (the value stays)


def wheel_scrolls_page(app: QApplication) -> QObject:
    """Installs _WheelScrollsPage on the application; keep the returned object alive."""
    f = _WheelScrollsPage(app)
    app.installEventFilter(f)
    return f


def show_about(parent: QWidget, tool: str) -> None:
    """File > About (user, 29 October 2026): a box in the middle of the window with the attributions."""
    box = QMessageBox(parent)
    box.setWindowTitle("About")
    box.setTextFormat(Qt.RichText)
    box.setText(f"<b>{tool}</b>")
    from ui.common.sky import ATTRIBUTIONS as SKY
    box.setInformativeText("<p style='white-space:pre'>Textures of the Earth, the Moon and the Sun:<br>"
                           + "<br>".join(TEXTURE_ATTRIBUTIONS) + "<br><br>Sky:<br>" + "<br>".join(SKY)
                           + "<br><br>3D models:<br>" + "<br>".join(MODEL_ATTRIBUTIONS)
                           + "</p>")                                             # lines kept whole
    box.setStandardButtons(QMessageBox.Ok)
    box.exec_()


def tool_button(text: str, slot: Optional[Callable] = None, icon: Optional[str] = None, tip: str = "",
                icon_px: int = 16) -> QToolButton:
    """A command: its icon beside its text (text only without an icon)."""
    b = QToolButton()
    b.setText(text)
    b.setAutoRaise(True)
    ic = std_icon(b, icon)
    if ic is not None:
        b.setIcon(ic)
        b.setIconSize(QSize(icon_px, icon_px))
    b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if ic is not None else Qt.ToolButtonTextOnly)
    if tip:
        b.setToolTip(tip)
    if slot is not None:
        b.clicked.connect(lambda _c=False: slot())
    return b


def labelled(text: str, w: QWidget) -> QWidget:
    """A label and its control on one row."""
    box = QWidget()
    h = QHBoxLayout(box)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(4)
    h.addWidget(QLabel(text))
    h.addWidget(w)
    return box


def menu_button(text: str, menu: QMenu, icon: Optional[str] = None, tip: str = "", arrow: bool = True
                ) -> QToolButton:
    """A button that opens its menu at once; without its arrow (arrow False) for a one-sign button ("+", drawn
    larger) or a menu-bar-like word ("File")."""
    b = tool_button(text, None, icon, tip)
    b.setMenu(menu)
    b.setPopupMode(QToolButton.InstantPopup)
    if not arrow:
        from ui import theme as _th                 # (the rationalised look: the theme's size, user 13 December 2026)
        size = "font-size: 15pt; " if len(text) == 1 and _th.CLASSIC else ""
        b.setStyleSheet(f"QToolButton {{{size}padding: 0 6px}} QToolButton::menu-indicator {{image: none}}")
    return b


def layers_menu(parent: QWidget, sections: Sequence[Tuple[Optional[str], Sequence[object]]]
                ) -> Tuple[QMenu, Dict[object, QWidgetAction]]:
    """The "Layers" menu: sections (title or None, items); an item is a widget (a check box, a labelled row: kept
    open while it is used) or (text, slot) for a command. Returns the menu and the widget -> action map (to show or
    hide an item)."""
    menu = QMenu(parent)
    acts: Dict[object, QWidgetAction] = {}
    for title, items in sections:
        if title:
            menu.addSection(title)
        elif not menu.isEmpty():
            menu.addSeparator()
        for it in items:
            if isinstance(it, tuple):
                text, slot = it
                menu.addAction(text, slot)
                continue
            act = QWidgetAction(menu)
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(12, 2, 12, 2)
            h.addWidget(it)
            act.setDefaultWidget(box)
            menu.addAction(act)
            acts[it] = act
    return menu, acts


# the keys' short legends in the mission look (user, 13 December 2026: every key the same size, its legend in capitals,
# condensed; the full text in its tooltip). [D] proposals except "KU PLTS" and "RDR VLMS" (user's examples).
KEY_LEGENDS = {
    "Display tactical symbology": "TAC SYMB", "Allow close object grouping": "OBJ GRPG",
    "Display object datablocks": "OBJ DATA", "full": "FULL", "partial": "PART", "Duration": "DURATION", "Display track trails": "TRK TRLS",
    "Display planned trajectory": "PLN TRAJ", "orbital velocity vector": "ORB VEL",
    "Display event marks in 3D view": "EVT MRKS", "Display Z axis on all objects": "OBJ Z AX",
    "Display ship axes": "SHIP AXES", "Display range rings": "RNG RINGS", "Display radar volumes": "RDR VLMS",
    "Display radar volume datablocks": "VLM DATA", "Display domain of interest": "INT DOM", "Display array responsibility zones": "ARR ZONES",
    "Display radar arrays axes": "ARR AXES", "Enable 2D plane range projection": "RNG PROJ",
    "Display skybox": "SKYBOX", "Display celestial object labels": "CEL LBLS",
    "Display orbits of all celestial objects": "CEL ORBS", "Display celestial objects": "CEL OBJS",
    "Display radar beams": "RDR BMS", "Display S plots": "S PLTS", "Display Ku plots": "KU PLTS",
    "Display S plot datablocks": "S DATA", "Display Ku plot datablocks": "KU DATA",
    "Display false alarms": "FLS ALRMS", "Track velocity vector": "TRK VEL VECT",
    "show effectively played": "PLAYED", "zones F1-F4": "ZNS F1-F4", "equatorial frame": "EQ FRAME",
    "stars": "STARS", "objects": "OBJS", "trajectories": "TRAJS", "labels": "LABELS",
    "planned trajectory": "PLN TRAJ", "all orbits": "ALL ORBS", "global": "GLOBAL", "sphere": "SPHERE",
    "range gauge": "RNG GAUGE",
}
KEY_CHARS = 14                         # every key's legend cut to this many characters
# The standard key (user, 13 December 2026): the size of the view keys, every button of the mission look at it; a
# sub-option key (PART / FULL, + / -) half its width; a longer legend widens a button by half keys (the grid kept)
STD_KEY_CHARS = 14


def std_key_size(_fm=None) -> QSize:
    """px: the standard key (width, height), from the application's font (the same everywhere, whatever the font of
    the widget asking)."""
    from PyQt5.QtGui import QFontMetrics
    from PyQt5.QtWidgets import QApplication
    fm = QFontMetrics(QApplication.font())
    return QSize(fm.horizontalAdvance("M" * STD_KEY_CHARS) + 8, fm.height() + 8)


def sub_key_w(_fm=None) -> int:
    """px: a sub-option key, half the standard key."""
    return (std_key_size().width() + 1) // 2


def std_width_for(fm, text: str) -> int:
    """px: the standard key, or a whole number of half keys when the legend (in fm) needs more."""
    w, half = std_key_size().width(), sub_key_w()
    need = fm.horizontalAdvance(text) + 8
    return w if need <= w else half * -(-need // half)


def key_legend(text: str) -> str:
    """A key's short legend: KEY_LEGENDS, else the text in capitals, cut to KEY_CHARS."""
    return KEY_LEGENDS.get(text, text.upper()[:KEY_CHARS])


class Toggle(QCheckBox):
    """An on / off switch (user, 29 October 2026): a check box drawn as a sliding switch, its text on the right
    (in `color` if given), and `off_text` on its left for a two-way choice (e.g. "Global" / "Ship"); two_way: such a
    choice, its other side named by the caller."""

    TRACK_W, TRACK_H, GAP = 30, 16, 6
    ON_COLOR, OFF_COLOR = QColor("#2f7de1"), QColor("#8a8f99")
    SQUARE = False                     # a square track and knob (the mission look, ui/theme), else rounded
    BUTTON = False                     # drawn as a coloured key, as the view buttons Truth / Radar / Both (user, 13
    IDLE = 0.25                        # December 2026): pale in its colour when off, full when on; a two-way
    PAD = 8                            # choice: two keys side by side, the chosen one full

    def __init__(self, text: str, checked: bool = False, color: Optional[str] = None, off_text: str = "",
                 tip: str = "", two_way: bool = False):
        super().__init__(text)
        self.off_text = off_text
        self.two_way = two_way or bool(off_text)
        self._color = QColor(color) if color else None
        self._on_color = self.ON_COLOR
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        if self.BUTTON:                                   # the standard key (user, 13 December 2026)
            self.setFixedSize(std_key_size())

    def setToolTip(self, tip: str) -> None:
        """The mission look: the full text first (the key shows a short legend), then the explanation."""
        if self.BUTTON:
            full = f"{self.off_text} / {self.text()}" if self.off_text else self.text()
            tip = full + (f"\n{tip}" if tip else "")
        super().setToolTip(tip)

    def set_on_color(self, color: str) -> None:
        """The track's colour when on (a two-way choice: on both sides)."""
        self._on_color = QColor(color)
        self.update()

    def _off_w(self) -> int:
        return self.fontMetrics().horizontalAdvance(self.off_text) + self.GAP if self.off_text else 0

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        if self.BUTTON:
            w = self._key_w()
            return QSize(w, std_key_size(fm).height())    # (a pair: two half keys in one key's box)
        return QSize(self._off_w() + self.TRACK_W + self.GAP + fm.horizontalAdvance(self.text()) + 2,
                     max(self.TRACK_H, fm.height()) + 4)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def hitButton(self, pos) -> bool:
        if self.BUTTON:
            return 0 <= pos.x() < self._key_w() and 0 <= pos.y() < self.height()
        return self.rect().contains(pos)

    def mousePressEvent(self, event) -> None:
        self._press_x = event.pos().x()
        super().mousePressEvent(event)

    def nextCheckState(self) -> None:
        """A pair of keys (the mission look): the key clicked is lit (one of the two at a time), not a flip."""
        x = getattr(self, "_press_x", None)
        if self.BUTTON and self.off_text and x is not None:
            self.setChecked(x >= (self._key_w() + 1) // 2)
            self._press_x = None
        else:
            super().nextCheckState()

    main_pair = False                  # a choice between two level-1 keys (the RMP's SPHERE / GLOBAL views): each half
                                       # a standard key, lit green; else a pair of sub-option keys (half keys, blue)

    def set_main_pair(self) -> None:
        """Two standard keys joined, one lit at a time (as the view keys, user 13 December 2026)."""
        self.main_pair = True
        if self.BUTTON:
            self.setFixedSize(2 * std_key_size().width(), std_key_size().height())

    def _key_w(self) -> int:
        return std_key_size().width() * (2 if self.main_pair else 1)

    # the key's states, as the view keys Truth / Radar / Both (user, 13 December 2026): off dark in a grey frame, on
    # dark green in a light green frame (ui/theme sets them; these are its values)
    KEY_OFF, KEY_OFF_EDGE = "#000000", "#6c7279"
    KEY_ON, KEY_ON_EDGE = "#17542d", "#3fd581"
    KEY_TEXT, KEY_TEXT_OFF = "#e6e8ea", "#5b6066"
    # a key refining the key it is joined to (PART / FULL, user 13 December 2026): lit in steel blue, not green
    SUB_ON, SUB_ON_EDGE = "#1a3d5c", "#5fa8e8"

    def _paint_key(self, p, rect: QRect, text: str, lit: bool) -> None:
        enabled = self.isEnabled()
        sub = self.two_way and bool(self.off_text) and not self.main_pair   # (a pair of option keys: the sub colour)
        fill = QColor((self.SUB_ON if sub else self.KEY_ON) if lit else self.KEY_OFF)
        edge = QColor((self.SUB_ON_EDGE if sub else self.KEY_ON_EDGE) if lit else self.KEY_OFF_EDGE)
        if not enabled:
            fill.setAlphaF(0.4)
            edge = QColor(self.KEY_TEXT_OFF)
        p.setPen(edge)
        p.setBrush(fill)
        p.drawRect(rect.adjusted(0, 0, -1, -1))
        p.setPen(QColor(self.KEY_TEXT if enabled else self.KEY_TEXT_OFF))
        p.drawText(rect, Qt.AlignCenter, key_legend(text))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        on, h = self.isChecked(), self.height()
        if self.BUTTON:                       # (the mission look: a coloured key, as Truth / Radar / Both)
            if self.off_text:                 # a two-way choice: [off_text][text], the chosen one full
                w0 = (self._key_w() + 1) // 2      # (two halves of one key's box, user 13 December 2026)
                # two keys side by side, their common edge shared (user, 13 December 2026), the lit one on top
                for lit_first in (False, True):
                    if (not on) == lit_first:
                        self._paint_key(p, QRect(0, 0, w0, h), self.off_text, not on)
                    else:
                        self._paint_key(p, QRect(w0 - 1, 0, self._key_w() - w0 + 1, h), self.text(), on)
            else:
                self._paint_key(p, QRect(0, 0, self._key_w(), h), self.text(), on)
            return
        p.setRenderHint(QPainter.Antialiasing)
        text = self._color or self.palette().color(QPalette.WindowText)
        if not self.isEnabled():
            text = QColor(text)
            text.setAlpha(110)
        x0 = self._off_w()
        if self.off_text:
            p.setPen(text)
            p.drawText(QRect(0, 0, x0, h), Qt.AlignVCenter | Qt.AlignLeft, self.off_text)
        # a two-way choice: both sides are a choice, one colour
        track = QColor(self._on_color if on or self.two_way else self.OFF_COLOR)
        if not self.isEnabled():
            track.setAlpha(90)
        y0 = (h - self.TRACK_H) // 2
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        d = self.TRACK_H - 4
        knob = QRect(x0 + (self.TRACK_W - d - 2 if on else 2), y0 + 2, d, d)
        if self.SQUARE:
            p.drawRect(QRect(x0, y0, self.TRACK_W, self.TRACK_H))
            p.setBrush(QColor("#e6e8ea" if self.isEnabled() else "#5b6066"))
            p.drawRect(knob)
        else:
            p.drawRoundedRect(QRect(x0, y0, self.TRACK_W, self.TRACK_H), self.TRACK_H / 2, self.TRACK_H / 2)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(knob)
        p.setPen(text)
        p.drawText(QRect(x0 + self.TRACK_W + self.GAP, 0, self.width(), h), Qt.AlignVCenter | Qt.AlignLeft,
                   self.text())


class ElideLabel(QLabel):
    """A one-line label that can be told to never widen its column (set_elide): its text cut ("...") to the width
    the layout gives it, whole in the tooltip (user, 13 December 2026: the state at the foot of the left column, word
    wrap off, widened the column for a moment while a scenario was loaded). Until set_elide it is a plain QLabel (the
    classic look's status bar)."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._full = ""
        self._elide = False
        self.setText(text)

    def set_elide(self, on: bool = True) -> None:
        self._elide = on
        sp = self.sizePolicy()
        sp.setHorizontalPolicy(QSizePolicy.Ignored if on else QSizePolicy.Preferred)
        self.setSizePolicy(sp)
        self.setWordWrap(False)
        self.updateGeometry()
        self._show()

    def setText(self, text: str) -> None:
        self._full = text or ""
        self._show()

    def text(self) -> str:
        return self._full

    def _show(self) -> None:
        if not self._elide:
            QLabel.setText(self, self._full)
            return
        shown = self.fontMetrics().elidedText(self._full, Qt.ElideRight, max(0, self.contentsRect().width()))
        QLabel.setText(self, shown)
        self.setToolTip(self._full if shown != self._full else "")

    def minimumSizeHint(self) -> QSize:
        h = super().minimumSizeHint()
        return QSize(0, h.height()) if self._elide else h

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._elide:
            self._show()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if self._elide and event.type() in (QEvent.FontChange, QEvent.StyleChange):
            self._show()


class InfoTable(QTableWidget):
    """The Info box (user, 29 October 2026): one piece of information per row, its label and its value in two
    columns, in the window's font; no wrapping, no horizontal scroll. Filled as text: one line per row, label and
    value separated by a tab (setPlainText / toPlainText, as the plain text box it replaces)."""

    PLACEHOLDER_COLOR = "#8a8f99"

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(0, 2, parent)
        self._text, self._placeholder = "", ""
        self.horizontalHeader().hide()
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setSelectionMode(QTableWidget.NoSelection)
        self.setFocusPolicy(Qt.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.horizontalHeader().setStretchLastSection(True)
        self._fit_rows()
        self.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.setStyleSheet("QTableWidget::item {padding: 0 4px}")

    def _fit_rows(self) -> None:
        row = self.fontMetrics().height() + 4                     # rows as tight as a text line
        self.verticalHeader().setMinimumSectionSize(row)
        self.verticalHeader().setDefaultSectionSize(row)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:                     # (HMI SIZE: the rows at the new font)
            self._fit_rows()
            for i in range(self.rowCount()):
                self.setRowHeight(i, self.verticalHeader().defaultSectionSize())

    def setPlaceholderText(self, text: str) -> None:
        self._placeholder = text
        if not self._text:
            self.setPlainText("")

    def toPlainText(self) -> str:
        return self._text

    def setPlainText(self, text: str) -> None:
        self._text = text
        rows = [ln.split("\t", 1) for ln in text.splitlines()] if text else [["", self._placeholder]]
        self.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, t in enumerate((r + [""])[:2]):
                it = QTableWidgetItem(t)
                if not text:
                    it.setForeground(QColor(self.PLACEHOLDER_COLOR))
                self.setItem(i, j, it)

    def set_icon(self, path: Optional[str], px: int = 32) -> None:
        """An icon (the object's symbol) beside the value of the first row; None: no icon."""
        if self.rowCount() == 0 or self.item(0, 1) is None:
            return
        if path:
            self.setIconSize(QSize(px, px))
            self.item(0, 1).setIcon(QIcon(path))
            self.setRowHeight(0, max(px + 4, self.verticalHeader().defaultSectionSize()))
        else:
            self.item(0, 1).setIcon(QIcon())
            self.setRowHeight(0, self.verticalHeader().defaultSectionSize())

    def needed_width(self, lines: Sequence[str]) -> int:
        """px: the box's width that shows these lines (label TAB value) whole, with its scroll bar."""
        fm = self.fontMetrics()
        pairs = [(ln.split("\t", 1) + [""])[:2] for ln in lines]
        lab = max([fm.horizontalAdvance(a) for a, _ in pairs] + [0])
        val = max([fm.horizontalAdvance(b) for _, b in pairs] + [0])
        pad = 2 * self.style().pixelMetric(QStyle.PM_FocusFrameHMargin) + 12      # cell paddings
        return lab + val + 2 * pad + 2 * self.frameWidth() + self.verticalScrollBar().sizeHint().width() + 4


class MarkedSlider(QSlider):
    """A horizontal slider with marks along its groove (user, 29 October 2026: the events on the playback bar): a
    balloon gives the detail of the marks under the mouse, a click on a mark goes to it. Marks: (value, text); the
    marks closer than MARK_PX on screen are one."""

    MARK_PX = 4                                       # px: the marks this close are one, and the mouse's reach
    MARK_COLOR = QColor("#e8a33d")
    MAX_LINES = 25                                    # lines of a balloon at most

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(Qt.Horizontal, parent)
        self._marks: List[Tuple[int, str]] = []
        self._groups: dict = {}                       # group -> (colour, marks): the events, the plan changes
        self.setMouseTracking(True)

    def set_marks(self, marks: Sequence[Tuple[int, str]], group: str = "events",
                  color: Optional[QColor] = None) -> None:
        """The marks of a group (the events by default; another group, e.g. the plan changes, in its colour)."""
        self._groups[group] = (color or self.MARK_COLOR, sorted((int(v), t) for v, t in marks))
        self._marks = sorted(m for _c, ms in self._groups.values() for m in ms)
        self.update()

    def _groove(self) -> Tuple[int, int]:
        """x of the minimum and the maximum on screen (the handle's centre at both ends)."""
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        groove = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderGroove, self)
        handle = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self)
        return groove.left() + handle.width() // 2, groove.right() - handle.width() // 2

    def _x(self, v: int) -> float:
        x0, x1 = self._groove()
        span = max(self.maximum() - self.minimum(), 1)
        return x0 + (v - self.minimum()) / span * (x1 - x0)

    def _clusters(self) -> List[Tuple[float, int, List[str]]]:
        """(x, first value, texts) of the marks, those within MARK_PX merged."""
        out: List[Tuple[float, int, List[str]]] = []
        for v, t in self._marks:
            x = self._x(v)
            if out and x - out[-1][0] <= self.MARK_PX:
                out[-1][2].append(t)
            else:
                out.append((x, v, [t]))
        return out

    def _near(self, x: float):
        best = None
        for c in self._clusters():
            if abs(c[0] - x) <= self.MARK_PX and (best is None or abs(c[0] - x) < abs(best[0] - x)):
                best = c
        return best

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._marks:
            return
        p = QPainter(self)
        h = self.height()
        for col, ms in self._groups.values():         # (each group in its colour; the balloons merge them)
            p.setPen(QPen(col, 2))
            for v, _t in ms:
                x = self._x(v)
                p.drawLine(int(round(x)), 1, int(round(x)), h - 2)

    def mouseMoveEvent(self, event) -> None:
        # no balloon while a button is held (the handle dragged over the marks, user 29 October 2026)
        c = self._near(event.pos().x()) if event.buttons() == Qt.NoButton and not self.isSliderDown() else None
        if c is None:
            QToolTip.hideText()
        else:
            lines = c[2][:self.MAX_LINES]
            if len(c[2]) > self.MAX_LINES:
                lines.append(f"... and {len(c[2]) - self.MAX_LINES} more")
            QToolTip.showText(event.globalPos(), "\n".join(lines), self)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        c = self._near(event.pos().x()) if event.button() == Qt.LeftButton else None
        if c is None:
            super().mousePressEvent(event)
        else:
            self.setValue(c[1])


class Overlay(QFrame):
    """A panel over a 3D view, in one of its corners ("top_right", "top_left", "bottom_right", "bottom_left"),
    following the view's size; host: the widget the view lies in (the panel's parent)."""

    def __init__(self, host: QWidget, view: QWidget, corner: str = "top_right", theme: str = "dark"):
        super().__init__(host)
        self.view, self.corner = view, corner
        bg, edge, text = OVERLAY_STYLES[theme]
        self.setObjectName("overlay")
        self.setAttribute(Qt.WA_NativeWindow)              # stays above the native OpenGL window
        self.setStyleSheet(f"#overlay {{background: {bg}; border: 1px solid {edge}; border-radius: 4px}}"
                           f" #overlay QLabel, #overlay QCheckBox, #overlay QToolButton {{color: {text}}}")
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(6, 3, 6, 3)
        self.row.setSpacing(6)
        self._filter = _Follow(self)
        view.installEventFilter(self._filter)

    def add(self, w: QWidget) -> QWidget:
        self.row.addWidget(w)
        return w

    def place(self) -> None:
        self.adjustSize()
        v = self.view
        right, bottom = "right" in self.corner, "bottom" in self.corner
        p = v.mapTo(self.parentWidget(), v.rect().topLeft())
        x = p.x() + (v.width() - self.width() - OVERLAY_GAP if right else OVERLAY_GAP)
        y = p.y() + (v.height() - self.height() - OVERLAY_GAP if bottom else OVERLAY_GAP)
        self.move(x, y)
        self.raise_()


class _Follow(QObject):
    """Places its overlay again when the view is resized, moved or shown."""

    def __init__(self, overlay: Overlay):
        super().__init__(overlay)
        self.overlay = overlay

    def eventFilter(self, obj, event) -> bool:
        if event.type() in (QEvent.Resize, QEvent.Move, QEvent.Show):
            self.overlay.place()
        return False


# ----------------------------------------------------------------------------- U3: where the figures come from
SOURCE_STYLES = {                       # (user, 11 November 2026: estimates and exact results told apart at a glance)
    "estimate": ("ESTIMATE", "#6b7280"),                     # fast estimate, not recalibrated
    "recalibrated": ("ESTIMATE \u00b7 recalibrated", "#2b579a"),   # fast estimate corrected by exact runs
    "estimating": ("CALCULATING ESTIMATE", "#b7791f"),   # being computed: the detail says the step (scene_view)
    "exact": ("REFERENCE PLAN", "#2f8a4f"),                            # an exact calculation
    "outdated": ("REFERENCE PLAN · OUTDATED", "#a8432f"),           # an exact result, the mission edited since
    "rules": ("RULES STANDARD PLAN", "#2f7a8a"),                 # rule-based planner P4 (radar/estimate/rules.py)
    "rules_outdated": ("RULES STANDARD PLAN · OUTDATED", "#a8432f"),
    "light": ("RULES LIGHT PLAN", "#6a7a2f"),                       # LIGHT planner (Rule_planner_specification.md section 8)
    "light_outdated": ("RULES LIGHT PLAN · OUTDATED", "#a8432f"),
    "obsolete": ("OBSOLETE ESTIMATE - RERUN", "#a8432f"),  # volumes edited, the estimate held (click: rerun)
    "paused": ("ESTIMATE PAUSED - PLAN RUNNING", "#6b7280"),
    "noscenario": ("NO SCENARIO - NO ESTIMATE", "#6b7280"),   # nothing estimated before a scenario (user, 13 Nov 2026)  # an exact calculation running (user, 13 Nov 2026)
}


BADGE_WIDEST = "CALCULATING ESTIMATE \u00b7 step 1/4: volume costs 10/10 +2"   # (its width: the badge never resizes)


def source_badge(kind: str = "estimate", detail: str = "", tip: str = "") -> QLabel:
    """A small coloured badge saying where the figures next to it come from (U3); set_source() changes it. Its width
    is fixed (user, 11 November 2026: the face bars beside it moved with its text); a longer text is cut ("...") and
    given whole in the tooltip."""
    lb = QLabel()
    f = QFont(lb.font())
    f.setBold(True)
    w = QFontMetrics(f).horizontalAdvance(f" {BADGE_WIDEST} ") + 12
    lb.setFixedWidth(w)
    lb.setProperty("elide_w", w - 12)
    lb.setAlignment(Qt.AlignCenter)
    set_source(lb, kind, detail, tip)
    return lb


class busy:
    """`with busy(parent, "Opening ..."):` a small window saying what is being done, painted BEFORE the work starts,
    and the wait cursor (user, 11 November 2026: the window froze with nothing said while a file was loaded)."""

    def __init__(self, parent, text: str):
        self.parent, self.text, self.dlg = parent, text, None

    def __enter__(self):
        from PyQt5.QtWidgets import QProgressDialog
        self.dlg = QProgressDialog(self.text, None, 0, 0, self.parent)
        self.dlg.setWindowTitle("Please wait")
        self.dlg.setWindowModality(Qt.WindowModal)
        self.dlg.setMinimumDuration(0)
        self.dlg.setCancelButton(None)
        self.dlg.show()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        for _ in range(3):                             # (shown and painted before the window freezes)
            QApplication.processEvents()
        return self

    def __exit__(self, *exc):
        QApplication.restoreOverrideCursor()
        if self.dlg is not None:
            self.dlg.close()
            self.dlg.deleteLater()
        return False


def set_source(lb: QLabel, kind: str, detail: str = "", tip: str = "", progress: Optional[float] = None) -> None:
    """progress (0-1): the badge is its own progress bar (user, 11 November 2026): the base colour up to the share
    done, a darker shade of it beyond."""
    text, colour = SOURCE_STYLES.get(kind, SOURCE_STYLES["estimate"])
    full = f" {text}{' \u00b7 ' + detail if detail else ''} "
    ew = lb.property("elide_w")
    if ew:                                             # (fixed width: cut, the whole text in the tooltip)
        f = QFont(lb.font())
        f.setBold(True)
        shown = QFontMetrics(f).elidedText(full, Qt.ElideRight, int(ew))
        lb.setText(shown)
        if shown != full:
            tip = (full.strip() + ("\n" + tip if tip else ""))
    else:
        lb.setText(full)
    bg = colour
    if progress is not None:
        f = min(max(float(progress), 0.0), 1.0)
        dark = QColor(colour).darker(190).name()
        if f <= 0.0:
            bg = dark
        elif f < 1.0:
            bg = (f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {colour}, stop:{f:.4f} {colour}, "
                  f"stop:{min(f + 0.001, 1.0):.4f} {dark}, stop:1 {dark})")
    lb.setStyleSheet(f"background: {bg}; color: white; font-weight: bold; border-radius: 3px; padding: 1px 4px;")
    lb.setToolTip(tip)


def exit_now(rc: int) -> None:
    """Leave the tool once its window is closed (user, 29 November 2026: a closed tool went on computing a profile or
    an estimate for minutes, its process never ending, because Python joins the running calculation threads and
    worker processes at exit). The work file was already saved or discarded by the window; the worker processes
    stop themselves when this process ends (their parent watch, radar/plan/optimizer._mark_pool_worker) and are asked to
    stop first; the caches are written atomically, so a write cut short leaves only a temporary file."""
    import multiprocessing
    try:                                          # the calculation process and its workers (ui/common/calc_process.py)
        from ui.common import calc_process
        calc_process.shutdown()
    except Exception:  # noqa: BLE001 -- none running
        pass
    import os
    import sys
    for child in multiprocessing.active_children():
        try:
            child.terminate()
        except Exception:  # noqa: BLE001 -- already gone
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except Exception:  # noqa: BLE001
            pass
    os._exit(rc)

