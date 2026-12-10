#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO_LAYER -- the Scenario layer of Radar Suite (step G3, user 10 December 2026, values 1-8 [D]), new: the world
edited on the document held in memory (suite/document.py), in the format of sim/scenario.py.
  left     the scenario's tree (Meta, Central body, Ship, Objects, Groups), the form of the element chosen under it,
           the validation's messages (sim/scenario.validate) at the bottom, at every change (value 5)
  right    the suite's 3D view (suite/view3d.py): the preview again 0.5 s after the last valid change (value 6)
  forms    built from field descriptions (FIELDS): numbers, texts, choices, vectors, switches; a "type" choice
           (orbit, manoeuvre, attitude) replaces the dict by its type's defaults; the lists (attitude waypoints,
           manoeuvres, launches) with add / remove / move; an id renamed carries its references (rename_refs)
  edits    objects and groups added, duplicated, deleted ("+" and right-click, value 4); the ship's orbit put back on
           the equatorial orbit of a new central body (sim/scenario.equatorial_orbit)
  primary  "Simulate the flight plan" (value 7): the real computation, sim.run, in a separate process on the
           flight plan's copy (sim/document.flight_plan_path: the same run the radar plays), its progress in the
           status bar; the view shows the run when it ends
Later (value 3): class overrides, RCS file and offset, jammer, sun / earth types, picking in the 3D view, dragging
manoeuvres, undo / redo.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from typing import Callable, List, Optional

from PyQt5.QtCore import QProcess, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMenu, QPushButton, QScrollArea, QSpinBox, QSplitter,
                             QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from sim import attitude as att
from sim import scenario as scn

from .app import APP_DIR

DEBOUNCE_MS = 500                                    # value 6: the preview 0.5 s after the last valid change
NEW_SCENARIO = {                                     # a new scenario (G3, [D]): the Earth, the ship on its
    "meta": {"name": "new scenario", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 600.0},   # equatorial orbit
    "central_body": "earth", "objects": [], "groups": []}


def new_scenario() -> dict:
    sc = copy.deepcopy(NEW_SCENARIO)
    sc["ship"] = {"orbit": scn.equatorial_orbit("earth")}
    return scn.normalise(sc)


def _classes() -> List[str]:
    from core.rf import radar_model as rm
    return list(rm.TARGETS)


# ---------------------------------------------------------------------------------------------------- types
def orbit_default(kind: str, sc: dict) -> dict:
    body = scn.bodies()[sc.get("central_body", "earth")]
    a = scn.equatorial_orbit(sc.get("central_body", "earth"))["a_km"]
    if kind == "elements":
        return {"type": "elements", "a_km": a, "e": 0.0, "i_deg": 0.0, "raan_deg": 0.0, "argp_deg": 0.0, "nu_deg": 0.0}
    if kind == "state":
        return {"type": "state", "r_km": [a, 0.0, 0.0], "v_kms": [0.0, math.sqrt(body["mu_km3_s2"] / a), 0.0]}
    return {"type": "relative", "range_km": 100.0, "phi_deg": 0.0, "eps_deg": 0.0, "frame": "ship",
            "v_close_mps": 0.0, "v_transverse_mps": [0.0, 0.0]}


def manoeuvre_default(kind: str, sc: dict) -> dict:
    if kind == "impulse":
        return {"type": "impulse", "t_s": 0.0, "dv_mps": [0.0, 0.0, 0.0], "frame": "rtn"}
    if kind == "burn":
        return {"type": "burn", "t_s": 0.0, "duration_s": 10.0, "accel_mps2": [0.0, 0.0, 0.0], "frame": "rtn"}
    if kind == "pn":
        from core.infra.params import P
        return {"type": "pn", "n": float(P.get("sim.pn_n")), "start_range_km": 100.0, "target": "ship"}
    return {"type": "singer"}


def attitude_default(kind: str, sc: dict) -> dict:
    if kind == "fixed":
        return {"type": "fixed", "frame": "orbital", "yaw_deg": 0.0, "pitch_deg": 0.0, "roll_deg": 0.0}
    if kind == "target":
        return {"type": "target", "id": "ship", "roll_deg": 0.0}
    return {"type": kind, "roll_deg": 0.0}


