"""Clicks and selection: picking a body / mark / track, the box selection, the classification / characterisation / target actions (the context menus themselves stay in sim_view.py, where tests patch QMenu).

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple
import numpy as np
from PyQt5.QtCore import QTimer
from truth import geometry as sgeo
from ui.common.simview.constants import (
    BODY_NAMES, BODY_SEL, BOX_SELECT_COLOR, BOX_SELECT_FILL, BOX_SELECT_PX, CENTRAL, CLICK_PX, LINK_SEL, MOON_DATA,
    MT_SEL, OWNSHIP, TRACKS_SEL, TRACK_SEL,
)
from ui.common.simview.util import _group_mean, _rgb
from ui.common.simview.texts import selected_tracks


class PickingMixin:
    """SimView's picking methods (see the module's docstring)."""

    # ------------------------------------------------------------------ L5 information
    def _on_click(self, obj, _event) -> None:
        """L5 (user, 29 October 2026, no lists): a click near an object (OWNSHIP included) shows its information; a
        double-click centres the view on it, in the global view also on the Earth, the Moon or the Sun (a click on
        its disc), and on nothing back to the default centre."""
        if self.truth is None:
            return
        x, y = obj.GetEventPosition()
        self._box0 = None if (obj.GetShiftKey() or obj.GetControlKey()) else (x, y)   # (B1: VTK keeps those)
        self._boxing = False
        if self.read_only:                            # (read only: OWNSHIP's Info alone, user 10 November 2026)
            if obj.GetRepeatCount() >= 1 and self._pick(x, y) == OWNSHIP:
                self.centre = OWNSHIP                 # a double-click on OWNSHIP: the view back on it, the zoom
                self.recentre()                       # kept (user, 11 November 2026)
            return
        best, best_d = self._pick(x, y, with_distance=True)
        mark = self._live_mark_at(x, y)
        if mark is not None and mark[0] < best_d:     # U6: an ownship manoeuvre's mark nearer than any body: its
            self.live_line_picked.emit(mark[1])       # line selected (a body under it keeps its click)
            return
        ref = None
        hit = self._marker_at(x, y)
        if hit is not None and hit[0] < best_d:      # an event's mark nearer than any body: its body (and manoeuvre)
            _d, row, ref = hit
            best = OWNSHIP if row == 0 else self.truth.ids[row]
        double = obj.GetRepeatCount() >= 1
        members = best[len(MT_SEL):].split("|") if best and best.startswith(MT_SEL) else [best]
        if self.node.target is not None and not any(self.node.owns("ship" if b == OWNSHIP else b) for b in members):
            self.node.release()                       # another body or nothing: the manoeuvre let go (user)
            self._draw_frame()
        if best is not None and best.startswith((TRACK_SEL, LINK_SEL)):   # a radar track or a link object: its Info and square; a double-click
            self._select(best)                                # centres the view on it, as on an object (user, 13
            if double:                                        # December 2026)
                self.set_centre(best)
            return
        if best is not None:
            self._select(best)
            self.picked.emit(best)                    # the editor's tree follows (user, 29 October 2026)
            if ref is not None and ref[2] >= 0:       # ... and its action list, the node shown (user, 8 Nov 2026)
                self.manoeuvre_picked.emit(*ref)
            if double:
                self.set_centre(members[0])           # (a multitrack: centred on its first member)
            return
        body = self._body_under(x, y)
        if body is not None:
            self._select(BODY_SEL + body)                # a celestial body: its facts (user, 29 October 2026)
        elif (self.selected or "").startswith(TRACKS_SEL):
            self._select(None)                           # a click on nothing: the box selection cleared (B5)
        if double:
            self.set_centre(body or CENTRAL)

    def _marker_at(self, x: float, y: float) -> Optional[Tuple[float, int, Tuple[str, str, int]]]:
        """(distance px, truth row, origin) of the event's mark drawn nearest the display point (x, y), within
        CLICK_PX (global view, events shown, marks still to come as _draw_markers); None: none."""
        mk = getattr(self, "_markers", None)
        refs = getattr(self, "_marker_refs", None)
        if mk is None or refs is None or not len(mk[0]) or not self._global() or not self.cb_events.isChecked():
            return None
        t, pts, _labels, rows = mk
        ren = self.plotter.renderer
        best = None
        for k in np.flatnonzero(t >= self.t - 1e-9):
            w = pts[k]
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = math.hypot(dx - x, dy - y)
            if dd < CLICK_PX and (best is None or dd < best[0]):
                best = (dd, int(rows[k]), refs[k])
        return best

    def _pick(self, x: float, y: float, with_distance: bool = False):
        """The selection key of the body drawn nearest the display point (x, y), within CLICK_PX; None: none
        (with_distance: (key, its distance in px, CLICK_PX when none))."""
        pts = self._pick_points()
        ren = self.plotter.renderer
        best, best_d = None, CLICK_PX
        for oid, w in pts.items():
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = math.hypot(dx - x, dy - y)
            if dd < best_d:
                best, best_d = oid, dd
        return (best, best_d) if with_distance else best

    def _pick_points(self) -> dict:
        """The pickable keys and their world places: the bodies drawn (OWNSHIP, the truth's objects when shown, a
        multitrack as one key) and the radar's tracks."""
        if self._global():
            r, _ = sgeo.states_at(self.truth, self.t)
            pts = {(OWNSHIP if i == 0 else oid): r[i] for i, oid in enumerate(self.truth.ids) if np.isfinite(r[i, 0])}
        else:
            pts = dict(getattr(self, "_screen_pts", {}), **{OWNSHIP: np.zeros(3)})
        truth_shown = self._radar_shows_truth()
        if not truth_shown:                           # Radar view: the truth's objects are not drawn, not picked
            pts = {k: q for k, q in pts.items() if k == OWNSHIP}     # (user, 13 December 2026, as the bodies)
        pts.update(getattr(self, "_track_pts", {}))              # the radar's tracks (user, 13 December 2026)
        pts.update(getattr(self, "_link_pts", {}))               # the data link's friendly objects (UL-INFO)
        for key, q in (getattr(self, "_mt_click", {}) if truth_shown else {}).items():   # a multitrack: one
            for oid in key[len(MT_SEL):].split("|"):                                     # target, its members not
                pts.pop(oid, None)
            pts[key] = q
        return pts

    def _body_under(self, x: float, y: float) -> Optional[str]:
        """The celestial body whose disc on screen holds the display point (x, y) (global view; ship view: as drawn
        by "celestial objects"), the nearest to the camera first, but a planet before its moons when the point is on
        both (user, 30 October 2026: a click near a planet and its moons is the planet's); None: none."""
        if self._global():
            at = self._bodies_at()
            keep = set(self._bodies_shown())             # (user, 13 December 2026: a hidden body not picked)
            discs = {name: (at[key], self._body_radius(key)) for name, key in BODY_NAMES.items() if key in keep}
        else:
            discs = {name: getattr(self, "_ship_discs", {})[key] for name, key in BODY_NAMES.items()
                     if self.cb_bodies.isChecked() and key in getattr(self, "_ship_discs", {})}
        ren = self.plotter.renderer
        cam = np.asarray(self.plotter.camera.GetPosition())
        up = np.asarray(self.plotter.camera.GetViewUp(), float)
        hits = []
        for name, (c, rad) in discs.items():
            pc, pe = [], []
            for w, out in ((c, pc), (c + rad * up, pe)):
                ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
                ren.WorldToDisplay()
                out.extend(ren.GetDisplayPoint()[:2])
            if math.hypot(pc[0] - x, pc[1] - y) <= max(math.hypot(pe[0] - pc[0], pe[1] - pc[1]), CLICK_PX):
                hits.append((float(np.linalg.norm(c - cam)), name))
        names = {n for _d, n in hits}
        hits = [h for h in hits if not (BODY_NAMES[h[1]] in MOON_DATA and next(
            (n for n, k in BODY_NAMES.items() if k == MOON_DATA[BODY_NAMES[h[1]]]["planet"]), None) in names)]
        return min(hits)[1] if hits else None

    def _select(self, oid: str) -> None:
        self.select(oid)

    # ------------------------------------------------------------------ the target (user, 1 November 2026)
    def _rows_of(self, key: Optional[str]) -> Optional[np.ndarray]:
        """The truth rows of a selection key (OWNSHIP, an object, a multitrack: its members); None: a celestial body,
        nothing, or bodies absent from this run."""
        if not key or key.startswith(BODY_SEL) or key.startswith(TRACK_SEL) or key.startswith(TRACKS_SEL) \
                or key.startswith(LINK_SEL):
            return None
        tr = self.truth
        ids = key[len(MT_SEL):].split("|") if key.startswith(MT_SEL) else [key]
        rows = [0 if x == OWNSHIP else tr.row(x) for x in ids if x == OWNSHIP or x in tr.ids]
        return np.array(rows, int) if rows else None

    def _on_right_click(self, x: float, y: float) -> None:
        """A right click (not a drag) on a unit other than the one selected: its menu (a body must be selected). TAC
        DISP (MANUAL-ID, MANUAL-CHAR, user 14 December 2026): on a track, its manual classification and
        characterisation menu."""
        if self.truth is not None and self._radar_shows_tracks():   # (RV-5: TAC DISP and RADAR DATA)
            key = self._pick(x, y)
            if key is not None and key.startswith(TRACK_SEL) and key[len(TRACK_SEL):].isdigit():
                many = selected_tracks(self.selected)
                if len(many) > 1 and key in many:      # (B6: a track of the box selection: the menu for all of them)
                    tids = [int(k[len(TRACK_SEL):]) for k in many]
                    QTimer.singleShot(0, lambda: self._classify_menu_many(tids))
                    return
                QTimer.singleShot(0, lambda: self._classify_menu(int(key[len(TRACK_SEL):])))
                return
        if self.truth is None or self.read_only:
            return
        key = self._pick(x, y)
        sel = self._rows_of(self.selected)
        rows = self._rows_of(key)
        target = rows is not None and sel is not None and not np.intersect1d(rows, sel).size
        launch = self.launch_offered and key in self.launch_targets()
        if target or launch:
            QTimer.singleShot(0, lambda: self._target_menu(key, target, launch))   # (out of the interactor's event)

    def launch_targets(self) -> List[str]:
        """DW-4 L1: the truth objects an ownship launch may aim at (ui/common/launch_dialog.launch_targets)."""
        from ui.common.launch_dialog import launch_targets
        return launch_targets(self.sc)

    def live_track_ids(self) -> List[int]:
        """(RV-5) The live radar tracks' numbers (the launch dialog's radar group)."""
        return sorted(int(k[len(TRACK_SEL):]) for k in getattr(self, "_track_rows", {}))

    # ------------------------------------------------------------------ box selection (user, 15 December 2026)
    def _on_box_move(self, obj, _event) -> None:
        """B1: a left drag longer than BOX_SELECT_PX draws the box from the press's place."""
        if self._box0 is None or self.truth is None:
            return
        x, y = obj.GetEventPosition()
        if not self._boxing and math.hypot(x - self._box0[0], y - self._box0[1]) <= BOX_SELECT_PX:
            return
        if self.node.dragging():
            self._box0 = None                          # (a manoeuvre handle's drag keeps the left button)
            return
        self._boxing = True
        self._show_box(self._box0, (x, y))
        self._hub.request()                            # (one render per repaint, not one per mouse move)

    def _on_box_release(self, obj, _event) -> None:
        """B2, B5: the tracks inside the box selected (one: as a click; none: the selection cleared). A box holding
        no track but a single body (OWNSHIP, an object of the truth shown, a multitrack) selects it as a click (user,
        15 December 2026: "la sélection par box doit marcher sur un seul objet")."""
        box0, boxing = self._box0, self._boxing
        self._box0, self._boxing = None, False
        if not boxing or box0 is None:
            return
        self._show_box(None, None)
        keys = self.tracks_in_box(box0, obj.GetEventPosition())
        bodies = [] if keys else self.bodies_in_box(box0, obj.GetEventPosition())
        if len(bodies) > 1:                            # (OWNSHIP inside with an object: the object)
            bodies = [k for k in bodies if k != OWNSHIP]
        if len(bodies) == 1:
            self._select(bodies[0])
            self.picked.emit(bodies[0])                # (the editor's tree follows, as a click)
        elif not keys:
            self._select(None)
        elif len(keys) == 1:
            self._select(keys[0])
        else:
            self._select(TRACKS_SEL + "|".join(k[len(TRACK_SEL):] for k in keys))
        self._hub.now()

    def bodies_in_box(self, a, b) -> List[str]:
        """The keys of the bodies (not the tracks) drawn inside the display box a-b."""
        x0, x1 = sorted((float(a[0]), float(b[0])))
        y0, y1 = sorted((float(a[1]), float(b[1])))
        ren = self.plotter.renderer
        tracks = set(getattr(self, "_track_pts", {}))
        out = []
        for k, w in self._pick_points().items():
            if k in tracks:
                continue
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, dz = ren.GetDisplayPoint()
            if x0 <= dx <= x1 and y0 <= dy <= y1 and 0.0 <= dz <= 1.0:
                out.append(k)
        return out

    def tracks_in_box(self, a, b) -> List[str]:
        """The track keys drawn inside the display box a-b (B2): a track whose symbol or dot centre is inside, every
        member of a multitrack whose symbol is inside; by track number."""
        x0, x1 = sorted((float(a[0]), float(b[0])))
        y0, y1 = sorted((float(a[1]), float(b[1])))
        ren = self.plotter.renderer

        def inside(w) -> bool:
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, dz = ren.GetDisplayPoint()
            return x0 <= dx <= x1 and y0 <= dy <= y1 and 0.0 <= dz <= 1.0
        clusters = getattr(self, "_trk_clusters", [])
        grouped = {k for _q, ks in clusters for k in ks}
        keys = {k for k, w in getattr(self, "_track_pts", {}).items() if k not in grouped and inside(w)}
        for q, ks in clusters:
            if inside(q):
                keys.update(ks)
        return sorted(keys, key=lambda k: int(k[len(TRACK_SEL):]) if k[len(TRACK_SEL):].isdigit() else -1)

    def _show_box(self, a, b) -> None:
        """The box on screen (B3): a dashed outline and a faint fill, in display pixels; a None: hidden."""
        import vtk
        if self._box_actors is not None and not self.plotter.renderer.HasViewProp(self._box_actors[0][1]):
            self._box_actors = None                    # (removed with the scene by a view switch: made again)
        if self._box_actors is None:
            acts = []
            for fill in (True, False):
                poly = vtk.vtkPolyData()
                mapper = vtk.vtkPolyDataMapper2D()
                mapper.SetInputData(poly)
                actor = vtk.vtkActor2D()
                actor.SetMapper(mapper)
                prop = actor.GetProperty()
                prop.SetColor(*[c / 255.0 for c in _rgb(BOX_SELECT_COLOR)])
                prop.SetOpacity(BOX_SELECT_FILL if fill else 1.0)
                prop.SetLineWidth(1.0)
                actor.VisibilityOff()
                self.plotter.renderer.AddViewProp(actor)
                acts.append((poly, actor))
            self._box_actors = acts
        if a is None:
            for _p, actor in self._box_actors:
                actor.VisibilityOff()
            return
        (x0, y0), (x1, y1) = a, b
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        (fpoly, factor), (lpoly, lactor) = self._box_actors
        pts = vtk.vtkPoints()
        for x, y in ring[:4]:
            pts.InsertNextPoint(x, y, 0.0)
        cells = vtk.vtkCellArray()
        cells.InsertNextCell(4)
        for k in range(4):
            cells.InsertCellPoint(k)
        fpoly.SetPoints(pts)
        fpoly.SetPolys(cells)
        fpoly.Modified()
        dpts, dcells, on, off = vtk.vtkPoints(), vtk.vtkCellArray(), 4.0, 3.0    # (dashes of 4 px, 3 px apart)
        for (ax, ay), (bx, by) in zip(ring[:-1], ring[1:]):
            seg = math.hypot(bx - ax, by - ay)
            s = 0.0
            while seg > 0 and s < seg:
                e = min(s + on, seg)
                i0 = dpts.InsertNextPoint(ax + (bx - ax) * s / seg, ay + (by - ay) * s / seg, 0.0)
                i1 = dpts.InsertNextPoint(ax + (bx - ax) * e / seg, ay + (by - ay) * e / seg, 0.0)
                dcells.InsertNextCell(2)
                dcells.InsertCellPoint(i0)
                dcells.InsertCellPoint(i1)
                s = e + off
        lpoly.SetPoints(dpts)
        lpoly.SetLines(dcells)
        lpoly.Modified()
        factor.VisibilityOn()
        lactor.VisibilityOn()

    def classify_track(self, tid: int, identity: str) -> None:
        """MANUAL-ID: the classification sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "classify"):
            self.radar.classify(int(tid), identity or None)

    def active_tracking_track(self, tid: int, value: str) -> None:
        """(User, 15 December 2026) Force / Prohibit Active Tracking sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "active_tracking"):
            self.radar.active_tracking(int(tid), value or None)

    def characterise_track(self, tid: int, cls: str) -> None:
        """MANUAL-CHAR: the characterisation sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "characterise"):
            self.radar.characterise(int(tid), cls or None)

    def define_target(self, key: Optional[str]) -> None:
        """The target (one at a time: it replaces the former one): a unit, or a multitrack, whose members are the ones
        of its planned path."""
        self.target_key = key
        self._draw_frame()

    def _track(self, rows: np.ndarray) -> Tuple[np.ndarray, np.ndarray, object]:
        """The planned path of rows on the truth's records, (n_t, 3) km and km/s, their mean for several (as the
        multitrack's path is drawn), the manoeuvre node's real-time preview from its start on when the node's body is
        one of them; and that preview (None: none)."""
        tr = self.truth
        r, v = tr.r_km[:, rows].copy(), tr.v_kms[:, rows].copy()
        pre = None
        row = self.node.row() if self.node.replaces_path else None   # (RTT-5a2: a live draft changes no value)
        at = np.flatnonzero(rows == row) if row is not None else ()
        if len(at):
            pre = self.node._preview()
            if pre is not None:
                late = tr.t_s >= pre["t0"]
                for c in range(3):
                    r[late, at[0], c] = np.interp(tr.t_s[late], pre["ts"], pre["r"][:, c])
                    v[late, at[0], c] = np.interp(tr.t_s[late], pre["ts"], pre["v"][:, c])
        whole = [np.arange(len(rows))]
        return _group_mean(r, whole)[:, 0], _group_mean(v, whole)[:, 0], pre
