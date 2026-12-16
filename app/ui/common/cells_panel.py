#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cells panel (user, 13 December 2026; Documentation/game_ui/Cells_panel.md): the inventory of the ship's 256 launch cells (two K+ or four K each),
two magazines side by side, drawn with QPainter in the mission-software look, in the Player's right column.

Data: the scenario's "ship.cells" block (truth/cells.py), read by set_scenario; without it "NO VLS DATA". Nothing changes
the cells during the play yet: set_state and set_count are the hooks of a later model. A click on a cell emits
cellClicked(id); info_text(id) gives its Info rows.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import QGroupBox, QSizePolicy, QVBoxLayout, QWidget

from truth import cells
from ui.theme import tokens as T

# the proportions of the user's prototype image, in cell sides
GAP_CELL = 0.13          # between the cells of a pack
GAP_PACK_X = 0.78        # between packs, across
GAP_PACK_Y = 0.45        # between packs, down
GAP_MAG = 0.8            # between magazine 1 and the row numbers of magazine 2 (was 2.4: narrowed, user 13 Dec 2026)
CELL_MIN, CELL_MAX = 24, 40          # the cell's side at HMI SIZE 100 %, px (a K per quadrant readable: user 13 Dec)
TEXT_MIN_PX = 7          # a type code smaller than this is not drawn
PAD = 4

# state: (fill, border)
LOOK = {"loaded": (T.CELLS_FILL, T.CELLS_EDGE), "empty": (None, T.LINE_2), "in_use": (T.CAUTION_FILL, T.CAUTION),
        "fault": (T.WARNING_FILL, T.WARNING), "assigned": (T.FOCUS_FILL, T.FOCUS)}
PREP = "in_use"          # (user, 16 December 2026, P6) a place in preparation: the amber of the in-use state


def _gaps(s: int) -> Tuple[int, int, int, int]:
    return (max(1, round(GAP_CELL * s)), max(2, round(GAP_PACK_X * s)), max(2, round(GAP_PACK_Y * s)),
            max(4, round(GAP_MAG * s)))


def _grid_w(s: int, label_w: int) -> int:
    g, px, _py, mg = _gaps(s)
    return 2 * label_w + 16 * s + 12 * g + 2 * px + mg


def grid_h(s: int) -> int:
    """px: the grid's height at cell side s (as layout() places the rows)."""
    g, _px, py, _mg = _gaps(s)
    return sum(s + (py if r % cells.PACK_ROWS else g) for r in range(cells.ROWS - 1)) + s


def cell_side() -> int:
    """The cell's side: 1.5 x a standard key's height (user, 13 December 2026), so it follows HMI SIZE."""
    from ui.common import controls as uc
    return round(1.5 * uc.std_key_size().height())


