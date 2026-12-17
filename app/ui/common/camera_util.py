#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CAMERA_UTIL -- the camera helpers of every 3D view (the Player's SimView, the Radar Mission Preparation's SceneView and
the Scenario Editor's), out of ui/common/scene_view.py (audit 3, 17 December 2026: the Player only needed these from
that Mission Preparation module, and view3d <-> scene_view imported each other):

  - the camera's screen basis and the world size of a pixel (camera_basis, world_per_px), one projection of many
    world points to display pixels at once (project): the shared maths of the billboards, the manoeuvre node, the
    labels and the angle sync;
  - one render request merged with the others of the same event-loop turn (request_render), and the plotter's one
    render dispatcher: the callbacks run before every render, the renders asked (render_hub, RenderHub);
  - the default camera of the unit sphere (set_default_camera);
  - the right / left button turntable with its glide (install_turntable, flush_turn) and the pivot kept (lock_pivot).

ui/common/scene_view.py re-exports every name it used to define here (set_default_camera, install_turntable,
lock_pivot, flush_turn, CLICK_DRAG_PX, TURN_*, WHEEL_FACTOR).
"""
from __future__ import annotations

import math
import time
import traceback
import weakref
from typing import Callable, Optional, Tuple

import numpy as np
from PyQt5.QtCore import QObject, QTimer, Qt
from PyQt5.QtWidgets import QWidget

from infra.params import P

CLICK_DRAG_PX = float(P.get("tool.display.mouse_click_drag_px"))   # px: a press and release this close: a click
TURN_SMOOTH_S = 1e-3 * float(P.get("tool.display.mouse_turn_smooth_ms"))   # mouse rotation's glide (user)
# ms: the glide's timer (audit 3, 17 December 2026: 16 ms, about 60 turns a second, the monitor's rate; was 8 ms, 125
# renders a second, twice the screen's, each one a full render of the window)
TURN_TICK_MS = int(P.get("tool.display.mouse_turn_tick_ms"))
WHEEL_FACTOR = float(P.get("tool.display.mouse_wheel_factor"))   # the wheel's zoom per notch, x VTK's (user)
TURN_REST_PX = float(P.get("tool.display.mouse_turn_rest_px"))   # px: a glide left with less than this to go ends there


# ----------------------------------------------------------------------------- camera maths
def camera_basis(cam) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(position, forward, up, right) of a vtkCamera: forward its direction of projection, up its view up made normal
    to it (VTK keeps an up not orthogonal after an elevation), right = forward x up, all unit vectors."""
    pos = np.asarray(cam.GetPosition())
    fwd = np.asarray(cam.GetDirectionOfProjection())
    up = np.asarray(cam.GetViewUp(), float)
    up = up - (up @ fwd) * fwd
    up /= np.linalg.norm(up)
    return pos, fwd, up, np.cross(fwd, up)


def world_per_px(plotter, cam=None) -> float:
    """The world size of one pixel at unit depth along the line of sight (x the depth: at that depth), from the vertical
    view angle and the render window's height."""
    cam = plotter.camera if cam is None else cam
    h_px = max(plotter.ren_win.GetSize()[1], 1)
    return 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px


