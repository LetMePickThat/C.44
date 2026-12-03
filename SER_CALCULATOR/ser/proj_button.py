"""PROJ_BUTTON -- the Perspective / Parallel button in the top right corner of a 3D view (preview, user 3 Dec 2026;
materials editor, same button and same effect, user 3 Dec 2026).

The text names the current projection; a click switches it, the direction and the focal point kept and the apparent
size at the focal point kept (parallel half-height = distance x tan(view angle / 2)), as s1_view (key P). A native
window, so that it stays above the OpenGL view (as app/gui/controls.Overlay).

  ProjectionButton(view, ren, parent=None): view = the QVTKRenderWindowInteractor, ren = its renderer
"""
from __future__ import annotations

import numpy as np
from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtWidgets import QPushButton

GAP_PX = 6


class _Follow(QObject):
    def __init__(self, btn):
        super().__init__(btn)
        self.btn = btn

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.Move, QEvent.Show):
            self.btn.place()
        return False


class ProjectionButton(QPushButton):
    def __init__(self, view, ren, parent=None):
        super().__init__("Parallel" if ren.GetActiveCamera().GetParallelProjection() else "Perspective",
                         parent if parent is not None else view.parentWidget())
        self.view, self.ren = view, ren
        self.setCheckable(True)
        self.setChecked(bool(ren.GetActiveCamera().GetParallelProjection()))
        self.setAttribute(Qt.WA_NativeWindow)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Current projection; click to switch perspective <-> parallel (direction and apparent size kept)")
        self.toggled.connect(self.set_parallel)
        self._f = _Follow(self)
        view.installEventFilter(self._f)
        self.place()

    def place(self) -> None:
        self.adjustSize()
        v = self.view
        p = v.mapTo(self.parentWidget(), v.rect().topRight())
        self.move(p.x() - self.width() - GAP_PX, p.y() + GAP_PX)
        self.raise_()

    def set_parallel(self, on: bool) -> None:
        self.setText("Parallel" if on else "Perspective")
        self.place()
        cam = self.ren.GetActiveCamera()
        if bool(cam.GetParallelProjection()) == on:
            return
        fp = np.array(cam.GetFocalPoint())
        d = np.array(cam.GetPosition()) - fp
        dist = float(np.linalg.norm(d)) or 1.0
        t = float(np.tan(np.radians(cam.GetViewAngle() / 2.0)))
        if on:
            cam.SetParallelScale(dist * t)
            cam.ParallelProjectionOn()
        else:
            cam.SetPosition(*(fp + d / dist * cam.GetParallelScale() / t))
            cam.ParallelProjectionOff()
        self.ren.ResetCameraClippingRange()
        self.ren.GetRenderWindow().Render()
