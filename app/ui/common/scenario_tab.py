#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO_TAB -- the scenario editor of the global simulator (roadmap phase 6, pass S5; block F validated by the user on
28 October 2026): a tree of the scenario (time and body, ship, objects, groups), a form per element generated from a
field description, validation at every change (truth.scenario.validate, one line in the window's status bar), JSON load
and save (the window's menu), attitude waypoints and manoeuvres in one chronological list. On the right the 3D views and the
playback (ui/common/sim_view.py, passes S6 and S7).
"""
from __future__ import annotations

import copy
import json
import os
import re
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PyQt5.QtCore import QEvent, QSize, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QInputDialog, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QMenu, QMessageBox, QDialog, QDialogButtonBox, QPushButton, QShortcut, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStyle,
                             QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from radar.rf import radar_model as rm
from infra.params import P
from ui import theme
from ui.common import controls as uc
from ui.common.widgets import DecimalSpinBox, FlowLayout
from truth import attitude as att
from truth import cells
from truth import rcs_truth as rt
from truth import scenario as scn

# a manoeuvre's vector boxes: neutral, as the manoeuvre node's handles (U1 / U9, RTT-5a2, user 15 December 2026,
# replaces their axis colours of 8 November 2026: theme v2 keeps amber and red for alerts); the Player's dialog alike
VEC_TINT = 0.45                               # a box's background: this share of its handle's colour over white (D)

# field kinds: "text", "float", "int", "choice", "vecN" (N numbers), "json" (a dict or list typed as JSON)
Field = Tuple[str, str, str, dict]          # (key, label, kind, options)
# a choice's stored value -> the text shown (option names of a field)
FRAME_NAMES = {"pnr": "prograde, normal, radial", "rtn": "radial, along-track, cross-track",
               "inertial": "body equator axes"}

_BIG = 1e12
COMPACT_TREE_H = 120                       # px: least height of the tree over the options (compact column)
TREE_MAX_SHARE = 0.5                       # the tree at most this share of the column
FORM_MIN_W = 280                           # px: the narrowest the forms start at
SPIN_CHARS = 11                            # digits of a number field's wish (a bound of 1e12 asked for 13)
SPIN_ARROWS_W = 34                         # px: a number field's arrows and margins
VIEW_MIN_W = 400                           # px: the 3D view keeps this when the columns widen
FIELD_MIN_W = 48                           # px: the narrowest a field shrinks to with the column (it is never cut)
SCENARIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scenarios")


def _f(key: str, label: str, kind: str = "float", **opt) -> Field:
    return key, label, kind, opt


ORBIT_FIELDS: Dict[str, List[Field]] = {
    "elements": [_f("a_km", "semi-major axis (km)", min=1.0), _f("e", "eccentricity", min=0.0, max=0.999999, dec=6),
                 _f("i_deg", "inclination (deg, body equator)", min=0.0, max=180.0), _f("raan_deg", "longitude of ascending node (deg)", min=-360.0, max=360.0),
                 _f("argp_deg", "argument of perigee (deg)", min=-360.0, max=360.0),
                 _f("nu_deg", "true anomaly (deg)", min=-360.0, max=360.0)],
    "state": [_f("r_km", "position (km, body equator)", "vec3"), _f("v_kms", "velocity (km/s, body equator)", "vec3", dec=6)],
    "relative": [_f("range_km", "range from the ship (km)", min=0.001), _f("phi_deg", "azimuth (deg)", min=-360.0, max=360.0),
                 _f("eps_deg", "elevation (deg)", min=-90.0, max=90.0),
                 _f("frame", "direction frame", "choice", choices=("ship", "inertial"), names=FRAME_NAMES),
                 _f("v_close_mps", "closing speed (m/s)", min=-_BIG),
                 _f("v_transverse_mps", "transverse velocity (m/s)", "vec2")],
}
# attitude by waypoints (pass S3a, truth/attitude.py), edited in ActionList
_ROLL = _f("roll_deg", "roll (deg)", min=-360.0, max=360.0)
ATT_DIRECTIONS = ("prograde", "retrograde", "normal+", "normal-", "radial_out", "radial_in")
ATT_DEFAULTS = {"fixed": {"type": "fixed", "frame": "orbital", "yaw_deg": 0.0, "pitch_deg": 0.0, "roll_deg": 0.0},
                "target": {"type": "target", "id": "ship", "roll_deg": 0.0}}
ATT_DEFAULTS.update({t: {"type": t, "roll_deg": 0.0} for t in ATT_DIRECTIONS})
MANOEUVRE_FIELDS: Dict[str, List[Field]] = {
    # pnr: prograde, normal, radial, the manoeuvre node's axes (user, 29 October 2026), first: a new manoeuvre's
    "impulse": [_f("t_s", "time (s)", min=0.0), _f("dv_mps", "speed change (m/s)", "vec3"),
                _f("frame", "axes", "choice", choices=("pnr", "rtn", "inertial"), names=FRAME_NAMES)],
    "burn": [_f("t_s", "start (s)", min=0.0), _f("duration_s", "duration (s)", min=0.001),
             _f("accel_mps2", "acceleration (m/s2)", "vec3"),
             _f("frame", "axes", "choice", choices=("pnr", "rtn", "inertial"), names=FRAME_NAMES)],
    "singer": [],
    "pn": [_f("n", "guidance gain", min=0.1, default=float(P.get("sim.pn_n"))), _f("start_range_km", "start below range (km, or empty: time)", "json"),
           _f("t_s", "start time (s, or empty: range)", "json")],   # + its target, a choice (ActionList)
}
MANOEUVRE_DEFAULTS = {"impulse": {"type": "impulse", "t_s": 0.0, "dv_mps": [0.0, 0.0, 0.0], "frame": "pnr"},
                      "burn": {"type": "burn", "t_s": 0.0, "duration_s": 10.0, "accel_mps2": [0.0, 0.0, 0.0],
                               "frame": "pnr"},
                      "singer": {"type": "singer"},
                      "pn": {"type": "pn", "start_range_km": 100.0}}
ACTION_NAMES = {"attitude": "Attitude", "impulse": "Impulse", "burn": "Burn", "singer": "Random manoeuvres",
                "pn": "Homing guidance", "launch": "Launch"}
# RV launches of the ownship and the SHIP objects (step E1 of Documentation/truth/RV_flight_specification.md, user
# 6 December 2026): one line each in the launcher's action list; a new one: 1 RV at the playback time, toward the
# first object (the ownship's) or the ownship (an enemy ship's), block auto (the ownship only)
LAUNCH_DEFAULT_N = 1
# a new relative object 1000 km ahead along the nose (+Z; the default attitude is prograde: along the track); at
# phi = eps = 0 (+X = toward the central body in the orbital reference) it started below the surface (user, 29 Oct 2026)
ORBIT_DEFAULTS = {"elements": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 0.0,
                               "argp_deg": 0.0, "nu_deg": 0.0},
                  "state": {"type": "state", "r_km": [7000.0, 0.0, 0.0], "v_kms": [0.0, 7.546, 0.0]},
                  "relative": {"type": "relative", "range_km": 1000.0, "phi_deg": 0.0, "eps_deg": 90.0, "frame": "ship",
                               "v_close_mps": 5000.0, "v_transverse_mps": [0.0, 0.0]}}


def new_scenario() -> dict:
    """A minimal scenario to start from (an example, not a requirement): one ship on a low circular orbit, one RV."""
    return {"meta": {"name": "new scenario", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 600.0, "seed": 1},
            "central_body": "earth",
            "ship": {"orbit": copy.deepcopy(ORBIT_DEFAULTS["elements"]),
                     "attitude": copy.deepcopy(att.DEFAULT_SHIP),
                     "cells": cells.default_block()},       # (the default loadout: user, 16 December 2026)
            "objects": [{"id": "RV-1", "class": "RV", "t_appear_s": 0.0,
                         "state": copy.deepcopy(ORBIT_DEFAULTS["relative"]), "manoeuvres": []}],
            "groups": []}


# ----------------------------------------------------------------------------- generic form
# (user, 29 October 2026) the fields always end at the column's edge, never cut by it: each one shrinks with the
# column down to FIELD_MIN_W and grows when the column is widened; the labels wrap, the button rows flow
def _shown_ship(sc):
    """The ship's name on screen (ui/common/sim_view.shown_ship_name)."""
    from ui.common.sim_view import shown_ship_name
    return shown_ship_name(sc)


class _Narrow:
    """Mixin of a field: its minimum width at FIELD_MIN_W at most (the column, not the content, sets its width)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pol = self.sizePolicy()                    # a spin box's "Minimum" kept it at its hint: shrinkable now
        pol.setHorizontalPolicy(QSizePolicy.Preferred)
        self.setSizePolicy(pol)

    def minimumSizeHint(self) -> QSize:
        s = super().minimumSizeHint()
        return QSize(min(s.width(), FIELD_MIN_W), s.height())


class _Spin(_Narrow, DecimalSpinBox):
    def sizeHint(self) -> QSize:                   # the column's width at its true need (user, 29 October 2026)
        s = super().sizeHint()
        return QSize(min(s.width(), self.fontMetrics().horizontalAdvance("0" * SPIN_CHARS) + SPIN_ARROWS_W), s.height())


class _IntSpin(_Narrow, QSpinBox):
    pass


class _Combo(_Narrow, QComboBox):
    pass


class _WrapLabel(QLabel):
    """A label on one line when the column allows it, on several (at the words) when it is narrower."""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)

    def sizeHint(self) -> QSize:
        m = self.contentsMargins()
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.text()) + m.left() + m.right() + 2, fm.height() + m.top() + m.bottom())

    def minimumSizeHint(self) -> QSize:
        fm = self.fontMetrics()
        word = max((fm.horizontalAdvance(x) for x in self.text().split()), default=0)
        return QSize(word + 2, fm.height())


def _actions_box(actions: QWidget) -> QGroupBox:
    """The action list in its frame, as the Info box and the Elements."""
    box = QGroupBox("Actions")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(4, 4, 4, 4)
    lay.addWidget(actions)
    return box


def _button_row(buttons: Sequence[QPushButton]) -> FlowLayout:
    """Buttons side by side, on more lines when the column is narrower than the row."""
    row = FlowLayout()
    for b in buttons:
        row.addWidget(b)
    return row


def _clear(layout) -> None:
    """Empty a layout: each widget detached at once (no stale children until the deferred delete), then deleted."""
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()


class VecEdit(QWidget):
    changed = pyqtSignal()

    def __init__(self, n: int, decimals: int = 3, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.boxes = []
        for _ in range(n):
            b = _Spin()
            b.setRange(-_BIG, _BIG)
            b.setDecimals(decimals)
            b.valueChanged.connect(lambda _v: self.changed.emit())
            lay.addWidget(b)
            self.boxes.append(b)

    def set_value(self, v) -> None:
        for b, x in zip(self.boxes, list(v or []) + [0.0] * len(self.boxes)):
            b.blockSignals(True)
            b.setValue(float(x))
            b.blockSignals(False)

    def value(self) -> List[float]:
        return [b.value() for b in self.boxes]

    def set_colors(self, colors) -> None:
        """Each box's background tinted with its colour (hex), a border of it; None: the default look."""
        for k, b in enumerate(self.boxes):
            c = colors[k] if colors and k < len(colors) else None
            if c is None:
                b.setStyleSheet("")
                continue
            q = QColor(c)
            mix = [round(b0 + VEC_TINT * (x - b0)) for b0, x in zip(theme.tint_base(), (q.red(), q.green(), q.blue()))]
            b.setStyleSheet(f"QAbstractSpinBox {{ background: rgb({mix[0]}, {mix[1]}, {mix[2]}); "
                            f"border: 2px solid {q.name()}; border-radius: 2px; {theme.tint_text()} }}")


class FormWidget(QWidget):
    """A form built from a list of fields; edits a dict in place and emits `changed` after each edit."""
    changed = pyqtSignal()

    def __init__(self, fields: Sequence[Field], data: dict, parent=None):
        super().__init__(parent)
        self.data = data
        self.widgets: Dict[str, Tuple[str, QWidget]] = {}
        # a grid, not a QFormLayout: that one keeps each label on one line, whatever the column's width
        lay = QGridLayout(self)
        lay.setColumnStretch(1, 1)                 # the fields to the column's edge
        for row, (key, label, kind, opt) in enumerate(fields):
            w = self._make(key, kind, opt)
            self.widgets[key] = (kind, w)
            lay.addWidget(_WrapLabel(label), row, 0)
            lay.addWidget(w, row, 1)

    def _make(self, key: str, kind: str, opt: dict) -> QWidget:
        v = self.data.get(key, opt.get("default"))      # an absent key shows the value the model will use
        if kind == "float":
            w = _Spin()
            w.setRange(float(opt.get("min", -_BIG)), float(opt.get("max", _BIG)))
            w.setDecimals(int(opt.get("dec", 3)))
            w.setValue(float(v) if isinstance(v, (int, float)) else 0.0)
            w.valueChanged.connect(lambda x, k=key: self._set(k, float(x)))
        elif kind == "int":
            w = _IntSpin()
            w.setRange(int(opt.get("min", 0)), int(opt.get("max", 10 ** 9)))
            w.setValue(int(v) if isinstance(v, int) else int(opt.get("min", 0)))
            w.valueChanged.connect(lambda x, k=key: self._set(k, int(x)))
        elif kind == "choice":
            w = _Combo()
            choices = list(opt["choices"]() if callable(opt["choices"]) else opt["choices"])
            names = opt.get("names", {})
            names = names() if callable(names) else names
            shown = {names.get(c, c): c for c in choices}
            w.addItems(list(shown))
            if v in choices:
                w.setCurrentIndex(choices.index(v))
            elif choices and v is not None:
                # a value the list does not offer (e.g. the default target "ship" in the ship's own waypoints): the
                # choice shown is stored, so what is shown is what is validated (user, 29 October 2026)
                self.data[key] = choices[0]
            w.currentTextChanged.connect(lambda x, k=key: self._set(k, shown.get(x, x) if x else None))
        elif kind.startswith("vec"):
            w = VecEdit(int(kind[3:]), int(opt.get("dec", 3)))
            w.set_value(v)
            w.changed.connect(lambda k=key, ww=w: self._set(k, ww.value()))
        elif kind == "json":
            w = QLineEdit(json.dumps(v) if v is not None else "")
            w.editingFinished.connect(lambda k=key, ww=w: self._set_json(k, ww))
        else:
            w = QLineEdit("" if v is None else str(v))
            w.editingFinished.connect(lambda k=key, ww=w: self._set(k, ww.text().strip()))
        return w

    def reload(self) -> None:
        """The widgets show the dict's values again (changed from outside: the manoeuvre node), no signal sent."""
        for key, (kind, w) in self.widgets.items():
            v = self.data.get(key)
            if v is None:
                continue
            w.blockSignals(True)
            try:
                if kind == "float":
                    w.setValue(float(v))
                elif kind == "int":
                    w.setValue(int(v))
                elif kind == "choice":
                    w.setCurrentText(str(v))
                elif kind.startswith("vec"):
                    w.set_value(v)
                elif kind == "json":
                    w.setText(json.dumps(v))
                else:
                    w.setText(str(v))
            finally:
                w.blockSignals(False)

    def _set(self, key: str, value) -> None:
        if value is None or value == "":
            self.data.pop(key, None)
        else:
            self.data[key] = value
        self.changed.emit()

    def _set_json(self, key: str, w: QLineEdit) -> None:
        txt = w.text().strip()
        if not txt:
            self._set(key, None)
            return
        try:
            self._set(key, json.loads(txt))
            w.setStyleSheet("")
        except json.JSONDecodeError:
            w.setStyleSheet(theme.pick("background: #ffd6d6", "invalid_field"))   # not JSON: kept on screen, not applied


def _typed_form(title: str, types: Sequence[str], fields: Dict[str, List[Field]], defaults: Dict[str, dict],
                holder: dict, key: str, type_key: str, on_change: Callable[[], None]) -> QWidget:
    """A type selector over a form that is rebuilt for the type chosen; holder[key] is replaced by the type's default
    when the type changes (the values of another type do not carry over)."""
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    row = QHBoxLayout()
    row.addWidget(QLabel(title))
    combo = _Combo()
    combo.addItems(list(types))
    cur = holder.get(key, {}).get(type_key)
    if cur in types:
        combo.setCurrentIndex(list(types).index(cur))
    row.addWidget(combo, 1)
    lay.addLayout(row)
    area = QVBoxLayout()
    lay.addLayout(area)

    def build():
        _clear(area)
        form = FormWidget(fields[combo.currentText()], holder[key])
        form.changed.connect(on_change)
        area.addWidget(form)

    def retype(t: str):
        if holder.get(key, {}).get(type_key) != t:
            holder[key] = copy.deepcopy(defaults[t])
            build()                                  # first: the form may settle a default (a choice offered)
            on_change()
            return
        build()

    if holder.get(key, {}).get(type_key) not in types:
        holder[key] = copy.deepcopy(defaults[combo.currentText()])
    build()
    combo.currentTextChanged.connect(retype)
    return box


def _num(x) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _action_time(item: dict) -> Optional[float]:
    """The time of an action, None when it has none: a random manoeuvre, a guidance started by a range."""
    if item.get("type") == "singer" or _num(item.get("start_range_km")) is not None:
        return None
    return _num(item.get("t_s"))


def _action_key(row: Tuple[str, dict]) -> Tuple[int, float]:
    """Chronological order: the random manoeuvre (the whole run) first, the guidance started by a range (no time known
    beforehand) last."""
    t = _action_time(row[1])
    if t is not None:
        return 1, t
    return (0, 0.0) if row[1].get("type") == "singer" else (2, _num(row[1].get("start_range_km")) or 0.0)


def _vec(v) -> str:
    return ", ".join(f"{x:g}" for x in v) if isinstance(v, (list, tuple)) else str(v)


def _action_cells(kind: str, item: dict, names: Optional[Dict[str, str]] = None) -> Tuple[str, str, str]:
    """The three columns of an action's line: time, type, parameters (names: id -> name shown, the ship's name)."""
    names = names or {}
    t = _action_time(item)
    time = "-" if t is None else f"{t:.3f}".rstrip("0").rstrip(".")
    if kind == "attitude":
        a = item.get("attitude", {})
        what = a.get("type", "?")
        if what == "fixed":
            what = (f"fixed {FRAME_NAMES.get(a.get('frame', 'orbital'), 'orbital')}, yaw {a.get('yaw_deg', 0):g}, pitch {a.get('pitch_deg', 0):g}, "
                    f"roll {a.get('roll_deg', 0):g} deg")
        else:
            what = f"toward {names.get(a.get('id'), a.get('id'))}" if what == "target" else what
            what += f", roll {a['roll_deg']:g} deg" if a.get("roll_deg") else ""
        return time, ACTION_NAMES[kind], what + (f", {item['rate_dps']:g} deg/s" if "rate_dps" in item else "")
    if kind == "launch":
        tgt = item.get("target", "?")
        what = f"{item.get('n', '?')} x RV -> {names.get(tgt, tgt)}"
        if "block" in item:
            what += f", block {item['block']}"
        return time, ACTION_NAMES["launch"], what
    m = item.get("type")
    if m == "impulse":
        what = f"speed change ({_vec(item.get('dv_mps'))}) m/s, {FRAME_NAMES.get(item.get('frame', 'rtn'))}"
    elif m == "burn":
        what = (f"{item.get('duration_s', 0):g} s at ({_vec(item.get('accel_mps2'))}) m/s2, "
                f"{FRAME_NAMES.get(item.get('frame', 'rtn'))}")
    elif m == "pn":
        r = _num(item.get("start_range_km"))
        what = ("" if r is None else f"below {r:g} km, ") + f"toward {names.get(item.get('target', 'ship'), item.get('target', 'ship'))}"
    else:
        what = "whole run, the class's bounds"
    return time, ACTION_NAMES[m], what


class ActionList(QWidget):
    """What a ship, an object or a group does, as one chronological list (user, 30 October 2026): the attitude
    waypoints and the manoeuvres, one line each (time, type, parameters), the add buttons below, then the form of the
    line selected. The two stay in their own lists of the scenario; a waypoint list stays sorted by time, its first
    point without a slew rate. A body with optional waypoints goes back to its class's attitude without any."""

    def __init__(self, owner: dict, on_change: Callable[[], None], targets: Callable[[], List[str]] = list,
                 duration: Callable[[], float] = float, parent=None, flies: bool = False,
                 optional_attitude: bool = True, default_t: Optional[Callable[[], float]] = None,
                 names: Callable[[], Dict[str, str]] = dict, launcher: Optional[Callable[[], Optional[str]]] = None,
                 launch_targets: Callable[[], List[str]] = list, pn_targets: Callable[[], List[str]] = list):
        # flies: attitude actions offered; on_select(m): the manoeuvre shown (None: none), its node in the 3D views;
        # on_values(): its values changed in the box; default_t(): the time of a new impulse or burn (the playback time);
        # names(): id -> name shown (the ship by its current name, user 8 November 2026); launcher(): "ship" or the
        # object's id when the body may launch RVs (None: it may not; its launches, if any, stay shown so that
        # they can be removed, E1-5); launch_targets(): the targets offered to its launches (E1-4); pn_targets():
        # those offered to its terminal guidance (launched RVs included, user 14 December 2026)
        super().__init__(parent)
        self.launcher, self.launch_targets = launcher or (lambda: None), launch_targets
        self.pn_targets = pn_targets
        self.names = names
        self.owner, self.on_change, self.targets, self.duration = owner, on_change, targets, duration
        self.optional_attitude, self.default_t = optional_attitude, default_t
        self.manoeuvres = owner.setdefault("manoeuvres", [])
        self.on_select: Optional[Callable[[Optional[dict]], None]] = None
        self.on_values: Optional[Callable[[], None]] = None
        self.form: Optional[FormWidget] = None
        self.current: Optional[dict] = None
        self.rows: List[Tuple[str, dict]] = []
        self._filling = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(("Time (s)", "Action", "Parameters"))
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        head.setSectionResizeMode(2, QHeaderView.Stretch)
        head.setHighlightSections(False)
        head.sectionResized.connect(lambda *_a: self.table.resizeRowsToContents())   # the parameters wrap
        lay.addWidget(self.table)
        buttons = []
        if flies:
            b = QPushButton("+ attitude")
            b.clicked.connect(self._add_attitude)
            buttons.append(b)
        for t in MANOEUVRE_FIELDS:
            b = QPushButton(f"+ {ACTION_NAMES[t].lower()}")
            b.clicked.connect(lambda _c, tt=t: self._add_manoeuvre(tt))
            buttons.append(b)
        if self.launcher() is not None:
            b = QPushButton("+ launch")
            b.clicked.connect(self._add_launch)
            buttons.append(b)
        rm_b = QPushButton("Remove")
        rm_b.clicked.connect(self._remove)
        # red: set apart from the add buttons (user, 8 November 2026)
        rm_b.setStyleSheet(theme.pick("QPushButton { background: #c62828; color: white; border: 1px solid #8e1b1b; "
                                      "border-radius: 3px; padding: 3px 10px; } QPushButton:hover { background: #d84343; } "
                                      "QPushButton:pressed { background: #9f1f1f; } "
                                      "QPushButton:disabled { background: #e0a0a0; color: #f6eaea; }", "danger"))
        lay.addLayout(_button_row(buttons + [rm_b]))
        self.form_area = QVBoxLayout()
        lay.addLayout(self.form_area)
        self.table.selectionModel().currentRowChanged.connect(lambda cur, _prev: self._on_row(cur.row()))
        self._refresh()

    def _on_row(self, i: int) -> None:
        if not self._filling:
            self._show(i)

    def _set_row(self, r: int) -> None:
        for c, text in enumerate(_action_cells(*self.rows[r], self.names())):
            cell = QTableWidgetItem(text)
            cell.setToolTip(text)
            self.table.setItem(r, c, cell)
        self.table.resizeRowToContents(r)

    def _fill(self, keep: Optional[dict] = None) -> None:
        """Write the lines in chronological order, the line of keep selected, no form rebuilt."""
        self._filling = True
        self.table.setCurrentItem(None)
        self.rows = sorted([("attitude", w) for w in self.owner.get("attitude", [])]
                           + [("manoeuvre", m) for m in self.manoeuvres]
                           + [("launch", la) for la in self.owner.get("launches", []) if isinstance(la, dict)],
                           key=_action_key)
        self.table.setRowCount(len(self.rows))
        for r in range(len(self.rows)):
            self._set_row(r)
        if keep is not None:
            self.select(self._row_of(keep))
        self._filling = False

    def _row_of(self, item: dict) -> int:
        return next(r for r, (_k, x) in enumerate(self.rows) if x is item)

    def select(self, r: int) -> None:
        self.table.setCurrentCell(r, 0)

    def _refresh(self, item: Optional[dict] = None) -> None:
        """Write the lines and show item (none: the last line)."""
        self._fill()
        if not self.rows:
            self._show(-1)
        else:
            self.select(len(self.rows) - 1 if item is None else self._row_of(item))

    def _add_attitude(self) -> None:
        wps = self.owner.get("attitude")
        if wps:
            w = {"t_s": min(float(wps[-1].get("t_s", 0.0)) + 10.0, self.duration()),
                 "attitude": copy.deepcopy(ATT_DEFAULTS["prograde"]),
                 "rate_dps": min(5.0, att.limits(self.owner.get("class", ""))[0])}
            wps.append(w)
        else:                                        # the first one is the initial attitude
            w = {"t_s": 0.0, "attitude": copy.deepcopy(ATT_DEFAULTS["target"])}
            self.owner["attitude"] = [w]
        self._refresh(w)
        self.on_change()

    def _add_manoeuvre(self, t: str) -> None:
        m = copy.deepcopy(MANOEUVRE_DEFAULTS[t])
        if self.default_t is not None and "t_s" in m:
            m["t_s"] = round(float(self.default_t()), 3)
        self.manoeuvres.append(m)
        self._refresh(m)
        self.on_change()

    def _add_launch(self) -> None:
        """A new launch (E1-3): LAUNCH_DEFAULT_N RVs at the playback time (not before an enemy ship appears),
        toward the first object (the ownship's) or the ownship (an enemy's), block auto for the ownship."""
        own = self.launcher()
        t = round(float(self.default_t()), 3) if self.default_t is not None else 0.0
        if own != "ship":
            t = max(t, float(self.owner.get("t_appear_s", 0.0) or 0.0))
        offered = self.launch_targets()
        if own == "ship":
            tgt = next((x for x in offered if x != "ship" and scn.launcher_of(x) is None and "#" not in x),
                       offered[0] if offered else "")
        else:
            tgt = "ship"
        la = {"t_s": t, "n": LAUNCH_DEFAULT_N, "target": tgt}
        if own == "ship":
            la["block"] = "auto"
        self.owner.setdefault("launches", []).append(la)
        self._refresh(la)
        self.on_change()

    def _remove(self) -> None:
        x = self.current
        if x is None:
            return
        wps = self.owner.get("attitude", [])
        las = self.owner.get("launches", [])
        if any(la is x for la in las):
            las[:] = [la for la in las if la is not x]
            if not las:
                del self.owner["launches"]
        elif not any(w is x for w in wps):
            self.manoeuvres[:] = [m for m in self.manoeuvres if m is not x]
        elif len(wps) > 1:
            wps[:] = [w for w in wps if w is not x]
            wps[0].pop("rate_dps", None)
            wps[0]["t_s"] = 0.0
        elif self.optional_attitude:
            del self.owner["attitude"]
        else:
            return                                   # the ship keeps its initial attitude
        self._refresh()
        self.on_change()

    def _show(self, i: int) -> None:
        _clear(self.form_area)
        self.form, self.current = None, None
        m = None
        if 0 <= i < len(self.rows):
            kind, self.current = self.rows[i]
            if kind == "attitude":
                self._waypoint_form(self.current)
            elif kind == "launch":
                self._launch_form(self.current)
            else:
                m = self.current
                self._manoeuvre_form(m)
        if self.on_select is not None:
            self.on_select(m)

    def _manoeuvre_form(self, m: dict) -> None:
        fields = list(MANOEUVRE_FIELDS[m["type"]])
        if m["type"] == "pn":                          # its target: every row the validation accepts (as a launch's)
            fields.append(_f("target", "target", "choice", choices=self.pn_targets, names=self.names, default="ship"))
        before = copy.deepcopy(m)
        form = FormWidget(fields, m)
        self.form = form

        def changed():
            self._fill(keep=m)
            self.on_change()
            if self.on_values is not None:
                self.on_values()
        form.changed.connect(changed)
        self.form_area.addWidget(form)
        if m != before:                              # the form settled a target not offered: validated
            self._set_row(self._row_of(m))
            self.on_change()

    def _launch_form(self, la: dict) -> None:
        """A launch's form (E1-1): time, count, target (every row the validation accepts, E1-4), the block for the
        ownship."""
        fields = [_f("t_s", "time (s)", min=0.0), _f("n", "RVs fired", "int", min=1),
                  _f("target", "target", "choice", choices=self.launch_targets, names=self.names)]
        if self.launcher() == "ship":
            fields.append(_f("block", "launch block", "choice", choices=scn.BLOCKS, default="auto"))
        before = copy.deepcopy(la)
        form = FormWidget(fields, la)
        self.form = form

        def changed():
            self._fill(keep=la)
            self.on_change()
        form.changed.connect(changed)
        self.form_area.addWidget(form)
        if la != before:                             # the form settled a target not offered: validated
            self._set_row(self._row_of(la))
            self.on_change()

    def _waypoint_form(self, w: dict) -> None:
        wps = self.owner["attitude"]
        before = copy.deepcopy(w)
        fields = [_f("t_s", "time (s, start of the slew)", min=0.0)]
        if w is not wps[0]:
            fields.append(_f("rate_dps", "slew rate (deg/s)", min=0.001,
                             max=att.limits(self.owner.get("class", ""))[0]))   # (RV: its agility, D1-Q5)
        form = FormWidget(fields, w)
        att_fields: Dict[str, List[Field]] = {
            "fixed": [_f("frame", "frame", "choice", choices=att.FIXED_FRAMES, names=FRAME_NAMES),
                      _f("yaw_deg", "yaw (deg)", min=-360.0, max=360.0),
                      _f("pitch_deg", "pitch (deg)", min=-90.0, max=90.0), _ROLL],
            "target": [_f("id", "target", "choice", choices=self.targets, names=self.names), _ROLL]}
        att_fields.update({t: [_ROLL] for t in ATT_DIRECTIONS})

        def changed():
            first = wps[0]
            wps.sort(key=lambda x: float(x.get("t_s", 0.0)))
            for i, x in enumerate(wps):
                if i == 0:
                    x.pop("rate_dps", None)
                else:
                    x.setdefault("rate_dps", min(5.0, att.RATE_MAX_DPS))
            if wps[0] is first:
                self._fill(keep=w)
            else:                                    # the first point has no slew rate field
                self._refresh(w)
            self.on_change()
        form.changed.connect(changed)
        self.form_area.addWidget(form)
        self.form_area.addWidget(_typed_form("attitude", att.TYPES, att_fields, ATT_DEFAULTS, w, "attitude", "type",
                                             changed))
        if w != before:                              # the form settled a value not offered (a target): validated
            self._set_row(self._row_of(w))
            self.on_change()

    def refresh(self) -> None:
        """The manoeuvre shown changed from outside (its node): the box and the lines follow."""
        if self.form is not None:
            self.form.reload()
            self._fill(keep=self.current)

    def release(self) -> None:
        """No line selected any more (a click in the view let the manoeuvre go)."""
        self._filling = True
        self.table.setCurrentItem(None)
        self.table.clearSelection()
        self._filling = False
        self._show(-1)


# ----------------------------------------------------------------------------- the tab
class ScenarioTab(QWidget):
    """Scenario editor: tree, forms, validation messages, JSON files (the separate scenario tool)."""
    scenario_changed = pyqtSignal(dict)           # the scenario on screen, after each valid change (for S6 / S7)
    validated = pyqtSignal(bool)                  # the validation's result, after each change
    title_changed = pyqtSignal(str)               # the file name (with " *" when modified)

    def __init__(self, grid=None, view: bool = True, parent=None):
        super().__init__(parent)
        self.sc: dict = new_scenario()
        self.path: Optional[str] = None
        self.modified = False
        self._mission_cache: Optional[tuple] = None   # (path, mtime, mission) of the mission file drawn
        # R1-R6, B14 (user, 29 October 2026): one column (the form of the element chosen over the tree), the 3D
        # view for the rest; "+" over the tree adds an object or a group, right-click and the Del key on an element
        # duplicate or delete it; the files in the window's menu (file_commands), the file name and the validation
        # in its status bar (status_widgets)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.currentItemChanged.connect(lambda cur, _prev: self._show(cur))
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._element_menu)
        delete = QShortcut(QKeySequence.Delete, self.tree, activated=self.delete)
        delete.setContext(Qt.WidgetShortcut)
        add = QMenu(self)
        add.addAction("Object", self.add_object)
        add.addAction("Group", self.add_group)
        tree_box = QWidget()
        tl = QVBoxLayout(tree_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        head = QHBoxLayout()
        head.addStretch(1)
        head.addWidget(uc.menu_button("+", add, tip="Add an object or a group", arrow=False))
        tl.addLayout(head)
        tl.addWidget(self.tree, 1)
        self.file_label = QLabel()
        self.status = QPushButton("")                          # R4: the validation in one line
        self.status.setFlat(True)
        self.status.setProperty("std_skip", True)              # (an indicator, not a key: its text's width)
        self.status.clicked.connect(self._show_problems)
        self.messages = QListWidget()                          # the validation's messages (status: tooltip, click)

        self.form_holder = QWidget()
        self.form_layout = QVBoxLayout(self.form_holder)
        self.form_layout.setContentsMargins(4, 0, 4, 0)
        self.form_holder.installEventFilter(self)              # a wider form widens the column
        self._col_need = 0

        if view:                                   # passes S6 / S7: 3D views and playback
            from ui.common.sim_view import SimView
            self.preview = SimView(grid, get_path=lambda: None if self.modified else self.path)
            self.scenario_changed.connect(self.preview.set_scenario)
            self.validated.connect(self.preview.set_valid)
            if hasattr(self.preview, "scenario_source"):   # L5: a node drag sends the editor's scenario now
                self.preview.scenario_source = lambda: scn.normalise(self.sc)
            self.preview.picked.connect(self._pick_from_view)
            if hasattr(self.preview, "manoeuvre_picked"):
                self.preview.manoeuvre_picked.connect(self._pick_manoeuvre)
        else:
            self.preview = QLabel("3D preview and playback (not built)")
            self.preview.setAlignment(Qt.AlignCenter)

        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QScrollArea.NoFrame)
        form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # the fields narrow with the column
        form_scroll.setWidget(self.form_holder)
        # (user, 29 October 2026, replaces B6) the tree on top, the options of the element chosen in it under it:
        # the tree at the height of its rows, the options take the rest
        split_col = QSplitter(Qt.Vertical)
        split_col.addWidget(tree_box)
        split_col.addWidget(form_scroll)
        split_col.setStretchFactor(0, 0)
        split_col.setStretchFactor(1, 1)
        split_col.setSizes([COMPACT_TREE_H, 800])
        self._col_split = split_col
        split_col.installEventFilter(self)                     # B9: the fit again when the column changes height
        self.tree.itemExpanded.connect(lambda _it: self._fit_form())
        self.tree.itemCollapsed.connect(lambda _it: self._fit_form())
        self.left_col = QGroupBox("Elements")                  # the tree and the options of its element, one frame
        cl = QVBoxLayout(self.left_col)
        cl.setContentsMargins(4, 4, 4, 4)
        cl.addWidget(split_col)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.left_col)
        # (user, 29 October 2026) the information in a column right of the options column
        self.side_col = getattr(self.preview, "side_panel", None)
        if self.side_col is not None:
            split.addWidget(self.side_col)
        split.addWidget(self.preview)
        self.info_col = getattr(self.preview, "info_panel", None)   # right: the tactical information (user, 13 Dec 2026)
        if self.info_col is not None:
            split.addWidget(self.info_col)
        for i in range(split.count()):
            split.setStretchFactor(i, 1 if split.widget(i) is self.preview else 0)
        split.setChildrenCollapsible(False)           # (no column dragged to nothing: Rationalised_UI_spec.md 13.1)
        self._split = split
        from ui import theme as _th
        if _th.rationalised():                         # (the rules meet the dividing lines: user 13 Dec 2026)
            from ui.theme import chrome as _ch
            _ch.rule_handles(split, self.preview)
        QTimer.singleShot(0, self._fit_columns)
        if theme.rationalised():                      # (again at each HMI SIZE, once the new sizes are laid out)
            theme.on_hmi(split, lambda _s: QTimer.singleShot(0, self._fit_columns))
        lay = QVBoxLayout(self)
        m = 4 if theme.CLASSIC else 0                 # (the columns to the window's edges, as the Player: user 13 Dec 2026)
        lay.setContentsMargins(m, m, m, m)
        lay.addWidget(split, 1)
        self.loaded = False                       # P1: the 3D view alone until a file is created or opened
        self._rebuild_tree()
        self._validate()
        self._set_loaded(False)

    def _set_loaded(self, on: bool) -> None:
        """P1 (user, 29 October 2026): before a file is created or opened, the 3D view alone (no editor, no
        controls, no playback, no status); after, everything."""
        self.loaded = on
        self.left_col.setVisible(True)                # (user, 13 December 2026: every element shown at start,
        self.left_col.setEnabled(on)                  # greyed until a file is created or opened)
        for w in (self.file_label, self.status):
            if w.parentWidget() is not None:          # (the file name in no bar: the window's title, as the Player)
                w.setVisible(True)
        if hasattr(self.preview, "set_controls_visible"):
            self.preview.set_controls_visible(on)

    def _element_menu(self, pos) -> None:
        """Right-click on an object or a group: duplicate or delete it."""
        it = self.tree.itemAt(pos)
        if it is None or it.data(0, Qt.UserRole)[1] < 0:
            return
        self.tree.setCurrentItem(it)
        menu = QMenu(self)
        menu.addAction("Duplicate", self.duplicate)
        menu.addAction("Delete", self.delete)
        menu.exec_(self.tree.viewport().mapToGlobal(pos))

    def primary_action(self) -> Optional[QWidget]:
        """The mode's main action, for its style: none (fork RADARv6_RS, L5, user 8 November 2026: no "Propagate",
        the computation front follows every edit)."""
        return None

    def file_commands(self) -> list:
        """(text, slot, icon) of the scenario in the window's menu (before a file is created or opened, only New
        and Open are enabled: needs_file)."""
        own = [("New...", self.new, "SP_FileIcon"), ("Open...", self.open, "SP_DialogOpenButton"),
               ("Save", self.save, "SP_DialogSaveButton"), ("Save as...", self.save_as, "SP_DialogSaveButton"),
               ("Scenario properties...", lambda: self.edit_properties(), "SP_FileDialogDetailedView"),
               ("Export mission at t...", self.export_mission, "SP_ArrowRight")]
        return own + (self.preview.file_commands() if hasattr(self.preview, "file_commands") else [])

    def status_widgets(self) -> list:
        """The file name and the validation, then the propagation's state, for the window's status bar."""
        own = [self.file_label, self.status]
        return own + (self.preview.status_widgets() if hasattr(self.preview, "status_widgets") else [])

    def _show_problems(self) -> None:
        err = [self.messages.item(i).text() for i in range(self.messages.count())]
        if err and err != ["Scenario valid"]:
            QMessageBox.information(self, "Scenario", f"{len(err)} problem(s):\n\n" + "\n".join(err))

    def _fit_columns(self) -> None:
        """At start (and when a file is opened): the column at the width the forms need, the Info column at the
        width of its widest rows, the rest of the window to the 3D view (user, 29 October 2026)."""
        w0 = self._col_need = self._column_need()
        if self.side_col is None:
            total = max(self._split.width(), w0 + VIEW_MIN_W)
            self._split.setSizes([w0, total - w0])
        else:
            side = self.preview.side_width()              # the view's options
            total = self._split.width()                   # Info (right) fits its longest line if the window
            info = max(220, min(self.preview.info_width(), total - w0 - side - VIEW_MIN_W))   # leaves room for it
            self._split.setSizes([w0, side, max(VIEW_MIN_W, total - w0 - side - info), info])
        self._fit_form()

    def _column_need(self) -> int:
        """px: the column's width with every field of the form at its natural width (not its narrowest), the tree's
        rows and the action table's columns whole (user, 1 November 2026)."""
        t = self.tree
        tree = t.sizeHintForColumn(0) + 2 * t.frameWidth() + 12
        tables = [sum(max(x.sizeHintForColumn(c), x.horizontalHeader().sectionSizeHint(c))   # (the heads whole too)
                      for c in range(x.columnCount())) + 2 * x.frameWidth() + 24
                  for x in self.form_holder.findChildren(QTableWidget)]
        bar = self.style().pixelMetric(QStyle.PM_ScrollBarExtent)
        return max(tree, self.form_holder.sizeHint().width(), FORM_MIN_W, *tables) + bar + 18

    def _widen_column(self) -> None:
        """The column widened, at the 3D view's expense, when a form needs more than any before it; a width set by
        hand stays until then."""
        need = self._column_need()
        if not self.loaded or need <= self._col_need:
            return
        self._col_need = need
        sizes = self._split.sizes()
        iv = self._split.indexOf(self.preview)        # (the 3D view: Info is right of it, user 13 December 2026)
        grow = min(need - sizes[0], sizes[iv] - VIEW_MIN_W)
        if grow > 0:
            sizes[0] += grow
            sizes[iv] -= grow
            self._split.setSizes(sizes)

    # ------------------------------------------------------------------ files
    def _confirm_discard(self) -> bool:
        return uc.confirm_discard(self, "Scenario", self.modified, save=self.save, is_modified=lambda: self.modified)

    def new(self) -> None:
        """P1: a new file, its properties asked first (Cancel: no file created)."""
        if not self._confirm_discard():
            return
        sc = new_scenario()
        if self.edit_properties(sc, "New scenario"):
            self._set_scenario(sc, None)

    def open(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open a scenario", SCENARIO_DIR, "Scenario (*.json)")   # (always)
        if path:
            from ui.common import controls as _uc
            with _uc.busy(self, f"Opening {os.path.basename(path)}..."):
                self.open_path(path)

    @staticmethod
    def _empty_scenario() -> dict:
        """A work file without a scenario yet (a mission alone): the editor's new scenario."""
        return new_scenario()

    def _is_work_file(self) -> bool:
        from sim import document
        try:
            with open(self.path, encoding="utf-8") as fh:
                return document.kind(json.load(fh)) == "document"
        except (OSError, ValueError):
            return False

    def check_external(self) -> None:
        """The work file changed on disk by the mission preparation (user, 11 November 2026): its scenario section
        reloaded when the editor has no unsaved change (else said); the mission's volumes follow by themselves."""
        if self.path is None or not os.path.exists(self.path):
            return
        mtime = os.path.getmtime(self.path)
        if getattr(self, "_disk_mtime", None) is None or mtime == self._disk_mtime:
            self._disk_mtime = mtime
            return
        self._disk_mtime = mtime
        from sim import document
        disk = document.read_section(self.path, "scenario")
        if isinstance(disk, dict) and json.dumps(disk, sort_keys=True) != json.dumps(
                {k: v for k, v in self.sc.items() if k != "mission"}, sort_keys=True):
            if self.modified:
                QMessageBox.information(self, "Scenario", "The scenario was changed in the file by another tool; your "
                                        "unsaved changes are kept (saving them replaces it).")
            else:
                self.open_path(self.path)
                return
        self._push_mission()

    def open_path(self, path: str) -> None:
        try:
            with open(path, encoding="utf-8") as fh:
                sc = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            QMessageBox.critical(self, "Scenario", f"{path}: {exc}")
            return
        if not isinstance(sc, dict):
            QMessageBox.critical(self, "Scenario", f"{path}: not a scenario (a JSON object is needed)")
            return
        from sim import document
        if document.kind(sc) == "document":           # the work file (user, 11 November 2026): its scenario section
            sc = sc.get("scenario") or self._empty_scenario()
        elif document.kind(sc) == "mission":          # a mission (its flight plan, or none yet)
            sc = (sc.get("flight_plan") or {}).get("scenario") or self._empty_scenario()
        sc = dict(sc)
        sc.setdefault("objects", [])
        sc.setdefault("groups", [])
        self._set_scenario(sc, path)          # loaded as written: the problems show in the validation list

    def save(self) -> None:
        if self.path is None:
            self.save_as()
        else:
            self._write(self.path)

    def save_as(self) -> None:
        # the name typed in the scenario's properties as the file's name (user, 11 November 2026)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str((self.sc.get("meta") or {}).get("name") or "")).strip(" .")
        start = os.path.join(self._dir(), (name or "scenario") + ".json")
        path, _ = QFileDialog.getSaveFileName(self, "Save the scenario", start, "Scenario (*.json)")
        if path:
            self._write(path if path.endswith(".json") else path + ".json")

    def _write(self, path: str) -> None:
        err = scn.validate(self.sc)
        if err and QMessageBox.question(self, "Scenario", f"The scenario has {len(err)} problem(s). Save anyway?",
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:                                          # the work file: the scenario section only (user, 11 Nov 2026)
            from sim import document                  # (a save as: the open file's mission goes with it, E1)
            document.save_sections(path, {"scenario": self.sc}, check=False, source=self.path)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Scenario", f"{path}: {exc}")
            return
        self.path, self.modified = path, False
        self._disk_mtime = os.path.getmtime(path)
        self._update_title()
        self._push_mission()

    def export_mission(self) -> None:
        """Pass S4 (N9): the scenario's mission with the navigation and the sky at an instant t, for the mission
        preparation (the scenario is propagated up to t)."""
        if self.path is None or self.modified:
            QMessageBox.information(self, "Scenario", "Save the scenario first.")
            return
        try:
            from sim import run as srun
            sc = srun.load_scenario(self.path)        # (the work file's scenario section, or a former scenario)
        except scn.ScenarioError as exc:
            QMessageBox.critical(self, "Scenario", str(exc))
            return
        if not sc.get("mission"):
            QMessageBox.information(self, "Scenario", "The scenario names no mission file.")
            return
        dur = scn.duration(sc) if not scn.endless(sc) else 1e9     # (DW-5c: no end date, the editor's own bound)
        t, ok = QInputDialog.getDouble(self, "Export mission at t", "t (s from the epoch):", 0.0, 0.0, dur, 3)
        if not ok:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Save the mission", self._dir(), "Mission (*.json)")
        if not out:
            return
        from infra import mission as cm
        from truth import engine, propagate
        try:
            short = copy.deepcopy(sc)
            short["meta"]["duration_s"] = max(t, float(sc["meta"]["step_s"]))
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                m, alerts = engine.mission_at(sc, propagate.propagate(short), t)
            finally:
                QApplication.restoreOverrideCursor()
            cm.save_mission_json(out if out.endswith(".json") else out + ".json", m)
        except (scn.ScenarioError, OSError, ValueError) as exc:
            QMessageBox.critical(self, "Scenario", str(exc))
            return
        QMessageBox.information(self, "Scenario", "Mission written." + ("\n\n" + "\n".join(alerts) if alerts else ""))

    def _dir(self) -> str:
        """The file dialogs' folder: the current file's, else the tool's scenarios folder (user, 29 October 2026)."""
        return os.path.dirname(self.path) if self.path else SCENARIO_DIR

    def _set_scenario(self, sc: dict, path: Optional[str]) -> None:
        self.sc, self.path, self.modified = sc, path, False
        self._disk_mtime = os.path.getmtime(path) if path and os.path.exists(path) else None
        self._set_loaded(True)
        self._rebuild_tree()
        self._validate()
        self._update_title()
        QTimer.singleShot(0, self._fit_columns)
        if hasattr(self.preview, "set_view"):            # a scenario created or opened: the global view first, as the
            self.preview.set_view("global")              # Player (user, 13 December 2026)
        if hasattr(self.preview, "propagate_loaded"):
            self.preview.propagate_loaded()

    def _update_title(self) -> None:
        self.file_label.setText(uc.file_title(self.path, self.modified))
        self.title_changed.emit(self.file_label.text())

    # ------------------------------------------------------------------ tree
    def _rebuild_tree(self, select: Optional[Tuple[str, int]] = None) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        self.n_ship = QTreeWidgetItem([_shown_ship(self.sc)])      # the ship by its name (user: OWNSHIP)
        self.n_ship.setData(0, Qt.UserRole, ("ship", -1))
        self.n_obj = QTreeWidgetItem(["Objects"])
        self.n_obj.setData(0, Qt.UserRole, ("objects", -1))
        self.n_grp = QTreeWidgetItem(["Groups"])
        self.n_grp.setData(0, Qt.UserRole, ("groups", -1))
        self.tree.addTopLevelItems([self.n_ship, self.n_obj, self.n_grp])     # (the properties: a dialog, P1)
        found = None
        for kind, parent in (("objects", self.n_obj), ("groups", self.n_grp)):
            for i, o in enumerate(self.sc.get(kind, [])):
                it = QTreeWidgetItem([self._item_label(kind, o)])
                it.setData(0, Qt.UserRole, (kind, i))
                parent.addChild(it)
                if select == (kind, i):
                    found = it
        self._sync_launch_items()
        if select is not None and select[0] == "launch":
            found = self._launch_item(*select[1])
        self.tree.expandAll()
        self.tree.blockSignals(False)
        self.tree.setCurrentItem(found or self.n_ship)

    def _launchers(self) -> List[Tuple[QTreeWidgetItem, str, int, dict]]:
        """(tree item, owner kind, owner index, owner) of the ownship and of every object that has launches."""
        out = [(self.n_ship, "ship", -1, self.sc.get("ship", {}))]
        for i, o in enumerate(self.sc.get("objects", [])[:self.n_obj.childCount()]):
            if isinstance(o, dict) and o.get("launches"):
                out.append((self.n_obj.child(i), "objects", i, o))
        return out

    def _launch_label(self, la: dict) -> str:
        t, n = la.get("t_s", "?"), la.get("n", "?")
        _src, tgt = scn.target_ref(la)
        t = f"{t:g}" if isinstance(t, (int, float)) else str(t)
        return f"Launch {t} s: {n} x RV -> {self._names().get(tgt, tgt)}"

    def _launch_item(self, owner_kind: str, owner_i: int, k: int) -> Optional[QTreeWidgetItem]:
        for item, kind, i, _o in self._launchers():
            if (kind, i) == (owner_kind, owner_i) and 0 <= k < item.childCount():
                return item.child(k)
        return None

    def _sync_launch_items(self) -> None:
        """E1-2 (user, 6 December 2026): one child per launch under its ship in the Elements tree (its time, count,
        target), kept in step with the launches without rebuilding the tree (the form being edited stays)."""
        blocked = self.tree.blockSignals(True)
        try:
            cur = self.tree.currentItem()
            for item, kind, i, o in [(self.n_ship, "ship", -1, self.sc.get("ship", {}))] + [
                    (self.n_obj.child(j), "objects", j, x) for j, x in
                    enumerate(self.sc.get("objects", [])[:self.n_obj.childCount()])]:
                las = [la for la in (o.get("launches") or []) if isinstance(la, dict)] if isinstance(o, dict) else []
                while item.childCount() > len(las):
                    gone = item.takeChild(item.childCount() - 1)
                    if gone is cur:
                        self.tree.setCurrentItem(item)
                        cur = item
                for k, la in enumerate(las):
                    if k >= item.childCount():
                        child = QTreeWidgetItem([""])
                        child.setData(0, Qt.UserRole, ("launch", (kind, i, k)))
                        item.addChild(child)
                        item.setExpanded(True)
                    item.child(k).setText(0, self._launch_label(la))
        finally:
            self.tree.blockSignals(blocked)

    def _item_label(self, kind: str, o: dict) -> str:
        if kind == "groups":
            around = _shown_ship(self.sc) if o.get("around") == "ship" else o.get("around", "?")   # (its name)
            return f"{o.get('id', '?')} ({o.get('n', '?')} x {o.get('class', '?')} around {around})"
        return f"{o.get('id', '?')} ({o.get('class', '?')})"

    def _selected(self) -> Tuple[str, int]:
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it is not None else ("ship", -1)

    def _unique_id(self, base: str) -> str:
        used = set(scn.object_ids(self.sc))
        i = 1
        while f"{base}-{i}" in used:
            i += 1
        return f"{base}-{i}"

    def add_object(self) -> None:
        self.sc.setdefault("objects", []).append(
            {"id": self._unique_id("OBJ"), "class": "GENERIC", "t_appear_s": 0.0,
             "state": copy.deepcopy(ORBIT_DEFAULTS["relative"]), "manoeuvres": []})
        self._changed(rebuild=("objects", len(self.sc["objects"]) - 1))

    def add_group(self) -> None:
        objs = self.sc.get("objects", [])
        if not objs:
            QMessageBox.information(self, "Scenario", "A group is drawn around an object: add an object first.")
            return
        self.sc.setdefault("groups", []).append(
            {"id": self._unique_id("GRP"), "class": "DECOY", "n": 10, "around": objs[0]["id"], "pos_sigma_m": 1000.0,
             "vel_sigma_mps": 10.0, "t_appear_s": 0.0, "manoeuvres": []})
        self._changed(rebuild=("groups", len(self.sc["groups"]) - 1))

    def duplicate(self) -> None:
        kind, i = self._selected()
        if kind in ("objects", "groups") and i >= 0:
            o = copy.deepcopy(self.sc[kind][i])
            o["id"] = self._unique_id(o.get("id", "OBJ").split("-")[0])
            self.sc[kind].append(o)
            self._changed(rebuild=(kind, len(self.sc[kind]) - 1))

    def delete(self) -> None:
        kind, i = self._selected()
        if kind == "launch":                             # a launch chosen in the tree: removed (E1-2)
            owner_kind, owner_i, k = i
            o = self.sc.get("ship", {}) if owner_kind == "ship" else self.sc["objects"][owner_i]
            del o["launches"][k]
            if not o["launches"]:
                del o["launches"]
            self._changed(rebuild=("ship", -1) if owner_kind == "ship" else ("objects", owner_i))
            return
        if kind in ("objects", "groups") and i >= 0:
            del self.sc[kind][i]
            self._changed(rebuild=(kind, max(0, i - 1)) if self.sc[kind] else ("ship", -1))

    # ------------------------------------------------------------------ forms
    def _show(self, item: Optional[QTreeWidgetItem]) -> None:
        if hasattr(self.preview, "edit_manoeuvre"):
            self.preview.edit_manoeuvre(None)                  # no node until a manoeuvre is chosen again
        _clear(self.form_layout)
        if item is None:
            return
        kind, i = item.data(0, Qt.UserRole)
        launch = None
        if kind == "launch":                             # E1-2: its ship's form, the launch's line chosen
            launch = i
            kind, i = ("ship", -1) if i[0] == "ship" else ("objects", i[1])
        if kind == "ship":
            w = self._ship_form()
        elif kind in ("objects", "groups") and i >= 0:
            w = self._object_form(kind, i)
        else:
            w = QLabel("Select an element in the tree above, or add one with '+'.")
        self.form_layout.addWidget(w)
        self.form_layout.addStretch(1)
        if launch is not None:
            self._open_launch(launch)
        QTimer.singleShot(0, self._fit_form)
        self._select_in_view(kind, i)

    def _open_launch(self, launch: Tuple[str, int, int]) -> None:
        """The line of launch (owner kind, owner index, rank) chosen in the action list shown."""
        owner_kind, owner_i, k = launch
        o = self.sc.get("ship", {}) if owner_kind == "ship" else self.sc["objects"][owner_i]
        ml = self.form_holder.findChild(ActionList)
        las = o.get("launches") or []
        if ml is not None and ml.owner is o and 0 <= k < len(las):
            ml.select(ml._row_of(las[k]))

    def _pick_from_view(self, key: str) -> None:
        """A body clicked in the 3D view chosen in the tree too (user, 29 October 2026): OWNSHIP, an object, the
        group of a group member, a multitrack's first member's; the view keeps the body clicked (a group's member
        stays the one clicked)."""
        from ui.common.sim_view import MT_SEL, OWNSHIP
        if key.startswith(MT_SEL):
            key = key[len(MT_SEL):].split("|")[0]
        item = None
        if key == OWNSHIP:
            item = self.n_ship
        elif scn.launcher_of(key) is not None:            # E1-6: a launched RV, its launch under its ship
            item = self._launch_item_of(key)
        else:
            objs = [o.get("id") for o in self.sc.get("objects", [])]
            grps = [g.get("id") for g in self.sc.get("groups", [])]
            if key in objs:
                item = self.n_obj.child(objs.index(key))
            elif "#" in key and key.rsplit("#", 1)[0] in grps:
                item = self.n_grp.child(grps.index(key.rsplit("#", 1)[0]))
        if item is None or item is self.tree.currentItem():
            return
        self._from_view = True
        try:
            self.tree.setCurrentItem(item)
        finally:
            self._from_view = False

    def _launch_item_of(self, kid: str) -> Optional[QTreeWidgetItem]:
        """The tree item of the launch a launched RV (its id "<launcher>/RV#<k>") comes from (E1-6), None when the
        scenario no longer has it."""
        hit = next(((owner, la) for x, owner, _j, la in scn.launched_rvs(self.sc) if x == kid), None)
        if hit is None:
            return None
        owner, la = hit
        if owner == "ship":
            kind, i, o = "ship", -1, self.sc.get("ship", {})
        else:
            i = next((n for n, x in enumerate(self.sc.get("objects", [])) if x.get("id") == owner), None)
            if i is None:
                return None
            kind, o = "objects", self.sc["objects"][i]
        k = next((n for n, x in enumerate(o.get("launches") or []) if x is la), None)
        return self._launch_item(kind, i, k) if k is not None else None

    def _pick_manoeuvre(self, kind: str, oid: str, k: int) -> None:
        """An event's mark of a manoeuvre clicked in the 3D view (user, 8 November 2026): after its body (picked, the
        tree), its line chosen in the action list, which shows its node in the views."""
        owner = self.sc.get("ship") if kind == "ship" else next(
            (o for o in self.sc.get(kind, []) if o.get("id") == oid), None)
        ms = owner.get("manoeuvres", []) if owner is not None else []
        if not 0 <= k < len(ms):
            return
        ml = self.form_holder.findChild(ActionList)
        if ml is None or ml.owner is not owner:
            return
        r = ml._row_of(ms[k])
        if ml.table.currentRow() == r and ml.current is ms[k]:
            return                                     # (already the one shown, its node with it)
        ml.select(r)

    def _select_in_view(self, kind: str, i: int) -> None:
        """The unit chosen in the tree selected in the 3D view too, its Info shown (user, 29 October 2026): the ship,
        an object, a group by its first member; a heading of the tree changes nothing."""
        if not hasattr(self.preview, "select") or getattr(self, "_from_view", False):
            return                                     # (chosen by a click in the view: it keeps what was clicked)
        from ui.common.sim_view import OWNSHIP
        if kind == "ship":
            self.preview.select(OWNSHIP)
        elif kind in ("objects", "groups") and 0 <= i < len(self.sc.get(kind, [])):
            oid = self.sc[kind][i].get("id")
            self.preview.select(f"{oid}#0" if kind == "groups" else oid)

    def eventFilter(self, obj, ev) -> bool:
        if obj is getattr(self, "_col_split", None) and ev.type() == QEvent.Resize:
            QTimer.singleShot(0, self._fit_form)
        elif obj is self.form_holder and ev.type() == QEvent.LayoutRequest:
            QTimer.singleShot(0, self._widen_column)
        return super().eventFilter(obj, ev)

    def _tree_need(self) -> int:
        """px: the height the tree shows all its rows in, with its header (at least COMPACT_TREE_H)."""
        t = self.tree
        rows, stack = 0, [t.topLevelItem(i) for i in range(t.topLevelItemCount())]
        while stack:
            it = stack.pop()
            rows += 1
            if it.isExpanded():
                stack.extend(it.child(j) for j in range(it.childCount()))
        row_h = t.sizeHintForRow(0) if t.topLevelItemCount() else 0
        row_h = row_h if row_h > 0 else t.fontMetrics().height() + 4
        buttons = self._col_split.widget(0).sizeHint().height() - t.sizeHint().height()
        return max(rows * row_h + 2 * t.frameWidth() + 4 + max(buttons, 0), COMPACT_TREE_H)

    def _fit_form(self) -> None:
        """B9 (user, 29 October 2026): the tree on top at the height of its rows (at most TREE_MAX_SHARE of the
        column, it scrolls beyond), the options of the element chosen under it take the rest (they scroll when
        taller)."""
        split = getattr(self, "_col_split", None)
        if split is None:
            return
        total = sum(split.sizes())
        if total <= 0:
            return
        h = min(self._tree_need(), int(TREE_MAX_SHARE * total))
        split.setSizes([h, total - h])

    def edit_properties(self, sc: Optional[dict] = None, title: str = "Scenario properties") -> bool:
        """P1 (user, 29 October 2026): the properties valid for the whole file (name, epoch, duration, truth step,
        seed, navigation errors and log, sky types, central body, mission file) in a dialog, opened when a file is
        created and from the menu; OK applies them (to sc, the scenario shown by default), Cancel leaves them."""
        target = self.sc if sc is None else sc
        work = {"meta": copy.deepcopy(target.get("meta", {})), "central_body": target.get("central_body"),
                "mission": target.get("mission")}
        work = {k: v for k, v in work.items() if v is not None}
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        lay.addWidget(self._meta_form(work))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        body0 = target.get("central_body", "earth")
        if dlg.exec_() != QDialog.Accepted:
            return False
        target["meta"] = work["meta"]
        for key in ("central_body", "mission"):
            if work.get(key) not in (None, ""):
                target[key] = work[key]
            else:
                target.pop(key, None)
        body = target.get("central_body", "earth")
        if body != body0 and body in scn.bodies():      # OWNSHIP placed around its new body (user, 30 October 2026)
            target.setdefault("ship", {})["orbit"] = scn.equatorial_orbit(body)
        if sc is None:
            self._changed()
            self._show(self.tree.currentItem())         # a form showing the duration (waypoints) follows it
        return True

    def _meta_form(self, holder: dict) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        meta = holder.setdefault("meta", {})
        f1 = FormWidget([_f("name", "name", "text"), _f("epoch_utc", "epoch (UTC, ISO 8601)", "text"),
                         _f("duration_s", "duration (s)", min=0.001), _f("step_s", "truth step (s, empty: default)",
                                                                           min=0.0, dec=4,
                                                                           default=float(P.get("sim.step_s"))),
                         _f("seed", "seed", "int", default=1),
                         _f("nav_errors", "navigation errors (true / false)", "json"),
                         _f("log_nav", "store the 100 Hz navigation (true / false)", "json"),
                         _f("sun_type", "Sun type (sky)", "choice", choices=lambda: scn.sky_types("sun")),
                         _f("earth_type", "Earth type (sky)", "choice", choices=lambda: scn.sky_types("earth"))], meta)
        lay.addWidget(f1)
        # DW-5c C1 (user, 16 December 2026): "No end date" greys the duration and writes duration_s null (the play
        # ends at the ship's loss or when the player stops); unticked, the duration shown again
        _kind, spin = f1.widgets["duration_s"]
        endless = QCheckBox("No end date (played until the ship is lost or the player stops)")
        endless.setChecked(meta.get("duration_s") is None)
        if endless.isChecked():                       # (the value offered when unticked: a new scenario's)
            spin.blockSignals(True)
            spin.setValue(float(new_scenario()["meta"]["duration_s"]))
            spin.blockSignals(False)
            meta["duration_s"] = None
        spin.setEnabled(not endless.isChecked())

        def endless_toggled(on: bool) -> None:
            spin.setEnabled(not on)
            meta["duration_s"] = None if on else float(spin.value())
            f1.changed.emit()
        endless.toggled.connect(endless_toggled)
        lay.addWidget(endless)
        f2 = FormWidget([_f("central_body", "central body", "choice",
                            choices=lambda: list(scn.bodies()) or ["earth", "moon"]),
                         _f("mission", "mission file (relative to the scenario)", "text")], holder)
        lay.addWidget(f2)
        return box

    def _ship_form(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        ship = self.sc.setdefault("ship", {})
        name = FormWidget([_f("name", "name", "text", default=scn.DEFAULT_SHIP_NAME)], ship)   # renamable (user)

        def renamed():
            self.n_ship.setText(0, _shown_ship(self.sc))
            self._changed(relabel=("ship", -1))
        name.changed.connect(renamed)
        lay.addWidget(name)
        lay.addWidget(_typed_form("orbit", ("elements", "state"), ORBIT_FIELDS, ORBIT_DEFAULTS, ship, "orbit", "type",
                                  self._changed))
        ship.setdefault("attitude", copy.deepcopy(att.DEFAULT_SHIP))
        # manoeuvres as any object's (user, 29 October 2026)
        # attitude targets: the objects and the RVs launched by the others (user, 14 December 2026)
        lay.addWidget(_actions_box(self._action_list("ship", ship, lambda: ([x.get("id") for x in self.sc.get("objects", [])]
                                                                            + self._other_rvs("ship")),
                                                     optional_attitude=False, launcher=lambda: "ship",
                                                     pn_targets=lambda: self.pn_targets({"ship"}))))
        return box

    def _all_targets(self) -> List[str]:
        """Every row a launch or a guidance may name: the ownship, the objects, the group members, the launched RVs."""
        out = ["ship"] + [o.get("id") for o in self.sc.get("objects", []) if isinstance(o.get("id"), str)]
        for g in self.sc.get("groups", []):
            n = g.get("n")
            if isinstance(g.get("id"), str) and isinstance(n, int) and not isinstance(n, bool):
                out += [f"{g['id']}#{k}" for k in range(max(n, 0))]
        return out + [kid for kid, _o, _j, _la in scn.launched_rvs(self.sc)]

    def launch_targets(self, launcher: Optional[str]) -> List[str]:
        """Every target a launch of launcher may aim at (E1-4, as validate): the ownship, the objects, the group
        members, the RVs launched by the other ships; never the launcher itself nor its own RVs."""
        return [x for x in self._all_targets() if x != launcher and scn.launcher_of(x) != launcher]

    def pn_targets(self, own: set) -> List[str]:
        """Every target the terminal guidance of a row may aim at (as validate, user 14 December 2026): as a
        launch's, own the row's ids (an object's id, a group's members, "ship"): never one of them nor their RVs."""
        return [x for x in self._all_targets() if (scn.launcher_of(x) or x) not in own]

    def _other_rvs(self, own: Optional[str]) -> List[str]:
        """The launched RVs a body may aim its attitude at: all but its own (user, 14 December 2026)."""
        return [kid for kid, owner, _j, _la in scn.launched_rvs(self.sc) if owner != own]

    def _names(self) -> Dict[str, str]:
        """id -> name shown: the ownship by its name, its RVs as <name>/RV#<k> (the ids stay "ship/RV#<k>")."""
        name = _shown_ship(self.sc)
        out = {"ship": name}
        for kid, owner, _j, _la in scn.launched_rvs(self.sc):
            if owner == "ship":
                out[kid] = name + kid[len("ship"):]
        return out

    def _action_list(self, row_id: str, owner: dict, targets: Optional[Callable[[], List[str]]] = None,
                     optional_attitude: bool = True, launcher: Optional[Callable[[], Optional[str]]] = None,
                     pn_targets: Callable[[], List[str]] = list) -> "ActionList":
        """The actions of the ship, an object or a group (its first member), linked to the manoeuvre node of the 3D
        views (user, 29 October 2026): the manoeuvre chosen shows its node; the node's edits show in the box. targets:
        what the body can aim at when it flies waypoints (None: it does not); pn_targets: what its terminal guidance
        can aim at."""
        ml = ActionList(owner, self._changed, targets or list, self._duration, flies=targets is not None,
                        optional_attitude=optional_attitude,
                        default_t=lambda: float(getattr(self.preview, "t", 0.0)),
                        names=self._names, launcher=launcher,
                        launch_targets=lambda: self.launch_targets(launcher() if launcher is not None else None),
                        pn_targets=pn_targets)

        def on_edit(final: bool) -> None:
            ml.refresh()
            if final:
                self._changed()
            else:
                self.modified = True
                self._update_title()

        def on_select(m: Optional[dict]) -> None:
            if hasattr(self.preview, "edit_manoeuvre"):
                self.preview.edit_manoeuvre(row_id if m is not None else None, owner, m, on_edit, ml.release)

        ml.on_select = on_select
        ml.on_values = lambda: self.preview.manoeuvre_values_changed() if hasattr(
            self.preview, "manoeuvre_values_changed") else None
        if ml.current in ml.manoeuvres:                        # (the list chose its last line already)
            on_select(ml.current)
        return ml

    def _duration(self) -> float:
        d = self.sc.get("meta", {}).get("duration_s")
        return float(d) if isinstance(d, (int, float)) and d > 0 else 1e9

    def _object_form(self, kind: str, i: int) -> QWidget:
        o = self.sc[kind][i]
        box = QWidget()
        lay = QVBoxLayout(box)
        classes = sorted(rm.TARGETS)
        # terms (user, 29 October 2026): "characterisation" for the class, "classification" for the identity
        fields = [_f("id", "name", "text"), _f("class", "characterisation", "choice", choices=classes),
                  _f("identity", "classification", "choice", choices=scn.IDENTITIES, default=scn.DEFAULT_IDENTITY),
                  _f("t_appear_s", "appears at (s)", min=0.0)]
        if kind == "objects":
            fields.append(_f("jammer", "jammer", "choice", choices=[""] + sorted(scn.jammer_classes())))
        else:
            fields += [_f("n", "count", "int", min=1),
                       _f("around", "around", "choice", choices=["ship"] + [x["id"] for x in self.sc.get("objects", [])],
                          names=lambda: {"ship": _shown_ship(self.sc)}),
                       _f("pos_sigma_m", "position spread (m, 1 sigma)", min=0.0),
                       _f("vel_sigma_mps", "velocity spread (m/s, 1 sigma)", min=0.0)]
        # the RCS of the truth (step F of Documentation/truth/RV_flight_specification.md): the class's default file, a
        # calculator table of assets/truth/rcs, or the class's approximate model
        fields.append(_f("rcs_file", "RCS file", "choice", choices=lambda: [""] + rt.models() + [rt.NONE],
                         names=lambda: {"": f"class default ({rt.class_files().get(o.get('class'), 'class model')})",
                                        rt.NONE: "class model (approximate)"}))
        fields.append(_f("overrides", "class overrides (JSON)", "json"))
        form = FormWidget(fields, o)
        cls0 = o.get("class")
        id0 = [o.get("id")]

        def changed():
            if o.get("id") != id0[0] and isinstance(o.get("id"), str) and o["id"]:
                scn.rename_refs(self.sc, id0[0], o["id"], group=kind == "groups")   # the references follow (user)
                id0[0] = o["id"]
            if o.get("class") != cls0 and o.get("class") not in att.FLYING_CLASSES:
                o.pop("attitude", None)
            self._changed(relabel=(kind, i))
            if o.get("class") != cls0:
                self._show(self.tree.currentItem())      # the attitude actions follow the class
        form.changed.connect(changed)
        lay.addWidget(form)
        if kind == "objects":
            lay.addWidget(_typed_form("initial state", ("relative", "elements", "state"), ORBIT_FIELDS, ORBIT_DEFAULTS,
                                      o, "state", "type", self._changed))
        targets = None
        if kind == "objects" and o.get("class") in att.FLYING_CLASSES:     # none: the class's default attitude (G5)
            # the ship (shown by its name) and the other objects by their current ids, the RVs launched by the
            # others (user, 14 December 2026); not the groups (the validation refuses them as attitude targets)
            targets = lambda: (["ship"] + [x.get("id") for x in self.sc.get("objects", []) if x is not o]  # noqa: E731
                               + self._other_rvs(o.get("id")))
        # RV launches (E1): a SHIP object launches; another class keeps its launches shown, the validation
        # refusing them, to be removed (E1-5)
        launcher = (lambda: o.get("id")) if kind == "objects" and o.get("class") in scn.LAUNCH_CLASSES else None
        def own() -> set:                              # the row's ids: the object, or the group's members
            if kind == "objects":
                return {o.get("id")}
            n = o.get("n")
            return {f"{o.get('id')}#{k}" for k in range(n if isinstance(n, int) and not isinstance(n, bool) else 0)}
        lay.addWidget(_actions_box(self._action_list(o.get("id", "") if kind == "objects" else f"{o.get('id', '')}#0",
                                                     o, targets, launcher=launcher,
                                                     pn_targets=lambda: self.pn_targets(own()))))
        return box

    # ------------------------------------------------------------------ changes and validation
    def _changed(self, rebuild: Optional[Tuple[str, int]] = None, relabel: Optional[Tuple[str, int]] = None) -> None:
        self.modified = True
        self._update_title()
        if rebuild is not None:
            self._rebuild_tree(select=rebuild)
        else:
            self._sync_launch_items()                    # (E1-2: launches added, removed or edited)
        if rebuild is None and relabel is not None:                     # every line: a rename shows in the groups' "around" too
            for kind, parent in (("objects", self.n_obj), ("groups", self.n_grp)):
                for i, o in enumerate(self.sc.get(kind, [])[:parent.childCount()]):
                    parent.child(i).setText(0, self._item_label(kind, o))
        self._validate()

    def _push_mission(self) -> None:
        """The mission file the scenario names (relative to the scenario), its volumes drawn in the ship view; read
        again when it changes on disk."""
        if not hasattr(self.preview, "set_mission"):
            return
        from sim import document
        ref = self.sc.get("mission")
        own = self.path is not None and os.path.exists(self.path) and (not ref or self._is_work_file())
        if not ref and not own:
            self._mission_cache = None
            self.preview.set_mission(None)
            return
        # the work file (user, 11 November 2026): its own mission section; a former scenario: the mission file named
        path = self.path if own else os.path.normpath(os.path.join(self._dir(), ref))
        try:
            mtime = os.path.getmtime(path)
            if self._mission_cache is None or self._mission_cache[:2] != (path, mtime):
                from infra import mission as cm
                m = document.read_section(path, "mission") if own else cm.load_mission(path)
                if not isinstance(m, dict) or not m.get("sectors"):
                    self._mission_cache = None
                    self.preview.set_mission(None)
                    return
                self._mission_cache = (path, mtime, m)
        except (OSError, ValueError) as exc:
            self._mission_cache = None
            self.preview.set_mission(None)
            self.status.setToolTip(f"mission file: {exc}")
            return
        self.preview.set_mission(self._mission_cache[2])

    def _validate(self) -> None:
        err = scn.validate(self.sc)
        self.messages.clear()
        st = self.status                                       # R4: the validation in one line
        st.setText("Scenario valid" if not err else f"{len(err)} problem(s)")     # no symbols in the UI (user)
        st.setStyleSheet(theme.pick(f"color: {'darkgreen' if not err else 'darkred'}; font-weight: bold;",
                                    "valid" if not err else "invalid"))
        st.setToolTip("\n".join(err) if err else "")
        self.validated.emit(not err)
        if not err:
            it = QListWidgetItem("Scenario valid")
            it.setForeground(QColor("darkgreen"))
            self.messages.addItem(it)
            if self.loaded:
                self.scenario_changed.emit(scn.normalise(self.sc))
                self._push_mission()
            return
        for e in err:
            it = QListWidgetItem(e)
            it.setForeground(QColor("darkred"))
            self.messages.addItem(it)
