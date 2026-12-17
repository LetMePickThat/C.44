"""The camera: clipping and logarithmic depth, the FPS counter and frame timing, zoom bounds, camera moves, centre / follow, home and recentre.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
import time
from typing import Optional
import numpy as np
import pyvista as pv
from PyQt5.QtCore import QTimer
from ui.common import camera_util as cu, view3d as v3
from truth import ephemeris as eph, geometry as sgeo, scenario as scn
from ui.common.simview.constants import (
    BODY_NAMES, CENTRAL, CLIP_EVERY, FARTHEST_APHELION_KM, FOLLOW_MIN_KM, FPS_FONT, FPS_SHOWN, LINK_SEL,
    LOG_DEPTH_GLSL, MAX_VIEW_MARGIN, MIN_CAMERA_KM, MUTED_COLOR, NEAR_FRAC, OWNSHIP, TRACK_SEL,
)
from ui.common.simview.util import _rows_at
from ui.common.simview.celestial import _place_limb


class CameraMixin:
    """SimView's camera ctl methods (see the module's docstring)."""

    def _clip(self) -> None:
        """Before every render: the near plane at NEAR_FRAC of the camera's distance to its focal point (at least),
        the far one as VTK computes it (the Sun at 1 AU stays drawn). With the camera inside the scene's bounds (the
        rings all around) VTK put the near plane at NEAR_TOL x far, almost on the camera, and the depth test lost
        all precision: the rings and lines showed through the hull (user, 29 October 2026)."""
        ren = self.plotter.renderer
        cam = ren.GetActiveCamera()
        self._log_depth()
        when, age = self._clip_state
        if cam.GetMTime() == when and age < CLIP_EVERY:    # (the camera still: VTK's walk through 176 actors, 4 ms)
            self._clip_state = (when, age + 1)
            return
        self._in_camera = True                        # a clipping change only: no zoom bound, no ring update
        try:
            ren.ResetCameraClippingRange()
            near, far = cam.GetClippingRange()
            near = max(near, NEAR_FRAC * cam.GetDistance())
            cam.SetClippingRange(near, max(far, 1.01 * near))
        finally:
            self._in_camera = False
        self._clip_state = (cam.GetMTime(), 0)

    def _log_depth(self) -> None:
        """Every actor of the scene writes a logarithmic depth (LOG_DEPTH_*): a relative precision of 3e-6 at any
        distance. All of them or none: two depth laws do not compare. Only the actors new since the last render."""
        ren = self.plotter.renderer
        stamp = ren.GetViewProps().GetMTime()
        if stamp == getattr(self, "_depth_stamp", None):
            return
        self._depth_stamp = stamp
        actors = ren.GetActors()
        actors.InitTraversal()
        for _ in range(actors.GetNumberOfItems()):
            a = actors.GetNextActor()
            sp = a.GetShaderProperty()
            if sp.GetNumberOfShaderReplacements() == 0:
                if a.GetProperty().GetRenderPointsAsSpheres():    # (after VTK's own: its spheres' normals are there)
                    sp.AddFragmentShaderReplacement("//VTK::Coincident::Impl", False,
                                                    "//VTK::Coincident::Impl\n" + LOG_DEPTH_GLSL, False)
                else:
                    sp.AddFragmentShaderReplacement("//VTK::Depth::Impl", True, LOG_DEPTH_GLSL, False)

    def _add_fps(self) -> None:
        """The frame-rate counter: a text at the view's top right corner."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        a = vtkTextActor()
        a.SetInput("- fps")
        tp = a.GetTextProperty()
        tp.SetFontSize(FPS_FONT)
        tp.SetColor(*pv.Color(MUTED_COLOR).float_rgb)
        tp.SetJustificationToRight()
        tp.SetVerticalJustificationToTop()
        a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        a.GetPositionCoordinate().SetValue(0.99, 0.985)
        a.PickableOff()
        a.SetVisibility(FPS_SHOWN[0])                  # (off by default, Tools > FPS counter: user 13 Dec 2026)
        self.plotter.renderer.AddViewProp(a)
        self._fps_actor = a

    def set_fps_visible(self, on: bool) -> None:
        """Tools > FPS counter (ui/theme/chrome)."""
        if getattr(self, "_fps_actor", None) is not None:
            self._fps_actor.SetVisibility(bool(on))
            self._render()

    def _perf(self):
        """R5m-e: the player's perf log while the radar runs, else None (nothing timed)."""
        return self.radar.perf if self._radar_active() else None

    def _perf_render(self, start: bool) -> None:
        log = self._perf()
        if log is None:
            return
        if start:
            self._render_t = (time.perf_counter(), time.thread_time())
        elif self._render_t is not None:
            w, c = self._render_t
            log.add("view.render", time.perf_counter() - w, time.thread_time() - c)
            self._render_t = None

    def _fps_tick(self) -> None:
        """Before each render: the renders per second over the last second ("-" with fewer than two: an idle view
        draws only when something changes)."""
        now = time.perf_counter()
        ts = [t for t in self._fps_times if now - t <= 1.0] + [now]
        self._fps_times = ts
        a = getattr(self, "_fps_actor", None)
        if a is not None:
            a.SetInput(f"{(len(ts) - 1) / (ts[-1] - ts[0]):.0f} fps" if len(ts) >= 2 and ts[-1] > ts[0] else "- fps")

    def _max_camera_distance(self) -> Optional[float]:
        """Camera distance at which the half-height of the view (its smaller size on a landscape screen: the bound is
        then reached in every direction, user 29 October 2026) stands for _max_view_km()."""
        if self.truth is None:
            return None
        cam = self.plotter.camera
        w, h = self.plotter.ren_win.GetSize()
        k = math.tan(math.radians(0.5 * cam.GetViewAngle())) * min(w / max(h, 1), 1.0)
        return self._max_view_km() / k if k > 0 else None

    def _max_view_km(self) -> float:
        """The farthest zoom out (user, 30 October 2026: the whole solar system, not much more): MAX_VIEW_MARGIN x
        (the focal point to the Sun + the farthest aphelion, Pluto's), km of half-height."""
        T = eph.centuries_tt(scn.epoch(self.sc), self.t)
        sun = eph.sun_icrf_km(T) - eph.body_icrf_km(self.truth.body.name, T)          # from the central body
        if self._global():
            focal = np.asarray(self.plotter.camera.GetFocalPoint())
            to_sun = float(np.linalg.norm(sun - focal))
        else:
            to_sun = float(np.linalg.norm(sun))                 # (the ship view: about the ship)
        return MAX_VIEW_MARGIN * (to_sun + FARTHEST_APHELION_KM)

    def _min_camera_distance(self) -> Optional[float]:
        """The nearest zoom in: MIN_CAMERA_KM from the focal point, whatever it is (user, 30 October 2026)."""
        return None if self.truth is None else MIN_CAMERA_KM

    def _on_camera(self) -> None:
        """Every camera change (wheel, buttons, follow): the zoom out held at _max_view_km(), then the range rings."""
        if getattr(self, "_in_camera", False):
            return
        self._in_camera = True
        try:
            cam = self.plotter.camera
            d_max, d_min = self._max_camera_distance(), self._min_camera_distance()
            d = cam.GetDistance()
            target = d_max if (d_max is not None and d > d_max) else d_min if (d_min is not None and d < d_min) else None
            if target is not None:
                f = np.asarray(cam.GetFocalPoint())
                u = np.asarray(cam.GetPosition()) - f
                cam.SetPosition(*(f + u / np.linalg.norm(u) * target))
                self.plotter.renderer.ResetCameraClippingRange()
        finally:
            self._in_camera = False
        self._place_symbols()                         # SYMBOL_PX on screen whatever the camera does
        self._place_scaled()                          # the axes and noses too (user)
        self.node.place()                             # the manoeuvre node too
        if self.truth is not None and self._global():
            self._draw_markers()                      # the events' labels grouped again as the zoom changes
        for name in list(getattr(self, "_screen_src", {})):   # dashes and arrowheads constant on screen
            self._draw_screen(name)
        if self._proj_src is not None:
            self._draw_proj_pts()
        for act, c, rad in getattr(self, "_limbs", []):   # the Sun's limb disc in front of it, from the camera
            if act.GetVisibility():
                _place_limb(self.plotter, act, c, rad)
        if self.truth is not None:
            self._planet_marks()                      # (a planet's dot or sphere, as the zoom makes it)
        self._update_rings()
        mt = getattr(self, "_mt_input", None)         # the multitracks formed again when the zoom changes them
        if mt is not None and self.truth is not None and not self._playing:
            if self._mt_signature(mt[0], self._multitracks(*mt)) != getattr(self, "_mt_sig", ()):
                self._redraw_soon()

    def _redraw_soon(self) -> None:
        """One frame drawn after the camera event (not within it)."""
        if not getattr(self, "_redraw_pending", False):
            self._redraw_pending = True

            def go():
                self._redraw_pending = False
                if self.truth is not None and not self._playing and not getattr(self.plotter, "_closed", False):
                    self._draw_frame()                # (not once the view is closed: its window is gone)
            QTimer.singleShot(0, go)

    def zoom(self, f: float) -> None:
        """Move the camera toward its focal point by f (as the wheel; the triad keeps its size on screen)."""
        self.plotter.camera.Dolly(f)
        self.plotter.renderer.ResetCameraClippingRange()
        if not self._playing:
            self._draw_frame()

    def _target(self) -> Optional[np.ndarray]:
        """Position (view coordinates) of the body the view is centred on at t; None: the default centre."""
        name = self.centre
        if self.truth is None or name in ("", CENTRAL):
            return None
        if name.startswith(LINK_SEL):                 # a data-link object: where it is drawn this frame (UL-INFO)
            return getattr(self, "_link_pts", {}).get(name)
        if name.startswith(TRACK_SEL):                # a radar track: its estimate as drawn this frame (_draw_tracks
            return getattr(self, "_track_pts", {}).get(name)     # runs before the centring); gone: none
        if not self._global():
            return np.zeros(3) if name == OWNSHIP else getattr(self, "_screen_pts", {}).get(name)
        if name in BODY_NAMES:
            return self._bodies_at()[BODY_NAMES[name]]
        i = 0 if name == OWNSHIP else (self.truth.row(name) if name in self.truth.ids else None)
        if i is None:
            return None
        r = _rows_at(self.truth, self.t, [i])[0][0]   # (the body followed alone)
        return r if np.isfinite(r[0]) else None

    def _on_vessel(self) -> bool:
        """The view is centred on a vessel (OWNSHIP or an object; the ship view's default centre is the ship), not
        on the central body, the Earth, the Moon or the Sun."""
        if self.centre in ("", CENTRAL):
            return not self._global()
        return self.centre not in BODY_NAMES

    def _apply_centre(self, reframe: bool = False, notify: bool = True) -> bool:
        """Centre the camera on the chosen body (reframe: also a distance framing what is around it), or back to the
        default view of the central body / the ship. Its three camera changes count for one (_on_camera), none with
        notify False (the frame drawn after it follows the camera), none either when the follow left the camera where
        it was (the ship view centred on OWNSHIP: _on_camera ran mid-frame for nothing). True when _on_camera ran."""
        if self.truth is None:
            return False
        p = self.plotter
        cam = p.camera
        tgt = self._target()
        if tgt is None or reframe:                    # (a new centre or the default one: no pan kept)
            self._pan_off, self._follow_pivot = np.zeros(3), None
        if tgt is not None and not reframe and getattr(p, "_panning", False):
            return False                              # (a middle-button pan held: the follow waits for its end)
        if tgt is None:
            if reframe:
                if self._global():
                    p.camera.up = tuple(self._turn_axis())
                    p.reset_camera(render=False, bounds=getattr(self, "_home", None))
                    p._pivot = (0.0, 0.0, 0.0)
                else:
                    self._ship_home()
                self._hub.now()
            return False
        before = (cam.GetPosition(), cam.GetFocalPoint())
        self._in_camera = True
        try:
            self._centre_camera(tgt, reframe)
        finally:                                      # (an error here left every camera reaction off before)
            self._in_camera = False
        ran = bool(reframe or (notify and (cam.GetPosition(), cam.GetFocalPoint()) != before))
        if ran:
            self._on_camera()
        if reframe:
            self._hub.now()
        return ran

    def _centre_camera(self, tgt: np.ndarray, reframe: bool) -> None:
        """_apply_centre's camera moves: framed on tgt (reframe), or following it at the same offset."""
        p = self.plotter
        cam = p.camera
        if reframe:
            view = np.asarray(cam.GetPosition()) - np.asarray(cam.GetFocalPoint())
            view = view / max(np.linalg.norm(view), 1e-12)
            if self._global() and self.centre in BODY_NAMES:
                dist = 4.0 * self._body_radius(BODY_NAMES[self.centre])
            elif self._global():
                r, _ = sgeo.states_at(self.truth, self.t)
                d = np.linalg.norm(r - tgt, axis=1)
                d = d[np.isfinite(d) & (d > 1e-9)]
                span = float(np.clip(d.max() if d.size else 0.0, FOLLOW_MIN_KM, 4.0 * self.truth.body.radius_km))
                dist = 4.0 * span
            else:
                dist = max(1.0, 0.3 * float(np.linalg.norm(tgt))) if np.linalg.norm(tgt) > 0 else 0.3 * self._r_far
            cam.SetFocalPoint(*tgt)
            cam.SetPosition(*(tgt + dist * view))
        else:                                          # follow: the camera keeps its offset from the body
            # a middle-button pan (user, 14 December 2026: in the global view too, as in the other views): its end
            # moved the pivot (scene_view.lock_pivot) off the one set here last; that shift is kept as an offset
            # from the body, which the view then follows (Recenter view or a new centre: back to the body)
            last = getattr(self, "_follow_pivot", None)
            if last is not None and tuple(p._pivot) != last:
                self._pan_off = getattr(self, "_pan_off", np.zeros(3)) + (np.asarray(p._pivot) - np.asarray(last))
            tgt = tgt + getattr(self, "_pan_off", np.zeros(3))
            off = tgt - np.asarray(cam.GetFocalPoint())
            cam.SetFocalPoint(*tgt)
            cam.SetPosition(*(np.asarray(cam.GetPosition()) + off))
        p._pivot = tuple(tgt)
        self._follow_pivot = p._pivot
        p.renderer.ResetCameraClippingRange()

    def _ship_home(self) -> None:
        """Default camera of the ship view: the iso view, out to the farthest object of the run (km)."""
        p = self.plotter
        cu.set_default_camera(p)
        k = self._r_far / 1.2
        # the camera aims at the ship's centre, the centre of the range rings and the pivot of the rotations (the
        # mission-preparation default aims 0.12 above it: the rings moved as the view turned, user 29 October 2026)
        pos = (np.asarray(p.camera.position) - np.asarray(p.camera.focal_point)) * k
        if self.truth is not None:
            # the default camera on the side away from the central body (else it may stand inside it: celestial
            # objects drawn)
            r, _ = _rows_at(self.truth, self.t, [0])
            dc = -(r[0] / np.linalg.norm(r[0])) @ self._view_axes(self.t)
            if pos @ dc > 0.0:
                pos = pos - 2.0 * (pos @ dc) * dc
            if self._orbital():                        # from the zenith, 0 deg (prograde) up on screen (user)
                pos = np.array([0.0, 0.0, float(np.linalg.norm(pos))])
                p.camera.up = (1.0, 0.0, 0.0)
        p.camera.focal_point = (0.0, 0.0, 0.0)
        p.camera.position = tuple(pos)
        p._pivot = (0.0, 0.0, 0.0)
        p.renderer.ResetCameraClippingRange()

    def recentre(self) -> None:
        """Back to the view's centre (button "Recenter view"). Global view: the body double-clicked, else the central
        body, the zoom and the direction of view kept (undoes a pan); and the view realigned with the reference
        plane, the equatorial plane of the central body (user, 29 October 2026): its roll undone, the body's north
        pole up on screen. Ship view (user, 30 October 2026): back to the view at start, on the ship (_ship_home).
        Orbital view (user, 30 October 2026): on the ship, from the zenith, 0 deg up and 90 deg to the right (as
        _ship_home), the zoom kept."""
        if self.truth is None:
            return
        cam = self.plotter.camera
        v3.reset_view_angle(cam)                      # (a field of view widened before: back to its value)
        if self._orbital():
            self.centre = CENTRAL
            dist = cam.GetDistance()
            cam.SetFocalPoint(0.0, 0.0, 0.0)
            cam.SetPosition(0.0, 0.0, dist)
            cam.SetViewUp(1.0, 0.0, 0.0)
            self.plotter._pivot = (0.0, 0.0, 0.0)
            self.plotter.renderer.ResetCameraClippingRange()
            self._render()
            return
        if not self._global():
            self.centre = CENTRAL
            self._ship_home()
            self._render()
            return
        tgt = self._target()
        tgt = np.zeros(3) if tgt is None else np.asarray(tgt, float)
        off = tgt - np.asarray(cam.GetFocalPoint())
        cam.SetFocalPoint(*tgt)
        cam.SetPosition(*(np.asarray(cam.GetPosition()) + off))
        pole = self.truth.body.equator()[:, 2]                       # up: the pole of the body's rotation sense
        fwd =np.asarray(cam.GetDirectionOfProjection(), float)
        if self._on_vessel():
            # centred on a vessel (user, 29 October 2026): the camera parallel to the equatorial plane of the body
            # it orbits, looking level at it (the heading kept), the pole up
            flat = fwd - (fwd @ pole) * pole
            if np.linalg.norm(flat) < 1e-6:                          # looking along the pole: any level heading
                flat = np.cross(pole, [1.0, 0.0, 0.0] if abs(pole[0]) < 0.9 else [0.0, 1.0, 0.0])
            fwd = flat / np.linalg.norm(flat)
            cam.SetPosition(*(tgt - cam.GetDistance() * fwd))
        up = pole - (pole @ fwd) * fwd                               # the pole, square to the line of sight
        if np.linalg.norm(up) < 1e-6:                                # looking along the normal: keep the heading
            up = np.asarray(cam.GetViewUp(), float)
        cam.SetViewUp(*(up / np.linalg.norm(up)))
        self.plotter._pivot = tuple(tgt)
        self._pan_off, self._follow_pivot = np.zeros(3), self.plotter._pivot   # (the pan undone)
        self.plotter.renderer.ResetCameraClippingRange()
        self._render()
