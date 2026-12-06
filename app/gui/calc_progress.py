#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CALC_PROGRESS -- the window of a running exact calculation (Documentation/Exact_calculation_progress_specification.md,
decisions P5, P6 and P8 of the user, 7 December 2026).

  - not modal (P6): the mission preparation stays usable while the calculation runs (the mission computed is a frozen
    copy); the main window refuses a second calculation and its own closing meanwhile;
  - the options of the calculation shown from its start (P8: saturation table ON / OFF), so that a wrong option is
    seen in the first second;
  - Cancel works (P5): the button asks the calculation to stop (it checks in every assembly and every long iteration)
    and the window says "Cancelling..." until it has stopped; it never comes back as if nothing had happened (the
    former QProgressDialog re-showed itself at the next refresh of the bar); closing the window is a Cancel.
"""
from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget


def options_text(mission: dict) -> str:
    """The options of the calculation that change its duration (P8)."""
    g = mission.get("global", {}) or {}
    sat = "ON (long)" if g.get("compute_saturation") else "OFF"
    return f"Options: saturation table {sat}"


class CalcProgress(QDialog):
    cancel_requested = pyqtSignal()

    def __init__(self, parent: QWidget, title: str, options: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowModality(Qt.NonModal)
        self.setMinimumWidth(680)
        self.cancelling = False
        lay = QVBoxLayout(self)
        self.lbl_options = QLabel(options)
        self.lbl_options.setStyleSheet("font-weight: bold")
        self.lbl_text = QLabel("Starting...")
        self.lbl_text.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFormat("%p%")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.request_cancel)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.btn_cancel)
        for w in (self.lbl_options, self.lbl_text, self.bar):
            lay.addWidget(w)
        lay.addLayout(row)

    def set_progress(self, fraction: float, text: str) -> None:
        self.bar.setValue(int(round(1000 * max(0.0, min(fraction, 1.0)))))
        self.lbl_text.setText(("Cancelling: the calculation stops at its next check...\n" if self.cancelling else "")
                              + text)

    def request_cancel(self) -> None:
        if self.cancelling:
            return
        self.cancelling = True
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setText("Cancelling...")
        self.lbl_text.setText("Cancelling: the calculation stops at its next check...\n" + self.lbl_text.text())
        self.cancel_requested.emit()

    def closeEvent(self, event) -> None:         # closing the window = Cancel; it closes when the calculation ended
        self.request_cancel()
        event.ignore()

    def reject(self) -> None:                     # (Escape)
        self.request_cancel()

    def finish(self) -> None:
        """The calculation ended (done, failed or cancelled): the window goes."""
        self.hide()
        self.deleteLater()
