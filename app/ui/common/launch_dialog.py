#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Launch dialog (DW-4 L2, user 16 December 2026, Decision_journal.md "DW-4 L1-L9"): RVs launched by the ownship during
the play, a truth live event of kind "launch" (truth/live_events.py SPAWN: item {"n", "target", "block"}).

  launch_targets(sc)   the bodies an ownship launch may aim at, in the scenario's order: its objects, its group
                       members "<group>#<k>", the RVs launched by the other ships "<launcher>/RV#<k>" (never the ship
                       nor one of its own RVs: truth/scenario.validate)
  LaunchDialog         (not modal, as the manoeuvre dialog) the number of RVs, the target (default the body selected
                       in the view when it is one), the instant asked (now, default, or a later instant); the block
                       is the system's, never asked (user, 16 December 2026: the choice removed; item block "auto"); the rounds left shown (truth/cells: after every launch of the run; no cells
                       block: no limit, L5). Apply refused here only for no target or more RVs than rounds left; the
                       engine checks the rest and sets the effective instant (live_events.effective_t), a refusal
                       said by ui/common/radar_layer.RadarLayer.event_refused.
                       applied("launch", t_asked_s, item): the signature of LiveEventsPanel.add_requested, so it
                       connects to RadarLayer.add_live_event as it is.
The keys that open it (the VLS box's "Launch...", a truth object's "Launch RV at <object>") are DW-4 L1.
On radar tracks (user, 16 December 2026: "Launch at <track>" in the track's right-click menu): the same window, its
targets the tracks chosen, not functional (UI only: Apply greyed, nothing emitted, no logic yet).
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
    """RVs launched by the ownship (DW-4 L2). applied(kind, t_asked_s, item) at Apply."""
    applied = pyqtSignal(str, float, dict)

    def __init__(self, sc: Optional[dict], t_now, t_max: float, target: Optional[str] = None, parent=None,
                 tracks: Optional[List[str]] = None):
        """t_now: the instant shown (a callable read at Apply for "now", or a number); tracks: the radar tracks' shown
        names (the window on radar tracks, not functional: UI only)."""
        super().__init__(parent)
        self._t_now = t_now if callable(t_now) else (lambda v=float(t_now): v)
        self.left = rounds_left(sc)
        self.tracks = list(tracks) if tracks else None
        self.setWindowTitle("Ownship: launch RVs on radar tracks" if self.tracks else "Ownship: launch RVs")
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
        for tid in (self.tracks if self.tracks else launch_targets(sc)):
            self.target.addItem(tid, tid)
        if target is not None and self.target.findData(target) >= 0:
            self.target.setCurrentIndex(self.target.findData(target))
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
            self.status.setText("No body to aim at.")
        if self.left == 0:
            self.status.setText("VLS: no round left.")
        if self.tracks:                                  # (UI only, user 16 December 2026: no logic yet)
            self.bt_apply.setEnabled(False)
            self.status.setText("Launch on a radar track: not connected yet.")

    def values(self, t_now: Optional[float] = None) -> tuple:
        """(kind, t_asked_s, item)."""
        t_req = float(self._t_now() if t_now is None else t_now) if self.now.isChecked() else float(self.t.value())
        return KIND, t_req, {"n": int(self.n.value()), "target": self.target.currentData(),
                             "block": AUTO_BLOCK}     # (the system's block: user, 16 December 2026)

    def _apply(self) -> None:
        if self.tracks:                                  # (UI only: nothing emitted)
            return
        kind, t_req, item = self.values()
        if item["target"] is None:
            self.status.setText("Not applied: no target.")
            return
        if self.left is not None and item["n"] > self.left:
            self.status.setText(f"Not applied: VLS {self.left} round(s) left, {item['n']} asked.")
            return
        self.applied.emit(kind, float(t_req), item)
        self.accept()
