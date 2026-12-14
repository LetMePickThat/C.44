#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR STATUS panel (user, 13 December 2026: "a graphical interface for radar status rather than a block of text"):
the radar's technical follow-up in the right column, under Info, drawn with QPainter in the mission-software look
(plain black, thin lines, legends in capitals, coloured figures):

  - the ship's name, OVERHEAT flagged on the right when a face overheats;
  - LOAD: per face F0-F3 five bar gauges, transmit time S / Ku, processing, memory, heat; each its figure above a thin
    bar, ticks at the warning and alert thresholds (heat: at the shedding thresholds P5 / P4), the face's shedding
    level tagged after its name (P5 / P4, OVH when it overheats);
  - DETECTION: per face looks, detections, false alarms and looks lost per second; then confirmations, rejections,
    eclipsed confirmations per second and the 95 % confirmation latency against the required as a gauge (tick = req);
  - TRACKS: held (TWS / Ku split bar), opened / lost / dropped per minute, the probable classes counted, the top threat
    track with its three most probable classes as a split bar;
  - DRIFT: the attitude turned since t_nav against its alert, the sky noise against the plan per face as centred bars;
  - PLAN: the plan lines given by the caller (text, colour).

Data is digested in update_status (the caller throttles it: a few times a second); paintEvent only draws the
prepared rows. Same interface as sim_view.StatusBox: .box (the widget to place), set_visible(on).

Two views in the box (user, 13 December 2026): the schematic of the radar's flow (ui/common/radar_schematic.py, the
default) and this table; SCHEM / TABLE sub-keys on the box's title line switch them. A third, V2
(ui/common/radar_status_v2.py, user 14 December 2026: a plain table by face in full words, beside V1 until the user
validates it on screen), on its V2 sub-key; the three share the figures digested once (radar_schematic.digest).
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from PyQt5.QtCore import QEvent, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import QButtonGroup, QGroupBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ui.theme import tokens as T

# colours (the window's tokens; the alerts as sim_view's RADAR STATUS text: orange / red)
C_BG = QColor(T.SURFACE)
C_LINE = QColor(T.LINE)
C_FRAME = QColor(T.LINE_2)
C_TEXT = QColor(T.TEXT)
C_LEGEND = QColor(T.TEXT_2)
C_OFF = QColor(T.TEXT_3)
C_OK = QColor(T.DATA)
C_WARN = QColor("#ff8c00")
C_ALERT = QColor("#ff4040")
C_KU = QColor(T.FOCUS)

from ui.common.radar_schematic import LAG_WARN_S, LOAD_ALERT, LOAD_WARN   # noqa: E402 (tool.display.status_*)
FACES = range(4)
SHED_TAG = {1: "P5", 2: "P4"}

# geometry (px)
PAD = 4                  # the panel's inner margin
LABEL_W_CH = 6           # the faces' label column, in characters ("F0 P5")
BAR_H = 4                # a gauge's bar
GAP = 3                  # vertical gaps
SECTION_GAP = 6


def _fin(x) -> bool:
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def _level(x: float, warn: float = LOAD_WARN, alert: float = LOAD_ALERT) -> QColor:
    if not _fin(x):
        return C_OFF
    return C_ALERT if x >= alert else C_WARN if x >= warn else C_OK


def _pc(x: float) -> str:
    """A fraction as a percentage readable when small (12%, 6.5%, 0.36%, .012%: the loads are small)."""
    from ui.common.radar_schematic import fmt_pc
    return fmt_pc(x)


class _Gauge:
    """A cell: a figure right-aligned above a thin bar filled to frac (clamped 0..1), ticks at the thresholds."""
    __slots__ = ("text", "frac", "color", "ticks", "centred")

    def __init__(self, text: str, frac: float, color: QColor, ticks: Sequence[float] = (), centred: bool = False):
        self.text, self.frac, self.color, self.ticks, self.centred = text, frac, color, tuple(ticks), centred


