"""Small helpers of the view: VTK / pyvista plumbing (user matrices, points, polylines, near-camera precision), the options panel's widgets, the label sets, the record-row helpers, an LRU cache, the logged-once errors.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import math
import sys
from functools import lru_cache
from collections import OrderedDict
from typing import Callable, List, Optional, Tuple
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from PyQt5.QtWidgets import QDoubleSpinBox
from ui.common import view3d as v3
from truth import geometry as sgeo, scenario as scn
from ui.common.simview.constants import IDENTITY_COLORS, PATH_BUDGET_PTS, PATH_MAX_PTS, PATH_TURN_DEG, VIEW_BUTTON_IDLE


def _span_text(sc: dict, truth) -> str:
    """The run's length for the status line: "<d> s", or without an end date (DW-5c) the span computed so far."""
    if not scn.endless(sc):
        return f"{float(sc['meta']['duration_s']):g} s"
    if truth is not None and getattr(truth, "complete", True) and len(truth.t_s):
        return f"first {float(truth.t_s[-1]):g} s (no end date)"
    return "no end date"


_rgb = v3.rgb


@lru_cache(maxsize=None)
def _ident_rgb(identity: str) -> tuple:
    """The 0-255 colour of an identity (IDENTITY_COLORS; yellow for an unknown one), parsed once (the radar layer
    parsed it per plot and per track at every frame)."""
    return tuple(_rgb(IDENTITY_COLORS.get(identity, "#FFFF00")))


def _nice(x: float) -> float:
    """The 1-2-5 round value nearest to x in log (ring ranges)."""
    e = math.floor(math.log10(x))
    m = x / 10.0 ** e
    best = min((1.0, 2.0, 5.0, 10.0), key=lambda c: abs(math.log10(m / c)))
    return best * 10.0 ** e


def _pairs(n: int) -> np.ndarray:
    """Lines of segment j from point j to point n + j."""
    return np.column_stack([np.full(n, 2), np.arange(n), n + np.arange(n)]).ravel()


def _set_user_matrix(actor, u: np.ndarray) -> None:
    """actor.user_matrix = u (4, 4) at a tenth of its cost: 50 bodies are placed at each frame."""
    m = actor.GetUserMatrix()
    if m is None:
        actor.user_matrix = u
    else:
        m.DeepCopy(u.ravel().tolist())


VBO_NEAR_PLANE_SHIFT_SCALE = 5                   # vtkOpenGLVertexBufferObject::NEAR_PLANE_SHIFT_SCALE (enum not wrapped)


def _near_camera_precision(actor, mesh) -> None:
    """The actor drawn by a polydata mapper whose vertex buffer is shifted to the camera's near plane, rebuilt as the
    camera moves (VTK's default shifts it to the data's centre once: a 4000 km trail kept in float32 about its middle
    is drawn in 0.1 m steps, its segments in all directions seen from a few metres, user 8 November 2026)."""
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    m = vtkPolyDataMapper()
    m.ShallowCopy(actor.GetMapper())                 # (scalars, colour mode, array: as pyvista set them)
    m.SetInputData(mesh)
    m.SetVBOShiftScaleMethod(VBO_NEAR_PLANE_SHIFT_SCALE)
    actor.SetMapper(m)


def _set_points(mesh, pts: np.ndarray) -> None:
    """mesh.points = pts, in place when the count is the same (pyvista's setter costs 0.1 ms: 100 meshes per frame)."""
    data = mesh.GetPoints().GetData()
    view = vtk_to_numpy(data)
    if view.shape != pts.shape:
        mesh.points = pts
        return
    view[:] = pts
    data.Modified()
    mesh.GetPoints().Modified()


def _as_groups(rows) -> List[np.ndarray]:
    """Rows (indices) as groups of one, or groups (arrays of indices) as given."""
    return [np.atleast_1d(np.asarray(g, int)) for g in rows]


def _group_mean(x: np.ndarray, groups: List[np.ndarray]) -> np.ndarray:
    """x (..., n, 3) -> (..., n_groups, 3): each group the mean of its members where they exist (a multitrack's
    path, user 29 October 2026), a group of one its member."""
    out = np.empty(x.shape[:-2] + (len(groups), 3))
    one = np.array([len(g) == 1 for g in groups], bool)
    if one.any():
        out[..., one, :] = x[..., np.array([g[0] for g, o in zip(groups, one) if o], int), :]
    import warnings
    for gi in np.flatnonzero(~one):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)      # (no member there yet: NaN)
            out[..., gi, :] = np.nanmean(x[..., groups[gi], :], axis=-2)
    return out


def _polylines(pts: np.ndarray, ok: np.ndarray):
    """One polyline per column of pts (n_t, n, 3) through its points where ok (n_t, n), in time order, all in one
    pass (1000+ objects): (points, VTK lines, point count of each kept column, kept columns); a column of fewer than
    two points is left out; None: none left."""
    cnt = ok.sum(axis=0)
    keep = np.flatnonzero(cnt >= 2)
    if not len(keep):
        return None
    pts = pts[:, keep].transpose(1, 0, 2)[ok[:, keep].T]                  # object-major, time order
    c = cnt[keep]
    heads = np.cumsum(np.r_[0, c[:-1] + 1])                                # where each polyline's count goes
    lines = np.empty(int(c.sum()) + len(c), int)
    body = np.ones(len(lines), bool)
    body[heads] = False
    lines[heads] = c
    lines[body] = np.arange(int(c.sum()))
    return pts, lines, c, keep


