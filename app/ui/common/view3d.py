#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIEW3D -- the parts of a 3D view shared by the two tools (user, 10 November 2026: the Radar Mission Preparation's view
aligned with the Scenario Editor's, one component each, one behaviour to maintain):

  - the background: the black of space (BG_COLOR), light texts (TEXT_COLOR), the stars under the scene (ui/common/sky.py)
    -- space_background;
  - the view's options panel: switches in sections over OPTION_COLUMNS columns, pairs in a small frame (row, pair,
    title, options_grid), the "Recenter view" button (recenter_button) and the "UI size" control (UiSize);
  - the labels at 3D points that follow the UI size and are blanked behind the camera (Labels, apply_ui_scale);
  - the mouse rotation: a turntable on the right button about the view's vertical, the camera turning about the
    scene's pivot, the left button left to picking (install_rotation; ui/common/camera_util.install_turntable,
    lock_pivot);
  - the objects' symbols (MIL-STD-2525C, tools/gen_symbols.py) as square billboards facing the camera, SYMBOL_PX on
    screen x the UI size, and the identity colours (symbol_path, symbol_texture, billboard, SymbolLayer;
    IDENTITY_COLORS, tool.display.identity_colors).

First user: ui/common/sim_view.py (the Scenario Editor, unchanged on screen); then ui/common/scene_view.py (pass V2).
"""
from __future__ import annotations

import logging
import math
import os
import weakref
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pyvista as pv
from PyQt5.QtCore import QEvent, QObject, Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QWidget
from vtkmodules.util.numpy_support import numpy_to_vtk

from infra.params import P
from ui.common import camera_util as cu
from ui.common import sky as gsky
from ui.theme import tokens as _tk

BG_COLOR = "#000000"                              # background of the 3D views: the black of space (user, 29 October 2026)
TEXT_COLOR = _tk.VIEW_TEXT
MUTED_COLOR = _tk.VIEW_MUTED
TURN_DEG_PX = float(P.get("tool.display.mouse_turn_deg_px"))   # mouse rotation (user)
OPTION_COLUMNS = 2                                # the view's switches: two columns, one grid for its sections (user)
PAIR_NAME = "optionPair"
PAIR_PAD = 2                                      # px above and under the switches in a pair's frame
CLASSIC_OPTION_MARGIN = 5                         # px left of every switch (classic look): a pair's frame fits in it
FALLBACK_DOT_PX = 8                               # px: an object without a symbol file, a plain dot (SimView's size)
# "UI size" of the view's options (user, 29 October 2026): the icons and texts of the 3D view (symbols, the
# selection's square, labels: ids, range and azimuth marks, sectors, axes, events, bodies) x one of these
UI_SCALES = tuple(float(x) for x in P.get("tool.display.view_ui_scales"))
UI_SCALE_START = 1.0                              # (the sizes below: those of the former 150 %, user 30 October 2026)
UI_BUTTON_PX = 28                                 # the width of the UI size's - and + buttons, px
SYMBOL_ROOT = Path(__file__).resolve().parents[2] / "assets" / "symbols"  # one folder per set (user, 15 Dec 2026)
SYMBOL_SETS = tuple(sorted(p.name for p in SYMBOL_ROOT.iterdir() if p.is_dir())) if SYMBOL_ROOT.is_dir() else ()
_SYMBOL_SET = [str(P.get("tool.display.symbol_set"))]
if _SYMBOL_SET[0] not in SYMBOL_SETS:
    # (audit 3, 17 December 2026: a ValueError at import before, the whole application down) the set named by the
    # parameter is missing: every symbol path None, the views draw plain markers instead, said once here
    logging.getLogger(__name__).warning(
        "symbol set %r missing under %s (sets found: %s): plain markers drawn instead of the tactical symbols "
        "(tools/gen_symbols.py makes the sets)", _SYMBOL_SET[0], SYMBOL_ROOT, ", ".join(SYMBOL_SETS) or "none")


def symbol_set() -> str:
    """The tactical symbols' set in use (tool.display.symbol_set at start, Tools > Symbol set)."""
    return _SYMBOL_SET[0]


def set_symbol_set(name: str) -> None:
    if name not in SYMBOL_SETS:
        raise ValueError(f"symbol set {name!r}: one of {', '.join(SYMBOL_SETS)}")
    _SYMBOL_SET[0] = name


def symbol_dir() -> Path:
    """The folder of the set in use: <classification>_<class>.png."""
    return SYMBOL_ROOT / _SYMBOL_SET[0]


@lru_cache(maxsize=None)
def _set_files(name: str) -> frozenset:
    """The file names of a symbol set's folder, read once (audit 3, 17 December 2026: a stat per object and per frame
    before; the sets only change with tools/gen_symbols.py, the application closed), compared as the file system does
    (os.path.normcase: without case on Windows)."""
    folder = SYMBOL_ROOT / name
    try:
        return frozenset(os.path.normcase(f) for f in os.listdir(folder))
    except OSError:
        return frozenset()


def _symbol_file(file_name: str) -> Optional[str]:
    """The path of file_name in the set in use, None when the set has no such file."""
    name = _SYMBOL_SET[0]
    if os.path.normcase(file_name) not in _set_files(name):
        return None
    return str(SYMBOL_ROOT / name / file_name)


SYMBOL_PX = int(P.get("tool.display.view_symbol_px"))   # px: a symbol on screen in the 3D views (user, 30 October 2026:
#   28 x 1.5)
# the objects in the colour of their classification (user, 29 October 2026), the identity frames' colours of the
# symbology (tools/gen_symbols.py), both read from tool.display.identity_colors
IDENTITY_COLORS = dict(P.section("tool.display.identity_colors"))


