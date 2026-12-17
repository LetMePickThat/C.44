#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CAMERA_SYNC -- the same angles of view in both modes of the Radar Mission Preparation's scene view (user, 11 December
2026: "la vue 3D doit conserver les mêmes angles en scenario, mission et play"): the direction of view and the
screen's up of the view left, taken in ICRF, given to the view entered, each view keeping its own centre and distance
(its scale: a unit sphere, kilometres, the solar system). Its one caller: SceneView switching between its sphere and
its global view (ui/common/scene_view.py); the Radar Mission Player has one view and never calls it (audit 3, 17
December 2026).

Each view's world frame, mapped to ICRF by a rotation M (ICRF vector = M @ world vector):
  SimView (ui/common/sim_view.py)    global view: ICRF itself; ship view: the ship's axes at t; orbital view: the local
                                 orbital frame at t (SimView._view_axes)
  SceneView (ui/common/scene_view.py) the sphere: the ship frame at the mission's instant (M = _r_is.T, none without a
                                 navigation); the global mode: its SimView
A view whose frame is not known (no run, no navigation) neither gives nor takes an angle.
"""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

from ui.common import camera_util as cu


def _active(view):
    """The view really shown: a SceneView in its global mode is its SimView."""
    if hasattr(view, "_global_shown") and view._global_shown():
        return view._sim
    return view


def _world_to_icrf(view) -> Optional[np.ndarray]:
    if hasattr(view, "view_mode"):                          # SimView
        if getattr(view, "truth", None) is None:
            return None
        if view._global():
            return np.eye(3)
        try:
            return np.asarray(view._view_axes(float(view.t)), float)
        except Exception:  # noqa: BLE001 -- a run being replaced
            return None
    r_is = getattr(view, "_r_is", None)                     # SceneView's sphere
    return None if r_is is None else np.asarray(r_is, float).T


def get_angles(view) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """(direction of view, screen up), unit vectors in ICRF, of the view shown; None when its frame is not known."""
    if view is None:
        return None
    v = _active(view)
    m = _world_to_icrf(v)
    if m is None:
        return None
    cam = v.plotter.camera
    if cam.GetDistance() <= 0.0:
        return None
    d = np.asarray(cam.GetDirectionOfProjection(), float)
    up = np.asarray(cam.GetViewUp(), float)
    if float(np.linalg.norm(up - d * float(np.dot(up, d)))) < 1e-9:   # (an up along the line of sight: no screen up)
        return None
    _pos, d, up, _right = cu.camera_basis(cam)              # (the up made normal to the direction: camera_util)
    return m @ d, m @ up


def set_angles(view, angles: Optional[Tuple[np.ndarray, np.ndarray]]) -> bool:
    """The view shown turned to these angles about its own focal point, at its own distance; False when not done."""
    if view is None or angles is None:
        return False
    v = _active(view)
    m = _world_to_icrf(v)
    if m is None:
        return False
    d_w, up_w = m.T @ angles[0], m.T @ angles[1]
    up_w = up_w - d_w * float(np.dot(up_w, d_w))               # (the up orthogonal to the direction)
    if float(np.linalg.norm(up_w)) < 1e-9:
        return False
    up_w /= np.linalg.norm(up_w)
    p = v.plotter
    cam = p.camera
    f = np.asarray(cam.GetFocalPoint(), float)
    dist = float(cam.GetDistance())
    cam.SetPosition(*(f - d_w * dist))
    cam.SetViewUp(*up_w)
    p.renderer.ResetCameraClippingRange()
    p.render()
    return True