def layout(width: int, label_w: int, scale: float = 1.0, side: Optional[int] = None, least: Optional[int] = None):
    """The grid for a panel this wide: (cell side, {cell id: (x, y)} from the grid's top, grid height, the left edge
    of each magazine's row numbers). side: the cell's side; least: the side it may shrink to when the panel is too
    narrow for side (a narrow screen: Rationalised_UI_spec.md section 13.1); wide enough, the side is side exactly."""
    lo, hi = (side, side) if side else (round(CELL_MIN * scale), round(CELL_MAX * scale))
    room = width - 2 * PAD
    if side and least and _grid_w(side, label_w) > room:
        lo = min(side, least)
    s = min(hi, max(lo, int((room - 2 * label_w) / (16 + 12 * GAP_CELL + 2 * GAP_PACK_X + GAP_MAG))))
    while s > lo and _grid_w(s, label_w) > room:
        s -= 1
    g, px, py, mg = _gaps(s)
    x0 = PAD + max(0, (room - _grid_w(s, label_w)) // 2)
    mag_w = 8 * s + 6 * g + px                    # a magazine's cells
    labels = (x0, x0 + label_w + mag_w + mg)
    xs = []
    for left in labels:
        x = left + label_w
        for i in range(8):
            xs.append(x)
            x += s + (px if i == 3 else g)
    ys, y = [], 0
    for r in range(cells.ROWS):
        ys.append(y)
        y += s + (py if r % cells.PACK_ROWS else g)
    pos = {cid: (xs[cells.COLUMNS.index(cid[0])], ys[int(cid[1:]) - 1]) for cid in cells.CELL_IDS}
    return s, pos, ys[-1] + s, labels


class CellsPanel(QWidget):
    """The launch cells drawn. Place .box (a group box titled "VLS")."""

    cellClicked = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)   # (its height between the least and the
        #                                                                        wanted: _fit; user 16 December 2026)
        self.box = QGroupBox("VLS")
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(self)
        # the grid drawn always, every cell empty with no data (user, 13 December 2026: shown at the application's
        # start, a mission loaded or not; "NO VLS DATA" under it)
        self.cells: Dict[str, cells.Cell] = cells.build({})
        self._no_data = True
        self._geo = None                     # layout() at the width now
        self._top = 0                        # the grid's top
        self._fit()

    # ------------------------------------------------------------------------------------------------- interface
    def set_scenario(self, sc: Optional[dict]) -> None:
        """The inventory of a checked scenario (None, or no ship.cells: no data)."""
        block = ((sc or {}).get("ship") or {}).get("cells")
        self._no_data = block is None
        self.cells = cells.build(block or {})
        self._fit()

    def set_cells(self, inv) -> None:
        """DW-4 L8 (user, 16 December 2026): the cells at the instant played (truth/cells.state_at: the launches up to
        it taken), repainted when they changed; None: no inventory (no cells block)."""
        if inv is None or self._no_data:
            return
        key = tuple((c.count, c.state, c.preparing) for c in inv.values())
        if key != getattr(self, "_inv_key", None):
            self._inv_key = key
            self.cells = inv
            self.update()

    def set_state(self, cell: str, state: str) -> None:
        """Hook of a later model: a cell's state (truth/cells.STATES)."""
        if state not in cells.STATES:
            raise ValueError(f"cell state {state!r}")
        if self.cells is not None:
            self.cells[cell].state = state
            self.update()

    def set_count(self, cell: str, n: int) -> None:
        """Hook of a later model: a cell's rounds, 0 to its places."""
        if self.cells is not None:
            c = self.cells[cell]
            c.count = min(max(int(n), 0), c.places)
            self.update()

    def info_text(self, cell: str) -> str:
        """The Info rows of a cell (label, tab, value per line)."""
        if self.cells is None:
            return ""
        c = self.cells[cell]
        rows = [("cell", cell), ("magazine", str(cells.magazine_of(cell))), ("pack", cells.pack_of(cell)),
                ("type", c.type or "-"), ("state", c.state.replace("_", " ")),
                ("rounds", f"{c.present} / {c.places}" if c.type else "-"),
                ("in preparation", str(c.preparing) if c.preparing else "-"),
                ("booster", ("yes" if c.booster else "no") if c.type == cells.RV else "-")]
        return "\n".join(f"{k}\t{v}" for k, v in rows)

    # ------------------------------------------------------------------------------------------------- layout
    def _label_w(self) -> int:
        return QFontMetrics(self.font()).horizontalAdvance(str(cells.ROWS)) + 4    # (the widest row number: "16")

    def _fit(self) -> None:
        """The grid at the width now; its height wanted (the side the width allows) is the panel's most, the height at
        the least side its least. (User, 16 December 2026: in a window the right column, the cells over RADAR STATUS,
        was taller than the screen's work area and the window ran past the screen, its playback bar under the task
        bar: the column now short of height, the cells shrink to fit it, down to their least side, as for the width.)"""
        from ui import theme
        lh = QFontMetrics(self.font()).height()
        least = self._least_side()
        self._geo = layout(self.width(), self._label_w(), theme.hmi_scale(), cell_side(), least)
        self._top = PAD + lh + 2
        rest = self._top + PAD + max(1, len(self._summary())) * lh + PAD
        s_w = self._geo[0]
        h_max, h_min = rest + self._geo[2], rest + grid_h(min(least, s_w))
        if h_min <= self.height() < h_max:               # (short of height: the largest side that fits it)
            s = s_w
            while s > least and rest + grid_h(s) > self.height():
                s -= 1
            self._geo = layout(self.width(), self._label_w(), theme.hmi_scale(), s, s)
        if self.minimumHeight() != h_min or self.maximumHeight() != h_max:
            self.setMinimumHeight(h_min)
            self.setMaximumHeight(h_max)
            self.updateGeometry()
        self.update()

    def _summary(self) -> list:
        return ["NO VLS DATA"] if self._no_data else cells.summary(self.cells)

    def decided_width(self) -> int:
        """px: the panel's width with the cells at their decided side (the width the right column takes when
        there is room: user, 13 December 2026)."""
        return _grid_w(cell_side(), self._label_w()) + 2 * PAD

    def minimumSizeHint(self) -> QSize:
        # the least width, cells at their least side: a narrow right column shrinks the cells instead of cutting
        # them (Rationalised_UI_spec.md 13.1); the column takes decided_width when there is room; the least height
        # likewise (a short column)
        return QSize(self.least_width(), self.minimumHeight())

    def sizeHint(self) -> QSize:
        return QSize(self.decided_width(), self.maximumHeight())

    def _least_side(self) -> int:
        """The cell's least side on a narrow screen: CELL_MIN at the HMI's scale, never above the decided side."""
        from ui import theme
        return min(cell_side(), round(CELL_MIN * theme.hmi_scale()))

    def least_width(self) -> int:
        """px: the panel's least width, the cells at their least side (a narrow screen; the window's columns' fit);
        also the minimumSizeHint; decided_width is the one the right column takes when there is room."""
        return _grid_w(self._least_side(), self._label_w()) + 2 * PAD

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        if ev.size() != ev.oldSize():                    # (width or height: the cells' side follows both)
            self._fit()

    def changeEvent(self, ev) -> None:
        if ev.type() == ev.FontChange and hasattr(self, "cells"):     # (HMI SIZE)
            self._fit()
        super().changeEvent(ev)

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton and self._geo is not None:
            s, pos = self._geo[0], self._geo[1]
            for cid, (x, y) in pos.items():
                if x <= ev.x() < x + s and self._top + y <= ev.y() < self._top + y + s:
                    self.cellClicked.emit(cid)
                    return
        super().mousePressEvent(ev)

    # ------------------------------------------------------------------------------------------------- drawing
    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.SURFACE))
        fm = QFontMetrics(self.font())
        lh = fm.height()
        s, pos, grid_h, labels = self._geo
        top = self._top
        p.setPen(QColor(T.TEXT_2))                              # (legends: the HMI's legend grey)
        for col in cells.COLUMNS:                                  # column letters
            p.drawText(QRectF(pos[f"{col}1"][0], PAD, s, lh), Qt.AlignCenter, col)
        for r in range(1, cells.ROWS + 1):                         # row numbers, left of each magazine
            for left in labels:
                p.drawText(QRectF(left, top + pos[f"A{r}"][1], self._label_w(), s), Qt.AlignVCenter, str(r))
        font = self._code_font(s)
        for cid, (x, y) in pos.items():
            self._draw_cell(p, self.cells[cid], x, top + y, s, font)
        p.setFont(self.font())
        p.setPen(QColor(T.TEXT_2 if self._no_data else T.TEXT))
        y = top + grid_h + PAD
        for line in self._summary():
            p.drawText(PAD, y + fm.ascent(), fm.elidedText(line, Qt.ElideRight, self.width() - 2 * PAD))
            y += lh
        p.end()

    def _code_font(self, s: int, text: str = "K+") -> Optional[QFont]:
        """The application's font fitted to text in a square of side s; None: too small to read."""
        font = QFont(self.font())
        room = s - 3
        for px in range(max(TEXT_MIN_PX, s - 4), TEXT_MIN_PX - 1, -1):
            font.setPixelSize(px)
            if QFontMetrics(font).horizontalAdvance(text) <= room and QFontMetrics(font).ascent() <= s - 2:
                return font
        return None

    def _draw_cell(self, p: QPainter, c: cells.Cell, x: int, y: int, s: int, font: Optional[QFont]) -> None:
        """A cell (user, 13 December 2026; places 16 December 2026): its places drawn apart, each green (its state's
        fill) with its code while it holds its round, empty once gone: boosted RVs ("K+") two halves side by side,
        stacked RVs ("K") four quadrants. "K+" and "K" in one size (the quadrant's). A cell's state other than loaded
        or empty is its next round's (the last place still loaded): only that place takes the state's colours, the
        cell stays a loaded cell. An emptied K+ half keeps its code greyed. Frames 1 px. (User, 16 December 2026, P5-P6)
        The places of a launch in preparation (the cell's last c.preparing rounds) in amber, framed."""
        def frame(rx, ry, w, hh, colour):
            p.setPen(QPen(QColor(colour), 1, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(rx + 0.5, ry + 0.5, w - 1, hh - 1))
        h = s // 2                                           # (whole pixels: the places inside the cell)
        kfont = self._code_font(int(h), "K+")
        if c.type is None:
            frame(x, y, s, s, LOOK[c.state][1])
            return
        if c.stacked:                                        # TL, TR, BL, BR
            places = ((x, y, h, h), (x + h, y, s - h, h), (x, y + h, h, s - h), (x + h, y + h, s - h, s - h))
            code = "K"
        else:                                                # left, right
            places = ((x, y, h, s), (x + h, y, s - h, s))
            code = "K+"
        places = places[:c.places]
        n = c.present
        special = c.state not in ("loaded", "empty") and n > 0
        base = "empty" if c.state == "empty" else "loaded"
        for k, (qx, qy, w, hh) in enumerate(places):
            if k < n:
                st = (PREP if k >= n - c.preparing else
                      c.state if special and k == n - 1 - c.preparing else "loaded")
                p.fillRect(QRectF(qx, qy, w, hh), QColor(LOOK[st][0]))
                ink = T.TEXT
            elif c.stacked:
                continue
            else:
                ink = T.TEXT_3
            if kfont is not None:
                p.setFont(kfont)
                p.setPen(QColor(ink))
                p.drawText(QRectF(qx, qy, w, hh), Qt.AlignCenter, code)
        edge = LOOK[base][1]
        frame(x, y, s, s, edge)
        p.setPen(QPen(QColor(edge), 1))
        p.drawLine(QPointF(x + h, y + 0.5), QPointF(x + h, y + s - 0.5))
        if c.stacked:
            p.drawLine(QPointF(x + 0.5, y + h), QPointF(x + s - 0.5, y + h))
        if special and n - 1 - c.preparing >= 0:             # (the place's own frame, over the cell's lines)
            qx, qy, w, hh = places[n - 1 - c.preparing]
            frame(qx, qy, w, hh, LOOK[c.state][1])
        for k in range(max(0, n - c.preparing), n):            # (P5: the places in preparation framed amber)
            qx, qy, w, hh = places[k]
            frame(qx, qy, w, hh, LOOK[PREP][1])