@lru_cache(maxsize=256)
def rgb(hex_color: str) -> Tuple[int, int, int]:
    """(r, g, b) 0-255 of "#rrggbb" (the one parser of the 3D views: view3d, sim_view, maneuver_node)."""
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# ----------------------------------------------------------------------------- background
def space_background(plotter) -> gsky.Sky:
    """The black of space behind the scene and the stars under it (their own renderer); returns the sky."""
    plotter.set_background(BG_COLOR)
    return gsky.Sky(plotter, BG_COLOR)


# ----------------------------------------------------------------------------- mouse
class _KeepScale(QObject):
    """keep_scale_on_resize's event filter on a plotter's widget."""

    def __init__(self, plotter):
        super().__init__(plotter.interactor)
        self._p = weakref.ref(plotter)

    def eventFilter(self, obj, ev):  # noqa: N802 (Qt)
        if ev.type() == QEvent.Resize:
            h0, h1 = ev.oldSize().height(), ev.size().height()
            p = self._p()
            if p is not None and h0 >= MIN_RESIZE_PX and h1 >= MIN_RESIZE_PX and h0 != h1:
                try:
                    cam = p.renderer.GetActiveCamera()
                    k = h1 / h0
                    if cam.GetParallelProjection():
                        cam.SetParallelScale(cam.GetParallelScale() * k)
                    else:                     # (user, 12 December 2026: the field of view had grown with the
                        fp = np.asarray(cam.GetFocalPoint(), float)    # resizes, the scene distorted at the edges:
                        pos = np.asarray(cam.GetPosition(), float)    # the angle kept, the camera moved back)
                        cam.SetPosition(*(fp + (pos - fp) * k))
                    p.renderer.ResetCameraClippingRange()
                except Exception:  # noqa: BLE001 -- a plotter being closed
                    pass
        return False


MIN_RESIZE_PX = int(P.get("tool.display.view_resize_min_px"))   # (the first layout passes of a window: not a resize
#   by the operator)
VIEW_ANGLE_DEG = float(P.get("tool.display.view_angle_deg"))   # the vertical field of view of the 3D views (VTK's
#   default, kept: user 12 Dec 2026)


def reset_view_angle(cam) -> None:
    """The field of view back to VIEW_ANGLE_DEG, the scale at the focal point kept (the camera moved along its axis)."""
    if cam.GetParallelProjection():
        return
    a = math.radians(cam.GetViewAngle()) / 2.0
    b = math.radians(VIEW_ANGLE_DEG) / 2.0
    fp = np.asarray(cam.GetFocalPoint(), float)
    pos = np.asarray(cam.GetPosition(), float)
    cam.SetViewAngle(VIEW_ANGLE_DEG)
    cam.SetPosition(*(fp + (pos - fp) * (math.tan(a) / math.tan(b))))


def keep_scale_on_resize(plotter) -> None:
    """The view keeps its zoom when its widget is resized (user, 13 November 2026: the Diagnosis panel or the left
    column moved with the mouse): VTK keeps the vertical view angle, so a shorter view showed the scene smaller; the
    camera moves back or forward with the height (the parallel scale in a parallel projection), the pixels per unit
    at the focal point stay and the field of view does not change (user, 12 December 2026: it grew with the angle)."""
    f = _KeepScale(plotter)
    plotter.interactor.installEventFilter(f)
    plotter._keep_scale = f


def install_rotation(plotter, axis: Callable[[], Sequence[float]], on_click: Optional[Callable] = None) -> None:
    """The mouse rotation of both tools (user, 29 October 2026): right drag = turntable about the view's vertical
    axis(), TURN_DEG_PX per pixel, the camera turning about the scene's pivot; a right click without a drag calls
    on_click; the left button is left to picking."""
    cu.lock_pivot(plotter)
    cu.install_turntable(plotter, TURN_DEG_PX, button="right", axis=axis, on_click=on_click)


# ----------------------------------------------------------------------------- options panel
def mission_look() -> bool:
    """The look of the options panel, read when a widget is built (audit 3, 17 December 2026: ui/theme set view3d's
    module values PAIR_BOX, GRID_PACKED, OPTION_MARGIN and UiSize.COMPACT at apply time before): True once the
    rationalised look is applied (ui.theme.apply; user, 13 December 2026: no box round a pair, the columns of keys
    close together, flush with the titles, "UI SIZE" one key), False in the classic look or before apply."""
    from ui import theme
    return theme.look_applied()


def option_margin() -> int:
    """px left of every switch: 0 in the mission look (the keys flush with the view keys and the titles, user 13
    December 2026), CLASSIC_OPTION_MARGIN else."""
    return 0 if mission_look() else CLASSIC_OPTION_MARGIN


