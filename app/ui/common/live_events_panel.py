#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Live events panel (lot RTT-5a, user 15 December 2026; truth/live_events.py): the ownship's manoeuvres added during the
play, in the Player's right column (B11), and the dialog that adds one (B9).

  LiveEventsPanel   .box (a group box): every manoeuvre of the ownship still to come (RTT-5a3, user 15 December
                    2026: those of the scenario, prepared in the mission editor, and those added live alike, no origin
                    shown; a line gone once executed, a burn kept while under way; the initial attitude never shown):
                    truth/live_events.LINE. "Add..." opens the dialog, "Edit..." opens it on the selected line (N5,
                    M5: Apply takes it away, then adds the new one), "Cancel" takes the selected line away (a burn
                    under way: cut short). "Launch..." (DW-4 L1, user 16 December 2026: in the left column) opens
                    ui/common/launch_dialog.LaunchDialog, its target the body selected in the view when it is one.
                    Signals add_requested(kind, t_asked_s, item), cancel_requested(key).
  AddEventDialog    (not modal, RTT-5a2 N1) a propulsive manoeuvre (impulse or burn, frame pnr / rtn / inertial,
                    default pnr) or an attitude waypoint (every type but target, B4; rate at most
                    repointing.rate_max_dps); the instant asked: now (default) or a later instant. "Place on path"
                    (propulsive): the manoeuvre node on the ownship's planned path of the global view (N1, at the
                    instant shown + DRAFT_LEAD_S when "now", N2), the dialog and the node showing the same values
                    each way; Apply refused for a zero vector (N4). values(): (kind, t_asked_s, item).
  ViewNodeHost      the Player's SimView seen by the dialog: the node shown / hidden, the earliest instant (the
                    engine's judged horizon, N3), the ownship's manoeuvres still to come (the draft's companions).
The engine sets the effective instant (the first sim.step_s boundary at or after the instant asked and its judged
horizon, V7) and says a refusal (ui/common/radar_layer.RadarLayer.event_refused).
"""
from __future__ import annotations

import copy
import math
from typing import Callable, List, Optional

from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                             QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QStackedWidget,
                             QVBoxLayout, QWidget)

from truth import attitude as att
from truth import live_events as le
from ui.theme import tokens as T

AXES = {"pnr": ("prograde", "normal", "radial"), "rtn": ("radial", "transverse", "normal"),
        "inertial": ("X", "Y", "Z")}
KIND_TEXT = {"manoeuvre": "Propulsive", "attitude": "Attitude"}
INSTANT_FIELD_MAX_S = 1e9    # DW-5c: an instant field's upper bound without an end date (a widget's range, as the
                             # Scenario Editor's scenario_tab._duration; not a model value)


def field_max(t_max: float) -> float:
    """The upper bound of an instant field: the scenario's end, or INSTANT_FIELD_MAX_S without one (DW-5c)."""
    return float(t_max) if math.isfinite(t_max) else INSTANT_FIELD_MAX_S
DRAFT_LEAD_S = 60.0          # N2 (user, 15 December 2026, accepted [D]): a draft placed "now" starts this far ahead


class ViewNodeHost:
    """The Player's SimView for the dialog's manoeuvre node (RTT-5a2)."""

    def __init__(self, view):
        self.view = view

    def t(self) -> float:
        return float(self.view.t)

    def t_min(self) -> float:
        """N3: the earliest instant a live manoeuvre can take (the instant shown, the engine's judged horizon)."""
        return max(float(self.view.t), float(getattr(self.view.radar, "horizon", 0.0)))

    def dragging(self) -> bool:
        return self.view.node.dragging()

    def owner(self, skip: Optional[dict] = None) -> dict:
        """The ownship's entry for the node: its manoeuvres not over at the instant shown (a burn under way
        included), skip (the event edited) left out; the draft is appended by the caller."""
        t = self.t()
        sc = self.view.sc or {}
        ms = []
        dropped = skip is None
        for m in (sc.get("ship") or {}).get("manoeuvres", []):
            if m.get("type") not in ("impulse", "burn"):
                continue
            end = float(m["t_s"]) + (float(m.get("duration_s", 0.0)) if m["type"] == "burn" else 0.0)
            if end < t - 1e-9:
                continue
            if (not dropped and skip["kind"] == "manoeuvre" and m["type"] == skip["item"]["type"]
                    and abs(float(m["t_s"]) - skip["t_s"]) < 1e-6):
                dropped = True
                continue
            m = copy.deepcopy(m)
            m.setdefault("frame", "rtn")                # (the scenario's default frame)
            ms.append(m)
        return {"id": "ship", "manoeuvres": ms}

    def show(self, owner: dict, m: dict, on_edit: Callable[[bool], None], on_release: Callable[[], None]) -> None:
        self.view.node.enabled = True
        self.view.edit_manoeuvre("ship", owner, m, on_edit, on_release, t_min=self.t_min)

    def changed(self) -> None:
        self.view.manoeuvre_values_changed()

    def hide(self) -> None:
        if self.view.node.target is not None:
            self.view.edit_manoeuvre(None)

    def set_state(self, state: str) -> None:
        """U3: the node's ring, "draft" or "caution" (refused)."""
        self.view.node.set_state(state)


def describe(ev: dict, t_now: Optional[float] = None) -> str:
    """One line for a LINE (or an event): its instant and what it does (no origin, M2 as amended)."""
    it = ev["item"]
    if ev["kind"] == "launch":                         # DW-4 L7: a launch of RVs
        return f"t = {ev['t_s']:.1f} s  LAUNCH {int(it['n'])} RV -> {it['target']}"
    if ev["kind"] == "manoeuvre":
        if it["type"] == "impulse":
            what = f"impulse {it.get('frame', 'rtn')} [{', '.join(f'{v:g}' for v in it['dv_mps'])}] m/s"
        else:
            what = (f"burn {it.get('frame', 'rtn')} [{', '.join(f'{v:g}' for v in it['accel_mps2'])}] m/s2 "
                    f"for {it['duration_s']:g} s")
    else:
        a = it["attitude"]
        if a["type"] == "fixed":
            what = (f"attitude fixed {a.get('frame', 'orbital')} yaw {a.get('yaw_deg', 0.0):g} pitch "
                    f"{a.get('pitch_deg', 0.0):g} roll {a.get('roll_deg', 0.0):g} deg")
        else:
            what = f"attitude {a['type']} roll {a.get('roll_deg', 0.0):g} deg"
        what += f" at {it['rate_dps']:g} deg/s"
    under = (" (under way)" if t_now is not None and ev["t_s"] <= t_now + 1e-9 < ev.get("end_s", ev["t_s"])
             else "")
    return f"t = {ev['t_s']:.1f} s  {what}{under}"


def editable(line: dict) -> bool:
    """A line the dialog can show (an attitude of a type it offers, B4)."""
    if line["kind"] == "launch":                       # (DW-4 L7: cancelled, not edited)
        return False
    return line["kind"] == "manoeuvre" or line["item"]["attitude"].get("type") in le.ATTITUDE_TYPES


def _spin(lo: float, hi: float, val: float, dec: int = 2, suffix: str = "") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setValue(val)
    if suffix:
        s.setSuffix(" " + suffix)
    return s


class AddEventDialog(QDialog):
    """A manoeuvre or an attitude waypoint of the ownship (B9); not modal (RTT-5a2): the play goes on, the node may be
    placed in the view. applied(kind, t_asked_s, item) at Apply (the dialog stays open on a refusal of its own)."""
    applied = pyqtSignal(str, float, dict)

    def __init__(self, t_now: float, t_max: float, parent=None, host: Optional[ViewNodeHost] = None,
                 edit: Optional[dict] = None):
        super().__init__(parent)
        self.host, self.edit = host, edit
        self._draft: Optional[dict] = None               # the node's manoeuvre while it is shown
        self._sync = False                               # (the boxes set from the node: no echo)
        self.setWindowTitle("Ownship: edit a manoeuvre" if edit else "Ownship: add a manoeuvre")
        self.setModal(False)
        self.setAttribute(Qt.WA_DeleteOnClose)
        from ui.theme import chrome
        chrome.plain_dialog(self)                        # (as the pause menu: no title bar, square; user 15 Dec 2026)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        head = QLabel(self.windowTitle().upper())        # (its title inside, as the pause menu's)
        head.setAlignment(Qt.AlignCenter)
        head.setStyleSheet(f"color: {T.TEXT_2}; background: transparent;")
        lay.addWidget(head)
        top = QFormLayout()
        self.kind = QComboBox()
        for k in le.KINDS:
            self.kind.addItem(KIND_TEXT[k], k)
        top.addRow("Kind", self.kind)
        when = QHBoxLayout()
        self.now = QCheckBox("now")
        self.now.setChecked(True)
        self.t = _spin(0.0, t_max, t_now, 1, "s")
        self.t.setEnabled(False)
        self.now.toggled.connect(lambda on: self.t.setEnabled(not on))
        when.addWidget(self.now)
        when.addWidget(self.t, 1)
        top.addRow("Instant", when)
        lay.addLayout(top)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._propulsive())
        self.pages.addWidget(self._attitude())
        self.kind.currentIndexChanged.connect(self.pages.setCurrentIndex)
        lay.addWidget(self.pages)
        note = QLabel("The instant played is the first truth step after what the radar has already judged.")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.status = QLabel("")                         # (N3 / N4: the node pushed, a zero vector)
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {T.CAUTION}")
        lay.addWidget(self.status)
        bb = QDialogButtonBox()
        self.bt_apply = bb.addButton("Apply", QDialogButtonBox.AcceptRole)
        self.bt_discard = bb.addButton("Discard", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._apply)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        if edit is not None:
            self._load(edit)
        for w in (self.m_type, self.m_frame):
            w.currentTextChanged.connect(self._to_draft)
        for sp in self.m_vec + [self.m_dur, self.t]:
            sp.valueChanged.connect(self._to_draft)
        self.now.toggled.connect(self._to_draft)
        self.finished.connect(lambda _r: self._node_off())

    # ------------------------------------------------------------------ an event edited (N5)
    def _load(self, ev: dict) -> None:
        it = ev["item"]
        self.kind.setCurrentIndex(le.KINDS.index(ev["kind"]))
        self.kind.setEnabled(False)
        self.now.setChecked(False)
        self.t.setValue(float(ev.get("t_req_s", ev["t_s"])))
        if ev["kind"] == "manoeuvre":
            self.m_type.setCurrentText(it["type"])
            self.m_frame.setCurrentText(it.get("frame", "rtn"))
            vec = it["dv_mps"] if it["type"] == "impulse" else it["accel_mps2"]
            for sp, x in zip(self.m_vec, vec):
                sp.setValue(float(x))
            if it["type"] == "burn":
                self.m_dur.setValue(float(it["duration_s"]))
        else:
            a = it["attitude"]
            self.a_type.setCurrentText(a["type"])
            if a["type"] == "fixed":
                self.a_frame.setCurrentText(a.get("frame", "orbital"))
                self.a_yaw.setValue(float(a.get("yaw_deg", 0.0)))
                self.a_pitch.setValue(float(a.get("pitch_deg", 0.0)))
            self.a_roll.setValue(float(a.get("roll_deg", 0.0)))
            self.a_rate.setValue(float(it["rate_dps"]))

    # ------------------------------------------------------------------ the manoeuvre node (N1-N3)
    def _place(self) -> None:
        if self.host is None:
            return
        if self.now.isChecked():                         # N2: a draft "now" starts DRAFT_LEAD_S ahead
            self._sync = True
            self.now.setChecked(False)
            self.t.setValue(min(self.host.t() + DRAFT_LEAD_S, self.t.maximum()))
            self._sync = False
        _k, t_req, item = self.values(self.host.t())
        self._draft = le.draft(item, max(t_req, self.host.t_min()))
        owner = self.host.owner(self.edit)
        owner["manoeuvres"].append(self._draft)
        self.host.show(owner, self._draft, self._from_node, self._released)
        self.bt_place.setEnabled(False)
        self._from_node(True)

    def _released(self) -> None:
        """A click in the view let the node go: the dialog's values kept, the node offered again."""
        self._draft = None
        self.bt_place.setEnabled(self.host is not None)

    def _node_off(self) -> None:
        if self._draft is not None and self.host is not None:
            self._draft = None
            self.host.hide()

    def _from_node(self, _final: bool) -> None:
        """The node changed the draft: the boxes follow (no echo back)."""
        m = self._draft
        if m is None:
            return
        self._sync = True
        try:
            self.t.setValue(float(m["t_s"]))
            vec = m["dv_mps"] if m["type"] == "impulse" else m["accel_mps2"]
            for sp, x in zip(self.m_vec, vec):
                sp.setValue(float(x))
        finally:
            self._sync = False
        pushed = (self.host is not None and not self.host.dragging()
                  and abs(float(m["t_s"]) - self.host.t_min()) < 1e-3)
        self.status.setText("Moved to the earliest instant the radar has not judged yet." if pushed else "")

    def _to_draft(self, *_a) -> None:
        """The boxes changed: the node's draft follows."""
        m = self._draft
        if self._sync or m is None or self.host is None:
            return
        _k, t_req, item = self.values(self.host.t())
        new = le.draft(item, max(t_req, self.host.t_min()))
        m.clear()
        m.update(new)                                    # (in place: the node holds this dict)
        self.host.changed()

    def _apply(self) -> None:
        """N4: no zero vector; the event sent (the engine checks it and sets its instant)."""
        kind, t_req, item = self.values(self.host.t() if self.host is not None else float(self.t.value()))
        if kind == "manoeuvre":
            try:
                le.from_draft(le.draft(item, t_req))
            except ValueError as e:
                self.status.setText(f"Not applied: {e}.")
                if self._draft is not None and self.host is not None:
                    self.host.set_state("caution")       # (U3: the node says it too)
                return
        self.applied.emit(kind, float(t_req), item)
        self.accept()

    def _propulsive(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        self.m_type = QComboBox()
        self.m_type.addItems(le.MANOEUVRE_TYPES)
        f.addRow("Type", self.m_type)
        self.m_frame = QComboBox()
        self.m_frame.addItems(("pnr", "rtn", "inertial"))
        f.addRow("Frame", self.m_frame)
        self.m_vec = [_spin(-1e4, 1e4, 0.0, 3) for _k in range(3)]
        self.m_lab = [QLabel() for _k in range(3)]
        for lab, sp in zip(self.m_lab, self.m_vec):
            f.addRow(lab, sp)
        self.m_dur = _spin(0.1, 1e5, 10.0, 1, "s")
        self.m_dur_lab = QLabel("Duration")
        f.addRow(self.m_dur_lab, self.m_dur)
        self.m_type.currentTextChanged.connect(self._m_labels)
        self.m_frame.currentTextChanged.connect(self._m_labels)
        self._m_labels()
        self.bt_place = QPushButton("Place on path")
        self.bt_place.setToolTip("The manoeuvre node on the ownship's planned path in the global view")
        self.bt_place.setEnabled(self.host is not None)
        self.bt_place.clicked.connect(self._place)
        f.addRow("", self.bt_place)
        return w

    def _m_labels(self, *_a) -> None:
        burn = self.m_type.currentText() == "burn"
        unit = "m/s2" if burn else "m/s"
        for lab, ax in zip(self.m_lab, AXES[self.m_frame.currentText()]):
            lab.setText(f"{ax} ({unit})")
        self.m_dur.setVisible(burn)
        self.m_dur_lab.setVisible(burn)

    def _attitude(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        self.a_type = QComboBox()
        self.a_type.addItems(le.ATTITUDE_TYPES)
        f.addRow("Attitude", self.a_type)
        self.a_frame = QComboBox()
        self.a_frame.addItems(att.FIXED_FRAMES)
        self.a_frame_lab = QLabel("Frame")
        f.addRow(self.a_frame_lab, self.a_frame)
        self.a_yaw = _spin(-180.0, 180.0, 0.0, 1, "deg")
        self.a_pitch = _spin(-90.0, 90.0, 0.0, 1, "deg")
        self.a_yaw_lab, self.a_pitch_lab = QLabel("Yaw"), QLabel("Pitch")
        f.addRow(self.a_yaw_lab, self.a_yaw)
        f.addRow(self.a_pitch_lab, self.a_pitch)
        self.a_roll = _spin(-180.0, 180.0, 0.0, 1, "deg")
        f.addRow("Roll", self.a_roll)
        self.a_rate = _spin(0.1, att.RATE_MAX_DPS, att.RATE_MAX_DPS, 1, "deg/s")
        f.addRow("Slew rate", self.a_rate)
        self.a_type.currentTextChanged.connect(self._a_fields)
        self._a_fields()
        return w

    def _a_fields(self, *_a) -> None:
        fixed = self.a_type.currentText() == "fixed"
        for x in (self.a_frame, self.a_frame_lab, self.a_yaw, self.a_yaw_lab, self.a_pitch, self.a_pitch_lab):
            x.setVisible(fixed)

    def values(self, t_now: float) -> tuple:
        """(kind, t_asked_s, item)."""
        kind = self.kind.currentData()
        t_req = float(t_now) if self.now.isChecked() else float(self.t.value())
        if kind == "manoeuvre":
            typ = self.m_type.currentText()
            vec = [float(s.value()) for s in self.m_vec]
            item = {"type": typ, "frame": self.m_frame.currentText()}
            if typ == "impulse":
                item["dv_mps"] = vec
            else:
                item.update(accel_mps2=vec, duration_s=float(self.m_dur.value()))
        else:
            a = {"type": self.a_type.currentText(), "roll_deg": float(self.a_roll.value())}
            if a["type"] == "fixed":
                a.update(frame=self.a_frame.currentText(), yaw_deg=float(self.a_yaw.value()),
                         pitch_deg=float(self.a_pitch.value()))
            item = {"rate_dps": float(self.a_rate.value()), "attitude": a}
        return kind, t_req, item


class LiveEventsPanel(QObject):
    """The ownship's live events in the Player's right column (B11)."""
    add_requested = pyqtSignal(str, float, dict)
    cancel_requested = pyqtSignal(str)                   # (RTT-5a3: a line's key)

    def __init__(self, t_now, t_max, parent=None, host: Optional[ViewNodeHost] = None, sc=None, selected=None,
                 tracks=None, truth_on=None):
        """t_now(), t_max(): the instant shown and the scenario's end (callables); host: the view's node (RTT-5a2);
        sc(), selected(): the scenario of the run (its live events in) and the view's selection, for the launch
        dialog (DW-4 L1); tracks(): the live radar tracks' numbers (the dialog's radar group, RV-5); truth_on():
        the TRUTH view's key (the dialog's truth group, RV-0.4)."""
        super().__init__(parent)
        self._t_now, self._t_max = t_now, t_max
        self._sc = sc or (lambda: None)
        self._sel = selected or (lambda: None)
        self._tracks = tracks or (lambda: [])
        self._truth_on = truth_on or (lambda: True)
        self.launch_dialog = None                        # (DW-4 L1: one at a time)
        self.host = host
        self.lines: List[dict] = []                      # RTT-5a3: every line of the run (truth/live_events.LINE)
        self._shown: List[str] = []                      # the keys listed (those still to come at the instant shown)
        self._under: List[str] = []                      # ... and those under way (burns)
        self.dialog: Optional[AddEventDialog] = None     # (one at a time)
        self.events: List[dict] = []
        self.box = QGroupBox("OWNSHIP MANOEUVRES")
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(4, 4, 4, 4)
        self.list = QListWidget()
        self.list.setMaximumHeight(110)
        lay.addWidget(self.list)
        row = QHBoxLayout()
        self.bt_add = QPushButton("Add...")
        self.bt_edit = QPushButton("Edit...")
        self.bt_edit.setToolTip("Change the selected manoeuvre: it is taken away, the new one added")
        self.bt_cancel = QPushButton("Cancel")
        self.bt_cancel.setToolTip("Take the selected manoeuvre away (a burn under way: stopped)")
        row.addWidget(self.bt_add)
        row.addWidget(self.bt_edit)
        row.addWidget(self.bt_cancel)
        self.bt_launch = QPushButton("Launch...")
        self.bt_launch.setToolTip("Launch RVs from the ownship at a body of the scenario (the one selected by default)")
        row.addWidget(self.bt_launch)
        row.addStretch(1)
        lay.addLayout(row)
        self.bt_add.clicked.connect(lambda: self.open_dialog())
        self.bt_edit.clicked.connect(self._edit)
        self.bt_cancel.clicked.connect(self._cancel)
        self.bt_launch.clicked.connect(lambda: self.open_launch())
        self.list.currentRowChanged.connect(lambda _r: self.refresh())
        self.set_enabled(False)

    def set_enabled(self, on: bool) -> None:
        """Only with the truth propagated live and the radar ready."""
        self.bt_add.setEnabled(on)
        self.bt_launch.setEnabled(on)
        if not on and self.dialog is not None:
            self.dialog.reject()
        if not on and self.launch_dialog is not None:
            self.launch_dialog.reject()
        self.refresh()

    def set_events(self, events: List[dict]) -> None:
        """RTT-5a: the live events in force (kept for the callers; the list shows the lines)."""
        self.events = list(events)

    def set_lines(self, lines: List[dict]) -> None:
        """RTT-5a3: the lines of the run (truth/live_events.lines)."""
        self.lines = list(lines)
        self._shown = []                                 # (listed again at once)
        self.refresh()

    def _visible(self, t: float) -> List[dict]:
        """The lines still to come at t (a burn: until its end; the others, the initial attitude included, gone at
        their instant)."""
        return [ln for ln in self.lines if (ln["end_s"] if ln["item"].get("type") == "burn" else ln["t_s"]) > t + 1e-9]

    def refresh(self) -> None:
        """The list follows the instant shown (a line gone once executed); Edit / Cancel on the selected line."""
        t = float(self._t_now())
        vis = self._visible(t)
        keys = [ln["key"] for ln in vis]
        under = [ln["key"] for ln in vis if ln["t_s"] <= t + 1e-9]
        if keys != self._shown or under != getattr(self, "_under", []):
            sel = self._selected()
            self.list.blockSignals(True)
            self.list.clear()
            for ln in vis:
                it = QListWidgetItem(describe(ln, t))
                it.setData(Qt.UserRole, ln["key"])
                it.setForeground(QColor(T.TEXT))
                self.list.addItem(it)
                if ln["key"] == sel:
                    self.list.setCurrentItem(it)
            self.list.blockSignals(False)
            self._shown, self._under = keys, under
        ln = self._line(self._selected())
        on = self.bt_add.isEnabled() and ln is not None
        self.bt_cancel.setEnabled(on)
        self.bt_edit.setEnabled(on and editable(ln))

    def select_key(self, key: str) -> None:
        """U6: a mark clicked in the view: its line selected (when listed)."""
        for k in range(self.list.count()):
            if str(self.list.item(k).data(Qt.UserRole)) == key:
                self.list.setCurrentRow(k)
                return

    def _line(self, key: Optional[str]) -> Optional[dict]:
        return next((x for x in self.lines if x["key"] == key), None) if key is not None else None

    def _selected(self) -> Optional[str]:
        it = self.list.currentItem()
        return None if it is None else str(it.data(Qt.UserRole))

    def _cancel(self) -> None:
        sel = self._selected()
        if sel is not None:
            self.cancel_requested.emit(sel)

    def _edit(self) -> None:
        ln = self._line(self._selected())
        if ln is not None:
            self.open_dialog(ln)

    def open_dialog(self, edit: Optional[dict] = None) -> None:
        """The dialog (not modal; one at a time: a second call brings the open one forward)."""
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        t = float(self._t_now())
        dlg = self.dialog = AddEventDialog(t, field_max(self._t_max()), self.box.window(), self.host, edit)

        def applied(kind: str, t_req: float, item: dict) -> None:
            if edit is not None:                         # N5 / M5: the former one taken away, then the new one added
                self.cancel_requested.emit(str(edit["key"]))
            self.add_requested.emit(kind, t_req, item)
        dlg.applied.connect(applied)
        dlg.finished.connect(lambda _r: setattr(self, "dialog", None))
        dlg.show()

    def open_launch(self, target: Optional[str] = None) -> None:
        """DW-4 L1/RV-5: the launch dialog (not modal; one at a time: a second call brings the open one forward, its
        target set when given); target: the body aimed at by default (else the view's selection)."""
        dlg = self.launch_dialog
        if dlg is not None:
            if target is not None and dlg.target.findData(target) >= 0:
                dlg.target.setCurrentIndex(dlg.target.findData(target))
            dlg.raise_()
            dlg.activateWindow()
            return
        from ui.common.launch_dialog import LaunchDialog
        dlg = self.launch_dialog = LaunchDialog(self._sc(), self._t_now, field_max(self._t_max()),
                                                target if target is not None else self._sel(), self.box.window(),
                                                tracks=self._track_names(), truth_on=bool(self._truth_on()))
        dlg.applied.connect(self.add_requested.emit)
        dlg.finished.connect(lambda _r: setattr(self, "launch_dialog", None))
        dlg.show()

    def _track_names(self) -> List[tuple]:
        """(RV-5) The live radar tracks as (shown name, tracker number) for the dialog's radar group."""
        from ui.common.sim_view import track_name
        return [(track_name(n), int(n)) for n in self._tracks()]

    def open_launch_tracks(self, tids: list) -> None:
        """(RV-5, KVL-2) "Launch RV at T0xx" (TAC DISP, RADAR DATA): the launch window, its radar group the live
        tracks, the clicked one preselected; one at a time with the other launch window (the open one brought
        forward). Apply: the same live launch as a truth body's, the target the track's reference."""
        if self.launch_dialog is not None:
            self.launch_dialog.raise_()
            self.launch_dialog.activateWindow()
            return
        from ui.common.launch_dialog import LaunchDialog
        dlg = self.launch_dialog = LaunchDialog(self._sc(), self._t_now, field_max(self._t_max()), None,
                                                self.box.window(), tracks=self._track_names(),
                                                track=int(tids[0]), truth_on=bool(self._truth_on()))
        dlg.applied.connect(self.add_requested.emit)
        dlg.finished.connect(lambda _r: setattr(self, "launch_dialog", None))
        dlg.show()
