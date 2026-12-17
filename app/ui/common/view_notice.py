#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
The 3D view's centre notice (user, 13 December 2026): a grey frame at the view's centre, of one size whatever it
says,
  wait   WAITING FOR MISSION FILE (no scenario: no skybox, the view black);
  busy   the state of the loading (propagation, radar preparation) and its progress bar, until the radar is ready;
  off    nothing.
Drawn with VTK 2D actors (a Qt widget does not show over the native 3D window); placed again at each render, so it
stays centred when the view is resized. And the view's axes marker in the UI's look, in the bottom left corner.
"""
from __future__ import annotations

from typing import Optional

import pyvista as pv

from ui.common import camera_util as cu
from ui.theme import tokens as T

WIDTH_CHARS = 44            # the frame's width in characters of the notice's font (the widest state line)
CHAR_W = 0.62               # a character's width / the font size (the view's monospaced font)
PAD_PX = 12                 # inside the frame
BAR_H_PX = 8                # the progress bar's height
AXES_PX = 96                # the axes marker's square, px (bottom left corner of the view)


def _rgb(colour: str) -> tuple:
    return pv.Color(colour).float_rgb


class ViewNotice:
    """The centre notice of one view's renderer (module docstring)."""

    def __init__(self, renderer, font_px: int, plotter=None):
        """renderer: the view's main renderer; plotter (given by SimView): its render dispatcher (camera_util.render_hub)
        places the notice before each render, else an observer of the renderer's own (a renderer alone)."""
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D, vtkTextActor
        self.ren = renderer
        self.font_px = int(font_px)
        self.mode = "wait"
        self.text = ""
        self.frac = 0.0
        self.w = int(round(WIDTH_CHARS * CHAR_W * self.font_px)) + 2 * PAD_PX
        self.h = 2 * PAD_PX + self.font_px + 10 + BAR_H_PX
        self._size = None

        def poly(n_pts: int, closed_quads: bool):
            pts = vtkPoints()
            pts.SetNumberOfPoints(n_pts)
            pd = vtkPolyData()
            pd.SetPoints(pts)
            cells = vtkCellArray()
            if closed_quads:
                cells.InsertNextCell(4, [0, 1, 2, 3])
                pd.SetPolys(cells)
            else:
                cells.InsertNextCell(5, [0, 1, 2, 3, 0])
                pd.SetLines(cells)
            m = vtkPolyDataMapper2D()
            m.SetInputData(pd)
            a = vtkActor2D()
            a.SetMapper(m)
            a.PickableOff()
            return pts, pd, a

        # the box: a black fill and its 1 px grey frame; the bar: its grey outline and its fill
        self._bg_pts, self._bg_pd, self._bg = poly(4, True)
        self._bg.GetProperty().SetColor(0.0, 0.0, 0.0)
        self._fr_pts, self._fr_pd, self._fr = poly(4, False)
        self._fr.GetProperty().SetColor(*_rgb(T.LINE_2))
        self._bo_pts, self._bo_pd, self._bo = poly(4, False)
        self._bo.GetProperty().SetColor(*_rgb(T.LINE_2))
        self._bf_pts, self._bf_pd, self._bf = poly(4, True)
        self._bf.GetProperty().SetColor(*_rgb(T.SELECT))
        self._txt = vtkTextActor()
        tp = self._txt.GetTextProperty()
        tp.SetFontSize(self.font_px)
        tp.SetColor(*_rgb(T.TEXT_2))
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        self._txt.PickableOff()
        self._actors = (self._bg, self._fr, self._bo, self._bf, self._txt)
        for a in self._actors:
            renderer.AddViewProp(a)
        if plotter is not None:                        # (the one render dispatcher of the view: fix C2 / B2, 17 Dec 2026)
            cu.render_hub(plotter).add(self._place)
        else:
            renderer.AddObserver("StartEvent", lambda *_a: self._place())
        self.set("off")                                # (no file: the pause menu says WAITING FOR MISSION FILE)

    # ------------------------------------------------------------------------------------------------------------
    def set(self, mode: str, text: Optional[str] = None, frac: Optional[float] = None) -> None:
        """The notice's state: wait, busy (text, frac in 0-1; < 0: no bar fill), off."""
        self.mode = mode
        if text is not None:
            self.text = text
        if frac is not None:
            self.frac = frac
        on = mode != "off"
        for a in self._actors:
            a.SetVisibility(on)
        if not on:
            return
        busy = mode == "busy"
        self._bo.SetVisibility(busy)
        self._bf.SetVisibility(busy and self.frac > 0.0)
        line = "WAITING FOR MISSION FILE" if not busy else self.text.upper()
        if len(line) > WIDTH_CHARS:
            line = line[:WIDTH_CHARS - 3] + "..."
        self._txt.SetInput(line)
        self._size = None                              # (placed again at the next render)
        self._place()

    def _place(self) -> None:
        if self.mode == "off":
            return
        size = tuple(self.ren.GetSize())
        key = (size, self.mode, round(self.frac, 3))
        if key == self._size or size[0] <= 0:
            return
        self._size = key
        cx, cy = size[0] // 2, size[1] // 2
        x0, y0 = cx - self.w // 2, cy - self.h // 2
        x1, y1 = x0 + self.w, y0 + self.h
        for pts in (self._bg_pts, self._fr_pts):
            pts.SetPoint(0, x0, y0, 0.0)
            pts.SetPoint(1, x1, y0, 0.0)
            pts.SetPoint(2, x1, y1, 0.0)
            pts.SetPoint(3, x0, y1, 0.0)
        if self.mode == "busy":
            ty = y1 - PAD_PX - self.font_px // 2
            bx0, bx1 = x0 + PAD_PX, x1 - PAD_PX
            by0 = y0 + PAD_PX
            by1 = by0 + BAR_H_PX
            for k, (px, py) in enumerate(((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1))):
                self._bo_pts.SetPoint(k, px, py, 0.0)
            fx = bx0 + 1 + max(0.0, min(1.0, self.frac)) * (bx1 - bx0 - 2)
            for k, (px, py) in enumerate(((bx0 + 1, by0 + 1), (fx, by0 + 1), (fx, by1 - 1), (bx0 + 1, by1 - 1))):
                self._bf_pts.SetPoint(k, px, py, 0.0)
        else:
            ty = cy
        self._txt.SetPosition(cx, ty)
        for pd in (self._bg_pd, self._fr_pd, self._bo_pd, self._bf_pd):
            pd.GetPoints().Modified()
            pd.Modified()


