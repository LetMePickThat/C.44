#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROFILE TAB -- the mission judged along the flight plan of its linked scenario (option A, framed with the user on
10 November 2026, decisions P1 to P5; Decision_journal, last entry of 10 November).

The profile (radar/estimate/time_profile.py, pass T1) evaluates the mission at the instants sampled along the flight plan (P1),
each instant with its own optimal plan (the final allocation rule on the fast estimate), and judges each watched volume
by its availability (P2, P3); the instants where the fast estimate flags a loss are recomputed exactly (P4, P5, pass
T3). This tab (pass T2) shows it:
  - per volume, a timeline coloured by state (held / degraded / lost, from the resources) with, under it, the share of
    the volume the faces cover at each instant (grey: the coverage hole is a measure of its own, user 10 November
    2026), and its availability (shares of the time, longest outage against its revisit, covered share);
  - per face, the loads (energy, S time, Ku time) along the flight plan, the load ceiling dotted;
  - the events (state changes, instants flagged for the exact computation);
  - a click on a timeline or an event sets the instant shown by the mission preparation (instant_picked).

Profile format (produced by radar/estimate/time_profile.compute):
  {"t_s": [instants], "duration_s": float, "load_ceiling": float,
   "volumes": {id: {"state": ["held" | "degraded" | "lost"], "rho": [...], "rr_s": [...], "hole": [...],
                    "rr_asked_s": float}},
   "faces": {"0".."3": {"energy": [...], "S time": [...], "Ku time": [...]}},
   "availability": {id: {"held": share, "degraded": share, "lost": share, "longest_outage_s": s,
                         "outage_over_rr": ratio, "covered_mean": share, "covered_min": share}},
   "events": [{"t_s": t, "object": id, "what": text, "flagged": bool}],
   "exact": {str(t_s): {"verdict": state, ...}}}