class RadarStatusPanel(QWidget):
    """RADAR STATUS drawn (user, 13 December 2026). Feed it with update_status(...) from the radar layer's raw dicts;
    place .box (a group box titled "Radar status" holding the panel)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.box = QGroupBox("Radar status")
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        # two views (user, 13 December 2026): the schematic (default) and this table, two sub-keys on the title line
        from ui.common.radar_schematic import RadarSchematic
        from ui.common.radar_status_v2 import RadarStatusV2
        self.schematic = RadarSchematic()
        self.v2 = RadarStatusV2()               # V2 (user, 14 December 2026), beside V1 until validated
        # both views in one holder of the taller one's height (user, 13 December 2026: no resize when switching
        # SCHEM / TABLE), the view shown at its top
        self._holder = QWidget()
        hl = QVBoxLayout(self._holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(self.schematic)
        hl.addWidget(self)
        hl.addWidget(self.v2)
        hl.addStretch(1)
        lay.addWidget(self._holder)
        self._last: Optional[tuple] = None     # the last update_status arguments (the view switched: redrawn from them)
        self._view = "schematic"
        self._keys = self._make_keys()
        self._rows: List[tuple] = []           # the prepared rows: (kind, payload), drawn by paintEvent
        self._h = 40
        self._name = ""
        self._overheat = False
        self._fm = QFontMetrics(self.font())
        self.set_idle()                        # (shown always, a mission loaded or not: user 13 December 2026)
        self.set_view("schematic")
        self.v2.on_height = self._sync_height  # (V2's height follows its width: its labels wrap in a narrow column)

    # ------------------------------------------------------------------------------------------------- interface
    def set_visible(self, on: bool) -> None:
        """Shown always (user, 13 December 2026: the radar UI with no mission loaded); off: back to its idle line."""
        self.box.setVisible(True)
        if not on:
            self.set_idle()

    def _make_keys(self) -> Dict[str, QPushButton]:
        """SCHEM / TABLE: two sub-keys (half the standard key) on the box's title line, at its right."""
        from ui.common import controls as uc
        grp = QButtonGroup(self.box)
        grp.setExclusive(True)
        keys = {}
        for view, legend, tip in (("schematic", "SCHEM", "Radar status as a schematic of the radar's flow"),
                                  ("table", "TABLE", "Radar status as a table of gauges"),
                                  ("v2", "V2", "Radar status V2: a plain table by face, every figure in full words "
                                               "with its unit (to validate on screen, user 14 December 2026)")):
            b = QPushButton(legend, self.box)
            b.setCheckable(True)
            b.setProperty("sub_key", True)      # (chrome._standard_size: half the standard key)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, v=view: self.set_view(v))
            grp.addButton(b)
            keys[view] = b
        self._key_group = grp
        self.box.installEventFilter(self)

        def fit(_box) -> None:                  # (half the standard key; again at each HMI SIZE)
            for b in keys.values():
                b.setFixedSize(uc.sub_key_w(), uc.std_key_size().height())
            self._place_keys()
        self._keys = keys
        from ui import theme
        theme.on_hmi(self.box, fit)
        return keys

    def _place_keys(self) -> None:
        x = self.box.width() - 2
        for view in ("v2", "table", "schematic"):
            b = self._keys[view]
            x -= b.width()
            b.move(x, 2)
            b.raise_()
            x += 1                              # (the frames shared, as the paired keys)

    def eventFilter(self, obj, ev) -> bool:
        if obj is self.box and ev.type() in (QEvent.Resize, QEvent.Show):
            self._place_keys()
        return False

    def set_view(self, view: str) -> None:
        """"schematic", "table" or "v2"."""
        self._view = view
        self._keys[view].setChecked(True)
        self.schematic.setVisible(view == "schematic")
        self.setVisible(view == "table")
        self.v2.setVisible(view == "v2")
        if self._last is not None:
            self.update_status(*self._last[0], **self._last[1])

    def _sync_height(self) -> None:
        """The holder at the taller of the two views (user, 13 December 2026: the box's size fixed whatever the view
        shown; each view's own height kept, the shown one at the top)."""
        h = max(int(self._h), int(getattr(self.schematic, "_h", 0)), int(getattr(self.v2, "_h", 0)))
        if self._holder.height() != h or self._holder.minimumHeight() != h:
            self._holder.setFixedHeight(h)
            self._holder.updateGeometry()

    def set_idle(self) -> None:
        """No radar running: one line saying so."""
        self._last = None
        self.schematic.set_idle()
        self.v2.set_idle()
        self._rows = [("text", ("NO RADAR RUNNING", C_LEGEND))]
        h = self._layout_height()
        if h != self._h:
            self._h = h
            self.setFixedHeight(h)
            self.updateGeometry()
        self.update()
        self._sync_height()

    def sizeHint(self) -> QSize:
        from ui import theme
        return QSize(round(330 * theme.hmi_scale()), self._h)

    def minimumSizeHint(self) -> QSize:
        from ui import theme
        return QSize(round(260 * theme.hmi_scale()), self._h)

    def update_status(self, name: str, load: Optional[dict], thermal: Optional[dict], rates: Optional[dict],
                      latency: Optional[dict], track_stats: Optional[dict], tracks: Optional[list],
                      drift, plan_line, carried_s: float = 0.0) -> None:
        """The raw figures (see _update_table), digested once (radar_schematic.digest) for the schematic (its trends
        sampled always) and V2; each repainted only when shown."""
        from ui.common.radar_schematic import digest
        args = (name, load, thermal, rates, latency, track_stats, tracks, drift, plan_line)
        self._last = (args, {"carried_s": carried_s})
        d = digest(*args, carried_s=carried_s)
        self.schematic.update_status(*args, carried_s=carried_s, repaint=self._view == "schematic", digested=d)
        self.v2.set_digest(d, repaint=self._view == "v2")
        self._update_table(*args, carried_s=carried_s)   # (always: its height holds the box in both views)
        self._sync_height()

    def _update_table(self, name: str, load: Optional[dict], thermal: Optional[dict], rates: Optional[dict],
                      latency: Optional[dict], track_stats: Optional[dict], tracks: Optional[list],
                      drift, plan_line, carried_s: float = 0.0) -> None:
        """The raw figures of the radar layer (ui/common/radar_layer.py):
        load      live_load(): {face: {tx_S, tx_Ku, load, mem_frac, ...}}
        thermal   thermal(): {face: (buffer fill 0..1+, shedding level 0/1/2, overheat)}
        rates     rates(): {face: {looks_per_s, detections_per_s, false_alarms_per_s, lost_per_s, confirmed_per_s,
                  rejected_per_s, conf_eclipsed_per_s}}
        latency   latency(): {face: (q95 s, required s)}
        track_stats, tracks   track_stats(), tracks()
        drift     drift(): (value or None, error or None), value = (t, attitude deg, {face: sky dB or None})
        plan_line the plan's lines: a list of (text, colour), or one (text, colour), or a str
        carried_s the tracks' lag behind the engine step (shown above 0.5 s)."""
        from radar.loop.schedule import SHED_P4, SHED_P5
        from truth import radar_drift as rd
        from ui.common.sim_view import track_name
        load, thermal, rates, latency = load or {}, thermal or {}, rates or {}, latency or {}
        rows: List[tuple] = []
        self._name = (name or "").upper()
        self._overheat = any(bool(v[2]) for v in thermal.values() if len(v) > 2)

        # ---- LOAD: five gauges per face
        rows.append(("legend", ("LOAD", ["TX S", "TX KU", "PROC", "MEM", "HEAT"])))
        for f in FACES:
            ld = load.get(f, {})
            heat, lv, over = (tuple(thermal.get(f, ())) + (math.nan, 0, False))[:3]
            cells = []
            for key in ("tx_S", "tx_Ku", "load", "mem_frac"):
                x = ld.get(key, math.nan)
                cells.append(_Gauge(_pc(x), x, _level(x), (LOAD_WARN, LOAD_ALERT)))
            hc = C_ALERT if over else _level(heat, SHED_P5, SHED_P4)
            cells.append(_Gauge(_pc(heat), heat, hc, (SHED_P5, SHED_P4)))
            tag = ("OVH", C_ALERT) if over else (SHED_TAG[lv], C_ALERT if lv >= 2 else C_WARN) if lv in SHED_TAG \
                else ("", C_TEXT)
            rows.append(("gauges", (f"F{f}", tag, cells)))

        # ---- DETECTION: per second, then the confirmations and their latency
        rows.append(("section", None))
        rows.append(("legend", ("/S", ["LOOK", "DET", "FA", "LOST"])))
        for f in FACES:
            r = rates.get(f, {})
            lost = r.get("lost_per_s", 0.0)
            vals = [(f"{r.get('looks_per_s', 0.0):.1f}", C_OK), (f"{r.get('detections_per_s', 0.0):.1f}", C_OK),
                    (f"{r.get('false_alarms_per_s', 0.0):.1f}", C_OK),
                    (f"{lost:.1f}", C_WARN if lost > 0 else C_OK)]
            rows.append(("figures", (f"F{f}", vals)))
        rows.append(("legend3", ("/S", ["CONF", "REJ", "ECL"], "LAT95/REQ s")))
        for f in FACES:
            r = rates.get(f, {})
            q95, req = (tuple(latency.get(f, ())) + (math.nan, math.nan))[:2]
            if _fin(q95) and _fin(req) and req > 0:
                late = q95 > req
                g = _Gauge(f"{q95:.2f}/{req:.2f}", q95 / (2.0 * req), C_WARN if late else C_OK, (0.5,))
            else:
                g = _Gauge("-", math.nan, C_OFF, (0.5,))
            vals = [(f"{r.get('confirmed_per_s', 0.0):.1f}", C_OK), (f"{r.get('rejected_per_s', 0.0):.1f}", C_OK),
                    (f"{r.get('conf_eclipsed_per_s', 0.0):.1f}", C_OK)]
            rows.append(("figures_gauge", (f"F{f}", vals, g)))

        # ---- TRACKS
        ts_ = track_stats or {}
        if ts_:
            rows.append(("section", None))
            n, tws, ku = ts_.get("tracks", 0), ts_.get("tws", 0), ts_.get("ku", 0)
            extra = f"LAG {carried_s:.1f} s" if carried_s > LAG_WARN_S else ""
            rows.append(("kv", [("TRACKS", C_LEGEND), (f"{n:.0f}", C_OK), ("TWS", C_LEGEND), (f"{tws:.0f}", C_OK),
                                ("KU", C_LEGEND), (f"{ku:.0f}", C_KU)] + ([(extra, C_WARN)] if extra else [])))
            tot = max(tws + ku, 1e-9)
            rows.append(("split", [(tws / tot, C_OK), (ku / tot, C_KU)] if tws + ku > 0 else []))
            lost = ts_.get("lost_per_min", 0.0)
            rows.append(("kv", [("/MIN", C_LEGEND), ("OPEN", C_LEGEND), (f"{ts_.get('opened_per_min', 0.0):.1f}", C_OK),
                                ("LOST", C_LEGEND), (f"{lost:.1f}", C_WARN if lost > 0 else C_OK),
                                ("DROP", C_LEGEND), (f"{ts_.get('dropped_per_min', 0.0):.1f}", C_OK)]))
            trs = [t for t in (tracks or []) if t.get("class_probs")]
            if trs:
                cnt: Dict[str, int] = {}
                for t in trs:
                    c = max(t["class_probs"], key=t["class_probs"].get)
                    cnt[c] = cnt.get(c, 0) + 1
                cells = [("CLASSES", C_LEGEND)]
                for k, v in sorted(cnt.items()):
                    cells += [(str(k).upper(), C_TEXT), (str(v), C_OK)]
                rows.append(("kv", cells))
                top = max(trs, key=lambda t: (t["level"], -t["track"]))
                pr = sorted(top["class_probs"].items(), key=lambda kv: -kv[1])[:3]
                lvc = C_ALERT if top["level"] >= 3 else C_WARN if top["level"] >= 2 else C_OK
                cells = [("TOP", C_LEGEND), (track_name(top["track"]), C_TEXT), (f"L{top['level']}", lvc)]
                cells += [(f"{str(k).upper()} {p:.2f}", c) for (k, p), c in zip(pr[:2], (C_TEXT, C_LEGEND))]
                rows.append(("kv", cells))
                rows.append(("split", [(p, c) for (_k, p), c in zip(pr, (lvc, C_LEGEND, C_OFF))]))

        # ---- DRIFT
        rows.append(("section", None))
        val, err = (tuple(drift) + (None, None))[:2] if drift else (None, None)
        if err:
            rows.append(("text", (f"DRIFT STOPPED ({str(err)[:60]})", C_WARN)))
        elif val is None:
            rows.append(("text", ("DRIFT MEASURING...", C_LEGEND)))
        else:
            _t, att, sky = val
            lim = rd.ATT_ALERT_DEG
            ac = C_WARN if att > lim else C_OK
            rows.append(("labelled_gauge", ("ATT SINCE T_NAV", _Gauge(f"{att:.2f} deg", att / (2.0 * lim), ac, (0.5,)))))
            rows.append(("legend", ("SKY dB", [f"F{f}" for f in FACES])))
            lim = rd.SKY_ALERT_DB
            cells = []
            for f in FACES:
                v = sky.get(f)
                if v is None:
                    cells.append(_Gauge("N/A", math.nan, C_OFF, (0.25, 0.75), centred=True))
                else:
                    c = C_WARN if abs(v) > lim else C_OK
                    cells.append(_Gauge(f"{v:+.2f}", 0.5 + v / (4.0 * lim), c, (0.25, 0.75), centred=True))
            rows.append(("gauges", ("", ("", C_TEXT), cells)))

        # ---- PLAN
        if isinstance(plan_line, str):
            plan = [(plan_line, None)]
        elif isinstance(plan_line, tuple) and len(plan_line) == 2 and isinstance(plan_line[0], str):
            plan = [plan_line]
        else:
            plan = list(plan_line or [])
        if plan:
            rows.append(("section", None))
            rows.append(("legend", ("PLAN", [])))
            for text, col in plan:
                rows.append(("text", (str(text), QColor(col) if col else C_TEXT)))

        self._rows = rows
        h = self._layout_height()
        if h != self._h:
            self._h = h
            self.setFixedHeight(h)
            self.updateGeometry()
        self.update()

    # ------------------------------------------------------------------------------------------------- layout
    def _row_h(self, kind: str) -> int:
        lh = self._fm.height()
        if kind in ("gauges", "figures_gauge", "labelled_gauge"):
            return lh + 1 + BAR_H + GAP
        if kind == "split":
            return BAR_H + 2 + GAP
        if kind == "section":
            return SECTION_GAP + 1 + SECTION_GAP
        return lh + 1

    def _layout_height(self) -> int:
        lh = self._fm.height()
        return PAD + lh + 2 + SECTION_GAP + 1 + SECTION_GAP + sum(self._row_h(k) for k, _ in self._rows) + PAD

    # ------------------------------------------------------------------------------------------------- drawing
    def changeEvent(self, ev) -> None:
        if ev.type() == ev.FontChange:
            self._fm = QFontMetrics(self.font())
            h = self._layout_height()           # (HMI SIZE: the rows' heights from the new font)
            if h != self._h:
                self._h = h
                self.setFixedHeight(h)
                self.updateGeometry()
            self.update()
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, self._sync_height)  # (HMI SIZE: once the schematic has its new height too)
        super().changeEvent(ev)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), C_BG)
        fm = self._fm
        lh, asc = fm.height(), fm.ascent()
        w = self.width() - 2 * PAD
        x0 = PAD
        label_w = fm.horizontalAdvance("M" * LABEL_W_CH)
        y = PAD
        # header: the ship's name, OVERHEAT on the right
        p.setPen(C_TEXT)
        p.drawText(x0, y + asc, fm.elidedText(self._name, Qt.ElideRight, w - fm.horizontalAdvance(" OVERHEAT")))
        if self._overheat:
            p.setPen(C_ALERT)
            p.drawText(x0 + w - fm.horizontalAdvance("OVERHEAT"), y + asc, "OVERHEAT")
        y += lh + 2 + SECTION_GAP
        p.setPen(C_LINE)
        p.drawLine(x0, y, x0 + w, y)
        y += 1 + SECTION_GAP
        for kind, data in self._rows:
            rh = self._row_h(kind)
            getattr(self, "_draw_" + kind)(p, data, x0, y, w, label_w, asc)
            y += rh
        p.end()

    def _cols(self, x0: int, w: int, label_w: int, n: int) -> List[Tuple[int, int]]:
        """n equal columns right of the label column: (x, width), a small gutter between them."""
        cw = (w - label_w) / max(n, 1)
        return [(int(x0 + label_w + i * cw), int(cw) - 6) for i in range(n)]

    def _draw_section(self, p, _d, x0, y, w, _lw, _asc) -> None:
        p.setPen(C_LINE)
        yy = y + SECTION_GAP
        p.drawLine(x0, yy, x0 + w, yy)

    def _draw_legend(self, p, d, x0, y, w, lw, asc) -> None:
        title, heads = d
        p.setPen(C_LEGEND)
        p.drawText(x0, y + asc, title)
        for (cx, cw), h in zip(self._cols(x0, w, lw, len(heads)), heads):
            p.drawText(QRectF(cx, y, cw, self._fm.height()), Qt.AlignRight | Qt.AlignVCenter, h)

    def _draw_legend3(self, p, d, x0, y, w, lw, asc) -> None:
        title, heads, gauge_head = d
        p.setPen(C_LEGEND)
        p.drawText(x0, y + asc, title)
        cols = self._cols(x0, w, lw, 6)
        for (cx, cw), h in zip(cols, heads):
            p.drawText(QRectF(cx, y, cw, self._fm.height()), Qt.AlignRight | Qt.AlignVCenter, h)
        gx = cols[3][0]
        p.drawText(QRectF(gx, y, x0 + w - gx, self._fm.height()), Qt.AlignRight | Qt.AlignVCenter, gauge_head)

    def _draw_gauge(self, p, g: _Gauge, x, y, cw) -> None:
        fm = self._fm
        p.setPen(g.color)
        p.drawText(QRectF(x, y, cw, fm.height()), Qt.AlignRight | Qt.AlignVCenter, g.text)
        by = y + fm.height() + 1
        p.fillRect(QRectF(x, by, cw, BAR_H), QColor("#15181b"))
        if _fin(g.frac):
            f = min(max(g.frac, 0.0), 1.0)
            if g.centred:
                a, b = sorted((0.5, f))
                p.fillRect(QRectF(x + a * cw, by, max((b - a) * cw, 1.0), BAR_H), g.color)
            else:
                p.fillRect(QRectF(x, by, f * cw, BAR_H), g.color)
        p.setPen(QPen(C_FRAME, 1))
        for t in g.ticks:
            if 0.0 < t < 1.0:
                tx = int(x + t * cw)
                p.drawLine(tx, by - 1, tx, by + BAR_H)
        if g.centred:
            p.setPen(QPen(C_TEXT, 1))
            tx = int(x + 0.5 * cw)
            p.drawLine(tx, by - 1, tx, by + BAR_H)

    def _draw_gauges(self, p, d, x0, y, w, lw, asc) -> None:
        label, (tag, tag_c), cells = d
        p.setPen(C_TEXT)
        p.drawText(x0, y + asc, label)
        if tag:
            p.setPen(tag_c)
            p.drawText(x0 + self._fm.horizontalAdvance(label + " "), y + asc, tag)
        for (cx, cw), g in zip(self._cols(x0, w, lw, len(cells)), cells):
            self._draw_gauge(p, g, cx, y, cw)

    def _draw_figures(self, p, d, x0, y, w, lw, asc) -> None:
        label, vals = d
        p.setPen(C_TEXT)
        p.drawText(x0, y + asc, label)
        for (cx, cw), (t, c) in zip(self._cols(x0, w, lw, len(vals)), vals):
            p.setPen(c)
            p.drawText(QRectF(cx, y, cw, self._fm.height()), Qt.AlignRight | Qt.AlignVCenter, t)

    def _draw_figures_gauge(self, p, d, x0, y, w, lw, asc) -> None:
        label, vals, g = d
        p.setPen(C_TEXT)
        p.drawText(x0, y + asc, label)
        cols = self._cols(x0, w, lw, 6)
        for (cx, cw), (t, c) in zip(cols, vals):
            p.setPen(c)
            p.drawText(QRectF(cx, y, cw, self._fm.height()), Qt.AlignRight | Qt.AlignVCenter, t)
        gx = cols[3][0]
        self._draw_gauge(p, g, gx, y, x0 + w - gx)

    def _draw_labelled_gauge(self, p, d, x0, y, w, _lw, asc) -> None:
        label, g = d
        p.setPen(C_LEGEND)
        p.drawText(x0, y + asc, label)
        gx = x0 + self._fm.horizontalAdvance(label + "  ")
        self._draw_gauge(p, g, gx, y, x0 + w - gx)

    def _draw_kv(self, p, cells, x0, y, w, _lw, asc) -> None:
        fm = self._fm
        x, sp = x0, fm.horizontalAdvance(" ")
        for i, (t, c) in enumerate(cells):
            if not t:
                continue
            gap = sp * (2 if i and c == C_LEGEND else 1) if i else 0
            x += gap
            room = x0 + w - x
            if room <= sp:
                break
            t = fm.elidedText(t, Qt.ElideRight, room)
            p.setPen(c)
            p.drawText(x, y + asc, t)
            x += fm.horizontalAdvance(t)

    def _draw_split(self, p, parts, x0, y, w, _lw, _asc) -> None:
        by = y + 1
        p.fillRect(QRectF(x0, by, w, BAR_H), QColor("#15181b"))
        x = float(x0)
        for frac, c in parts:
            pw = max(min(frac, 1.0), 0.0) * w
            if pw > 0:
                p.fillRect(QRectF(x, by, max(pw - 1, 1.0), BAR_H), c)
            x += pw

    def _draw_text(self, p, d, x0, y, w, _lw, asc) -> None:
        t, c = d
        p.setPen(c)
        p.drawText(x0, y + asc, self._fm.elidedText(t, Qt.ElideRight, w))
