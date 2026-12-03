#!/usr/bin/env python3
"""SER_GUI -- the RCS Calculator window: models, computation, results and checks without a console.

Models: the list models.names of ser_params.toml (only that line is ever rewritten, comments kept), the OBJ files in
models.dir, the state of every stage read from its stamp (ser.stamp): up to date, out of date, missing. Computation:
run_all.py in a separate process (out-of-date stages / selected models forced / images only), progress read from its
step counter, Stop ends the process tree. Results: the images the stages wrote, the reports, the interactive 3D view.
Preview: the selected model in 3D, beside the list (ser_preview). Checks: the engine checks s1 / s2 / s3_checks.py. Other parameters: ser_params.toml opened in the system editor.

  python ser_gui.py          (or the "RCS Calculator" launcher at the root of the repository)
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                                                        # noqa: E402
try:                                   # open3d before PyQt5: loaded after Qt its DLL fails to initialise (user, 2 Dec 2026:
    import open3d  # noqa: F401,E402    # Check symmetry of the materials editor); not needed elsewhere in this process
except ImportError:
    pass
from PyQt5.QtCore import QEvent, QProcess, QProcessEnvironment, Qt, QTimer                             # noqa: E402
from PyQt5.QtGui import QIcon, QPixmap                                    # noqa: E402
from PyQt5.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QApplication, QComboBox, QDialog, QFileDialog, QGroupBox,  # noqa: E402
                             QHBoxLayout, QHeaderView, QInputDialog, QLabel, QMainWindow, QMessageBox,
                             QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSplitter, QTableWidget,
                             QSizePolicy, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget, QFrame)

from ser import __version__                                               # noqa: E402
from ser.stages import name as stage_name                                 # noqa: E402
from ser.params import load                                               # noqa: E402

STAGES = [("S0", "{m}/S0/{m}_mesh.npz"), ("S2", "{m}/S2/{m}_S2.npz"),   # S1 not run by run_all (user, 2 Dec 2026)   # ser/outpaths.py
          ("S3", "{m}/S3/{m}_S3.npz")]
CHECKS = [(f"{stage_name(s)} engine", f"{s.lower()}_checks.py", f"_common/{s}/checks.md") for s in ("S1", "S2", "S3")] +          [("Materials", "materials_checks.py", "_common/S2/materials_checks.md")]          # step M2 (user 2 Dec 2026)
VIEWS = ("front", "side", "top", "three-quarter")
ICON = os.path.join(HERE, "assets", "icons", "rcs_calculator.png")
NAMES_RE = re.compile(r'^(names\s*=\s*\{\s*value\s*=\s*)\[[^\]]*\]', re.M)
MIRROR_RE = re.compile(r'^(force_mirror_x\s*=\s*\{\s*value\s*=\s*)\[[^\]]*\]', re.M)
REFINE_RE = re.compile(r'^(refine_off\s*=\s*\{\s*value\s*=\s*)\[[^\]]*\]', re.M)
GRID_RE = re.compile(r'^(grid_deg\s*=\s*\{\s*value\s*=\s*)\{[^}]*\}', re.M)      # models.grid_deg


def stage_state(P, out: str, m: str):
    """Per stage: (state, time of the result file, per-band states); state 'ok', 'stale', 'missing' or 'partial'
    (bands in different states, user 1 Dec 2026: S, Ku or both computed). S0 has no band."""
    from ser.stamp import band_state, current, of_npz
    from ser.materials import assign_path
    res = []
    try:
        cur = {st: current(P, m, st) for st, _ in STAGES}
    except FileNotFoundError:
        return [("missing", None, {})] * len(STAGES)
    for st, rel in STAGES:
        path = os.path.join(out, rel.format(m=m))
        t = os.path.getmtime(path) if os.path.exists(path) else None
        if st == "S0":
            try:
                with np.load(path) as z:
                    # as run_all.stale: a mesh check made before materials has no face index, which a model with
                    # materials needs (user, 2 Dec 2026: FR showed up to date and S1 stopped)
                    no_index = "tri_face" not in z.files and os.path.exists(assign_path(P, m))
                    res.append(("ok" if of_npz(z) == cur[st] and not no_index else "stale", t, {}))
            except Exception:                    # missing, or being written by a running stage
                res.append(("missing", None, {}))
            continue
        per = {b: band_state(P, m, st, path, b, cur[st]) for b in P.bands()}
        vals = set(per.values())
        state = vals.pop() if len(vals) == 1 else "partial"
        res.append((state, t if state != "missing" else None, per))
    return res


class BandPicker(QComboBox):
    """The bands to compute, ticked in a drop-down list that stays open while ticking (user, 2 Dec 2026: any
    combination of the sub-bands); the box shows the ticked bands ('S + C + X + Ku' when all)."""

    def __init__(self, bands, none_text="(no band)", checked=None):
        super().__init__()
        self.none_text = none_text
        from PyQt5.QtGui import QStandardItem, QStandardItemModel
        self.bands = list(bands)
        m = QStandardItemModel(self)
        for b in self.bands:
            it = QStandardItem(b)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setData(Qt.Checked if checked is None or b in checked else Qt.Unchecked, Qt.CheckStateRole)
            m.appendRow(it)
        self.setModel(m)
        self.setEditable(True)                          # a read-only line shows the summary
        self.lineEdit().setReadOnly(True)
        self.lineEdit().installEventFilter(self)
        self.view().viewport().installEventFilter(self)
        m.itemChanged.connect(lambda *_: self._summary())
        self._summary()

    def eventFilter(self, obj, ev):
        if obj is self.lineEdit() and ev.type() == QEvent.MouseButtonRelease:
            self.showPopup()                            # a click on the text opens the list
            return True
        if obj is self.view().viewport() and ev.type() == QEvent.MouseButtonRelease:
            idx = self.view().indexAt(ev.pos())
            if idx.isValid():                           # tick / untick, the list stays open
                it = self.model().itemFromIndex(idx)
                it.setCheckState(Qt.Unchecked if it.checkState() == Qt.Checked else Qt.Checked)
            return True
        return super().eventFilter(obj, ev)

    def checked(self) -> list:
        return [self.model().item(i).text() for i in range(self.model().rowCount())
                if self.model().item(i).checkState() == Qt.Checked]

    def _summary(self):
        c = self.checked()
        self.lineEdit().setText(" + ".join(c) if c else self.none_text)
        self.lineEdit().setCursorPosition(0)

    def hidePopup(self):
        super().hidePopup()
        self._summary()                                 # the combo puts the clicked row's text back otherwise


class StagePicker(BandPicker):
    """The stages recomputed by Recompute selected models (user, 3 Dec 2026), ticked in the same kind of list; only an
    unbroken run of stages can be ticked (S1 and S3 without S2 is not allowed): ticking a stage ticks those between it
    and the ticked ones, unticking a stage inside the run unticks the ones after it."""
    ORDER = ("S0", "S1", "S2", "S3")

    def __init__(self):
        self._fixing = False
        super().__init__(self.ORDER, "(no stage)")
        self.model().itemChanged.connect(self._fix)

    def _fix(self, it):
        if self._fixing:
            return
        self._fixing = True
        try:
            m = self.model()
            on = [m.item(i).checkState() == Qt.Checked for i in range(m.rowCount())]
            k = it.row()
            idx = [i for i, v in enumerate(on) if v]
            if on[k] and idx:                          # ticked: fill the gap to the other ticked stages
                lo, hi = min(idx), max(idx)
                want = [lo <= i <= hi for i in range(len(on))]
            elif idx and min(idx) < k < max(idx):      # unticked inside the run: the stages after it go too
                want = [v and i < k for i, v in enumerate(on)]
            else:
                want = on
            for i, v in enumerate(want):
                if v != on[i]:
                    m.item(i).setCheckState(Qt.Checked if v else Qt.Unchecked)
        finally:
            self._fixing = False
        self._summary()


def band_text(x, sym) -> str:
    """Table cell of a stage: the bands it is up to date for, then the bands out of date (user, 1 Dec 2026), e.g.
    '✔ S+Ku', '✔ S', '✔ S  ⟳ Ku', '⟳ S+Ku'; '✖' when no band is computed. The mesh check has no band."""
    state, _, per = x
    if not per:
        return sym[state]
    ok = [k for k, v in per.items() if v == "ok"]
    old = [k for k, v in per.items() if v == "stale"]
    parts = ([f"✔ {'+'.join(ok)}"] if ok else []) + ([f"⟳ {'+'.join(old)}"] if old else [])
    return "  ".join(parts) or "✖"


def _time_text(tt, x) -> str:
    """'  (53 s)' after a stage cell: the wall time of its last computation, its bands named when not every band
    was computed then ('  (Ku 30 s)'); nothing when the stage is missing or never timed (user, 2 Dec 2026)."""
    from ser import stage_times
    if not tt or x[0] == "missing":
        return ""
    bands = tt.get("bands") or []
    present = [b for b, v in (x[2] or {}).items() if v != "missing"]       # the bands the cell names
    every = not bands or set(bands) >= set(present)
    return f"  ({'' if every else '/'.join(bands) + ' '}{stage_times.text(tt['s'])})"


def _date_text(x) -> str:
    """'  2026-12-03 22:53' after a stage cell: the time its result file was written (user, 3 Dec 2026, in place of
    the Last computed column); nothing when the stage is missing."""
    return f"  {time.strftime('%Y-%m-%d %H:%M', time.localtime(x[1]))}" if x[1] else ""


_FACES = {}


def source_faces(path: str):
    """Number of faces of an OBJ file (cached on its size and date: the files are large)."""
    if not os.path.exists(path):
        return None
    key = (path, os.path.getsize(path), os.path.getmtime(path))
    if key not in _FACES:
        with open(path, "rb") as fh:
            _FACES[key] = sum(1 for line in fh if line.startswith(b"f "))
    return _FACES[key]


def triangles(out: str, m: str):
    path = os.path.join(out, m, "S0", f"{m}_mesh.npz")
    if not os.path.exists(path):
        return None
    try:
        with np.load(path) as z:
            return int(z["T"].shape[0])
    except Exception:                            # being written by the mesh check
        return None


# one style for the column headers and the group titles above them (user, 2 Dec 2026: the group row belongs to the
# table; a line under the column headers, missing with the native Windows header)
HEAD_CSS = ("background: palette(button); border: none; border-right: 1px solid palette(mid);"
            " border-bottom: 1px solid palette(mid); padding: 2px 4px;")


class GroupHeader(QWidget):
    """A row of group titles above the column headers of a table (user, 2 Dec 2026: Info, Computation parameters,
    Results), each over its columns; it follows the column widths, the handles and the horizontal scroll. A group
    with an empty title fills the header row over columns without a group."""

    def __init__(self, table, groups):
        super().__init__()
        self.table, self.groups = table, groups             # groups: (title, first column, last column)
        self.labels = []
        for title, _, _ in groups:
            lab = QLabel(title, self)
            lab.setAlignment(Qt.AlignCenter)
            lab.setStyleSheet("QLabel { " + HEAD_CSS + " font-weight: bold; }")
            self.labels.append(lab)
        self.setFixedHeight(self.fontMetrics().height() + 8)
        hh = table.horizontalHeader()
        hh.sectionResized.connect(self.place)
        hh.geometriesChanged.connect(self.place)
        table.horizontalScrollBar().valueChanged.connect(self.place)

    def place(self, *_):
        t, hh = self.table, self.table.horizontalHeader()
        x0 = t.frameWidth() + (t.verticalHeader().width() if t.verticalHeader().isVisible() else 0)
        for lab, (_, a, b) in zip(self.labels, self.groups):
            x = hh.sectionViewportPosition(a)
            w = sum(hh.sectionSize(c) for c in range(a, b + 1))
            lab.setGeometry(x0 + x, 0, w, self.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.place()


class TextDialog(QDialog):
    def __init__(self, parent, title: str, path: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(1000, 750)
        lay = QVBoxLayout(self)
        tb = QTextBrowser()
        txt = open(path, encoding="utf-8").read() if os.path.exists(path) else f"No such file yet:\n{path}"
        if path.endswith(".md") and hasattr(tb, "setMarkdown"):
            tb.setMarkdown(txt)
        else:
            tb.setPlainText(txt)
        lay.addWidget(tb)
        b = QPushButton("Close")
        b.clicked.connect(self.accept)
        lay.addWidget(b, alignment=Qt.AlignRight)


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"RCS Calculator ({__version__})")
        if os.path.exists(ICON):
            self.setWindowIcon(QIcon(ICON))
        self.resize(1250, 980)
        self.proc = None
        self.proc_label = ""
        self.after = None
        self.progress_file = None
        self.image_path = None
        self.fit = True

        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        split = QSplitter(Qt.Vertical)
        lay.addWidget(split)
        self.outer_split = split

        # ---------------------------------------------------------------- models
        # models and computation in a splitter of their own: a handle between them resizes the Models box by hand
        # (user, 1 Dec 2026); the box opens at the size of its table, never with a scroll bar (fit_models)
        top = QSplitter(Qt.Vertical)
        self.top_split = top
        g = QGroupBox("Models")
        self.models_box = g
        gl = QVBoxLayout(g)
        # the source OBJ (the file managed here, watched by the stamps) and the corrected mesh written by the mesh
        # check, the one every computation uses (user, 1 Dec 2026: the two were mixed in one column)
        # names of 2 Dec 2026 (user): Half (mirror X) -> Render half (mirror X); Refine curves -> Faceted object (no
        # auto-smoothing), ticked = NOT refined (models.refine_off), the reverse of the former box
        self.cols = ["Name", "Source OBJ", "Source faces", "Corrected mesh", "Mesh triangles", "Render half (mirror X)",
                     "Faceted object (no auto-smoothing)", "Angular step (°)"]
        self.mirror_col = self.cols.index("Render half (mirror X)")
        self.refine_col = self.cols.index("Faceted object (no auto-smoothing)")   # models.refine_off
        self.step_col = self.cols.index("Angular step (°)")          # models.grid_deg, free entry (user, 2 Dec 2026)
        # no Last computed column (user, 3 Dec 2026): each stage cell carries the date of its result file
        self.table = QTableWidget(0, len(self.cols) + len(STAGES))
        self.table.setHorizontalHeaderLabels(self.cols + [stage_name(s) for s, _ in STAGES])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        # only the Angular step cells are editable (their items alone carry ItemIsEditable)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.AnyKeyPressed)
        # columns sized to their contents, then resizable by hand with the handles between the headers (user, 2 Dec
        # 2026): a column the user has set keeps its width at every refresh; double-click a handle to fit it again
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setStretchLastSection(True)
        self._user_cols = set()
        self._auto_sizing = False
        hh.sectionResized.connect(self._on_col_resized)
        hh.sectionHandleDoubleClicked.connect(self._user_cols.discard)
        self.table.verticalHeader().setVisible(False)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)   # columns widened past the box
        self.table.setSizeAdjustPolicy(QAbstractScrollArea.AdjustToContents)
        self.table.itemSelectionChanged.connect(self.on_select)
        self.table.itemChanged.connect(self.on_item_changed)
        # the table and, on its right, the interactive 3D preview of the selected model, a handle between them sets
        # the width (user, 1 Dec 2026; ser_preview)
        # group titles over the column headers (user, 2 Dec 2026); the group row and the
        # table in ONE frame (the table's own), the column headers in the same style
        n_info, n_par = 5, 3
        nc = self.table.columnCount()
        self.groups = GroupHeader(self.table, [("Info", 0, n_info - 1),
                                               ("Computation parameters", n_info, n_info + n_par - 1),
                                               ("Results", n_info + n_par, nc - 1)])
        self.table.horizontalHeader().setStyleSheet("QHeaderView::section { " + HEAD_CSS + " }")
        tw = QFrame()
        tw.setFrameShape(self.table.frameShape())
        tw.setFrameShadow(self.table.frameShadow())
        tw.setLineWidth(self.table.lineWidth())
        tw.setMidLineWidth(self.table.midLineWidth())
        self.table.setFrameShape(QFrame.NoFrame)
        from ser_preview import Preview
        self.preview = Preview(frame_like=tw)
        tl = QVBoxLayout(tw)
        fw = tw.frameWidth()
        tl.setContentsMargins(fw, fw, fw, fw)
        tl.setSpacing(0)
        tl.addWidget(self.groups)
        tl.addWidget(self.table)
        hs = QSplitter(Qt.Horizontal)
        hs.addWidget(tw)
        hs.addWidget(self.preview)
        hs.setStretchFactor(0, 1)
        hs.setChildrenCollapsible(False)
        self.models_split = hs
        gl.addWidget(hs, 1)
        row = QHBoxLayout()
        for text, fn in (("Add model…", self.add_model), ("Replace OBJ…", self.replace_obj),
                         ("Remove from list", self.remove_model), ("Materials editor", self.edit_materials),
                         ("Open models folder", self.open_models),
                         ("Edit parameters…", self.edit_params), ("Refresh", self.refresh)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        gl.addLayout(row)
        top.addWidget(g)

        # ---------------------------------------------------------------- computation
        g = QGroupBox("Computation")
        gl = QVBoxLayout(g)
        row = QHBoxLayout()
        self.run_buttons = []
        for text, fn in (("Compute what is out of date", self.compute_stale),
                         ("Recompute selected models", self.compute_force),
                         ("Redraw images", self.redraw_images)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.run_buttons.append(b)
            if fn == self.compute_force:              # the stages it recomputes, ticked (user, 3 Dec 2026)
                self.stage_run = StagePicker()
                self.stage_run.setMinimumContentsLength(14)
                self.stage_run.setToolTip("Stages recomputed by Recompute selected models, for the selected models "
                                          "and the ticked bands (an unbroken run of stages); the earlier stages are "
                                          "not recomputed, their stored results are used even out of date")
                row.addWidget(self.stage_run)
        row.addSpacing(12)
        row.addWidget(QLabel("Bands"))                 # any combination, ticked (user, 2 Dec 2026)
        self.band_run = BandPicker(load().bands())
        self.band_run.setMinimumContentsLength(16)
        self.band_run.setToolTip("Bands to compute (tick them in the list); the others already computed are kept, "
                                 "each with its own state")
        row.addWidget(self.band_run)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop)
        row.addWidget(self.stop_btn)
        row.addStretch(1)
        gl.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setFormat("idle")
        self.bar.setValue(0)
        # fixed size whatever the text: text centred inside the bar (the Windows style puts it to the right
        # and shrinks the bar as the text grows), full width, constant height (user, 3 Dec 2026)
        self.bar.setAlignment(Qt.AlignCenter)
        self.bar.setTextVisible(True)
        self.bar.setFixedHeight(22)
        self.bar.setMinimumWidth(1)
        self.bar.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        gl.addWidget(self.bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        gl.addWidget(self.log)
        row = QHBoxLayout()
        row.addWidget(QLabel("Engine checks:"))
        for text, script, rep in CHECKS:
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, s=script, r=rep, t=text: self.run_check(t, s, r))
            row.addWidget(b)
            self.run_buttons.append(b)
            b2 = QPushButton("report")
            b2.clicked.connect(lambda _=False, r=rep, t=text: self.show_text(f"{t} checks", os.path.join(self.out, r)))
            row.addWidget(b2)
        row.addStretch(1)
        gl.addLayout(row)
        top.addWidget(g)
        split.addWidget(top)

        # ---------------------------------------------------------------- results
        g = QGroupBox("Results")
        gl = QVBoxLayout(g)
        row = QHBoxLayout()
        row.addWidget(QLabel("Model"))
        self.m_combo = QComboBox()
        row.addWidget(self.m_combo)
        row.addWidget(QLabel("Stage"))
        self.st_combo = QComboBox()
        for s in ("S3", "S2", "S1"):                    # explicit names shown, stage ids kept as data
            self.st_combo.addItem(stage_name(s), s)
        row.addWidget(self.st_combo)
        row.addWidget(QLabel("Band"))
        self.b_combo = QComboBox()
        row.addWidget(self.b_combo)
        row.addSpacing(20)
        self.img_buttons = QHBoxLayout()
        row.addLayout(self.img_buttons)
        row.addStretch(1)
        gl.addLayout(row)
        for kind in ("Map HH", "Map VV", "Map HV", "Polar cuts") + tuple(f"Bubble {v}" for v in VIEWS):
            b = QPushButton(kind)
            b.clicked.connect(lambda _=False, k=kind: self.show_image(k))
            self.img_buttons.addWidget(b)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.img = QLabel("Select a model, a stage, a band and an image.")
        self.img.setAlignment(Qt.AlignCenter)
        self.scroll.setWidget(self.img)
        self.scroll.setMinimumHeight(380)
        # full-screen button inside the picture frame, top right corner (user, 1 Dec 2026)
        self.full_btn = QPushButton("Full screen", self.scroll)
        self.full_btn.setToolTip("Results box alone on the whole screen (Esc or the same button to come back)")
        self.full_btn.setCursor(Qt.PointingHandCursor)
        self.full_btn.clicked.connect(self.toggle_full)
        self.full_btn.raise_()
        self.scroll.installEventFilter(self)
        gl.addWidget(self.scroll, 1)
        row = QHBoxLayout()
        for text, fn in (("Fit / actual size", self.toggle_fit), (f"{stage_name('S0')} report", self.s0_report),
                         ("Stage report", self.stage_report), ("Interactive 3D view", self.view3d),
                         ("Open results folder", self.open_results)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)

        row.addStretch(1)
        self.img_name = QLabel("")
        row.addWidget(self.img_name)
        gl.addLayout(row)
        split.addWidget(g)
        split.setSizes([430, 550])
        for s in (split, top):                          # plain handles (the grey bars removed, user 1 Dec 2026)
            s.setChildrenCollapsible(False)
        for c in (self.m_combo, self.st_combo, self.b_combo):
            c.currentIndexChanged.connect(lambda _=0: self.image_path and self.show_image(self.last_kind))
        self.last_kind = "Map HH"

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_progress)
        self.refresh()

    # ------------------------------------------------------------------ helpers
    @property
    def out(self):
        return self.P.path_of("tool.out_dir")

    def names(self):
        return list(self.P.get("models.names"))

    def selected(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [self.table.item(r, 0).text() for r in rows]

    def refresh(self):
        self.P = load()
        names = self.names()
        mdir = self.P.path_of("models.dir")
        self.table.setRowCount(len(names))
        sym = {"ok": "✔", "stale": "⟳", "missing": "✖"}
        tip = {"ok": "up to date", "stale": "out of date (OBJ, parameters or the model's materials changed)", "missing": "not computed"}
        from ser.stamp import forced_mirror
        from ser import stage_times
        mirrored = set(forced_mirror(self.P))
        from ser.stamp import refine_off
        unrefined = set(refine_off(self.P))
        from ser.stamp import model_grid
        times = stage_times.read(self.out)                # last wall time of every stage (user, 2 Dec 2026)
        self.table.blockSignals(True)
        for r, m in enumerate(names):
            obj = os.path.join(mdir, f"{m}.obj")
            st = stage_state(self.P, self.out, m) if os.path.exists(obj) else [("missing", None, {})] * len(STAGES)
            tri = triangles(self.out, m)
            fix = f"{m}{self.P.get('models.repaired_suffix')}.obj"
            nf = source_faces(obj)
            cells = [m, f"{m}.obj" if os.path.exists(obj) else f"{m}.obj (missing!)",
                     f"{nf:,}".replace(",", " ") if nf else "–",
                     fix if os.path.exists(os.path.join(mdir, fix)) else "–",
                     f"{tri:,}".replace(",", " ") if tri else "–", "", "", f"{model_grid(self.P, m):g}"] + \
                    [band_text(x, sym) + _time_text(times.get(m, {}).get(s_), x) + _date_text(x) for x, (s_, _) in zip(st, STAGES)]
            for c, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if c != self.step_col:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                k = c - len(self.cols)
                if 0 <= k < len(STAGES):
                    it.setTextAlignment(Qt.AlignCenter)
                    tt = times.get(m, {}).get(STAGES[k][0])
                    it.setToolTip(("; ".join(f"{b}: {tip[v]}" for b, v in st[k][2].items()) if st[k][2]
                                   else tip.get(st[k][0], "")) +
                                  ((f"\nlast computation: {tt['when']}" + (f", {'/'.join(tt['bands'])}" if tt["bands"] else "")
                                    + f", {stage_times.text(tt['s'])}") if tt else ""))
                elif c == self.mirror_col:            # forced left/right mirror (models.force_mirror_x), editable
                    it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                    it.setCheckState(Qt.Checked if m in mirrored else Qt.Unchecked)
                    it.setToolTip("Compute half the directions and mirror the other side (x -> -x), even when the "
                                  "mesh check did not find the model exactly symmetric (about twice faster, approximate)")
                elif c == self.refine_col:            # curved-surface refinement of S0 (models.refine_off), editable
                    it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                    it.setCheckState(Qt.Checked if m in unrefined else Qt.Unchecked)
                    it.setToolTip("Ticked: the mesh is used as it is, its shallow folds are true edges (faceted shape "
                                  "such as the F-117A, which came out rounded). Unticked: the mesh check refines the "
                                  "curved surfaces (faces meeting at less than physics.sharp_edge_deg, e.g. the sides "
                                  "of a cylinder)")
                elif c == self.step_col:              # angular step of the model's grid (models.grid_deg), editable
                    it.setTextAlignment(Qt.AlignCenter)
                    it.setToolTip("Angular step of the az / el grid of this model, 0.1 to 10 deg (double-click to "
                                  "type it; rounded to the nearest divisor of 30 deg). Cost ~ 1 / step^2: 0.5 deg = "
                                  "about 3 x the time of 1 deg, 0.1 deg = about 60 x. At 0.25 deg and below there is no "
                                  "fine nose cone / side band (the grid is as fine); the RCS bubble is drawn on a grid "
                                  "of about 1 deg, the maps and polar cuts at the full step")
                elif c in (2, 4):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        self.fit_columns()
        cur = self.m_combo.currentText()
        self.m_combo.blockSignals(True)
        self.m_combo.clear()
        self.m_combo.addItems(names)
        if cur in names:
            self.m_combo.setCurrentText(cur)
        self.m_combo.blockSignals(False)
        bands = list(self.P.bands())
        if [self.b_combo.itemText(i) for i in range(self.b_combo.count())] != bands:
            self.b_combo.blockSignals(True)
            self.b_combo.clear()
            self.b_combo.addItems(bands)
            self.b_combo.setCurrentIndex(len(bands) - 1)
            self.b_combo.blockSignals(False)
        self.fit_models()
        if hasattr(self, "preview"):
            self.update_preview()

    def _on_col_resized(self, col, _old, _new):
        if not self._auto_sizing:
            self._user_cols.add(col)
            QTimer.singleShot(0, self.fit_models)              # a horizontal scroll bar may have appeared

    def fit_columns(self):
        """Every column the user has not resized by hand at the width of its contents."""
        self._auto_sizing = True
        try:
            for c in range(self.table.columnCount() - 1):             # the last one stretches
                if c not in self._user_cols:
                    self.table.resizeColumnToContents(c)
        finally:
            self._auto_sizing = False

    def fit_models(self):
        """Models box at the size of its table (every row shown, no scroll bar): this is its minimum, the handle below
        it can only make it taller."""
        t = self.table
        h = t.horizontalHeader().height() + sum(t.rowHeight(r) for r in range(t.rowCount())) + 2 * t.frameWidth()
        if t.horizontalScrollBar().maximum() > 0:          # columns wider than the box: room for the scroll bar
            h += t.horizontalScrollBar().sizeHint().height()
        t.setMinimumHeight(h)
        t.setMaximumHeight(16777215)
        need = self.models_box.sizeHint().height()
        self.models_box.setMinimumHeight(need)
        sizes = self.top_split.sizes()
        if sum(sizes) and sizes[0] < need:
            self.top_split.setSizes([need, max(sum(sizes) - need, 1)])
        if not getattr(self, "_fitted", False) and sum(sizes):  # first layout: exactly the table's size
            self._fitted = True
            self.top_split.setSizes([need, max(sum(sizes) - need, 1)])
            QTimer.singleShot(0, self.square_preview)          # once the layout is done (widest preview)

    def square_preview(self):
        """At launch the 3D preview takes every pixel the table does not need to show all its columns at their
        contents' width (user, 2 Dec 2026; square before, 1 Dec 2026); the handle beside it still moves afterwards."""
        t, hh = self.table, self.table.horizontalHeader()
        last = t.columnCount() - 1                                     # it stretches: its contents' width
        cols = sum(hh.sectionSize(c) for c in range(last)) + max(t.sizeHintForColumn(last), hh.sectionSizeHint(last),
                                                                hh.minimumSectionSize())
        # the box around the table: its frame and the same width of margin inside it (both sides), the table's own
        need = cols + t.width() - t.viewport().width() + (self.models_split.widget(0).width() - t.width()) + 2  # +2: the
        # splitter rounds the sizes it is given (1 px short measured, 2 Dec 2026)
        w = sum(self.models_split.sizes())
        side = max(w - need, self.preview.minimumSizeHint().width(), 1)
        self.models_split.setSizes([max(w - side, 1), side])

    def showEvent(self, e):
        super().showEvent(e)
        self.fit_models()

    def on_select(self):
        sel = self.selected()
        if len(sel) == 1:
            self.m_combo.setCurrentText(sel[0])
        self.update_preview()

    def update_preview(self):
        """The 3D preview shows the first selected model (redrawn only when its mesh or the parameters change)."""
        sel = self.selected()
        self.preview.show_model(self.P, self.out, sel[0] if sel else None)

    def write_names(self, names):
        path = self.P.path
        txt = open(path, encoding="utf-8").read()
        new = "[" + ", ".join(f'"{n}"' for n in names) + "]"
        txt2, n = NAMES_RE.subn(lambda mo: mo.group(1) + new, txt, count=1)
        if n != 1:
            raise RuntimeError(f"{path}: the line models.names was not found")
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(txt2)

    def step_estimate(self, m: str, old: float, new: float) -> str:
        """Expected time, memory and disk of the model's S2 and S3 at the new angular step, every band, from the
        measured times scaled by the number of directions (run_all.estimate)."""
        import run_all
        from ser import stage_times
        from ser.frame import n_directions
        times = stage_times.read(self.out)
        bands = list(self.P.bands())
        t_old = sum(run_all.estimate(self.P, self.out, times, m, st, bands, old) for st in ("S2", "S3"))
        t_new = sum(run_all.estimate(self.P, self.out, times, m, st, bands, new) for st in ("S2", "S3"))
        n_new = n_directions(self.P, new)
        nf, nb = int(self.P.get("frequencies.n_points_per_band")), int(self.P.get("physics.max_bounces"))
        ram = n_new * nf * 4 * 16 * (1 + nb) / 2 ** 30                 # complex S and S per bounce order, one band
        disk = 0.0
        for st in ("S2", "S3"):
            f_ = os.path.join(self.out, m, st, f"{m}_{st}.npz")
            if os.path.exists(f_):
                disk += os.path.getsize(f_) * n_new / n_directions(self.P, old) / 2 ** 30
        tt = lambda s_: (f"{s_ / 3600:.1f} h" if s_ >= 3600 else f"{s_ / 60:.0f} min" if s_ >= 60 else f"{s_:.0f} s")
        n_txt = f"{n_new:,}".replace(",", " ")
        return (f"{m}: {old:g}° -> {new:g}°, {n_txt} directions per band.\n\n"
                f"Multiple bounces + edges, {' + '.join(bands)}: about {tt(t_new)} (now about {tt(t_old)}).\n"
                f"Memory during the computation: about {ram:.1f} GB per band.\n"
                + (f"Results on disk: about {disk:.1f} GB.\n" if disk else "")
                + "\nIts results become out of date.")

    def on_step_changed(self, it):
        """A new angular step typed for a model: rounded to a valid step, estimate, confirmation, models.grid_deg."""
        from ser.stamp import grid_overrides, model_grid, snap_grid
        m = self.table.item(it.row(), 0).text()
        old = model_grid(self.P, m)
        try:
            x = float(it.text().replace(",", ".").replace("°", "").strip())
        except ValueError:
            QMessageBox.warning(self, "Angular step", f"'{it.text()}' is not a number (0.1 to 10 deg).")
            self.refresh()
            return
        new = snap_grid(x)
        if abs(new - old) < 1e-12:
            self.refresh()
            return
        if self.proc is not None:                    # a parameter change during a run would mix the stamps
            QMessageBox.information(self, "Angular step", "Wait for the computation to end (or stop it) first.")
            self.refresh()
            return
        note = "" if abs(new - x) < 1e-12 else f"{x:g}° rounded to {new:g}° (a divisor of 30°).\n\n"
        if not self.ask("Angular step", note + self.step_estimate(m, old, new) + "\n\nApply?"):
            self.refresh()
            return
        cur = grid_overrides(self.P)
        if abs(new - float(self.P.get("angles.grid_deg"))) < 1e-12:
            cur.pop(m, None)                            # back to the default: no entry
        else:
            cur[m] = new
        path = self.P.path
        txt = open(path, encoding="utf-8").read()
        body = "{" + ", ".join(f'"{k}" = {v:g}' for k, v in sorted(cur.items())) + "}"
        txt2, n = GRID_RE.subn(lambda mo: mo.group(1) + body, txt, count=1)
        if n != 1:
            QMessageBox.warning(self, "Angular step", f"{path}: the line models.grid_deg was not found")
            self.refresh()
            return
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(txt2)
        self.log.appendPlainText(f"{m}: angular step {old:g}° -> {new:g}° (models.grid_deg)"
                                 + (f", typed {x:g}°" if abs(new - x) > 1e-12 else "") + "; its results are now out of date")
        self.refresh()

    def on_item_changed(self, it):
        """The Render half (mirror X) or Faceted object box of a model: rewrite models.force_mirror_x or models.refine_off
        (only that line); the model's results become out of date."""
        if it.column() == self.step_col:
            QTimer.singleShot(0, lambda: self.on_step_changed(it))   # after the editor has closed
            return
        if it.column() == self.mirror_col:
            from ser.stamp import forced_mirror as cur_list
            title, key, rx, add = "Render half (mirror X)", "models.force_mirror_x", MIRROR_RE, it.checkState() == Qt.Checked
        elif it.column() == self.refine_col:
            from ser.stamp import refine_off as cur_list
            title, key, rx, add = ("Faceted object (no auto-smoothing)", "models.refine_off", REFINE_RE,
                                  it.checkState() == Qt.Checked)
        else:
            return
        if self.proc is not None:                    # a parameter change during a run would mix the stamps
            QMessageBox.information(self, title, "Wait for the computation to end (or stop it) first.")
            self.refresh()
            return
        m = self.table.item(it.row(), 0).text()
        cur = cur_list(self.P)
        new = sorted(set(cur) | {m}) if add else [x for x in cur if x != m]
        if new == cur:
            return
        path = self.P.path
        txt = open(path, encoding="utf-8").read()
        txt2, n = rx.subn(lambda mo: mo.group(1) + "[" + ", ".join(f'"{x}"' for x in new) + "]", txt, count=1)
        if n != 1:
            QMessageBox.warning(self, title, f"{path}: the line {key} was not found")
            return
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(txt2)
        what = ({True: "forced", False: "not forced"} if rx is MIRROR_RE else
                {True: "faceted, not refined", False: "curves refined"})[m in new]
        self.log.appendPlainText(f"{m}: {title} -> {what} ({key}); its results are now out of date")
        self.refresh()

    def ask(self, title, text):
        return QMessageBox.question(self, title, text, QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes

    def show_text(self, title, path):
        TextDialog(self, title, path).exec_()

    # ------------------------------------------------------------------ models
    def add_model(self):
        src, _ = QFileDialog.getOpenFileName(self, "Add a 3D model (OBJ in the ship frame: nose +Z, metres; else prepare_model.py first)", "", "OBJ (*.obj)")
        if not src:
            return
        name, ok = QInputDialog.getText(self, "Model name", "Name of the model (letters, digits, _ ):",
                                        text=os.path.splitext(os.path.basename(src))[0])
        name = name.strip()
        if not ok or not name:
            return
        if not re.fullmatch(r"[A-Za-z0-9_\-]+", name) or name.endswith("_S0_repaired"):
            QMessageBox.warning(self, "Model name", "Use letters, digits, '_' or '-' only (and not *_S0_repaired).")
            return
        dst = os.path.join(self.P.path_of("models.dir"), f"{name}.obj")
        if os.path.exists(dst) and os.path.abspath(dst) != os.path.abspath(src):
            if not self.ask("Add model", f"{os.path.basename(dst)} already exists in the models folder. Replace it?"):
                return
        if os.path.abspath(dst) != os.path.abspath(src):
            shutil.copy2(src, dst)
        names = self.names()
        if name not in names:
            self.write_names(names + [name])
        self.refresh()
        self.log.appendPlainText(f"model {name} added ({src} -> {dst}); 'Compute what is out of date' computes it.")

    def replace_obj(self):
        sel = self.selected()
        if len(sel) != 1:
            QMessageBox.information(self, "Replace OBJ", "Select one model in the table first.")
            return
        src, _ = QFileDialog.getOpenFileName(self, f"New OBJ for {sel[0]}", "", "OBJ (*.obj)")
        if not src:
            return
        dst = os.path.join(self.P.path_of("models.dir"), f"{sel[0]}.obj")
        if not self.ask("Replace OBJ", f"Replace models/{sel[0]}.obj by\n{src}?\n(the old file is overwritten)"):
            return
        shutil.copy2(src, dst)
        self.refresh()
        self.log.appendPlainText(f"models/{sel[0]}.obj replaced; its stages are now out of date.")

    def remove_model(self):
        sel = self.selected()
        if not sel:
            QMessageBox.information(self, "Remove", "Select the models to remove from the list first.")
            return
        if not self.ask("Remove from list", f"Remove {', '.join(sel)} from models.names?\n"
                                            "No file is deleted (OBJ and results stay)."):
            return
        self.write_names([n for n in self.names() if n not in sel])
        self.refresh()

    def edit_materials(self):
        """The materials of the selected model's faces (ser_materials_editor; step M1, user 2 Dec 2026)."""
        sel = self.selected()
        if len(sel) != 1:
            QMessageBox.information(self, "Materials", "Select one model first.")
            return
        from ser_materials_editor import MaterialsEditor
        ed = MaterialsEditor(self, sel[0])
        show_sized(ed)                                # the size of the main window (user, 2 Dec 2026)
        ed.exec_()
        ed.deleteLater()                             # destroyed now, its 3D view already released (done)
        self.preview.key = None                       # redraw the preview with the new materials
        self.refresh()

    def open_models(self):
        os.startfile(self.P.path_of("models.dir"))

    def edit_params(self):
        os.startfile(self.P.path)

    # ------------------------------------------------------------------ processes
    def busy(self, on: bool):
        for b in self.run_buttons:
            b.setEnabled(not on)
        self.band_run.setEnabled(not on)
        self.stop_btn.setEnabled(on)

    def start(self, label, args, progress_file, after=None):
        if self.proc is not None:
            return
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(HERE)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read_out)
        self.proc.finished.connect(self.done)
        self.proc_label, self.after, self.progress_file = label, after, progress_file
        self.results_sig = self.results_signature()   # the table follows the results written during the run
        self.t0 = time.time()
        self._bar_frac = 0.0
        self.log.appendPlainText(f"--- {label}: {' '.join(args)}")
        self.bar.setRange(0, 0)
        self.bar.setFormat(label)
        self.busy(True)
        # the whole system environment (USERPROFILE, PATH, CUDA...): processEnvironment() of a new QProcess is EMPTY,
        # so the child got PYTHONUNBUFFERED alone and matplotlib failed ("Could not determine home directory")
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        self.proc.setProcessEnvironment(env)
        self.proc.start(sys.executable.replace("pythonw.exe", "python.exe"), ["-u"] + args)
        self.timer.start(1000)

    def read_out(self):
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        for line in data.splitlines():
            if line.strip() and not line.startswith(("Warp ", "   ", "Module ")):
                self.log.appendPlainText(line)

    def results_signature(self):
        """Dates of every result file of the listed models (mesh check, stages): a change = a stage finished."""
        sig = []
        for m in self.names():
            for _, rel in STAGES:
                pth = os.path.join(self.out, rel.format(m=m))
                sig.append(os.path.getmtime(pth) if os.path.exists(pth) else 0.0)
        return tuple(sig)

    def poll_progress(self):
        el = time.time() - self.t0
        # live table (user, 1 Dec 2026): as soon as a stage writes its result, the table shows it, during the run
        sig = self.results_signature()
        if sig != getattr(self, "results_sig", None):
            self.results_sig = sig
            self.refresh()
        if self.progress_file and os.path.exists(self.progress_file) and os.path.getmtime(self.progress_file) >= self.t0 - 1:
            try:
                allx = open(self.progress_file, encoding="utf-8").readlines()
            except OSError:
                allx = []
            prog = [ln for ln in allx if ln.startswith("progress ")]
            if prog and self.show_progress(prog[-1], el):
                return
            lines = [ln for ln in allx if ln.startswith("step ")]
            if lines:
                mo = re.match(r"step (\d+)/(\d+)\s+[\d.]+ s\s+(.*)", lines[-1])
                if mo:
                    n, tot, what = int(mo.group(1)), int(mo.group(2)), mo.group(3).strip()
                    self.bar.setRange(0, tot)
                    self.bar.setValue(n)
                    self.bar.setFormat(f"step {n}/{tot} · {what} · {int(el // 60)} min {int(el % 60):02d} s")
                    return
        self.bar.setFormat(f"{self.proc_label} · {int(el // 60)} min {int(el % 60):02d} s")

    def show_progress(self, line: str, el: float) -> bool:
        """Bar from a run_all 'progress' line (user, 2 Dec 2026): fraction weighted by the expected durations, moved
        every second at the measured rate of the step running, never past the end of its current sub-step and never
        backwards; time left."""
        mo = re.match(r"progress ([\d.]+) cap ([\d.]+) rate (\S+) t ([\d.]+) el \d+ left (\d+) \| (.*)", line)
        if not mo:
            return False
        frac, cap, rate, t, left = (float(mo.group(i)) for i in range(1, 6))
        what = mo.group(6).strip()
        now = time.time()
        f = min(frac + rate * max(now - t, 0.0), max(cap, frac))
        self._bar_frac = max(getattr(self, "_bar_frac", 0.0), min(f, 1.0))
        left = max(left - max(now - t, 0.0), 0.0)
        self.bar.setRange(0, 1000)
        self.bar.setValue(int(round(1000 * self._bar_frac)))
        lt = (f"{int(left // 3600)} h {int(left % 3600 // 60):02d} min" if left >= 3600 else
              f"{int(left // 60)} min {int(left % 60):02d} s")
        self.bar.setFormat(f"{100 * self._bar_frac:.1f} % · {what} · {int(el // 60)} min {int(el % 60):02d} s"
                           f" · about {lt} left")
        return True

    def done(self, code, _status):
        self.timer.stop()
        el = time.time() - self.t0
        ok = code == 0
        self.log.appendPlainText(f"--- {self.proc_label}: {'finished' if ok else f'stopped or failed (exit {code})'} "
                                 f"after {el / 60:.1f} min")
        self.bar.setRange(0, 1)
        self.bar.setValue(1 if ok else 0)
        self.bar.setFormat(f"{self.proc_label}: {'done' if ok else 'stopped / failed'}")
        self.proc = None
        self.busy(False)
        self.refresh()
        if self.after and ok:
            self.after()
        if self.image_path:
            self.show_image(self.last_kind)

    def stop(self):
        if self.proc is None:
            return
        if not self.ask("Stop", "Stop the running computation? The stage in progress is lost; finished stages stay."):
            return
        pid = int(self.proc.processId())
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)

    def run_all(self, label, extra):
        self.start(label, ["run_all.py"] + extra, os.path.join(self.out, "_common", "progress_run_all.txt"))

    def band_args(self):
        """['--bands', 'S,Ku'] for the ticked bands ([] when all are ticked); None when none is."""
        c = self.band_run.checked()
        if not c:
            QMessageBox.information(self, "Bands", "Tick at least one band.")
            return None
        return [] if len(c) == len(self.band_run.bands) else ["--bands", ",".join(c)]

    def compute_stale(self):
        ba = self.band_args()
        if ba is not None:
            self.run_all("Computing what is out of date", self.selected() + ba)

    def compute_force(self):
        """The ticked stages of the selected models, forced, without the earlier ones (run_all --only; user, 3 Dec 2026)."""
        sel = self.selected()
        if not sel:
            QMessageBox.information(self, "Recompute", "Select the models to recompute first.")
            return
        stg = self.stage_run.checked()
        if not stg:
            QMessageBox.information(self, "Recompute", "Tick at least one stage.")
            return
        ba = self.band_args()
        if ba is None:
            return
        bands = self.band_run.checked()
        order = StagePicker.ORDER
        # the stored results the first stage ticked is built on: S1 and S2 on S0, S3 on S0 and S2 (S1 is not an input)
        need = {"S0": [], "S1": ["S0"], "S2": ["S0"], "S3": ["S0", "S2"]}[stg[0]]
        col = {s_: k for k, (s_, _) in enumerate(STAGES)}
        warn, miss = [], []
        for m in sel:
            st = stage_state(self.P, self.out, m)
            for s_ in need:
                state, _, per = st[col[s_]]
                if per:
                    gone = [b for b in bands if per.get(b) == "missing"]
                    old = [b for b in bands if per.get(b) == "stale"]
                    if gone:
                        miss.append(f"{m} {stage_name(s_)} ({'/'.join(gone)})")
                    if old:
                        warn.append(f"{m} {stage_name(s_)} ({'/'.join(old)})")
                elif state == "missing":
                    miss.append(f"{m} {stage_name(s_)}")
                elif state != "ok":
                    warn.append(f"{m} {stage_name(s_)}")
        if miss:
            QMessageBox.warning(self, "Recompute", "Not computed yet, tick it too or compute it first:\n" + "\n".join(miss))
            return
        what = " + ".join(stage_name(s_) for s_ in stg)
        txt = f"Recompute {what} of {', '.join(sel)} in {' + '.join(bands)}?"
        if warn:
            txt += "\n\nOut of date, used as stored (not recomputed):\n" + "\n".join(warn)
        if self.ask("Recompute", txt):
            self.run_all(f"Recomputing {what}", sel + ["--only", ",".join(stg)] + ba)

    def redraw_images(self):
        self.run_all("Redrawing images", self.selected() + ["--images"])

    def run_check(self, label, script, rep):
        if not self.ask("Engine checks", f"Run the {label} checks? They test the computation engines on canonical "
                                         "shapes (seconds; the edge ones a few minutes when the method-of-moments cache "
                                         "is out of date)."):
            return
        self.start(f"{label} checks", [script], os.path.join(self.out, os.path.dirname(rep), "progress_checks.txt"),
                   after=lambda: self.show_text(f"{label} checks", os.path.join(self.out, rep)))

    # ------------------------------------------------------------------ results
    def image_file(self, kind):
        m, st, b = self.m_combo.currentText(), self.st_combo.currentData(), self.b_combo.currentText()
        d = os.path.join(self.out, m, st)
        if kind.startswith("Map "):
            return os.path.join(d, f"{m}_{st}_{b}_{kind[4:]}.png")
        if kind == "Polar cuts":
            return os.path.join(d, f"{m}_{st}_cuts_{b}.png")
        return os.path.join(d, f"{m}_bubble_{b}_{kind.split(' ', 1)[1]}.png")

    def show_image(self, kind):
        self.last_kind = kind
        path = self.image_file(kind)
        self.image_path = path
        self.img_name.setText(os.path.relpath(path, HERE))
        if not os.path.exists(path):
            self.img.setPixmap(QPixmap())
            self.img.setText(f"No image yet:\n{path}\n\n(HV maps exist from the multiple-bounce stage on; run 'Redraw images' if needed.)")
            self.img.adjustSize()
            return
        pm = QPixmap(path)
        if self.fit:
            vp = self.scroll.viewport().size()
            pm = pm.scaled(vp.width() - 4, vp.height() - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img.setPixmap(pm)
        self.img.adjustSize()

    def toggle_full(self):
        """Results box alone on the whole screen, or back to the normal window."""
        if self.top_split.isVisible():
            self._was_max = self.isMaximized()
            self.top_split.hide()
            self.showFullScreen()
            self.full_btn.setText("Exit full screen")
        else:
            self.top_split.show()
            self.showMaximized() if getattr(self, "_was_max", False) else self.showNormal()
            self.full_btn.setText("Full screen")
        if self.image_path:
            self.show_image(self.last_kind)

    def eventFilter(self, obj, e):
        if obj is self.scroll and e.type() == QEvent.Resize:     # keep the button in the top right corner
            self.full_btn.adjustSize()
            bar = self.scroll.verticalScrollBar()
            dx = bar.width() if bar.isVisible() else 0
            self.full_btn.move(self.scroll.width() - self.full_btn.width() - 8 - dx, 8)
        return super().eventFilter(obj, e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and not self.top_split.isVisible():
            self.toggle_full()
        else:
            super().keyPressEvent(e)

    def toggle_fit(self):
        self.fit = not self.fit
        if self.image_path:
            self.show_image(self.last_kind)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.fit and self.image_path and os.path.exists(self.image_path):
            self.show_image(self.last_kind)

    def s0_report(self):
        m = self.m_combo.currentText()
        self.show_text(f"{stage_name('S0')} report -- {m}", os.path.join(self.out, m, "S0", f"{m}_S0.md"))

    def stage_report(self):
        m, st = self.m_combo.currentText(), self.st_combo.currentData()
        self.show_text(f"{stage_name(st)} report -- {m}", os.path.join(self.out, m, st, f"{m}_{st}.md"))

    def view3d(self):
        m, st, b = self.m_combo.currentText(), self.st_combo.currentData(), self.b_combo.currentText()
        path = os.path.join(self.out, m, st, f"{m}_{st}.npz")
        if not os.path.exists(path):
            QMessageBox.information(self, "3D view", f"{stage_name(st)} is not computed for {m} yet.")
            return
        try:
            with np.load(path) as z:
                has = f"S_{b}" in z
        except Exception:
            has = False
        if not has:
            QMessageBox.information(self, "3D view", f"{stage_name(st)} is not computed in the {b} band for {m} yet.")
            return
        QProcess.startDetached(sys.executable, [os.path.join(HERE, "s1_view.py"), m, b, "--stage", st, "--window-only"],
                               HERE)

    def open_results(self):
        d = os.path.join(self.out, self.m_combo.currentText(), self.st_combo.currentData())
        os.startfile(d if os.path.isdir(d) else self.out)

    def closeEvent(self, e):
        if self.proc is not None:
            if not self.ask("Quit", "A computation is running. Stop it and quit?"):
                e.ignore()
                return
            subprocess.run(["taskkill", "/PID", str(int(self.proc.processId())), "/T", "/F"], capture_output=True)
        self.preview.close_vtk()
        e.accept()


ERROR_LOG = os.path.join(HERE, "out", "_common", "gui_errors.log")


def install_error_hook():
    """An unexpected Python error in the window no longer ends the application (PyQt5 aborts on an uncaught
    exception when sys.excepthook is the default one; user, 2 Dec 2026: closing the Materials editor crashed it, Qt5Core
    0xc0000409, no trace since the window runs without a console): the traceback goes to out/_common/gui_errors.log and a
    message box names it."""
    import traceback

    def hook(t, v, tb):
        txt = "".join(traceback.format_exception(t, v, tb))
        try:
            os.makedirs(os.path.dirname(ERROR_LOG), exist_ok=True)
            with open(ERROR_LOG, "a", encoding="utf-8") as fh:
                fh.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}\n{txt}\n")
        except OSError:
            pass
        try:
            QMessageBox.warning(None, "RCS Calculator", f"Unexpected error (written to {ERROR_LOG}):\n\n{v}")
        except Exception:
            pass
    sys.excepthook = hook


def main():
    install_error_hook()
    app = QApplication(sys.argv)
    app.setApplicationName("RCS Calculator")
    w = Main()
    show_sized(w)
    sys.exit(app.exec_())


from ser.winsize import WINDOW_PX, show_sized   # noqa: E402,F401  (the same size for the materials editor)

if __name__ == "__main__":
    main()
