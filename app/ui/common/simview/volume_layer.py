"""The ship's model and the mission volumes: placed, built (in the background), their lines and meshes cached, the profiles polled.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import copy
import json
import math
from typing import Optional
import numpy as np
import pyvista as pv
from PyQt5.QtCore import QTimer
from radar.rf import frames, geometry as cgeo
from ui.common import view3d as v3
from truth import attitude as att, engine, geometry as sgeo
from ui.common.simview.constants import (
    BG_COLOR, DATA_FONT, KM_PER_MODEL_UNIT, MESH_CACHE_MAX, VOL, VOL_AMBIENT, VOL_DIFFUSE, VOL_GREY, VOL_REBUILD_DEG,
    VOL_SIL_COLOR, VOL_SIL_PX,
)
from ui.common.simview.util import _LRU, _dispose, _log_once, _rows_at, _set_user_matrix
from ui.common.simview.volume_mesh import (
    _build_volume_meshes, _emit_alive, _ground_moved, _ground_view, _volume_lines_source,
)


class VolumeLayerMixin:
    """SimView's volume layer methods (see the module's docstring)."""

    def _add_model(self) -> None:
        """The ship model (hull and arrays) at its true size in km, in the ship's frame."""
        p = self.plotter
        kept = self.__dict__.get("_model_kept")
        if kept and all(p.renderer.HasViewProp(a) for a in kept["actors"]):
            for a in kept["actors"]:                     # built before: shown again as built (user, 13 December 2026:
                a.SetUserMatrix(None)                    # faster view switches)
                a.SetScale(KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT)
                a.SetVisibility(True)
            self._model = kept
            return
        acts = []
        ship = cgeo.build_ship()
        for i, part in enumerate(ship["hull"]):
            acts.append(p.add_mesh(part["mesh"], color=part["color"], smooth_shading=True, name=f"model_hull_{i}",
                                   render=False))
        for d in ship["arrays"]:
            acts.append(p.add_mesh(d["mesh"], color=d["color"], name=f"model_array_{d['k']}", render=False))
        for a in acts:                                   # the model's scene units to km
            a.SetScale(KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT)
        self._model = self._model_kept = {"actors": acts}
        self._model_r_km = KM_PER_MODEL_UNIT * max(float(np.max(np.linalg.norm(part["mesh"].points, axis=1)))
                                                   for part in ship["hull"] + ship["arrays"])

    def _place_model(self, centre: np.ndarray, m: np.ndarray) -> None:
        """The model's origin (the apertures) at centre, turned by its attitude m (ship frame to scene), the scale to
        km in the same matrix (one actor per part: the GPU's float32 kept near the part, user 30 October 2026)."""
        from vtkmodules.vtkCommonMath import vtkMatrix4x4
        t = np.eye(4)
        t[:3, :3] = KM_PER_MODEL_UNIT * np.asarray(m, float)
        t[:3, 3] = centre
        mat = vtkMatrix4x4()
        mat.DeepCopy(t.ravel())
        for a in self._model["actors"]:
            a.SetScale(1.0, 1.0, 1.0)
            a.SetUserMatrix(mat)

    def _build_ship(self) -> None:
        """V4: the ship model at its true size in km (the ship's axes are the dynamic ones); no equator (a ring
        without a range)."""
        p = self.plotter
        self._add_model()
        self._show_faces()
        p.set_background(BG_COLOR)
        p.enable_lightkit()
        self._centre_pending = True
        self._ship_home()

    def _show_faces(self) -> None:
        """D: the faces' responsibility zones, the four by one switch."""
        for k in range(4):
            a = self.plotter.actors.get(f"face_{k}")
            if a is not None:
                a.SetVisibility(self.cb_zones.isChecked())

    def set_achieved(self, achieved: Optional[dict]) -> None:
        """The figures achieved per volume id (the owner's: the live estimate or the exact results), the labels'
        second line (user, 11 November 2026)."""
        if achieved != getattr(self, "_achieved", None):
            self._achieved = dict(achieved or {})
            if self._vol:
                self._place_volumes()
                self._render()

    def set_mission(self, mission: Optional[dict], hidden=()) -> None:
        """D (phase 6 merge): the mission being edited (its volumes drawn in the ship view, live) and the ids of its
        sectors hidden; None: no volumes. A mission in the one-file format (user, 11 November 2026) carries its flight
        plan, its last exact result and its profile: left out here (the view only draws the volumes; the mission is
        copied at every rebuild)."""
        if mission is not None:
            mission = {k: v for k, v in mission.items() if k not in ("results", "profile", "flight_plan")}
        self.mission = mission
        self._hidden_ids = set(hidden)
        if self.truth is None:
            self._rebuild()
        else:
            self._draw_volumes(force=True)

    def _place_volumes(self) -> None:
        """Mission volumes: their turn (frame at t against the one they were built with); their labels with them."""
        vol = self._vol
        if not vol or (vol.get("hidden") and not self.cb_volumes.isChecked()):
            return                                     # (hidden in a view without them: see _draw_volumes)
        vol.pop("hidden", None)
        pts = []
        s_v = getattr(self, "_vol_view", np.eye(3)) if self._orbital() else np.eye(3)   # (the orbital view's turn)
        origin = self._array_view
        if self._global() and self.truth is not None:
            # the global view (user, 10 November 2026: where the volumes lie in space): from the apertures at the
            # ship's place at t, turned by its attitude at t (ship -> ICRF, the global view's axes)
            r, _v = _rows_at(self.truth, self.t, [0])
            s_v = self.truth.attitude("ship", self.t)
            origin = r[0] + s_v @ sgeo.ARRAY_KM
            if not np.all(np.isfinite(origin)):
                for acts in vol["per_sector"]:
                    for a in acts:
                        a.SetVisibility(False)
                return
        for rot, acts, c in zip(vol.get("rot") or [np.eye(3)] * len(vol["per_sector"]), vol["per_sector"],
                                vol["centres"]):
            rot = s_v @ rot
            u = np.eye(4)
            u[:3, :3] = rot
            u[:3, 3] = origin
            for a in acts:
                a.SetVisibility(True)
            for a in acts:
                _set_user_matrix(a, u)
            pts.append(rot @ c + origin)
        ll = vol.get("line_labels")
        if ll is not None:
            from ui.common.scene_view import LABEL_ASKED, LABEL_NOK, LABEL_OK
            shown = (bool(pts) and self.cb_volume_labels.isChecked()     # (their own switch: user 12 Dec 2026;
                     and self.cb_volumes.isChecked())                     # OPT-PAIRS: greyed with RDR VLMS off)
            ach = getattr(self, "_achieved", {}) or {}
            ids = vol.get("ids") or [str(i) for i in range(len(vol["texts"]))]
            for i, (pt, text, sid) in enumerate(zip(pts, vol["texts"], ids)):
                a = ach.get(sid)
                lines = [(text, LABEL_ASKED)]
                if a:
                    lines.append((v3.achieved_text(a),
                                  LABEL_OK if a["ok"] else LABEL_NOK))
                pl = (getattr(self, "_played", None) or {}).get(sid)
                rl = (a or {}).get("relief") or {}
                asked = (vol.get("rr_asked") or [0.0] * len(ids))[i]
                if pl is not None:                    # (user, 12 December 2026: the revisit played, p99 <= asked)
                    lines.append((f"played RR {pl[0]:.3g} s (p99 {pl[1]:.3g} s)",
                                  LABEL_OK if asked <= 0 or pl[1] <= asked + 1e-9 else LABEL_NOK))
                elif rl.get("by") and float(rl.get("share", 0.0)) >= v3.RELIEF_TOTAL_SHARE and getattr(self, "_played", None):
                    lines.append((f"played by {', '.join(rl['by'])}", LABEL_OK))
                for t, ok_ in v3.label_extra_lines(a):
                    lines.append((t, LABEL_OK if ok_ else LABEL_NOK))
                hl = (getattr(self, "_hold_lines", None) or {}).get(sid)
                if hl:                                # (H3: not held, user 13 December 2026)
                    lines.append(hl)
                ll.put(sid, pt, lines)
            ll.keep(ids[:len(pts)])
            ll.set_all_visible(shown)

    def _vol_lines(self, polys: list, i: int, sil: bool) -> list:
        """A volume's lines (user, 12 December 2026), in the silhouette's line: its limits, the edges where its
        whole surface folds by more than VOL_EDGE_DEG (the cap's rim, the blind range, the sector's and the dead
        cone's edges; the faces' parts with the zones are not used, their walls are not limits), and, sil, its
        silhouette seen from the camera (VTK recomputes it at each camera move, on a lighter mesh). What they are
        taken from is made in the background (about 1 s: made at each rebuild of the volumes, it froze the play 5-6 s,
        user 12 December 2026): the lines show when it is ready. The actors, empty until then."""
        from vtkmodules.vtkFiltersHybrid import vtkPolyDataSilhouette
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
        if not polys:
            return []
        cache = self._lines_cache()
        waiting = self.__dict__.setdefault("_lines_wait", {})
        key = tuple(id(p_) for p_ in polys)
        hit = cache.get(key)
        if hit is None or any(a is not b for a, b in zip(hit[0], polys)):
            hit = cache[key] = (list(polys), None)
            pool = self.__dict__.get("_lines_pool")
            if pool is None:
                from concurrent.futures import ThreadPoolExecutor
                pool = self._lines_pool = ThreadPoolExecutor(max_workers=1)
            pool.submit(_volume_lines_source, list(polys)).add_done_callback(
                lambda f, k=key: _emit_alive(lambda: self._lines_ready, (k, f)))
        ready = hit[1]

        def line_actor(name, mapper):
            mapper.ScalarVisibilityOff()
            act = pv.Actor(mapper=mapper)
            prop = act.GetProperty()
            prop.SetColor(*(c / 255.0 for c in v3.rgb(VOL_SIL_COLOR)))
            prop.SetLineWidth(VOL_SIL_PX)
            prop.LightingOff()
            self.plotter.add_actor(act, name=name, reset_camera=False, render=False)
            return act

        lim_map = vtkPolyDataMapper()
        lim_map.SetInputData(ready[0] if ready is not None else pv.PolyData())
        acts = [line_actor(f"{VOL}{i}_o", lim_map)]
        targets = [("limits", lim_map)]
        if sil:
            f = vtkPolyDataSilhouette()
            f.SetInputData(ready[1] if ready is not None else pv.PolyData())
            f.SetCamera(self.plotter.camera)
            f.SetDirectionToCameraOrigin()
            f.SetEnableFeatureAngle(0)
            f.SetBorderEdges(0)
            sil_map = vtkPolyDataMapper()
            sil_map.SetInputConnection(f.GetOutputPort())
            act = line_actor(f"{VOL}{i}_sil", sil_map)    # (placed by its user matrix as the volume: the
            f.SetProp3D(act)                               # silhouette taken with it)
            acts.append(act)
            targets.append(("sil", f))
        if ready is None:
            waiting.setdefault(key, []).extend(targets)
        return acts

    def _lines_cache(self) -> "_LRU":
        """The volumes' lines' sources by their meshes (LRU; a key dropped forgets the lines waiting for it)."""
        c = self.__dict__.get("_lines_src")
        if c is None:
            c = self._lines_src = _LRU(MESH_CACHE_MAX,
                                       lambda k: self.__dict__.setdefault("_lines_wait", {}).pop(k, None))
        return c

    def _lines_done(self, item) -> None:
        """A volume's lines' sources ready (the main thread): given to the lines drawn from that volume. A failure is
        said once and forgotten (cache and waiting lines), so that the next rebuild of that volume tries again (it
        stayed without lines until the cache was emptied)."""
        key, fut = item
        cache = self._lines_cache()
        try:
            limits, src = fut.result()
        except Exception as exc:  # noqa: BLE001 -- (no line for that volume this time)
            _log_once("volume lines", exc)
            cache.pop(key, None)
            self.__dict__.setdefault("_lines_wait", {}).pop(key, None)
            return
        hit = cache.get(key)
        if hit is None or hit[1] is not None:
            return
        cache[key] = (hit[0], (limits, src))
        for kind, target in self.__dict__.setdefault("_lines_wait", {}).pop(key, []):
            target.SetInputData(limits if kind == "limits" else src)
        self._render()

    # ------------------------------------------------------------------ V5 mission volumes
    def _clear_volumes(self) -> None:
        if self._vol:
            for a in self._vol["actors"]:
                self.plotter.remove_actor(a, render=False)
            if self._vol.get("line_labels") is not None:
                self._vol["line_labels"].clear()
                _dispose(self._vol["line_labels"])     # (its renderer observer too: one more per rebuild before)
        self._vol = None

    def _poll_profiles(self) -> None:
        """Option (c): a volume's cost profile became ready in the background: the range gauge again."""
        from radar.estimate import cost_profile
        if cost_profile.generation() != self._profile_gen:
            self._profile_poll_on = False
            self._draw_volumes(force=True)
        elif cost_profile.pending():
            QTimer.singleShot(700, self._poll_profiles)
        else:
            self._profile_poll_on = False

    def _vol_background(self) -> bool:
        """A rebuild of the volumes for a turn (user, 12 December 2026): the meshes missing at this instant built in
        a worker thread, the volumes drawn at this instant when they are ready (then turned to t). False: built now
        (the range gauge and the played view, their allocation; none missing)."""
        if self.range_gauge or getattr(self, "played_only", False):
            return False
        if getattr(self, "_vol_job", None) is not None:
            return True                                # (one at a time: the volumes turned until it is done)
        specs: list = []
        t0 = self.t
        self._draw_volumes(force=True, t_build=t0, collect=specs)
        if not specs:
            return False
        pool = self.__dict__.get("_vol_pool")
        if pool is None:
            from concurrent.futures import ThreadPoolExecutor
            pool = self._vol_pool = ThreadPoolExecutor(max_workers=1)
        self._vol_job = (t0, getattr(self, "_vol_gen", 0))
        pool.submit(_build_volume_meshes, specs).add_done_callback(lambda f: _emit_alive(lambda: self._vol_ready, f))
        return True

    def _vol_done(self, fut) -> None:
        """The meshes of a background rebuild ready (the main thread): kept, the volumes drawn at their instant if
        nothing redrew them since, then turned to t."""
        job, self._vol_job = getattr(self, "_vol_job", None), None
        try:
            built = fut.result()
        except Exception as exc:  # noqa: BLE001 -- (built now at the next turn)
            _log_once("volume meshes", exc)
            return
        lines_src = self._lines_cache()
        for key, val, lines in built:
            self._mesh_cache[key] = val
            if lines is not None:                      # (the volume's lines ready with it: _vol_lines finds them)
                lines_src[tuple(id(p_) for p_ in lines[0])] = (lines[0], lines[1])
        if job is None or job[1] != getattr(self, "_vol_gen", 0) or self._vol is None:
            return
        self._draw_volumes(force=True, t_build=job[0])
        self._draw_volumes()                           # (turned to t)
        self._render()

    def _mesh_key(self, sec: dict, e0: float, e1: float, sky_ship, alloc: Optional[dict], sid: str) -> Optional[str]:
        """What a volume's meshes are drawn from (None: not kept): the volume at t (its played relief included), the
        scan window, the sky in the ship frame, the mesh raster and, for the range gauge, its record in the allocation
        (share held, reach at full pulse, relief)."""
        try:
            g = None
            if alloc is not None:
                rec = (alloc.get("by_sector") or {}).get(sid) or {}
                g = [rec.get("rho"), (alloc.get("reach") or {}).get(sid),
                     ((alloc.get("relief") or {}).get(sid) or {}).get("code"),
                     (alloc.get("blind") or {}).get(sid)]            # (5.5: the played view's inner range)
            return json.dumps([sec, e0, e1, sky_ship, float(self.mesh_grid.res_deg), g,
                               bool(getattr(self, "played_only", False)), self.cb_zones.isChecked()], sort_keys=True,
                              default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        except (TypeError, ValueError):
            return None

    def _draw_volumes(self, force: bool = False, t_build: Optional[float] = None,
                      collect: Optional[list] = None) -> None:
        """V5: the mission's volumes at t. Built once from the navigation at t (the sectors resolved in the ship
        frame); then each one only TURNED with the change of its frame (ship -> sector matrix at t against the one
        it was built with), rebuilt when a frame has turned by more than VOL_REBUILD_DEG (the clipping by the faces
        and the scan window is the ship's) or when asked (force).
        A rebuild for a turn has its meshes built in the background (user, 12 December 2026: 0.45 s hitches every
        17 s in a play at x1): collect, the meshes missing at t_build listed (mesh key, volume, whole) and nothing
        drawn; t_build, the instant the volumes are built at (default t), then turned to t as usual."""
        if self.mission is None or not self.cb_volumes.isChecked():
            if self._vol and self.mission is not None and getattr(self, "_switching_view", False):
                # a view that does not show them: hidden, kept for the next view that does (user, 13 December 2026:
                # their rebuild made the switch to the global view last 1.5 s)
                for a in self._vol["actors"]:
                    a.SetVisibility(False)
                if self._vol.get("line_labels") is not None:
                    self._vol["line_labels"].set_all_visible(False)
                self._vol["hidden"] = True
            elif self._vol and not self._vol.get("hidden"):
                self._clear_volumes()
                self._render()
            return
        try:
            mis = self.mission
            # the scenario's navigation at t once propagated; before, the mission's own (D, phase 6 merge)
            tb = self.t if t_build is None else t_build
            msg = [self._navigation.message(tb)] if self.truth is not None else mis.get("global", {}).get("nav")
            nav = frames.parse_nav(msg)
            if self._vol is not None and not force:
                turns, rebuild = [], _ground_moved(self._vol.get("ground"), _ground_view(nav))
                for raw, m_ref, off_ref in self._vol["frames"]:
                    m_t, off_t = frames.sector_matrix(raw, nav)
                    rot = np.eye(3) if m_t is None else m_t.T @ m_ref
                    rebuild |= (math.degrees(float(np.linalg.norm(att.rotvec(rot)))) > VOL_REBUILD_DEG
                                or abs(off_t - off_ref) > VOL_REBUILD_DEG)
                    turns.append(rot)
                if rebuild and self._vol_background(): # (the meshes built in the background: turned meanwhile)
                    rebuild = False
                # (light playback or a view switch: turned, rebuilt at the next frame, the view shown first)
                if not rebuild or getattr(self, "defer_rebuild", False) or getattr(self, "_switching_view", False):
                    self._vol["rot"] = turns
                    self._place_volumes()
                    return
            m2 = copy.deepcopy(mis)
            m2.pop("t_nav_s", None)
            if msg is None:
                m2.setdefault("global", {}).pop("nav", None)
            else:
                m2.setdefault("global", {})["nav"] = msg
            m2["global"].pop("sky", None)
            frames.parse_nav(m2["global"].get("nav"))     # (a navigation the model refuses: no volume at all)
        except (OSError, ValueError, KeyError) as exc:
            self.status.setText(f"mission volumes: {exc}")
            return
        # each sector resolved alone (10 November 2026): a sector its frame refuses at t (a limb above the ship) is
        # left out and said, the others drawn
        resolved, skipped = [], []
        for i, sec_raw in enumerate(m2.get("sectors", [])):
            errs = frames.validate_sector(sec_raw, m2["global"], str(sec_raw.get("id", f"#{i + 1}")))
            try:
                resolved.append(None if errs else frames.resolve_sector(sec_raw, m2["global"]))
            except (ValueError, KeyError, TypeError) as exc:
                errs = [str(exc)]
                resolved.append(None)
            if errs:
                skipped.append(errs[0])
        res = {"global": m2["global"], "sectors": resolved}
        cap = max(MESH_CACHE_MAX, 3 * len(resolved))   # (meshes, whole meshes and lines of every volume kept)
        self._mesh_cache.cap = self._lines_cache().cap = cap
        if skipped:
            self.status.setText("mission volumes not drawn: " + "; ".join(skipped))
        if collect is None:
            self._clear_volumes()
            self._vol_gen = getattr(self, "_vol_gen", 0) + 1   # (a background build started before: not drawn)
        gl = res.get("global", {})
        e0, e1 = float(gl.get("eps_min_deg", -90.0)), float(gl.get("eps_max_deg", 90.0))
        try:                                         # the sky at t in the ship frame: the ground rule (P4 Q9)
            sky_ship = engine.sky_at(self.sc, self.truth, tb) if self.truth is not None else None
        except Exception:  # noqa: BLE001 -- no sky: the volumes at their full range
            sky_ship = None
        vol = {"actors": [], "frames": [], "per_sector": [], "centres": [], "texts": [], "ground": _ground_view(nav)}
        alloc = None
        if self.range_gauge or getattr(self, "played_only", False):                         # gauge (c): the final allocation rule over every volume (R2)
            from radar.estimate import cost_estimate as ce
            table = ce.cached_table()
            secs = [{**sec, "id": raw.get("id") or f"_idx{i}"}
                    for i, (raw, sec) in enumerate(zip(mis.get("sectors", []), res.get("sectors", []))) if sec is not None]
            try:
                from radar.estimate import calibration  # pass R3d (M1): the last exact run of each volume
                raws = mis.get("sectors", [])
                calib = calibration.view_calibration(raws, [raw.get("id") or f"_idx{i}" for i, raw in enumerate(raws)])
                alloc = (ce.live_allocation_async(table, secs, self.grid, e0, e1, sky_ship, gl, calib=calib,
                                                  relief="background", tag="global")
                         if table is not None and getattr(self, "estimate_allowed", lambda: True)() else None)
            except Exception:  # noqa: BLE001 -- the rule refuses a mission mid-edit: no gauge
                alloc = None
            if (not alloc or alloc.get("stale") or alloc.get("estimating") or alloc.get("relief_pending")) \
                    and table is not None and not getattr(self, "_profile_poll_on", False):
                from radar.estimate import cost_profile  # option (c): the gauge redrawn when the profiles are ready
                self._profile_poll_on, self._profile_gen = True, cost_profile.generation()
                QTimer.singleShot(700, self._poll_profiles)
        for i, (raw, sec) in enumerate(zip(mis.get("sectors", []), res.get("sectors", []))):
            if sec is None:
                continue
            if (raw.get("id") or f"_idx{i}") in self._hidden_ids:
                continue
            # "show effectively played" (user, 12 November 2026): the part another volume serves taken out, a volume
            # served in full not drawn (the fast estimate's relief at the instant shown)
            if getattr(self, "played_only", False) and alloc:
                rel = (alloc.get("relief") or {}).get(raw.get("id") or f"_idx{i}")
                if rel and float(rel.get("share", 0.0)) >= 0.995:
                    continue
                if rel and rel.get("code"):
                    sec = dict(sec, _played_relief=rel["code"])
            # E3 (user, 10 November 2026): the executed volumes, one per face in its colour, and the outline of
            # the WHOLE watched volume at its range in the sector's colour (its coverage hole: inside it, not filled)
            try:
                mg = self.mesh_grid
                sid_i = raw.get("id") or f"_idx{i}"
                ratio_of = (cgeo.held_ratio_function(mg, sec, e0, e1, sky_ship, alloc, sid_i)
                            if self.range_gauge else None)
                # the meshes kept per volume (user, 12 November 2026, performance (1)): rebuilt only when what they
                # are drawn from changed (the volume at t, its relief, the sky, and for the gauge its share held,
                # reach and relief); an edit or a new estimate rebuilds the volumes it changed, not all of them
                mkey = self._mesh_key(sec, e0, e1, sky_ship, alloc if ratio_of is not None else None, sid_i)
                hit = self._mesh_cache.get(mkey) if mkey is not None else None
                if collect is not None:                      # (the meshes missing listed, nothing drawn)
                    if ratio_of is None and mkey is not None:
                        zones = self.cb_zones.isChecked()
                        if hit is None:
                            collect.append((mkey, (mg, sec, e0, e1, sky_ship), not zones))
                        if zones and self._mesh_cache.get((mkey, "whole")) is None:
                            collect.append(((mkey, "whole"), (mg, sec, e0, e1, sky_ship), True))
                    continue
                if hit is not None:
                    parts, outline = hit
                elif ratio_of is not None:                   # the range gauge (km): held range, shortfall
                    green, red = cgeo.build_range_gauge(mg, sec, ratio_of, float(sec["range_km"]),
                                                        played=bool(getattr(self, "played_only", False)))
                    parts = [("green", green, None), ("red", red, None)]
                    outline = cgeo.build_gauge_outline_km(                     # (its limits: edges, from the
                        mg, sec, sky_ship, cgeo.inner_range_function(           # inner range, 5.5)
                            sec, ratio_of, bool(getattr(self, "played_only", False))))
                    if getattr(self, "played_only", False):  # (played: the hole's corners joined to the radar, as
                        hole_e = cgeo.build_hole_edges_km(mg, sec, ratio_of, float(sec["range_km"]),   # its edges)
                                                          (e0, e1))
                        if hole_e.n_points:
                            outline = hole_e if not outline.n_points else outline.append_polydata(hole_e)
                else:
                    parts, outline = cgeo.build_sector_volumes_km_smooth(   # (zones off: one whole volume)
                        mg, sec, e0, e1, sky_ship, whole=not self.cb_zones.isChecked())
                    parts = [(k, p_, None) for k, p_ in parts]
                if hit is None and mkey is not None:
                    self._mesh_cache[mkey] = (parts, outline)
            except (KeyError, TypeError, ValueError):
                continue
            acts = []
            for k, poly_k, _out_k in parts:
                if poly_k.n_points:
                    color = ({"green": cgeo.GAUGE_GREEN, "red": cgeo.GAUGE_RED}.get(k)
                             or (cgeo.FACE_COLORS[k] if isinstance(k, int) and k >= 0 else VOL_GREY))
                    gauge = k in ("green", "red")                 # (gauge: unlit, its colours kept at any range)
                    # a whole volume (zones off) lit softly (user, 12 December 2026): mostly ambient, its cap and its
                    # cone close in shade (fully lit, the rim between them showed as a disc), a little relief kept
                    soft = {"ambient": VOL_AMBIENT, "diffuse": VOL_DIFFUSE, "specular": 0.0} if k == -1 else {}
                    acts.append(self.plotter.add_mesh(poly_k, color=color, opacity=0.2, culling=None,
                                                      lighting=not gauge, name=f"{VOL}{i}_s{k}", render=False, **soft))
            # its limits (the rim of the cap, the edges of the sector and of the dead cone) drawn as its silhouette
            # (user, 12 December 2026); the range gauge without them
            # (the volume's sharp edges, taken from its surface: the outline the meshes give missed some, the blind
            # range's and the dead cone's; user 12 December 2026)
            # (the zones on: the limits of the whole volume, the walls between the faces' parts are not its limits)
            # (the range gauge too, user 12 December 2026: the volumes in the Player's style, their limits and
            # silhouette over the gauge's green and red, taken on the whole volume, its allocation aside)
            whole_parts = parts
            if ratio_of is not None or self.cb_zones.isChecked():
                wk = mkey if ratio_of is None else self._mesh_key(sec, e0, e1, sky_ship, None, sid_i)
                wkey = None if wk is None else (wk, "whole")
                whole_parts = self._mesh_cache.get(wkey) if wkey is not None else None
                if whole_parts is None:
                    try:
                        w, _o = cgeo.build_sector_volumes_km_smooth(mg, sec, e0, e1, sky_ship, whole=True)
                    except (KeyError, TypeError, ValueError):
                        w = []
                    whole_parts = [(k_, p_, None) for k_, p_ in w]
                    if wkey is not None:
                        self._mesh_cache[wkey] = whole_parts
            # its limits, and its silhouette with the zones off or the gauge
            acts += self._vol_lines([p_ for k_, p_, _o in whole_parts if p_.n_points], i,
                                    ratio_of is not None or not self.cb_zones.isChecked())
            polys = [p_ for _k, p_, _o in parts if p_.n_points]
            poly = polys[0] if polys else pv.PolyData()
            m_ref, off_ref = frames.sector_matrix(raw, nav)
            vol["frames"].append((raw, np.eye(3) if m_ref is None else m_ref, off_ref))
            vol["per_sector"].append(acts)
            vol["actors"] += acts
            vol["centres"].append(np.asarray(poly.center if poly.n_points else outline.center, float))
            vol["texts"].append(f"{raw.get('id', '?')}  R={raw.get('range_km', 0):.0f} km  "
                                f"RR={raw.get('rr_target_s', 0):g} s")
            vol.setdefault("ids", []).append(str(raw.get("id") or f"_idx{i}"))
            vol.setdefault("rr_asked", []).append(float(raw.get("rr_target_s", 0) or 0))
        if collect is not None:
            return
        vol["rot"] = [np.eye(3)] * len(vol["per_sector"])
        if vol["per_sector"]:                          # two lines, two colours (user, 11 November 2026)
            vol["line_labels"] = v3.LineLabels(self.plotter, DATA_FONT, box=False)
        self._vol = vol
        self._place_volumes()
        self._render()
