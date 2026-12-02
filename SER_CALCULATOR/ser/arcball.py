"""ARCBALL -- the mouse rotation of the 3D window (s1_view), of the GUI preview (ser_preview) and of the materials
editor (user, 1 Dec 2026: VTK's trackball turned in azimuth / elevation only, stuck at the poles, roll hidden behind
Ctrl).

Rotation by displacement (user, 2 Dec 2026: the former Shoemake arcball stalled on an axis once the mouse left its
circle, every point outside being brought back onto its rim): each mouse move of (dx, dy) pixels turns the scene about
the screen axis normal to the move, by view.rotate_deg_per_side degrees per smaller side of the view, wherever the
mouse is. No pole, no locked axis, no dead zone; a circular gesture tumbles the scene about the line of sight too. The
scene always turns about the model's centre (pivot), even after a pan. The rest stays VTK's trackball camera: middle
button (or Shift + left) pans, wheel and right button zoom, Ctrl + left spins (roll about the line of sight).
(The module keeps its name: three views import it.)
"""
from __future__ import annotations

import numpy as np
import vtk


def _deg_per_side() -> float:
    try:
        from ser.params import load
        return float(load().get("view.rotate_deg_per_side"))
    except Exception:                                        # noqa: BLE001 -- the value of 2 Dec 2026 if unreadable
        return 180.0


def make_style(pivot=None) -> vtk.vtkInteractorStyleTrackballCamera:
    """VTK's trackball camera with the left-button rotation replaced by the rotation by displacement. pivot: a function
    returning the point the scene turns about (the model's centre), so that a pan does not move the centre of rotation
    (user, 1 Dec 2026: after a pan the view turned about the panned focal point); None = the focal point."""
    st = vtk.vtkInteractorStyleTrackballCamera()
    gain = _deg_per_side()
    state = {"on": False, "xy": None}

    def press(obj, _ev):
        iren = obj.GetInteractor()
        if iren.GetShiftKey() or iren.GetControlKey():     # pan / spin: VTK's own
            obj.OnLeftButtonDown()
            return
        x, y = iren.GetEventPosition()
        obj.FindPokedRenderer(x, y)
        if obj.GetCurrentRenderer() is None:
            return
        state["on"], state["xy"] = True, (x, y)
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
        x, y = iren.GetEventPosition()
        x0, y0 = state["xy"]
        state["xy"] = (x, y)
        dx, dy = float(x - x0), float(y - y0)
        d = float(np.hypot(dx, dy))
        if d < 1e-9:
            return
        ren = obj.GetCurrentRenderer()
        w, h = ren.GetSize()
        ang = gain * d / (min(w, h) or 1)
        axis = np.array([-dy, dx, 0.0]) / d                # screen axis normal to the move (x right, y up, z out)
        cam = ren.GetActiveCamera()
        fp, pos = np.array(cam.GetFocalPoint()), np.array(cam.GetPosition())
        back = pos - fp
        dist = float(np.linalg.norm(back)) or 1.0
        z = back / dist                                    # toward the viewer
        up = np.array(cam.GetViewUp(), float)
        up -= (up @ z) * z
        up /= np.linalg.norm(up) or 1.0
        right = np.cross(up, z)
        a = axis[0] * right + axis[1] * up + axis[2] * z   # the axis in the world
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
