#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WIDGETS -- small Qt widgets shared across tabs (and PlainEventDialog, the frame of the ownship's live dialogs).
"""
from __future__ import annotations

from PyQt5.QtCore import QLocale, QPoint, QRect, QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout, QLabel, QLayout,
                             QVBoxLayout)

_RUNNING_THREADS: set = set()


def detach(thread):
    """(audit 2 N1) A background QThread no widget owns: a parent closed or deleted while it runs (a tab closed, the
    window closed) would destroy a running thread, which aborts the process. Held here until it finishes."""
    thread.setParent(None)
    _RUNNING_THREADS.add(thread)
    thread.finished.connect(lambda t=thread: _RUNNING_THREADS.discard(t))
    return thread



class DecimalSpinBox(QDoubleSpinBox):
    """QDoubleSpinBox that accepts '.' and ',' interchangeably as the decimal separator, regardless of the
    system locale -- on a French (',') locale the numeric keypad's '.' key is otherwise rejected as invalid
    input by the default, locale-aware validator."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setLocale(QLocale(QLocale.C))
        # a typed value counts once it is entered (Enter, Tab, focus out), not at each key: 0.995 typed over 0.8 used
        # to start calculations at 0.9 and 0.99 first (user, 11 November 2026); the arrows and the wheel stay live
        self.setKeyboardTracking(False)

    def validate(self, text: str, pos: int):
        return super().validate(text.replace(",", "."), pos)

    def valueFromText(self, text: str) -> float:
        return super().valueFromText(text.replace(",", "."))


def float_spin(lo: float, hi: float, val: float, dec: int = 2, suffix: str = "") -> QDoubleSpinBox:
    """A plain spin box of a real value: its range, its value, its decimals and its unit after a space (the
    ownship's live dialogs: ui/common/live_events_panel.py, ui/common/launch_dialog.py)."""
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setValue(val)
    if suffix:
        s.setSuffix(" " + suffix)
    return s


class PlainEventDialog(QDialog):
    """The frame of the ownship's live dialogs (ui/common/live_events_panel.AddEventDialog, ui/common/launch_dialog.
    LaunchDialog): not modal (the play goes on), deleted on close, a plain box (chrome.plain_dialog: no title bar, its
    title inside in capitals, user 15 December 2026); the instant asked (now, default, or a later instant: instant_row);
    a note, a status line in the caution colour and Apply / Discard (finish: Apply calls self._apply, which emits
    applied(kind, t_asked_s, item) and accepts, or says a refusal in self.status)."""

    applied = pyqtSignal(str, float, dict)

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        from ui.theme import chrome
        from ui.theme import tokens as T
        self.setWindowTitle(title)
        self.setModal(False)
        self.setAttribute(Qt.WA_DeleteOnClose)
        chrome.plain_dialog(self)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(12, 10, 12, 12)
        head = QLabel(title.upper())                     # (its title inside, as the pause menu's)
        head.setAlignment(Qt.AlignCenter)
        head.setStyleSheet(f"color: {T.TEXT_2}; background: transparent;")
        self.lay.addWidget(head)

    def instant_row(self, t_max: float, t_now: float) -> QHBoxLayout:
        """The instant asked: self.now ("now", ticked) and self.t (s, 0..t_max, enabled when "now" is not ticked)."""
        when = QHBoxLayout()
        self.now = QCheckBox("now")
        self.now.setChecked(True)
        self.t = float_spin(0.0, t_max, t_now, 1, "s")
        self.t.setEnabled(False)
        self.now.toggled.connect(lambda on: self.t.setEnabled(not on))
        when.addWidget(self.now)
        when.addWidget(self.t, 1)
        return when

    def finish(self) -> None:
        """The note, the status line (self.status) and Apply / Discard (self.bt_apply, self.bt_discard)."""
        from ui.theme import tokens as T
        note = QLabel("The instant played is the first truth step after what the radar has already judged.")
        note.setWordWrap(True)
        self.lay.addWidget(note)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {T.CAUTION}")
        self.lay.addWidget(self.status)
        bb = QDialogButtonBox()
        self.bt_apply = bb.addButton("Apply", QDialogButtonBox.AcceptRole)
        self.bt_discard = bb.addButton("Discard", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._apply)
        bb.rejected.connect(self.reject)
        self.lay.addWidget(bb)

    def _apply(self) -> None:
        raise NotImplementedError


class FlowLayout(QLayout):
    """A layout that lays its widgets left to right and wraps them to the next line when the width runs out (the
    tool bars of the 3D views: their minimum width is their widest item, not the sum, so the window fits a small
    screen, user 29 October 2026). After Qt's flow layout example."""

    def __init__(self, parent=None, margin: int = 0, spacing: int = 6):
        super().__init__(parent)
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)
        self._items = []

    def addItem(self, item) -> None:
        self._items.append(item)

    def insertWidget(self, index: int, widget) -> None:
        """Put a widget at index (0: first) in the flow."""
        from PyQt5.QtWidgets import QWidgetItem
        self.addChildWidget(widget)
        self._items.insert(index, QWidgetItem(widget))
        self.invalidate()

    def addStretch(self, _stretch: int = 0) -> None:
        """Kept for the QHBoxLayout call sites: a flow has no stretch."""

    def addSpacing(self, _size: int) -> None:
        """Kept for the QHBoxLayout call sites: the flow's spacing separates the items."""

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._lay(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect) -> None:
        super().setGeometry(rect)
        self._lay(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _lay(self, rect, test: bool) -> int:
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line = r.x(), r.y(), 0
        sp = self.spacing()
        for it in self._items:
            if it.isEmpty():                      # a hidden widget takes no room
                continue
            hint = it.sizeHint()
            nx = x + hint.width() + sp
            if nx - sp > r.right() and line > 0:
                x, y = r.x(), y + line + sp
                nx, line = x + hint.width() + sp, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x, line = nx, max(line, hint.height())
        return y + line - rect.y() + m.bottom()
