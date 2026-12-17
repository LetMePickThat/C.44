#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Launch dialog (DW-4 L2, user 16 December 2026, Decision_journal.md "DW-4 L1-L9"; RV-5, user 17 December 2026):
RVs launched by the ownship during the play, a truth live event of kind "launch" (truth/live_events.py SPAWN:
item {"n", "target", "block"}).

  launch_targets(sc)   the truth bodies an ownship launch may aim at, in the scenario's order: its objects, its group
                       members "<group>#<k>", the RVs launched by the other ships "<launcher>/RV#<k>" (never the ship
                       nor one of its own RVs: truth/scenario.validate)
  LaunchDialog         (not modal, as the manoeuvre dialog) the number of RVs, the target, the instant asked (now,
                       default, or a later instant); the block is the system's, never asked (user, 16 December 2026:
                       the choice removed; item block "auto"); the rounds left shown (truth/cells: after every
                       launch of the run; no cells block: no limit, L5). Apply refused here only for no target or
                       more RVs than rounds left; the engine checks the rest and sets the effective instant
                       (live_events.effective_t), a refusal said by ui/common/radar_layer.RadarLayer.event_refused.
                       applied("launch", t_asked_s, item): the signature of LiveEventsPanel.add_requested, so it
                       connects to RadarLayer.add_live_event as it is.
  The targets, grouped by source (RV-5): the live radar tracks first ("tracks": (shown name, tracker number) pairs,
  a track target the reference {"source": "track", "id": the number}, RV-1), then the truth bodies (a plain name,
  only with the TRUTH view's key on: RV-0.4), a separator between the groups; "manual" reserved (RV-8).
The keys that open it (the VLS box's "Launch...", a truth object's "Launch RV at <object>" in the TRUTH view) are
DW-4 L1; a track's right click in TAC DISP and RADAR DATA, "Launch RV at T0xx" (KVL-2 aligned on the dialog),
opens it with that track preselected (RV-5, functional: the same live launch as a truth body's).
"""
from __future__ import annotations

from typing import List, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                             QSpinBox, QVBoxLayout)

from truth import cells as cl
from truth import scenario as scn
from ui.common.live_events_panel import _spin
from ui.theme import tokens as T

KIND = "launch"
AUTO_BLOCK = scn.BLOCKS[0]    # "auto": the system picks the block (the dialog asks none, user 16 December 2026)
N_MAX = len(cl.CELL_IDS) * cl.STACK   # the spin box's top with no inventory (L5: no limit): every cell full of K


def launch_targets(sc: Optional[dict]) -> List[str]:
    """The ids an ownship launch may aim at (truth/scenario.validate's launch targets less the ship and its RVs)."""
    if not sc:
        return []
    out = [o["id"] for o in sc.get("objects", []) if isinstance(o, dict) and isinstance(o.get("id"), str)]
    for g in sc.get("groups", []):
        if isinstance(g, dict) and isinstance(g.get("id"), str) and isinstance(g.get("n"), int):
            out += [f"{g['id']}#{k}" for k in range(g["n"])]
    out += [kid for kid, owner, _j, _la in scn.launched_rvs(sc) if owner != "ship"]
    return out


def rounds_left(sc: Optional[dict]) -> Optional[int]:
    """The rounds a new launch may take (after every launch of the run, as live_events._check_spawn); None: no
    inventory, no limit."""
    inv = cl.state_at(sc) if sc else None
    return None if inv is None else cl.rounds_left(inv)


class LaunchDialog(QDialog):
    """RVs launched by the ownship (DW-4 L2, RV-5). applied(kind, t_asked_s, item) at Apply."""

    applied = pyqtSignal(str, float, dict)

    def __init__(self, sc: Optional[dict], t_now, t_max: float, target: Optional[str] = None, parent=None,
                 tracks: Optional[List[tuple]] = None, track: Optional[int] = None, truth_on: bool = True):
        """t_now: the instant shown (a callable read at Apply for "now", or a number); tracks: the live radar
        tracks (shown name, tracker number) for the dialog's radar group; track: one of them preselected (a
        track's right click); truth_on: the TRUTH view's key (the truth group offered only with it, RV-0.4);
        target: a truth body (or a track reference {"source": "track", "id": n}) preselected."""
        super().__init__(parent)
        self._t_now = t_now if callable(t_now) else (lambda v=float(t_now): v)
        self.left = rounds_left(sc)
        self.setWindowTitle("Ownship: launch RVs")
        self.setModal(False)
        self.setAttribute(Qt.WA_DeleteOnClose)
        from ui.theme import chrome
        chrome.plain_dialog(self)                        # (as the manoeuvre dialog: no title bar, its title inside)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        head = QLabel(self.windowTitle().upper())
        head.setAlignment(Qt.AlignCenter)
        head.setStyleSheet(f"color: {T.TEXT_2}; background: transparent;")
        lay.addWidget(head)
        f = QFormLayout()
        self.n = QSpinBox()
        self.n.setRange(1, max(1, self.left) if self.left is not None else N_MAX)
        self.n.setValue(1)
        f.addRow("RVs", self.n)
        self.rounds = QLabel("no inventory (no limit)" if self.left is None else f"{self.left}")
        f.addRow("Rounds left", self.rounds)
        self.target = QComboBox()
        groups = []
        if tracks:
            groups.append([(name, ("track", num)) for name, num in tracks])
        if truth_on:
            truth = launch_targets(sc)
            if truth:
                groups.append([(name, ("truth", name)) for name in truth])
        first = True
        for items in groups:
            if not first:
                self.target.insertSeparator(self.target.count())     # (RV-5: the groups by source)
            first = False
            for text, ref in items:
                self.target.addItem(text, self._data(ref))
        want = None
        if track is not None:
            want = self._data(("track", int(track)))
        elif target is not None:
            want = target if isinstance(target, str) else self._data(("track", target.get("id")))
        if want is not None:
            for i in range(self.target.count()):         # (findData's QVariant equality: a dict scanned by hand)
                if self.target.itemData(i) == want:
                    self.target.setCurrentIndex(i)
                    break
        f.addRow("Target", self.target)
        when = QHBoxLayout()
        self.now = QCheckBox("now")
        self.now.setChecked(True)
        self.t = _spin(0.0, t_max, float(self._t_now()), 1, "s")
        self.t.setEnabled(False)
        self.now.toggled.connect(lambda on: self.t.setEnabled(not on))
        when.addWidget(self.now)
        when.addWidget(self.t, 1)
        f.addRow("Instant", when)
        lay.addLayout(f)
        note = QLabel("The instant played is the first truth step after what the radar has already judged.")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {T.CAUTION}")
        lay.addWidget(self.status)
        bb = QDialogButtonBox()
        self.bt_apply = bb.addButton("Apply", QDialogButtonBox.AcceptRole)
        self.bt_discard = bb.addButton("Discard", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._apply)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        if self.target.count() == 0:
            self.status.setText("No target to aim at.")
        if self.left == 0:
            self.status.setText("VLS: no round left.")

    @staticmethod
    def _data(ref: tuple):
        """The combo entry's user data for a (source, id) pair: the live item's target (a reference dict for a
        track, a plain name for a truth body)."""
        kind, val = ref
        return {"source": "track", "id": int(val)} if kind == "track" else val

    def values(self, t_now: Optional[float] = None) -> tuple:
        """(kind, t_asked_s, item)."""
        t_req = float(self._t_now() if t_now is None else t_now) if self.now.isChecked() else float(self.t.value())
        return KIND, t_req, {"n": int(self.n.value()), "target": self.target.currentData(),
                             "block": AUTO_BLOCK}     # (the system's block: user, 16 December 2026)

    def _apply(self) -> None:
        kind, t_req, item = self.values()
        if item["target"] is None:
            self.status.setText("Not applied: no target.")
            return
        if self.left is not None and item["n"] > self.left:
            self.status.setText(f"Not applied: VLS {self.left} round(s) left, {item['n']} asked.")
            return
        self.applied.emit(kind, float(t_req), item)
        self.accept()
