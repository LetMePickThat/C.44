#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIEW3D -- Radar Suite's 3D view (step G2, user 10 December 2026, values 1-8 [D]), new, shared by the three layers (one
instance per layer, built at the layer's first entry). It computes no position: it shows what the simulator gives
(value 4) -- the flight plan's run (sim/engine journal) when it exists for this very scenario, else the simulator's
preview (sim/preview, computed in a thread: the window stays fluid).
  shown       the central body (a textured sphere, its pole and equator from sim/scenario.equator_axes; no prime
              meridian in [sim.bodies]: the texture's longitude origin is the equator's ascending node), the ship and
              its axes (X red, Y green, Z blue: its attitude), the other rows as markers of a fixed size on screen with
              their names, the trajectories as lines (value 2; real distances, value 7)
  views       "world": centred on the central body, ICRF axes; "ship": centred on the ship, its axes (value 3) -- the
              same ICRF geometry under one transform per frame
  time        a slider, play / pause, x1 to x100 (value 5)
  mouse       left: rotate about the view's centre, wheel: zoom, right: pan (value 6)
"""
from __future__ import annotations

import math
import os
import time
from typing import Optional

import numpy as np
from PyQt5.QtCore import QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QSlider, QToolButton, QVBoxLayout, QWidget)

from .app import APP_DIR

TEXTURES = os.path.join(APP_DIR, "assets", "textures")
TEXTURE_ATTRIBUTIONS = ("Creative Commons Attribution 4.0 International", "NASA")   # (the textures of assets/)
SPEEDS = (1, 2, 5, 10, 20, 50, 100)                    # value 5: x1 to x100
FRAME_MS = 33                                          # the play's frame period (about 30 frames/s)
SLIDER_STEPS_PER_S = 10                                # the time slider's resolution: 0.1 s
MARKER_PX = 9                                          # value 7: a row's marker, fixed size on screen
SHIP_COLOUR, ROW_COLOUR, PATH_COLOUR = "#FFD24A", "#7FD3FF", "#5A7FA6"
AXES_SHARE = 0.08                                      # the ship's axes: this share of the camera's distance
BACKGROUND = "#0B0F17"


class _Loader(QThread):
    """The truth of a scenario: its flight plan's run when on disk (exact), else the preview (approximate)."""
    done = pyqtSignal(int, object, str)                 # generation, Truth (or None), source label / error
    failed = pyqtSignal(int, str)

    def __init__(self, gen: int, sc: dict):
        super().__init__()
        self.gen, self.sc = gen, sc

    def run(self) -> None:
        try:
            from sim import document as sd
            from sim import engine
            npz = engine.journal_paths(sd.flight_plan_path(self.sc))[0]
            if os.path.exists(npz):
                _sc, truth, _g, _nav, _meta = engine.load_journal(npz)
                self.done.emit(self.gen, truth, "flight plan run")
                return
            from sim import preview
            self.done.emit(self.gen, preview.preview(self.sc), "preview (approximate)")
        except Exception as exc:  # noqa: BLE001 -- said in the view's bar, the window kept
            self.failed.emit(self.gen, f"{type(exc).__name__}: {exc}")


def _body_mesh(name: str, radius_km: float, axes: np.ndarray):
    """A lat-lon sphere with texture coordinates (equirectangular), turned into ICRF by the body's equator axes."""
    import pyvista as pv
    lon = np.radians(np.linspace(-180.0, 180.0, 181))
    lat = np.radians(np.linspace(-90.0, 90.0, 91))
    LON, LAT = np.meshgrid(lon, lat, indexing="ij")
    p = np.stack([np.cos(LAT) * np.cos(LON), np.cos(LAT) * np.sin(LON), np.sin(LAT)], axis=-1) * radius_km
    p = p @ axes.T                                      # (body equatorial -> ICRF: columns of axes)
    grid = pv.StructuredGrid(p[..., 0], p[..., 1], p[..., 2])
    uv = np.stack([(np.degrees(LON) + 180.0) / 360.0, (np.degrees(LAT) + 90.0) / 180.0], axis=-1)
    grid.active_texture_coordinates = uv.reshape(-1, 2, order="F").astype(np.float32)
    return grid.extract_surface(algorithm="dataset_surface")


