"""SER_MATERIALS_EDITOR -- give the faces of a model their material (step M1, user 2 Dec 2026).

The source OBJ in 3D, coloured by material. A click picks a macro face (the polygons whose normals stay within the
angle criterion of their neighbours: a faceted cylinder is one face), Shift + click adds or removes one; the OBJ groups,
when the model has some, can be selected from the list. Pick a material and Assign. Save writes
models/<model>.materials.json (per polygon of the OBJ, so the angle criterion only serves the selection). Mouse: the
arcball of the 3D views (rotate left, pan middle, zoom wheel); a click without moving picks.

  python ser_materials_editor.py MODEL
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                                                        # noqa: E402
import vtk                                                                # noqa: E402
from PyQt5.QtCore import Qt                                               # noqa: E402
from PyQt5.QtGui import QColor, QIcon, QPixmap                           # noqa: E402
from PyQt5.QtWidgets import (QApplication, QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QListWidget,  # noqa: E402
                             QListWidgetItem, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget,
                             QAbstractItemView)
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray  # noqa: E402
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402

from ser import materials as MT                                           # noqa: E402
from ser.params import load                                               # noqa: E402

SELECT_RGB = (1.0, 0.85, 0.0)        # the selected faces
CLICK_PX = 4                         # a press and release closer than this is a click (pick), farther a rotation


def _icon(rgb) -> QIcon:
    pm = QPixmap(14, 14)
    pm.fill(QColor(*[int(255 * c) for c in rgb]))
    return QIcon(pm)


class MaterialsEditor(QDialog):
    def __init__(self, parent, name: str):
        super().__init__(parent)
        self.P = load()
        self.name = name
        self.lib = MT.library(self.P)
        self.setWindowTitle(f"Materials -- {name}")
        self.resize(1300, 850)
        self.fc = MT.source_faces(self.P, name)
        a = MT.load_assignment(self.P, name, self.fc.n_faces)
        self.mats = a["materials"]
        self.dirty = False
        self.sel = np.zeros(self.fc.n_faces, bool)                       # selected polygons

        lay = QHBoxLayout(self)
        sp = QSplitter(Qt.Horizontal)
        lay.addWidget(sp)
        self.vtk = QVTKRenderWindowInteractor(self)
        sp.addWidget(self.vtk)
        side = QWidget()
        sl = QVBoxLayout(side)
        sp.addWidget(side)
        sp.setSizes([950, 350])

        row = QHBoxLayout()
        row.addWidget(QLabel("Same face below (deg)"))
        self.angle = QDoubleSpinBox()
        self.angle.setRange(0.5, 89.0)
        self.angle.setSingleStep(1.0)
        self.angle.setValue(float(self.P.get("material_assign.editor_angle_deg")))
        self.angle.setToolTip("Two neighbouring polygons whose normals are less than this apart belong to the same "
                              "face (selection only; the materials are stored per polygon)")
        self.angle.valueChanged.connect(self.relabel)
        row.addWidget(self.angle)
        sl.addLayout(row)
        self.info = QLabel("")
        sl.addWidget(self.info)

        sl.addWidget(QLabel("OBJ groups"))
        self.groups = QListWidget()
        self.groups.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for i, g in enumerate(self.fc.obj_names):
            it = QListWidgetItem(f"{g}  ({int((self.fc.face_obj == i).sum())} polygons)")
            it.setData(Qt.UserRole, i)
            self.groups.addItem(it)
        self.groups.setEnabled(len(self.fc.obj_names) > 1)
        self.groups.setMaximumHeight(160)
        sl.addWidget(self.groups)
        b = QPushButton("Select these groups")
        b.clicked.connect(self.select_groups)
        b.setEnabled(len(self.fc.obj_names) > 1)
        sl.addWidget(b)

        sl.addWidget(QLabel("Materials"))
        self.mlist = QListWidget()
        for m, d in self.lib.items():
            it = QListWidgetItem(_icon(d["display_rgb"]), f"{m}  ({d['type']})")
            it.setData(Qt.UserRole, m)
            self.mlist.addItem(it)
        self.mlist.setCurrentRow(0)
        sl.addWidget(self.mlist)
        for text, fn in (("Assign to the selection", self.assign), ("Select every face of this material", self.select_mat),
                         ("Clear the selection", self.clear_sel)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            sl.addWidget(b)
        self.legend = QLabel("")
        self.legend.setWordWrap(True)
        sl.addWidget(self.legend)
        sl.addStretch(1)
        row = QHBoxLayout()
        for text, fn in (("Save", self.save), ("Close", self.close)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        sl.addLayout(row)
        if a["exists"] and not a["obj_sha_ok"]:
            QMessageBox.warning(self, "Materials", f"{os.path.basename(a['path'])} was made for another version of "
                                                   f"{name}.obj: check the assignment before saving.")

        self._scene()
        self.relabel()

    # ---------------------------------------------------------------- 3D
    def _scene(self):
        pd = vtk.vtkPolyData()
        pts = vtk.vtkPoints()
        pts.SetData(numpy_to_vtk(np.ascontiguousarray(self.fc.V, np.float64), deep=True))
        pd.SetPoints(pts)
        ca = vtk.vtkCellArray()
        T = self.fc.T
        ca.SetCells(len(T), numpy_to_vtkIdTypeArray(np.hstack([np.full((len(T), 1), 3), T]).astype(np.int64).ravel(), deep=True))
        pd.SetPolys(ca)
        self.pd = pd
        self.mapper = vtk.vtkPolyDataMapper()
        self.mapper.SetInputData(pd)
        self.mapper.SetScalarModeToUseCellData()
        self.mapper.SetColorModeToDirectScalars()
        act = vtk.vtkActor()
        act.SetMapper(self.mapper)
        act.GetProperty().SetAmbient(0.3)
        act.GetProperty().SetDiffuse(0.7)
        self.fe = vtk.vtkFeatureEdges()                                  # the borders of the macro faces
        self.fe.SetInputData(pd)
        self.fe.BoundaryEdgesOn()
        self.fe.FeatureEdgesOn()
        self.fe.ManifoldEdgesOff()
        self.fe.NonManifoldEdgesOff()
        self.fe.ColoringOff()
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(self.fe.GetOutputPort())
        em.ScalarVisibilityOff()
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(0.15, 0.15, 0.15)
        ea.GetProperty().LightingOff()
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1, 1, 1)
        self.ren.AddActor(act)
        self.ren.AddActor(ea)
        win = self.vtk.GetRenderWindow()
        win.AddRenderer(self.ren)
        self.iren = win.GetInteractor()
        from ser.arcball import make_style
        c = 0.5 * (self.fc.V.min(0) + self.fc.V.max(0))
        self.style = make_style(pivot=lambda: c)
        self.iren.SetInteractorStyle(self.style)
        self.picker = vtk.vtkCellPicker()
        self.picker.SetTolerance(0.0005)
        self.press = None
        self.iren.AddObserver("LeftButtonPressEvent", self._press, 2.0)
        self.iren.AddObserver("LeftButtonReleaseEvent", self._release, 2.0)
        from ser import frame as F
        u, _, v = F.obj_vectors(F.basis(self.P), 45.0, 30.0)
        size = float(np.linalg.norm(self.fc.V.max(0) - self.fc.V.min(0))) or 1.0
        cam = self.ren.GetActiveCamera()
        cam.SetFocalPoint(*c)
        cam.SetPosition(*(c + 4.0 * size * np.asarray(u, float)))
        cam.SetViewUp(*np.asarray(v, float))
        self.ren.ResetCamera()
        self.vtk.Initialize()

    def _colours(self):
        rgb = {m: np.array(d["display_rgb"], float) for m, d in self.lib.items()}
        face_rgb = np.array([rgb.get(m, np.array([1.0, 0.0, 1.0])) for m in self.mats])      # unknown: magenta
        face_rgb[self.sel] = 0.35 * face_rgb[self.sel] + 0.65 * np.array(SELECT_RGB)
        col = (face_rgb[self.fc.tri_face] * 255).astype(np.uint8)
        arr = numpy_to_vtk(np.ascontiguousarray(col), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
        arr.SetName("material")
        self.pd.GetCellData().SetScalars(arr)
        self.pd.Modified()
        self.vtk.GetRenderWindow().Render()
        self._legend()

    def _legend(self):
        ar = MT.area_by_material(self.fc, self.mats)
        tot = sum(ar.values()) or 1.0
        lines = [f"{m}: {a:.3f} m² ({100 * a / tot:.1f} %)" for m, a in sorted(ar.items(), key=lambda x: -x[1])]
        ns = int(self.sel.sum())
        self.legend.setText("Areas by material:\n" + "\n".join(lines) +
                            (f"\n\nSelected: {ns} polygons, {float(self.fc.area[self.sel].sum()):.3f} m²" if ns else "") +
                            ("\n\n(unsaved changes)" if self.dirty else ""))

    def relabel(self):
        self.lab = MT.macro_faces(self.fc, float(self.angle.value()))
        self.fe.SetFeatureAngle(float(self.angle.value()))
        self.info.setText(f"{self.fc.n_faces} polygons, {self.lab.max() + 1} faces at this angle")
        self._colours()

    # ---------------------------------------------------------------- picking
    def _press(self, obj, _ev):
        self.press = self.iren.GetEventPosition()

    def _release(self, obj, _ev):
        if self.press is None:
            return
        x, y = self.iren.GetEventPosition()
        x0, y0 = self.press
        self.press = None
        if abs(x - x0) > CLICK_PX or abs(y - y0) > CLICK_PX:
            return                                                        # a rotation, not a click
        if not self.picker.Pick(x, y, 0, self.ren):
            return
        cid = self.picker.GetCellId()
        if cid < 0:
            return
        face = self.lab == self.lab[self.fc.tri_face[cid]]
        if self.iren.GetShiftKey():
            self.sel = np.where(face, ~self.sel, self.sel) if self.sel[face].all() else (self.sel | face)
        else:
            self.sel = face.copy()
        self._colours()

    # ---------------------------------------------------------------- actions
    def select_groups(self):
        ids = [it.data(Qt.UserRole) for it in self.groups.selectedItems()]
        if ids:
            self.sel = np.isin(self.fc.face_obj, ids)
            self._colours()

    def assign(self):
        it = self.mlist.currentItem()
        if it is None or not self.sel.any():
            QMessageBox.information(self, "Materials", "Select faces and a material first.")
            return
        self.mats[self.sel] = it.data(Qt.UserRole)
        self.dirty = True
        self._colours()

    def select_mat(self):
        it = self.mlist.currentItem()
        if it is not None:
            self.sel = self.mats == it.data(Qt.UserRole)
            self._colours()

    def clear_sel(self):
        self.sel[:] = False
        self._colours()

    def save(self):
        path = MT.save_assignment(self.P, self.name, self.mats)
        self.dirty = False
        self._legend()
        QMessageBox.information(self, "Materials", f"Saved {os.path.basename(path)}.")

    def closeEvent(self, e):
        if self.dirty:
            r = QMessageBox.question(self, "Materials", "Save the changes before closing?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                e.ignore()
                return
            if r == QMessageBox.Save:
                self.save()
        self.vtk.Finalize()
        e.accept()


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    app = QApplication(sys.argv)
    d = MaterialsEditor(None, argv[0])
    d.exec_()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
