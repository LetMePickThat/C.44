"""The objects' shapes and symbols, the multitracks, the scaled symbols, the selection.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
import numpy as np
import pyvista as pv
from ui.common import view3d as v3
from truth import fast, geometry as sgeo
from ui.common.simview.constants import (
    BODY_SEL, BODY_SHAPES, BOX_CHAR_W, BOX_LINE_H, DATA_FONT, DYN, IDENTITY_COLORS, LINK_SEL, MT_COUNT_GAP_PX,
    MT_SEL, MULTITRACK_OFF_KM, MULTITRACK_PX, OWNSHIP, SELECT_COLOR, SELECT_PX, SYMBOL_PX, TEXT_COLOR, TRACKS_SEL,
    TRACK_SEL, TRIAD_FRAC,
)
from ui.common.simview.util import _near_camera_precision, _pairs, _set_points
from ui.common.simview.celestial import _quat_z, _unit_shape
from ui.common.simview.texts import _dist_text, selected_tracks


class SymbolsMixin:
    """SimView's symbols methods (see the module's docstring)."""

    def _row_noses(self, rows: np.ndarray, r: np.ndarray, v: np.ndarray) -> np.ndarray:
        """(n, 3) unit nose (body Z, ICRF) of the truth rows at t: their attitude when they fly waypoints, else their
        class's rule (sgeo.NOSE_RULES: inertial or relative velocity, or toward the ship), as the geometry's."""
        tr = self.truth
        out = np.full((len(rows), 3), np.nan)
        if len(tr.att_ids) and len(tr.att_t_s) >= 2:
            col = {oid: j for j, oid in enumerate(tr.att_ids)}
            ks = [(n, col[tr.ids[i]]) for n, i in enumerate(rows) if tr.ids[i] in col]
            if ks:
                ta = tr.att_t_s
                k = int(np.clip(np.searchsorted(ta, self.t, side="right") - 1, 0, len(ta) - 2))
                u = float(np.clip((self.t - ta[k]) / max(ta[k + 1] - ta[k], 1e-12), 0.0, 1.0))
                n_, j_ = np.array(ks).T
                q0, q1 = tr.att_q[k, j_], tr.att_q[k + 1, j_]
                q1 = np.where((np.einsum("ij,ij->i", q0, q1) < 0.0)[:, None], -q1, q1)   # (the short way)
                q = (1.0 - u) * q0 + u * q1
                out[n_] = _quat_z(q / np.linalg.norm(q, axis=1)[:, None])
        for n, i in enumerate(rows):
            if np.isfinite(out[n, 0]):
                continue
            rule = sgeo.NOSE_RULES.get(tr.classes[i], "ship")
            out[n] = v[i] if rule == "inertial" else v[i] - v[0] if rule == "relative" else r[0] - r[i]
        return out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]

    def _draw_shapes(self, rows: np.ndarray, pos: np.ndarray, noses: np.ndarray) -> None:
        """The objects (truth rows) at their size (BODY_SHAPES, user 8 November 2026): cylinders along their nose,
        spheres; at pos (view's km), noses in the view's axes. One mesh per class, its points relative to the
        camera's focal point (an actor matrix in double precision: the GPU's float32 kept near where one zooms in;
        2000 km from the Moon's centre it would be off by about a decimetre)."""
        tr = self.truth
        ok = np.isfinite(pos[:, 0]) & np.isfinite(noses[:, 0])
        origin = np.asarray(self.plotter.camera.GetFocalPoint(), float)
        by: Dict[str, List[int]] = {}
        for n, i in enumerate(rows):
            if ok[n] and tr.classes[i] in BODY_SHAPES:
                by.setdefault(tr.classes[i], []).append(n)
        for cls, ns in by.items():
            kind, length_m, diam_m = BODY_SHAPES[cls]
            unit, tri = _unit_shape(kind)
            ns = np.asarray(ns)
            z = noses[ns]
            a = np.where((np.abs(z[:, 0]) > 0.9)[:, None], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0])
            x = np.cross(z, a)
            x /= np.linalg.norm(x, axis=1)[:, None]
            y = np.cross(z, x)
            local = unit * (1e-3 * np.array([diam_m, diam_m, length_m]))       # km
            pts = (pos[ns] - origin)[:, None, :] + np.einsum("pj,njk->npk", local, np.stack([x, y, z], axis=1))
            pts = pts.reshape(-1, 3)
            rgb = np.repeat(self._row_rgb[rows[ns]], len(unit), axis=0)
            name = f"{DYN}shape_{cls}"
            self._used.add(name)
            e = self._dyn.get(name)
            key = ("shape", len(ns))
            if e is None or e[0] != key:
                if e is not None:
                    self.plotter.remove_actor(e[2], render=False)
                faces = (tri[None] + (len(unit) * np.arange(len(ns)))[:, None, None]).reshape(-1, 3)
                mesh = pv.PolyData(pts, np.c_[np.full(len(faces), 3), faces].ravel())
                mesh.point_data["rgb"] = rgb
                actor = self.plotter.add_mesh(mesh, name=name, scalars="rgb", rgb=True, render=False)
                _near_camera_precision(actor, mesh)
                e = self._dyn[name] = [key, mesh, actor]
            else:
                _set_points(e[1], pts)
                e[1].point_data["rgb"] = rgb
                e[1].Modified()
            from vtkmodules.vtkCommonMath import vtkMatrix4x4
            mat = vtkMatrix4x4()
            for c in range(3):
                mat.SetElement(c, 3, float(origin[c]))
            e[2].SetUserMatrix(mat)
            e[2].SetVisibility(True)

    def _frame_clusters(self, rows: np.ndarray, pts: np.ndarray) -> List[dict]:
        return self._multitracks(rows, pts) if self._grouping() else []

    def _grouping(self) -> bool:
        """The multitracks formed: the symbols shown and the grouping on."""
        return self.cb_symbols.isChecked() and self.cb_grouping.isChecked()

    def _display_xy(self, pts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Display pixels (n, 2) of world points (n, 3), and which lie in front of the camera."""
        ren = self.plotter.renderer
        w, h = self.plotter.ren_win.GetSize()
        m4 = ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(ren.GetTiledAspectRatio(), -1.0, 1.0)
        mm = np.array([[m4.GetElement(i, j) for j in range(4)] for i in range(4)])
        p = np.c_[np.asarray(pts, float), np.ones(len(pts))] @ mm.T
        ok = p[:, 3] > 1e-12
        wq = np.where(ok, p[:, 3], 1.0)
        return np.c_[(p[:, 0] / wq + 1.0) * 0.5 * w, (p[:, 1] / wq + 1.0) * 0.5 * h], ok

    def _mt_box_px(self, rows: np.ndarray) -> Tuple[float, float]:
        """px: the (width, height) of a lone object's data box, the widest of rows' names (0, 0: no data boxes), the
        multitracks' second link (user, 8 November 2026: boxes of objects too close overlapped, a multitrack instead)."""
        if not self.cb_object_labels.isChecked() or not len(rows):
            return 0.0, 0.0
        full = self.tg_object_full.isChecked()
        name = max(len(self.truth.ids[i]) for i in rows)
        chars, lines = (max(name, 28), 7) if full else (max(name, 23), 3)   # (_box_texts: its longest line, its lines)
        font = DATA_FONT * self.ui_scale
        return BOX_CHAR_W * font * chars, BOX_LINE_H * font * lines

    def _multitracks(self, rows: np.ndarray, pts: np.ndarray) -> List[dict]:
        """The groups (two or more) of objects of one identity and class linked on screen by distances under
        MULTITRACK_PX x the UI size, except an object the view shows less than MULTITRACK_OFF_KM high at its own depth
        (zoomed in on it; judged at the focal point before, user 8 November 2026: the far objects behind a ship viewed
        close stayed apart), or whose data boxes would overlap beside their symbols, whatever the zoom (user,
        8 November 2026: their boxes piled up; zoomed in on them, they part on screen and split) (one to the next: a
        chain is one group); OWNSHIP never: k (indices into rows), q (their mean place), ident, cls."""
        if len(rows) < 2:
            return []
        xy, ok = self._display_xy(pts)
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (np.asarray(pts, float) - np.asarray(cam.GetPosition())) @ fwd
        near = 2.0 * depth * math.tan(math.radians(0.5 * cam.GetViewAngle())) < MULTITRACK_OFF_KM
        tr = self.truth
        lim = MULTITRACK_PX * self.ui_scale
        bw, bh = self._mt_box_px(rows[rows > 0])
        if fast.USE_NUMBA:
            c = self._mt_codes
            if c[0] != self._rec_gen or len(c[1]) != len(tr.ids) or c[2] != self._row_ident:
                names: Dict[Tuple[str, str], int] = {}
                code = np.array([names.setdefault((self._row_ident[i], tr.classes[i]), len(names)) for i in range(len(tr.ids))])
                c = self._mt_codes = (self._rec_gen, code, list(self._row_ident))
            code = np.where(ok & (rows > 0), c[1][rows], -1)
            labels = fast.multitrack_labels(np.nan_to_num(xy), code, float(lim), float(bw), float(bh), near)
            keep = np.flatnonzero(labels >= 0)
            keep = keep[np.argsort(labels[keep], kind="stable")]
            groups = np.split(keep, np.flatnonzero(np.diff(labels[keep])) + 1) if len(keep) else []
            return [dict(k=mem, q=pts[mem].mean(axis=0), ident=self._row_ident[rows[mem[0]]], cls=tr.classes[rows[mem[0]]])
                    for mem in groups]
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        keys: Dict[Tuple[str, str], List[int]] = {}
        for k, i in enumerate(rows):
            if i > 0 and ok[k]:
                keys.setdefault((self._row_ident[i], tr.classes[i]), []).append(k)
        out = []
        for (ident, cls), ks in keys.items():
            if len(ks) < 2:
                continue
            ks = np.array(ks)
            pairs = cKDTree(xy[ks]).query_pairs(lim, output_type="ndarray").reshape(-1, 2)
            pairs = pairs[~near[ks][pairs].any(axis=1)]
            if bw > 0.0 and bh > 0.0:                 # boxes that would overlap (Chebyshev on the box's axes)
                box = cKDTree(xy[ks] / [bw, bh]).query_pairs(1.0 - 1e-9, p=np.inf, output_type="ndarray").reshape(-1, 2)
                pairs = np.r_[pairs, box]
            if not len(pairs):
                continue
            g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(ks), len(ks)))
            n, lab = connected_components(g, directed=False)
            for c in range(n):
                mem = ks[lab == c]
                if len(mem) >= 2:
                    out.append(dict(k=mem, q=pts[mem].mean(axis=0), ident=ident, cls=cls))
        return out

    @staticmethod
    def _mt_signature(rows: np.ndarray, clusters: List[dict]) -> tuple:
        return tuple(sorted(tuple(sorted(int(rows[k]) for k in c["k"])) for c in clusters))

    def _mt_below(self, q: np.ndarray) -> np.ndarray:
        """Under each multitrack's symbol (its number), at the UI size."""
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= max(float(np.linalg.norm(up)), 1e-12)
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        wpp = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px
        depth = np.maximum((q - np.asarray(cam.GetPosition())) @ fwd, 1e-12)[:, None]
        return q - depth * wpp * (0.5 * SYMBOL_PX * self.ui_scale + MT_COUNT_GAP_PX) * up

    def _mt_counts(self, clusters: List[dict], tag: str = "") -> None:
        """The number of objects under each multitrack's symbol, in its frame's colour (one label set per
        identity); kept there by the camera changes (_place_symbols). tag: the radar tracks' multitracks apart from
        the truth objects' (the two sets overwrote each other's labels)."""
        pre = f"{DYN}mt_n_{tag}"
        self._mt_lbl = {k: v for k, v in getattr(self, "_mt_lbl", {}).items()
                        if not k.startswith(pre) or (not tag and k.startswith(f"{DYN}mt_n_trk_"))}
        by: Dict[str, List[dict]] = {}
        for c in clusters:
            by.setdefault(c["ident"], []).append(c)
        for ident, cs in by.items():
            name = f"{pre}{ident}"
            q = np.array([c["q"] for c in cs])
            new = name not in self._lab
            self._labels(name, self._mt_below(q), [str(len(c["k"])) for c in cs],
                         IDENTITY_COLORS.get(ident, TEXT_COLOR), DATA_FONT)
            if new:
                tp = self._lab[name].mapper.GetLabelTextProperty()
                tp.SetJustificationToCentered()
                tp.SetVerticalJustificationToTop()
                tp.BoldOn()
            self._mt_lbl[name] = q

    def _mt_box(self, c: dict, rows: np.ndarray, r: np.ndarray, v: np.ndarray) -> str:
        """A multitrack's data box: its number and class, its members' mean range and closing speed to OWNSHIP, and
        the closest approach of the member passing nearest (user, 30 October 2026: CPA and dCPA, as a lone object's)."""
        i = rows[c["k"]]
        r, v = self._live_rv(r, v)                    # (the node's body on its live path)
        rel, vrel = r[i] - r[0], v[i] - v[0]
        rng = np.linalg.norm(rel, axis=1)
        close = -1e3 * np.einsum("ij,ij->i", rel, vrel) / np.maximum(rng, 1e-12)
        lines = [f"{len(i)} x {c['cls']}", f"range {_dist_text(float(rng.mean()))}",
                 f"closing speed {float(close.mean()):+.0f} m/s"]
        if not self.tg_object_full.isChecked():
            return "\n".join(lines)
        t_c, d_c, reached = self._cpa_now()
        dc = d_c[i - 1]
        if np.isfinite(dc).any():
            m = int(i[np.nanargmin(dc)]) - 1
            lines += self._cpa_box(t_c[m], d_c[m], reached[m])
        return "\n".join(lines)

    def _cpa_box(self, tc: float, dc: float, ok: bool) -> List[str]:
        """The CPA and dCPA lines of a data box (none without a future record)."""
        if not np.isfinite(tc):
            return []
        if not ok:                                    # still closing at the run's end
            return [f"closest approach in > {tc - self.t:.0f} s", f"closest distance < {_dist_text(dc)}"]
        return ["closest approach: receding" if tc <= self.t + 1e-6 else f"closest approach in {tc - self.t:.1f} s",
                f"closest distance {_dist_text(dc)}"]

    def reload_symbols(self) -> None:
        """Tools > Symbol set (user, 15 December 2026): the symbols' actors taken away (their textures are the former
        set's), then the frame drawn again with the set in use."""
        for lay in self.__dict__.get("_sym_layers", {}).values():
            lay.clear()
        self._draw_frame()
        self._hub.now()

    def _symbols(self, pts: np.ndarray, paths: List[Optional[str]], tag: str = "") -> None:
        """The objects' symbols: square billboards facing the camera, SYMBOL_PX on screen, one textured mesh per
        symbol (all its objects at once: 1000+ objects), by the 3D views' one symbol layer (view3d.SymbolLayer, one
        per tag: another family of symbols in the same frame) on this view's corners (_sym_corners); a row without a
        symbol file falls back on a white dot. Kept facing the camera by its changes (_place_symbols)."""
        lay = self._sym_layers.get(tag)
        if lay is None:
            lay = self._sym_layers[tag] = v3.SymbolLayer(self.plotter, f"{DYN}sym_{tag}", corners=self._sym_corners,
                                                         items=self._dyn, on_new=_near_camera_precision)
        pts = np.asarray(pts, float)
        missing = lay.set(pts, paths, hide_others=False)     # (the unused ones hidden at the frame's end: _hide_unused)
        self._used.update(lay.shown)
        if missing:
            self._poly(f"{DYN}pts", pts[missing], color="#ffffff", point_size=v3.FALLBACK_DOT_PX,
                       render_points_as_spheres=True)

    def _sym_corners(self, q: np.ndarray, px: float = SYMBOL_PX) -> np.ndarray:
        """The four corners of each symbol centred on q, facing the camera, px (SYMBOL_PX) x the UI size on
        screen; range projection "full": kept in front of the bodies, the copies stand for the objects."""
        if self._full_projection():
            q = self._in_front(q)
        px = px * self.ui_scale
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        # each symbol drawn nearer the camera along its line of sight by the ship model's radius (same place on
        # screen): OWNSHIP's stays over its model up close (user, 30 October 2026)
        rel = np.asarray(q, float) - pos
        dist = np.linalg.norm(rel, axis=1)
        pull = np.minimum(getattr(self, "_model_r_km", 0.0), 0.9 * dist)
        q = q - (pull / np.maximum(dist, 1e-300))[:, None] * rel
        return v3.billboard(self.plotter, q, px)        # (shared: ui/common/view3d.py)

    def _place_symbols(self) -> None:
        """After a camera change: every shown symbol (and the selection's square) resized and turned toward the
        camera."""
        for lay in self.__dict__.get("_sym_layers", {}).values():
            lay.place()
        self._place_boxes()                           # the data boxes around their symbols
        for name, q in getattr(self, "_mt_lbl", {}).items():     # the multitracks' numbers under their symbols
            lab = self._lab.get(name)
            if lab is not None and lab.actor.GetVisibility() and len(q) == len(lab._last):
                lab.set(self._mt_below(q), lab._last)
        for name, (pts, shape, px) in self._glyphs.items():
            e = self._dyn.get(name)
            if e is not None and e[2].GetVisibility() and e[0][0] == len(pts) * len(shape):
                e[1].points = self._glyph_pts(pts, shape, px)
                e[1].Modified()
        e = self._dyn.get(f"{DYN}select")
        q = getattr(self, "_sel_pt", None)
        if e is not None and q is not None and e[2].GetVisibility() and e[0][0] == 4 * len(q):
            e[1].points = self._sym_corners(q, SELECT_PX)
            e[1].Modified()

    def _screen_len(self, a: np.ndarray) -> np.ndarray:
        """Length (scene units) at the points a (n, 3) that TRIAD_FRAC of the camera distance stands for at the
        focal point: the same length on screen wherever the point is, whatever the zoom."""
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (np.asarray(a, float) - np.asarray(cam.GetPosition())) @ fwd
        return TRIAD_FRAC * np.maximum(depth, 1e-9 * cam.GetDistance())

    def _scaled(self, name: str, a: np.ndarray, dirs: np.ndarray, **style) -> None:
        """Segments from the points a (n, 3) along the unit directions dirs (n, 3) (axes, noses) of a constant
        length on screen, kept so by every camera change (_place_scaled, user 29 October 2026: the axes follow
        the zoom)."""
        a, dirs = np.asarray(a, float), np.asarray(dirs, float)
        self._scaled_segs = getattr(self, "_scaled_segs", {})
        self._scaled_segs[name] = (a, dirs)
        self._poly(name, np.r_[a, a + self._screen_len(a)[:, None] * dirs], lines=_pairs(len(a)), **style)

    def _place_scaled(self) -> None:
        """After a camera change: the axes and noses (_scaled) and the 1:1 ship axes' labels at their length."""
        for name, (a, dirs) in getattr(self, "_scaled_segs", {}).items():
            e = self._dyn.get(name)
            if e is not None and e[2].GetVisibility() and e[0][0] == 2 * len(a):
                e[1].points = np.r_[a, a + self._screen_len(a)[:, None] * dirs]
                e[1].Modified()
        lab = self._lab.get(f"{DYN}ship_axes_lbl")
        if lab is not None and lab.actor.GetVisibility() and not self._global():
            lab.set(1.05 * self._screen_len(np.zeros((1, 3)))[:, None] * getattr(self, "_axes_dirs", np.eye(3)),
                    ["X", "Y", "Z (nose)"])

    def _draw_selection(self) -> None:
        """A square around the selected body where the view draws it (an object or OWNSHIP; none for the Earth, the
        Moon, the Sun), SELECT_PX on screen, kept facing the camera (_place_symbols)."""
        sel, q = self.selected, None
        if self.read_only:                                # (mission preparation: OWNSHIP selected for its Info alone,
            sel = None                                    # no square around it; user, 11 November 2026)
        if sel and sel.startswith(MT_SEL):                # a multitrack: its first member's
            sel = sel[len(MT_SEL):].split("|")[0]
        if sel and sel.startswith(TRACKS_SEL):            # several tracks (box selection): a square around each,
            pts = getattr(self, "_track_pts", {})         # one around a multitrack holding some of them (B4)
            qs, done = [], set()
            for key in selected_tracks(sel):
                if key not in pts:
                    continue
                c = next((n for n, (_q, ks) in enumerate(getattr(self, "_trk_clusters", [])) if key in ks), None)
                if c is None:
                    qs.append(pts[key])
                elif c not in done:
                    done.add(c)
                    qs.append(self._trk_clusters[c][0])
            q = np.array(qs, float).reshape(-1, 3) if qs else None
        elif sel and sel.startswith(TRACK_SEL):           # a radar track: where it is drawn (none once gone)
            q = getattr(self, "_track_pts", {}).get(sel)
        elif sel and sel.startswith(LINK_SEL):            # a data-link object: where it is drawn (UL-INFO)
            q = getattr(self, "_link_pts", {}).get(sel)
        elif sel and sel in getattr(self, "_mt_of", {}):    # absorbed in a multitrack: around it (user)
            q = np.asarray(self._mt_of[sel], float)
        elif sel and not sel.startswith(BODY_SEL):
            if self._global():
                r = getattr(self, "_frame_r", None)
                i = 0 if sel == OWNSHIP else (self.truth.row(sel) if sel in self.truth.ids else None)
                if r is not None and i is not None and np.isfinite(r[i, 0]):
                    q = np.asarray(r[i], float)
            else:
                q = np.zeros(3) if sel == OWNSHIP else getattr(self, "_screen_pts", {}).get(sel)
        self._sel_pt = None if q is None else np.asarray(q, float).reshape(-1, 3)
        if q is not None:
            n = len(self._sel_pt)
            lines = np.hstack([np.full((n, 1), 5), 4 * np.arange(n)[:, None] + np.array([0, 1, 2, 3, 0])]).ravel()
            self._poly(f"{DYN}select", self._sym_corners(self._sel_pt, SELECT_PX), lines=lines, color=SELECT_COLOR,
                       line_width=2)

    def select(self, oid: Optional[str]) -> None:
        """Select a body (an object's id, OWNSHIP, None: none) as a click on it in the view would: the square
        around it and its Info (the scenario tool's tree, user 29 October 2026)."""
        self.selected = oid or None
        self.custom_info = None
        self._draw_frame()
