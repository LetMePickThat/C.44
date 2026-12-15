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

Layout (readability pass, user 15 December 2026): every block sized from its content and the font (its lines, its
bar, the arc gauge's radius from its figure's width), one inner margin for all (IX, IY), legends left and values
right-aligned in each block, the arrows only in the gaps between blocks; the COOLING legend leads its bus line; the
ALL FACES column shown only when its blocks' contents fit (_col_need). The schematic is top-aligned in its box; when
the box is taller than it needs, the arrows between the blocks lengthen (at most ARROW_GROW lines each).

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

# a load amber from, red from; the tracks' lag shown above (tool.display.status_*)
LOAD_WARN = float(P.get("tool.display.status_load_warn"))
LOAD_ALERT = float(P.get("tool.display.status_load_alert"))
LAG_WARN_S = float(P.get("tool.display.status_lag_warn_s"))
SHED_TAG = {1: "P5", 2: "P4"}
TREND_S = 60.0                              # s of wall time in the sparklines
LOG_DECADES = 4                             # the log bars: 0.01 % .. 100 %

# geometry, in the layout's base units (px at HMI SIZE 100 %; see _k)
PAD = 4                                     # the schematic's outer margin
GAP = 6                                     # between columns
HALF_GAP = 3                                # between the two half blocks of a column (TX S / TX KU, PROC / MEM)
IX = 4                                      # a block's inner margin, left and right
IY = 3                                      # a block's inner margin, top and bottom
ARROW = 12                                  # the least vertical room of an arrow between two blocks
ARROW_GROW = 1.5                            # the box taller than needed: each arrow longer by at most this many lines
N_GAPS = 6                                  # the arrows' gaps: bus > FACE > TX > PROC > DETECT > CONF > TRACKER
BAR = 3
ROWS = ("head", "tx", "proc", "det", "conf")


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
    """The radar layer's raw figures digested for the RADAR STATUS views (the schematic):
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
                # (the rejections and eclipsed confirmations summed, the heat and shedding worst: not drawn today)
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
    """The schematic of RADAR STATUS. update_status takes the radar layer's raw figures (see
    radar_status.RadarStatusPanel.update_status)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        # its least height its content's; taller when its box gives room (the arrows lengthen, see _geom)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self._fm = QFontMetrics(self._base_font())
        self._d: Optional[dict] = None          # the digested figures; None: idle
        self._static: Optional[QPixmap] = None
        self._static_key = None
        self._geo: Optional[dict] = None
        self._geo_key = None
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
        repaint False: digest and sample only. digested: digest()'s result of the same figures when the caller
        already has it."""
        d = digested if digested is not None else digest(name, load, thermal, rates, latency, track_stats, tracks,
                                                         drift, plan_line, carried_s)
        now = time.monotonic()
        a = d["all"]
        for k in ("tx_s", "tx_ku", "mem", "det", "fa", "conf"):
            self._trends[k].add(now, a[k])
        self._trends["tracks"].add(now, (d["trk"] or {}).get("tracks", math.nan))
        self._d = d
        self._set_height()                      # (the plan's lines counted in the height)
        if repaint:
            self.update()

    # ------------------------------------------------------------------------------------------------- layout
    def _arc_r(self) -> int:
        """The arc gauges' radius: their figure ("0.00", "100") inside the ticks, whatever the font."""
        return int(math.ceil(self._fm.horizontalAdvance("0.00") / 2.0)) + 4

    def _rows_h(self) -> Dict[str, int]:
        """Each block's height from its lines (and its bar, its arc gauge), in base units."""
        lh, r = self._fm.height(), self._arc_r()
        return {"head": max(2 * IY + 3 * lh, 2 * IY + 2 * r + 4 + int(math.ceil(lh / 2.0))),   # (arc + DEG under it)
                "tx": 2 * IY + 2 * lh + 2 + BAR, "proc": 2 * IY + 2 * lh + 2 + BAR,
                "det": 2 * IY + 4 * lh,
                "conf": 2 * IY + 4 * lh + 2 + BAR,
                "tracker": 2 * IY + lh + 2 + BAR + 3 + 3 * lh + 2 + BAR}

    def _col_need(self) -> float:
        """The least width of a column whose blocks hold their contents whole (FACE: its legend and figure beside the
        arc gauge; TX / PROC: two half blocks of a legend or a figure; DETECT: a legend and a rate)."""
        fm = self._fm
        r = self._arc_r()
        head = 2 * IX + max(fm.horizontalAdvance(t) for t in ("SKY dB", "T_NAV", "+0.00", "F0 OVH")) + 4 + 2 * (r + 3)
        half = 2 * (2 * IX + max(fm.horizontalAdvance(t) for t in ("TX KU", "<.001%"))) + HALF_GAP
        kv = 2 * IX + fm.horizontalAdvance("LOOK 8888.8")
        return max(head, half, kv)

    def _wide(self) -> bool:
        """The ALL FACES column shown: five columns hold their contents (else four, its ATT on a line)."""
        return (self._lw() - 2 * PAD - 4 * GAP) / 5.0 >= self._col_need()

    def _columns(self) -> List[Tuple[float, float]]:
        w = self._lw() - 2 * PAD
        n = 5 if self._wide() else 4
        cw = (w - (n - 1) * GAP) / n
        return [(PAD + i * (cw + GAP), cw) for i in range(n)]

    def _foot_lines(self) -> int:
        if self._d is None:
            return 0
        return len(self._d["plan"]) + (0 if self._wide() else 1)       # (narrow: the ATT line too)

    def _layout(self, gap: int) -> dict:
        """The blocks' tops with this gap between them: {row: top}, "tracker", "rule", "foot", "total"."""
        lh = self._fm.height()
        rh = self._rows_h()
        y = PAD + lh + 2 + lh + gap             # the header line, the bus line, its arrows
        out: dict = {"bus_y": PAD + lh + 2 + lh // 2, "rh": rh, "gap": gap}
        for r in ROWS:
            out[r] = y
            y += rh[r] + gap
        out["tracker"] = y
        y += rh["tracker"] + 3
        out["rule"] = y
        y += 4
        out["foot"] = y
        n = self._foot_lines()
        out["total"] = y + n * (lh + 1) + PAD
        return out

    def _layout_height(self) -> int:
        lh = self._fm.height()
        if self._d is None:
            return PAD + lh + PAD
        return self._layout(ARROW)["total"]

    def _geom(self) -> dict:
        """The layout at the widget's size: the arrows lengthened evenly with the room beyond the least height."""
        key = (self.width(), self.height(), self._fm.height(), self._k(), self._foot_lines())
        if self._geo is None or self._geo_key != key:
            lh = self._fm.height()
            extra = max(0.0, self.height() / self._k() - self._layout(ARROW)["total"])
            gap = ARROW + int(min(extra / N_GAPS, ARROW_GROW * lh))
            self._geo, self._geo_key = self._layout(gap), key
        return self._geo

    def _set_height(self) -> None:
        h = int(math.ceil(self._layout_height() * self._k()))
        if h != self._h:
            self._h = h
            self.setMinimumHeight(h)
            self.updateGeometry()

    def resizeEvent(self, ev) -> None:
        self._set_height()                      # (the ALL FACES column on or off: the ATT line)
        super().resizeEvent(ev)

    def _arc_centre(self, x: float, w: float, top: float) -> Tuple[float, float]:
        r = self._arc_r()
        return x + w - IX - r - 3, top + IY + r + 3

    # ------------------------------------------------------------------------------------------------- drawing
    def changeEvent(self, ev) -> None:
        if ev.type() == ev.FontChange:
            self._fm = QFontMetrics(self._base_font())
            self._static = None
            self._geo = None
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
        key = (self.width(), self.height(), fm.height(), k, self._foot_lines())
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
        x0, x1 = round(x0) + 0.5, round(x1) + 0.5   # (on a pixel's centre: every arrow one line wide, none two)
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
        p.drawText(QRectF(cx - r, cy - fm.height() / 2.0, 2 * r, fm.height()), Qt.AlignCenter | Qt.TextDontClip,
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

    @staticmethod
    def _halves(x: float, w: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        hw = (w - HALF_GAP) / 2.0
        return (x, hw), (x + hw + HALF_GAP, hw)

    @staticmethod
    def _box(p, x, y, w, h, c) -> None:
        p.setPen(QPen(c, 1))
        p.drawRect(QRectF(x, y, w, h).adjusted(0.5, 0.5, -0.5, -0.5))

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
        g = self._geom()
        rh = g["rh"]
        r = self._arc_r()
        # the bus: the COOLING legend leading its line across the four faces, an arrow down into each face's heat
        # gauge (user, 15 December 2026: the legend no longer on the line)
        bus_y = g["bus_y"]
        x_b = cols[3][0] + cols[3][1]
        feeds = [self._arc_centre(x, w, 0)[0] for x, w in cols[:4]]
        lab = "COOLING"
        lab_x = cols[0][0] + IX
        lab_w = fm.horizontalAdvance(lab)
        if lab_x + lab_w + 6 <= feeds[0]:
            self._text(p, lab_x, bus_y - lh / 2.0, lab_w + 1, lab, C_COOL, elide=False)
            line_x0 = lab_x + lab_w + 6
        else:
            line_x0 = cols[0][0] + IX
        p.setPen(QPen(C_COOL, 2))
        p.drawLine(QPointF(line_x0, bus_y), QPointF(feeds[3], bus_y))
        for fx in feeds:
            self._arrow(p, fx, bus_y + 1, fx, g["head"], C_COOL)
        if len(cols) > 4:
            self._legend(p, cols[4][0] + IX, bus_y - lh / 2.0, cols[4][1] - 2 * IX, "ALL FACES")
        for i, (x, w) in enumerate(cols):
            frame = C_FRAME if i < 4 else C_FRAME_2
            for row in ROWS:
                y = g[row]
                if row in ("tx", "proc") and i < 4:   # (ALL FACES: one box per row, its trend across it: user 13 Dec)
                    for (hx, hw) in self._halves(x, w):
                        self._box(p, hx, y, hw, rh[row], frame)
                else:
                    self._box(p, x, y, w, rh[row], frame)
            if i == 4:
                continue
            (sx, sw), (kx, kw) = self._halves(x, w)
            # power into the transmitters (blue), the bands' RF out to the processing (green S, cyan Ku)
            hb = g["head"] + rh["head"]
            self._arrow(p, sx + sw / 2, hb, sx + sw / 2, g["tx"], C_POWER)
            self._arrow(p, kx + kw / 2, hb, kx + kw / 2, g["tx"], C_POWER)
            tb = g["tx"] + rh["tx"]
            self._arrow(p, sx + sw / 2, tb, sx + sw / 2, g["proc"], C_RF_S)
            self._arrow(p, kx + kw / 2, tb, kx + kw / 2, g["proc"], C_RF_KU)
            # the data: processing -> detection -> confirmation -> tracker
            cx = x + w / 2
            for a, b in (("proc", "det"), ("det", "conf"), ("conf", "tracker")):
                self._arrow(p, cx, g[a] + rh[a], cx, g[b], C_FLOW)
            # the fixed legends
            for (hx, hw), (long_, short) in zip(((sx, sw), (kx, kw)), (("TX S", "S"), ("TX KU", "KU"))):
                self._legend(p, hx + IX, g["tx"] + IY, hw - 2 * IX,
                             long_ if fm.horizontalAdvance(long_) <= hw - 2 * IX else short)
            for (hx, hw), (long_, short) in zip(((sx, sw), (kx, kw)), (("PROC", "PRC"), ("MEM", "MEM"))):
                self._legend(p, hx + IX, g["proc"] + IY, hw - 2 * IX,
                             long_ if fm.horizontalAdvance(long_) <= hw - 2 * IX else short)
        # the tracker spanning the four face columns, the ALL column's trend of tracks beside it
        x_t, y_t = cols[0][0], g["tracker"]
        self._box(p, x_t, y_t, x_b - x_t, rh["tracker"], C_FRAME)
        if len(cols) > 4:
            x4, w4 = cols[4]
            self._box(p, x4, y_t, w4, rh["tracker"], C_FRAME_2)
            # the ALL column's fixed legends
            for t, yy in (("ATT", 0), ("SINCE", 1), ("T_NAV", 2)):
                self._legend(p, x4 + IX, g["head"] + IY + yy * lh, self._arc_centre(x4, w4, 0)[0] - r - 4 - x4 - IX,
                             t)
            self._legend(p, x4 + IX, g["det"] + IY, w4 - 2 * IX, "SUM /S")
            self._legend(p, x4 + IX, g["conf"] + IY + lh, w4 - 2 * IX, "LAT95/REQ")
            self._legend(p, x4 + IX, y_t + IY, w4 - 2 * IX, "TRACKS")
        # under the tracker: a rule, then the PLAN (and, narrow, the ATT line)
        p.setPen(QPen(C_FRAME_2, 1))
        p.drawLine(QPointF(cols[0][0], g["rule"] + 0.5), QPointF(cols[-1][0] + cols[-1][1], g["rule"] + 0.5))
        p.end()
        return pm

    # ---- the values
    def _draw_values(self, p: QPainter) -> None:
        d = self._d
        fm = self._fm
        lh = fm.height()
        cols = self._columns()
        g = self._geom()
        rh = g["rh"]
        w_all = self._lw() - 2 * PAD
        r = self._arc_r()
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
        for f, (x, w) in enumerate(cols[:4]):
            fd = d["faces"][f]
            # FACE: name, tag, sky; the heat arc
            y = g["head"]
            st = C_ALERT if fd["over"] else C_ALERT if fd["shed"] >= 2 else C_WARN if fd["shed"] == 1 else None
            if st is not None:
                self._box(p, x, y, w, rh["head"], st)
            acx, acy = self._arc_centre(x, w, y)
            tw = acx - r - 3 - 4 - (x + IX)
            self._text(p, x + IX, y + IY, tw, f"F{f}", C_TEXT)
            tag = ("OVH", C_ALERT) if fd["over"] else (SHED_TAG[fd["shed"]], st) if fd["shed"] in SHED_TAG else None
            if tag:
                self._text(p, x + IX + fm.horizontalAdvance(f"F{f} "), y + IY, tw - fm.horizontalAdvance(f"F{f} "),
                           *tag)
            self._legend(p, x + IX, y + IY + lh, tw, "SKY dB")
            sky = fd["sky"]
            if sky is None:
                self._text(p, x + IX, y + IY + 2 * lh, tw, "N/A" if _fin(d["att"]) else "-", C_OFF)
            else:
                self._text(p, x + IX, y + IY + 2 * lh, tw, f"{sky:+.2f}", C_WARN if abs(sky) > d["sky_lim"] else C_OK,
                           elide=False)
            heat = fd["heat"]
            hc = C_ALERT if fd["over"] else level(heat, d["p5"], d["p4"])
            self._arc(p, acx, acy, r, heat, hc, (d["p5"], d["p4"]),
                      f"{100 * heat:.0f}" if _fin(heat) else "-", hc)
            # TX S / TX KU, PROC / MEM: the legend (static), the value right under it, its log bar
            for row, (ka, kb) in (("tx", ("tx_s", "tx_ku")), ("proc", ("proc", "mem"))):
                y = g[row]
                for (hx, hw), k in zip(self._halves(x, w), (ka, kb)):
                    v = fd[k]
                    c = level(v)
                    if c is C_OK and k == "tx_ku":
                        c = C_KU
                    self._text(p, hx + IX, y + IY + lh, hw - 2 * IX, fmt_pc(v), c, Qt.AlignRight, elide=False)
                    self._bar(p, hx + IX, y + IY + 2 * lh + 2, hw - 2 * IX, log_frac(v), c, (0.25, 0.5, 0.75))
            # DETECT
            y = g["det"] + IY
            lost = fd["lost"]
            for i, (lg, v, c) in enumerate((("LOOK", fd["look"], C_OK), ("DET", fd["det"], C_OK),
                                            ("FA", fd["fa"], C_OK),
                                            ("LOST", lost, C_WARN if lost > 0 else C_OK))):
                self._kv(p, x + IX, y + i * lh, w - 2 * IX, lg, fmt_rate(v), c)
            # CONF
            y = g["conf"] + IY
            for i, (lg, v) in enumerate((("CONF", fd["conf"]), ("REJ", fd["rej"]), ("ECL", fd["ecl"]))):
                self._kv(p, x + IX, y + i * lh, w - 2 * IX, lg, fmt_rate(v), C_OK)
            q95, req = fd["q95"], fd["req"]
            yl = y + 3 * lh
            if _fin(q95) and _fin(req) and req > 0:
                lc = C_WARN if q95 > req else C_OK
                self._kv(p, x + IX, yl, w - 2 * IX, "LAT", f"{q95:.2f}s", lc)
                self._bar(p, x + IX, yl + lh + 2, w - 2 * IX, q95 / (2.0 * req), lc, (0.5,))
            else:
                self._kv(p, x + IX, yl, w - 2 * IX, "LAT", "-", C_OFF)
                self._bar(p, x + IX, yl + lh + 2, w - 2 * IX, math.nan, C_OFF, (0.5,))
        # ---- TRACKER
        self._draw_tracker(p, cols, g["tracker"])
        y = g["foot"]
        if len(cols) > 4:
            self._draw_all(p, cols[4], g)
        else:                                   # (narrow: no ALL column; the attitude on a line)
            att, lim = d["att"], d["att_lim"]
            lw = fm.horizontalAdvance("ATT SINCE T_NAV  ")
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

    def _draw_all(self, p, col, g) -> None:
        """The ALL FACES column: summed or worst, and the trends (its legends in the static layer)."""
        d = self._d
        fm = self._fm
        lh = fm.height()
        rh = g["rh"]
        x, w = col
        a = d["all"]
        iw = w - 2 * IX
        # ATT since t_nav: arc, tick at the alert (the arc's full scale: twice the alert), DEG in its open bottom
        y = g["head"]
        r = self._arc_r()
        acx, acy = self._arc_centre(x, w, y)
        att, lim = d["att"], d["att_lim"]
        ac = C_WARN if _fin(att) and att > lim else C_OK
        if _fin(att):
            self._arc(p, acx, acy, r, att / (2.0 * lim), ac, (0.5,), f"{att:.2f}", ac)
            p.setPen(C_LEGEND)
            p.drawText(QRectF(acx - r, acy + r + 1 - lh / 2.0, 2 * r, lh), Qt.AlignCenter | Qt.TextDontClip, "DEG")
        else:
            st = d["att_state"]                    # (in the arc, not over the T_NAV legend: user 13 Dec 2026)
            self._arc(p, acx, acy, r, math.nan, C_OFF, (0.5,), st[:4] if st else "-",
                      C_WARN if st == "STOPPED" else (C_LEGEND if st else C_OFF))
        # the trends: from under the block's figures to its inner bottom
        def spark_box(row, n_lines):
            sy = g[row] + IY + n_lines * lh + 2
            return sy, g[row] + rh[row] - IY - 1 - sy
        # TX mean S / Ku and their trends
        y = g["tx"] + IY
        s_t, k_t = fmt_pc(a["tx_s"]), fmt_pc(a["tx_ku"])
        self._text(p, x + IX, y, iw, k_t, level(a["tx_ku"]) if level(a["tx_ku"]) is not C_OK else C_KU,
                   Qt.AlignRight, elide=False)
        room = iw - fm.horizontalAdvance(k_t + "  ")
        self._text(p, x + IX, y, room, s_t, level(a["tx_s"]), Qt.AlignRight, elide=False)
        room -= fm.horizontalAdvance(s_t + " ")
        self._legend(p, x + IX, y, room, "TX")
        sy, sh = spark_box("tx", 1)
        self._spark(p, x + IX, sy, iw, sh, "tx_s", C_OK)
        self._spark(p, x + IX, sy, iw, sh, "tx_ku", C_KU)
        # MEM worst and its trend
        self._kv(p, x + IX, g["proc"] + IY, iw, "MEM", fmt_pc(a["mem"]), level(a["mem"]))
        sy, sh = spark_box("proc", 1)
        self._spark(p, x + IX, sy, iw, sh, "mem", C_OK)
        # detections and false alarms summed, their trend
        y = g["det"] + IY
        self._kv(p, x + IX, y + lh, iw, "DET", fmt_rate(a["det"]), C_OK)
        self._kv(p, x + IX, y + 2 * lh, iw, "FA", fmt_rate(a["fa"]), C_OK)
        sy, sh = spark_box("det", 3)
        self._spark(p, x + IX, sy, iw, sh, "det", C_OK)
        self._spark(p, x + IX, sy, iw, sh, "fa", C_LEGEND)
        # confirmations summed, the worst latency against the required
        y = g["conf"] + IY
        self._kv(p, x + IX, y, iw, "CONF", fmt_rate(a["conf"]), C_OK)
        if a["lat"]:
            q95, req = a["lat"]
            self._text(p, x + IX, y + 2 * lh, iw, f"{q95:.2f}/{req:.2f}", C_WARN if q95 > req else C_OK,
                       Qt.AlignRight, elide=False)
        else:
            self._text(p, x + IX, y + 2 * lh, iw, "-", C_OFF, Qt.AlignRight)
        sy, sh = spark_box("conf", 3)
        self._spark(p, x + IX, sy, iw, sh, "conf", C_OK)
        # the tracks held and their trend, beside the tracker
        n = (d["trk"] or {}).get("tracks", math.nan)
        y0 = g["tracker"]
        self._text(p, x + IX, y0 + IY, iw, f"{n:.0f}" if _fin(n) else "-", C_OK if _fin(n) else C_OFF,
                   Qt.AlignRight, elide=False)
        sy, sh = spark_box("tracker", 1)
        self._spark(p, x + IX, sy, iw, sh, "tracks", C_OK)

    def _draw_tracker(self, p, cols, y0) -> None:
        d = self._d
        fm = self._fm
        lh = fm.height()
        x = cols[0][0] + IX
        w = cols[3][0] + cols[3][1] - IX - x
        ts_ = d["trk"]
        y = y0 + IY
        if not ts_:
            self._text(p, x, y, w, "TRACKER", C_LEGEND)
            self._text(p, x, y + lh + 2 + BAR + 3, w, "NO TRACKS", C_OFF)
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