def add_axes_marker(plotter) -> None:
    """The view's X / Y / Z marker in the UI's look (user, 13 December 2026): thin lines, small tips, the axes in the
    HMI's red / green / cyan, the letters in the legend grey; a square of AXES_PX in the bottom left corner."""
    marker = pv.create_axes_marker(label_color=T.TEXT_2, x_color=T.WARNING, y_color=T.SELECT, z_color=T.FOCUS,
                                   line_width=1, cone_radius=0.25, shaft_length=0.85, tip_length=0.15,
                                   label_size=(0.22, 0.08))
    marker.SetShaftTypeToLine()
    for cap in (marker.GetXAxisCaptionActor2D(), marker.GetYAxisCaptionActor2D(), marker.GetZAxisCaptionActor2D()):
        tp = cap.GetCaptionTextProperty()
        tp.BoldOff()
        tp.ItalicOff()
        tp.ShadowOff()
    widget = plotter.add_orientation_widget(marker, interactive=False)
    state = {"size": None}

    def fit(*_a) -> None:                              # (a square of AXES_PX whatever the view's size)
        w, h = plotter.ren_win.GetSize()
        if (w, h) == state["size"] or w <= 0 or h <= 0:
            return
        state["size"] = (w, h)
        widget.SetViewport(0.0, 0.0, min(1.0, AXES_PX / w), min(1.0, AXES_PX / h))
    cu.render_hub(plotter).add(fit)                   # (before each render of the main renderer: camera_util.render_hub)
    fit()