def _value_box(value: float, lo: float, hi: float, dec: int, suffix: str, tip: str) -> QDoubleSpinBox:
    """A number beside a view switch (its duration)."""
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(dec)
    w.setValue(value)
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)                  # redrawn once the number is typed, not at each digit
    w.setToolTip(tip)
    return w


def _view_button_style(color: str) -> str:
    """A view's button: its colour always (user, 30 October 2026), pale, full while its view is shown."""
    r, g, b = _rgb(color)
    return (f"QToolButton {{ background: rgba({r}, {g}, {b}, {VIEW_BUTTON_IDLE:.0%}); border: 1px solid {color}; "
            f"border-radius: 3px; padding: 3px 8px; }} "
            f"QToolButton:checked {{ background: {color}; color: white; }}")


_row, _pair, _title = v3.row, v3.pair, v3.title   # the options panel (shared: ui/common/view3d.py)


_Labels = v3.Labels                               # labels at 3D points (shared: ui/common/view3d.py)


symbol_path, _symbol_texture = v3.symbol_path, v3.symbol_texture   # (shared: ui/common/view3d.py)


def _path_stride(truth, n_records: float) -> int:
    """Every how many truth records the global view's paths are drawn: at most PATH_TURN_DEG of turn per segment for
    the fastest-turning body (each body's median turn per record: an impulse is not a turn), at least
    PATH_MAX_PTS points per path, at most PATH_BUDGET_PTS for all the paths."""
    count = max(1, math.ceil(n_records / PATH_MAX_PTS))
    try:
        v = np.asarray(truth.v_kms, float)
        if len(v) < 3:
            return count
        k = np.arange(0, len(v) - 1, max(1, (len(v) - 1) // 2000))       # (a sample of the records: periodic paths)
        a, b = v[k], v[k + 1]
        na, nb = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2)
        ok = (na > 1e-9) & (nb > 1e-9)
        cosang = np.einsum("ijk,ijk->ij", a, b) / np.where(ok, na * nb, 1.0)
        ang = np.where(ok, np.degrees(np.arccos(np.clip(cosang, -1.0, 1.0))), np.nan)
        if not np.isfinite(ang).any():
            return count
        with np.errstate(all="ignore"):
            per_body = np.nanmedian(ang, axis=0)                  # (each body's usual turn: an impulse is not one)
        if not np.isfinite(per_body).any():
            return count
        per_rec = float(np.nanmax(per_body))                      # (deg of turn per record, the fastest body)
        turn = max(1, int(PATH_TURN_DEG / max(per_rec, 1e-9))) if per_rec > 0 else count
        budget = max(1, math.ceil(n_records * v.shape[1] / PATH_BUDGET_PTS))
        return max(1, min(count, max(turn, budget)))
    except (AttributeError, ValueError, IndexError):
        return count


def _rows_at(truth, t: float, rows) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) (len(rows), 3) of these truth rows at t: sgeo.states_at for them alone (states_at_many
    interpolates each row on its own, the values those of the all-row read to the bit; a frame reading OWNSHIP's row
    no longer interpolates the 1000+ others)."""
    r, v = sgeo.states_at_many(truth, [float(t)], rows=rows)
    return r[0], v[0]


def _shade_periods(t: np.ndarray, on: np.ndarray) -> List[List[float]]:
    """truth.engine._periods vectorised (the live record grows: its Python loop ran over the whole record twice a
    second): [start, end] of each run of on, its end the first instant off, or the last instant."""
    on = np.asarray(on, bool)
    if not len(on):
        return []
    tt = np.asarray(t, float)
    d = np.diff(np.r_[0, on.astype(np.int8), 0])
    return [[float(tt[a]), float(tt[b] if b < len(tt) else tt[-1])]
            for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1))]


class _LRU(OrderedDict):
    """A cache of at most cap entries, the least recently used dropped first (on_drop(key) for each): the volumes'
    meshes and lines (the whole cache was emptied past MESH_CACHE_MAX, so with a dozen volumes each rebuild built
    every mesh again)."""

    def __init__(self, cap: int, on_drop: Optional[Callable[[object], None]] = None):
        super().__init__()
        self.cap, self.on_drop = int(cap), on_drop

    def get(self, key, default=None):
        if key in self:
            self.move_to_end(key)
            return self[key]
        return default

    def __setitem__(self, key, value) -> None:
        super().__setitem__(key, value)
        self.move_to_end(key)
        self.trim()

    def trim(self) -> None:
        while len(self) > max(1, self.cap):
            key, _v = self.popitem(last=False)
            if self.on_drop is not None:
                self.on_drop(key)


_LOGGED: set = set()


def _log_once(where: str, exc: BaseException) -> None:
    """An error the view survives (a hold map refused, a volume's lines not built) said once per place and kind on
    stderr, instead of being swallowed silently."""
    key = (where, type(exc).__name__)
    if key not in _LOGGED:
        _LOGGED.add(key)
        sys.stderr.write(f"sim_view {where}: {type(exc).__name__}: {exc}\n")


def _dispose(obj) -> None:
    """A view3d label set let go: its renderer observer and actors removed (view3d Labels / LineLabels / InfoBox
    dispose(); an older view3d without it: nothing)."""
    if obj is not None and hasattr(obj, "dispose"):
        obj.dispose()