def row(*widgets: QWidget) -> QWidget:
    """Widgets side by side on one line of the options."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(option_margin(), 0, 0, 0)
    for x in widgets:
        lay.addWidget(x)
    lay.addStretch(1)
    return w


def pair(first: QWidget, off_label: QLabel, second: QWidget) -> Tuple[QFrame, QWidget, QWidget]:
    """Settings working as a pair, in a small frame over the whole line (user, 30 October 2026): (the frame, the
    widget of the first column, the one of the second), the two-way switch in line with that column's switches, the
    name of its off side before it."""
    boxed = not mission_look()                              # (the mission look: no box, user 13 December 2026)
    margin = option_margin()
    frame = QFrame()
    frame.setObjectName(PAIR_NAME)
    if boxed:
        frame.setStyleSheet(f"#{PAIR_NAME} {{ border: 1px solid {MUTED_COLOR}; border-radius: 3px; }}")
    frame.setAttribute(Qt.WA_TransparentForMouseEvents)     # (it lies over the switches)
    left = QWidget()
    lay = QHBoxLayout(left)
    lay.setContentsMargins(margin, PAIR_PAD, 0, PAIR_PAD)
    lay.addWidget(first)
    if not boxed:                  # the mission look (user, 13 December 2026): the option's keys under the key they
        from PyQt5.QtWidgets import QVBoxLayout   # refine, in a box of its size
        cell = QWidget()
        col = QVBoxLayout(cell)
        col.setContentsMargins(margin, 0, 0, PAIR_PAD)   # (no top pad: its key level with the line's
        #   other key, SKYBOX / CEL OBJS 1-2 px apart before: user 13 December 2026)
        col.setSpacing(0)
        col.addWidget(first, 0, Qt.AlignLeft)
        col.addWidget(second, 0, Qt.AlignLeft)
        right = QWidget(cell)         # (the frame and the second column unused: children of the cell, of no size, so
        for x in (frame, right):      # showing them never opens an empty window of their own)
            x.setParent(cell)
            x.setFixedSize(0, 0)
            x.setAttribute(Qt.WA_TransparentForMouseEvents)
        return frame, cell, right
    lay.addStretch(1)
    lay.addWidget(off_label)
    right = row(second)
    right.layout().setContentsMargins(margin, PAIR_PAD, 0, PAIR_PAD)
    return frame, left, right


def title(text: str) -> QLabel:
    """A section title among the view's switches."""
    lb = QLabel(f"{text}:")
    lb.setObjectName("section_title")              # (the rationalised look: a legend in capitals, ui/theme)
    from ui.theme import CLASSIC
    if CLASSIC:                                    # (mission look: grey, not bold -- option A, user 13 Dec 2026)
        lb.setStyleSheet("font-weight: bold;")
    return lb


Item = Union[QWidget, Tuple[QFrame, QWidget, QWidget]]


def options_grid(sections: Sequence[Tuple[QLabel, Sequence[Item]]], lead: Sequence[tuple] = ()) -> QGridLayout:
    """The view's switches (user, 30 October 2026): one grid for all its sections, OPTION_COLUMNS columns, each
    section under its title; a pair (see pair) on a whole line, its two widgets in the two columns. lead: lines put
    first, (first, second): a widget or layout in the first column and a widget in the second (the view keys and
    Recenter view, user 13 December 2026: in the very columns of the options), second None: the first on the whole
    line."""
    packed = mission_look()           # (the columns of keys close together, joined keys: user, 13 December 2026)
    grid = QGridLayout()
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setVerticalSpacing(4)
    line = 0
    for first, second in lead:
        span = 1 if second is not None else OPTION_COLUMNS
        if isinstance(first, QWidget):
            grid.addWidget(first, line, 0, 1, span, Qt.AlignLeft | Qt.AlignTop)
        else:
            grid.addLayout(first, line, 0, 1, span, Qt.AlignLeft | Qt.AlignTop)
        if second is not None:
            grid.addWidget(second, line, 1, Qt.AlignLeft | Qt.AlignTop)
        line += 1
    for head, ws in sections:
        grid.addWidget(head, line, 0, 1, OPTION_COLUMNS)
        line += 1
        col = 0
        for w in ws:
            if isinstance(w, tuple) and packed:     # (joined keys: one cell, the option under its key)
                grid.addWidget(w[1], line, col, Qt.AlignLeft | Qt.AlignTop)
                col = (col + 1) % OPTION_COLUMNS
                line += 0 if col else 1
            elif packed and isinstance(w, QWidget) and w.property("full_line"):   # (a field: its own line)
                line += 1 if col else 0
                col = 0
                grid.addWidget(w, line, 0, 1, OPTION_COLUMNS, Qt.AlignLeft | Qt.AlignTop)
                line += 1
            elif isinstance(w, tuple):
                line += 1 if col else 0
                col = 0
                grid.addWidget(w[0], line, 0, 1, OPTION_COLUMNS)
                grid.addWidget(w[1], line, 0)
                grid.addWidget(w[2], line, 1)
                line += 1
            else:
                if packed:                               # (each key at the top left of its cell: rows and columns
                    grid.addWidget(w, line, col, Qt.AlignLeft | Qt.AlignTop)   # aligned, user 13 December 2026)
                else:
                    grid.addWidget(w, line, col)
                col = (col + 1) % OPTION_COLUMNS
                line += 0 if col else 1
        line += 1 if col else 0
    for col in range(OPTION_COLUMNS):
        grid.setColumnStretch(col, 0 if packed else 1)
    if packed:                        # the columns side by side, the room left after them (user, 13 December 2026)
        grid.setHorizontalSpacing(8)
        grid.setColumnStretch(OPTION_COLUMNS, 1)
    return grid


def sub_field(text: str, field: QWidget, edge: str = _tk.LINE_2) -> QWidget:
    """A field under its key (user, 13 December 2026: DURATION under TRK TRLS), in a box of the key's size: its legend
    in the left half, its value in the right half (no arrows: typed or the wheel), in grey."""
    from ui.common import controls as uc
    from PyQt5.QtWidgets import QAbstractSpinBox
    legend = QLabel(text)
    legend.setAlignment(Qt.AlignCenter)
    legend.setStyleSheet(f"QLabel {{ border: 1px solid {edge}; padding: 0; }}")
    if isinstance(field, QAbstractSpinBox):
        field.setButtonSymbols(QAbstractSpinBox.NoButtons)
        field.setAlignment(Qt.AlignCenter)
    field.setStyleSheet(f"{type(field).__name__} {{ border: 1px solid {edge}; border-left: none; min-height: 0; "
                        f"padding: 0; color: {_tk.TEXT_2}; }}")    # (its value grey, not green: user 13 Dec 2026)
    strip = QWidget()

    def fit(strip_) -> None:                        # (at the standard key, again at each HMI SIZE)
        size, half = uc.std_key_size(), uc.sub_key_w()
        legend.setFixedSize(half, size.height())
        field.setFixedSize(size.width() - half, size.height())
        strip_.setFixedSize(size)
    _on_hmi(strip, fit)
    lay = QHBoxLayout(strip)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    lay.addWidget(legend)
    lay.addWidget(field)
    return strip


