"""SER_PREVIEW -- interactive 3D preview of the model selected in the Models list of the RCS Calculator window
(user, 1 Dec 2026).

The corrected mesh (out/<model>/S0/<model>_mesh.npz, the one every computation uses), or the source OBJ of models.dir while S0
has not run; drawn as the 3D view draws it (s1_view): grey shaded model (view.model_rgb), sharp edges and open
boundaries as lines (view.model_edges, view.model_edge_rgb, physics.sharp_edge_deg), perspective projection by default
with a button in the top right corner of the box naming the current projection, click to switch (user, 3 Dec 2026), seen from
the three-quarter view (az 45, el 30), no axes triad (user, 1 Dec 2026); with Render half (mirror X), the mirror plane in
translucent orange and the half not used (-X side) in red. Mouse (ser.arcball): rotate (left, by displacement; roll Ctrl +
left), pan (middle), zoom (wheel).
"""
from __future__ import annotations

import os

import numpy as np
import vtk
from PyQt5.QtWidgets import QFrame, QVBoxLayout
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

from ser import frame as F

UNUSED_RGB = (215, 55, 50)       # Render half (mirror X): the half of the model not used
MIN_PX = 260                     # minimum width and height of the 3D view
FIT_MARGIN = 1.08                # the model fills the view up to this margin


def _polydata(V: np.ndarray, T: np.ndarray) -> vtk.vtkPolyData:
    pd = vtk.vtkPolyData()
    p = vtk.vtkPoints()
    p.SetData(numpy_to_vtk(np.ascontiguousarray(V, np.float64), deep=True))
    pd.SetPoints(p)
    ca = vtk.vtkCellArray()
    cells = np.hstack([np.full((len(T), 1), 3), T]).astype(np.int64).ravel()
    ca.SetCells(len(T), numpy_to_vtkIdTypeArray(cells, deep=True))
    pd.SetPolys(ca)
    return pd


def load_model(P, out: str, name: str):
    """The polydata of the model (corrected mesh, else source OBJ), None if neither exists."""
    from ser import outpaths as OP
    mesh = OP.mesh(out, name)
    if os.path.exists(mesh):
        try:
            with np.load(mesh) as z:
                V, T = z["V"], z["T"]
            return _polydata(V, T)
        except Exception:                        # being written by the mesh check: the source OBJ meanwhile
            pass
    obj = os.path.join(P.path_of("models.dir"), f"{name}.obj")
    if not os.path.exists(obj):
        return None
    r = vtk.vtkOBJReader()
    r.SetFileName(obj)
    r.Update()
    tf = vtk.vtkTransform()
    tf.Scale(*[float(P.get("models.unit_m"))] * 3)
    tp = vtk.vtkTransformPolyDataFilter()
    tp.SetInputConnection(r.GetOutputPort())
    tp.SetTransform(tf)
    tp.Update()
    pd = vtk.vtkPolyData()
    pd.DeepCopy(tp.GetOutput())
    return pd


def mirror_plane(pd) -> list:
    """The plane of the forced left/right mirror (x -> -x about the centre of the model's box, as s1_po.prepare
    centres the model): a translucent orange sheet over the model's extent in Y and Z, with its outline."""
    b = np.array(pd.GetBounds()).reshape(3, 2)
    cx = b[0].mean()
    m = 0.06 * (b[1:, 1] - b[1:, 0])                  # a margin around the model
    y0, y1, z0, z1 = b[1, 0] - m[0], b[1, 1] + m[0], b[2, 0] - m[1], b[2, 1] + m[1]
    src = vtk.vtkPlaneSource()
    src.SetOrigin(cx, y0, z0)
    src.SetPoint1(cx, y1, z0)
    src.SetPoint2(cx, y0, z1)
    out = []
    for edges in (False, True):
        mp = vtk.vtkPolyDataMapper()
        if edges:
            fe = vtk.vtkFeatureEdges()
            fe.SetInputConnection(src.GetOutputPort())
            fe.BoundaryEdgesOn()
            fe.FeatureEdgesOff()
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            fe.ColoringOff()
            mp.SetInputConnection(fe.GetOutputPort())
        else:
            mp.SetInputConnection(src.GetOutputPort())
        mp.ScalarVisibilityOff()
        a = vtk.vtkActor()
        a.SetMapper(mp)
        a.GetProperty().SetColor(0.93, 0.55, 0.15)
        a.GetProperty().LightingOff()
        if edges:
            a.GetProperty().SetLineWidth(2.0)
        else:
            a.GetProperty().SetOpacity(0.28)
        a.PickableOff()
        out.append(a)
    return out


