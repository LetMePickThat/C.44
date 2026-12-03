"""SCALE_BAR -- a length scale in a corner of a 3D view (user, 3 Dec 2026: preview, materials editor and the 3D
interactive view, so that the physical size of the object is easy to grasp).

A horizontal bar with end ticks and its length above it ("10 cm", "50 cm", "1 m"), a round value 1 / 2 / 5 x 10^n
chosen before every frame so that the bar spans about TARGET_PX pixels. Parallel projection: exact everywhere. Perspective:
exact at the depth of the focal point (the centre of the model in these views), which the label says.

  install(ren, cam_ren=None, x=12, y=12, rgb=(0.1, 0.1, 0.1), font=None)
ren: the renderer the bar is drawn in (an overlay layer is fine); cam_ren: the renderer whose camera measures (default
ren). font: a function applied to the vtkTextProperty (the tool's font), optional.
"""
from __future__ import annotations

import math

import vtk

TARGET_PX = 110          # length of the bar aimed at, pixels (the round value gives 0.5x to 1.25x of this... about)
TICK_PX = 6              # height of the end ticks
FONT_PX = 13


def nice(x: float) -> float:
    """The largest 1, 2 or 5 x 10^n not above x."""
    e = math.floor(math.log10(x))
    for m in (5.0, 2.0, 1.0):
        if m * 10 ** e <= x:
            return m * 10 ** e
    return 10 ** e


def label(L: float) -> str:
    if L >= 1.0:
        return f"{L:g} m"
    if L >= 0.01:
        return f"{L * 100:g} cm"
    return f"{L * 1000:g} mm"


def install(ren, cam_ren=None, x: int = 12, y: int = 12, rgb=(0.1, 0.1, 0.1), font=None):
    cam_ren = cam_ren or ren
    pts = vtk.vtkPoints()
    pts.SetNumberOfPoints(6)
    lines = vtk.vtkCellArray()
    for a, b in ((0, 1), (2, 3), (4, 5)):
        lines.InsertNextCell(2)
        lines.InsertCellPoint(a)
        lines.InsertCellPoint(b)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetLines(lines)
    mp = vtk.vtkPolyDataMapper2D()
    mp.SetInputData(pd)
    bar = vtk.vtkActor2D()
    bar.SetMapper(mp)
    bar.GetProperty().SetColor(*rgb)
    bar.GetProperty().SetLineWidth(2.0)
    bar.PickableOff()
    txt = vtk.vtkTextActor()
    tp = txt.GetTextProperty()
    if font:
        font(tp)
    tp.SetFontSize(FONT_PX)
    tp.SetColor(*rgb)
    tp.BoldOff()
    tp.ItalicOff()
    tp.ShadowOff()
    tp.SetJustificationToLeft()                 # from the left end of the bar: never cut by the window edge
    txt.PickableOff()
    ren.AddViewProp(bar)
    ren.AddViewProp(txt)

    def update(*_):
        cam = cam_ren.GetActiveCamera()
        h = max(cam_ren.GetSize()[1], 1)
        if cam.GetParallelProjection():
            per_px = 2.0 * cam.GetParallelScale() / h
        else:
            per_px = 2.0 * cam.GetDistance() * math.tan(math.radians(cam.GetViewAngle() / 2.0)) / h
        if not per_px > 0:
            bar.VisibilityOff()
            txt.VisibilityOff()
            return
        L = nice(TARGET_PX * per_px)
        n = L / per_px
        bar.VisibilityOn()
        txt.VisibilityOn()
        for i, (px, py) in enumerate(((x, y), (x + n, y), (x, y - TICK_PX / 2), (x, y + TICK_PX), (x + n, y - TICK_PX / 2),
                                      (x + n, y + TICK_PX))):
            pts.SetPoint(i, px, py + TICK_PX / 2, 0.0)
        pts.Modified()
        txt.SetInput(label(L) + ("" if cam.GetParallelProjection() else " (at the centre)"))
        txt.SetDisplayPosition(int(x), int(y + TICK_PX + 6))

    ren.AddObserver("StartEvent", update)
    return bar, txt