def recenter_button(slot: Callable[[], None], tip: str) -> QPushButton:
    """The view's "Recenter view" (a plain button, user 30 October 2026)."""
    b = QPushButton("Recenter view")
    b.clicked.connect(lambda _c=False: slot())
    b.setToolTip(tip)
    return b


def _on_hmi(widget, fit) -> None:
    """fit(widget) now and at each HMI SIZE (ui/theme.on_hmi)."""
    from ui import theme
    theme.on_hmi(widget, fit)


class UiSize(QObject):
    """The view's "UI size" (user, 29 October 2026): - / + among UI_SCALES and the percentage between them; changed
    sends the new scale (the owner applies it: apply_ui_scale, then its own symbols). In the mission look its legend is
    TAC DISP SIZE (user, 13 December 2026: the 3D view's icons and texts only); the same strip serves HMI SIZE (legend,
    scales, start and tips given: the whole HMI but the 3D view, ui/theme.set_hmi_scale)."""
    changed = pyqtSignal(float)

    def __init__(self, parent=None, legend: str = "TAC DISP SIZE", scales=None, start: float = UI_SCALE_START,
                 what: str = "icons and texts in the 3D view"):
        super().__init__(parent)
        self.scales = tuple(scales) if scales is not None else UI_SCALES
        self.legend = legend
        self.scale = start
        self.minus = QPushButton("-")                 # plain buttons, seen as clickable (user, 30 October 2026)
        self.minus.clicked.connect(lambda _c=False: self.step(-1))
        self.minus.setToolTip(f"Smaller {what}")
        self.plus = QPushButton("+")
        self.plus.clicked.connect(lambda _c=False: self.step(1))
        self.plus.setToolTip(f"Larger {what}")
        for b in (self.minus, self.plus):
            b.setFixedWidth(UI_BUTTON_PX)
        self.label = QLabel()
        self.show()

    EDGE = _tk.LINE_2                 # the frames' grey

    def widget(self) -> QWidget:
        """Its line of the options panel (mission look: "UI SIZE" one key, + and - half keys, no percentage, user 13
        December 2026)."""
        if mission_look():                # one strip of the keys' height: the legend in its box, + and - joined
            self.label.setVisible(False)     # in square boxes (user, 13 December 2026)
            from PyQt5.QtWidgets import QHBoxLayout
            from ui.common import controls as uc
            legend = QLabel(self.legend)                   # (one standard key, + and - half keys: the strip as wide
            legend.setAlignment(Qt.AlignCenter)            # as the options' two key columns, user 13 December 2026)
            legend.setStyleSheet(f"QLabel {{ border: 1px solid {self.EDGE}; padding: 0; }}")
            strip = QWidget()
            lay = QHBoxLayout(strip)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
            lay.addWidget(legend)
            for b in (self.minus, self.plus):         # (sub-option keys: half the standard key; - then +, user 13 Dec)
                b.setProperty("sub_key", True)
                b.setStyleSheet("QPushButton { padding: 0; min-height: 0; border-left: none; }")   # (edges shared)
                lay.addWidget(b)

            def fit(_strip) -> None:                  # (again at each HMI SIZE)
                h = uc.std_key_size().height()
                legend.setFixedSize(uc.std_key_size().width(), h)
                for b in (self.plus, self.minus):
                    b.setFixedSize(uc.sub_key_w(), h)
            _on_hmi(strip, fit)
            return strip
        return row(QLabel("UI size"), self.minus, self.label, self.plus)

    def step(self, k: int) -> None:
        """One step down (-1) or up (+1)."""
        i = int(np.argmin([abs(x - self.scale) for x in self.scales]))
        self.scale = self.scales[int(np.clip(i + k, 0, len(self.scales) - 1))]
        self.show()
        self.changed.emit(self.scale)

    def show(self) -> None:
        self.label.setText(f"{100 * self.scale:.0f} %")
        self.minus.setEnabled(self.scale > self.scales[0])
        self.plus.setEnabled(self.scale < self.scales[-1])


def apply_ui_scale(plotter, scale: float) -> None:
    """The plotter's labels (Labels) at this UI size."""
    plotter._ui_scale = scale
    for lab in list(getattr(plotter, "_ui_labels", ())):
        lab.rescale()


# ----------------------------------------------------------------------------- labels
def _remove_callback(hub_ref, key: int) -> None:
    hub = hub_ref()
    if hub is not None:
        hub.remove(key)


def _before_render(owner, plotter, method: str) -> weakref.finalize:
    """owner.method() before every render of the plotter's renderer (its render dispatcher, camera_util.render_hub),
    through a weak reference; the callback removed when the finalizer returned is called (dispose) or the owner is
    collected (audit 3, 17 December 2026: the observers of dead labels stayed, called at every render)."""
    me = weakref.ref(owner)

    def cb() -> None:
        o = me()
        if o is not None:
            getattr(o, method)()
    hub = cu.render_hub(plotter)
    fin = weakref.finalize(owner, _remove_callback, weakref.ref(hub), hub.add(cb))
    fin.atexit = False
    return fin


