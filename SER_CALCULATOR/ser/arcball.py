"""ARCBALL -- the mouse rotation of the 3D window (s1_view) and of the GUI preview (ser_preview) (user, 1 Dec 2026:
VTK's trackball turned in azimuth / elevation only, stuck at the poles, roll hidden behind Ctrl).

A virtual ball (Shoemake's arcball) under the mouse: dragging with the left button inside the circle tumbles the
scene about any axis, dragging on or outside the circle (ARC_RADIUS of the half-size of the view) rolls it about the
line of sight; no pole, no locked axis. The scene always turns about the model's centre (pivot), and the ball is
centred on it on screen, even after a pan. The rest stays VTK's trackball camera: middle button (or Shift + left)
pans, wheel and right button zoom, Ctrl + left spins.
"""
from __future__ import annotations

import numpy as np
import vtk

ARC_RADIUS = 0.85        # the ball's radius, share of the half of the smaller side of the view


def _ball(style, x: float, y: float, centre) -> np.ndarray:
    """Display point -> point of the unit ball centred on the display point centre (x right, y up, z toward the
    viewer); outside it, on its rim."""
    ren = style.GetCurrentRenderer()
    w, h = ren.GetSize()
    r = ARC_RADIUS * 0.5 * min(w, h) or 1.0
    px, py = (x - centre[0]) / r, (y - centre[1]) / r
    d2 = px * px + py * py
    if d2 <= 1.0:
        return np.array([px, py, np.sqrt(1.0 - d2)])
    d = np.sqrt(d2)
    return np.array([px / d, py / d, 0.0])


def make_style(pivot=None) -> vtk.vtkInteractorStyleTrackballCamera:
    """VTK's trackball camera with the left-button rotation replaced by the arcball. pivot: a function returning the
    point the scene turns about (the model's centre), so that a pan does not move the centre of rotation (user, 1 Dec
    2026: after a pan the view turned about the panned focal point); None = the focal point."""
    st = vtk.vtkInteractorStyleTrackballCamera()
    state = {"on": False, "p": None, "c": (0.0, 0.0)}

    def centre_on_screen(obj):
        """Display position of the pivot (the viewport centre without a pivot)."""
        ren = obj.GetCurrentRenderer()
        if pivot is None:
            w, h = ren.GetSize()
            ox, oy = ren.GetOrigin()
            return ox + 0.5 * w, oy + 0.5 * h
        ren.SetWorldPoint(*np.asarray(pivot(), float), 1.0)
        ren.WorldToDisplay()
        return ren.GetDisplayPoint()[:2]

    def press(obj, _ev):
        iren = obj.GetInteractor()
        if iren.GetShiftKey() or iren.GetControlKey():     # pan / spin: VTK's own
            obj.OnLeftButtonDown()
            return
        x, y = iren.GetEventPosition()
        obj.FindPokedRenderer(x, y)
        if obj.GetCurrentRenderer() is None:
            return
        state["c"] = centre_on_screen(obj)
        state["on"], state["p"] = True, _ball(obj, x, y, state["c"])
        obj.StartRotate()                                  # StartInteractionEvent, as VTK's rotation

    def release(obj, _ev):
        if state["on"]:
            state["on"] = False
            obj.EndRotate()                                # EndInteractionEvent (labels placed by s1_view)
        else:
            obj.OnLeftButtonUp()

    def move(obj, _ev):
        if not state["on"]:
            obj.OnMouseMove()
            return
        iren = obj.GetInteractor()
        p1 = _ball(obj, *iren.GetEventPosition(), state["c"])
        p0, state["p"] = state["p"], p1
        axis = np.cross(p0, p1)
        n = float(np.linalg.norm(axis))
        if n < 1e-9:
            return
        ang = np.degrees(np.arctan2(n, float(p0 @ p1)))
        ren = obj.GetCurrentRenderer()
        cam = ren.GetActiveCamera()
        fp, pos = np.array(cam.GetFocalPoint()), np.array(cam.GetPosition())
        back = pos - fp
        dist = float(np.linalg.norm(back)) or 1.0
        z = back / dist                                    # toward the viewer
        up = np.array(cam.GetViewUp(), float)
        up -= (up @ z) * z
        up /= np.linalg.norm(up) or 1.0
        right = np.cross(up, z)
        a = axis[0] * right + axis[1] * up + axis[2] * z   # the ball's axis in the world
        t = vtk.vtkTransform()
        t.RotateWXYZ(-ang, *a)                             # the scene turns with the mouse: the camera the other way
        pv = fp if pivot is None else np.asarray(pivot(), float)
        # the whole camera (position, focal point, up) turned about the pivot: the pivot keeps its place on screen
        cam.SetFocalPoint(*(pv + np.array(t.TransformVector(*(fp - pv)))))
        cam.SetPosition(*(pv + np.array(t.TransformVector(*(pos - pv)))))
        cam.SetViewUp(*t.TransformVector(*up))
        cam.OrthogonalizeViewUp()
        if obj.GetAutoAdjustCameraClippingRange():
            ren.ResetCameraClippingRange()
        iren.Render()

    st.AddObserver("LeftButtonPressEvent", press)
    st.AddObserver("LeftButtonReleaseEvent", release)
    st.AddObserver("MouseMoveEvent", move)
    return st
