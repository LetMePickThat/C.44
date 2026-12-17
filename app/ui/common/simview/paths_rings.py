"""The range projection, screen-space lines, truth / coast / ship / planned paths and the range rings.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
import time
from typing import Optional, Tuple
import numpy as np
from truth import geometry as sgeo, propagate as prop, scenario as scn
from ui.common.simview.constants import (
    COAST_REUSE_S, COAST_STEPS, COAST_STEP_S, DATA_FONT, DYN, MUTED_COLOR, PLANNED_DASH_PX, PROJ_ARC_DEG,
    PROJ_ARC_PTS, PROJ_DOT_PX, RING_COLOR, RING_COVER, RING_HIDDEN_BISECT, RING_HIDDEN_DOT_PX, RING_HYST,
    RING_LABEL_OFF, RING_MAX, RING_MIN_SIN_EL, RING_POINTS, RING_STEP_FRAC, SPOKE_LABEL_FRAC, SPOKE_STEP_DEG,
    VEL_ARROW_PX, VEL_WHITE,
)
from ui.common.simview.util import _as_groups, _group_mean, _nice, _pairs, _polylines, _rgb
from ui.common.simview.screen_lines import _arrowheads, _coast_reuse, _dashes, _occluded


class PathsRingsMixin:
    """SimView's paths rings methods (see the module's docstring)."""

    def _range_projection(self, pos: np.ndarray, rgb: np.ndarray) -> None:
        """Option "range projection" (user, 29 October 2026): each object copied into the plane of the range rings at
        its drawn range from the ship (the nearest point of the ring of that radius: its direction projected on the
        plane), linked to the object by the arc of the sphere of that radius around the ship (every point of it at
        the same range)."""
        proj = self._to_plane(pos)
        self._proj_src = (proj, rgb)
        self._draw_proj_pts()
        self._proj_arcs(f"{DYN}proj_arcs", pos, rgb)

    def _proj_arcs(self, name: str, pos: np.ndarray, rgb: np.ndarray) -> None:
        """The arcs of the range projection: from each point to its copy in the plane of the rings, on the sphere of
        its range around the ship (dotted on screen)."""
        rad = np.linalg.norm(pos, axis=1)
        u = pos / np.maximum(rad, 1e-300)[:, None]
        p = self._to_plane(pos) / np.maximum(rad, 1e-300)[:, None]
        th = np.arccos(np.clip(np.sum(u * p, axis=1), -1.0, 1.0))
        # dotted on screen (user, 29 then 30 October 2026: not to be taken for a trail or a planned trajectory,
        # dashed): each arc as a polyline, a point every PROJ_ARC_DEG, cut by _screen_lines
        k = np.clip(np.ceil(np.degrees(th) / PROJ_ARC_DEG) + 1, *PROJ_ARC_PTS).astype(int)
        arc_of = np.repeat(np.arange(len(pos)), k)                           # the arc of each point
        i = np.arange(len(arc_of)) - np.repeat(np.cumsum(k) - k, k)          # its rank on the arc
        s = (i / (k[arc_of] - 1))[:, None]                                   # 0 at the object, 1 in the plane
        t = th[arc_of][:, None]
        sin_t = np.maximum(np.sin(t), 1e-12)
        small = t < 1e-6
        a = np.where(small, 1.0 - s, np.sin((1.0 - s) * t) / sin_t)         # slerp from u (s = 0) to p (s = 1)
        b = np.where(small, s, np.sin(s * t) / sin_t)
        arc = (a * u[arc_of] + b * p[arc_of]) * rad[arc_of][:, None]
        self._screen_lines(name, arc, k, np.repeat(rgb, k, axis=0), PROJ_DOT_PX, front=True,
                           line_width=1.5, opacity=0.8)

    def _draw_proj_pts(self) -> None:
        proj, rgb = self._proj_src
        self._poly(f"{DYN}proj_pts", self._in_front(proj), rgb=rgb, point_size=7, render_points_as_spheres=True,
                   opacity=0.8)

    def _in_front(self, pts: np.ndarray) -> np.ndarray:
        """Points hidden by a celestial body (or inside it) brought halfway to its surface along their line of sight:
        the same place on screen, in front of the body (user, 30 October 2026: the projections stay shown)."""
        discs = list(getattr(self, "_planets_drawn", {}).values())
        if not discs or not len(pts):
            return pts
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        hid, entry = _occluded(pts, eye, discs)
        if not hid.any():
            return pts
        out = np.array(pts, float)
        d = out[hid] - eye
        out[hid] = eye + d * (0.5 * entry[hid] / np.linalg.norm(d, axis=1))[:, None]
        return out

    def _screen_lines(self, name: str, pts: np.ndarray, counts: np.ndarray, rgb: np.ndarray, pattern, *,
                      tips: Optional[tuple] = None, front: bool = False, **style) -> None:
        """Lines whose look is set on screen (user, 30 October 2026): the polylines (pts, counts, rgb per point)
        dashed by pattern (on, off px at UI size 100 %), and / or arrowheads at tips (their points, the points
        before, their rgb); drawn again at each camera change (_on_camera). front: kept in front of the bodies
        (_in_front)."""
        self._screen_src[name] = (pts, counts, rgb, pattern, tips, front, style)
        self._draw_screen(name)

    def _draw_screen(self, name: str) -> None:
        pts, counts, rgb, pattern, tips, front, style = self._screen_src[name]
        if front:
            pts = self._in_front(pts)
        cam, size = self.plotter.camera, self.plotter.ren_win.GetSize()
        if min(size) <= 0:                             # (not shown yet: the widget's size)
            size = (max(self.plotter.width(), 1), max(self.plotter.height(), 1))
        if pattern is not None:
            q, lines, c = _dashes(pts, counts, rgb, cam, size, pattern[0] * self.ui_scale, pattern[1] * self.ui_scale)
            self._poly(name, q, lines=lines, rgb=c, **style)
        if tips is not None:
            q, lines, c = _arrowheads(*tips, cam, size, VEL_ARROW_PX * self.ui_scale)
            self._poly(name + "_tips", q, lines=lines, rgb=c, **style)

    def _to_plane(self, pts: np.ndarray) -> np.ndarray:
        """Points of the ship view moved into the plane of the range rings at the same drawn range (the nearest
        point of the ring of that radius: the direction projected on the plane; on the plane's axis, toward e1)."""
        _h, e1, e2, _c = self._ring_frame()
        nrm = np.cross(e1, e2)
        pts = np.asarray(pts, float)
        rad = np.linalg.norm(pts, axis=-1)
        u = pts / np.maximum(rad, 1e-300)[..., None]
        p = u - (u @ nrm)[..., None] * nrm
        pn = np.linalg.norm(p, axis=-1)
        p = np.where((pn > 1e-9)[..., None], p / np.maximum(pn, 1e-300)[..., None], e1)
        return p * rad[..., None]

    def _full_projection(self) -> bool:
        """Ship view, range projection "full": every body and path drawn in the plane of the rings."""
        return not self._global() and self.cb_proj.isChecked() and self.tg_proj_full.isChecked()

    def _truth_lines(self, name: str, rows, rgb: np.ndarray, t0: float, t1: float, look: str = "", **style) -> None:
        """Global view: the rows' paths over [t0, t1] in their colours, through the truth records on the run's grid
        (_path_stride) between the interpolated states at t0 and t1; not drawn when empty. rows: indices, or groups
        of indices (a multitrack: one path, its members' mean). look "planned": dashed on screen (the truth trails were
        removed 13 December 2026: the trails are the radar tracks')."""
        if t1 <= t0 or not len(rows):
            return
        tr = self.truth
        groups = _as_groups(rows)
        ks = np.arange(0, len(tr.t_s), self._path_stride)
        ks = ks[(tr.t_s[ks] > t0) & (tr.t_s[ks] < t1)]
        pts = _group_mean(np.concatenate([sgeo.states_at(tr, t0)[0][None], tr.r_km[ks],
                                          sgeo.states_at(tr, t1)[0][None]]), groups)
        self._styled_lines(name, pts, rgb, np.r_[t0, tr.t_s[ks], t1], t0, t1, look, **style)

    def _styled_lines(self, name: str, pts: np.ndarray, rgb: np.ndarray, ts: np.ndarray, t0: float, t1: float,
                      look: str, **style) -> None:
        """The paths pts (n_t, n, 3) at the times ts in their colours rgb (n, 3), drawn as look says (_truth_lines)."""
        ok = np.isfinite(pts[..., 0])
        pl = _polylines(np.where(ok[..., None], pts, 0.0), ok)
        if pl is None:
            return
        q, lines, c, keep = pl
        col = np.repeat(rgb[keep], c, axis=0)
        if look == "planned":
            self._screen_lines(name, q, c, col, PLANNED_DASH_PX, **style)
            return
        self._poly(name, q, lines=lines, rgb=col, **style)

    def _coast(self, r: np.ndarray, v: np.ndarray, dur: Optional[float] = None,
               cache: str = "_coast_cache") -> np.ndarray:
        """The free fall of the states r, v (n, 3) at t over the orbital vector's duration, or dur (prop.coast: the
        run's gravity, no burn, no guidance), positions (n_pts, n, 3) from the central body; cache: the attribute
        that keeps the propagation (one per user: the objects' vectors, the radar tracks')."""
        dur = self.sp_orbit.value() if dur is None else float(dur)
        need = self.t + dur
        third = getattr(self, "_coast_third", None)
        if prop.THIRD_BODY and (third is None or third[0] < need):            # the bodies' grid over the fall
            span = max(need, 2.0 * self.extent())
            self._coast_third = third = (span, prop.view_third_bodies(self.truth.body.name, scn.epoch(self.sc), span))
        n = int(np.clip(math.ceil(dur / COAST_STEP_S), *COAST_STEPS))
        h = dur / n
        now = time.perf_counter()
        c = getattr(self, cache, None)
        if (c is not None and c.get("gen") == self._rec_gen and c["rows"] == len(r) and c["h"] == h
                and now - c["wall"] < COAST_REUSE_S
                and c["t0"] <= self.t and self.t + dur <= c["t0"] + h * (len(c["path"]) - 3)):
            out = _coast_reuse(c["path"], c["t0"], h, self.t, n, r, v)
            if out is not None:
                return out
        # propagated over a little more than the duration (the frames to come within COAST_REUSE_S, at the speed
        # played), on the same steps: its first n + 1 points are the free fall of t itself
        ext = int(math.ceil(min(self._speeds[self.cb_speed.currentIndex()] * COAST_REUSE_S * 1.5, dur) / h)) + 3
        path = prop.coast(self.truth.body, third[1] if third else None, r, v, self.t, h * (n + ext), n + ext)
        setattr(self, cache, {"gen": self._rec_gen, "rows": len(r), "h": h, "wall": now, "t0": self.t, "path": path})
        return path[:n + 1]

    def _ship_coast(self, r: np.ndarray, v: np.ndarray, rs: np.ndarray, vs: np.ndarray, dur: Optional[float] = None,
                    cache: str = "_coast_cache") -> np.ndarray:
        """Ship view: the rows' free falls from t as the ship view draws a body (as "planned trajectory" does, user
        29 October 2026): relative to OWNSHIP's own free fall at the same instant, in the ship's frame at that instant
        (its attitude of the run, held at the run's end beyond it), at 1:1. Without a
        manoeuvre it lies on the planned trajectory."""
        path = self._coast(np.r_[r[:1], rs], np.r_[v[:1], vs], dur, cache)        # (n_pts, 1 + n, 3)
        ts = self.t + np.linspace(0.0, self.sp_orbit.value() if dur is None else float(dur), len(path))
        if self._orbital():                            # the local orbital frame along OWNSHIP's own fall
            vs_ = np.gradient(path[:, 0], ts, axis=0) if len(ts) > 1 else np.r_[v[:1]]
            ms = prop.pnr_matrix(path[:, 0], vs_)
        else:
            ms = np.array([self.truth.attitude("ship", float(min(t, self.t_known()))) for t in ts])
        rel = np.einsum("kni,kij->knj", path[:, 1:] - path[:, :1], ms)           # ship frame at each instant
        rng = np.linalg.norm(rel, axis=2)
        ok = np.isfinite(rng) & (rng > 0)
        rad = np.where(ok, rng, 1.0)
        return np.where(ok[..., None], rel / np.where(ok, rng, 1.0)[..., None] * rad[..., None], np.nan)

    def _coast_lines(self, path: np.ndarray, rgb: np.ndarray) -> None:
        if self._full_projection():
            path = self._to_plane(path)
        pl = _polylines(path, np.isfinite(path[..., 0]))
        if pl is not None:
            pts, lines, c, keep = pl
            light = (1.0 - VEL_WHITE) * np.asarray(rgb[keep], float) + VEL_WHITE * 255.0   # (user, 30 October 2026)
            col = np.repeat(light, c, axis=0).astype(np.uint8)
            self._poly(f"{DYN}vel", pts, lines=lines, rgb=col, line_width=2)
            end = np.cumsum(c) - 1                                         # each path's last point, its arrowhead
            self._screen_lines(f"{DYN}vel_arrow", pts, c, col, None, tips=(pts[end], pts[end - 1], light),
                               line_width=2)

    def _ship_lines(self, name: str, js, rgb: np.ndarray, sel: np.ndarray, look: str = "", **style) -> None:
        """Ship view: the objects' (columns js of the geometry, or groups of columns: a multitrack's mean) paths
        through the records sel, in their colours, drawn as look says (_truth_lines)."""
        g = self.g
        groups = _as_groups(js)
        if not groups:
            return
        cols = np.unique(np.concatenate(groups))
        where = {c: k for k, c in enumerate(cols)}
        if look == "planned":                          # the records on the run's grid, the next ones in full
            pts, ts = self._planned_records(cols, sel)
        else:
            pts, ts = self._view_records(sel, cols), g.t_s[sel]
        pts = _group_mean(pts, [np.array([where[c] for c in gr]) for gr in groups])
        if self._full_projection():                    # (the gaps kept: NaN)
            pts = np.where(np.isfinite(pts), self._to_plane(np.where(np.isfinite(pts), pts, 0.0)), np.nan)
        self._styled_lines(name, pts, rgb, ts, self.t - self.sp_dur.value(), self.t, look, **style)

    def _view_records(self, sel: np.ndarray, cols: np.ndarray) -> np.ndarray:
        """The objects (columns cols of the geometry) at the records sel, in the view's frame (n_t, n, 3)."""
        g, tr = self.g, self.truth
        if self._orbital() and len(tr.t_s) == len(g.t_s):   # each record in the orbital frame at its instant
            rs = tr.r_km[sel][:, :1]
            ax = prop.pnr_matrix(rs[:, 0], tr.v_kms[sel][:, 0])               # (n_t, 3, 3)
            return np.einsum("kni,kij->knj", tr.r_km[sel][:, cols + 1] - rs, ax)
        rr = g.range_km[sel][:, cols]                                  # (n_t, n)
        # (the geometry's are from the apertures, the view's from the centre of gravity)
        return sgeo.ARRAY_KM + g.dir_ship[sel][:, cols] * np.where(np.isfinite(rr), rr, np.nan)[..., None]

    def _planned_records(self, cols: np.ndarray, sel: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The planned paths of the columns cols: the records sel up to the next point of the run's grid
        (_path_stride), then that grid, computed once per run and view (every record at every frame, 2400 x 200
        points at x10, took 40 of the frame's 48 ms): (n_t, n, 3) and their times."""
        g = self.g
        idx = np.flatnonzero(sel)
        if not len(idx):
            return np.zeros((0, len(cols), 3)), np.zeros(0)
        c = getattr(self, "_grid_paths", None)
        # (kept per record, view and stride; the live record's growth adds the new grid points only: the whole grid
        # was made again at every refresh)
        mode = (self._rec_gen, self._orbital(), self._path_stride, len(self.truth.t_s) == len(g.t_s))
        n = len(g.t_s)
        if c is None or c[0] != mode or c[4] > n:
            ks = np.arange(0, n, self._path_stride)
            c = self._grid_paths = (mode, None, ks, self._view_records(ks, np.arange(g.range_km.shape[1])), n)
        elif c[4] < n:
            ks = np.arange(0, n, self._path_stride)
            new = ks[len(c[2]):]
            grid = np.concatenate([c[3], self._view_records(new, np.arange(g.range_km.shape[1]))]) if len(new) else c[3]
            c = self._grid_paths = (mode, None, ks, grid, n)
        ks, grid = c[2], c[3]
        n = int(np.searchsorted(ks, idx[0]))           # the first grid point from here on
        near = idx[idx < ks[n]] if n < len(ks) else idx
        return (np.concatenate([self._view_records(near, cols), grid[n:][:, cols]]),
                np.r_[g.t_s[near], g.t_s[ks[n:]]])

    def _ring_frame(self):
        """(visible half-height at the ship, the rings' plane axes e1, e2, the radius they must reach: the farthest
        corner of the 3D view in that plane). The render window's size (the Qt widget's may differ)."""
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        d0 = float(np.linalg.norm(pos))
        half = d0 * math.tan(math.radians(0.5 * cam.GetViewAngle()))
        w, h = self.plotter.ren_win.GetSize()
        aspect = w / max(h, 1)
        # the rings lie in the ship's XY plane (the PPI rings option, in the screen's plane, removed: user,
        # 29 October 2026, hard to read in practice)
        e1, e2 = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
        sin_el = abs(float(pos[2])) / max(d0, 1e-12)
        cover = RING_COVER * max(half * math.hypot(1.0, aspect), half / max(sin_el, RING_MIN_SIN_EL))
        return half, e1, e2, cover

    def _update_rings(self) -> None:
        """Range rings of the ship view, spaced RING_STEP_FRAC of the visible half-height apart around the ship and
        out to the corners of the whole 3D view (partly drawn there, user 29 October 2026), so they stay at about the
        same place on screen whatever the zoom; each carries the round range (1-2-5) of its radius at this zoom."""
        if self.truth is None or self._global() or getattr(self, "_in_rings", False):
            return
        if not self.cb_rings.isChecked():               # RNG RINGS off (user, 13 December 2026): rings and spokes
            for n in (f"{DYN}rings", f"{DYN}rings_hidden", f"{DYN}spokes"):
                e = self._dyn.get(n)
                if e is not None:
                    e[2].SetVisibility(False)
            for n in (f"{DYN}rings_lbl", f"{DYN}spokes_lbl"):
                lab = self._lab.get(n)
                if lab is not None:
                    lab.actor.SetVisibility(False)
            self._rings_key = None
            return
        self._in_rings = True
        try:
            half, e1, e2, cover = self._ring_frame()
            step = RING_STEP_FRAC * half
            ang = np.linspace(0.0, 2.0 * math.pi, RING_POINTS)
            pts, lines, lab_p, lab_t, seen = [], [], [], [], set()
            # always at the same place on screen (user, 29 October 2026): only the range they carry follows the zoom
            # (round steps in km)
            # the step kept while it stays within RING_HYST of the ideal one (user, 29 October 2026: a slight camera
            # move near a rounding threshold redrew every ring); only the outer rings come and go with the view
            keep = getattr(self, "_ring_keep", {})
            s1 = keep.get("true")
            if s1 is None or not 1.0 / RING_HYST <= s1 / step <= RING_HYST:
                s1 = _nice(step)
            keep["true"] = s1
            values = [k * s1 for k in range(1, min(RING_MAX, int(math.ceil(cover / s1))) + 1)]
            self._ring_keep = keep
            # drawn again only when what they depend on changed (display speed, user 12 December 2026: 3 ms a frame):
            # the camera, the window, the UI size, the spokes' labels and the bodies that may hide a ring, these to
            # the pixel at the ship's distance; else the same actors kept for this frame
            cam = self.plotter.camera
            size = tuple(self.plotter.ren_win.GetSize())
            eye = np.asarray(cam.GetPosition(), float)
            spoke_txt = tuple(f"{self._azimuth_label(a):g}°" for a in np.arange(0.0, 360.0, SPOKE_STEP_DEG))
            tol = max(2.0 * half / max(size[1], 1), 1e-9)
            reach = float(np.linalg.norm(eye)) + (max(values) if values else 0.0)
            near = tuple(sorted((tuple(np.rint(np.asarray(c, float) / tol).astype(np.int64).tolist()), round(rad / tol))
                                for c, rad in getattr(self, "_planets_drawn", {}).values()
                                if float(np.linalg.norm(np.asarray(c, float) - eye)) - float(rad) < reach))
            # CEL OBJS PART (user, 13 December 2026): the bodies opaque as in the global view, no dotted ring behind
            part = self.cb_bodies.isChecked() and not self.tg_bodies_full.isChecked()
            key = (tuple(eye.tolist()), tuple(cam.GetFocalPoint()), tuple(cam.GetViewUp()), cam.GetViewAngle(), size,
                   self.ui_scale, s1, tuple(values), spoke_txt, near, part)
            names = (f"{DYN}rings", f"{DYN}rings_lbl", f"{DYN}rings_hidden", f"{DYN}spokes", f"{DYN}spokes_lbl")
            old = getattr(self, "_rings_key", None)
            if old is not None and old[0] == key and self._rings_kept(names, old[1]):
                return
            self._rings_key = None
            for nice in values:
                # (the zoom bounds hold _max_view_km() at the half-height: beyond, the corners keep their rings)
                if nice in seen:
                    continue
                seen.add(nice)
                rad = nice
                off = len(pts) * RING_POINTS
                pts.append(rad * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2))
                lines.append(np.r_[RING_POINTS, off + np.arange(RING_POINTS)])
                # each value where its ring crosses the azimuths 0 and 180 (user, 30 October 2026)
                lab_p += [sign * rad * e1 + RING_LABEL_OFF * half * e2 for sign in (1.0, -1.0)]
                lab_t += [f"{nice:g} km" if nice >= 1.0 else f"{1e3 * nice:.3g} m"] * 2
            if pts:
                self._poly(f"{DYN}rings", np.vstack(pts), lines=np.hstack(lines), color=RING_COLOR, line_width=1)
                lab_p = np.array(lab_p)
                if part and len(lab_p):                  # (PART: the values behind a body hidden with their ring)
                    vis = ~self._behind_bodies(lab_p, eye)
                    lab_p, lab_t = lab_p[vis], [x for x, k in zip(lab_t, vis) if k]
                self._labels(f"{DYN}rings_lbl", lab_p, lab_t, MUTED_COLOR, DATA_FONT)
                q, counts = self._hidden_arcs(np.array(sorted(seen)), e1, e2)
                if part:
                    q, counts = q[:0], counts[:0]
                self._screen_lines(f"{DYN}rings_hidden", q, counts, np.tile(_rgb(RING_COLOR), (len(q), 1)).astype(np.uint8),
                                   RING_HIDDEN_DOT_PX, line_width=1)
            # azimuth spokes in the rings' plane: from the ship's centre out to the corners of the view every 45 deg,
            # phi from +X toward +Y (the ship frame's convention), labelled inside the view
            az = np.radians(np.arange(0.0, 360.0, SPOKE_STEP_DEG))
            d = np.cos(az)[:, None] * e1 + np.sin(az)[:, None] * e2
            self._poly(names[3], np.r_[np.zeros((len(az), 3)), cover * d], lines=_pairs(len(az)),
                       color="#3a4256", line_width=1)
            self._labels(names[4], SPOKE_LABEL_FRAC * half * d, list(spoke_txt), MUTED_COLOR, DATA_FONT)
            self._rings_key = (key, self._screen_src.get(names[2]))
        finally:
            self._in_rings = False

    def _behind_bodies(self, pts: np.ndarray, eye: np.ndarray) -> np.ndarray:
        """(n,) bool: each point hidden from the eye by a celestial body drawn (its centre and radius)."""
        out = np.zeros(len(pts), bool)
        for c, rad in getattr(self, "_planets_drawn", {}).values():
            c = np.asarray(c, float)
            d = pts - eye
            L = np.linalg.norm(d, axis=1)
            u = d / np.maximum(L, 1e-12)[:, None]
            tc = u @ (c - eye)
            miss2 = np.sum((eye + tc[:, None] * u - c) ** 2, axis=1)
            out |= (tc > 0) & (tc < L) & (miss2 < float(rad) ** 2)
        return out

    def _rings_kept(self, names: tuple, hidden_src) -> bool:
        """The rings' actors of the last drawing kept for this frame (marked used); False when one of them is no
        longer shown as drawn (hidden meanwhile: drawn again)."""
        rings, lbl, hidden, spokes, spokes_lbl = names
        for n in (rings, spokes):
            e = self._dyn.get(n)
            if e is None or not e[2].GetVisibility():
                return False
        for n in (lbl, spokes_lbl):
            lab = self._lab.get(n)
            if lab is None or not lab.actor.GetVisibility():
                return False
        if hidden_src is not None:
            e = self._dyn.get(hidden)
            if len(hidden_src[0]) and (e is None or not e[2].GetVisibility()):
                return False
            self._screen_src[hidden] = hidden_src
            self._used.add(hidden)
        self._used.update((rings, lbl, spokes, spokes_lbl))
        return True

    def _hidden_arcs(self, radii: np.ndarray, e1: np.ndarray, e2: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The parts of the range rings (radii) hidden by a celestial body (user, 30 October 2026, drawn dotted): each
        point brought halfway to the surface along its line of sight, the same place on screen in front of the body
        (the depth test hides the ring itself): (points, count of each arc)."""
        none = np.zeros((0, 3)), np.zeros(0, int)
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        step = 2.0 * math.pi / (RING_POINTS - 1)
        th = step * np.arange(RING_POINTS - 1)

        def at(rad, a):
            return rad[..., None] * (np.cos(a)[..., None] * e1 + np.sin(a)[..., None] * e2)

        grid = at(radii[:, None], th[None, :])
        # (a body whose near side is farther from the eye than every ring point hides none: the planets and their
        # moons, millions of km away, left out at once; each was tested on the whole grid, 4-5 ms a frame)
        reach = float(np.max(np.linalg.norm(grid - eye, axis=-1))) if grid.size else 0.0
        near = [d for d in getattr(self, "_planets_drawn", {}).values()
                if float(np.linalg.norm(np.asarray(d[0], float) - eye)) - float(d[1]) < reach]
        discs = [d for d in near if _occluded(grid, eye, [d])[0].any()]
        if not discs:
            return none
        hid = _occluded(grid, eye, discs)[0]
        rows, a_hid, a_vis, spans = [], [], [], []                # one (hidden side, visible side) per end of an arc
        for i in np.flatnonzero(hid.any(axis=1)):
            h = hid[i]
            if h.all():
                spans.append((radii[i], 0.0, 2.0 * math.pi, None))
                continue
            starts = np.flatnonzero(~h & np.roll(h, -1))          # the point before each hidden arc
            ends = np.flatnonzero(h & np.roll(~h, -1))            # the last point of each
            if ends[0] < starts[0]:
                ends = np.roll(ends, -1)
            for s, e in zip(starts, ends):
                spans.append((radii[i], None, None, len(rows)))
                rows += [radii[i], radii[i]]
                a_hid += [th[s] + step, th[e] + (2.0 * math.pi if e < s else 0.0)]
                a_vis += [th[s], th[e] + step + (2.0 * math.pi if e < s else 0.0)]
        rad = np.array(rows, float)
        a, b = np.array(a_hid, float), np.array(a_vis, float)
        for _ in range(RING_HIDDEN_BISECT if len(a) else 0):      # the place where each arc ends, within the step
            mid = 0.5 * (a + b)
            h = _occluded(at(rad, mid), eye, discs)[0]
            a, b = np.where(h, mid, a), np.where(h, b, mid)
        arcs = []
        for r, a0, a1, k in spans:
            if k is not None:
                a0, a1 = a[k], a[k + 1]
            inner = step * np.arange(math.floor(a0 / step) + 1, math.ceil(a1 / step))
            ring = at(np.array(r), np.r_[a0, inner, a1])
            entry = _occluded(ring, eye, discs)[1]
            d = ring - eye
            arcs.append(eye + d * (0.5 * entry / np.linalg.norm(d, axis=1))[:, None])
        return np.vstack(arcs), np.array([len(x) for x in arcs], int)