# a field: (key, label, kind, options); kinds: float, int, str, bool, choice, target, vec3, vec2, pn_start
ORBIT_FIELDS = {
    "elements": [("a_km", "a (km)", "float", {"min": 1.0, "max": 1e9, "dec": 3}), ("e", "e", "float", {"max": 0.999999, "dec": 6}),
                 ("i_deg", "i (deg)", "float", {"min": 0.0, "max": 180.0}), ("raan_deg", "RAAN (deg)", "float", {"min": -360.0}),
                 ("argp_deg", "arg. perigee (deg)", "float", {"min": -360.0}), ("nu_deg", "true anomaly (deg)", "float", {"min": -360.0})],
    "state": [("r_km", "r (km)", "vec3", {"dec": 3}), ("v_kms", "v (km/s)", "vec3", {"dec": 6})],
    "relative": [("range_km", "range (km)", "float", {"min": 0.001, "dec": 3}), ("phi_deg", "phi (deg)", "float", {"min": -360.0}),
                 ("eps_deg", "eps (deg)", "float", {"min": -90.0, "max": 90.0}),
                 ("frame", "frame", "choice", {"items": ("ship", "inertial")}),
                 ("v_close_mps", "closing speed (m/s)", "float", {"min": -1e5}),
                 ("v_transverse_mps", "transverse speed (m/s)", "vec2", {})],
}
MAN_FIELDS = {
    "impulse": [("t_s", "t (s)", "float", {}), ("dv_mps", "dv (m/s)", "vec3", {}), ("frame", "frame", "choice", {"items": scn._FRAMES})],
    "burn": [("t_s", "t (s)", "float", {}), ("duration_s", "duration (s)", "float", {"min": 0.001}),
             ("accel_mps2", "accel. (m/s2)", "vec3", {}), ("frame", "frame", "choice", {"items": scn._FRAMES})],
    "pn": [("n", "navigation constant", "float", {"min": 0.1, "dec": 2}), ("target", "target", "target", {}),
           ("start", "start", "pn_start", {})],
    "singer": [],
}
ATT_FIELDS = {
    "fixed": [("frame", "frame", "choice", {"items": att.FIXED_FRAMES}), ("yaw_deg", "yaw (deg)", "float", {"min": -360.0}),
              ("pitch_deg", "pitch (deg)", "float", {"min": -90.0, "max": 90.0}), ("roll_deg", "roll (deg)", "float", {"min": -360.0})],
    "target": [("id", "target", "target", {}), ("roll_deg", "roll (deg)", "float", {"min": -360.0})],
}
LAUNCH_FIELDS = [("t_s", "t (s)", "float", {}), ("n", "KKVs", "int", {"min": 1, "max": 999}),
                 ("target", "target", "target", {})]