class View3D(QWidget):
    """The view and its time bar; set_scenario(sc) loads its truth (thread), the play runs on a timer."""
    status = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        from pyvistaqt import QtInteractor
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.plotter = QtInteractor(self)
        self.plotter.set_background(BACKGROUND)
        self.plotter.enable_trackball_style()
        self._mouse()
        lay.addWidget(self.plotter.interactor, 1)
        lay.addWidget(self._time_bar())
        self.truth = None
        self.sc: Optional[dict] = None
        self.source = ""
        self.view = "world"
        self.t = 0.0
        self.speed = 1
        self._gen = 0
        self._loader: Optional[_Loader] = None
        self._actors = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._last = None
        self._show_empty("No scenario")

    # ------------------------------------------------------------------------------------------------ controls
    def _mouse(self) -> None:
        """Value 6: right button pans (VTK's trackball zooms with it); left rotates, the wheel zooms."""
        style = self.plotter.iren.interactor.GetInteractorStyle()
        style.AddObserver("RightButtonPressEvent", lambda o, e: o.StartPan())
        style.AddObserver("RightButtonReleaseEvent", lambda o, e: o.EndPan())
        self._style = style

    def _time_bar(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet("background: #1b2130; color: #d8dde6")
        h = QHBoxLayout(bar)
        h.setContentsMargins(8, 4, 8, 4)
        self.b_play = QToolButton()
        self.b_play.setText("▶")
        self.b_play.setToolTip("Play / pause (Space)")
        self.b_play.setShortcut(Qt.Key_Space)
        self.b_play.clicked.connect(self.toggle_play)
        h.addWidget(self.b_play)
        self.speed_box = QComboBox()
        for s in SPEEDS:
            self.speed_box.addItem(f"x{s}", s)
        self.speed_box.currentIndexChanged.connect(lambda i: setattr(self, "speed", SPEEDS[i]))
        h.addWidget(self.speed_box)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self._on_slider)
        h.addWidget(self.slider, 1)
        self.t_label = QLabel()
        self.t_label.setMinimumWidth(150)
        h.addWidget(self.t_label)
        self.view_box = QComboBox()
        self.view_box.addItem("World view", "world")
        self.view_box.addItem("Ship view", "ship")
        self.view_box.setToolTip("World: centred on the central body, ICRF axes. Ship: centred on the ship, its axes.")
        self.view_box.currentIndexChanged.connect(lambda i: self.set_view(self.view_box.itemData(i)))
        h.addWidget(self.view_box)
        self.src_label = QLabel()
        self.src_label.setStyleSheet("color: #9aa4b5")
        h.addWidget(self.src_label)
        return bar

    def toggle_play(self) -> None:
        if self.truth is None:
            return
        if self._timer.isActive():
            self._timer.stop()
            self.b_play.setText("▶")
        else:
            if self.t >= self.duration() - 1e-9:
                self.t = 0.0
            self._last = time.perf_counter()
            self._timer.start(FRAME_MS)
            self.b_play.setText("⏸")

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = (now - self._last) * self.speed
        self._last = now
        t = min(self.t + dt, self.duration())
        self.set_time(t)
        if t >= self.duration():
            self.toggle_play()

    def _on_slider(self, v: int) -> None:
        if not self._timer.isActive():
            self.set_time(v / SLIDER_STEPS_PER_S, from_slider=True)

    def duration(self) -> float:
        if self.truth is None:
            return 0.0
        d = float((self.sc or {}).get("meta", {}).get("duration_s", self.truth.t_s[-1]))
        return min(d, float(self.truth.t_s[-1]))

    # ------------------------------------------------------------------------------------------------ data
    def set_scenario(self, sc: Optional[dict]) -> None:
        """The scenario shown: its truth loaded in a thread (the previous load, if any, ignored when it ends)."""
        self._gen += 1
        self.sc = sc
        if self._timer.isActive():
            self.toggle_play()
        if sc is None:
            self.truth = None
            self._show_empty("No scenario")
            return
        self._show_empty("Computing the scenario's preview...")
        self.src_label.setText("computing...")
        loader = _Loader(self._gen, sc)
        loader.done.connect(self._loaded)
        loader.failed.connect(self._failed)
        loader.finished.connect(loader.deleteLater)
        self._loader = loader
        loader.start()

    def _failed(self, gen: int, msg: str) -> None:
        if gen == self._gen:
            self.truth = None
            self._show_empty(f"The scenario cannot be shown: {msg}")
            self.src_label.setText("")

    def _loaded(self, gen: int, truth, source: str) -> None:
        if gen != self._gen:
            return                                       # (a scenario changed since: its own load follows)
        self.truth, self.source = truth, source
        self.src_label.setText(source)
        self.slider.blockSignals(True)
        self.slider.setRange(0, int(round(self.duration() * SLIDER_STEPS_PER_S)))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self._build()
        self.t = -1.0
        self.set_time(0.0)
        self._frame_camera()
        self.status.emit(f"3D view: {source}, {len(truth.ids)} row(s), {self.duration():g} s")

    # ------------------------------------------------------------------------------------------------ scene
    def _show_empty(self, text: str) -> None:
        p = self.plotter
        p.clear()
        self._actors = []
        p.add_text(text, position="upper_left", font_size=10, color="#9aa4b5", name="msg")
        p.render()

    def _build(self) -> None:
        """The scene in ICRF once: the body, the trajectories, the markers and the ship's axes (updated per frame)."""
        import pyvista as pv
        from sim import scenario as scn
        p = self.plotter
        p.clear()
        tr = self.truth
        body = tr.body
        tex_path = os.path.join(TEXTURES, f"{body.name}.jpg")
        mesh = _body_mesh(body.name, body.radius_km, scn.equator_axes(body.name))
        if os.path.exists(tex_path):
            self._body = p.add_mesh(mesh, texture=pv.read_texture(tex_path), smooth_shading=True, name="body")
        else:
            self._body = p.add_mesh(mesh, color="#8a8a8a", smooth_shading=True, name="body")
        self._paths = []
        ex = np.isfinite(tr.r_km[..., 0])
        for j, oid in enumerate(tr.ids):
            pts = tr.r_km[ex[:, j], j]
            if len(pts) < 2:
                continue
            line = pv.lines_from_points(pts)
            a = p.add_mesh(line, color=SHIP_COLOUR if j == 0 else PATH_COLOUR, line_width=1.5 if j == 0 else 1.0,
                           opacity=0.9 if j == 0 else 0.6, name=f"path_{j}")
            self._paths.append(a)
        import vtk
        n = len(tr.ids)
        self._pts = pv.PolyData(np.zeros((n, 3)))
        self._rgba = np.array([[255, 210, 74, 255]] + [[127, 211, 255, 255]] * (n - 1), dtype=np.uint8)
        self._pts["colour"] = self._rgba.copy()
        self._markers = p.add_mesh(self._pts, scalars="colour", rgba=True, point_size=MARKER_PX,
                                   render_points_as_spheres=True, name="markers")
        self._labels = []
        for oid in tr.ids:                                  # (3D billboards: placed in the view's frame per frame)
            lab = vtk.vtkBillboardTextActor3D()
            lab.SetInput(f"  {oid}")
            tp = lab.GetTextProperty()
            tp.SetFontSize(13)
            tp.SetColor(0.85, 0.87, 0.90)
            tp.SetJustificationToLeft()
            tp.SetVerticalJustificationToCentered()
            p.renderer.AddActor(lab)
            self._labels.append(lab)
        self._axes = []
        for k, c in enumerate(("#E74C3C", "#2ECC71", "#3498DB")):
            seg = pv.Line((0, 0, 0), (1, 0, 0))
            self._axes.append((seg, p.add_mesh(seg, color=c, line_width=3, name=f"axis_{k}")))
        self._world_actors = [self._body] + self._paths          # (ICRF geometry under the view's matrix)
        p.add_axes(interactive=False)

    def set_view(self, view: str) -> None:
        if view != self.view:
            self.view = view
            if self.truth is not None:
                self.set_time(self.t, force=True)
                self._frame_camera()

    def _transform(self, r_ship: np.ndarray, m: np.ndarray) -> np.ndarray:
        """4x4 ICRF -> the view's frame: identity (world), or the ship at the origin in its axes (ship)."""
        T = np.eye(4)
        if self.view == "ship":
            T[:3, :3] = m.T
            T[:3, 3] = -m.T @ r_ship
        return T

    def set_time(self, t: float, from_slider: bool = False, force: bool = False) -> None:
        """The frame at t: the markers, the ship's axes, the view's transform, the time line."""
        if self.truth is None or (abs(t - self.t) < 1e-9 and not force):
            return
        import vtk
        from sim import geometry as sg
        self.t = t
        tr = self.truth
        r, _v = sg.states_at(tr, t)
        m = sg._ship_m(tr, t)
        T = self._transform(r[0], m)
        ok = np.isfinite(r[:, 0])
        to_view = lambda x: x @ T[:3, :3].T + T[:3, 3]          # noqa: E731 -- ICRF -> the view's frame
        pts = to_view(np.where(ok[:, None], r, r[0]))          # (a row not existing at t: on the ship, unseen)
        self._pts.points = pts
        rgba = self._rgba.copy()
        rgba[~ok, 3] = 0
        self._pts["colour"] = rgba
        for lab, q, on in zip(self._labels, pts, ok):
            lab.SetPosition(*q)
            lab.SetVisibility(bool(on))
        cam_d = self.plotter.camera.distance if self.plotter.camera is not None else 1000.0
        L = AXES_SHARE * cam_d
        for k, (seg, _a) in enumerate(self._axes):
            seg.points = to_view(np.array([r[0], r[0] + L * m[:, k]]))
        vm = vtk.vtkMatrix4x4()
        for i in range(4):
            for j in range(4):
                vm.SetElement(i, j, T[i, j])
        for a in self._world_actors:
            a.SetUserMatrix(vm)
        if not from_slider:
            self.slider.blockSignals(True)
            self.slider.setValue(int(round(t * SLIDER_STEPS_PER_S)))
            self.slider.blockSignals(False)
        self.t_label.setText(f"t = {t:8.1f} s / {self.duration():g} s")
        self.plotter.renderer.ResetCameraClippingRange()
        self.plotter.render()

    def _frame_camera(self) -> None:
        """World: the body and every path in view; ship: the rows around the ship at t (10 km at least)."""
        tr = self.truth
        p = self.plotter
        if self.view == "world":
            r = tr.r_km[np.isfinite(tr.r_km[..., 0])]
            ext = max(tr.body.radius_km, float(np.max(np.linalg.norm(r, axis=1))) if len(r) else 0.0)
            focus, dist = np.zeros(3), 3.0 * ext
            up = (0.0, 0.0, 1.0)
            pos = focus + dist * np.array([1.0, -1.0, 0.6]) / np.linalg.norm([1.0, -1.0, 0.6])
        else:
            from sim import geometry as sg
            rr, _v = sg.states_at(tr, self.t)
            rel = rr[np.isfinite(rr[:, 0])] - rr[0]
            ext = max(10.0, float(np.max(np.linalg.norm(rel, axis=1))) if len(rel) else 10.0)
            focus, dist = np.zeros(3), 2.5 * ext
            up = (0.0, 0.0, 1.0)
            pos = np.array([-dist, -0.4 * dist, 0.5 * dist])
        p.camera_position = [tuple(pos), tuple(focus), up]
        p.reset_camera_clipping_range()
        self.set_time(self.t, force=True)

    def close_view(self) -> None:
        self._timer.stop()
        self._gen += 1
        try:
            self.plotter.close()
        except Exception:  # noqa: BLE001
            pass
