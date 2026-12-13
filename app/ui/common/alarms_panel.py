#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
The ALARMS column of the Player (user, 13 December 2026): messages for the operator, newest on top, each in a box of
its category's colour:
  fire       FIRE CONTROL: orders received by data link and the CMS's engagement proposals (red);
  tactical   TACTICAL ALARM: the CMS's recommendations on tracks (blue);
  technical  TECHNICAL ALARM: the equipment's alarms (amber).
A message waiting for a decision has YES / NO keys, the others an ACK key; a key pressed removes the box and is
emitted (answered). No message source yet: the column is the display only.
"""
from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ui.theme import tokens as T

KINDS = {"fire": ("FIRE CONTROL", T.WARNING, T.WARNING_FILL),
         "tactical": ("TACTICAL ALARM", T.ALARM_BLUE, T.ALARM_BLUE_FILL),
         "technical": ("TECHNICAL ALARM", T.CAUTION, T.CAUTION_FILL)}
WIDTH_PX = 300               # the column's width at HMI SIZE 100 % [D]


class AlarmBox(QFrame):
    """One message: its category on top in its colour, the text, its keys."""

    def __init__(self, mid: int, kind: str, text: str, decision: bool, on_answer):
        super().__init__()
        title, edge, fill = KINDS[kind]
        self.setObjectName("alarm_box")
        self.setStyleSheet(f"#alarm_box {{ background: {fill}; border: 1px solid {edge}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 6)
        lay.setSpacing(4)
        head = QLabel(title)
        head.setStyleSheet(f"color: {edge}; background: transparent;")
        lay.addWidget(head)
        body = QLabel(text)
        body.setWordWrap(True)
        body.setStyleSheet(f"color: {T.TEXT}; background: transparent;")
        lay.addWidget(body)
        keys = QHBoxLayout()
        keys.addStretch(1)
        for name, value in ((("YES", True), ("NO", False)) if decision else (("ACK", None),)):
            b = QPushButton(name)
            b.clicked.connect(lambda _c=False, v=value: on_answer(mid, v))
            keys.addWidget(b)
        lay.addLayout(keys)


class AlarmsPanel(QWidget):
    """The column (module docstring): add() a message, answered(id, True / False / None) when a key is pressed."""

    answered = pyqtSignal(int, object)

    def __init__(self):
        super().__init__()
        self.box = QGroupBox("Alarms")
        outer = QVBoxLayout(self.box)
        outer.setContentsMargins(4, 4, 4, 4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.list = QVBoxLayout(inner)
        self.list.setContentsMargins(0, 0, 0, 0)
        self.list.setSpacing(6)
        self.empty = QLabel("NO ALARMS")
        self.empty.setStyleSheet(f"color: {T.TEXT_2};")
        self.list.addWidget(self.empty)
        self.list.addStretch(1)
        self.scroll.setWidget(inner)
        outer.addWidget(self.scroll)
        self._boxes = {}
        self._next = 1
        from ui import theme
        theme.on_hmi(self.box, lambda w: w.setMinimumWidth(round(WIDTH_PX * theme.hmi_scale())))

    def add(self, kind: str, text: str, decision: bool = False) -> int:
        """A new message on top; its id."""
        mid, self._next = self._next, self._next + 1
        b = AlarmBox(mid, kind, text, decision, self._answer)
        self._boxes[mid] = b
        self.list.insertWidget(0, b)
        self.empty.setVisible(False)
        return mid

    def clear(self) -> None:
        for b in self._boxes.values():
            b.setParent(None)
            b.deleteLater()
        self._boxes.clear()
        self.empty.setVisible(True)

    def _answer(self, mid: int, value: Optional[bool]) -> None:
        b = self._boxes.pop(mid, None)
        if b is not None:
            b.setParent(None)
            b.deleteLater()
        self.empty.setVisible(not self._boxes)
        self.answered.emit(mid, value)