# ---------------------------------------------------------------------------------------------------- form
class Form(QWidget):
    """A form bound to a dict: each field writes its value at once, then on_change(); targets(): the ids offered."""

    def __init__(self, data: dict, fields, on_change: Callable[[], None], targets: Callable[[], List[str]]):
        super().__init__()
        self.data, self.on_change, self.targets = data, on_change, targets
        self.lay = QFormLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        for key, label, kind, opt in fields:
            self.lay.addRow(label, self._make(key, kind, opt))

    def _set(self, key: str, value) -> None:
        self.data[key] = value
        self.on_change()

    def _spin(self, value: float, opt: dict, on) -> QDoubleSpinBox:
        w = QDoubleSpinBox()
        w.setDecimals(int(opt.get("dec", 3)))
        w.setRange(float(opt.get("min", -1e9)), float(opt.get("max", 1e9)))
        w.setValue(float(value))
        w.setKeyboardTracking(False)
        w.valueChanged.connect(on)
        return w

    def _make(self, key: str, kind: str, opt: dict) -> QWidget:
        d = self.data
        if kind == "float":
            return self._spin(d.get(key, 0.0), opt, lambda v, k=key: self._set(k, float(v)))
        if kind == "int":
            w = QSpinBox()
            w.setRange(int(opt.get("min", -2 ** 31)), int(opt.get("max", 2 ** 31 - 1)))
            w.setValue(int(d.get(key, 0)))
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v, k=key: self._set(k, int(v)))
            return w
        if kind == "str":
            w = QLineEdit(str(d.get(key, "")))
            w.editingFinished.connect(lambda k=key, e=w: self._set(k, e.text()) if e.text() != d.get(k) else None)
            return w
        if kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(d.get(key, False)))
            w.toggled.connect(lambda v, k=key: self._set(k, bool(v)))
            return w
        if kind in ("choice", "target"):
            w = QComboBox()
            items = list(opt["items"]() if callable(opt.get("items")) else opt.get("items", ())) \
                if kind == "choice" else self.targets()
            cur = d.get(key, items[0] if items else "")
            if cur not in items:
                items.append(cur)
            w.addItems([str(x) for x in items])
            w.setCurrentText(str(cur))
            if kind == "target":
                w.setEditable(True)               # (a group member "<group>#<k>" or a launched KKV typed by hand)
                w.lineEdit().editingFinished.connect(lambda k=key, c=w: self._set(k, c.currentText())
                                                     if c.currentText() != d.get(k) else None)
                w.activated.connect(lambda _i, k=key, c=w: self._set(k, c.currentText()))
            else:
                w.currentTextChanged.connect(lambda v, k=key: self._set(k, v))
            return w
        if kind in ("vec3", "vec2"):
            n = 3 if kind == "vec3" else 2
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(2)
            vals = list(d.get(key) or [0.0] * n)
            spins = []

            def changed(_v=None, k=key):
                self._set(k, [float(s.value()) for s in spins])
            for i in range(n):
                s = self._spin(vals[i], {"dec": opt.get("dec", 3)}, changed)
                spins.append(s)
                h.addWidget(s)
            return box
        if kind == "pn_start":                        # "start_range_km" or "t_s" (one of them)
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            mode = QComboBox()
            mode.addItems(["at range (km)", "at time (s)"])
            by_time = "t_s" in d
            mode.setCurrentIndex(1 if by_time else 0)
            val = self._spin(d.get("t_s" if by_time else "start_range_km", 100.0), {"min": 0.0},
                             lambda v: self._pn_start(mode.currentIndex(), v))
            mode.currentIndexChanged.connect(lambda i: self._pn_start(i, val.value()))
            h.addWidget(mode)
            h.addWidget(val, 1)
            return box
        raise ValueError(kind)

    def _pn_start(self, by_time: int, v: float) -> None:
        self.data.pop("t_s" if not by_time else "start_range_km", None)
        self.data["t_s" if by_time else "start_range_km"] = float(v)
        self.on_change()


class TypedForm(QWidget):
    """A dict whose fields depend on its "type" (orbit, manoeuvre, attitude): the type's choice, then its form; a
    new type replaces the dict's content by that type's defaults."""

    def __init__(self, data: dict, types, fields: dict, default: Callable[[str], dict],
                 on_change: Callable[[], None], targets):
        super().__init__()
        self.data, self.fields, self.default, self.on_change, self.targets = data, fields, default, on_change, targets
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        top = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItems(list(types))
        self.kind.setCurrentText(str(data.get("type", types[0])))
        self.kind.currentTextChanged.connect(self._retype)
        top.addRow("type", self.kind)
        self.lay.addLayout(top)
        self.form = None
        self._build()

    def _build(self) -> None:
        if self.form is not None:
            self.form.setParent(None)
        t = self.data.get("type")
        self.form = Form(self.data, self.fields.get(t, []), self.on_change, self.targets)
        self.lay.addWidget(self.form)

    def _retype(self, t: str) -> None:
        self.data.clear()
        self.data.update(self.default(t))
        self._build()
        self.on_change()


