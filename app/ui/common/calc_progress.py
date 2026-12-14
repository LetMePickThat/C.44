#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CALC_PROGRESS -- the window of a running exact calculation (Documentation/radar/Exact_calculation_progress_specification.md,
decisions P5, P6 and P8 of the user, 7 December 2026).

  - not modal (P6): the mission preparation stays usable while the calculation runs (the mission computed is a frozen
    copy); the main window refuses a second calculation and its own closing meanwhile;
  - the options of the calculation shown from its start (P8: saturation table ON / OFF), so that a wrong option is
    seen in the first second;
  - Cancel (user, 11 December 2026): a confirmation first; yes stops the calculation at once (its process and
    workers killed, ui/common/calc_process.py), the window says "Cancelling..." for the instant it takes; it never comes
    back as if nothing had happened; closing the window is a Cancel (confirmed the same way).
"""
from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget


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
        self.lbl_text.setText(("Cancelling: the calculation is being stopped...\n" if self.cancelling else "")
                              + text)

    def request_cancel(self) -> None:
        if self.cancelling or getattr(self, "_asking", False):
            return
        self._asking = True                       # (user, 11 December 2026: a confirmation, then a stop at once)
        try:
            ans = QMessageBox.question(self, "Stop the calculation",
                                       "Stop the calculation now?\n\nIt stops at once; the parts already done are kept "
                                       "and a new calculation of the same mission resumes after them.",
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        finally:
            self._asking = False
        if ans != QMessageBox.Yes or not self.isVisible():
            return
        self.cancelling = True
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setText("Cancelling...")
        self.lbl_text.setText("Cancelling: the calculation is being stopped...\n" + self.lbl_text.text())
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