"""
from __future__ import annotations

import json
import math
import os
from typing import Callable, Dict, List, Optional

from PyQt5.QtCore import QPointF, QRectF, QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QProgressBar, QPushButton, QSplitter,
                             QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from radar.rf import geometry as geo
from ui import theme
from ui.common import controls as uc

STATE_COLORS = {"held": "#2fa35a", "degraded": "#c8551e", "lost": "#d6453d"}   # the verdict's colours (R3d)
NO_DATA = "#bdbdbd"
RESOURCES = ("energy", "S time", "Ku time")
ROW_H = 18                                       # px per timeline row
LABEL_W = 150                                    # px of the row labels (with the maximum of a load row)
AXIS_H = 20                                      # px of the time scale at the bottom (user, 11 November 2026)
AXIS_TICKS = 10                                  # about this many graduations over the flight plan
EXACT_MARK_H = 8                                 # px of the marks of the kept exact calculations (top band, 5.7 F1)


class ProfileWorker(QThread):
    """radar.estimate.time_profile.compute off the UI thread, with progress and a cooperative cancel."""
    progress = pyqtSignal(int, int)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, mission: dict, link, parent=None):
        super().__init__(parent)
        self.mission, self.link = mission, link
        self.cancelled = False

    def run(self) -> None:
        try:
            from radar.estimate import time_profile
            prof = time_profile.compute(self.mission, self.link, progress_cb=lambda d, n: self.progress.emit(d, n),
                                        cancel_cb=lambda: self.cancelled)
        except Exception as exc:  # noqa: BLE001 -- shown in the tab
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.finished_ok.emit(prof)


class Timeline(QWidget):
    """Rows over the flight plan's duration: one per volume (coloured by state), one per face and resource (the load
    as a line, the ceiling dotted); a click emits the instant under the pointer."""
    picked = pyqtSignal(float)
    exact_picked = pyqtSignal(int)          # 5.7 F1: a click on the mark of a kept exact calculation (its index)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.prof: Optional[dict] = None
        self.cursor_t: Optional[float] = None
        self.exact_marks: List[tuple] = []  # (t_s, current, index) of the kept exact calculations
        self.setMouseTracking(True)
        self.setMinimumHeight(4 * ROW_H)

    def set_profile(self, prof: Optional[dict]) -> None:
        self.prof = prof
        n = 0 if prof is None else len(prof.get("volumes", {})) + 4 * len(RESOURCES) + 2
        self.setMinimumHeight(max(4, n) * ROW_H + 8 + AXIS_H + EXACT_MARK_H)
        self.update()

    def set_cursor(self, t: Optional[float]) -> None:
        self.cursor_t = t
        self.update()

    def set_exact_marks(self, marks: List[tuple]) -> None:
        self.exact_marks = list(marks)
        self.update()

    def _x(self, t: float) -> float:
        dur = max(float((self.prof or {}).get("duration_s") or 1.0), 1e-9)
        return LABEL_W + (self.width() - LABEL_W - 6) * min(max(t / dur, 0.0), 1.0)

    def _t(self, x: float) -> float:
        dur = float((self.prof or {}).get("duration_s") or 0.0)
        w = max(self.width() - LABEL_W - 6, 1)
        return dur * min(max((x - LABEL_W) / w, 0.0), 1.0)

    def mousePressEvent(self, event) -> None:
        if self.prof and event.x() >= LABEL_W:
            if event.y() <= EXACT_MARK_H + 2:          # the band of the exact marks: the nearest mark, if close
                near = min(self.exact_marks, key=lambda m: abs(self._x(m[0]) - event.x()), default=None)
                if near is not None and abs(self._x(near[0]) - event.x()) <= EXACT_MARK_H:
                    self.exact_picked.emit(int(near[2]))
                    return
            self.picked.emit(self._t(event.x()))

    @staticmethod
    def _step(dur: float) -> float:
        """A round graduation step (1, 2 or 5 x 10^n s, or minutes beyond 10 min) giving about AXIS_TICKS ticks."""
        raw = max(dur / AXIS_TICKS, 1e-9)
        base = 10.0 ** math.floor(math.log10(raw))
        step = next(m * base for m in (1.0, 2.0, 5.0, 10.0) if m * base >= raw)
        if dur > 600.0:                                    # minutes: steps of 1, 2, 5, 10, 15, 30 min...
            step = next((m * 60.0 for m in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600) if m * 60.0 >= raw),
                        step)
        return step

    def _draw_axis(self, p: QPainter, dur: float) -> None:
        """The time scale (user, 11 November 2026): graduations at the bottom, light lines across the rows."""
        if dur <= 0:
            return
        step = self._step(dur)
        y0 = self.height() - AXIS_H
        p.setPen(QPen(QColor(theme.chart("axis")), 1))
        p.drawLine(int(LABEL_W), int(y0), int(self.width() - 6), int(y0))
        p.drawText(QRectF(2, y0, LABEL_W - 6, AXIS_H), Qt.AlignVCenter | Qt.AlignLeft,
                   "t (min)" if dur > 600.0 else "t (s)")
        k = 0
        while k * step <= dur + 1e-9:
            t = k * step
            x = self._x(t)
            p.setPen(QPen(QColor(theme.chart("grid")), 1))
            p.drawLine(int(x), 2, int(x), int(y0))
            p.setPen(QPen(QColor(theme.chart("axis")), 1))
            p.drawLine(int(x), int(y0), int(x), int(y0 + 4))
            lab = f"{t / 60.0:g}" if dur > 600.0 else f"{t:g}"
            p.drawText(QRectF(x - 30, y0 + 4, 60, AXIS_H - 4), Qt.AlignHCenter | Qt.AlignTop, lab)
            k += 1

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.chart("paper")))     # (white, or the display's black: user 9.2-2)
        prof = self.prof
        if not prof or not prof.get("t_s"):
            p.setPen(QColor(theme.chart("muted")))
            p.drawText(self.rect(), Qt.AlignCenter, "No profile yet: compute it (a linked scenario is needed).")
            return
        ts = [float(t) for t in prof["t_s"]]
        dur = float(prof.get("duration_s") or ts[-1])
        edges = [0.0] + [0.5 * (a + b) for a, b in zip(ts, ts[1:])] + [dur]   # each instant holds until the next
        y = 4 + EXACT_MARK_H                           # (the top band: the marks of the exact calculations)
        sel = getattr(self, "sel", ("", ""))           # (5.5 E1: the shared selection, its rows in bold)
        for vid, v in prof.get("volumes", {}).items():
            p.setPen(QColor(theme.chart("ink")))
            f_ = p.font()
            f_.setBold(sel == ("sector", str(vid)))
            p.setFont(f_)
            p.drawText(QRectF(2, y, LABEL_W - 6, ROW_H), Qt.AlignVCenter | Qt.AlignLeft,
                       ("\u25b6 " if f_.bold() else "") + str(vid))
            holes = v.get("hole") or []
            for i, st in enumerate(v.get("state", [])):
                x0, x1 = self._x(edges[i]), self._x(edges[i + 1])
                p.fillRect(QRectF(x0, y + 2, max(x1 - x0, 1.0), ROW_H - 9), QColor(STATE_COLORS.get(st, NO_DATA)))
                cov = 1.0 - min(max(float(holes[i]), 0.0), 1.0) if i < len(holes) and holes[i] is not None else 1.0
                p.fillRect(QRectF(x0, y + ROW_H - 6, max(x1 - x0, 1.0), 4),
                           QColor(theme.chart("band_empty")))                                  # coverage band
                g0, g1 = theme.chart("covered")          # (grey at a full hole, at full coverage)
                g = int(g0 * (1 - cov) + g1 * cov)
                p.fillRect(QRectF(x0, y + ROW_H - 6, max((x1 - x0), 1.0), 4), QColor(g, g, g))
            y += ROW_H
        y += ROW_H // 2
        ceil = float(prof.get("load_ceiling") or 0.0)
        for k in range(4):
            f = prof.get("faces", {}).get(str(k), {})
            for res in RESOURCES:
                vals = f.get(res) or []
                v_max = max([float(x) for x in vals if x is not None] or [0.0])
                p.setPen(QColor(theme.chart("ink")))
                f_ = p.font()
                f_.setBold(sel == ("face", str(k)))
                p.setFont(f_)
                p.drawText(QRectF(2, y, LABEL_W - 6, ROW_H), Qt.AlignVCenter | Qt.AlignLeft,
                           f"{geo.FACE_NAMES[k]} {res} {100 * v_max:.3g}%")   # (its maximum: each row on its own scale)
                p.setPen(QPen(QColor(theme.chart("row_line")), 1))
                p.drawLine(int(LABEL_W), int(y + ROW_H - 2), int(self.width() - 6), int(y + ROW_H - 2))
                top = max(1.15 * v_max, 1e-6) if v_max < ceil else max(ceil, v_max) * 1.05
                if 0 < ceil <= top:                       # the load ceiling, when it is within this row's scale
                    yc = y + ROW_H - 2 - (ROW_H - 4) * ceil / top
                    p.setPen(QPen(QColor(theme.chart("ceiling")), 1, Qt.DotLine))
                    p.drawLine(int(LABEL_W), int(yc), int(self.width() - 6), int(yc))
                p.setPen(QPen(QColor(geo.FACE_COLORS[k]), 1.5))
                pts = [(self._x(t), y + ROW_H - 2 - (ROW_H - 4) * float(x) / top) for t, x in zip(ts, vals)
                       if x is not None]
                for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                    p.drawLine(int(xa), int(ya), int(xb), int(yb))
                y += ROW_H
        for e in prof.get("events", []):                        # flagged instants: a mark on the time axis
            if e.get("flagged"):
                p.setPen(QPen(QColor(theme.mark("#2b579a")), 1, Qt.DashLine))
                x = self._x(float(e["t_s"]))
                p.drawLine(int(x), 2, int(x), self.height() - 2)
        for t, current, _i in self.exact_marks:         # 5.7 F1: a triangle per kept exact calculation (grey: stale)
            x = self._x(t)
            col = QColor(theme.mark("#1f7a3a") if current else "#9a9a9a")
            p.setPen(QPen(col, 1))
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(x - EXACT_MARK_H / 2, 0), QPointF(x + EXACT_MARK_H / 2, 0),
                                     QPointF(x, EXACT_MARK_H)]))
            p.setBrush(Qt.NoBrush)
        self._draw_axis(p, dur)
        if self.cursor_t is not None:
            p.setPen(QPen(QColor(theme.chart("cursor")), 1))
            x = self._x(self.cursor_t)
            p.drawLine(int(x), 0, int(x), self.height())


class ProfileTab(QWidget):
    """The Profile mode (module docstring). source() -> (mission, link, mission path) of the mission preparation."""
    instant_picked = pyqtSignal(float)
    exact_picked = pyqtSignal(int)                    # 5.7 F1: a kept exact calculation chosen on the timeline
    stored = pyqtSignal()                             # one file: the profile written into the mission

    def __init__(self, source: Callable[[], tuple], parent=None):
        super().__init__(parent)
        self._source = source
        self.prof: Optional[dict] = None
        self._worker: Optional[ProfileWorker] = None
        self.b_compute = QPushButton("Recompute")          # U2: started by 'Calculate: flight plan' in the header
        self.b_compute.setToolTip("The mission at the instants sampled along the linked scenario's flight plan, each "
                                  "with its own plan (fast estimate), and the REFERENCE plan where it flags a loss")
        self.b_compute.clicked.connect(self.compute)
        self.b_cancel = QPushButton("Cancel")
        self.b_cancel.clicked.connect(self.cancel)
        self.b_cancel.setVisible(False)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        self.status = QLabel("")
        self.badge = uc.source_badge("estimate", "along the flight plan",
                                     tip="Each instant by the fast estimate (recalibrated where REFERENCE calculations "
                                         "exist); the instants recomputed exactly say so in the events table")
        # a left column, as the other pages (user, 13 December 2026: the window's File | Tools | Help on top of each
        # page's left column): the source, the commands, the progress and the state, stacked; the profile the rest
        b = self.badge                                 # (the column's width, the text wrapped: the prep's way)
        b.setMinimumWidth(0)
        b.setMaximumWidth(16777215)
        b.setWordWrap(True)
        b.setProperty("elide_w", 1 << 20)
        uc.set_source(b, "estimate", "along the flight plan", tip=b.toolTip())
        self.status.setWordWrap(True)
        column = QWidget()
        head = QVBoxLayout(column)
        head.setContentsMargins(4, 4, 4, 4)
        head.addWidget(self.badge)
        keys = QHBoxLayout()
        keys.addWidget(self.b_compute)
        keys.addWidget(self.b_cancel)
        keys.addStretch(1)
        head.addLayout(keys)
        head.addWidget(self.bar)
        head.addWidget(self.status)
        head.addStretch(1)
        self.timeline = Timeline()
        self.timeline.picked.connect(self._pick)
        self.timeline.exact_picked.connect(self.exact_picked)
        self.table_avail = QTableWidget(0, 8)
        self.table_avail.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        self.table_avail.setHorizontalHeaderLabels(["Volume", "Held", "Degraded", "Lost", "Longest outage",
                                                    "Outage / RR", "Covered (mean)", "Covered (min)"])
        self.table_avail.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_avail.verticalHeader().setVisible(False)
        self.table_events = QTableWidget(0, 4)
        self.table_events.setEditTriggers(QAbstractItemView.NoEditTriggers)   # a result: read only (user, 29 Nov 2026)
        self.table_events.setHorizontalHeaderLabels(["t (s)", "Object", "Event", "Reference"])
        self.table_events.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_events.verticalHeader().setVisible(False)
        self.table_events.cellClicked.connect(self._on_event)
        lower = QSplitter(Qt.Horizontal)
        lower.addWidget(self.table_avail)
        lower.addWidget(self.table_events)
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.timeline)
        split.addWidget(lower)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        self.splitter = QSplitter(Qt.Horizontal)       # (the window puts its keys on top of the column)
        self.splitter.addWidget(column)
        self.splitter.addWidget(split)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self._column = column
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.splitter, 1)
        theme.on_hmi(self.splitter, lambda _s: QTimer.singleShot(0, self.fit_columns))
        self.refresh_availability()

    def column_width(self) -> int:
        """px: the left column two standard keys wide (Recompute, Cancel), at least what its content needs."""
        holder = self.splitter.widget(0)
        m = self._column.layout().contentsMargins()
        return max(holder.minimumSizeHint().width(),
                   2 * uc.std_key_size(self.fontMetrics()).width() + 12 + m.left() + m.right())

    def fit_columns(self) -> None:
        """The column at the width it needs, the profile the rest."""
        total = self.splitter.width()
        if total <= 0:
            return
        side = self.column_width()
        self.splitter.setSizes([side, max(0, total - side)])

    def showEvent(self, ev) -> None:  # noqa: N802 -- fitted when first shown (the page hidden at start)
        super().showEvent(ev)
        if not getattr(self, "_fitted_shown", False):
            self._fitted_shown = True
            QTimer.singleShot(0, self.fit_columns)

    # ------------------------------------------------------------------ computation
    def refresh_availability(self) -> None:
        """The compute button usable with a linked scenario and the profile computation in place; a profile kept
        beside the mission (P: '<mission>.profile.json') loaded when it matches."""
        mission, link, path = self._source()
        try:
            from radar.estimate import time_profile  # noqa: F401
            ready = True
        except ImportError:
            ready = False
        self.b_compute.setEnabled(ready and link is not None and self._worker is None)
        if not ready:
            self.status.setText("Profile computation not available yet (pass T1).")
        elif link is None:
            self.status.setText("Link a computed scenario in the mission preparation to compute a profile.")
        elif self.prof is None:
            self._load_stored(mission, link)

    def _load_stored(self, mission: dict, link) -> None:
        """One file (user, 11 November 2026): the profile kept in the mission, shown when it still fits."""
        from ui.common import scenario_link as slink
        saved = mission.get(slink.PROFILE_KEY)
        if not isinstance(saved, dict):
            return
        try:
            from radar.estimate import time_profile
            if saved.get("key") == time_profile.key(slink.for_calculation(mission), link):
                self.show_profile(saved["profile"], "profile kept with the mission")
        except (KeyError, ImportError, AttributeError, TypeError, ValueError):
            pass

    def forget(self) -> None:
        """Another mission: the profile shown cleared (reloaded from the mission when it fits)."""
        self.show_profile(None)
        self.status.setText("")
        self.refresh_availability()

    def compute(self) -> None:
        mission, link, _path = self._source()
        if link is None or self._worker is not None:
            return
        from ui.common import scenario_link as slink
        self._worker = ProfileWorker(json.loads(json.dumps(slink.for_calculation(mission), default=str)), link, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self.b_compute.setEnabled(False)
        self.b_cancel.setVisible(True)
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        self.status.setText("computing the profile...")
        self._worker.start()

    def cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancelled = True
            self.status.setText("cancelling...")

    def _on_progress(self, done: int, total: int) -> None:
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(done)
        self.status.setText(f"instant {done} / {total}")

    def _finish(self) -> None:
        self._worker = None
        self.b_cancel.setVisible(False)
        self.bar.setVisible(False)
        self.refresh_availability()

    def _on_failed(self, msg: str) -> None:
        self._finish()
        self.status.setText(f"profile failed: {msg}")

    def _on_done(self, prof: dict) -> None:
        cancelled = bool(prof.get("cancelled"))
        self._finish()
        self.show_profile(prof, "profile cancelled (partial)" if cancelled else
                          f"profile: {len(prof.get('t_s', []))} instants")
        mission, link, _path = self._source()
        if not cancelled and link is not None:          # one file: kept in the mission (saved with it)
            try:
                from radar.estimate import time_profile
                from ui.common import scenario_link as slink
                mission[slink.PROFILE_KEY] = {"key": time_profile.key(slink.for_calculation(mission), link),
                                              "profile": prof}
                self.stored.emit()
            except (ImportError, AttributeError, TypeError, ValueError):
                pass

    # ------------------------------------------------------------------ display
    def show_profile(self, prof: Optional[dict], note: str = "") -> None:
        self.prof = prof
        self.timeline.set_profile(prof)
        self.table_avail.setRowCount(0)
        self.table_events.setRowCount(0)
        if prof is None:
            return
        av = prof.get("availability", {})
        self.table_avail.setRowCount(len(av))
        for i, (vid, a) in enumerate(av.items()):
            cells = [str(vid), f"{100 * a.get('held', 0.0):.1f} %", f"{100 * a.get('degraded', 0.0):.1f} %",
                     f"{100 * a.get('lost', 0.0):.1f} %", f"{a.get('longest_outage_s', 0.0):.0f} s",
                     f"{a.get('outage_over_rr', 0.0):.2g}", f"{100 * a.get('covered_mean', 1.0):.1f} %",
                     f"{100 * a.get('covered_min', 1.0):.1f} %"]
            for j, c in enumerate(cells):
                item = QTableWidgetItem(c)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if j in (1, 2, 3):
                    item.setForeground(QColor(STATE_COLORS[("held", "degraded", "lost")[j - 1]]))
                self.table_avail.setItem(i, j, item)
        ev = prof.get("events", [])
        self.table_events.setRowCount(len(ev))
        for i, e in enumerate(ev):
            ex = (prof.get("exact") or {}).get(str(e.get("t_s")))
            cells = [f"{float(e['t_s']):.1f}", str(e.get("object", "")), str(e.get("what", "")),
                     (ex or {}).get("verdict", "flagged" if e.get("flagged") else "")]
            for j, c in enumerate(cells):
                item = QTableWidgetItem(c)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table_events.setItem(i, j, item)
        if note:
            self.status.setText(note)

    def set_cursor(self, t: Optional[float]) -> None:
        self.timeline.set_cursor(t)

    def attach_selection(self, sel) -> None:
        """5.5 E1 (user, 13 November 2026): the window's shared selection: a row of the availability table sets it;
        the table and the timeline (the volume's or the face's rows in bold) show it."""
        self.selection = sel
        self.table_avail.cellClicked.connect(self._avail_clicked)
        sel.changed.connect(self._show_selection)

    def _avail_clicked(self, row: int, _col: int) -> None:
        it = self.table_avail.item(row, 0)
        if it is not None and getattr(self, "selection", None) is not None:
            self.selection.set("sector", it.text())

    def _show_selection(self, kind: str, ident: str) -> None:
        self.timeline.sel = (kind, ident)
        self.timeline.update()
        if kind == "sector":
            for i in range(self.table_avail.rowCount()):
                it = self.table_avail.item(i, 0)
                if it is not None and it.text() == ident:
                    self.table_avail.selectRow(i)
                    break

    def set_exact_marks(self, marks: List[tuple]) -> None:
        """5.7 F1: (t_s, current, index) of the kept exact calculations, drawn as marks on the timeline."""
        self.timeline.set_exact_marks(marks)

    def _pick(self, t: float) -> None:
        self.timeline.set_cursor(t)
        self.instant_picked.emit(float(t))

    def _on_event(self, row: int, _col: int) -> None:
        ev = (self.prof or {}).get("events", [])
        if 0 <= row < len(ev):
            self._pick(float(ev[row]["t_s"]))

    def close_worker(self) -> None:
        if self._worker is not None:
            self._worker.cancelled = True
            self._worker.wait(5000)