class Labels:
    """Text labels at 3D points, always on top (vtkLabeledDataMapper): one actor, its points and texts updated in
    place (pyvista's add_point_labels rebuilds its whole pipeline at each call)."""

    def __init__(self, plotter, color: str, size: int, box: bool = False):
        # box: a data box (several lines, its top-left corner at the point, user 29 October 2026)
        self.box = box
        # the view's "UI size" (plotter._ui_scale) applies to every label of the plotter (rescale)
        self.base_size = size
        if not hasattr(plotter, "_ui_labels"):
            plotter._ui_labels = weakref.WeakSet()
        plotter._ui_labels.add(self)
        self._plotter = weakref.ref(plotter)
        from vtkmodules.vtkCommonCore import vtkPoints, vtkStringArray
        from vtkmodules.vtkCommonDataModel import vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D
        from vtkmodules.vtkRenderingLabel import vtkLabeledDataMapper
        self.points, self.texts = vtkPoints(), vtkStringArray()
        self.points.SetDataTypeToDouble()             # float32 (VTK's default): 30 m steps at the Moon, labels shake zoomed in
        self.texts.SetName("labels")
        self.poly = vtkPolyData()
        self.poly.SetPoints(self.points)
        self.poly.GetPointData().AddArray(self.texts)
        self.mapper = vtkLabeledDataMapper()
        self.mapper.SetInputData(self.poly)
        self.mapper.SetLabelModeToLabelFieldData()
        self.mapper.SetFieldDataName("labels")
        tp = self.mapper.GetLabelTextProperty()
        tp.SetColor(*(c / 255.0 for c in rgb(color)))
        tp.SetFontSize(max(1, round(size * getattr(plotter, "_ui_scale", 1.0))))
        tp.SetShadow(False)
        tp.SetBold(False)
        tp.SetItalic(False)
        tp.SetJustificationToLeft()
        if box:
            tp.SetVerticalJustificationToTop()
        self.actor = vtkActor2D()
        self.actor.SetMapper(self.mapper)
        plotter.add_actor(self.actor, reset_camera=False, render=False)
        self._last: List[str] = []
        self._pts = np.zeros((0, 3))
        self._shown: Optional[np.ndarray] = None      # the labels written with their text (the others blank)
        # the mapper draws the points behind the camera too, mirrored onto the screen (user, 8 November 2026: data
        # boxes of bodies out of sight piled up in the sky): before each render, their texts blanked
        self._observer = _before_render(self, plotter, "_cull")

    def dispose(self) -> None:
        """No longer used (idempotent): its render observer and its actor removed from the view."""
        self._observer()
        p = self._plotter()
        if p is not None and self.actor is not None:
            try:
                p.remove_actor(self.actor, render=False)
            except Exception:  # noqa: BLE001 -- a plotter being closed
                pass
            labs = getattr(p, "_ui_labels", None)
            if labs is not None:
                labs.discard(self)
        if self.actor is not None:
            self.actor.SetVisibility(False)

    def rescale(self) -> None:
        """The font at the plotter's UI size."""
        p = self._plotter()
        size = max(1, round(self.base_size * getattr(p, "_ui_scale", 1.0)))
        self.mapper.GetLabelTextProperty().SetFontSize(size)
        self.mapper.Modified()

    def _front(self) -> np.ndarray:
        """Which points lie in front of the camera."""
        p = self._plotter()
        if p is None or not len(self._pts):
            return np.ones(len(self._pts), bool)
        cam = p.renderer.GetActiveCamera()
        fwd = np.asarray(cam.GetDirectionOfProjection(), float)
        return (self._pts - np.asarray(cam.GetPosition(), float)) @ fwd > 0.0

    def _write(self, shown: np.ndarray) -> None:
        """The texts, blank where not shown."""
        self.texts.SetNumberOfValues(len(self._last))
        for i, t in enumerate(self._last):
            self.texts.SetValue(i, "" if not shown[i] else (t if self.box else f" {t}"))
        self._shown = shown
        self.texts.Modified()
        self.poly.Modified()

    def _cull(self) -> None:
        """Before a render: the labels of the points behind the camera blanked (only when that changed)."""
        if not self.actor.GetVisibility() or len(self._pts) != len(self._last):
            return
        shown = self._front()
        if self._shown is None or not np.array_equal(shown, self._shown):
            self._write(shown)

    def set(self, pts: np.ndarray, texts: List[str]) -> None:
        same = list(texts) == self._last
        if not same:
            self._last = list(texts)
            self._shown = None
        pts = np.asarray(pts, float).reshape(-1, 3)
        if same and np.array_equal(pts, self._pts):    # (fixed: every text mapper would be rebuilt for nothing)
            self.actor.SetVisibility(True)
            return
        self._pts = pts.copy()
        self.points.SetData(numpy_to_vtk(pts, deep=True))
        self.points.Modified()
        shown = self._front() if len(self._pts) == len(self._last) else np.ones(len(self._last), bool)
        if self._shown is None or not np.array_equal(shown, self._shown):
            self._write(shown)
        self.poly.Modified()
        self.actor.SetVisibility(True)


# ----------------------------------------------------------------------------- symbols
def symbol_path(identity: str, cls: Optional[str], multi: bool = False) -> Optional[str]:
    """The symbol of a classification / characterisation couple (tools/gen_symbols.py), "ownship" for the ship,
    multi: its multitrack (doubled outline); None when its file is missing."""
    name = "ownship" if identity == "ownship" else f"{'multi_' if multi else ''}{identity}_{cls}"
    return _symbol_file(f"{name}.png")


def track_class(track: dict, min_prob: float) -> Optional[str]:
    """Tactical display (user, 14 December 2026): a radar track's class for its symbol, the CMS's most probable class
    (track["class_probs"]) when its probability reaches min_prob, else None (the identity frame alone). The track's
    own fields only, never the scenario's truth (the radar has no identity)."""
    pr = track.get("class_probs")
    if not pr:
        return None
    c = max(pr, key=pr.get)
    return str(c) if float(pr[c]) >= float(min_prob) else None


def tactical_symbol_path(identity: str, cls: Optional[str], multi: bool = False) -> Optional[str]:
    """The symbol file of a track (or of a multitrack of tracks): <identity>_<class> (multi_ for a multitrack) when
    the class is known and its file exists, else the identity frame alone (frame_<identity>.png), else None (the
    caller draws a dot in the identity's colour)."""
    if cls:
        path = symbol_path(identity, cls, multi)
        if path is not None:
            return path
    return _symbol_file(f"frame_{identity}.png")


