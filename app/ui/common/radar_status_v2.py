#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR STATUS V2 (user, 14 December 2026): the radar's technical follow-up of the Radar Mission Player as a plain
table by face, beside V1 (the SCHEM schematic, ui/common/radar_schematic.py, and the TABLE of gauges,
ui/common/radar_status.py) until the user validates it on screen; V1 is removed then. The user found V1 hard to
read: its abbreviations (TX S, PROC, DET, FA, ECL, LAT95/REQ, SKY dB, /MIN OPEN LOST DROP ...) with implicit units,
and a schematic (arrows, commodity colours) that does not help reading the state.

Design rules (Rationalised_UI_spec.md section 13.4):
  1. Full words for every label ("Transmit time S", "Processing load", "False alarms" ...), never an abbreviation
     (the face names F0-F3 and the band names S / Ku excepted: they are the names on the ship).
  2. The unit of every row written next to its values, in a unit column just left of F0 (%, /s, /min, s, deg, dB;
     none for a count or a word).
  3. A tooltip on every row: the definition of the figure, how the All column is made, the source (which counter,
     which model).
  4. No schematic, no bar, no arrow: a plain grid. Rows = the quantities grouped in titled sections (Transmission,
     Processing, Heat, Detection, Confirmation, Tracking, Drift, Plan); columns = F0 F1 F2 F3 and All (all faces:
     rates summed, transmit times the mean, loads / heat / latency the worst face). The figures that belong to the
     ship, not to a face (tracks, attitude, lag), are written in the All column alone; the words (classes, top
     threat) span the value columns.
  5. Colour only tells a state, on the value: normal (the text colour), warning (amber), alarm (red), no data (grey);
     the thresholds are V1's (tool.display.status_load_warn / status_load_alert, thermal.shed_p5_frac /
     shed_p4_frac, tool.loop.drift_att_alert_deg / drift_sky_alert_db, tool.display.status_lag_warn_s); a legend line
     at the bottom. The plan lines keep the colour their caller gives (as V1).
  6. Every figure of V1 kept, each once; V1's graphics without a figure (the bars, the 60 s sparklines, the TWS / Ku
     split bar, the coolant and power arrows) are not carried over.
  7. The same data and refresh path as V1: the figures digested once by radar_schematic.digest in
     RadarStatusPanel.update_status (the caller's throttle), nothing computed again here.
  8. The column's width kept: the label column takes the room the value columns leave, a label that does not fit
     wraps on whole words (its values on its last line); the font follows HMI SIZE (the application's font), the
     margins its scale; the colours are ui/theme tokens.
"""
from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple

from PyQt5.QtCore import QEvent, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter
from PyQt5.QtWidgets import QSizePolicy, QToolTip, QWidget

from ui.common.radar_schematic import LAG_WARN_S, LOAD_ALERT, LOAD_WARN, fmt_pc, fmt_rate
from ui.theme import tokens as T

# the states a value can tell, their colours (ui/theme tokens) and their legend
STATE_COLOR = {"normal": T.TEXT, "warning": T.CAUTION, "alarm": T.WARNING, "none": T.TEXT_3}
LEGEND = (("Normal", "normal"), ("Warning", "warning"), ("Alarm", "alarm"), ("No data", "none"))
COLUMNS = ("F0", "F1", "F2", "F3", "All")
COLUMN_TIPS = {f"F{f}": f"Face {f} of the radar" for f in range(4)}
COLUMN_TIPS["All"] = ("All faces: rates summed, transmit times the mean of the four faces, loads, heat and latency "
                      "the worst face; the figures of the whole ship (tracks, attitude, lag) are written here alone")

# layout, in characters of the font (they follow HMI SIZE with it) or px at HMI SIZE 100 %
VALUE_CH = 5             # a value column ("123.4", ".012", "+0.25")
UNIT_CH = 4              # the unit column ("/min")
PAD_PX = 4               # the inner margin
ROW_GAP_PX = 1           # between two rows
SECTION_GAP_PX = 5       # above a section's title

# The quantities: key, section, label, unit, definition, source. The order is the panel's (and the documentation's
# table, Rationalised_UI_spec.md 13.4).
QUANTITIES: Tuple[Tuple[str, str, str, str, str, str], ...] = (
    ("tx_s", "Transmission", "Transmit time S", "%",
     "Share of the scenario time the face transmits in S band (its time on air), over the last second played. "
     "Warning from tool.display.status_load_warn, alarm from status_load_alert. All: the mean of the four faces.",
     "radar/loop/live_load.py LiveLoad.status tx_S: the durations of the events the engine executed"),
    ("tx_ku", "Transmission", "Transmit time Ku", "%",
     "Share of the scenario time the face transmits in Ku band, over the last second played. Thresholds as the "
     "S band. All: the mean of the four faces.",
     "radar/loop/live_load.py LiveLoad.status tx_Ku"),
    ("proc", "Processing", "Processing load", "%",
     "Signal-processing operations per second the face's executed dwells need, against the face's processing "
     "capacity (ceiling power less the static and transport power, per operation's energy). Thresholds as the "
     "transmit time. All: the worst face.",
     "radar/loop/live_load.py LiveLoad.status load (dwell costs of radar/plan/compute.py)"),
    ("mem", "Processing", "Memory traffic", "%",
     "Memory traffic of the face's executed dwells against the memory bandwidth. Thresholds as the transmit time. "
     "All: the worst face.",
     "radar/loop/live_load.py LiveLoad.status mem_frac (radar/plan/compute.py MEMORY_BW_BPS)"),
    ("heat", "Heat", "Thermal buffer", "%",
     "Fill of the face's cooling-loop buffer. Warning from thermal.shed_p5_frac (the face sheds P5), alarm from "
     "thermal.shed_p4_frac (it sheds P4) and when the face overheats. All: the worst face.",
     "scheduler thermal model (radar/loop/schedule.py) through RadarPlayer.thermal"),
    ("shed", "Heat", "Load shedding", "",
     "The search tier the face gives up for heat: none; P5 (its margin reuse, the search back to the revisit "
     "asked; warning); P4 (its P4 search volumes wait; alarm). All: the worst face.",
     "scheduler thermal model through RadarPlayer.thermal (shedding level)"),
    ("over", "Heat", "Overheat", "",
     "yes when the face's thermal buffer is over full (alarm); the ship name's line then says OVERHEAT. All: yes "
     "when any face overheats.",
     "scheduler thermal model through RadarPlayer.thermal (alert)"),
    ("look", "Detection", "Looks", "/s",
     "Dwells the face transmitted (search, confirmation, track), per second over the last second played. "
     "All: summed.",
     "RadarPlayer.rates looks_per_s (the engine step's executed looks)"),
    ("det", "Detection", "Detections", "/s",
     "Detections on real echoes (false alarms apart), per second over the last second played. All: summed.",
     "RadarPlayer.rates detections_per_s (the engine step's detections)"),
    ("fa", "Detection", "False alarms", "/s",
     "Detections on noise alone, per second over the last second played. All: summed.",
     "RadarPlayer.rates false_alarms_per_s"),
    ("lost", "Detection", "Lost looks", "/s",
     "Looks of the face not transmitted because the ship's rotation took their direction out of every face's scan "
     "limit, per second. Warning above 0. All: summed.",
     "RadarPlayer.rates lost_per_s (engine step lost: looks lost by rotation)"),
    ("conf", "Confirmation", "Confirmations", "/s",
     "Detections confirmed by their confirmation look, per second over the last second played. All: summed.",
     "RadarPlayer.rates confirmed_per_s (the confirmation outcomes)"),
    ("rej", "Confirmation", "Rejections", "/s",
     "Detections whose confirmation look found nothing (rejected), per second. All: summed.",
     "RadarPlayer.rates rejected_per_s"),
    ("ecl", "Confirmation", "Eclipsed confirmations", "/s",
     "Confirmation echoes lost because they came back while the face was transmitting (receiver blanked), per "
     "second. All: summed.",
     "RadarPlayer.rates conf_eclipsed_per_s (radar/loop/fastengine.py _eclipsed)"),
    ("lat", "Confirmation", "Latency 95 %", "s",
     "95th percentile of the delay from a detection to its confirmation, over the last second played. Warning when "
     "above the required latency. All: the face with the largest ratio to its required latency.",
     "RadarPlayer.latency (the confirmation outcomes' latency_s)"),
    ("req", "Confirmation", "Latency required", "s",
     "The required confirmation latency of the face: the shortest of its volumes'. All: the required latency of the "
     "face shown in Latency 95 %.",
     "RadarPlayer.latency (the volumes' required_s)"),
    ("trk", "Tracking", "Tracks held", "",
     "Tracks the radar holds now (the whole ship).",
     "radar layer track_stats (radar/loop/player.py track_stats_of)"),
    ("tws", "Tracking", "Tracks by search", "",
     "Tracks kept up by the S search looks alone (track while scan).",
     "track_stats tws (tracks in mode tws)"),
    ("ku", "Tracking", "Tracks by Ku", "",
     "Tracks kept up by dedicated Ku track updates.",
     "track_stats ku (tracks in mode ku)"),
    ("opened", "Tracking", "Tracks opened", "/min",
     "Tracks opened per minute, over the last minute played.",
     "track_stats opened_per_min (track events, TRACK_WINDOW_S)"),
    ("trk_lost", "Tracking", "Tracks lost", "/min",
     "Tracks lost per minute (no update in time), over the last minute played. Warning above 0.",
     "track_stats lost_per_min"),
    ("dropped", "Tracking", "Tracks dropped", "/min",
     "Tracks dropped on purpose per minute (out of the domain of interest, cost cut-off), over the last minute.",
     "track_stats dropped_per_min"),
    ("lag", "Tracking", "Track lag", "s",
     "How far the tracks shown lag behind the engine's step (the display's load). Warning above "
     "tool.display.status_lag_warn_s.",
     "the radar layer's carried time (sim_view, carried_s)"),
    ("classes", "Tracking", "Most probable classes", "",
     "For each class, the number of tracks whose most probable class it is (the CMS's class probabilities).",
     "the radar layer's tracks, class_probs (cms/cms.py)"),
    ("top", "Tracking", "Top threat track", "",
     "The track of the highest threat level (the oldest first) and its level: warning at level 2, alarm from 3.",
     "the radar layer's tracks, level (threat scoring, cms/cms.py)"),
    ("top_cls", "Tracking", "Top threat classes", "",
     "The three most probable classes of the top threat track, with their probabilities.",
     "the radar layer's tracks, class_probs"),
    ("att", "Drift", "Attitude change since plan", "deg",
     "Angle the ship's attitude turned since t_nav, the instant the plan in play was fixed. Warning above "
     "tool.loop.drift_att_alert_deg. 'measuring' before the first measure, 'stopped' after an error.",
     "the radar layer's drift (truth/radar_drift.py, M18)"),
    ("sky", "Drift", "Sky noise vs plan", "dB",
     "Gap between the real sky noise of the face's recent looks and the plan's (positive: noisier than planned). "
     "Warning beyond +/- tool.loop.drift_sky_alert_db. 'n/a': no recent look to compare.",
     "the radar layer's drift (truth/radar_drift.py, M18)"),
)
QUANTITY = {q[0]: q for q in QUANTITIES}
PLAN_TIP = ("The plan played: the lines the Player gives (the model played, the plan's instant, its marks), in "
            "the colour the Player gives them.", "sim_view (the plan lines of the radar's model)")


def _fin(x) -> bool:
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def _pct(x) -> str:
    """A fraction as a percentage without its sign (the unit column says %): 12, 6.5, 0.36, .012."""
    return fmt_pc(x).rstrip("%") if _fin(x) else "-"


def _load_state(x, warn: float = LOAD_WARN, alert: float = LOAD_ALERT) -> str:
    if not _fin(x):
        return "none"
    return "alarm" if x >= alert else "warning" if x >= warn else "normal"


def _cell(text: str, state: str = "normal") -> Tuple[str, str]:
    return (text, state if text not in ("-", "") else "none")


def build_rows(d: Optional[dict], idle: bool = False) -> List[dict]:
    """The panel's rows from radar_schematic.digest's result: dicts {"kind": "title" | "values" | "span" | "line",
    "key", "section", "label", "unit", "cells" (5 (text, state) for values), "text" / "state" (span, line),
    "color" (a line's own colour or None)}. idle: no radar running (every value "-")."""
    rows: List[dict] = []
    nodata = [("-", "none")] * 5
    d = d or {}
    faces = d.get("faces") or [{} for _ in range(4)]
    a = d.get("all") or {}
    if idle:
        rows.append({"kind": "line", "key": "idle", "text": "No radar running", "state": "none", "color": None})
    section = None

    def add_values(key: str, cells) -> None:
        nonlocal section
        q = QUANTITY[key]
        if q[1] != section:
            section = q[1]
            rows.append({"kind": "title", "key": "title_" + section, "label": section})
        rows.append({"kind": "values", "key": key, "section": q[1], "label": q[2], "unit": q[3],
                     "cells": nodata if idle else list(cells)})

    def add_span(key: str, text: str, state: str) -> None:
        nonlocal section
        q = QUANTITY[key]
        if q[1] != section:
            section = q[1]
            rows.append({"kind": "title", "key": "title_" + section, "label": section})
        rows.append({"kind": "span", "key": key, "section": q[1], "label": q[2], "unit": q[3],
                     "text": "-" if idle else text, "state": "none" if idle or text == "-" else state})

    def per_face(fn, all_cell):
        return [fn(fd) for fd in faces] + [all_cell]

    def ship(cell):
        return [("", "none")] * 4 + [cell]

    p5, p4 = d.get("p5", math.inf), d.get("p4", math.inf)

    def heat_state(x, over) -> str:
        if over:
            return "alarm"
        return _load_state(x, p5, p4)

    def shed_cell(lv) -> Tuple[str, str]:
        lv = int(lv or 0)
        return ("P4", "alarm") if lv >= 2 else ("P5", "warning") if lv == 1 else ("none", "normal")

    # ---- Transmission, Processing
    for key, fk in (("tx_s", "tx_s"), ("tx_ku", "tx_ku"), ("proc", "proc"), ("mem", "mem")):
        add_values(key, per_face(lambda fd, k=fk: _cell(_pct(fd.get(k)), _load_state(fd.get(k))),
                                 _cell(_pct(a.get(fk)), _load_state(a.get(fk)))))
    # ---- Heat
    add_values("heat", per_face(lambda fd: _cell(_pct(fd.get("heat")), heat_state(fd.get("heat"), fd.get("over"))),
                                _cell(_pct(a.get("heat")), heat_state(a.get("heat"), a.get("over")))))
    add_values("shed", per_face(lambda fd: shed_cell(fd.get("shed")), shed_cell(a.get("shed"))))
    add_values("over", per_face(lambda fd: ("yes", "alarm") if fd.get("over") else ("no", "normal"),
                                ("yes", "alarm") if a.get("over") else ("no", "normal")))

    # ---- Detection, Confirmation (per second)
    def rate(key: str, warn_above_zero: bool = False):
        def one(x):
            if not _fin(x):
                return ("-", "none")
            return (fmt_rate(x), "warning" if warn_above_zero and x > 0 else "normal")
        add_values(key, per_face(lambda fd: one(fd.get(key)), one(a.get(key))))
    rate("look")
    rate("det")
    rate("fa")
    rate("lost", warn_above_zero=True)
    rate("conf")
    rate("rej")
    rate("ecl")

    def lat_cells(q95, req):
        if _fin(q95) and _fin(req) and req > 0:
            return (f"{q95:.2f}", "warning" if q95 > req else "normal"), (f"{req:.2f}", "normal")
        return ("-", "none"), ("-", "none")
    lat_f = [lat_cells(fd.get("q95"), fd.get("req")) for fd in faces]
    lat_a = lat_cells(*a["lat"]) if a.get("lat") else (("-", "none"), ("-", "none"))
    add_values("lat", [c[0] for c in lat_f] + [lat_a[0]])
    add_values("req", [c[1] for c in lat_f] + [lat_a[1]])

    # ---- Tracking (the whole ship: the All column)
    trk = d.get("trk")

    def tval(key: str, fmt: str, warn_above_zero: bool = False):
        if not trk or not _fin(trk.get(key)):
            return ("-", "none")
        x = float(trk[key])
        return (fmt.format(x), "warning" if warn_above_zero and x > 0 else "normal")
    add_values("trk", ship(tval("tracks", "{:.0f}")))
    add_values("tws", ship(tval("tws", "{:.0f}")))
    add_values("ku", ship(tval("ku", "{:.0f}")))
    add_values("opened", ship(tval("opened_per_min", "{:.1f}")))
    add_values("trk_lost", ship(tval("lost_per_min", "{:.1f}", warn_above_zero=True)))
    add_values("dropped", ship(tval("dropped_per_min", "{:.1f}")))
    lag = d.get("carried_s", 0.0)
    add_values("lag", ship((f"{lag:.1f}", "warning" if lag > LAG_WARN_S else "normal") if _fin(lag)
                           else ("-", "none")))
    classes = d.get("classes") or []
    add_span("classes", "  ".join(f"{k} {v}" for k, v in classes) if classes else "-", "normal")
    top = d.get("top")
    if top:
        name, lvl, probs = top
        add_span("top", f"{name}, level {lvl}", "alarm" if lvl >= 3 else "warning" if lvl >= 2 else "normal")
        add_span("top_cls", "  ".join(f"{k} {p:.2f}" for k, p in probs) if probs else "-", "normal")
    else:
        add_span("top", "-", "none")
        add_span("top_cls", "-", "none")

    # ---- Drift
    att, st, att_lim, sky_lim = d.get("att"), d.get("att_state", ""), d.get("att_lim", math.inf), \
        d.get("sky_lim", math.inf)
    if _fin(att):
        att_cell = (f"{att:.2f}", "warning" if att > att_lim else "normal")
    elif st == "STOPPED":
        att_cell = ("stopped", "warning")
    elif st == "MEASURING":
        att_cell = ("measuring", "none")
    else:
        att_cell = ("-", "none")
    add_values("att", ship(att_cell))

    def sky_cell(fd):
        v = fd.get("sky")
        if v is None:
            return ("n/a", "none") if _fin(att) else ("-", "none")
        return (f"{v:+.2f}", "warning" if abs(v) > sky_lim else "normal")
    add_values("sky", [sky_cell(fd) for fd in faces] + [("", "none")])

    # ---- Plan (the caller's lines, its colours)
    plan = [] if idle else list(d.get("plan") or [])
    if plan:
        rows.append({"kind": "title", "key": "title_Plan", "label": "Plan"})
        for i, (text, col) in enumerate(plan):
            rows.append({"kind": "line", "key": f"plan{i}", "text": str(text), "state": "normal",
                         "color": QColor(col) if col is not None else None})
    return rows


class RadarStatusV2(QWidget):
    """RADAR STATUS V2: the table by face. Fed with set_digest(radar_schematic.digest(...)) by RadarStatusPanel."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._fm = QFontMetrics(self.font())
        self._d: Optional[dict] = None
        self._idle = True
        self._name = ""
        self._overheat = False
        self._rows: List[dict] = build_rows(None, idle=True)
        self._geo: List[Tuple[int, int, dict, List[str]]] = []   # (top, height, row, label lines) as laid out
        self._head_y = (0, 0)                                   # the column header line (top, height)
        self._h = 0
        self.on_height: Optional[Callable[[], None]] = None     # told when the height changes (the holder's sync)
        self._layout()

    # ------------------------------------------------------------------------------------------------- interface
    def set_idle(self) -> None:
        """No radar running: the grid with no values."""
        self._d, self._idle, self._name, self._overheat = None, True, "", False
        self._rows = build_rows(None, idle=True)
        self._layout()
        self.update()

    def set_digest(self, d: dict, repaint: bool = True) -> None:
        """The figures of radar_schematic.digest (computed once for every view)."""
        self._d, self._idle = d, False
        self._name = str(d.get("name", ""))
        self._overheat = bool(d.get("overheat"))
        self._rows = build_rows(d)
        self._layout()
        if repaint:
            self.update()

    def rows(self) -> List[dict]:
        """The rows shown (build_rows' result)."""
        return list(self._rows)

    def cell(self, key: str, column: str) -> Tuple[str, str]:
        """(text, state) of a quantity's value in a column (F0-F3, All)."""
        for r in self._rows:
            if r.get("key") == key and r["kind"] == "values":
                return tuple(r["cells"][COLUMNS.index(column)])
        raise KeyError(key)

    @staticmethod
    def color_of(state: str) -> QColor:
        return QColor(STATE_COLOR.get(state, T.TEXT))

    def sizeHint(self) -> QSize:
        from ui import theme
        return QSize(round(330 * theme.hmi_scale()), self._h)

    def minimumSizeHint(self) -> QSize:
        from ui import theme
        return QSize(round(260 * theme.hmi_scale()), self._h)

    # ------------------------------------------------------------------------------------------------- layout
    @staticmethod
    def _k() -> float:
        from ui import theme
        return theme.hmi_scale()

    def _metrics(self):
        """(pad, char width, line height, value column width, unit column width, label column width, x of F0's
        column) at the width now."""
        fm, k = self._fm, self._k()
        pad = round(PAD_PX * k)
        ch = fm.horizontalAdvance("0")
        lh = fm.height()
        vw, uw = ch * VALUE_CH, ch * UNIT_CH
        w = self.width() - 2 * pad
        lw = max(ch * 6, w - uw - len(COLUMNS) * (vw + ch))
        x_vals = pad + lw + uw + ch
        return pad, ch, lh, vw, uw, lw, x_vals

    def _wrap(self, text: str, width: int) -> List[str]:
        """text on whole words in lines of width px at most (a word longer than the width alone on its line)."""
        fm, lines, cur = self._fm, [], ""
        for word in text.split():
            t = f"{cur} {word}" if cur else word
            if cur and fm.horizontalAdvance(t) > width:
                lines.append(cur)
                cur = word
            else:
                cur = t
        return lines + [cur] if cur else lines or [""]

    def _layout(self) -> None:
        pad, ch, lh, vw, uw, lw, x_vals = self._metrics()
        k = self._k()
        gap, sgap = round(ROW_GAP_PX * k), round(SECTION_GAP_PX * k)
        y = pad + lh + gap                     # the ship's name, OVERHEAT
        self._head_y = (y, lh)
        y += lh + gap                          # the columns' header
        geo = []
        for r in self._rows:
            if r["kind"] == "title":
                y += sgap
                geo.append((y, lh, r, [r["label"]]))
                y += lh + gap
            elif r["kind"] == "line":
                geo.append((y, lh, r, []))
                y += lh + gap
            else:
                lines = self._wrap(r["label"], lw - ch)
                h = len(lines) * lh
                geo.append((y, h, r, lines))
                y += h + gap
        y += sgap
        self._legend_y = y
        y += lh + pad
        self._geo = geo
        if y != self._h:
            self._h = y
            self.setFixedHeight(y)
            self.updateGeometry()
            if self.on_height is not None:
                self.on_height()

    def resizeEvent(self, ev) -> None:
        self._layout()
        super().resizeEvent(ev)

    def changeEvent(self, ev) -> None:
        if ev.type() == QEvent.FontChange:     # (HMI SIZE: the application's font)
            self._fm = QFontMetrics(self.font())
            self._layout()
            self.update()
        super().changeEvent(ev)

    # ------------------------------------------------------------------------------------------------- tooltips
    def _tip_at(self, x: int, y: int) -> str:
        pad, ch, lh, vw, uw, lw, x_vals = self._metrics()
        hy, hh = self._head_y
        if hy <= y < hy + hh:
            for i, c in enumerate(COLUMNS):
                cx = x_vals + i * (vw + ch)
                if cx - ch <= x < cx + vw:
                    return COLUMN_TIPS[c]
            return ""
        if self._legend_y <= y:
            return "Colour of a value: its state (normal, warning, alarm, no data); thresholds in each row's tip"
        for top, h, r, _lines in self._geo:
            if top <= y < top + h:
                key = r.get("key", "")
                if key in QUANTITY:
                    q = QUANTITY[key]
                    unit = f" ({q[3]})" if q[3] else ""
                    return f"{q[2]}{unit}\n{q[4]}\nSource: {q[5]}"
                if key.startswith("plan"):
                    return f"Plan\n{PLAN_TIP[0]}\nSource: {PLAN_TIP[1]}"
                if key.startswith("title_"):
                    return r["label"]
        return ""

    def event(self, ev) -> bool:
        if ev.type() == QEvent.ToolTip:
            tip = self._tip_at(ev.pos().x(), ev.pos().y())
            if tip:
                QToolTip.showText(ev.globalPos(), tip, self)
            else:
                QToolTip.hideText()
                ev.ignore()
            return True
        return super().event(ev)

    # ------------------------------------------------------------------------------------------------- drawing
    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.SURFACE))
        fm = self._fm
        asc = fm.ascent()
        pad, ch, lh, vw, uw, lw, x_vals = self._metrics()
        w = self.width() - 2 * pad
        right = pad + w
        # the ship's name, OVERHEAT on the right
        y = pad
        flag = "OVERHEAT" if self._overheat else ""
        p.setPen(QColor(T.TEXT))
        p.drawText(pad, y + asc, fm.elidedText(self._name, Qt.ElideRight, w - fm.horizontalAdvance(" " + flag)))
        if flag:
            p.setPen(self.color_of("alarm"))
            p.drawText(right - fm.horizontalAdvance(flag), y + asc, flag)
        # the columns' header
        hy, _hh = self._head_y
        p.setPen(QColor(T.TEXT_2))
        p.drawText(QRectF(pad + lw, hy, uw, lh), Qt.AlignRight | Qt.AlignVCenter, "Unit")
        for i, c in enumerate(COLUMNS):
            p.drawText(QRectF(x_vals + i * (vw + ch), hy, vw, lh), Qt.AlignRight | Qt.AlignVCenter, c)
        for top, h, r, lines in self._geo:
            kind = r["kind"]
            if kind == "title":                    # a section: its title, a thin rule to the right
                p.setPen(QColor(T.TEXT_2))
                t = r["label"].upper()
                p.drawText(pad, top + asc, t)
                p.setPen(QColor(T.LINE))
                x1 = pad + fm.horizontalAdvance(t + " ")
                p.drawLine(x1, top + lh // 2, right, top + lh // 2)
                continue
            if kind == "line":
                p.setPen(r["color"] if r.get("color") is not None else self.color_of(r["state"]))
                p.drawText(pad, top + asc, fm.elidedText(r["text"], Qt.ElideRight, w))
                continue
            p.setPen(QColor(T.TEXT_2))             # the label, wrapped; the unit and values on its last line
            for i, line in enumerate(lines):
                p.drawText(pad, top + i * lh + asc, line)
            ly = top + h - lh
            p.drawText(QRectF(pad + lw, ly, uw, lh), Qt.AlignRight | Qt.AlignVCenter, r["unit"])
            if kind == "values":
                for i, (text, state) in enumerate(r["cells"]):
                    if not text:
                        continue
                    cx = x_vals + i * (vw + ch)
                    p.setPen(self.color_of(state))
                    # (a word longer than its column, "measuring": right-aligned, it runs left into the free cells)
                    p.drawText(QRectF(cx + vw - max(vw, fm.horizontalAdvance(text)), ly,
                                      max(vw, fm.horizontalAdvance(text)), lh), Qt.AlignRight | Qt.AlignVCenter, text)
            else:                                  # span: the words over the value columns
                p.setPen(self.color_of(r["state"]))
                p.drawText(QRectF(x_vals, ly, right - x_vals, lh), Qt.AlignLeft | Qt.AlignVCenter,
                           fm.elidedText(r["text"], Qt.ElideRight, right - x_vals))
        # the legend
        y = self._legend_y
        x = pad
        p.setPen(QColor(T.TEXT_2))
        p.drawText(x, y + asc, "Colour:")
        x += fm.horizontalAdvance("Colour: ")
        for text, state in LEGEND:
            if x + fm.horizontalAdvance(text) > right:
                break
            p.setPen(self.color_of(state))
            p.drawText(x, y + asc, text)
            x += fm.horizontalAdvance(text + "  ")
        p.end()
