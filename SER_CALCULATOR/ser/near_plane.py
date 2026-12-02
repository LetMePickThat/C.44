"""NEAR_PLANE -- a near clipping plane fitted to the geometry in view (user, 2 Dec 2026: zoomed in close, hidden edges
and faces pierced the model in the materials editor).

VTK's ResetCameraClippingRange puts the near plane at the front of the scene's bounding box; once the camera is inside
that box (zoomed in close on a long model) it falls back to far x NearClippingPlaneTolerance, and the depth buffer then
has almost no precision left at the model: geometry a few millimetres behind a surface comes out in front of it. Here
the near plane is moved up to just before the nearest vertex in (a margin around) the view frustum, on every render.
"""
from __future__ import annotations

import numpy as np

MARGIN = 1.5            # the frustum widened by this factor: a triangle whose vertices lie just outside the view still counts
NEAR_SHARE = 0.8        # the near plane at this share of the depth of the nearest vertex in view


def fit(ren, V: np.ndarray) -> None:
    """Reset the clipping range of ren's camera, then move its near plane up to the geometry V (N x 3, world)."""
    ren.ResetCameraClippingRange()
    cam = ren.GetActiveCamera()
    if cam.GetParallelProjection() or V is None or not len(V):
        return
    near, far = cam.GetClippingRange()
    pos = np.array(cam.GetPosition())
    dop = np.array(cam.GetDirectionOfProjection())
    up = np.array(cam.GetViewUp(), float)
    up -= (up @ dop) * dop
    up /= np.linalg.norm(up) or 1.0
    right = np.cross(dop, up)
    w, h = ren.GetSize()
    tv = np.tan(np.radians(0.5 * cam.GetViewAngle())) * MARGIN
    th = tv * (w / max(h, 1))
    R = V - pos
    z = R @ dop
    ok = z > 0
    if not ok.any():
        return
    R, z = R[ok], z[ok]
    ins = (np.abs(R @ up) <= z * tv) & (np.abs(R @ right) <= z * th)
    if not ins.any():
        return
    n = NEAR_SHARE * float(z[ins].min())
    if near < n < far:
        cam.SetClippingRange(n, far)


def install(ren, V) -> None:
    """Fit the near plane before every render of ren (V: the vertices, or a function returning them)."""
    get = V if callable(V) else (lambda: V)
    ren.AddObserver("StartEvent", lambda *_: fit(ren, get()))
