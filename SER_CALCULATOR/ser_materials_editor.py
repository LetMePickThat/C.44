"""SER_MATERIALS_EDITOR -- give the faces of a model their material (step M1, user 2 Dec 2026).

The source OBJ in 3D, coloured by material. A click picks a macro face (the polygons whose normals stay within the
angle criterion of their neighbours: a faceted cylinder is one face), Shift + click adds or removes one; the OBJ groups,
when the model has some, can be selected from the list. Pick a material and Assign. Save writes
models/<model>.materials.json (per polygon of the OBJ, so the angle criterion only serves the selection). Mouse: the
rotation of the 3D views (rotate left, pan middle, zoom wheel); a click without moving picks; Ctrl + click
adds a face, Ctrl + drag selects the faces lying for more than material_assign.box_face_share of their area in a
rectangle (Ctrl + Shift + drag removes them). Right click on the model (user, 3 Dec 2026): Thickness… (the thickness
window, with Reset = the standard thickness) and Info (the selection: polygons, faces, area, materials, thickness, OBJ
groups, normal); a right click on an unselected face selects it first, beside the model it keeps the selection.

Materials (user, 2 Dec 2026): a tree folded by category (open: the categories the model uses), one line per material
with the values the RCS computation takes (parameters, reflected and transmitted power at normal incidence at the
centre of each radar band). Thickness of the selection: the faces of a material with a thickness (slab, coated metal)
can take their own (stored in the assignment file, 'thickness_mm'); assigning a material puts the faces back to its
standard thickness.

  python ser_materials_editor.py MODEL
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                                                        # noqa: E402
import vtk                                                                # noqa: E402
try:                                   # open3d before PyQt5: loaded after Qt its DLL fails to initialise (user, 2 Dec 2026:
    import open3d  # noqa: F401,E402    # Check symmetry of the materials editor); not needed elsewhere in this process
except ImportError:
    pass
from PyQt5.QtCore import QSize, Qt                                        # noqa: E402
from PyQt5.QtGui import QColor, QIcon, QPixmap                           # noqa: E402
from PyQt5.QtWidgets import (QApplication, QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QListWidget,  # noqa: E402
                             QListWidgetItem, QMessageBox, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
                             QAbstractItemView, QHeaderView, QInputDialog, QTreeWidget, QTreeWidgetItem)
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray  # noqa: E402
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402

from ser import materials as MT                                           # noqa: E402
from ser.params import load                                               # noqa: E402

SELECT_RGB = (1.0, 0.85, 0.0)        # the selected faces; the selection rectangle
BREAK_RGB = (0.85, 0.0, 0.0)          # the boxes around the symmetry breaks of the materials
CLICK_PX = 4                         # a press and release closer than this is a click (pick), farther a rotation


def _icon(rgb) -> QIcon:
    pm = QPixmap(14, 14)
    pm.fill(QColor(*[int(255 * c) for c in rgb]))
    return QIcon(pm)


class _MatTree(QTreeWidget):
    """The materials folded by category (user, 2 Dec 2026), one line per material with its RCS values; as tall as
    its open rows, shrinking (scroll bar) only when the window is too short."""

    MIN_ROWS = 6

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setRootIsDecorated(True)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.itemExpanded.connect(lambda *_: self.updateGeometry())
        self.itemCollapsed.connect(lambda *_: self.updateGeometry())

    def _visible_rows(self) -> int:
        n = 0
        for i in range(self.topLevelItemCount()):
            top = self.topLevelItem(i)
            n += 1 + (top.childCount() if top.isExpanded() else 0)
        return n

    def _rows_height(self, n: int) -> int:
        row = self.fontMetrics().height() + 6
        hbar = self.horizontalScrollBar().sizeHint().height() if self.horizontalScrollBar().isVisible() else 0
        return n * row + self.header().height() + 2 * self.frameWidth() + hbar

    def sizeHint(self) -> QSize:
        return QSize(super().sizeHint().width(), self._rows_height(max(self._visible_rows(), 1)))

    def minimumSizeHint(self) -> QSize:
        return QSize(super().minimumSizeHint().width(), self._rows_height(min(self._visible_rows(), self.MIN_ROWS) or 1))


class MaterialsEditor(QDialog):
    def __init__(self, parent, name: str):
        super().__init__(parent)
        self.P = load()
        self.name = name
        self.lib = MT.library(self.P)
        # the assignment file, '*' while changes are unsaved (Qt's [*] placeholder, shown by setWindowModified;
        # user 2 Dec 2026)
        self.setWindowTitle(f"Materials -- {os.path.basename(MT.assign_path(self.P, name))}[*]")
        self.setWindowFlags((self.windowFlags() & ~Qt.WindowContextHelpButtonHint) | Qt.WindowMinMaxButtonsHint)
        self.resize(1700, 900)                    # until shown: ser.winsize.show_sized gives the main window's size
        self.fc = MT.source_faces(self.P, name)
        a = MT.load_assignment(self.P, name, self.fc.n_faces)
        self.mats = a["materials"]
        self.thick = a["thickness_m"]                                    # own thickness per polygon, NaN = standard
        self.dirty = False
        self.sel = np.zeros(self.fc.n_faces, bool)                       # selected polygons
        self.box_share = float(self.P.get("material_assign.box_face_share"))

        lay = QHBoxLayout(self)
        sp = QSplitter(Qt.Horizontal)
        lay.addWidget(sp)
        self.vtk = QVTKRenderWindowInteractor(self)
        sp.addWidget(self.vtk)
        side = QWidget()
        sl = QVBoxLayout(side)
        sp.addWidget(side)
        sp.setSizes([1000, 700])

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
        tip = QLabel("Click: one face (all its polygons within the angle). Shift or Ctrl + click: add / remove a face. Click beside the model: clear the selection. "
                     f"Ctrl + drag: the faces (visible in it) lying for more than "
                     f"{100 * self.box_share:.0f} % of their area in the rectangle. Ctrl + Shift + drag: remove them. "
                     "Drag: turn the view. Right click: thickness, info.")
        tip.setWordWrap(True)
        sl.addWidget(self.info)
        sl.addWidget(tip)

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

        sl.addWidget(QLabel("Materials library"))
        self.mlist = _MatTree()
        self._fill_tree()
        self.mlist.setContextMenuPolicy(Qt.CustomContextMenu)             # right click (user, 2 Dec 2026)
        self.mlist.customContextMenuRequested.connect(self._mat_menu)
        sl.addWidget(self.mlist)
        for text, fn in (("Assign to the selection", self.assign), ("Select every face of this material", self.select_mat),
                         ("Thickness of the selection…", self.set_thickness)):  # clear: a click beside the model
            b = QPushButton(text)
            b.clicked.connect(fn)
            sl.addWidget(b)
        self.legend = QLabel("")
        self.legend.setWordWrap(True)
        sl.addWidget(self.legend)
        sl.addStretch(1)
        row = QHBoxLayout()
        for text, fn in (("Check symmetry", self.check_symmetry), ("Save", self.save), ("Close", self.reject)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        sl.addLayout(row)
        if a["exists"] and not a["obj_sha_ok"]:
            QMessageBox.warning(self, "Materials", f"{os.path.basename(a['path'])} was made for another version of "
                                                   f"{name}.obj: check the assignment before saving.")

        self._scene()
        self.relabel()

    # ---------------------------------------------------------------- materials tree
    def _fill_tree(self):
        """Categories (MT.CATEGORIES order, open when the model uses one of their materials), then their materials:
        name, model, parameters, reflected / transmitted power at normal incidence at each band centre."""
        from ser import po
        bands = list(self.P.bands())
        fcen = {b: float(np.mean(po.band_freqs(self.P, b))) for b in bands}
        t = self.mlist
        t.clear()
        # the short R and T columns (one value each, centred under their header so that they follow it when a column
        # is resized; user 2 Dec 2026) before the long parameter text
        nb = len(bands)
        num = [(b, w) for b in bands for w in ("R", "T")]
        t.setColumnCount(4 + len(num))
        t.setHeaderLabels(["Material", "Descr.", "Model"] + [f"{b} {w} (dB)" for b, w in num] + ["Values"])
        for k, (b, w) in enumerate(num):
            what = "reflected" if w == "R" else "transmitted (sheets the rays go through; — : opaque)"
            t.headerItem().setToolTip(3 + k, f"Power {what} at normal incidence, at the centre of the {b} band "
                                             f"({fcen[b] / 1e9:.2f} GHz); 0 dB = all of it")
            t.headerItem().setTextAlignment(3 + k, Qt.AlignCenter)
        used = set(self.mats)
        cats = [c for c in MT.CATEGORIES if any(d["category"] == c for d in self.lib.values())]
        cats += sorted({d["category"] for d in self.lib.values()} - set(cats))
        first = None
        for c in cats:
            names = sorted(m for m, d in self.lib.items() if d["category"] == c)
            top = QTreeWidgetItem([f"{c}  ({len(names)})"])
            f_ = top.font(0)
            f_.setBold(True)
            top.setFont(0, f_)
            top.setFlags(Qt.ItemIsEnabled)
            t.addTopLevelItem(top)
            top.setFirstColumnSpanned(True)               # the category name over the whole line, never cut
            for m in names:
                d = self.lib[m]
                vals = []
                for b in bands:
                    r, tr = MT.normal_db(d, fcen[b])
                    vals += [f"{r:+.1f}", "—" if tr is None else f"{tr:+.1f}"]
                it = QTreeWidgetItem([m, str(d.get("label", "")), d["type"]] + vals + [MT.params_text(d)])
                it.setIcon(0, _icon(d["display_rgb"]))
                it.setToolTip(1, str(d.get("label", "")))
                it.setData(0, Qt.UserRole, m)
                for k in range(3, 3 + 2 * nb):
                    it.setTextAlignment(k, Qt.AlignCenter)
                top.addChild(it)
                if m == MT.default_material(self.P) or first is None:
                    first = it                                   # the default material picked at opening
            top.setExpanded(True)                          # open while the columns are sized (closed rows don't count)
        for k in range(t.columnCount()):
            t.resizeColumnToContents(k)
        for i in range(t.topLevelItemCount()):          # then only the categories the model uses stay open
            top = t.topLevelItem(i)
            top.setExpanded(any(top.child(j).data(0, Qt.UserRole) in used for j in range(top.childCount())))
        for k in range(3, 3 + 2 * nb):                    # some room around the centred values
            t.setColumnWidth(k, t.columnWidth(k) + 16)
        if first is not None:
            t.setCurrentItem(first)
        t.updateGeometry()

    def cur_mat(self):
        """The material picked in the tree (None on a category line)."""
        it = self.mlist.currentItem()
        return None if it is None else it.data(0, Qt.UserRole)

    def set_thickness(self):
        """A thickness of their own for the selected faces whose material has one (slab, coated metal)."""
        if not self.sel.any():
            QMessageBox.information(self, "Thickness", "Select faces first.")
            return
        idx = np.flatnonzero(self.sel)
        ok_ = np.array([self.lib.get(self.mats[i], {}).get("type") in MT.THICK_TYPES for i in idx], bool)
        if not ok_.any():
            QMessageBox.information(self, "Thickness", "None of the selected faces has a material with a thickness "
                                                       f"({' or '.join(MT.THICK_TYPES)}).")
            return
        mats_ = sorted({self.mats[i] for i in idx[ok_]})
        cur = [self.thick[i] if np.isfinite(self.thick[i]) else float(self.lib[self.mats[i]]["thickness_m"])
               for i in idx[ok_]]
        std = ", ".join(f"{m} {1e3 * float(self.lib[m]['thickness_m']):g} mm" for m in mats_)
        from PyQt5.QtWidgets import QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Thickness of the selection")
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dl = QVBoxLayout(dlg)
        dl.addWidget(QLabel(f"Thickness (mm) of {int(ok_.sum())} polygons ({', '.join(mats_)}).\n"
                            f"Standard: {std}." + (f"\n{int((~ok_).sum())} selected polygons without a "
                                                   "thickness are left as they are." if (~ok_).any() else "")))
        spin = QDoubleSpinBox()
        spin.setRange(0.001, 1000.0)
        spin.setDecimals(3)
        spin.setValue(1e3 * float(np.median(cur)))
        dl.addWidget(spin)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Reset | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Reset).setToolTip("The standard thickness of their material for the selected faces")
        reset = {"on": False}
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        bb.button(QDialogButtonBox.Reset).clicked.connect(lambda: (reset.update(on=True), dlg.accept()))
        dl.addWidget(bb)
        if dlg.exec_() != QDialog.Accepted:
            return
        if reset["on"]:                       # Reset (user, 3 Dec 2026; was the button Standard thickness for the selection)
            self.reset_thickness()
            return
        v = float(spin.value())
        for i in idx[ok_]:
            std_i = float(self.lib[self.mats[i]]["thickness_m"])
            self.thick[i] = np.nan if abs(v / 1e3 - std_i) < 1e-9 else v / 1e3
        self.dirty = True
        self._colours()

    def reset_thickness(self):
        if not self.sel.any():
            QMessageBox.information(self, "Thickness", "Select faces first.")
            return
        self.thick[self.sel] = np.nan
        self.dirty = True
        self._colours()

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
        ea.PickableOff()        # a click near a border picked the edge line, whose id is no triangle (user, 2 Dec 2026)
        self.act, self.edge_act = act, ea
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1, 1, 1)
        self.ren.AddActor(act)
        self.ren.AddActor(ea)
        from ser import near_plane
        near_plane.install(self.ren, np.asarray(self.fc.V, float))   # no piercing zoomed in close (user, 2 Dec 2026)
        win = self.vtk.GetRenderWindow()
        win.AddRenderer(self.ren)
        # top layer: the red boxes around the symmetry breaks, seen through the model (user, 2 Dec 2026)
        win.SetNumberOfLayers(2)
        self.ren_top = vtk.vtkRenderer()
        self.ren_top.SetLayer(1)
        self.ren_top.InteractiveOff()
        self.ren_top.SetActiveCamera(self.ren.GetActiveCamera())
        win.AddRenderer(self.ren_top)
        self.box_pd = vtk.vtkPolyData()
        bm_ = vtk.vtkPolyDataMapper()
        bm_.SetInputData(self.box_pd)
        self.box_act = vtk.vtkActor()
        self.box_act.SetMapper(bm_)
        self.box_act.GetProperty().SetColor(*BREAK_RGB)
        self.box_act.GetProperty().SetLineWidth(2.0)
        self.box_act.GetProperty().LightingOff()
        self.box_act.PickableOff()
        self.box_act.VisibilityOff()
        self.ren_top.AddActor(self.box_act)
        self.arrow_act = vtk.vtkActor()                     # the arrows onto the faces breaking a symmetry
        am_ = vtk.vtkPolyDataMapper()
        self.arrow_act.SetMapper(am_)
        self.arrow_act.GetProperty().SetColor(*BREAK_RGB)
        self.arrow_act.GetProperty().SetAmbient(0.4)
        self.arrow_act.PickableOff()
        self.arrow_act.VisibilityOff()
        self.ren_top.AddActor(self.arrow_act)
        self.iren = win.GetInteractor()
        from ser.arcball import make_style
        c = 0.5 * (self.fc.V.min(0) + self.fc.V.max(0))
        self.style = make_style(pivot=lambda: c)
        self.iren.SetInteractorStyle(self.style)
        self.picker = vtk.vtkCellPicker()
        self.picker.SetTolerance(0.0005)
        self.press = None
        self.box = None                                      # Ctrl + drag: rectangle selection in progress
        self._ids = {}
        self.rpress = None                                   # right click: the context menu (user, 3 Dec 2026)
        for ev, fn in (("LeftButtonPressEvent", self._press), ("LeftButtonReleaseEvent", self._release),
                       ("MouseMoveEvent", self._move), ("RightButtonPressEvent", self._rpress)):
            self._ids[ev] = self.iren.AddObserver(ev, fn, 2.0)
        # VTK 9.7: the trackball style takes the right release (its zoom), the interactor's observers never see it;
        # the end of that zoom (EndInteractionEvent, at the release) stands for it
        self.iren.AddObserver("EndInteractionEvent", self._rrelease, 2.0)
        # the rubber band of the rectangle selection (2D, over the scene)
        self.band_pts = vtk.vtkPoints()
        self.band_pts.SetNumberOfPoints(4)
        lines = vtk.vtkCellArray()
        lines.InsertNextCell(5)
        for q_ in (0, 1, 2, 3, 0):
            lines.InsertCellPoint(q_)
        band = vtk.vtkPolyData()
        band.SetPoints(self.band_pts)
        band.SetLines(lines)
        bm = vtk.vtkPolyDataMapper2D()
        bm.SetInputData(band)
        self.band_pd = band
        self.band = vtk.vtkActor2D()
        self.band.SetMapper(bm)
        self.band.GetProperty().SetColor(*SELECT_RGB)
        self.band.GetProperty().SetLineWidth(1.5)
        self.band.VisibilityOff()
        self.ren.AddViewProp(self.band)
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
        seltxt = ""
        if ns:
            idx = np.flatnonzero(self.sel)
            sa = {}                                                      # area of the selection by current material
            for i in idx:
                sa[self.mats[i]] = sa.get(self.mats[i], 0.0) + float(self.fc.area[i])
            seltxt = f"\n\nSelected: {ns} polygons, {float(self.fc.area[idx].sum()):.3f} m²"
            if len(sa) == 1:
                seltxt += f" -- {next(iter(sa))}"
            else:
                seltxt += ", materials:\n" + "\n".join(f"  {m}: {a:.3f} m²" for m, a in
                                                       sorted(sa.items(), key=lambda x: -x[1]))
        own = np.isfinite(self.thick)
        tk = ""
        if own.any():
            grp = {}
            for i in np.flatnonzero(own):
                k = (self.mats[i], round(1e3 * float(self.thick[i]), 6))
                grp[k] = grp.get(k, 0.0) + float(self.fc.area[i])
            tk = "\n\nOwn thickness:\n" + "\n".join(f"{m} {t:g} mm (standard {1e3 * float(self.lib[m]['thickness_m']):g}): "
                                                    f"{a:.3f} m²" for (m, t), a in sorted(grp.items()))
        self.setWindowModified(self.dirty)
        self.legend.setText("Areas by material:\n" + "\n".join(lines) + tk + seltxt +
                            ("\n\n(unsaved changes)" if self.dirty else ""))
        self.legend.setMinimumHeight(self.legend.sizeHint().height())   # all of it shown: the tree shrinks instead

    def relabel(self):
        self.lab = MT.macro_faces(self.fc, float(self.angle.value()))
        self.fe.SetFeatureAngle(float(self.angle.value()))
        self.info.setText(f"{self.fc.n_faces} polygons, {self.lab.max() + 1} faces at this angle")
        self._colours()

    # ---------------------------------------------------------------- picking
    # Click: select one macro face. Shift + click or Ctrl + click: add it / remove it. Ctrl + drag: a rectangle, every
    # face lying for more than box_share in it added (user, 2 Dec 2026); Ctrl + Shift + drag removes them. A plain drag
    # turns the view (arcball), the Ctrl drags do not.
    def _abort(self, ev):
        self.iren.GetCommand(self._ids[ev]).SetAbortFlag(1)          # the mouse style does not see the event

    def _press(self, obj, _ev):
        self.press = self.iren.GetEventPosition()
        if self.iren.GetControlKey():
            self.box = self.press
            self._abort("LeftButtonPressEvent")

    def _move(self, obj, _ev):
        if self.box is None:
            return
        x, y = self.iren.GetEventPosition()
        x0, y0 = self.box
        if abs(x - x0) > CLICK_PX or abs(y - y0) > CLICK_PX:
            for q_, (a_, b_) in enumerate(((x0, y0), (x, y0), (x, y), (x0, y))):
                self.band_pts.SetPoint(q_, a_, b_, 0.0)
            self.band_pts.Modified()
            self.band_pd.Modified()
            self.band.VisibilityOn()
            self.vtk.GetRenderWindow().Render()
        self._abort("MouseMoveEvent")

    def _release(self, obj, _ev):
        if self.press is None:
            return
        x, y = self.iren.GetEventPosition()
        x0, y0 = self.press
        self.press = None
        ctrl, shift, box = self.iren.GetControlKey(), self.iren.GetShiftKey(), self.box
        self.box = None
        if box is not None:
            self._abort("LeftButtonReleaseEvent")
            self.band.VisibilityOff()
        moved = abs(x - x0) > CLICK_PX or abs(y - y0) > CLICK_PX
        if moved and box is None:
            return                                                        # a rotation, not a click
        if moved:                                                         # Ctrl + drag: the polygons in the rectangle
            faces = self._faces_in(min(x0, x), min(y0, y), max(x0, x), max(y0, y))
            self.sel = (self.sel & ~faces) if shift else (self.sel | faces)
            self._colours()
            return
        hit = self.picker.Pick(x, y, 0, self.ren) and self.picker.GetCellId() >= 0
        if not hit:                                    # a click beside the model clears the selection (user, 2 Dec 2026)
            if not (shift or ctrl):
                self.clear_sel()
            else:
                self.vtk.GetRenderWindow().Render()
            return
        cid = self.picker.GetCellId()
        if self.picker.GetActor() is self.edge_act:
            return
        face = self.lab == self.lab[self.fc.tri_face[cid]]
        if shift or ctrl:
            self.sel = np.where(face, ~self.sel, self.sel) if self.sel[face].all() else (self.sel | face)
        else:
            self.sel = face.copy()
        self._colours()

    def _rpress(self, obj, _ev):
        self.rpress = self.iren.GetEventPosition()            # a right drag stays VTK's zoom

    def _rrelease(self, obj, _ev):
        """Right click without moving: a face not in the selection becomes the selection, then the menu."""
        if self.rpress is None:                      # an end of interaction that is no right click (rotation, pan)
            return
        x, y = self.iren.GetEventPosition()
        x0, y0 = self.rpress
        self.rpress = None
        if abs(x - x0) > CLICK_PX or abs(y - y0) > CLICK_PX:
            return
        if self.picker.Pick(x, y, 0, self.ren) and self.picker.GetCellId() >= 0 and self.picker.GetActor() is self.act:
            face = self.lab == self.lab[self.fc.tri_face[self.picker.GetCellId()]]
            if not self.sel[face].any():
                self.sel = face.copy()
                self._colours()
        from PyQt5.QtGui import QCursor
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        a_th = menu.addAction("Thickness…")
        a_in = menu.addAction("Info")
        for a_ in (a_th, a_in):
            a_.setEnabled(bool(self.sel.any()))
        got = menu.exec_(QCursor.pos())
        if got is a_th:
            self.set_thickness()
        elif got is a_in:
            self.sel_info()

    def sel_info(self):
        """What the selection is made of: polygons, faces at the current angle, area, per material (area, model,
        thickness standard / own), OBJ groups, mean normal (when the selection is flat)."""
        idx = np.flatnonzero(self.sel)
        if not len(idx):
            return
        A = self.fc.area[idx]
        nface = len(np.unique(self.lab[idx]))
        rows = []
        for m in sorted(set(self.mats[idx])):
            k = idx[self.mats[idx] == m]
            d = self.lib.get(m, {})
            th = ""
            if d.get("type") in MT.THICK_TYPES:
                std = 1e3 * float(d["thickness_m"])
                own = self.thick[k][np.isfinite(self.thick[k])]
                th = f"standard {std:g} mm" + (f"; own on {len(own)} polygons: {', '.join(f'{1e3 * x:g}' for x in np.unique(own))} mm"
                                               if len(own) else "")
            rows.append(f"<tr><td nowrap>{m}</td><td nowrap>{d.get('type', '?')}</td><td nowrap align='right'>{len(k)}</td>"
                        f"<td nowrap align='right'>{self.fc.area[k].sum():.4g}</td>"
                        f"<td nowrap align='right'>{100 * self.fc.area[k].sum() / max(A.sum(), 1e-300):.1f} %</td>"
                        f"<td nowrap>{th or '–'}</td></tr>")
        grp = ""
        if len(self.fc.obj_names) > 1:
            g = np.bincount(self.fc.face_obj[idx], minlength=len(self.fc.obj_names))
            grp = "<p>OBJ groups: " + ", ".join(f"{self.fc.obj_names[i]} ({g[i]})" for i in np.flatnonzero(g)) + "</p>"
        tri = np.isin(self.fc.tri_face, idx)
        nT = self.fc.normal[tri]
        ta = 0.5 * np.linalg.norm(np.cross(self.fc.V[self.fc.T[tri, 1]] - self.fc.V[self.fc.T[tri, 0]],
                                           self.fc.V[self.fc.T[tri, 2]] - self.fc.V[self.fc.T[tri, 0]]), axis=1)
        nm = (nT * ta[:, None]).sum(0)
        flat = np.linalg.norm(nm) / max(ta.sum(), 1e-300)
        nrm = ""
        if flat > 0.999:                                   # within ~2.6 deg on average: a flat selection
            n_ = nm / np.linalg.norm(nm)
            nrm = f"<p>Normal (OBJ axes): ({n_[0]:+.3f}, {n_[1]:+.3f}, {n_[2]:+.3f})</p>"
        ext = self.fc.V[np.unique(self.fc.T[tri])]
        size = ext.max(0) - ext.min(0)
        html = (f"<p><b>{len(idx)}</b> polygons in <b>{nface}</b> faces (angle {self.angle.value():g} deg), "
                f"area <b>{A.sum():.4g} m²</b> ({100 * A.sum() / max(self.fc.area.sum(), 1e-300):.2f} % of the model); "
                f"extent {size[0]:.3g} × {size[1]:.3g} × {size[2]:.3g} m (OBJ axes)</p>" + nrm + grp +
                # cell borders, no line break in a cell (user, 3 Dec 2026)
                "<table border='1' cellspacing='0' cellpadding='4' style='border-collapse: collapse; border-color: #888'>"
                "<tr><th nowrap align='left'>Material</th><th nowrap align='left'>Model</th><th nowrap>Polygons</th>"
                "<th nowrap>Area (m²)</th><th nowrap>Share</th><th nowrap align='left'>Thickness</th></tr>"
                + "".join(rows) + "</table>")
        from PyQt5.QtWidgets import QDialogButtonBox
        box = QDialog(self)                 # a QMessageBox caps its width and wrapped the table cells
        box.setWindowTitle("Selection")
        box.setWindowFlags(box.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        bl = QVBoxLayout(box)
        lab = QLabel(html)
        lab.setTextFormat(Qt.RichText)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bl.addWidget(lab)
        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(box.accept)
        bl.addWidget(bb)
        box.exec_()

    def _faces_in(self, x0, y0, x1, y1) -> np.ndarray:
        """The polygons of the faces lying for more than box_share of their area in the screen rectangle (user, 2 Dec
        2026; formerly the visible polygons in it, by window or crossing). A face (macro face at the current angle)
        counts when at least one of its polygons is visible in the rectangle (hardware selection of the visible
        cells); its share in it is the 3D area of its triangles whose centre falls in the rectangle on screen, over
        its whole area. Both drag directions behave the same."""
        hs = vtk.vtkHardwareSelector()
        hs.SetRenderer(self.ren)
        hs.SetFieldAssociation(vtk.vtkDataObject.FIELD_ASSOCIATION_CELLS)
        hs.SetArea(int(x0), int(y0), int(x1), int(y1))
        res = hs.Select()
        cells = []
        for i in range(res.GetNumberOfNodes()):
            node = res.GetNode(i)
            if node.GetProperties().Get(vtk.vtkSelectionNode.PROP()) is self.edge_act:
                continue                                                  # the cells of the edge lines
            ids = node.GetSelectionList()
            if ids is not None:
                cells += [int(ids.GetValue(j)) for j in range(ids.GetNumberOfTuples())]
        out = np.zeros(self.fc.n_faces, bool)
        cells = [c_ for c_ in cells if 0 <= c_ < len(self.fc.tri_face)]
        if cells:
            seen = np.unique(self.lab[self.fc.tri_face[np.array(cells)]])           # faces visible in the rectangle
            tri_lab = self.lab[self.fc.tri_face]
            cand = np.flatnonzero(np.isin(tri_lab, seen))                           # their triangles
            T = self.fc.T[cand]
            A, B, C = self.fc.V[T[:, 0]], self.fc.V[T[:, 1]], self.fc.V[T[:, 2]]
            area = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
            xy = self._screen((A + B + C) / 3.0)
            inside = (xy[:, 0] >= x0) & (xy[:, 0] <= x1) & (xy[:, 1] >= y0) & (xy[:, 1] <= y1)
            nl = int(self.lab.max()) + 1
            tot = np.bincount(tri_lab[cand], weights=area, minlength=nl)
            ins = np.bincount(tri_lab[cand], weights=area * inside, minlength=nl)
            keep = np.flatnonzero(ins > self.box_share * np.maximum(tot, 1e-300))
            out = np.isin(self.lab, keep)
        self.vtk.GetRenderWindow().Render()
        return out

    def _screen(self, P3: np.ndarray) -> np.ndarray:
        """Display coordinates (x, y in pixels) of world points."""
        w, h = self.ren.GetSize()
        M = self.ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(w / max(h, 1), -1, 1)
        A = np.array([[M.GetElement(i, j) for j in range(4)] for i in range(4)])
        q = np.c_[P3, np.ones(len(P3))] @ A.T
        ndc = q[:, :2] / q[:, 3:4]
        ox, oy = self.ren.GetOrigin()
        return np.c_[ox + (ndc[:, 0] + 1) * 0.5 * w, oy + (ndc[:, 1] + 1) * 0.5 * h]

    # ---------------------------------------------------------------- actions
    def select_groups(self):
        ids = [it.data(Qt.UserRole) for it in self.groups.selectedItems()]
        if ids:
            self.sel = np.isin(self.fc.face_obj, ids)
            self._colours()

    def assign(self):
        m = self.cur_mat()
        if m is None or not self.sel.any():
            QMessageBox.information(self, "Materials", "Select faces and a material first.")
            return
        self.mats[self.sel] = m
        self.thick[self.sel] = np.nan                     # a new material: its standard thickness
        self.dirty = True
        self._colours()

    def _mat_menu(self, pos):
        """Right click on a material: give it to every face of the model, as the base material before the details
        (user, 2 Dec 2026); asks first, the whole assignment is replaced (not saved until Save)."""
        it = self.mlist.itemAt(pos)
        if it is None or it.data(0, Qt.UserRole) is None:
            return
        self.mlist.setCurrentItem(it)
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        act = menu.addAction("Assign to all faces (base material)")
        if menu.exec_(self.mlist.viewport().mapToGlobal(pos)) is not act:
            return
        m = it.data(0, Qt.UserRole)
        others = int((self.mats != m).sum())
        if not others:
            QMessageBox.information(self, "Materials", f"Every face is already {m}.")
            return
        if QMessageBox.question(self, "Materials", f"Give {m} to every face of the model? {others} of the "
                                f"{self.fc.n_faces} polygons change material (nothing is written until Save)."
                                ) != QMessageBox.Yes:
            return
        self.mats[:] = m
        self.thick[:] = np.nan
        self.dirty = True
        self._colours()

    def select_mat(self):
        m = self.cur_mat()
        if m is not None:
            self.sel = self.mats == m
            self._colours()

    def clear_sel(self):
        self.sel[:] = False
        self._break_boxes(None)
        self._colours()

    def _break_boxes(self, polys):
        """Red boxes around the clusters of polygons in polys (None: no box): polygons whose centres are closer than
        material_assign.break_box_cluster_frac of the model's diagonal are one cluster, its box their extent widened by
        material_assign.break_box_margin_frac of the diagonal; drawn on the top layer, through the model."""
        if polys is None or not np.any(polys):
            self.box_act.VisibilityOff()
            self.arrow_act.VisibilityOff()
            return
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        diag = float(np.linalg.norm(self.fc.V.max(0) - self.fc.V.min(0))) or 1.0
        link = float(self.P.get("material_assign.break_box_cluster_frac")) * diag
        margin = float(self.P.get("material_assign.break_box_margin_frac")) * diag
        tri = np.flatnonzero(polys[self.fc.tri_face])                   # the triangles of those polygons
        cen = self.fc.V[self.fc.T[tri]].mean(1)
        n, lab = connected_components(cKDTree(cen).sparse_distance_matrix(cKDTree(cen), link, output_type="coo_matrix"),
                                      directed=False)
        pts, lines = vtk.vtkPoints(), vtk.vtkCellArray()
        for k in range(n):
            P3 = self.fc.V[self.fc.T[tri[lab == k]]].reshape(-1, 3)
            lo, hi = P3.min(0) - margin, P3.max(0) + margin
            base = pts.GetNumberOfPoints()
            for c_ in range(8):
                pts.InsertNextPoint(*[hi[i] if c_ >> i & 1 else lo[i] for i in range(3)])
            for a_, b_ in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)):
                lines.InsertNextCell(2)
                lines.InsertCellPoint(base + a_)
                lines.InsertCellPoint(base + b_)
        self.box_pd.SetPoints(pts)
        self.box_pd.SetLines(lines)
        self.box_pd.Modified()
        self.box_act.VisibilityOn()
        self._break_arrows(tri, diag)
        return n

    def _break_arrows(self, tri, diag):
        """One red arrow onto every face (macro face at the current angle) breaking a symmetry (user, 2 Dec 2026: the
        last break could not be found in its box): the tip on the face's triangle closest to its centre, the arrow along
        the face's normal from outside, material_assign.break_arrow_frac of the model's diagonal long; at most
        material_assign.break_arrow_max arrows, the largest faces first."""
        L = float(self.P.get("material_assign.break_arrow_frac")) * diag
        nmax = int(self.P.get("material_assign.break_arrow_max"))
        T = self.fc.T[tri]
        A, B, C = self.fc.V[T[:, 0]], self.fc.V[T[:, 1]], self.fc.V[T[:, 2]]
        cr = np.cross(B - A, C - A)
        area = 0.5 * np.linalg.norm(cr, axis=1)
        cen = (A + B + C) / 3.0
        flab = self.lab[self.fc.tri_face[tri]]
        faces = np.unique(flab)
        tot = np.bincount(np.searchsorted(faces, flab), weights=area, minlength=len(faces))
        mid = 0.5 * (self.fc.V.min(0) + self.fc.V.max(0))
        app = vtk.vtkAppendPolyData()
        for f in faces[np.argsort(-tot)][:nmax]:
            k = np.flatnonzero(flab == f)
            w = area[k] / (area[k].sum() or 1.0)
            c = (cen[k] * w[:, None]).sum(0)
            tip = cen[k[np.argmin(np.linalg.norm(cen[k] - c, axis=1))]]        # on the surface of the face
            nrm = cr[k].sum(0)
            if np.linalg.norm(nrm) < 1e-12:
                nrm = tip - mid
            nrm = nrm / (np.linalg.norm(nrm) or 1.0)
            if nrm @ (tip - mid) < 0:                                         # from the outside of the model
                nrm = -nrm
            d = -nrm                                                           # tail outside, pointing at the face
            u = np.cross(d, [1.0, 0.0, 0.0] if abs(d[0]) < 0.9 else [0.0, 1.0, 0.0])
            u /= np.linalg.norm(u)
            v = np.cross(d, u)
            tail = tip - L * d
            M = vtk.vtkMatrix4x4()
            for i in range(3):
                M.SetElement(i, 0, d[i] * L)
                M.SetElement(i, 1, u[i] * L)
                M.SetElement(i, 2, v[i] * L)
                M.SetElement(i, 3, tail[i])
            src = vtk.vtkArrowSource()
            src.SetTipLength(0.3)
            src.SetTipRadius(0.08)
            src.SetShaftRadius(0.025)
            src.SetTipResolution(16)
            src.SetShaftResolution(12)
            t = vtk.vtkTransform()
            t.SetMatrix(M)
            tf = vtk.vtkTransformPolyDataFilter()
            tf.SetInputConnection(src.GetOutputPort())
            tf.SetTransform(t)
            app.AddInputConnection(tf.GetOutputPort())
        app.Update()
        self.arrow_act.GetMapper().SetInputData(app.GetOutput())
        self.arrow_act.VisibilityOn()

    def check_symmetry(self):
        """The symmetries the stages would use (found by S0 in the geometry, or the forced left/right mirror) tested
        against the current assignment, saved or not (MT.symmetry_check, the test of s1_po.prepare); the polygons on
        both sides of every material break are selected, so that they can be corrected (user, 2 Dec 2026)."""
        from PyQt5.QtGui import QCursor
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            r = MT.symmetry_check(self.P, self.name, self.fc, self.mats)
        except Exception as e:                                          # noqa: BLE001 -- S0 missing, open3d...
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Check symmetry", str(e))
            return
        QApplication.restoreOverrideCursor()
        if not r["syms"]:
            QMessageBox.information(self, "Check symmetry", "No symmetry to check: " + (
                "the mesh check (S0) found none in the geometry." if r["use_symmetry"] else
                "angles.use_symmetry is off."))
            return
        # report as a table (user, 2 Dec 2026: the plain text was hard to read)
        from html import escape
        tol_mm = 1e3 * float(self.P.get("mesh.symmetry_area_tol_m"))
        lim = 100 * MT.SYM_BREAK_MAX
        GREEN, ORANGE, RED = "#1e7b34", "#b36b00", "#b00020"
        rows, sel = [], np.zeros(self.fc.n_faces, bool)
        self._break_boxes(None)
        for x in r["syms"]:
            if x["break_share"] == 0.0:
                verdict, col = "✔ OK", GREEN
            elif x["forced"]:
                verdict, col = "⚠ forced, used anyway", ORANGE
            elif x["kept"]:
                verdict, col = "✔ used (small breaks)", ORANGE
            else:
                verdict, col = "✖ NOT USED", RED
            pairs = "<br>".join(f"{escape(m1)} ↔ {escape(m2)}: {a_ * 1e4:.1f} cm²" for (m1, m2), a_ in
                                sorted(x["pairs"].items(), key=lambda t: -t[1])) or "–"
            npol = int(x["polys"].sum())
            rows.append(
                f"<tr><td>{escape(x['name'])}{' <i>(forced)</i>' if x['forced'] else ''}</td>"
                f"<td style='color:{col}'><b>{verdict}</b></td>"
                f"<td align='right'>{100 * x['break_share']:.3f} %</td>"
                f"<td align='right'>{npol if npol else '–'}</td>"
                f"<td>{pairs}</td>"
                f"<td align='right'>{100 * x['geo_share']:.2f} %</td></tr>")
            sel |= x["polys"]
        html = ("<table cellspacing='0' cellpadding='5' border='1' style='border-collapse:collapse'>"
                "<tr style='background:#e8e8e8'><th>Symmetry</th><th>Verdict</th><th>Area changing<br>material</th>"
                "<th>Polygons<br>selected</th><th>Material pairs (area)</th><th>Geometry<br>unmatched</th></tr>"
                + "".join(rows) + "</table>"
                f"<p style='color:#555'>Used by the computation while at most {lim:.1f} % of the area changes "
                f"material. Geometry unmatched: area whose mirror image is farther than {tol_mm:g} mm from the "
                "surface, not counted as a material break.</p>")
        if sel.any():
            self.sel = sel
            nb = self._break_boxes(sel)
            self._colours()
            html += ("<p><b>The polygons on both sides of every material break are selected (yellow)</b>, in "
                     f"{nb} red box{'es' if nb > 1 else ''} seen through the model, a red arrow on each face: give each pair the same material, "
                     "then check again. A click beside the model clears the selection and the boxes.</p>")
        box = QMessageBox(QMessageBox.Information, "Check symmetry", html, QMessageBox.Ok, self)
        box.setTextFormat(Qt.RichText)
        box.exec_()

    def save(self):
        path = MT.save_assignment(self.P, self.name, self.mats, self.thick)
        self.dirty = False
        self._legend()
        QMessageBox.information(self, "Materials", f"Saved {os.path.basename(path)}.")

    def closeEvent(self, e):
        """The window's cross: the same path as Close and Esc (done asks about unsaved changes)."""
        e.ignore()
        self.reject()

    def done(self, r):
        """Every way of closing (Close, the window's cross, Esc) ends here: the 3D view released once, before the
        dialog goes (user, 2 Dec 2026: closing the editor often crashed the application)."""
        if self.dirty and r == QDialog.Rejected and not getattr(self, "_asked", False):
            self._asked = True
            q = QMessageBox.question(self, "Materials", "Save the changes before closing?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if q == QMessageBox.Cancel:
                self._asked = False
                return
            if q == QMessageBox.Save:
                self.save()
            self.dirty = False
        self._release_vtk()
        super().done(r)

    def _release_vtk(self):
        if getattr(self, "_vtk_done", False):
            return
        self._vtk_done = True
        try:
            for ev, oid in self._ids.items():
                self.iren.RemoveObserver(oid)
            self.iren.SetInteractorStyle(None)
            self.vtk.Finalize()
        except Exception:
            pass


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    app = QApplication(sys.argv)
    d = MaterialsEditor(None, argv[0])
    from ser.winsize import show_sized
    show_sized(d)                                     # the size of the main window (user, 2 Dec 2026)
    d.exec_()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