def project(renderer, pts) -> np.ndarray:
    """Display pixels (n, 2) of world points (n, 3): vtkRenderer.WorldToDisplay for every point at once (the camera's
    composite projection at the renderer's tiled aspect, the perspective division, the viewport in the window)."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return np.zeros((0, 2))
    cam = renderer.GetActiveCamera()
    m4 = cam.GetCompositeProjectionTransformMatrix(renderer.GetTiledAspectRatio(), 0.0, 1.0)
    m = np.array([[m4.GetElement(i, j) for j in range(4)] for i in range(4)])
    h = pts @ m[:, :3].T + m[:, 3]
    w = np.where(h[:, 3] != 0.0, h[:, 3], 1.0)
    vx, vy = h[:, 0] / w, h[:, 1] / w
    sx, sy = renderer.GetRenderWindow().GetSize()
    vp = renderer.GetViewport()
    return np.column_stack([(vx + 1.0) * (sx * (vp[2] - vp[0])) / 2.0 + sx * vp[0],
                            (vy + 1.0) * (sy * (vp[3] - vp[1])) / 2.0 + sy * vp[1]])


def request_render(plotter) -> None:
    """One render at the widget's next repaint (Qt merges every request of one event-loop turn: the SimView rule, one
    render per frame, sim_view._render); a plotter that is not a widget (off screen) renders at once."""
    if isinstance(plotter, QWidget):
        plotter.update()
    else:
        plotter.render()

# ----------------------------------------------------------------------------- render dispatcher
class RenderHub:
    """The one render dispatcher of a plotter (render_hub; audit 3, 17 December 2026: before, every label set, the sky,
    the pivot lock, the font and the view's own clipping / frame-rate counter put an observer of their own on the
    renderer or the window, and renders were asked from many places):

      - before every render, the callbacks registered with add(), in their order of registration: those of the window
        stage (window=True: its StartEvent, before any renderer) then those of the main renderer (its StartEvent); one
        failing callback is reported and the others still run (as VTK did with separate observers);
      - request(): one render at the widget's next repaint, merged with every other request of the same event-loop turn
        (Qt merges the repaints); now(): one render at once (a caller that reads the picture or must show it before
        returning). The only place of the view's code that renders."""

    def __init__(self, plotter):
        self._plotter = weakref.ref(plotter)
        self._cbs = ({}, {})                         # (window stage, renderer stage): key -> callback, in order
        self._next = 0
        me = weakref.ref(self)

        def run(stage: int):
            def cb(*_a) -> None:
                hub = me()
                if hub is not None:
                    hub._run(stage)
            return cb
        plotter.ren_win.AddObserver("StartEvent", run(0))
        plotter.renderer.AddObserver("StartEvent", run(1))

    def add(self, cb: Callable[[], None], window: bool = False) -> int:
        """cb() before every render (window: at the window's start, else at the main renderer's); returns its key."""
        self._next += 1
        self._cbs[0 if window else 1][self._next] = cb
        return self._next

    def remove(self, key: int) -> None:
        """The callback of key no longer called (idempotent)."""
        for d in self._cbs:
            d.pop(key, None)

    def _run(self, stage: int) -> None:
        for cb in list(self._cbs[stage].values()):
            try:
                cb()
            except Exception:  # noqa: BLE001 -- reported, the next callbacks still run (VTK's observers did so)
                traceback.print_exc()

    def request(self) -> None:
        p = self._plotter()
        if p is not None:
            request_render(p)

    def now(self) -> None:
        p = self._plotter()
        if p is not None:
            p.render()


def render_hub(plotter) -> RenderHub:
    """The plotter's render dispatcher (made at the first call)."""
    hub = plotter.__dict__.get("_render_hub")
    if hub is None:
        hub = RenderHub(plotter)
        plotter._render_hub = hub
    return hub


# ----------------------------------------------------------------------------- default camera
def set_default_camera(plotter, r_view: Optional[np.ndarray] = None) -> None:
    """Default iso view framing the unit sphere; its centre is the rotation pivot. r_view (3x3, ship <- view frame,
    e.g. ICRF): the same view taken in that frame."""
    r = 5.5
    eye = np.array((r * math.cos(math.radians(24)) * math.cos(math.radians(-58)),
                    r * math.cos(math.radians(24)) * math.sin(math.radians(-58)),
                    r * math.sin(math.radians(24))))
    up, focal = np.array((0.0, 0.0, 1.0)), np.array((0.0, 0.0, 0.12))
    if r_view is not None:
        eye, up = r_view @ eye + focal, r_view @ up
    plotter.camera.up = tuple(up)
    plotter.camera.position = tuple(eye)
    plotter.camera.focal_point = tuple(focal)
    plotter.camera.clipping_range = (0.05, 50.0)
    plotter._pivot = tuple(focal)


# ----------------------------------------------------------------------------- turntable
def _rotation(axis: np.ndarray, angle: float) -> np.ndarray:
    k = axis / np.linalg.norm(axis)
    kx = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(angle) * kx + (1.0 - math.cos(angle)) * (kx @ kx)


def _state(style) -> Optional[dict]:
    """A turntable style's state (its plotter, rate, axis, drag and glide), kept on the style itself (audit 3: was a
    module dict keyed by id(style), never cleaned)."""
    return getattr(style, "_turn_state", None)