class Preview(QFrame):
    """The 3D view in a frame drawn as the one of frame_like (the Models table: same shape, shadow and line widths,
    hence the same thickness and colour, user 1 Dec 2026). No caption: the model's name and size are in the table."""
    def __init__(self, parent=None, frame_like: QFrame | None = None):
        super().__init__(parent)
        if frame_like is not None:
            self.setFrameShape(frame_like.frameShape())
            self.setFrameShadow(frame_like.frameShadow())
            self.setLineWidth(frame_like.lineWidth())
            self.setMidLineWidth(frame_like.midLineWidth())
        lay = QVBoxLayout(self)
        fw = self.frameWidth()
        lay.setContentsMargins(fw, fw, fw, fw)                         # the view inside the frame, not over it
        self.vtk = QVTKRenderWindowInteractor(self)
        self.vtk.setMinimumSize(MIN_PX, MIN_PX)
        lay.addWidget(self.vtk, 1)
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1, 1, 1)
        win = self.vtk.GetRenderWindow()
        win.AddRenderer(self.ren)
        self.iren = win.GetInteractor()
        from ser.arcball import make_style
        self.pivot = np.zeros(3)                         # the model's centre: the point the view turns about
        self.style = make_style(pivot=lambda: self.pivot)    # the arcball of the 3D window (kept referenced)
        self.iren.SetInteractorStyle(self.style)
        self.cam = self.ren.GetActiveCamera()
        self.cam.ParallelProjectionOff()                 # perspective by default (user, 3 Dec 2026)
        from ser import near_plane
        near_plane.install(self.ren, lambda: self.pts)  # no piercing zoomed in close (perspective)
        from ser import scale_bar
        scale_bar.install(self.ren)                      # length scale, bottom left (user, 3 Dec 2026)
        # Parallel <-> perspective, in the top right corner of the box (ser.proj_button, shared with the materials editor)
        from ser.proj_button import ProjectionButton
        self.proj_btn = ProjectionButton(self.vtk, self.ren, self)
        self.actors = []
        self.key = None
        self.pts = None                  # the model's points (fit)
        self.moved = False               # the user rotated / zoomed: no more automatic fit on resize
        self.iren.AddObserver("StartInteractionEvent", lambda *_: setattr(self, "moved", True))
        self.iren.AddObserver("MouseWheelForwardEvent", lambda *_: setattr(self, "moved", True), 1.0)
        self.iren.AddObserver("MouseWheelBackwardEvent", lambda *_: setattr(self, "moved", True), 1.0)
        self.vtk.Initialize()

    def show_model(self, P, out: str, name: str | None) -> None:
        """Draw this model (nothing if None); redrawn only if its mesh file or the parameters changed."""
        files = [os.path.join(out, name, "S0", f"{name}_mesh.npz"), os.path.join(P.path_of("models.dir"), f"{name}.obj"),
                 os.path.join(P.path_of("models.dir"), f"{name}.materials.json")] if name else []
        key = (name, P.path, os.path.getmtime(P.path)) + tuple(os.path.getmtime(f) if os.path.exists(f) else 0
                                                              for f in files)
        if key == self.key:
            return
        self.key = key
        for a in self.actors:
            self.ren.RemoveActor(a)
        self.actors = []
        self.pts = None
        if not name:
            self.vtk.GetRenderWindow().Render()
            return
        from ser import materials as MT
        mat_rgb = None
        if os.path.exists(MT.assign_path(P, name)):   # materials assigned: the source OBJ coloured by material
            fc = MT.source_faces(P, name)
            mats = MT.load_assignment(P, name, fc.n_faces)["materials"]
            lib = MT.library(P)
            frgb = np.array([lib[m]["display_rgb"] if m in lib else (1.0, 0.0, 1.0) for m in mats], float)
            mat_rgb = (frgb[fc.tri_face] * 255).astype(np.uint8)
            pd = _polydata(fc.V, fc.T)
        else:
            pd = load_model(P, out, name)
        if pd is None:
            self.vtk.GetRenderWindow().Render()
            return
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        m.ScalarVisibilityOff()
        a = vtk.vtkActor()
        a.SetMapper(m)
        pr = a.GetProperty()
        pr.SetColor(*[float(c) for c in P.get("view.model_rgb")])      # as the 3D view (s1_view.build)
        pr.SetAmbient(0.25)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.35)
        pr.SetSpecularPower(25)
        self.actors.append(a)
        if P.get("view.model_edges"):
            fe = vtk.vtkFeatureEdges()
            fe.SetInputData(pd)
            fe.SetFeatureAngle(float(P.get("physics.sharp_edge_deg")))
            fe.BoundaryEdgesOn()
            fe.FeatureEdgesOn()
            fe.NonManifoldEdgesOff()
            fe.ManifoldEdgesOff()
            fe.ColoringOff()
            em = vtk.vtkPolyDataMapper()
            em.SetInputConnection(fe.GetOutputPort())
            em.ScalarVisibilityOff()
            m.SetResolveCoincidentTopologyToPolygonOffset()             # the lines drawn over the faces
            ea = vtk.vtkActor()
            ea.SetMapper(em)
            ea.GetProperty().SetColor(*[float(c) for c in P.get("view.model_edge_rgb")])
            ea.GetProperty().LightingOff()
            ea.GetProperty().SetLineWidth(1.0)
            self.actors.append(ea)
        if mat_rgb is not None:
            ca0 = numpy_to_vtk(np.ascontiguousarray(mat_rgb), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
            ca0.SetName("material")
            pd.GetCellData().SetScalars(ca0)
            m.ScalarVisibilityOn()
            m.SetScalarModeToUseCellData()
            m.SetColorModeToDirectScalars()
        from ser.stamp import forced_mirror
        if name in forced_mirror(P):                  # Render half (mirror X): the mirror plane (user, 1 Dec 2026)
            self.actors += mirror_plane(pd)
            # the half not used, in red: the -X side, whose own shape is replaced by the mirror image of the +X side
            # (s1_po.prepare computes the +X side of every mirror pair)
            cc = vtk.vtkCellCenters()
            cc.SetInputData(pd)
            cc.Update()
            from vtk.util.numpy_support import numpy_to_vtk as n2v, vtk_to_numpy as v2n
            cen = v2n(cc.GetOutput().GetPoints().GetData())
            n90 = np.asarray(F.obj_vectors(F.basis(P), 90.0, 0.0)[0], float)
            bx = np.array(pd.GetBounds()).reshape(3, 2).mean(1)
            grey = (np.array(P.get("view.model_rgb"), float) * 255).astype(np.uint8)
            base = mat_rgb if mat_rgb is not None else np.broadcast_to(grey, (len(cen), 3))
            col = np.where(((cen - bx) @ n90 < 0)[:, None], np.array(UNUSED_RGB, np.uint8)[None, :], base)
            ca = n2v(np.ascontiguousarray(col), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
            ca.SetName("half")
            pd.GetCellData().SetScalars(ca)
            m.ScalarVisibilityOn()
            m.SetScalarModeToUseCellData()
            m.SetColorModeToDirectScalars()
        for x in self.actors:
            self.ren.AddActor(x)
        u, _, v = F.obj_vectors(F.basis(P), 45.0, 30.0)                  # the three-quarter view of s1_view
        b = np.array(pd.GetBounds()).reshape(3, 2)
        c = b.mean(1)
        size = float(np.linalg.norm(b[:, 1] - b[:, 0])) or 1.0
        self.cam.SetFocalPoint(*c)
        self.cam.SetPosition(*(c + 4.0 * size * np.asarray(u, float)))
        self.cam.SetViewUp(*np.asarray(v, float))
        self.ren.ResetCamera()
        from vtk.util.numpy_support import vtk_to_numpy
        self.pts = vtk_to_numpy(pd.GetPoints().GetData()).astype(np.float64)
        for a_ in self.actors:                           # the mirror plane, when shown, framed too
            if a_.GetProperty().GetOpacity() < 1.0:
                bb = np.array(a_.GetBounds()).reshape(3, 2)
                self.pts = np.vstack([self.pts, [[x, y, z] for x in bb[0] for y in bb[1] for z in bb[2]]])
        self.pivot = c                                   # the centre of the model's box
        self.moved = False
        self.fit()

    def fit(self) -> None:
        """Zoom on the model: its projected outline fills the view up to FIT_MARGIN, in the current direction
        (user, 1 Dec 2026: the bounding sphere of ResetCamera left the elongated models small)."""
        if self.pts is None or not len(self.pts):
            return
        w, h = max(self.vtk.width(), 1), max(self.vtk.height(), 1)
        fp, pos = np.array(self.cam.GetFocalPoint()), np.array(self.cam.GetPosition())
        fwd = (fp - pos) / (np.linalg.norm(fp - pos) or 1.0)
        up = np.array(self.cam.GetViewUp(), float)
        up -= (up @ fwd) * fwd
        up /= np.linalg.norm(up) or 1.0
        right = np.cross(fwd, up)
        x, y = self.pts @ right, self.pts @ up
        cx, cy = 0.5 * (x.min() + x.max()), 0.5 * (y.min() + y.max())
        c = fp - (fp @ right) * right - (fp @ up) * up + cx * right + cy * up    # centre of the outline, same depth
        half = max(0.5 * (y.max() - y.min()), 0.5 * (x.max() - x.min()) * h / w)
        self.cam.SetParallelScale(half * FIT_MARGIN or 1.0)
        if self.cam.GetParallelProjection():
            dist = np.linalg.norm(fp - pos)
        else:
            # perspective: the nearest camera distance from c at which every point lies inside the view, the margin
            # kept (point at lateral offsets x', y' and depth z beyond c: |y'| / (D + z) <= tan(view angle / 2) / margin)
            tv = np.tan(np.radians(0.5 * self.cam.GetViewAngle())) / FIT_MARGIN
            th = tv * w / h
            z = (self.pts - c) @ fwd
            dist = float(np.max(np.maximum(np.abs(y - cy) / tv, np.abs(x - cx) / th) - z))
            dist = max(dist, 1.05 * float(-z.min()), 1e-3)
        self.cam.SetFocalPoint(*c)
        self.cam.SetPosition(*(c - dist * fwd))
        self.ren.ResetCameraClippingRange()
        self.vtk.GetRenderWindow().Render()

    def resizeEvent(self, e) -> None:
        """While the user has not moved the view, the model keeps filling it."""
        super().resizeEvent(e)
        if not self.moved:
            self.fit()

    def close_vtk(self) -> None:
        self.vtk.Finalize()
