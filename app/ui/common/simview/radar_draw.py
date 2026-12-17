"""The radar layer's drawing: detections, tracks and their symbols / clusters / trails, the uplink, the beams, cones and confirmation looks, the domain of interest.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
import numpy as np
import pyvista as pv
from ui.common import view3d as v3
from truth import fast, geometry as sgeo
from radar.loop.player import BEAM_KEEP_S
from ui.common.track_names import track_name
from ui.common.simview.constants import (
    BEAM_COLOR, BEAM_OPACITY, BEAM_OUTLINE_OPACITY, CONFIRMED_SIZE_PX, CONF_LOOK_COLOR, DATA_FONT, DI_COLOR,
    DI_OPACITY, DYN, IDENTITY_COLORS, LINK_SEL, MULTITRACK_OFF_KM, MULTITRACK_PX, PLOT_SIZE_PX,
    TACTICAL_CLASS_MIN_PROB, TRACK_SEL, TRACK_SIZE_PX, TRAIL_ALPHA, TRAIL_SMOOTH_S, TRAIL_STEP_S,
)
from ui.common.simview.util import _ident_rgb, _polylines, _rgb, _rows_at
from ui.common.simview.texts import _class_tag, _manual_tag


class RadarDrawMixin:
    """SimView's radar draw methods (see the module's docstring)."""

    def _ship_points(self, pts: np.ndarray, t: float) -> np.ndarray:
        """Points in the ship frame (km from the centre of gravity) -> the view's coordinates at t: the ship and
        orbital views turn them (_ship_to_view); the global view places them in ICRF around OWNSHIP."""
        if self._global():
            r, _v = _rows_at(self.truth, float(t), [0])
            m = self.truth.attitude("ship", float(min(t, self.t_known())))
            return r[0] + np.asarray(pts, float) @ m.T
        return np.asarray(pts, float) @ self._ship_to_view(t).T

    def _ship_points_of(self, pts: np.ndarray, ts: np.ndarray, t_now: float) -> np.ndarray:
        """PLOT-FRAME (user, 14 December 2026): points in the ship frame of their own instants ts (km from the centre
        of gravity) -> the view's coordinates at t_now: global view, placed in ICRF with the ship's position and
        attitude of their instant; ship and orbital views, turned from the ship's axes of their instant to t_now's
        (as _draw_track_trails). The instants clamped to [0, duration]."""
        pts = np.asarray(pts, float)
        out = np.empty_like(pts)
        if not len(pts):
            return out
        tc = np.clip(np.asarray(ts, float), 0.0, self.t_known())
        uniq = np.unique(tc)
        if self._global():                            # (OWNSHIP's states at every instant in one read)
            r0 = sgeo.states_at_many(self.truth, uniq, rows=[0])[0][:, 0]
            for n, t_k in enumerate(uniq):
                sel = tc == t_k
                m = self.truth.attitude("ship", float(min(t_k, self.t_known())))
                out[sel] = r0[n] + pts[sel] @ m.T
            return out
        m_now = self.truth.attitude("ship", float(min(t_now, self.t_known())))
        s_v = self._ship_to_view(t_now).T
        for t_k in uniq:
            sel = tc == t_k
            rot = self.truth.attitude("ship", float(t_k)).T @ m_now
            out[sel] = (pts[sel] @ rot) @ s_v
        return out

    def _draw_detections(self) -> None:
        """M6, M11, M12: one dot per detection (PLOT_SIZE_PX, S a square, Ku a round dot) at its measured direction
        and range, in the colour of the classification of its track (pending until then), its opacity falling
        linearly over tool.loop.detection_persist_s; the confirmed ones full and bigger; the false alarms by their
        key."""
        name = f"{DYN}radar_plots"
        plots = self.radar.plots_at(self.t) if self._radar_shows_plots() else []
        show_s, show_ku = self.bt_s_plots.isChecked(), self.bt_ku_plots.isChecked()   # (user, 13 December 2026)
        plots = [(p, a) for p, a in plots if (show_ku if p.band == "Ku" else show_s)]
        confirmed = [bool(self.radar.confirmed(p)) for p, _a in plots]   # (once per plot: twice before)
        if plots and not self.bt_show_fa.isChecked():      # (the confirmed plots only: user, 12-13 December 2026)
            plots = [pa for pa, c in zip(plots, confirmed) if c]
            confirmed = [True] * len(plots)
        # the colour of the classification of the plot's track (CMS or operator; pending until then: user)
        trs = self.radar.tracks() if hasattr(self.radar, "tracks") else []
        by_tid = {int(t["track"]): str(t.get("identity") or "pending") for t in trs}
        by_job = {int(t.get("job", -1)): str(t.get("identity") or "pending") for t in trs if t.get("job", -1) >= 0}
        idents = [by_tid.get(int(getattr(p, "track", -1)), "pending") if getattr(p, "track", -1) >= 0
                  else by_job.get(int(p.job), "pending") for p, _a in plots]
        # the plot's shape tells its band (user, 13 December 2026): S a square, Ku a round dot (one actor each)
        shapes = (("", False), ("_ku", True))
        if not plots:
            for sfx, _r in shapes:
                self._poly(name + sfx, np.zeros((0, 3)))
                self._poly(f"{DYN}radar_plots_confirmed{sfx}", np.zeros((0, 3)))
                self._poly(f"{DYN}radar_plots_proj{sfx}", np.zeros((0, 3)))
            return
        ku = np.array([p.band == "Ku" for p, _a in plots], bool)
        # gap E (user, 10 December 2026): the confirmed plots full and bigger, the rejected ones gone (plots_at), the
        # pending ones as before
        conf = np.array(confirmed, bool)
        pos = np.array([p.pos_ship_km for p, _a in plots], float)
        # PLOT-FRAME (user, 14 December 2026): each plot from the ship's frame of its own instant (the plots turned
        # with OWNSHIP during their persistence before), as the track trails
        pts = self._ship_points_of(sgeo.ARRAY_KM + pos, np.array([p.t_s for p, _a in plots], float), self.t)
        alpha = np.array([a for _p, a in plots])
        # the range projection as for the objects (user, 11 December 2026): partial, the plots and their copies in the
        # plane of the rings linked by the arcs; full, the copies only
        proj_on = self.cb_proj.isChecked() and not self._global()
        if proj_on:
            flat = self._to_plane(pts)
            if self.tg_proj_full.isChecked():
                pts = flat
            else:
                rgb = np.array([_ident_rgb(i_) for i_ in idents], np.uint8)   # (0-255, as the objects' colours)
                self._proj_arcs(f"{DYN}radar_plots_arcs", pts, rgb)
                rgba = np.empty((len(pts), 4), np.uint8)
                rgba[:, :3] = rgb
                rgba[:, 3] = np.clip(np.where(conf, 1.0, alpha) * 0.8 * 255.0, 0, 255).astype(np.uint8)
                for sfx, round_ in shapes:
                    sel = ku if round_ else ~ku
                    self._poly(f"{DYN}radar_plots_proj{sfx}", flat[sel] if sel.any() else np.zeros((0, 3)),
                               rgb=rgba[sel], style="points", point_size=PLOT_SIZE_PX,
                               render_points_as_spheres=round_, lighting=False)
        rgb_all = np.array([_ident_rgb(i_) for i_ in idents], np.uint8)
        for nm0, sel0, size, a in ((name, ~conf, PLOT_SIZE_PX, alpha),
                                   (f"{DYN}radar_plots_confirmed", conf, CONFIRMED_SIZE_PX, np.ones(len(plots)))):
            for sfx, round_ in shapes:
                nm, sel = nm0 + sfx, sel0 & (ku if round_ else ~ku)
                if not sel.any():
                    self._poly(nm, np.zeros((0, 3)))
                    continue
                rgba = np.empty((int(sel.sum()), 4), np.uint8)
                rgba[:, :3] = rgb_all[sel]
                rgba[:, 3] = np.clip(a[sel] * 255.0, 0, 255).astype(np.uint8)
                self._poly(nm, pts[sel], rgb=rgba, style="points", point_size=size, render_points_as_spheres=round_,
                           lighting=False)
        # the data blocks, S and Ku each on its switch, in the colour of the classification (one label set each)
        by_set: Dict[Tuple[str, str], List[int]] = {}  # (one pass over the plots: per identity and band before)
        for k, (p, _a) in enumerate(plots):
            by_set.setdefault((idents[k], p.band), []).append(k)
        for ident in sorted(set(idents)):
            for band, on in (("S", self.bt_plot_data.isChecked()), ("Ku", self.bt_ku_data.isChecked())):
                ks = by_set.get((ident, band), []) if on else []
                if ks:
                    self._labels(f"{DYN}radar_plot_data_{band}_{ident}", pts[ks],
                                 [self._plot_data(plots[k][0]) for k in ks], IDENTITY_COLORS.get(ident, "#FFFF00"),
                                 size=DATA_FONT, box=True)

    def _draw_tracks(self) -> None:
        """Gap F (user, 12 December 2026): each live track at its estimated position, a dot in the colour of its
        classification (CMS or operator, IDENTITY_COLORS; pending until then), its velocity vector as its free fall under the local
        gravity over the "Track velocity vector" duration (when on), its label (id,
        level, mode). The radar's estimate only (never Truth)."""
        name = f"{DYN}radar_tracks"
        trs = self.radar.tracks() if (self._radar_shows_tracks() and hasattr(self.radar, "tracks")) else []
        self._track_pts, self._track_rows, self._trk_clusters = {}, {}, []
        if not trs:
            self._poly(name, np.zeros((0, 3)))
            self._poly(f"{DYN}radar_track_vel", np.zeros((0, 3)))
            self._poly(f"{DYN}radar_track_trails", np.zeros((0, 3)))
            if not self._radar_shows_tracks():
                self._trk_hist = {}
            return
        pos = np.array([t["r_km"] for t in trs], float)
        vel = np.array([t["v_kmps"] for t in trs], float)
        # user, 13 December 2026: each track carried to the instant shown (the engine's step may end before or after
        # it): its position moved along its velocity, both turned from the ship's axes of its instant to the shown's
        t_now = float(min(self.t, self.t_known()))
        m_now = self.truth.attitude("ship", t_now)
        rots: Dict[float, np.ndarray] = {}            # (one attitude per instant of the estimates, not per track)
        for k, t in enumerate(trs):
            ts_ = float(t.get("t_s", t_now))
            if abs(ts_ - t_now) > 1e-6:
                tc = float(min(max(ts_, 0.0), self.t_known()))
                rot = rots.get(tc)
                if rot is None:
                    rot = rots[tc] = self.truth.attitude("ship", tc).T @ m_now
                pos[k] = (pos[k] + (t_now - ts_) * vel[k]) @ rot
                vel[k] = vel[k] @ rot
        self._track_lag_s = max((abs(float(t.get("t_s", t_now)) - t_now) for t in trs), default=0.0)
        q = sgeo.ARRAY_KM + pos                          # from the centre of gravity, ship axes at t
        lead = float(self.sp_track_vel.value())          # (user, 13 December 2026: the operator's duration)
        p0 = self._ship_points(q, self.t)
        self._draw_track_trails(trs, t_now, m_now, {int(t["track"]): p0[k] for k, t in enumerate(trs)})
        # the velocity vector: where the track goes, its free fall from its estimate under the local gravity over the
        # "Track velocity vector" duration (user, 13 December 2026: an unpowered craft follows a curve, not a line),
        # drawn as a bare curve segment, no arrowhead (user, 13 December 2026; global view: ICRF paths; ship and
        # orbital views: relative to the ship's own free fall, in the view's frame at each instant)
        curves = None
        if self.bt_track_vel.isChecked():
            r_s, v_s = _rows_at(self.truth, t_now, [0])  # (OWNSHIP alone: _ship_coast reads its row only)
            r_abs = r_s[0] + q @ m_now.T                 # ICRF from the central body (ship axes -> ICRF)
            v_abs = v_s[0] + vel @ m_now.T               # (the track's velocity is relative to the ship's, inertial)
            if self._global():
                curves = self._coast(r_abs, v_abs, lead, "_coast_tracks")
            else:
                curves = self._ship_coast(r_s, v_s, r_abs, v_abs, lead, "_coast_tracks")
        # the range projection as for the plots and the objects (user, 13 December 2026): full, the track, its
        # vector and its label in the plane of the rings; partial, its copy there linked by its arc
        if self.cb_proj.isChecked() and not self._global():
            if self.tg_proj_full.isChecked():
                p0 = self._to_plane(p0)
                if curves is not None:
                    curves = self._to_plane(curves)
            else:
                rgb_ = np.array([_ident_rgb(str(t.get("identity") or "pending")) for t in trs], np.uint8)
                self._proj_arcs(f"{DYN}radar_track_arcs", p0, rgb_)
                self._poly(f"{DYN}radar_track_proj", self._to_plane(p0), rgb=rgb_, style="points",
                           point_size=TRACK_SIZE_PX, render_points_as_spheres=False, lighting=False)
        # the colour of its classification, CMS or operator (pending until then: user, 13 December 2026)
        rgb = np.array([_ident_rgb(str(t.get("identity") or "pending")) for t in trs], np.uint8)
        # selectable in every view (user, 13 December 2026): where drawn, with what the radar knows of it
        self._track_pts = {f"{TRACK_SEL}{t['track']}": p0[k] for k, t in enumerate(trs)}
        self._track_rows = {f"{TRACK_SEL}{t['track']}": dict(t, _r=pos[k], _v=vel[k]) for k, t in enumerate(trs)}
        dots = np.ones(len(trs), bool)
        if self._tactical():                          # the tactical display: symbols, a dot only without a file
            dots = self._track_symbols(trs, p0)
        if dots.any():
            self._poly(name, p0[dots], rgb=rgb[dots], style="points", point_size=TRACK_SIZE_PX,
                       render_points_as_spheres=False, lighting=False)
        else:
            self._poly(name, np.zeros((0, 3)))
        pl = _polylines(curves, np.isfinite(curves[..., 0])) if curves is not None else None
        if pl is not None:
            pts, lines, c, keep = pl
            col = np.repeat(np.asarray(rgb[keep], float), c, axis=0).astype(np.uint8)
            self._poly(f"{DYN}radar_track_vel", pts, lines=lines, rgb=col, lighting=False)
        else:
            self._poly(f"{DYN}radar_track_vel", np.zeros((0, 3)))
        for ident in sorted({str(t.get("identity") or "pending") for t in trs}):
            ks = [k for k, t in enumerate(trs) if str(t.get("identity") or "pending") == ident]
            self._labels(f"{DYN}radar_track_labels_{ident}", p0[ks],
                         [f"{track_name(trs[k]['track'])}" + (" ORT" if trs[k].get("ort") else "")   # (ORT: own RV track)
                          + f" L{trs[k]['level']} {trs[k]['mode'].upper()}" + _class_tag(trs[k])
                          + _manual_tag(trs[k]) + (" MAN" if trs[k].get("manoeuvre") else "")
                          + (f" LNK {int(trs[k]['link']):02d}" if trs[k].get("link") is not None else "")   # (UL-CORR)
                          + (" NOT OBS" if trs[k].get("observable") is False else "") for k in ks], IDENTITY_COLORS.get(ident, "#FFFF00"), size=DATA_FONT)

    def _uplink_places(self, msgs: dict, t_now: float) -> Tuple[List[int], np.ndarray]:
        """(Uplink V4) The friendly objects' places in the view at t_now: each received state (ICRF from the central
        body's centre) advanced to t_now along its velocity, taken to the ship's axes, then placed as the tracks
        are (_ship_points). (link numbers, (n, 3)); nothing from the truth."""
        nums = sorted(n for n, m in msgs.items() if m.get("kind") == "state" and m.get("frame") == "inertial")
        if not nums:
            return [], np.zeros((0, 3))
        r = np.array([np.asarray(msgs[n]["r_km"], float) + (t_now - float(msgs[n]["t_s"])) * np.asarray(
            msgs[n]["v_kms"], float) for n in nums])
        r_s, _v = _rows_at(self.truth, t_now, [0])
        m_now = self.truth.attitude("ship", t_now)
        return nums, self._ship_points((r - r_s[0]) @ m_now, self.t)

    def _draw_uplink(self) -> None:
        """TAC DISP (user, 16 December 2026, V1-V9): the friendly objects' own positions received through the data
        link, each as the friendly frame (no class on the link) at TAC DISP SIZE with its link number "LNK 01"; no
        grouping, no selection, no trail; drawn beside the radar's tracks, whether or not the radar holds the same
        body. Only the messages received are read, never the truth."""
        msgs = self.radar.uplink() if (self._tactical() and hasattr(self.radar, "uplink")) else {}
        nums, p = self._uplink_places(msgs, float(min(self.t, self.t_known()))) if msgs else ([], np.zeros((0, 3)))
        held = {int(o["link"]) for o in getattr(self, "_track_rows", {}).values() if o.get("link") is not None}
        if held and len(nums):                         # (UL-CORR C6: a link object a track is associated with is drawn
            keep = [k for k, n in enumerate(nums) if n not in held]      # by the track alone: "T0007 LNK 02")
            nums, p = [nums[k] for k in keep], p[keep]
        self._link_pts = {f"{LINK_SEL}{n}": p[k] for k, n in enumerate(nums)}      # (UL-INFO: pickable, selectable)
        path = v3.tactical_symbol_path("friendly", None)
        if len(nums) and path:
            self._symbols(p, [path] * len(nums), tag="link_")
        elif len(nums):
            self._poly(f"{DYN}uplink_dots", p, rgb=np.tile(_rgb(IDENTITY_COLORS["friendly"]), (len(nums), 1)).astype(np.uint8),
                       style="points", point_size=TRACK_SIZE_PX, render_points_as_spheres=False, lighting=False)
        self._labels(f"{DYN}uplink_labels", p, [f"LNK {n:02d}" for n in nums], IDENTITY_COLORS["friendly"],
                     size=DATA_FONT)

    def _track_symbols(self, trs: list, p0: np.ndarray) -> np.ndarray:
        """Tactical display (user, 14 December 2026): each track's tactical symbol at p0 (v3.tactical_symbol_path: the
        frame and colour of its adopted identity, "pending" by default; the CMS's most probable class from
        TACTICAL_CLASS_MIN_PROB on, the frame alone below it), at the truth symbols' size (TAC DISP SIZE); tracks of
        one identity and shown class close on screen as one multitrack ("grouping" switch), their number under it.
        The tracks' own fields only, never the truth. Returns which tracks have no symbol file (drawn as dots)."""
        idents = [str(t.get("identity") or "pending") for t in trs]
        classes = [v3.track_class(t, TACTICAL_CLASS_MIN_PROB) for t in trs]
        clusters = self._track_clusters(p0, idents, classes) if self.cb_grouping.isChecked() else []
        lone = np.ones(len(trs), bool)
        for c in clusters:
            lone[c["k"]] = False
        ks = np.flatnonzero(lone)
        members = [np.array([k]) for k in ks] + [np.asarray(c["k"]) for c in clusters]
        paths = ([v3.tactical_symbol_path(idents[k], classes[k]) for k in ks] +
                 [v3.tactical_symbol_path(c["ident"], c["cls"], multi=True) for c in clusters])
        q = np.r_[p0[ks], np.array([c["q"] for c in clusters]).reshape(-1, 3)]
        have = [n for n, p in enumerate(paths) if p]
        if have:                                      # (their own actors: tagged apart from the truth symbols of the
            self._symbols(q[have], [paths[n] for n in have], tag="trk_")   # same file, which they replaced)
        if clusters:
            self._mt_counts(clusters, tag="trk_")
        self._trk_clusters = [(np.asarray(c["q"], float), [f"{TRACK_SEL}{trs[k]['track']}" for k in c["k"]])
                              for c in clusters]               # (box selection: a multitrack brings its members)
        dots = np.zeros(len(trs), bool)
        for n, p in enumerate(paths):
            if p is None:
                dots[members[n]] = True
        return dots

    def _track_clusters(self, pts: np.ndarray, idents: List[str], classes: List[Optional[str]]) -> List[dict]:
        """The multitracks of the tactical display: the truth objects' screen grouping (fast.multitrack_labels, as
        _multitracks: within MULTITRACK_PX x the UI size of one another, except a track the view shows less than
        MULTITRACK_OFF_KM high at its own depth) by identity and shown class; no data-box link (the track labels are
        not data boxes): k (indices), q (their mean place), ident, cls."""
        if len(pts) < 2:
            return []
        pts = np.asarray(pts, float)
        xy, ok = self._display_xy(pts)
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (pts - np.asarray(cam.GetPosition())) @ fwd
        near = 2.0 * depth * math.tan(math.radians(0.5 * cam.GetViewAngle())) < MULTITRACK_OFF_KM
        names: Dict[Tuple[str, str], int] = {}
        code = np.array([names.setdefault((i, c or ""), len(names)) for i, c in zip(idents, classes)], np.int64)
        code = np.where(ok, code, -1).astype(np.int64)
        labels = fast.multitrack_labels(np.nan_to_num(xy), code, float(MULTITRACK_PX * self.ui_scale), 0.0, 0.0, near)
        keep = np.flatnonzero(labels >= 0)
        keep = keep[np.argsort(labels[keep], kind="stable")]
        groups = np.split(keep, np.flatnonzero(np.diff(labels[keep])) + 1) if len(keep) else []
        return [dict(k=mem, q=pts[mem].mean(axis=0), ident=idents[mem[0]], cls=classes[mem[0]]) for mem in groups]

    def _draw_track_trails(self, trs: list, t_now: float, m_now: np.ndarray, cur_pts: Optional[dict] = None) -> None:
        """TRK TRLS (user, 13 December 2026): each track's past estimates over the DUR beside, fading as the truth
        trails did; global view: ICRF around OWNSHIP at each instant; ship and orbital views: turned to the shown
        instant's axes. Smoothed and cheap (user, 15 December 2026, T1-T4): each estimate placed once on arrival (its
        ICRF offset from OWNSHIP and its ICRF place, from the ship's state and attitude of its instant); the trail
        drawn through one point every TRAIL_STEP_S, each the centred mean of the estimates over TRAIL_SMOOTH_S (a
        point whose window is complete kept), ended at the track's current place; per frame one turn for all. The
        points kept per track in sorted arrays (gk their grid instants rounded, gg / gc their ICRF / ship-axes
        means): a frame looks them up at once and computes only the points not kept yet (a Python loop over every
        grid point of every track before: 12 000 turns a frame at 200 tracks)."""
        name = f"{DYN}radar_track_trails"
        cur_pts = cur_pts or {}                          # (track number -> its drawn place in the view)
        hist = getattr(self, "_trk_hist", None)
        if hist is None or any(h["t"] and h["t"][-1] > t_now + 1e-6 for h in hist.values()):
            hist = self._trk_hist = {}                   # (a new run, or time went back: start again)
        dur = float(self.sp_dur.value())
        half = 0.5 * TRAIL_SMOOTH_S
        live = {}
        t_kn = self.t_known()
        for t in trs:
            k = int(t["track"])
            live[k] = t
            ts_ = float(t.get("t_s", t_now))
            h = hist.setdefault(k, {"t": [], "c": [], "g": [], "gk": np.zeros(0), "gg": np.zeros((0, 3)),
                                    "gc": np.zeros((0, 3))})
            if not h["t"] or ts_ > h["t"][-1] + 1e-6:
                tc = float(min(max(ts_, 0.0), t_kn))
                c = (sgeo.ARRAY_KM + np.asarray(t["r_km"], float)) @ self.truth.attitude("ship", tc).T
                r_s, _v = _rows_at(self.truth, tc, [0])   # (OWNSHIP alone)
                h["t"].append(ts_)
                h["c"].append(c)
                h["g"].append(r_s[0] + c)
        for k in list(hist):
            h = hist[k]
            if k not in live:
                del hist[k]
                continue
            n = int(np.searchsorted(np.asarray(h["t"]), t_now - dur - half))
            if n:
                for key in ("t", "c", "g"):
                    del h[key][:n]
            old = h["gk"] < t_now - dur
            if old.any():
                h["gk"], h["gg"], h["gc"] = h["gk"][~old], h["gg"][~old], h["gc"][~old]
            if not h["t"]:
                del hist[k]
        if not self.cb_trails.isChecked() or not hist:
            self._poly(name, np.zeros((0, 3)))
            return
        glob = self._global()
        if glob:
            turn = None
        else:
            turn = m_now @ self._ship_to_view(t_now).T   # (an ICRF offset -> the view at t_now)
        pts, lines, cols = [], [], []
        n0 = 0
        g0 = math.ceil((t_now - dur) / TRAIL_STEP_S) * TRAIL_STEP_S
        for k, h in hist.items():
            ts = np.asarray(h["t"])
            tgs = np.arange(g0, ts[-1] + 1e-9, TRAIL_STEP_S)
            keys = np.round(tgs, 6)
            gk = h["gk"]
            pos = np.searchsorted(gk, keys)
            hit = np.zeros(len(tgs), bool)
            if len(gk):
                hit = gk[np.minimum(pos, len(gk) - 1)] == keys
            got = np.zeros(len(tgs), bool)
            q = np.empty((len(tgs), 3))
            q[hit] = (h["gg"] if glob else h["gc"])[pos[hit]]
            got |= hit
            miss = np.flatnonzero(~hit)
            if len(miss):
                a_ = np.searchsorted(ts, tgs[miss] - half)
                b_ = np.searchsorted(ts, tgs[miss] + half, side="right")
                ok = b_ > a_                             # (no estimate around a point: a gap)
                if ok.any():
                    vg, vc = np.asarray(h["g"], float), np.asarray(h["c"], float)
                    mg = np.array([vg[a:b].mean(axis=0) for a, b in zip(a_[ok], b_[ok])])
                    mc = np.array([vc[a:b].mean(axis=0) for a, b in zip(a_[ok], b_[ok])])
                    idx = miss[ok]
                    q[idx] = mg if glob else mc
                    got[idx] = True
                    done = tgs[idx] + half <= ts[-1]     # (its window complete: kept)
                    if done.any():
                        nk = np.r_[gk, keys[idx][done]]
                        order = np.argsort(nk, kind="stable")
                        h["gk"] = nk[order]
                        h["gg"] = np.r_[h["gg"], mg[done]][order]
                        h["gc"] = np.r_[h["gc"], mc[done]][order]
            q = q[got]
            tq = tgs[got]
            if not glob:
                q = q @ turn
            cur = cur_pts.get(k)                         # (ended where the track's symbol is drawn)
            if cur is not None:
                q = np.r_[q, np.asarray(cur, float)[None, :]]
                tq = np.r_[tq, t_now]
            if len(q) < 2:
                continue
            if self.cb_proj.isChecked() and self.tg_proj_full.isChecked() and not glob:
                q = self._to_plane(q)
            a = TRAIL_ALPHA * np.clip((np.asarray(tq) - (t_now - dur)) / max(dur, 1e-12), 0.0, 1.0)
            pts.append(q)
            lines.append(np.r_[len(q), np.arange(n0, n0 + len(q))])
            colour = _ident_rgb(str(live[k].get("identity") or "pending"))
            cols.append(np.c_[np.repeat(np.asarray(colour, float)[None, :], len(q), 0), 255.0 * a])
            n0 += len(q)
        if not pts:
            self._poly(name, np.zeros((0, 3)))
            return
        self._poly(name, np.concatenate(pts), lines=np.concatenate(lines),
                   rgb=np.concatenate(cols).astype(np.uint8), lighting=False, line_width=2)

    def _plot_data(self, p) -> str:
        """The data block of a plot: what the radar knows (no truth: never whether it is a false alarm)."""
        d = np.asarray(p.dir_ship, float)
        az = math.degrees(math.atan2(d[1], d[0])) % 360.0
        el = math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))
        snr = "" if not math.isfinite(p.snr_db) else f"  SNR {p.snr_db:.1f} dB"
        return (f"t {p.t_s:.2f} s  F{p.face} {p.band}\n"
                f"R {p.range_km:.1f} km  Rr {p.range_rate_mps:+.0f} m/s\n"
                f"az {az:.2f}  el {el:+.2f} deg{snr}\n"
                f"{self.radar.plot_status(p)}")

    def _draw_beams(self) -> None:
        """M20: the search beams the arrays transmit, each a truncated cone from its real aperture (the face, or the
        sub-aperture of a partition dwell) at its real -3 dB TX beamwidth to its volume's range (radar/loop/beams.py),
        shown for its real dwell: the looks met since the frame before (a look shorter than a frame drawn in one
        frame); paused, the looks transmitting at the instant. BEAM_COLOR, constant opacity; the confirmation looks
        drawn the same way in their own colour (_draw_conf_looks)."""
        name, edge = f"{DYN}radar_beams", f"{DYN}radar_beam_ends"
        t = float(self.t)
        t_a = self._beam_t_prev
        self._beam_t_prev = t
        got = None
        if self._radar_shows_tracks() and self.bt_beams.isChecked():   # (TAC DISP too: its own key, user 14 Dec)
            if t_a is None or t_a > t or t - t_a > BEAM_KEEP_S:   # (a jump, a restart: the instant alone)
                t_a = t
            if t > t_a:
                self._beam_span = t - t_a
            elif getattr(self, "_beam_span", 0.0) > 0.0:     # paused (user, 11 December 2026: no beam was seen, a
                t_a = t - self._beam_span                     # dwell of ms rarely holds the instant): the looks of
            got = self.radar.beams_between(t_a, t)            # the last frame played
        self._draw_cones(name, edge, got, t, BEAM_COLOR)
        self._draw_conf_looks(t_a, t)

    def _draw_cones(self, name: str, edge: str, got, t: float, color: str) -> None:
        """Beams as truncated cones (radar/loop/beams format: base, directions, range, face), in color."""
        if got is None or len(got[2]) == 0:
            self._surface(name, np.zeros((0, 3)), np.zeros(0, np.int64))
            self._poly(edge, np.zeros((0, 3)))
            return
        base, d, rng, _face = got
        n, k = base.shape[0], base.shape[1]
        near = sgeo.ARRAY_KM + 1e-3 * base                                  # (n, k, 3) km from the centre of gravity
        far = near + rng[:, None, None] * d
        pts = self._ship_points(np.concatenate([near, far], axis=1).reshape(-1, 3), t)   # per beam: k near, k far
        topo = self._cone_topo.get((n, k))           # (the faces and outlines of n beams of k sides, kept)
        if topo is None:
            i = np.arange(k)
            j = (i + 1) % k
            quad = np.c_[np.full(k, 4), i, j, k + j, k + i]                 # (k, 5) for one beam
            off = (2 * k * np.arange(n))[:, None, None]
            faces = np.concatenate([np.full((n, k, 1), 4, np.int64), quad[None, :, 1:] + off], axis=2).ravel()
            ring = np.c_[np.full(n, k + 1), (k + np.r_[i, 0])[None, :] + 2 * k * np.arange(n)[:, None]]
            if len(self._cone_topo) > 64:
                self._cone_topo.clear()
            topo = self._cone_topo[(n, k)] = (faces, ring.ravel().astype(np.int64))
        self._surface(name, pts, topo[0], color=color, opacity=BEAM_OPACITY, lighting=False)
        self._poly(edge, pts, lines=topo[1], color=color, opacity=BEAM_OUTLINE_OPACITY, lighting=False)

    def _draw_conf_looks(self, t_a, t) -> None:
        """Gap E: the confirmation looks (S touch, Ku looks and clusters) of the frame as beams like the search ones
        (the face's aperture, the look's real -3 dB width, its real duration) up to the plot each confirms (user, 11
        December 2026), in the confirmation colour."""
        got = (self.radar.conf_beams_between(t_a if t_a is not None else t, t)
               if (self._radar_shows_tracks() and self.bt_beams.isChecked()) else None)
        self._draw_cones(f"{DYN}radar_conf_looks", f"{DYN}radar_conf_ends", got, t, CONF_LOOK_COLOR)

    def _draw_di(self) -> None:
        """INT DOM (user, 15 December 2026): the domain of interest, a sphere of cms.threat.di_radius_km (the mission
        option, else the default) on the ship's centre of gravity, very light grey, unlit."""
        if not self.cb_di.isChecked() or self.truth is None:
            return
        from cms import threat as th
        if getattr(self, "_di_unit", None) is None:
            s = pv.Sphere(radius=1.0, theta_resolution=96, phi_resolution=48)
            self._di_unit = (np.asarray(s.points, float), np.asarray(s.faces, np.int64))
        if self._global():
            r, _v = _rows_at(self.truth, self.t, [0])
            c = r[0]
        else:
            c = np.zeros(3)                                # (the ship and orbital views: on the centre of gravity)
        if not np.all(np.isfinite(c)):
            return
        pts, faces = self._di_unit
        self._surface("di_sphere", pts * th.di_radius_km(self.mission) + c, faces, color=DI_COLOR,
                      opacity=DI_OPACITY, lighting=False)