class ListEditor(QWidget):
    """A list of dicts (attitude waypoints, manoeuvres, launches): its rows, add / remove / up / down, the form of the
    row chosen (make_form(item) -> widget)."""

    def __init__(self, title: str, items: list, label: Callable[[dict], str], new_items, make_form,
                 on_change: Callable[[], None]):
        super().__init__()
        self.items, self.label, self.make_form, self.on_change = items, label, make_form, on_change
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)
        head = QHBoxLayout()
        t = QLabel(f"<b>{title}</b>")
        head.addWidget(t)
        head.addStretch(1)
        add = QToolButton()
        add.setText("+")
        add.setToolTip(f"Add to {title.lower()}")
        if isinstance(new_items, dict):              # several kinds: a menu
            m = QMenu(add)
            for name, make in new_items.items():
                m.addAction(name, lambda mk=make: self._add(mk()))
            add.setMenu(m)
            add.setPopupMode(QToolButton.InstantPopup)
        else:
            add.clicked.connect(lambda: self._add(new_items()))
        head.addWidget(add)
        for text, tip, slot in (("−", "Remove", self._remove), ("↑", "Up", lambda: self._move(-1)),
                                ("↓", "Down", lambda: self._move(1))):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            head.addWidget(b)
        lay.addLayout(head)
        self.rows = QListWidget()
        self.rows.setMaximumHeight(110)
        self.rows.currentRowChanged.connect(self._show)
        lay.addWidget(self.rows)
        self.holder = QVBoxLayout()
        lay.addLayout(self.holder)
        self._form = None
        self._fill()

    def _fill(self, select: int = -1) -> None:
        self.rows.blockSignals(True)
        self.rows.clear()
        for it in self.items:
            self.rows.addItem(self.label(it))
        self.rows.blockSignals(False)
        if self.items:
            self.rows.setCurrentRow(max(0, min(select if select >= 0 else 0, len(self.items) - 1)))
        self._show(self.rows.currentRow())

    def _show(self, i: int) -> None:
        if self._form is not None:
            self._form.setParent(None)
            self._form = None
        if 0 <= i < len(self.items):
            self._form = self.make_form(self.items[i], i, lambda: self._edited(i))
            self.holder.addWidget(self._form)

    def _edited(self, i: int) -> None:
        if 0 <= i < self.rows.count():
            self.rows.item(i).setText(self.label(self.items[i]))
        self.on_change()

    def _add(self, item: dict) -> None:
        self.items.append(item)
        self._fill(len(self.items) - 1)
        self.on_change()

    def _remove(self) -> None:
        i = self.rows.currentRow()
        if 0 <= i < len(self.items):
            del self.items[i]
            self._fill(i)
            self.on_change()

    def _move(self, d: int) -> None:
        i = self.rows.currentRow()
        j = i + d
        if 0 <= i < len(self.items) and 0 <= j < len(self.items):
            self.items[i], self.items[j] = self.items[j], self.items[i]
            self._fill(j)
            self.on_change()


# ---------------------------------------------------------------------------------------------------- layer
def _man_label(m: dict) -> str:
    t = m.get("type")
    if t == "pn":
        start = f"t = {m['t_s']:g} s" if "t_s" in m else f"at {m.get('start_range_km', 0):g} km"
        return f"pn -> {m.get('target', 'ship')}, {start}"
    if t == "singer":
        return "singer (random)"
    return f"{t} at t = {float(m.get('t_s', 0)):g} s ({m.get('frame', 'rtn')})"


def _wp_label(w: dict) -> str:
    a = w.get("attitude") or {}
    k = a.get("type", "?") + (f" {a.get('id')}" if a.get("type") == "target" else "")
    return f"t = {float(w.get('t_s', 0)):g} s: {k}" + (f", {w['rate_dps']:g} deg/s" if "rate_dps" in w else "")


def _launch_label(la: dict) -> str:
    return f"t = {float(la.get('t_s', 0)):g} s: {la.get('n', 1)} KKV -> {la.get('target', 'ship')}"