def track_symbol(track: dict, min_prob: float, multi: bool = False) -> Optional[str]:
    """The tactical symbol of a radar track: frame and colour from its adopted identity (ship / operator, "pending"
    by default), inner glyph from track_class (tactical_symbol_path's fallbacks)."""
    return tactical_symbol_path(str(track.get("identity") or "pending"), track_class(track, min_prob), multi)


@lru_cache(maxsize=64)
def symbol_texture(path: str) -> pv.Texture:
    tex = pv.Texture(path)
    tex.interpolate = True
    return tex


def billboard(plotter, q: np.ndarray, px: float) -> np.ndarray:
    """The four corners (4 n, 3) of a square of px on screen centred on each point of q (n, 3), facing the camera."""
    cam = plotter.camera
    pos, fwd, up, right = cu.camera_basis(cam)
    k = cu.world_per_px(plotter, cam) * 0.5 * px
    q = np.asarray(q, float)
    half = np.maximum((q - pos) @ fwd, 1e-12)[:, None] * k                 # world size of px / 2
    return np.stack([q - half * right - half * up, q + half * right - half * up,
                     q + half * right + half * up, q - half * right + half * up], axis=1).reshape(-1, 3)


class SymbolLayer:
    """Symbols at 3D points, one implementation for every 3D view (audit 3, 17 December 2026: the Player's and the
    Scenario Editor's SimView had its own copy): one textured mesh per symbol file holding all its points' square
    billboards, resized and turned toward the camera by place(); actor names prefix + the file's name.
    corners(q): the four corners (4 n, 3) of the symbols at q (n, 3), by default billboard() at SYMBOL_PX x the
    plotter's UI size (SimView: its own, pulled toward the camera and kept in front of the bodies). items: the dict
    the entries [n, mesh, actor, q] are kept in (SimView: its dynamic actors, so its frame rules hide the unused
    ones), the layer's own by default. on_new(actor, mesh): called on every new actor (SimView: the near-camera
    precision). dot_size: the points without a symbol file drawn as dots of that size in the colours given to set()
    (prefix + "dots"; 0: the caller draws them)."""

    def __init__(self, plotter, prefix: str, corners: Optional[Callable[[np.ndarray], np.ndarray]] = None,
                 items: Optional[Dict[str, list]] = None, on_new: Optional[Callable] = None, dot_size: float = 0.0):
        self.plotter, self.prefix = plotter, prefix
        self._corners = corners if corners is not None else (
            lambda q: billboard(plotter, q, SYMBOL_PX * getattr(plotter, "_ui_scale", 1.0)))
        self._items: Dict[str, list] = {} if items is None else items     # name -> [n, mesh, actor, q]
        self._names: List[str] = []                 # the layer's own names in items, in order of creation
        self._on_new = on_new
        self._dot_size = float(dot_size)
        self._visible = True
        self.shown: List[str] = []                  # the names drawn by the last set()

    def _entries(self) -> List[Tuple[str, list]]:
        self._names = [n for n in self._names if n in self._items]     # (an owner may forget its actors: a clear)
        return [(n, self._items[n]) for n in self._names]

    def names(self) -> List[str]:
        return [n for n, _e in self._entries()]

    def set(self, pts: np.ndarray, paths: List[Optional[str]], hide_others: bool = True,
            dot_rgb: Optional[np.ndarray] = None) -> List[int]:
        """The symbols of these points; returns the rows without a symbol file (drawn as dots when the layer has a
        dot_size and dot_rgb (n, 3) 0-255 is given). hide_others: the layer's symbols of other files hidden (SimView
        hides its unused actors itself at the end of a frame)."""
        pts = np.asarray(pts, float).reshape(-1, 3)
        groups: Dict[str, List[int]] = {}
        missing: List[int] = []
        for n, path in enumerate(paths):
            (groups.setdefault(path, []) if path else missing).append(n)
        wanted = {f"{self.prefix}{os.path.basename(p)}": p for p in groups}
        if hide_others:
            for name, e in self._entries():
                if name not in wanted:
                    e[2].SetVisibility(False)
                    e[3] = np.zeros((0, 3))
        self.shown = []
        for path, rows in groups.items():
            name = f"{self.prefix}{os.path.basename(path)}"
            q = pts[rows]
            corners = self._corners(q)
            self.shown.append(name)
            e = self._items.get(name)
            if e is not None and e[0] == len(rows):
                e[1].points = corners
                e[1].Modified()
                e[3] = q
                e[2].SetVisibility(self._visible)
                continue
            if e is not None:
                self.plotter.remove_actor(e[2], render=False)
            n = len(rows)
            faces = np.hstack([np.full((n, 1), 4), (4 * np.arange(n))[:, None] + np.arange(4)]).ravel()
            mesh = pv.PolyData(corners, faces=faces)
            mesh.active_texture_coordinates = np.tile([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], (n, 1))
            actor = self.plotter.add_mesh(mesh, texture=symbol_texture(path), lighting=False, name=name,
                                          render=False)
            if self._on_new is not None:
                self._on_new(actor, mesh)
            actor.SetVisibility(self._visible)
            self._items[name] = [n, mesh, actor, q]
            if name not in self._names:
                self._names.append(name)
        if self._dot_size > 0.0:
            self._dots(pts[missing], None if dot_rgb is None else np.asarray(dot_rgb)[missing])
        return missing

    def _dots(self, q: np.ndarray, colours: Optional[np.ndarray]) -> None:
        """The points without a symbol file (the symbol set missing: view3d's warning), plain dots."""
        name = f"{self.prefix}dots"
        if not len(q):
            e = self._items.get(name)
            if e is not None:
                e[2].SetVisibility(False)
                e[3] = np.zeros((0, 3))
            return
        cols = np.full((len(q), 3), 255, np.uint8) if colours is None else np.asarray(colours, np.uint8)
        mesh = pv.PolyData(np.asarray(q, float))
        mesh["rgb"] = cols
        actor = self.plotter.add_mesh(mesh, scalars="rgb", rgb=True, point_size=self._dot_size,
                                      render_points_as_spheres=True, lighting=False, name=name, render=False)
        actor.SetVisibility(self._visible)
        self._items[name] = [-1, mesh, actor, np.asarray(q, float)]     # (n -1: never placed as a billboard)
        if name not in self._names:
            self._names.append(name)

    def place(self) -> None:
        """After a camera or UI size change: every shown symbol resized and turned toward the camera (a hidden one
        when shown again)."""
        for _name, e in self._entries():
            if len(e[3]) and e[0] == len(e[3]) and e[2].GetVisibility():
                e[1].points = self._corners(e[3])
                e[1].Modified()

    def set_visible(self, on: bool) -> None:
        self._visible = bool(on)
        for _name, e in self._entries():
            show = self._visible and len(e[3]) > 0
            if show and not e[2].GetVisibility() and e[0] == len(e[3]):
                e[1].points = self._corners(e[3])     # (not placed while hidden)
                e[1].Modified()
            e[2].SetVisibility(show)

    def clear(self) -> None:
        """Every actor of the layer taken away (Tools > Symbol set: their textures are the former set's)."""
        for name, e in self._entries():
            self.plotter.remove_actor(e[2], render=False)
            self._items.pop(name, None)
        self._names = []
        self.shown = []