def _turn_move(style, _ev) -> None:
    """The drag's pixels go to the glide (user, 8 November 2026: the view turned by whole-pixel jumps at each mouse
    event, a jagged motion): each tick turns the camera by its share of what is left, in fractions of a pixel."""
    st = _state(style)
    if st["p"] is None:
        style.OnMouseMove()
        return
    x1, y1 = style.GetInteractor().GetEventPosition()
    dx, dy = x1 - st["p"][0], y1 - st["p"][1]
    if not dx and not dy:
        return
    st["p"] = (x1, y1)
    if st["smooth"] <= 0.0:                                             # no glide: at once, as before
        _turn_apply(style, dx, dy)
        return
    st["todo"][0] += dx
    st["todo"][1] += dy
    if not st["timer"].isActive():
        st["t"] = time.perf_counter()
        st["timer"].start()


def _turn_tick(style) -> None:
    st = _state(style)
    if st is None:
        return
    now = time.perf_counter()
    dt, st["t"] = now - st["t"], now
    todo = st["todo"]
    k = 1.0 - math.exp(-max(dt, 1e-4) / st["smooth"])                  # frame-rate independent share
    if math.hypot(*todo) * (1.0 - k) < TURN_REST_PX:                   # the end of the glide: what is left
        k = 1.0
        st["timer"].stop()
    dx, dy = todo[0] * k, todo[1] * k
    todo[0] -= dx
    todo[1] -= dy
    _turn_apply(style, dx, dy)


def flush_turn(style) -> None:
    """The glide finished at once (test hook: tests/test_sim.py, the turntable's drags)."""
    st = _state(style)
    st["timer"].stop()
    dx, dy = st["todo"]
    st["todo"] = [0.0, 0.0]
    if dx or dy:
        _turn_apply(style, dx, dy)


def _turn_apply(style, dx: float, dy: float) -> None:
    st = _state(style)
    plotter = st["plotter"]
    cam = plotter.renderer.GetActiveCamera()
    f, pos = np.asarray(cam.GetFocalPoint()), np.asarray(cam.GetPosition())
    back = pos - f
    up = np.asarray(cam.GetViewUp())
    z = back / np.linalg.norm(back)
    y = up - (up @ z) * z
    y /= np.linalg.norm(y)
    x = np.cross(y, z)                                                  # screen x right, y up, z to the viewer
    a = np.asarray(st["axis"](), float)
    a = a / np.linalg.norm(a)
    from_pole = math.acos(float(np.clip(z @ a, -1.0, 1.0)))
    tilt = float(np.clip(dy * st["rate"], -from_pole, math.pi - from_pole))   # stops at the poles
    rot = _rotation(a, -dx * st["rate"]) @ _rotation(x, tilt)           # the scene follows the hand
    cam.SetPosition(*(f + rot @ back))
    cam.SetViewUp(*(rot @ y))
    cam.OrthogonalizeViewUp()
    plotter.renderer.ResetCameraClippingRange()
    request_render(plotter)          # (one render per repaint, merged: audit 3, was a synchronous Render() per tick)