class ScenarioLayer(QWidget):
    """The Scenario layer: edits the document's scenario (wd: suite/document.WorkDocument)."""
    status = pyqtSignal(str)

    def __init__(self, wd, parent=None):
        super().__init__(parent)
        self.wd = wd
        self.sc: Optional[dict] = None
        self._prev: Optional[dict] = None              # (the id and class of the object shown: renames, class changes)
        self._proc: Optional[QProcess] = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(6, 6, 6, 6)
        head = QHBoxLayout()
        head.addWidget(QLabel("<b>Scenario</b>"))
        head.addStretch(1)
        self.b_add = QToolButton()
        self.b_add.setText("+")
        self.b_add.setToolTip("Add an object or a group")
        m = QMenu(self.b_add)
        m.addAction("Object", self.add_object)
        m.addAction("Group", self.add_group)
        self.b_add.setMenu(m)
        self.b_add.setPopupMode(QToolButton.InstantPopup)
        head.addWidget(self.b_add)
        ll.addLayout(head)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.tree.currentItemChanged.connect(lambda cur, _p: self._show(cur))
        self.tree.setMaximumHeight(220)
        ll.addWidget(self.tree)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        ll.addWidget(self.scroll, 1)
        self.messages = QListWidget()
        self.messages.setMaximumHeight(110)
        ll.addWidget(self.messages)
        self.create_box = QWidget()                    # (a document without scenario)
        cb = QVBoxLayout(self.create_box)
        cb.addStretch(1)
        cb.addWidget(QLabel("This work file has no scenario (a mission alone)."), 0, Qt.AlignCenter)
        b = QPushButton("Create a scenario")
        b.clicked.connect(self.create)
        cb.addWidget(b, 0, Qt.AlignCenter)
        cb.addStretch(1)
        ll.addWidget(self.create_box)
        split.addWidget(left)
        from .view3d import View3D
        self.view = View3D()
        self.view.status.connect(self.status)
        split.addWidget(self.view)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([430, 1000])
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._push_view)
        self.reload()

    # ------------------------------------------------------------------------------------------------ document
    def reload(self) -> None:
        """The document's scenario (opened, new, saved under another name): a working copy, the tree, the view."""
        sc = self.wd.doc.scenario
        if sc is not None and self.sc is not None and self.tree.topLevelItemCount() and \
                json.dumps(sc, sort_keys=True, default=str) == json.dumps(self.sc, sort_keys=True, default=str):
            return                                      # (saved: the same scenario, nothing to reload)
        self.sc = copy.deepcopy(sc) if sc is not None else None
        on = self.sc is not None
        for w in (self.tree, self.scroll, self.messages, self.b_add):
            w.setVisible(on)
        self.create_box.setVisible(not on)
        self._rebuild_tree()
        self._validate()
        self.view.set_scenario(scn.normalise(self.sc) if on and not scn.validate(self.sc) else None)

    def create(self) -> None:
        self.wd.set_section("scenario", new_scenario())
        self.reload()

    def _changed(self) -> None:
        """A field changed: the document, the validation, the tree's labels, the view after DEBOUNCE_MS."""
        self.wd.set_section("scenario", copy.deepcopy(self.sc))
        self._validate()
        self._relabel()
        self._debounce.start(DEBOUNCE_MS)

    def _push_view(self) -> None:
        if self.sc is not None and not scn.validate(self.sc):
            self.view.set_scenario(scn.normalise(self.sc))

    def _validate(self) -> None:
        self.messages.clear()
        if self.sc is None:
            return
        err = scn.validate(self.sc)
        if not err:
            it = QListWidgetItem("✓ Scenario valid")
            it.setForeground(QColor("#1e8449"))
            self.messages.addItem(it)
        for e in err:
            it = QListWidgetItem(f"✗ {e}")
            it.setForeground(QColor("#c0392b"))
            it.setToolTip(e)
            self.messages.addItem(it)

    def targets(self) -> List[str]:
        """The ids a guidance, an attitude or a launch may aim at: the ship, the objects, the group members' prefix
        "<group>#0" and the launched KKVs."""
        sc = self.sc or {}
        out = ["ship"] + [o["id"] for o in sc.get("objects", [])] + [f"{g['id']}#0" for g in sc.get("groups", [])]
        try:
            out += [k[0] for k in scn.launched_kkvs(sc)]
        except Exception:  # noqa: BLE001 -- an invalid launch: no KKV offered
            pass
        return list(dict.fromkeys(out))

    # ------------------------------------------------------------------------------------------------ tree
    def _rebuild_tree(self, select=("meta", -1)) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        if self.sc is None:
            self.tree.blockSignals(False)
            self._show(None)
            return
        sel = None
        for key, label in (("meta", "Meta"), ("body", "Central body"), ("ship", "Ship")):
            it = QTreeWidgetItem([label])
            it.setData(0, Qt.UserRole, (key, -1))
            self.tree.addTopLevelItem(it)
            if select == (key, -1):
                sel = it
        for key, label in (("objects", "Objects"), ("groups", "Groups")):
            top = QTreeWidgetItem([label])
            top.setData(0, Qt.UserRole, (key, -1))
            self.tree.addTopLevelItem(top)
            for i, o in enumerate(self.sc.get(key, [])):
                it = QTreeWidgetItem([self._item_label(key, o)])
                it.setData(0, Qt.UserRole, (key, i))
                top.addChild(it)
                if select == (key, i):
                    sel = it
            top.setExpanded(True)
        self.tree.blockSignals(False)
        self.tree.setCurrentItem(sel or self.tree.topLevelItem(0))

    def _item_label(self, key: str, o: dict) -> str:
        if key == "groups":
            return f"{o.get('id')}  ({o.get('n', 1)} x {o.get('class')}, {o.get('identity', 'pending')})"
        return f"{o.get('id')}  ({o.get('class')}, {o.get('identity', 'pending')})"

    def _relabel(self) -> None:
        for t in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(t)
            key = top.data(0, Qt.UserRole)[0]
            if key == "ship":
                top.setText(0, f"Ship  ({scn.ship_name(self.sc)})")
            for c in range(top.childCount()):
                it = top.child(c)
                k, i = it.data(0, Qt.UserRole)
                if i < len(self.sc.get(k, [])):
                    it.setText(0, self._item_label(k, self.sc[k][i]))

    def _tree_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        if it is None:
            return
        key, i = it.data(0, Qt.UserRole)
        menu = QMenu(self)
        if key in ("objects", "groups") and i < 0:
            menu.addAction("Add an object" if key == "objects" else "Add a group",
                           self.add_object if key == "objects" else self.add_group)
        elif key in ("objects", "groups"):
            menu.addAction("Duplicate", lambda: self.duplicate(key, i))
            menu.addAction("Delete", lambda: self.delete(key, i))
        else:
            return
        menu.exec_(self.tree.viewport().mapToGlobal(pos))

    def _unique(self, base: str) -> str:
        ids = set(scn.object_ids(self.sc))
        k = 1
        while f"{base}-{k}" in ids:
            k += 1
        return f"{base}-{k}"

    def add_object(self) -> None:
        cls = "SHIP" if "SHIP" in _classes() else _classes()[0]
        o = {"id": self._unique("OBJ"), "class": cls, "identity": scn.DEFAULT_IDENTITY, "t_appear_s": 0.0,
             "state": orbit_default("relative", self.sc), "manoeuvres": []}
        self.sc.setdefault("objects", []).append(o)
        self._changed()
        self._rebuild_tree(("objects", len(self.sc["objects"]) - 1))

    def add_group(self) -> None:
        g = {"id": self._unique("GRP"), "class": "DECOY" if "DECOY" in _classes() else _classes()[0],
             "identity": scn.DEFAULT_IDENTITY, "n": 5, "around": "ship", "pos_sigma_m": 100.0, "vel_sigma_mps": 1.0,
             "t_appear_s": 0.0, "manoeuvres": []}
        self.sc.setdefault("groups", []).append(g)
        self._changed()
        self._rebuild_tree(("groups", len(self.sc["groups"]) - 1))

    def duplicate(self, key: str, i: int) -> None:
        o = copy.deepcopy(self.sc[key][i])
        o["id"] = self._unique(str(o["id"]).split("-")[0] or "OBJ")
        self.sc[key].insert(i + 1, o)
        self._changed()
        self._rebuild_tree((key, i + 1))

    def delete(self, key: str, i: int) -> None:
        del self.sc[key][i]
        self._changed()
        self._rebuild_tree((key, -1))

    # ------------------------------------------------------------------------------------------------ forms
    def _show(self, it) -> None:
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        if it is None or self.sc is None:
            return
        key, i = it.data(0, Qt.UserRole)
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(2, 2, 2, 2)
        ch = self._changed
        if key == "meta":
            v.addWidget(Form(self.sc["meta"], [
                ("name", "name", "str", {}), ("epoch_utc", "epoch (UTC, ISO 8601)", "str", {}),
                ("duration_s", "duration (s)", "float", {"min": 0.001, "dec": 1}),
                ("step_s", "record step (s)", "float", {"min": 0.001, "dec": 3}),
                ("seed", "seed", "int", {"min": 0}), ("nav_errors", "navigation errors", "bool", {})], ch, self.targets))
        elif key == "body":
            w = QComboBox()
            w.addItems(sorted(scn.bodies()))
            w.setCurrentText(self.sc.get("central_body", "earth"))
            w.currentTextChanged.connect(self._set_body)
            f = QFormLayout()
            f.addRow("central body", w)
            v.addLayout(f)
            v.addWidget(QLabel("A new central body puts the ship back on its equatorial orbit."))
        elif key == "ship":
            ship = self.sc["ship"]
            v.addWidget(Form(ship, [("name", "name", "str", {})], ch, self.targets))
            v.addWidget(QLabel("<b>Orbit</b>"))
            v.addWidget(TypedForm(ship["orbit"], ("elements", "state"), ORBIT_FIELDS,
                                  lambda t: orbit_default(t, self.sc), ch, self.targets))
            self._lists(v, ship, flying=True, launcher=True)
        elif key in ("objects", "groups") and i >= 0:
            o = self.sc[key][i]
            self._prev = {"id": o.get("id"), "class": o.get("class")}
            fields = [("id", "id", "str", {}), ("class", "class", "choice", {"items": _classes}),
                      ("identity", "identity", "choice", {"items": scn.IDENTITIES}),
                      ("t_appear_s", "appears at (s)", "float", {"min": 0.0})]
            if key == "groups":
                fields += [("n", "members", "int", {"min": 1, "max": 9999}),
                           ("around", "around", "target", {}),
                           ("pos_sigma_m", "position spread (m)", "float", {"min": 0.0}),
                           ("vel_sigma_mps", "velocity spread (m/s)", "float", {"min": 0.0})]
            v.addWidget(Form(o, fields, lambda o=o, key=key: self._object_changed(key, o), self.targets))
            if key == "objects":
                v.addWidget(QLabel("<b>State</b>"))
                v.addWidget(TypedForm(o["state"], ("elements", "state", "relative"), ORBIT_FIELDS,
                                      lambda t: orbit_default(t, self.sc), ch, self.targets))
            self._lists(v, o, flying=o.get("class") in att.FLYING_CLASSES,
                        launcher=key == "objects" and o.get("class") in scn.LAUNCH_CLASSES)
        else:
            v.addWidget(QLabel("Add with \"+\" or a right-click; right-click an element to duplicate or delete it."))
        v.addStretch(1)
        self.scroll.setWidget(page)

    def _lists(self, v: QVBoxLayout, o: dict, flying: bool, launcher: bool) -> None:
        ch = self._changed
        own = o is self.sc["ship"]
        aim = next((t for t in self.targets() if t != "ship"), "ship") if own else "ship"   # (never itself)

        def aimed(d: dict) -> dict:
            if "target" in d:
                d["target"] = aim
            if d.get("type") == "target":
                d["id"] = aim
            return d
        if flying:
            wps = o.setdefault("attitude", copy.deepcopy(att.DEFAULT_SHIP))

            def wp_form(w, i, on):
                box = QWidget()
                bl = QVBoxLayout(box)
                bl.setContentsMargins(0, 0, 0, 0)
                fl = [("t_s", "t (s)", "float", {"min": 0.0})] + ([("rate_dps", "slew rate (deg/s)", "float",
                                                                     {"min": 0.001})] if i > 0 else [])
                bl.addWidget(Form(w, fl, on, self.targets))
                bl.addWidget(TypedForm(w["attitude"], att.TYPES, ATT_FIELDS,
                                       lambda t: aimed(attitude_default(t, self.sc)), on, self.targets))
                return box

            def new_wp():
                last = wps[-1] if wps else {"t_s": 0.0}
                return {"t_s": float(last.get("t_s", 0.0)) + 10.0, "rate_dps": 1.0,
                        "attitude": attitude_default("prograde", self.sc)}
            v.addWidget(ListEditor("Attitude", wps, _wp_label, new_wp, wp_form, ch))
        mans = o.setdefault("manoeuvres", [])
        v.addWidget(ListEditor("Manoeuvres", mans, _man_label,
                               {t: (lambda t=t: aimed(manoeuvre_default(t, self.sc))) for t in scn._MAN_TYPES},
                               lambda m, i, on: TypedForm(m, scn._MAN_TYPES, MAN_FIELDS,
                                                          lambda t: aimed(manoeuvre_default(t, self.sc)), on,
                                                          self.targets),
                               ch))
        if launcher:
            las = o.setdefault("launches", [])
            fl = LAUNCH_FIELDS + ([("block", "block", "choice", {"items": scn.BLOCKS})] if o is self.sc["ship"] else [])
            v.addWidget(ListEditor("KKV launches", las, _launch_label,
                                   lambda: {"t_s": 0.0, "n": 1, "target": aim, **({"block": "auto"} if own else {})},
                                   lambda la, i, on: Form(la, fl, on, self.targets), ch))

    def _object_changed(self, key: str, o: dict) -> None:
        """An object's or a group's own field: an id renamed carries its references (rename_refs); a class change
        drops what the new class cannot have (attitude, launches) and rebuilds the form."""
        prev = self._prev or {}
        if prev.get("id") is not None and prev["id"] != o.get("id"):
            scn.rename_refs(self.sc, prev["id"], o["id"], group=key == "groups")
        rebuild = prev.get("class") is not None and prev["class"] != o.get("class")
        if rebuild and o.get("class") not in scn.LAUNCH_CLASSES:
            o.pop("launches", None)
        if rebuild and o.get("class") not in att.FLYING_CLASSES:
            o.pop("attitude", None)
        self._prev = {"id": o.get("id"), "class": o.get("class")}
        self._changed()
        if rebuild:
            cur = self.tree.currentItem()
            self._rebuild_tree(cur.data(0, Qt.UserRole) if cur is not None else ("meta", -1))

    def _set_body(self, body: str) -> None:
        self.sc["central_body"] = body
        self.sc["ship"]["orbit"] = scn.equatorial_orbit(body)
        self._changed()
        self.status.emit(f"Central body {body}: the ship put on its equatorial orbit")

    # ------------------------------------------------------------------------------------------------ simulate
    def simulate(self) -> None:
        """Value 7: the real computation of the flight plan (sim.run on its copy, the run the radar plays)."""
        if self.sc is None or scn.validate(self.sc):
            self.status.emit("The scenario has problems: correct them before simulating it")
            return
        if self._proc is not None:
            self.status.emit("The flight plan is already being simulated")
            return
        from sim import document as sd
        path = sd.flight_plan_path(scn.normalise(self.sc))
        proc = QProcess(self)
        proc.setProgram(sys.executable)
        proc.setArguments(["-u", "-m", "sim.run", path])
        proc.setWorkingDirectory(APP_DIR)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self._sim_output)
        proc.finished.connect(self._sim_finished)
        self._proc, self._log = proc, ""
        self.status.emit("Simulating the flight plan: starting...")
        proc.start()

    def _sim_output(self) -> None:
        text = bytes(self._proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._log = (self._log + text)[-2000:]
        parts = [x.strip() for x in text.replace("\n", "\r").split("\r") if x.strip()]
        if parts and parts[-1].endswith("%"):
            self.status.emit(f"Simulating the flight plan: {parts[-1]}")

    def _sim_finished(self, code: int, _status) -> None:
        self._proc = None
        if code != 0:
            self.status.emit("The flight plan's simulation failed: " + self._log.strip().splitlines()[-1][:200]
                             if self._log.strip() else "The flight plan's simulation failed")
            return
        self.status.emit("Flight plan simulated: the view shows its run")
        self.view.set_scenario(scn.normalise(self.sc))

    def busy(self) -> bool:
        return self._proc is not None

    def close_layer(self) -> None:
        if self._proc is not None:
            self._proc.kill()
        self.view.close_view()
