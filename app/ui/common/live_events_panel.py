#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Live events panel (lot RTT-5a, user 15 December 2026; truth/live_events.py): the ownship's manoeuvres added during the
play, in the Player's right column (B11), and the dialog that adds one (B9).

  LiveEventsPanel   .box (a group box): the live events in force, each with its effective instant (played or still to
                    come at the instant shown); "Add..." opens the dialog, "Cancel" removes the selected event when it
                    is still to come. Signals add_requested(kind, t_asked_s, item), cancel_requested(id).
  AddEventDialog    a propulsive manoeuvre (impulse or burn, frame pnr / rtn / inertial, default pnr) or an attitude
                    waypoint (every type but target, B4; rate at most repointing.rate_max_dps); the instant asked:
                    now (default) or a later instant. values(): (kind, t_asked_s, item).
The engine sets the effective instant (the first sim.step_s boundary at or after the instant asked and its judged
horizon, V7) and says a refusal (ui/common/radar_layer.RadarLayer.event_refused).
"""
from __future__ import annotations

from typing import List, Optional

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


def describe(ev: dict) -> str:
    """One line for an event (its number, effective instant, what it does)."""
    it = ev["item"]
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
    late = "" if abs(ev["t_s"] - ev["t_req_s"]) < 1e-6 else f" (asked {ev['t_req_s']:.1f} s)"
    return f"#{ev['id']}  t = {ev['t_s']:.1f} s{late}  {what}"


def _spin(lo: float, hi: float, val: float, dec: int = 2, suffix: str = "") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setValue(val)
    if suffix:
        s.setSuffix(" " + suffix)
    return s


class AddEventDialog(QDialog):
    """A manoeuvre or an attitude waypoint of the ownship (B9)."""

    def __init__(self, t_now: float, t_max: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ownship: add a manoeuvre")
        lay = QVBoxLayout(self)
        top = QFormLayout()
        self.kind = QComboBox()
        for k in le.KINDS:
            self.kind.addItem(KIND_TEXT[k], k)
        top.addRow("Kind", self.kind)
        when = QHBoxLayout()
        self.now = QCheckBox("now")
        self.now.setChecked(True)
        self.t = _spin(t_now, t_max, t_now, 1, "s")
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
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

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
    cancel_requested = pyqtSignal(int)

    def __init__(self, t_now, t_max, parent=None):
        """t_now(), t_max(): the instant shown and the scenario's end (callables)."""
        super().__init__(parent)
        self._t_now, self._t_max = t_now, t_max
        self.events: List[dict] = []
        self.box = QGroupBox("OWNSHIP MANOEUVRES")
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(4, 4, 4, 4)
        self.list = QListWidget()
        self.list.setMaximumHeight(110)
        lay.addWidget(self.list)
        row = QHBoxLayout()
        self.bt_add = QPushButton("Add...")
        self.bt_cancel = QPushButton("Cancel")
        self.bt_cancel.setToolTip("Remove the selected manoeuvre (one still to come)")
        row.addWidget(self.bt_add)
        row.addWidget(self.bt_cancel)
        row.addStretch(1)
        lay.addLayout(row)
        self.bt_add.clicked.connect(self.open_dialog)
        self.bt_cancel.clicked.connect(self._cancel)
        self.list.currentRowChanged.connect(lambda _r: self.refresh())
        self.set_enabled(False)

    def set_enabled(self, on: bool) -> None:
        """Only with the truth propagated live and the radar ready."""
        self.bt_add.setEnabled(on)
        self.refresh()

    def set_events(self, events: List[dict]) -> None:
        sel = self._selected()
        self.events = sorted(events, key=lambda e: (e["t_s"], e["id"]))
        self.list.clear()
        for ev in self.events:
            it = QListWidgetItem(describe(ev))
            it.setData(Qt.UserRole, ev["id"])
            self.list.addItem(it)
            if sel is not None and ev["id"] == sel:
                self.list.setCurrentItem(it)
        self.refresh()

    def refresh(self) -> None:
        """Played events greyed; Cancel only on one still to come."""
        t = float(self._t_now())
        for k, ev in enumerate(self.events):
            it = self.list.item(k)
            if it is not None:
                played = ev["t_s"] <= t + 1e-9
                it.setForeground(QColor(T.TEXT_3 if played else T.TEXT))
        sel = self._selected()
        ev = next((e for e in self.events if e["id"] == sel), None)
        self.bt_cancel.setEnabled(self.bt_add.isEnabled() and ev is not None and ev["t_s"] > t + 1e-9)

    def _selected(self) -> Optional[int]:
        it = self.list.currentItem()
        return None if it is None else int(it.data(Qt.UserRole))

    def _cancel(self) -> None:
        sel = self._selected()
        if sel is not None:
            self.cancel_requested.emit(sel)

    def open_dialog(self) -> None:
        t = float(self._t_now())
        dlg = AddEventDialog(t, float(self._t_max()), self.box.window())
        if dlg.exec_() == QDialog.Accepted:
            kind, t_req, item = dlg.values(float(self._t_now()))
            self.add_requested.emit(kind, t_req, item)
