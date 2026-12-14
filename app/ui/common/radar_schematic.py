#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR STATUS as a schematic (user, 13 December 2026: "a schematic of how the radar works, with the key values written
on the elements", after three equipment mimics: a submarine's diesel plant, a spacecraft's electrical and fluids
panels). A mimic diagram drawn with QPainter in one widget, in the mission look (black, thin outlined blocks, legends
in grey capitals, values in green, amber / red for the states that need attention):

  bus      COOLING: the coolant bus (water's colour, commodity table) feeding each face; power into the
           transmitters in the table's "other" colour
  columns  four identical columns F0-F3, top to bottom along the radar's flow:
             FACE    the face, its shedding tag (P5 / P4, OVH), the sky noise gap (dB) and the thermal buffer's fill
                     as an arc gauge (ticks at the shedding thresholds P5 / P4)
             TX S / TX KU   transmit duty per band (blue power arrows in, the band's RF line out)
             PROC / MEM     signal processing load and memory bandwidth (the echoes in)
             DETECT  looks, detections, false alarms, looks lost per second
             CONF    confirmations, rejections, eclipsed confirmations per second, 95 % latency gauge (tick = req)
  ALL      a fifth column, every face summed or worst, with the trends of the last TREND_S (sparklines): the attitude
           turned since t_nav (arc gauge, tick = alert), TX mean S / Ku, MEM worst, detections / false alarms summed,
           confirmations summed and the worst LAT95/REQ
  TRACKER  the four CONF columns flow into it: tracks held (TWS / Ku split bar, trend), opened / lost / dropped per
           minute, the probable classes counted, the top threat with its classes (split bar)
  PLAN     the plan lines given by the caller.

The loads are small (TX S about 1 %, TX Ku 0.1-0.5 %, PROC about 0.01 %, MEM about 6.5 %): figures with enough
decimals (fmt_pc) and bars on a log scale from 0.01 % to 100 % (ticks at 0.1, 1 and 10 %). Colours: a load amber from
LOAD_WARN, red from LOAD_ALERT; heat amber from P5, red from P4 and at overheat; lost looks / tracks amber above 0;
latency amber above req; attitude and sky amber above their alerts; top threat amber at level 2, red from 3.

The static layer (frames, arrows, legends) is cached in a QPixmap per size; the values are drawn over it.
"""
from __future__ import annotations

import math
import time
from collections import deque
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

from infra.params import P
from ui.theme import tokens as T

C_BG = QColor(T.SURFACE)
C_FRAME = QColor(T.LINE_2)
C_FRAME_2 = QColor(T.LINE)
C_TEXT = QColor(T.TEXT)
C_LEGEND = QColor(T.TEXT_2)
C_OFF = QColor(T.TEXT_3)
C_OK = QColor(T.DATA)
C_WARN = QColor(T.CAUTION)
C_ALERT = QColor(T.WARNING)
C_KU = QColor(T.FOCUS)
C_TRACK = QColor("#15181b")                 # a bar's empty track
C_COOL = QColor(T.COOLANT_COLOR)            # the cooling bus and feeds: the coolant as water (commodity table,
                                            # user 13 December 2026)
C_POWER = QColor(T.COMMODITY_COLORS["other"])   # the power into the transmitters (no commodity: the table's other)
# (every colour of this schematic: Documentation/game_ui/Schematic_colors.md)
C_RF_S = QColor("#2f9a62")                  # the S band's RF line (the values' green, darker)
C_RF_KU = QColor("#2f95aa")                 # the Ku band's RF line (cyan, darker)
C_FLOW = QColor(T.LINE_2)                   # the data's flow (echoes, detections, confirmations)

# a load amber from, red from; the tracks' lag shown above (tool.display.status_*, shared by the three views)
LOAD_WARN = float(P.get("tool.display.status_load_warn"))
LOAD_ALERT = float(P.get("tool.display.status_load_alert"))
LAG_WARN_S = float(P.get("tool.display.status_lag_warn_s"))
SHED_TAG = {1: "P5", 2: "P4"}
TREND_S = 60.0                              # s of wall time in the sparklines
LOG_DECADES = 4                             # the log bars: 0.01 % .. 100 %

PAD = 4
GAP = 6                                     # between columns
ARROW = 11                                  # the vertical room of an arrow between two blocks
BAR = 3
ROW_H = {"head": 45, "tx": 36, "proc": 36, "det": 58, "conf": 60}
ROWS = ("head", "tx", "proc", "det", "conf")
ALL_MIN_CH = 11                             # the ALL FACES column only when every column holds this many characters
ARC_R = 17                                  # the arc gauges' radius


def _fin(x) -> bool:
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def level(x, warn: float = LOAD_WARN, alert: float = LOAD_ALERT) -> QColor:
    if not _fin(x):
        return C_OFF
    return C_ALERT if x >= alert else C_WARN if x >= warn else C_OK


def fmt_pc(x) -> str:
    """A fraction as a short percentage readable when small: 12%, 6.5%, 0.36%, .012%."""
    if not _fin(x):
        return "-"
    v = 100.0 * x
    if v <= 0.0:
        return "0%"
    if v >= 9.95:
        return f"{v:.0f}%"
    if v >= 0.995:
        return f"{v:.1f}%"
    if v >= 0.1:
        return f"{v:.2f}%"
    if v >= 0.0005:
        return f"{v:.3f}".lstrip("0") + "%"
    return "<.001%"


def log_frac(x) -> float:
    """A fraction on the log bars: 0.01 % -> 0, 100 % -> 1 (0 and below: empty)."""
    if not _fin(x) or x <= 0.0:
        return 0.0
    return min(max((math.log10(x) + LOG_DECADES) / LOG_DECADES, 0.0), 1.0)


def fmt_rate(x) -> str:
    if not _fin(x):
        return "-"
    return f"{x:.0f}" if abs(x) >= 999.5 else f"{x:.1f}"


def digest(name: str, load: Optional[dict], thermal: Optional[dict], rates: Optional[dict],
           latency: Optional[dict], track_stats: Optional[dict], tracks: Optional[list],
           drift, plan_line, carried_s: float = 0.0) -> dict:
    """The radar layer's raw figures digested for the RADAR STATUS views (the schematic and V2, radar_status_v2.py):
    per face, the drift, the tracks, the plan and the ALL FACES figures (rates summed, transmit time mean, loads and
    heat worst, the worst latency against its required)."""
    from radar.loop.schedule import SHED_P4, SHED_P5
    from truth import radar_drift as rd
    load, thermal, rates, latency = load or {}, thermal or {}, rates or {}, latency or {}
    d: dict = {"name": (name or "").upper(), "lag": carried_s if carried_s > LAG_WARN_S else 0.0,
               "p5": SHED_P5, "p4": SHED_P4, "faces": []}
    overheat = False
    for f in range(4):
        ld, r = load.get(f, {}), rates.get(f, {})
        heat, lv, over = (tuple(thermal.get(f, ())) + (math.nan, 0, False))[:3]
        overheat |= bool(over)
        q95, req = (tuple(latency.get(f, ())) + (math.nan, math.nan))[:2]
        d["faces"].append({
            "tx_s": ld.get("tx_S", math.nan), "tx_ku": ld.get("tx_Ku", math.nan),
            "proc": ld.get("load", math.nan), "mem": ld.get("mem_frac", math.nan),
            "heat": heat, "shed": int(lv or 0), "over": bool(over),
            "look": r.get("looks_per_s", 0.0), "det": r.get("detections_per_s", 0.0),
            "fa": r.get("false_alarms_per_s", 0.0), "lost": r.get("lost_per_s", 0.0),
            "conf": r.get("confirmed_per_s", 0.0), "rej": r.get("rejected_per_s", 0.0),
            "ecl": r.get("conf_eclipsed_per_s", 0.0), "q95": q95, "req": req, "sky": None})
    d["overheat"] = overheat
    # the drift: the attitude since t_nav and the sky per face
    val, err = (tuple(drift) + (None, None))[:2] if drift else (None, None)
    d["att"], d["att_state"], d["att_lim"], d["sky_lim"] = math.nan, "", rd.ATT_ALERT_DEG, rd.SKY_ALERT_DB
    if err:
        d["att_state"] = "STOPPED"
    elif val is None:
        d["att_state"] = "MEASURING"
    else:
        _t, att, sky = val
        d["att"] = att
        for f in range(4):
            d["faces"][f]["sky"] = (sky or {}).get(f)
    # the tracks
    ts_ = track_stats or {}
    d["trk"] = dict(ts_) if ts_ else None
    trs = [t for t in (tracks or []) if t.get("class_probs")]
    d["classes"], d["top"] = [], None
    if trs:
        cnt: Dict[str, int] = {}
        for t in trs:
            c = max(t["class_probs"], key=t["class_probs"].get)
            cnt[c] = cnt.get(c, 0) + 1
        d["classes"] = sorted(cnt.items())
        from ui.common.sim_view import track_name
        top = max(trs, key=lambda t: (t["level"], -t["track"]))
        d["top"] = (track_name(top["track"]), int(top["level"]),
                    sorted(top["class_probs"].items(), key=lambda kv: -kv[1])[:3])
    # the plan
    if isinstance(plan_line, str):
        plan = [(plan_line, None)]
    elif isinstance(plan_line, tuple) and len(plan_line) == 2 and isinstance(plan_line[0], str):
        plan = [plan_line]
    else:
        plan = list(plan_line or [])
    d["plan"] = [(str(t), QColor(c) if c else C_TEXT) for t, c in plan]
    # the totals (ALL FACES)
    fs = d["faces"]

    def _mean(k):
        v = [x[k] for x in fs if _fin(x[k])]
        return sum(v) / len(v) if v else math.nan

    def _max(k):
        v = [x[k] for x in fs if _fin(x[k])]
        return max(v) if v else math.nan
    lat = [(x["q95"], x["req"]) for x in fs if _fin(x["q95"]) and _fin(x["req"]) and x["req"] > 0]
    d["all"] = {"tx_s": _mean("tx_s"), "tx_ku": _mean("tx_ku"), "mem": _max("mem"), "proc": _max("proc"),
                "det": sum(x["det"] for x in fs), "fa": sum(x["fa"] for x in fs),
                "look": sum(x["look"] for x in fs), "lost": sum(x["lost"] for x in fs),
                "conf": sum(x["conf"] for x in fs),
                "lat": max(lat, key=lambda qr: qr[0] / qr[1]) if lat else None,
                # (RADAR STATUS V2: the rejections and eclipsed confirmations summed, the heat and shedding worst)
                "rej": sum(x["rej"] for x in fs), "ecl": sum(x["ecl"] for x in fs), "heat": _max("heat"),
                "shed": max(x["shed"] for x in fs), "over": overheat}
    d["carried_s"] = float(carried_s or 0.0)
    return d


class _Trend:
    """A ring buffer of (wall time, value) over the last TREND_S."""
    __slots__ = ("buf",)

    def __init__(self):
        self.buf: deque = deque(maxlen=600)

    def add(self, t: float, v) -> None:
        if _fin(v):
            self.buf.append((t, float(v)))
        while self.buf and self.buf[0][0] < t - TREND_S:
            self.buf.popleft()

    def clear(self) -> None:
        self.buf.clear()


class RadarSchematic(QWidget):
    """The schematic view of RADAR STATUS. update_status takes the radar layer's raw figures (as RadarStatusPanel)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._fm = QFontMetrics(self._base_font())
        self._d: Optional[dict] = None          # the digested figures; None: idle
        self._static: Optional[QPixmap] = None
        self._static_key = None
        self._trends: Dict[str, _Trend] = {k: _Trend() for k in
                                           ("tx_s", "tx_ku", "mem", "det", "fa", "conf", "tracks")}
        self._h = 0
        self._set_height()

    # ------------------------------------------------------------------------------------------------- interface
    def set_idle(self) -> None:
        """No radar running: the schematic drawn all the same, with no values (user, 13 December 2026: shown at the
        application's start, a mission loaded or not)."""
        for tr in self._trends.values():
            tr.clear()
        self.update_status("", None, None, None, None, None, None, None, [("NO RADAR RUNNING", T.TEXT_2)])
        self._d["att_state"] = ""
        for tr in self._trends.values():
            tr.clear()
        self._set_height()
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(round(330 * self._k()), self._h)

    def minimumSizeHint(self) -> QSize:
        return QSize(round(260 * self._k()), self._h)

    # HMI SIZE (user, 13 December 2026): the schematic laid out and drawn at the base size (its pixel constants, the
    # font at its base point size), then scaled by the HMI's scale as a whole (the painter scaled, the widget's height
    # the layout's times the scale): its blocks and their texts keep their proportions at every size
    @staticmethod
    def _k() -> float:
        from ui import theme
        return theme.hmi_scale()

    def _base_font(self) -> QFont:
        f = QFont(self.font())
        k = self._k()
        if k != 1.0 and f.pointSizeF() > 0:
            f.setPointSizeF(f.pointSizeF() / k)
        return f

    def _lw(self) -> float:
        """The width in the layout's (base) units."""
        return self.width() / self._k()

    def update_status(self, name: str, load: Optional[dict], thermal: Optional[dict], rates: Optional[dict],
                      latency: Optional[dict], track_stats: Optional[dict], tracks: Optional[list],
                      drift, plan_line, carried_s: float = 0.0, repaint: bool = True,
                      digested: Optional[dict] = None) -> None:
        """The raw figures (see radar_status.RadarStatusPanel.update_status). The trends are sampled at each call;
        repaint False: digest and sample only (the table is shown). digested: digest()'s result of the same figures
        when the caller already has it (RADAR STATUS V2 shares it)."""
        d = digested if digested is not None else digest(name, load, thermal, rates, latency, track_stats, tracks,
                                                         drift, plan_line, carried_s)
        now = time.monotonic()
        a = d["all"]
        for k in ("tx_s", "tx_ku", "mem", "det", "fa", "conf"):
            self._trends[k].add(now, a[k])
        self._trends["tracks"].add(now, (d["trk"] or {}).get("tracks", math.nan))
        self._d = d
        self._set_height()
        if repaint:
            self.update()

    # ------------------------------------------------------------------------------------------------- layout
    def _set_height(self) -> None:
        h = int(round(self._layout_height() * self._k()))
        if h != self._h:
            self._h = h
            self.setFixedHeight(h)
            self.updateGeometry()

    def _tracker_h(self) -> int:
        lh = self._fm.height()
        return 3 + lh + 2 + BAR + 3 + 3 * lh + 2 + BAR + 3

    def _layout_height(self) -> int:
        lh = self._fm.height()
        if self._d is None:
            return PAD + lh + PAD
        n_plan = len(self._d["plan"]) + (0 if self._wide() else 1)       # (narrow: the ATT line too)
        return (self._grid_top() + sum(ROW_H[r] for r in ROWS) + ARROW * (len(ROWS) - 1) + ARROW + 2
                + self._tracker_h() + (6 + n_plan * (lh + 1) if n_plan else 0) + PAD)

    def _grid_top(self) -> int:
        lh = self._fm.height()
        return PAD + lh + 8 + ARROW            # header line, the bus, its arrows

    def _wide(self) -> bool:
        """The ALL FACES column shown: five columns of ALL_MIN_CH characters fit (else four, its ATT on a line)."""
        return (self._lw() - 2 * PAD - 4 * GAP) / 5.0 >= self._fm.horizontalAdvance("M" * ALL_MIN_CH) + 6

    def _columns(self) -> List[Tuple[float, float]]:
        w = self._lw() - 2 * PAD
        n = 5 if self._wide() else 4
        cw = (w - (n - 1) * GAP) / n
        return [(PAD + i * (cw + GAP), cw) for i in range(n)]

    def resizeEvent(self, ev) -> None:
        self._set_height()
        super().resizeEvent(ev)

    def _row_tops(self) -> Dict[str, int]:
        y, out = self._grid_top(), {}
        for r in ROWS:
            out[r] = y
            y += ROW_H[r] + ARROW
        out["tracker"] = y + 2
        return out

    # ------------------------------------------------------------------------------------------------- drawing
    def changeEvent(self, ev) -> None:
        if ev.type() == ev.FontChange:
            self._fm = QFontMetrics(self._base_font())
            self._static = None
            self._set_height()
        super().changeEvent(ev)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        fm = self._fm
        k = self._k()
        if self._d is None:
            p.fillRect(self.rect(), C_BG)
            p.scale(k, k)
            p.setFont(self._base_font())
            p.setPen(C_LEGEND)
            p.drawText(PAD, PAD + fm.ascent(), "NO RADAR RUNNING")
            p.end()
            return
        key = (self.width(), self.height(), fm.height(), k)
        if self._static is None or self._static_key != key:
            self._static = self._draw_static()
            self._static_key = key
        p.drawPixmap(0, 0, self._static)
        p.scale(k, k)
        p.setFont(self._base_font())
        p.setRenderHint(QPainter.Antialiasing, False)
        self._draw_values(p)
        p.end()

    # ---- helpers
    @staticmethod
    def _arrow(p: QPainter, x0: float, y0: float, x1: float, y1: float, c: QColor, head: float = 4.0) -> None:
        p.setPen(QPen(c, 1))
        p.drawLine(QPointF(x0, y0), QPointF(x1, y1 - head))
        dx, dy = x1 - x0, y1 - y0
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        tri = QPolygonF([QPointF(x1, y1), QPointF(x1 - head * ux + 0.6 * head * uy, y1 - head * uy - 0.6 * head * ux),
                         QPointF(x1 - head * ux - 0.6 * head * uy, y1 - head * uy + 0.6 * head * ux)])
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawPolygon(tri)
        p.setBrush(Qt.NoBrush)

    def _text(self, p, x, y, w, text, c, align=Qt.AlignLeft, elide=True) -> None:
        """A text in (x, y, w, line): elided (a legend, a name) or whole (a value: never cut, its colour tells)."""
        p.setPen(c)
        fm = self._fm
        if elide:
            text = fm.elidedText(text, Qt.ElideRight, int(w))
        p.drawText(QRectF(x, y, w, fm.height()), align | Qt.AlignVCenter | Qt.TextDontClip, text)

    def _legend(self, p, x, y, w, text, c=C_LEGEND) -> None:
        """A legend: whole or not at all."""
        if self._fm.horizontalAdvance(text) <= w:
            self._text(p, x, y, w, text, c, elide=False)

    def _kv(self, p, x, y, w, legend, value, c) -> None:
        """A legend left in grey (whole or not at all), its value right in its colour."""
        self._text(p, x, y, w, value, c, Qt.AlignRight, elide=False)
        self._legend(p, x, y, w - self._fm.horizontalAdvance(value + " "), legend)

    @staticmethod
    def _bar(p, x, y, w, frac, c, ticks=(), centred=False) -> None:
        p.fillRect(QRectF(x, y, w, BAR), C_TRACK)
        if _fin(frac):
            f = min(max(frac, 0.0), 1.0)
            if centred:
                a, b = sorted((0.5, f))
                p.fillRect(QRectF(x + a * w, y, max((b - a) * w, 1.0), BAR), c)
            elif f > 0:
                p.fillRect(QRectF(x, y, max(f * w, 1.0), BAR), c)
        p.setPen(QPen(C_FRAME, 1))
        for t in ticks:
            if 0.0 < t < 1.0:
                tx = int(x + t * w)
                p.drawLine(tx, int(y) - 1, tx, int(y) + BAR)

    def _arc(self, p, cx, cy, r, frac, c, ticks, text, tc) -> None:
        """A 270 degree arc gauge centred on (cx, cy), filled to frac (clamped), its ticks and its value inside."""
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        p.setPen(QPen(C_TRACK.lighter(180), 3, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(rect, 225 * 16, -270 * 16)
        if _fin(frac) and frac > 0:
            f = min(frac, 1.0)
            p.setPen(QPen(c, 3, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(rect, 225 * 16, int(-270 * 16 * f))
        p.setPen(QPen(C_LEGEND, 1))
        for t in ticks:
            a = math.radians(225.0 - 270.0 * t)
            p.drawLine(QPointF(cx + (r - 3) * math.cos(a), cy - (r - 3) * math.sin(a)),
                       QPointF(cx + (r + 3) * math.cos(a), cy - (r + 3) * math.sin(a)))
        p.setRenderHint(QPainter.Antialiasing, False)
        fm = self._fm
        p.setPen(tc)
        p.drawText(QRectF(cx - r - 4, cy - fm.height() / 2.0, 2 * r + 8, fm.height()), Qt.AlignCenter | Qt.TextDontClip,
                   text)

    def _spark(self, p, x, y, w, h, key, c, scale=None) -> None:
        """The trend of key over the last TREND_S in (x, y, w, h), scaled to its own maximum (or to scale)."""
        buf = self._trends[key].buf
        p.setPen(QPen(C_FRAME_2, 1))
        p.drawLine(int(x), int(y + h), int(x + w), int(y + h))
        if len(buf) < 2:
            return
        t1 = buf[-1][0]
        top = scale if scale else max(max(v for _t, v in buf), 1e-12)
        path = QPainterPath()
        for i, (t, v) in enumerate(buf):
            px = x + w * (1.0 - (t1 - t) / TREND_S)
            py = y + h - h * min(max(v / top, 0.0), 1.0)
            if i == 0:
                path.moveTo(px, py)
            else:
                path.lineTo(px, py)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(c, 1))
        p.drawPath(path)
        p.setRenderHint(QPainter.Antialiasing, False)

    # ---- the static layer
    def _draw_static(self) -> QPixmap:
        pm = QPixmap(self.width(), self.height())
        pm.fill(C_BG)
        p = QPainter(pm)
        p.scale(self._k(), self._k())
        p.setFont(self._base_font())
        fm = self._fm
        lh = fm.height()
        cols = self._columns()
        tops = self._row_tops()
        # the bus: cooling + power across the four faces, an arrow down into each
        bus_y = PAD + lh + 5
        x_a, x_b = cols[0][0], cols[3][0] + cols[3][1]
        p.setPen(QPen(C_COOL, 2))
        p.drawLine(int(x_a + 6), bus_y, int(x_b - 6), bus_y)
        lab = " COOLING "                     # (between the F0 and F1 feeds; elided when narrow)
        a0, a1 = cols[0][0] + cols[0][1] - 14, cols[1][0] + cols[1][1] - 14
        lab = fm.elidedText(lab, Qt.ElideRight, int(a1 - a0 - 6))
        lw = fm.horizontalAdvance(lab)
        lx = (a0 + a1 - lw) / 2.0
        p.fillRect(QRectF(lx, bus_y - lh / 2.0, lw, lh), C_BG)
        p.setPen(C_COOL)
        p.drawText(QRectF(lx, bus_y - lh / 2.0, lw, lh), Qt.AlignCenter, lab)
        for x, w in cols[:4]:
            self._arrow(p, x + w - 14, bus_y + 1, x + w - 14, tops["head"], C_COOL)
        if len(cols) > 4:
            self._text(p, cols[4][0], bus_y - lh / 2.0, cols[4][1], "ALL FACES", C_LEGEND, Qt.AlignCenter)
        half = lambda x, w: ((x, (w - 3) / 2.0), (x + (w + 3) / 2.0, (w - 3) / 2.0))
        for i, (x, w) in enumerate(cols):
            frame = C_FRAME if i < 4 else C_FRAME_2
            for r in ROWS:
                y = tops[r]
                if r in ("tx", "proc") and i < 4:   # (ALL FACES: one box per row, its trend across it: user 13 Dec)
                    for (hx, hw) in half(x, w):
                        p.setPen(QPen(frame, 1))
                        p.drawRect(QRectF(hx, y, hw, ROW_H[r]).adjusted(0.5, 0.5, -0.5, -0.5))
                else:
                    p.setPen(QPen(frame, 1))
                    p.drawRect(QRectF(x, y, w, ROW_H[r]).adjusted(0.5, 0.5, -0.5, -0.5))
            if i == 4:
                continue
            (sx, sw), (kx, kw) = half(x, w)
            # power into the transmitters (blue), the bands' RF out to the processing (green S, cyan Ku)
            hb = tops["head"] + ROW_H["head"]
            self._arrow(p, sx + sw / 2, hb, sx + sw / 2, tops["tx"], C_POWER)
            self._arrow(p, kx + kw / 2, hb, kx + kw / 2, tops["tx"], C_POWER)
            tb = tops["tx"] + ROW_H["tx"]
            self._arrow(p, sx + sw / 2, tb, sx + sw / 2, tops["proc"], C_RF_S)
            self._arrow(p, kx + kw / 2, tb, kx + kw / 2, tops["proc"], C_RF_KU)
            # the data: processing -> detection -> confirmation -> tracker
            cx = x + w / 2
            for a, b in (("proc", "det"), ("det", "conf")):
                self._arrow(p, cx, tops[a] + ROW_H[a], cx, tops[b], C_FLOW)
            self._arrow(p, cx, tops["conf"] + ROW_H["conf"], cx, tops["tracker"], C_FLOW)
            # the fixed legends
            for (hx, hw), (long_, short) in zip(((sx, sw), (kx, kw)), (("TX S", "S"), ("TX KU", "KU"))):
                self._legend(p, hx + 3, tops["tx"] + 2, hw - 6,
                             long_ if fm.horizontalAdvance(long_) <= hw - 6 else short)
            for (hx, hw), (long_, short) in zip(((sx, sw), (kx, kw)), (("PROC", "PRC"), ("MEM", "MEM"))):
                self._legend(p, hx + 3, tops["proc"] + 2, hw - 6,
                             long_ if fm.horizontalAdvance(long_) <= hw - 6 else short)
        # the tracker spanning the four face columns, the ALL column's trend of tracks beside it
        x_t, y_t = cols[0][0], tops["tracker"]
        p.setPen(QPen(C_FRAME, 1))
        p.drawRect(QRectF(x_t, y_t, x_b - x_t, self._tracker_h()).adjusted(0.5, 0.5, -0.5, -0.5))
        if len(cols) > 4:
            x4, w4 = cols[4]
            p.setPen(QPen(C_FRAME_2, 1))
            p.drawRect(QRectF(x4, y_t, w4, self._tracker_h()).adjusted(0.5, 0.5, -0.5, -0.5))
            # the ALL column's fixed legends
            self._legend(p, x4 + 3, tops["det"] + 3, w4 - 6, "SUM /S")
            self._legend(p, x4 + 3, y_t + 3, w4 - 6, "TRACKS")
        # under the tracker: a rule, then the PLAN (and, narrow, the ATT line)
        p.setPen(QPen(C_FRAME_2, 1))
        yp = y_t + self._tracker_h() + 3
        p.drawLine(int(cols[0][0]), yp, int(cols[-1][0] + cols[-1][1]), yp)
        p.end()
        return pm

    # ---- the values
    def _draw_values(self, p: QPainter) -> None:
        d = self._d
        fm = self._fm
        lh = fm.height()
        cols = self._columns()
        tops = self._row_tops()
        w_all = self._lw() - 2 * PAD
        # header: the ship's name, LAG and OVERHEAT on the right
        right = []
        if d["lag"]:
            right.append((f"LAG {d['lag']:.1f} s", C_WARN))
        if d["overheat"]:
            right.append(("OVERHEAT", C_ALERT))
        x = PAD + w_all
        for t, c in reversed(right):
            tw = fm.horizontalAdvance(t)
            x -= tw
            self._text(p, x, PAD, tw + 1, t, c)
            x -= fm.horizontalAdvance("  ")
        self._text(p, PAD, PAD, x - PAD, d["name"], C_TEXT)
        half = lambda x, w: ((x, (w - 3) / 2.0), (x + (w + 3) / 2.0, (w - 3) / 2.0))
        for f, (x, w) in enumerate(cols[:4]):
            fd = d["faces"][f]
            # FACE: name, tag, sky; the heat arc
            y = tops["head"]
            st = C_ALERT if fd["over"] else C_ALERT if fd["shed"] >= 2 else C_WARN if fd["shed"] == 1 else None
            if st is not None:
                p.setPen(QPen(st, 1))
                p.drawRect(QRectF(x, y, w, ROW_H["head"]).adjusted(0.5, 0.5, -0.5, -0.5))
            r = ARC_R
            acx, acy = x + w - r - 6, y + ROW_H["head"] / 2.0 + 1
            tw = acx - r - 4 - (x + 3)
            self._text(p, x + 3, y + 3, tw, f"F{f}", C_TEXT)
            tag = ("OVH", C_ALERT) if fd["over"] else (SHED_TAG[fd["shed"]], st) if fd["shed"] in SHED_TAG else None
            if tag:
                self._text(p, x + 3 + fm.horizontalAdvance(f"F{f} "), y + 3, tw - fm.horizontalAdvance(f"F{f} "),
                           *tag)
            self._legend(p, x + 3, y + 3 + lh, tw, "SKY dB")
            sky = fd["sky"]
            if sky is None:
                self._text(p, x + 3, y + 3 + 2 * lh, tw, "N/A" if _fin(d["att"]) else "-", C_OFF)
            else:
                self._text(p, x + 3, y + 3 + 2 * lh, tw, f"{sky:+.2f}", C_WARN if abs(sky) > d["sky_lim"] else C_OK,
                           elide=False)
            heat = fd["heat"]
            hc = C_ALERT if fd["over"] else level(heat, d["p5"], d["p4"])
            self._arc(p, acx, acy, r, heat, hc, (d["p5"], d["p4"]),
                      f"{100 * heat:.0f}" if _fin(heat) else "-", hc)
            # TX S / TX KU, PROC / MEM: value and log bar
            (sx, sw), (kx, kw) = half(x, w)
            for row, (ka, kb) in (("tx", ("tx_s", "tx_ku")), ("proc", ("proc", "mem"))):
                y = tops[row]
                for (hx, hw), k in zip(((sx, sw), (kx, kw)), (ka, kb)):
                    v = fd[k]
                    c = level(v)
                    if c is C_OK and k == "tx_ku":
                        c = C_KU
                    self._text(p, hx + 3, y + 2 + lh, hw - 6, fmt_pc(v), c, Qt.AlignRight, elide=False)
                    self._bar(p, hx + 3, y + 2 + 2 * lh + 2, hw - 6, log_frac(v), c, (0.25, 0.5, 0.75))
            # DETECT
            y = tops["det"] + 3
            lost = fd["lost"]
            for i, (lg, v, c) in enumerate((("LOOK", fd["look"], C_OK), ("DET", fd["det"], C_OK),
                                            ("FA", fd["fa"], C_OK),
                                            ("LOST", lost, C_WARN if lost > 0 else C_OK))):
                self._kv(p, x + 3, y + i * lh, w - 6, lg, fmt_rate(v), c)
            # CONF
            y = tops["conf"] + 3
            for i, (lg, v) in enumerate((("CONF", fd["conf"]), ("REJ", fd["rej"]), ("ECL", fd["ecl"]))):
                self._kv(p, x + 3, y + i * lh, w - 6, lg, fmt_rate(v), C_OK)
            q95, req = fd["q95"], fd["req"]
            yl = y + 3 * lh
            if _fin(q95) and _fin(req) and req > 0:
                lc = C_WARN if q95 > req else C_OK
                self._kv(p, x + 3, yl, w - 6, "LAT", f"{q95:.2f}s", lc)
                self._bar(p, x + 3, yl + lh + 1, w - 6, q95 / (2.0 * req), lc, (0.5,))
            else:
                self._kv(p, x + 3, yl, w - 6, "LAT", "-", C_OFF)
                self._bar(p, x + 3, yl + lh + 1, w - 6, math.nan, C_OFF, (0.5,))
        # ---- TRACKER
        self._draw_tracker(p, cols, tops["tracker"])
        y = tops["tracker"] + self._tracker_h() + 6
        if len(cols) > 4:
            self._draw_all(p, cols[4], tops)
        else:                                   # (narrow: no ALL column; the attitude on a line)
            att, lim = d["att"], d["att_lim"]
            lw = fm.horizontalAdvance("ATT SINCE T_NAV ")
            self._text(p, PAD, y, lw, "ATT SINCE T_NAV", C_LEGEND)
            if _fin(att):
                self._text(p, PAD + lw, y, w_all - lw, f"{att:.2f} deg", C_WARN if att > lim else C_OK)
            else:
                self._text(p, PAD + lw, y, w_all - lw, d["att_state"] or "-",
                           C_WARN if d["att_state"] == "STOPPED" else C_LEGEND)
            y += lh + 1
        # ---- PLAN
        if d["plan"]:
            lw = fm.horizontalAdvance("PLAN  ")
            self._text(p, PAD, y, lw, "PLAN", C_LEGEND)
            for i, (t, c) in enumerate(d["plan"]):
                self._text(p, PAD + lw, y + i * (lh + 1), w_all - lw, t, c)

    def _draw_all(self, p, col, tops) -> None:
        """The ALL FACES column: summed or worst, and the trends."""
        d = self._d
        fm = self._fm
        lh = fm.height()
        x, w = col
        a = d["all"]
        # ATT since t_nav: arc, tick at the alert (the arc's full scale: twice the alert)
        y = tops["head"]
        r = ARC_R
        acx, acy = x + w - r - 6, y + ROW_H["head"] / 2.0 + 1
        tw = acx - r - 4 - (x + 3)
        att, lim = d["att"], d["att_lim"]
        ac = C_WARN if _fin(att) and att > lim else C_OK
        self._legend(p, x + 3, y + 3, tw, "ATT")
        self._legend(p, x + 3, y + 3 + lh, tw, "SINCE")
        self._legend(p, x + 3, y + 3 + 2 * lh, tw, "T_NAV")
        if _fin(att):
            self._arc(p, acx, acy, r, att / (2.0 * lim), ac, (0.5,), f"{att:.2f}", ac)
            p.setPen(C_LEGEND)
            p.drawText(QRectF(acx - r, acy + r - 4, 2 * r, lh), Qt.AlignCenter, "DEG")
        else:
            st = d["att_state"]                    # (in the arc, not over the T_NAV legend: user 13 Dec 2026)
            self._arc(p, acx, acy, r, math.nan, C_OFF, (0.5,), st[:4] if st else "-",
                      C_WARN if st == "STOPPED" else (C_LEGEND if st else C_OFF))
        # TX mean S / Ku and their trends
        y = tops["tx"]
        s_t, k_t = fmt_pc(a["tx_s"]), fmt_pc(a["tx_ku"])
        self._text(p, x + 3, y + 2, w - 6, k_t, level(a["tx_ku"]) if level(a["tx_ku"]) is not C_OK else C_KU,
                   Qt.AlignRight, elide=False)
        room = w - 6 - fm.horizontalAdvance(k_t + " ")
        self._text(p, x + 3, y + 2, room, s_t, level(a["tx_s"]), Qt.AlignRight, elide=False)
        room -= fm.horizontalAdvance(s_t + " ")
        if room >= fm.horizontalAdvance("TX"):
            self._text(p, x + 3, y + 2, room, "TX", C_LEGEND)
        self._spark(p, x + 3, y + 3 + lh, w - 6, ROW_H["tx"] - lh - 7, "tx_s", C_OK)
        self._spark(p, x + 3, y + 3 + lh, w - 6, ROW_H["tx"] - lh - 7, "tx_ku", C_KU)
        # MEM worst and its trend (PROC worst on the legend's line)
        y = tops["proc"]
        self._kv(p, x + 3, y + 2, w - 6, "MEM", fmt_pc(a["mem"]), level(a["mem"]))
        self._spark(p, x + 3, y + 3 + lh, w - 6, ROW_H["proc"] - lh - 7, "mem", C_OK)
        # detections and false alarms summed, their trend
        y = tops["det"] + 3
        self._kv(p, x + 3, y + lh, w - 6, "DET", fmt_rate(a["det"]), C_OK)
        self._kv(p, x + 3, y + 2 * lh, w - 6, "FA", fmt_rate(a["fa"]), C_OK)
        sy = y + 3 * lh + 1
        sh = tops["det"] + ROW_H["det"] - 4 - sy
        self._spark(p, x + 3, sy, w - 6, sh, "det", C_OK)
        self._spark(p, x + 3, sy, w - 6, sh, "fa", C_LEGEND)
        # confirmations summed, the worst latency against the required
        y = tops["conf"] + 3
        self._kv(p, x + 3, y, w - 6, "CONF", fmt_rate(a["conf"]), C_OK)
        self._legend(p, x + 3, y + lh, w - 6, "LAT95/REQ")
        if a["lat"]:
            q95, req = a["lat"]
            self._text(p, x + 3, y + 2 * lh, w - 6, f"{q95:.2f}/{req:.2f}", C_WARN if q95 > req else C_OK,
                       Qt.AlignRight, elide=False)
        else:
            self._text(p, x + 3, y + 2 * lh, w - 6, "-", C_OFF, Qt.AlignRight)
        sy = y + 3 * lh + 1
        self._spark(p, x + 3, sy, w - 6, tops["conf"] + ROW_H["conf"] - 4 - sy, "conf", C_OK)
        # the tracks held and their trend, beside the tracker
        n = (d["trk"] or {}).get("tracks", math.nan)
        y0 = tops["tracker"]
        self._text(p, x + 3, y0 + 3, w - 6, f"{n:.0f}" if _fin(n) else "-", C_OK if _fin(n) else C_OFF,
                   Qt.AlignRight, elide=False)
        sy = y0 + 3 + lh + 2
        self._spark(p, x + 3, sy, w - 6, y0 + self._tracker_h() - 4 - sy, "tracks", C_OK)

    def _draw_tracker(self, p, cols, y0) -> None:
        d = self._d
        fm = self._fm
        lh = fm.height()
        x = cols[0][0] + 3
        w = cols[3][0] + cols[3][1] - 3 - x
        ts_ = d["trk"]
        y = y0 + 3
        if not ts_:
            self._text(p, x, y, w, "TRACKER", C_LEGEND)
            self._text(p, x, y + lh + BAR + 5, w, "NO TRACKS", C_OFF)
        else:
            n, tws, ku = ts_.get("tracks", 0), ts_.get("tws", 0), ts_.get("ku", 0)
            cells = [("TRACKER", C_LEGEND), (f"{n:.0f}", C_OK), ("TWS", C_LEGEND), (f"{tws:.0f}", C_OK),
                     ("KU", C_LEGEND), (f"{ku:.0f}", C_KU)]
            self._cells(p, x, y, w, cells)
            by = y + lh + 2
            p.fillRect(QRectF(x, by, w, BAR), C_TRACK)
            if tws + ku > 0:
                p.fillRect(QRectF(x, by, w * tws / (tws + ku), BAR), C_OK)
                p.fillRect(QRectF(x + w * tws / (tws + ku), by, w * ku / (tws + ku), BAR), C_KU)
            y = by + BAR + 3
            lost = ts_.get("lost_per_min", 0.0)
            self._cells(p, x, y, w, [("/MIN", C_LEGEND), ("OPEN", C_LEGEND),
                                     (f"{ts_.get('opened_per_min', 0.0):.1f}", C_OK),
                                     ("LOST", C_LEGEND), (f"{lost:.1f}", C_WARN if lost > 0 else C_OK),
                                     ("DROP", C_LEGEND), (f"{ts_.get('dropped_per_min', 0.0):.1f}", C_OK)])
            y += lh
            cells = [("CLASSES", C_LEGEND)]
            for k, v in d["classes"]:
                cells += [(str(k).upper(), C_TEXT), (str(v), C_OK)]
            if not d["classes"]:
                cells.append(("-", C_OFF))
            self._cells(p, x, y, w, cells)
            y += lh
            top = d["top"]
            if top:
                name, lvl, pr = top
                lvc = C_ALERT if lvl >= 3 else C_WARN if lvl >= 2 else C_OK
                cells = [("TOP", C_LEGEND), (name, C_TEXT), (f"L{lvl}", lvc)]
                cells += [(f"{str(k).upper()} {pv:.2f}", c) for (k, pv), c in zip(pr[:2], (C_TEXT, C_LEGEND))]
                self._cells(p, x, y, w, cells)
                by = y + lh + 2
                p.fillRect(QRectF(x, by, w, BAR), C_TRACK)
                xx = x
                for (_k, pv), c in zip(pr, (lvc, C_LEGEND, C_OFF)):
                    pw = max(min(pv, 1.0), 0.0) * w
                    if pw > 0:
                        p.fillRect(QRectF(xx, by, max(pw - 1, 1.0), BAR), c)
                    xx += pw
            else:
                self._cells(p, x, y, w, [("TOP", C_LEGEND), ("-", C_OFF)])

    def _cells(self, p, x0, y, w, cells) -> None:
        fm = self._fm
        x, sp = x0, fm.horizontalAdvance(" ")
        for i, (t, c) in enumerate(cells):
            if i:
                x += sp * (2 if c == C_LEGEND else 1)
            room = x0 + w - x
            if room <= sp:
                break
            t = fm.elidedText(t, Qt.ElideRight, int(room))
            p.setPen(c)
            p.drawText(QPointF(x, y + fm.ascent()), t)
            x += fm.horizontalAdvance(t)