def achieved_text(a: dict) -> str:
    """The 3D label's second line: the worst range held over the directions that see the sky, the range the ground
    leaves where it cuts the volume (terrain mask), the revisit held."""
    parts = []
    rl = a.get("relief")                               # (user, 11 November 2026: the part another volume serves;
    if rl and a.get("worst_km") is None and not a.get("ground_km"):     # who serves it: relief_text, a line of its own)
        return f"need met  RR {a['rr_s']:.3g} s"
    lim = {"reach": " (reach limit)", "power": " (power limit)"}.get(a.get("limit"), "")
    if a.get("worst_km") is not None:
        parts.append(f"worst {a['worst_km']:.0f} km" + lim)
        lim = ""
    g = a.get("ground_km")
    if g:
        parts.append(f"ground {g[0]:.0f}-{g[1]:.0f} km")
    parts.append(f"RR {a['rr_s']:.3g} s" + lim)
    return ", ".join(parts[:-1]) + "  " + parts[-1] if len(parts) > 1 else parts[0]


RELIEF_TOTAL_SHARE = 0.995          # a share served by others at least this: "totally" (display rounding only)


def relief_text(a: dict) -> Optional[str]:
    """The 3D label's line under the achieved one when other volumes meet part of the need (user, 12 November 2026):
    'handled totally by SP' or 'handled partially by SP (21 %)'; None when no other volume serves it."""
    rl = a.get("relief")
    if not rl or not rl.get("by"):
        return None
    by = ", ".join(rl["by"])
    share = float(rl.get("share", 0.0) or 0.0)
    if share >= RELIEF_TOTAL_SHARE or (a.get("worst_km") is None and not a.get("ground_km")):
        return f"handled totally by {by}"
    return f"handled partially by {by} ({100 * share:.0f} %)"


def label_extra_lines(a: Optional[dict]) -> list:
    """The 3D label's lines under the achieved one: [(text, ok)] -- who handles the need, the confirmation alert."""
    if not a:
        return []
    out = []
    t = relief_text(a)
    if t:
        out.append((t, True))
    if a.get("confirm") is False:
        out.append((no_confirmation_text(a), False))
    return out


def no_confirmation_text(a: dict) -> str:
    """The 3D label's alert line when the detections cannot be confirmed: the longest range where they can."""
    cm = a.get("confirm_max_km")
    return ("no confirmation (Ku)" + (f" beyond ~{cm:.0f} km" if cm else ": its detections cannot become tracks"))