def install_turntable(plotter, deg_per_px: float, button: str = "left", axis=lambda: (0.0, 0.0, 1.0),
                      on_click=None):
    """Left-drag (button "right": right-drag) rotation as a turntable (user, 30 October 2026, replaces the virtual
    trackball, whose drags rolled the view away from its centre and whose rate depended on the place of the press): a
    horizontal drag turns the azimuth about axis() (the view's own vertical), a vertical one the elevation about the
    screen's horizontal, stopped at the poles of that axis; deg_per_px everywhere in the view. A level view stays
    level. The camera turns about its focal point (the pivot of lock_pivot). Built on pyvista's own trackball style
    (its capture of the release events and the observers pyvista puts on the style stay valid: install it BEFORE
    adding them); Shift / Ctrl + left drag keep VTK's pan / spin; the wheel, the right button and the interactor's
    observers (clicks) are unchanged.
    button "right" (the scenario tool, user 29 October 2026: the left button already picks and centres): the right
    drag turns the view (no more right-drag zoom: the wheel zooms), a plain left drag does nothing to the camera
    (Shift / Ctrl + left drag still pan / spin). on_click(x, y), button "right": the right button released where it was
    pressed, a click and not a drag (user, 1 November 2026)."""
    from pyvista.plotting.render_window_interactor import InteractorStyleTrackballCamera

    right = button == "right"

    class _Turntable(InteractorStyleTrackballCamera):
        def _press(self, *a):
            iren = self.GetInteractor()
            if iren.GetShiftKey() or iren.GetControlKey():
                super()._press(*a)
                return
            if not right:
                self._start()

        def _release(self, *a):
            st = _state(self)
            if st["p"] is None:
                if not right or st["vtk"]:
                    super()._release(*a)
                return
            if not right:
                self._end()

        def _start(self):
            st = _state(self)
            st["p"] = st["p0"] = self.GetInteractor().GetEventPosition()
            self.StartRotate()

        def _end(self):
            st = _state(self)
            if st["p"] is not None:
                st["p"] = None
                self.EndRotate()
                x, y = self.GetInteractor().GetEventPosition()
                if on_click is not None and math.hypot(x - st["p0"][0], y - st["p0"][1]) <= CLICK_DRAG_PX:
                    on_click(x, y)

    style = _Turntable(plotter.iren)
    timer = QTimer(plotter if isinstance(plotter, QObject) else None)   # (kept in the style's state either way)
    timer.setInterval(TURN_TICK_MS)
    timer.setTimerType(Qt.PreciseTimer)
    timer.timeout.connect(lambda: _turn_tick(style))
    style._turn_state = {"plotter": plotter, "rate": math.radians(deg_per_px), "axis": axis, "p": None, "vtk": True,
                         "smooth": TURN_SMOOTH_S, "todo": [0.0, 0.0], "timer": timer, "t": 0.0}
    if right:
        # observers on the style's right-button events replace VTK's own (the right-drag zoom)
        style.add_observer("RightButtonPressEvent", lambda *_a: style._start())
        style.add_observer("RightButtonReleaseEvent", lambda *_a: style._end())
    style.add_observer("MouseMoveEvent", _turn_move)
    style.SetMouseWheelMotionFactor(WHEEL_FACTOR)      # (the wheel's zoom per notch: user, 11 December 2026)
    plotter.iren.style = style
    return style


def lock_pivot(plotter) -> None:
    """Keep the scene centred: the camera always turns about plotter._pivot (the scene centre set by
    set_default_camera, or by the view's own framing). VTK turns about the focal point, which shift + left-button pan
    moves off-centre; before every render a drifted camera is translated back so its focal point is the pivot
    again -- orientation and distance unchanged, so rotation and zoom work and that pan has no effect.

    A middle-button pan is the deliberate exception, for manually recentring on a mission's approximate
    barycentre: recentre() is suspended for as long as the middle button is held (plotter._panning), so VTK's own
    pan runs unopposed, and on release the pivot jumps to wherever the pan left the focal point -- later
    rotations then turn about that new point."""
    renderer = plotter.renderer
    plotter._panning = False

    def recentre(*_args) -> None:
        if getattr(plotter, "_panning", False):
            return
        pivot = getattr(plotter, "_pivot", None)
        if pivot is None:
            return
        cam = renderer.GetActiveCamera()
        off = np.asarray(pivot) - np.asarray(cam.GetFocalPoint())
        if np.abs(off).max() <= 1e-9 * max(1.0, cam.GetDistance()):
            return
        cam.SetFocalPoint(*pivot)
        cam.SetPosition(*(np.asarray(cam.GetPosition()) + off))
        renderer.ResetCameraClippingRange()

    def start_pan(*_args) -> None:
        plotter._panning = True

    def end_pan(*_args) -> None:
        plotter._panning = False
        plotter._pivot = tuple(renderer.GetActiveCamera().GetFocalPoint())

    render_hub(plotter).add(recentre, window=True)
    plotter.iren.add_observer("MiddleButtonPressEvent", start_pan)
    # Not MiddleButtonReleaseEvent: any extra observer on that specific event -- on the interactor (silently
    # swallowed, the same wall pyvista hits for Left/Right, see add_observer()'s source) or on the interactor
    # style (fires, but then blocks the style's own internal EndPan(), leaving its state stuck mid-pan and
    # every later rotation/zoom dead) -- breaks one or the other. EndInteractionEvent is the style's own
    # generic "an interaction just ended" signal (rotate, zoom or pan): observing it is the documented,
    # unintrusive way to react to the end of any of them, so it does not fight VTK's own bookkeeping; the
    # plotter._panning check is almost redundant here (a rotate/zoom leaves the focal point where it was, so
    # re-syncing the pivot to it then is a harmless no-op), kept only to skip that pointless resync.
    plotter.iren.add_observer("EndInteractionEvent", lambda *a: end_pan() if plotter._panning else None)