class InfoBox:
    """A fixed box of text lines in a corner of a 3D view (user, 29 November 2026: the navigation shown in the view,
    no longer in the panel): one vtkTextActor per line, each its own colour, stacked from the top-left corner on a
    dark translucent background, placed again before every render (the window may be resized)."""

    MARGIN_PX = 10

    def __init__(self, plotter, size: int = 12, mono: bool = False):
        self.base_size = size
        self.mono = mono                              # a fixed-width font (columns of figures)
        self._plotter = weakref.ref(plotter)
        self._actors: list = []
        self._lines: List[Tuple[str, str]] = []
        self.visible = True
        self._observer = _before_render(self, plotter, "_place")

    def dispose(self) -> None:
        """No longer used (idempotent): its render observer and its text actors removed from the view."""
        self._observer()
        p = self._plotter()
        while self._actors:
            a = self._actors.pop()
            if p is not None:
                try:                                  # (already gone: plotter.clear() before, or a closed plotter)
                    p.renderer.RemoveViewProp(a)
                except Exception:  # noqa: BLE001
                    pass
        self._lines = []

    def _size(self) -> int:
        p = self._plotter()
        return max(1, round(self.base_size * getattr(p, "_ui_scale", 1.0)))

    def set_lines(self, lines: Sequence[Tuple[str, str]]) -> None:
        """The lines [(text, colour)], top to bottom; an empty list hides the box."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        p = self._plotter()
        if p is None:
            return
        while len(self._actors) < len(lines):
            a = vtkTextActor()
            tp = a.GetTextProperty()
            tp.SetShadow(False)
            tp.SetJustificationToLeft()
            tp.SetVerticalJustificationToTop()
            tp.SetBackgroundColor(0.0, 0.0, 0.0)
            tp.SetBackgroundOpacity(0.7)
            a.PickableOff()
            p.renderer.AddViewProp(a)
            self._actors.append(a)
        while len(self._actors) > len(lines):
            p.renderer.RemoveViewProp(self._actors.pop())
        for a, (text, colour) in zip(self._actors, lines):
            a.SetInput(f" {text} ")
            tp = a.GetTextProperty()
            tp.SetColor(*(c / 255.0 for c in rgb(colour)))
            tp.SetFontSize(self._size())
            if self.mono:
                tp.SetFontFamilyToCourier()
            a.SetVisibility(self.visible)
        self._lines = list(lines)
        cu.render_hub(p).now()

    def set_visible(self, on: bool) -> None:
        self.visible = bool(on)
        for a in self._actors:
            a.SetVisibility(self.visible)

    def _place(self) -> None:
        p = self._plotter()
        if p is None or not self._actors:
            return
        h = p.renderer.GetSize()[1]
        y = h - self.MARGIN_PX
        step = round(self._size() * 1.45)
        for a in self._actors:
            a.GetTextProperty().SetFontSize(self._size())
            a.GetPositionCoordinate().SetCoordinateSystemToDisplay()
            a.GetPositionCoordinate().SetValue(self.MARGIN_PX, y)
            y -= step


class LineLabels:
    """Labels of several lines, each line its own colour (user, 11 November 2026: a volume's label, what is asked in
    grey over what is achieved in green or red): one vtkTextActor per line, placed on the screen under the previous one
    before every render from the label's 3D point (VTK's label mappers draw one colour per label, drop a blank first
    line and hide a label laid over another). Hidden when the point is behind the camera."""

    def __init__(self, plotter, size: int, box: bool = True):
        self.base_size, self.box = size, box
        self._plotter = weakref.ref(plotter)
        self._items: Dict[str, dict] = {}            # key -> {"pt", "lines": [(text, colour)], "actors", "visible"}
        self._selected: Optional[str] = None        # (5.5 E1: the selected volume's label framed)
        self._observer = _before_render(self, plotter, "_place")

    def dispose(self) -> None:
        """No longer used (idempotent): its render observer and its text actors removed from the view."""
        self._observer()
        try:
            self.clear()
        except Exception:  # noqa: BLE001 -- actors already removed by plotter.clear(), or a closed plotter
            self._items.clear()

    def _size(self) -> int:
        p = self._plotter()
        return max(1, round(self.base_size * getattr(p, "_ui_scale", 1.0)))

    def put(self, key: str, point, lines: Sequence[Tuple[str, str]]) -> None:
        """The label `key` at the 3D point: lines [(text, colour)], top to bottom."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        p = self._plotter()
        if p is None:
            return
        it = self._items.get(key)
        if it is None:
            it = self._items[key] = {"actors": [], "visible": True}
        while len(it["actors"]) < len(lines):
            a = vtkTextActor()
            tp = a.GetTextProperty()
            tp.SetBold(False)                    # (as every text of the view: user 13 Dec 2026)
            tp.SetShadow(False)
            tp.SetJustificationToLeft()
            tp.SetVerticalJustificationToTop()
            if self.box:
                tp.SetBackgroundColor(0.0, 0.0, 0.0)
                tp.SetBackgroundOpacity(0.75)
            p.add_actor(a, reset_camera=False, render=False)
            it["actors"].append(a)
        while len(it["actors"]) > len(lines):
            p.remove_actor(it["actors"].pop(), render=False)
        for a, (text, colour) in zip(it["actors"], lines):
            a.SetInput(f" {text} ")
            a.GetTextProperty().SetColor(*(c / 255.0 for c in rgb(colour)))
            a.GetTextProperty().SetFontSize(self._size())
        it["pt"] = np.asarray(point, float).reshape(3)
        it["lines"] = list(lines)
        self._frame(key)

    def _frame(self, key: str) -> None:
        on = key == self._selected
        for a in (self._items.get(key) or {}).get("actors", []):
            tp = a.GetTextProperty()
            tp.SetFrame(1 if on else 0)
            if on:
                tp.SetFrameColor(1.0, 1.0, 1.0)
                tp.SetFrameWidth(2)

    def set_selected(self, key: Optional[str]) -> None:
        """The label of the selected volume framed in white (5.5 E1), the others not."""
        old, self._selected = self._selected, key
        for k in {old, key} - {None}:
            self._frame(k)

    def keep(self, keys) -> None:
        """Only these labels kept (the others removed)."""
        for k in [k for k in self._items if k not in set(keys)]:
            self.remove(k)

    def remove(self, key: str) -> None:
        it = self._items.pop(key, None)
        p = self._plotter()
        if it is not None and p is not None:
            for a in it["actors"]:
                p.remove_actor(a, render=False)

    def clear(self) -> None:
        for k in list(self._items):
            self.remove(k)

    def set_visible(self, key: str, on: bool) -> None:
        if key in self._items:
            self._items[key]["visible"] = bool(on)

    def set_all_visible(self, on: bool) -> None:
        for it in self._items.values():
            it["visible"] = bool(on)

    def _place(self) -> None:
        """Before a render: each line at its label's point on the screen, under the previous one."""
        p = self._plotter()
        if p is None or not self._items:
            return
        ren = p.renderer
        cam = ren.GetActiveCamera()
        pos, fwd = np.asarray(cam.GetPosition(), float), np.asarray(cam.GetDirectionOfProjection(), float)
        line_h = self._size() * 1.3
        items = list(self._items.values())
        pts = np.array([it["pt"] for it in items], float).reshape(-1, 3)
        front = (pts - pos) @ fwd > 0.0
        xy = cu.project(ren, pts)                    # (every label's point at once: audit 3, one WorldToDisplay each)
        for it, f, (x, y) in zip(items, front, xy):
            show = bool(it["visible"] and f)
            for i, a in enumerate(it["actors"]):
                a.SetVisibility(show)
                if show:
                    a.SetDisplayPosition(int(x), int(y - i * line_h))
