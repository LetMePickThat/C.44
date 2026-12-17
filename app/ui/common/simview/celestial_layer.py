"""The celestial bodies in the view: built, placed, their orbits, the planets' marks, PART / FULL styling, wire spheres, the sky, the bodies of the ship view.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple
import numpy as np
import pyvista as pv
from truth import ephemeris as eph, scenario as scn
from ui.common.simview.constants import (
    BODY_AMBIENT, BODY_KNOT_S, BODY_NAMES, BODY_ORBIT_NEAR, BODY_ORBIT_POINTS, BODY_PARENT, BOX_TEXT_S, DATA_FONT,
    DYN, EARTH_COLOR, MAP_LON, MOON_COLOR, MOON_COLORS, MOON_DATA, MOON_PART_PX, MT_SEL, MUTED_COLOR, ORBIT_KEEP_PX,
    PLANET_COLORS, PLANET_DATA, PLANET_DOT_PX, PLANET_MARK_PX, PLANET_NAMES, SUN_COLOR, WIRE_COLORS, WIRE_MOON,
    WIRE_PLANET, WIRE_STEP_DEG,
)
from ui.common.simview.util import _rgb, _set_user_matrix, symbol_path
from ui.common.simview.celestial import (
    _add_atmosphere, _add_sun_halo, _add_sun_limb, _body_mesh, _earth_matrix, _has_texture, _iau_matrix,
    _moon_matrix, _orbit_line_color, _place_halo, _place_limb, _rings_mesh, _rings_texture, _shape_mesh, _sun_matrix,
    _sun_texture, _synchronous_matrix, _texture, eph_sun_radius_km,
)


class CelestialLayerMixin:
    """SimView's celestial layer methods (see the module's docstring)."""

    def _build_global(self) -> None:
        p, tr = self.plotter, self.truth
        body = tr.body
        glob = self.__dict__.get("_global_bodies", {})
        if glob and all(p.renderer.HasViewProp(a) for a in glob.values()):
            for a in glob.values():                    # the bodies built before, shown again as built (user, 13 Dec
                a.SetVisibility(True)                  # 2026: faster view switches)
            self._actor_cache = dict(glob)
        else:
            self._actor_cache = {}
            self._body_looks = {}
            self._build_bodies()
            self._global_bodies = {n: a for n, a in p.actors.items() if n.startswith("body_")}
        # the Sun the only light (user, 30 October 2026): a point light at its centre, no fall-off, so that every
        # body is lit from its own direction to the Sun (a light of parallel rays from its direction seen from the
        # central body lit Jupiter or Phobos from a wrong side); no headlight: the night sides dark but for the
        # bodies' small ambient part (BODY_AMBIENT)
        self._sun_light = pv.Light(light_type="scene light", intensity=1.0)
        self._sun_light.positional = True
        self._sun_light.cone_angle = 180.0                  # (a point light, not a spot)
        self._sun_light.attenuation_values = (1.0, 0.0, 0.0)
        p.add_light(self._sun_light)
        self._add_model()                              # OWNSHIP's model, placed at each frame (user, 30 October 2026)
        self._compute_markers()
        extent = max(float(np.nanmax(np.abs(tr.r_km))) if np.isfinite(tr.r_km).any() else 0.0, 2.0 * body.radius_km)
        self._home = (-extent, extent, -extent, extent, -extent, extent)
        p.camera.up = tuple(self._turn_axis())         # level with the mouse rotation's vertical
        p.renderer.reset_camera(render=False, bounds=self._home)   # (no render of the half-built scene: user, 13 Dec 2026)
        p._pivot = (0.0, 0.0, 0.0)
        self._centre_pending = True

    def _build_bodies(self) -> None:
        """The global view's celestial bodies (once: _build_global)."""
        p = self.plotter
        for b in ("earth", "moon"):                    # both bodies in every scenario, placed at each frame
            rad = float(scn.bodies()[b]["radius_km"])
            tex = _texture(b)
            p.add_mesh(_body_mesh(rad), texture=tex, color=None if tex is not None else EARTH_COLOR,
                       smooth_shading=True, ambient=BODY_AMBIENT, culling="back", name=f"body_{b}", render=False)
        _add_atmosphere(p, "body_earth_atm")
        tex = _sun_texture()                           # unit sphere, scaled and placed by _place_bodies
        p.add_mesh(_body_mesh(1.0), texture=tex, color=None if tex is not None else SUN_COLOR, lighting=False,
                   culling="back", name="body_sun", render=False)
        _add_sun_halo(p, "body_sun_halo")
        _add_sun_limb(p, "body_sun_limb")
        for name in PLANET_NAMES.values():             # unit spheres, scaled and placed by _place_bodies, lit by
            tex = _texture(name)                        # the Sun (its point light)
            p.add_mesh(_body_mesh(1.0), texture=tex, color=None if tex is not None else PLANET_COLORS[name],
                       smooth_shading=True, ambient=BODY_AMBIENT, culling="back", name=f"body_{name}", render=False)
        tex = _rings_texture()
        p.add_mesh(_rings_mesh(), texture=tex, color=None if tex is not None else PLANET_COLORS["saturn"],
                   lighting=False, opacity=1.0 if tex is not None else 0.5, name="body_saturn_rings", render=False)
        for name in MOON_DATA:                          # the moons: unit spheres, Phobos its shape (km), lit
            self._add_moon_mesh(p, name, f"body_{name}", lit=True)

    def _body_orbits(self) -> None:
        """The celestial orbits, with CEL OBJS on, in the global view (user, 13 December 2026): the reference (central)
        body's orbit around its own parent (the Moon around the Earth; a planet around the Sun; none for the Sun) and
        the orbits of the bodies turning about the reference body (risk of collision or stray interaction: the Moon's
        for the Earth, Phobos' and Deimos' for Mars); never the Sun's, no other orbit (no other planet's, no moon of
        another body, none added by a selection). Each over one period centred on t, about its parent's place at t.
        Each orbit its own actor (the GPU draws in single precision
        about an actor's centre: one actor for all, Phobos' orbit at 2e8 km from the scene's centre was drawn in
        16 km steps), the BODY_ORBIT_POINTS of the period outside a window about t, and BODY_ORBIT_NEAR points
        computed again at each frame inside it, an actor of their own (the chords of a period in 360 left the true
        path by up to 8700 km for Mars: the body's own place lies on its line, whatever the zoom)."""
        if not self.cb_bodies.isChecked():               # the orbits go with the celestial objects (user, 13 Dec 2026)
            return
        central = self.truth.body.name
        # the reference body's own orbit, then those of the bodies turning about it (user, 13 December 2026)
        shown = [central] if central in BODY_PARENT and central != "sun" else []
        shown += [b for b, (par, _p) in BODY_PARENT.items() if par == central and b != "sun" and b not in shown]
        keep = set(self._bodies_shown())                 # (user, 13 December 2026: no orbit of a hidden body)
        shown = [b for b in shown if b in keep]
        if not shown:
            return
        now = self._bodies_at()
        for b in shown:
            parent, period = BODY_PARENT[b]
            ts, rel = self._orbit_shape(b)                   # the body about its parent over the period
            step = period / BODY_ORBIT_POINTS
            nc = getattr(self, "_near_cache", {})
            self._near_cache = nc
            hit = nc.get(b)
            if (hit is not None and hit[0] == self._sky_key() and hit[1] is ts and hit[2][0] + step <= self.t
                    <= hit[2][-1] - step):                   # the body still well inside it: kept (all orbits:
                near_t, near, t_lo, t_hi = hit[2], hit[3], hit[2][0], hit[2][-1]    # 51 at each frame, user)
            else:
                lo, hi = self.t - 2.0 * step, self.t + 2.0 * step
                t_lo = ts[ts < lo][-1] if (ts < lo).any() else lo   # (from the coarse points beside it)
                t_hi = ts[ts > hi][0] if (ts > hi).any() else hi
                near_t = np.linspace(t_lo, t_hi, BODY_ORBIT_NEAR)
                near = self._orbit_rel_many(b, near_t)
                nc[b] = (self._sky_key(), ts, near_t, near)
            if self._orbit_kept(b, now[parent], rel, near):
                continue
            before, after = ts < t_lo + 1e-9, ts > t_hi - 1e-9
            pieces = [rel[before], rel[after]]
            pts = [p_ for p_ in pieces if len(p_) >= 1]
            if before.any():
                pts[0] = np.vstack([pts[0], near[:1]])
            if after.any():
                pts[-1] = np.vstack([near[-1:], pts[-1]])
            coarse = [p_ for p_ in pts if len(p_) >= 2]
            if coarse:
                off = np.cumsum([0] + [len(p_) for p_ in coarse])
                lines = np.hstack([np.r_[len(p_), off[k] + np.arange(len(p_))] for k, p_ in enumerate(coarse)])
                self._poly(f"{DYN}orbit_{b}", now[parent] + np.vstack(coarse), lines=lines, color=_orbit_line_color(b),
                           line_width=1)                             # (its body's dominant colour, user)
            self._poly(f"{DYN}orbit_{b}_near", now[parent] + near, lines=np.r_[len(near), np.arange(len(near))],
                       color=_orbit_line_color(b), line_width=1)

    def _orbit_kept(self, b: str, parent: np.ndarray, rel: np.ndarray, near: np.ndarray) -> bool:
        """Whether the orbit of b, drawn about its parent's former place, stays as it is: same points and the parent
        moved less than ORBIT_KEEP_PX on screen where the orbit is nearest to the camera (user, 1 November 2026: its 51
        orbits were sent to the graphics card at each frame). Else it remembers the place of this drawing."""
        last = self._orbit_last.get(b)
        if last is None or last[0] is not rel or last[1] is not near or last[3] != self._sky_key():
            self._orbit_last[b] = (rel, near, parent, self._sky_key(), float(np.linalg.norm(rel, axis=1).max()))
            return False
        cam = self.plotter.camera
        depth = max(float(np.linalg.norm(parent - np.asarray(cam.GetPosition()))) - last[4], 0.0)
        px_size = depth * 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(self.plotter.ren_win.GetSize()[1], 1)
        if float(np.linalg.norm(parent - last[2])) >= ORBIT_KEEP_PX * px_size:
            self._orbit_last[b] = (*last[:2], parent, *last[3:])
            return False
        for name in (f"{DYN}orbit_{b}", f"{DYN}orbit_{b}_near"):
            e = self._dyn.get(name)
            if e is not None:
                self._used.add(name)
                e[2].SetVisibility(True)
        return True

    def _orbit_rel(self, b: str, t: float) -> np.ndarray:
        """The body b about its parent at t (km, ICRF axes)."""
        T = eph.centuries_tt(scn.epoch(self.sc), t)
        parent = BODY_PARENT[b][0]
        if b in MOON_DATA:
            return eph.satellite_planetocentric_km(b, T)
        if b in PLANET_DATA:
            return eph.planet_helio_icrf_km(b, T)
        if b == "earth":
            return -eph.sun_icrf_km(T)
        if b == "moon" and parent == "earth":
            return eph.moon_icrf_km(T)
        raise KeyError(b)

    def _orbit_rel_many(self, b: str, ts: np.ndarray) -> np.ndarray:
        """_orbit_rel at the times ts, (n, 3) km: a moon's at once (E1, user 8 November 2026: one call per point cost
        most of a playback frame and 1.2 s of a lunar scenario's opening), the others one by one."""
        if b in MOON_DATA:
            T = eph.centuries_tt(scn.epoch(self.sc), 0.0) + np.asarray(ts, float) / (86400.0 * 36525.0)
            return eph.satellite_planetocentric_many_km(b, T)
        return np.array([self._orbit_rel(b, float(t)) for t in ts]).reshape(-1, 3)

    def _orbit_shape(self, b: str) -> Tuple[np.ndarray, np.ndarray]:
        """(times, the body b about its parent over one period centred on t, km), computed again when t has moved a
        twentieth of the period (cached: the ephemeris at every frame would slow the playback)."""
        parent, period = BODY_PARENT[b]
        cache = getattr(self, "_orbit_cache", {})
        self._orbit_cache = cache
        hit = cache.get(b)
        if hit is not None and hit[0] == self._sky_key() and abs(hit[1] - self.t) < period / 20.0:
            return hit[2], hit[3]
        ts = self.t + np.linspace(-0.5, 0.5, BODY_ORBIT_POINTS) * period
        out = self._orbit_rel_many(b, ts)
        cache[b] = (self._sky_key(), self.t, ts, out)
        return ts, out

    def _place_bodies(self) -> None:
        """V3: the Earth turned by its sidereal angle (pole on the ICRF Z axis as in the propagation, P2), the Moon
        with its near side toward the Earth (synchronous rotation, IAU pole), at their true places at t."""
        pos_b = self._bodies_at()
        moon_geo = pos_b["moon"] - pos_b["earth"]
        # the ship view's rule (user, 12 December 2026): the reference body, the body it turns about, the bodies
        # turning about it and the Sun only; the others hidden, neither sphere nor dot (TEST_MOON_RV_ATTACK: Sun, Earth, Moon)
        # CEL OBJS off (user, 13 December 2026, the switch now in the global view too): no body at all, the central
        # one included (it showed with its map whatever PART / FULL)
        keep = set(self._bodies_shown()) if self.cb_bodies.isChecked() else set()
        for name in ("sun", "earth", "moon") + tuple(PLANET_NAMES.values()) + tuple(MOON_DATA):
            extra = {"saturn": ("body_saturn_rings",), "earth": ("body_earth_atm",),
                     "sun": ("body_sun_halo", "body_sun_limb")}.get(name, ())
            for actor in (f"body_{name}",) + extra:
                a = self._actor(actor)
                if a is not None and (name not in keep or name not in MOON_DATA):   # (moons: _planet_marks)
                    a.SetVisibility(name in keep)
        for b, pos, m in (("earth", pos_b["earth"], _earth_matrix(scn.epoch(self.sc), self.t)),
                          ("moon", pos_b["moon"], _moon_matrix(moon_geo)),
                          ("sun", pos_b["sun"], eph_sun_radius_km() * _sun_matrix(scn.epoch(self.sc), self.t))):
            if b not in keep:
                continue
            a = self._actor(f"body_{b}")
            if a is not None:
                u = np.eye(4)
                u[:3, :3], u[:3, 3] = m, pos
                _set_user_matrix(a, u)
            if b == "earth" and self._actor("body_earth_atm") is not None:   # (kept: the loop's body is shown)
                u = np.eye(4)
                u[:3, :3], u[:3, 3] = float(scn.bodies()["earth"]["radius_km"]) * np.eye(3), pos
                _set_user_matrix(self._actor("body_earth_atm"), u)
        halo = self._actor("body_sun_halo")
        if halo is not None and "sun" in keep:
            _place_halo(self.plotter, halo, pos_b["sun"], eph_sun_radius_km())
        limb = self._actor("body_sun_limb")
        self._limbs = []
        if limb is not None and "sun" in keep:
            self._limbs = [(limb, pos_b["sun"], eph_sun_radius_km())]
            _place_limb(self.plotter, limb, pos_b["sun"], eph_sun_radius_km())
        ep = scn.epoch(self.sc)
        drawn = {}
        for name in PLANET_NAMES.values():
            if name not in keep:
                continue
            rad = float(PLANET_DATA[name]["radius_km"])
            m = _iau_matrix(PLANET_DATA[name], ep, self.t)
            for actor, k in ((f"body_{name}", rad), ("body_saturn_rings", 1.0) if name == "saturn" else (None, 0.0)):
                a = self._actor(actor) if actor else None
                if a is not None:
                    u = np.eye(4)
                    u[:3, :3], u[:3, 3] = k * m, pos_b[name]
                    _set_user_matrix(a, u)
            drawn[name] = (pos_b[name], rad)
        for name in ("sun", "earth", "moon"):          # a dot too when too small (user, 29 October 2026)
            if name in keep:
                drawn[name] = (pos_b[name], self._body_radius(name))
        for name in MOON_DATA:                          # the major moons
            if name not in keep:
                continue
            a = self._actor(f"body_{name}")
            if a is not None and a.GetVisibility():    # (a hidden one when it shows: _planet_marks)
                self._place_moon(a, name)
            drawn[name] = (pos_b[name], self._body_radius(name))
        self._planets_drawn = drawn
        self._planet_marks()
        light = getattr(self, "_sun_light", None)
        if light is not None:                          # the Sun's point light at its place (around it: at 0)
            light.position = tuple(pos_b["sun"])
            light.focal_point = tuple(pos_b["sun"] + np.array([0.0, 0.0, -1.0]))

    def _place_moon(self, a, name: str) -> None:
        """A moon's actor in the global view at t (two ephemeris calls for its turn: only the moons shown)."""
        u = np.eye(4)
        u[:3, :3], u[:3, 3] = self._moon_matrix_of(name, True), self._bodies_at()[name]
        _set_user_matrix(a, u)

    def _sky_key(self) -> tuple:
        """What the celestial bodies' places depend on (their caches' key; L5: not the run object, which the live
        front replaces as it grows): the epoch and the central body."""
        return (self.sc["meta"].get("epoch_utc"), self.truth.body.name)

    def _bodies_at(self) -> Dict[str, np.ndarray]:
        """Earth, Moon and Sun at t, km from the central body (true places); once per instant of the run shown. The
        50 bodies' ephemerides are computed at every BODY_KNOT_S of the run, a parabola through the three knots
        around t between them (about 3 ms per frame saved; 3 m at most, for Metis); at the highest speeds, where a
        frame jumps over the knots, directly."""
        c = getattr(self, "_bodies_cache", None)
        if c is not None and c[0] == self._sky_key() and c[1] == self.t:
            return c[2]
        if c is not None and c[0] == self._sky_key() and abs(self.t - c[1]) < BODY_KNOT_S:
            k = int(round(self.t / BODY_KNOT_S))
            u = self.t / BODY_KNOT_S - k
            knots = self._body_knots if self._body_knots[0] == self._sky_key() else (self._sky_key(), {})
            self._body_knots = knots
            for j in (k - 1, k, k + 1):
                if j not in knots[1]:
                    knots[1][j] = self._bodies_exact(j * BODY_KNOT_S)
            if len(knots[1]) > 6:
                for j in [j for j in knots[1] if abs(j - k) > 1]:
                    del knots[1][j]
            a, b, d = (knots[1][k + j] for j in (-1, 0, 1))
            w_a, w_b, w_d = 0.5 * u * (u - 1.0), 1.0 - u * u, 0.5 * u * (u + 1.0)
            out = {n: w_a * a[n] + w_b * b[n] + w_d * d[n] for n in b}
        else:
            out = self._bodies_exact(self.t)
        self._bodies_cache = (self._sky_key(), self.t, out)
        return out

    def _bodies_exact(self, t: float) -> Dict[str, np.ndarray]:
        """The bodies at t from the ephemerides."""
        T = eph.centuries_tt(scn.epoch(self.sc), t)
        moon, sun = eph.moon_icrf_km(T), eph.sun_icrf_km(T)
        geo_ = {"earth": np.zeros(3), "moon": moon, "sun": sun}
        geo_.update({p: eph.planet_icrf_km(p, T) for p in PLANET_NAMES.values()})
        geo_.update({m: geo_[MOON_DATA[m]["planet"]] + eph.satellite_planetocentric_km(m, T) for m in MOON_DATA})
        centre = geo_[self.truth.body.name]          # (any body as the central one, user 30 October 2026)
        return {b: x - centre for b, x in geo_.items()}

    def _actor(self, name: str):
        """An actor by its name (the dynamic ones, else the bodies', kept: plotter.actors rebuilds its whole dict at
        each access, too slow for the fifty celestial bodies at every frame)."""
        e = self._dyn.get(name)
        if e is not None:
            return e[2]
        cache = self.__dict__.setdefault("_actor_cache", {})
        if name not in cache:
            cache[name] = self.plotter.actors.get(name)
        return cache[name]

    def _add_moon_mesh(self, p, name: str, actor: str, lit: bool = False):
        """A moon's actor: its shape model (km, placed by its matrix alone), else a unit sphere (scaled by its
        radius), in its colour; its map put on when it is first drawn as a sphere (_map_on: the maps are large);
        lit: by the scene's lights (the global view: the Sun), else unlit (the ship view, unchanged: user)."""
        mesh = _shape_mesh(name)
        sphere = _body_mesh(1.0, 180, 90, *MAP_LON.get(name, (-180.0, 1)))
        a = p.add_mesh(mesh if mesh is not None else sphere, color=MOON_COLORS.get(name, MOON_COLOR),
                       lighting=lit, smooth_shading=lit, ambient=BODY_AMBIENT if lit else 0.0,
                       culling=None if mesh is not None else "back", name=actor, render=False)
        if _has_texture(name):
            self.__dict__.setdefault("_maps_pending", {})[actor] = name
        return a

    def _map_on(self, actor_name: str, a) -> None:
        """A moon's map, read and put on its actor the first time it is drawn as a sphere."""
        pending = getattr(self, "_maps_pending", {})
        name = pending.pop(actor_name, None)
        if name is None or a is None:
            return
        tex = _texture(name)
        if tex is not None:
            a.texture = tex
            a.GetProperty().SetColor(1.0, 1.0, 1.0)

    def _moon_matrix_of(self, name: str, scaled: bool) -> np.ndarray:
        """A moon's body-fixed -> ICRF matrix (locked on its planet), times its radius for a sphere."""
        T = eph.centuries_tt(scn.epoch(self.sc), self.t)
        rel = eph.satellite_planetocentric_km(name, T)
        vel = eph.satellite_planetocentric_km(name, T + 60.0 / 86400.0 / 36525.0) - rel
        m = _synchronous_matrix(rel, vel)
        shape = _shape_mesh(name) is not None
        return m if (shape or not scaled) else float(MOON_DATA[name]["radius_km"]) * m

    def _body_radius(self, b: str) -> float:
        if b in MOON_DATA:
            return float(MOON_DATA[b]["radius_km"])
        if b in PLANET_DATA:
            return float(PLANET_DATA[b]["radius_km"])
        return eph_sun_radius_km() if b == "sun" else float(scn.bodies()[b]["radius_km"])

    def _planet_marks(self) -> set:
        """The celestial bodies as drawn (_planets_drawn: centre, radius, in the view's axes; the planets, the Sun,
        the Earth, the Moon): those under PLANET_MARK_PX of radius on screen hidden and drawn as a dot in their
        colour with their name (user, 29 October 2026), the others as their textured sphere (and Saturn's rings, the
        Earth's atmosphere, the Sun's halo). Each frame and each camera change; the set of the bodies marked."""
        drawn = getattr(self, "_planets_drawn", {})
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        k = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px          # world per px at unit distance
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= max(float(np.linalg.norm(up)), 1e-12)
        right = np.cross(fwd, up)
        dist = cam.GetDistance()
        dirs, rgb, lab_p, lab_t, marked = [], [], [], [], set()
        prefix = "" if self._global() else f"{DYN}sbody_"
        extra = {"saturn": ("saturn_rings",), "earth": ("earth_atm",), "sun": ("sun_halo", "sun_limb")}
        scr, discs = {}, []
        for name, (c, rad) in drawn.items():
            rel = np.asarray(c, float) - pos
            d = float(np.linalg.norm(rel))
            scr[name] = (rel / max(d, 1e-300), d)
            if d > rad and rad / max(d * k, 1e-300) >= PLANET_MARK_PX:     # drawn as its sphere: it hides names
                discs.append((name, np.asarray(c, float) - pos, rad))

        def behind(q: np.ndarray, own: str) -> bool:
            """A name at q hidden by another body's sphere between it and the camera (user, 30 October 2026)."""
            rel = np.asarray(q, float) - pos
            dq = float(np.linalg.norm(rel))
            u = rel / max(dq, 1e-300)
            for other, oc, rad in discs:
                t = float(oc @ u)
                if other != own and 0.0 < t < dq and float(np.linalg.norm(oc - t * u)) < rad:
                    return True
            return False

        for name, (c, rad) in drawn.items():
            rel = np.asarray(c, float) - pos
            d = float(np.linalg.norm(rel))
            small = d > rad and rad / max(d * k, 1e-300) < PLANET_MARK_PX      # (inside it: its sphere)
            if small and name in MOON_DATA and MOON_DATA[name]["planet"] in scr:
                up_, dp = scr[MOON_DATA[name]["planet"]]   # on its planet's dot: neither drawn nor named (user)
                ang = math.acos(float(np.clip(up_ @ (rel / d), -1.0, 1.0)))
                if ang / k < MOON_PART_PX:
                    for actor in (f"{prefix}{name}" if prefix else f"body_{name}",):
                        a = self._actor(actor)
                        if a is not None:
                            a.SetVisibility(False)
                    marked.add(name)
                    continue
            for part in (name,) + tuple(x.split("_", 1)[1] for x in extra.get(name, ())):
                key = name if part == name else f"{name}_{part}"
                actor_name = f"{prefix}{key}" if prefix else f"body_{key}"
                a = self._actor(actor_name)
                if a is not None and prefix and name not in getattr(self, "_sbody_placed", ()):
                    if not small and getattr(self, "_sbody_args", None) is not None:
                        return self._ship_bodies(*self._sbody_args)   # (a dot at its drawing, a sphere now: placed)
                    a.SetVisibility(False)                  # (not placed at this instant: a dot at its drawing)
                    continue
                if a is not None:
                    if not small and not prefix and name in MOON_DATA and not a.GetVisibility():
                        self._place_moon(a, name)
                    a.SetVisibility(not small)
                    if not small:
                        self._map_on(actor_name, a)
            if small:
                marked.add(name)
                u = rel / d
                dirs.append(u)
                rgb.append(_rgb(PLANET_COLORS[name]))
                if not behind(c, name):
                    lab_p.append(pos + dist * u + 6.0 * k * dist * right)     # its name beside the dot
                    lab_t.append(next(n for n, key in BODY_NAMES.items() if key == name))
        self.sky.set_dots(np.array(dirs).reshape(-1, 3), np.array(rgb, np.uint8).reshape(-1, 3), PLANET_DOT_PX)
        if lab_t and self.cb_bodies.isChecked():
            self._labels(f"{DYN}planet_lbl", np.array(lab_p), lab_t, MUTED_COLOR, DATA_FONT)
        else:
            lab = self._lab.get(f"{DYN}planet_lbl")
            if lab is not None:
                lab.actor.SetVisibility(False)
        # the ship view's names at the spheres' centres (_ship_bodies): none on a dot, none behind another body
        names = [(q, n) for q, n in getattr(self, "_sbody_names", [])
                 if n.lower() not in PLANET_DATA and n.lower() not in MOON_DATA and n.lower() not in marked
                 and not behind(q, n.lower())]
        if names and self.cb_bodies.isChecked() and not self._global():
            self._labels(f"{DYN}sbody_lbl", np.array([q for q, _n in names]), [n for _q, n in names], MUTED_COLOR,
                         DATA_FONT)
        else:
            lab = self._lab.get(f"{DYN}sbody_lbl")
            if lab is not None:
                lab.actor.SetVisibility(False)
        return marked

    def _draw_bodies(self, rows: np.ndarray, pts: np.ndarray, r: np.ndarray, v: np.ndarray, dot_px: int,
                     clusters: Optional[List[dict]] = None) -> None:
        """The truth rows drawn at pts (the view's places): their symbols (or dots) and data boxes; with the
        symbols, the multitracks (user, 29 October 2026): one symbol, one box and their number for each group of
        objects of one identity and class within MULTITRACK_PX of one another on screen."""
        rows, pts = np.asarray(rows, int), np.asarray(pts, float)
        symbols = self.cb_symbols.isChecked()
        if clusters is None:
            clusters = self._frame_clusters(rows, pts)
        self._mt_input = (rows, pts) if self._grouping() else None
        self._mt_sig = self._mt_signature(rows, clusters)
        lone = np.ones(len(rows), bool)
        for c in clusters:
            lone[c["k"]] = False
        tr = self.truth
        self._mt_of = {tr.ids[rows[k]]: c["q"] for c in clusters for k in c["k"]}
        self._mt_click = {MT_SEL + "|".join(tr.ids[rows[k]] for k in c["k"]): c["q"] for c in clusters}
        cq = np.array([c["q"] for c in clusters]).reshape(-1, 3)
        if symbols:
            self._symbols(np.r_[pts[lone], cq], [self._row_symbol(i) for i in rows[lone]] +
                          [symbol_path(c["ident"], c["cls"], multi=True) for c in clusters])
            self._mt_counts(clusters)
        else:
            self._poly(f"{DYN}pts", pts, rgb=self._row_rgb[rows], point_size=dot_px, render_points_as_spheres=True)
        if self.cb_object_labels.isChecked():
            key = (rows[lone].tobytes(), self._mt_sig, self.tg_object_full.isChecked())
            last = getattr(self, "_box_last", None)
            now = time.perf_counter()
            if self._playing and last is not None and last[0] == key and now - last[1] < BOX_TEXT_S:
                texts = last[2]                       # (their places follow at every frame)
            else:
                texts = self._box_texts(rows[lone], r, v) + [self._mt_box(c, rows, r, v) for c in clusters]
                self._box_last = (key, now, texts)
            own = np.r_[rows[lone] == 0, np.zeros(len(cq), bool)]   # (no data box for OWNSHIP: user, 15 Dec 2026)
            self._databox(f"{DYN}labels", np.r_[pts[lone], cq][~own], [x for x, o in zip(texts, own) if not o])

    def _style_bodies(self) -> None:
        """CEL OBJS PART / FULL (user, 13 December 2026): PART, every celestial body as a wire sphere in its colour
        (meridians and parallels every WIRE_STEP_DEG; the body drawn black, both sides, hides the far side in every
        view), the body drawn black, no texture, no lighting; FULL, as built (its texture and lighting given
        back). CEL OBJS off: the central body alone, as built."""
        part = self.cb_bodies.isChecked() and not self.tg_bodies_full.isChecked()
        kept = self.__dict__.setdefault("_body_looks", {})
        parted = self.__dict__.setdefault("_body_parted", set())   # (the bodies styled PART: FULL gives their look back)
        drawn = set()
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        for name, a in list(self.plotter.actors.items()):
            if not (name.startswith("body_") or name.startswith(f"{DYN}sbody_")) or not hasattr(a, "GetProperty") \
                    or "_wire" in name:
                continue
            if name.endswith(("_atm", "_halo", "_limb", "_rings")):
                if a.GetVisibility() and part:
                    a.SetVisibility(False)
                continue
            prop = a.GetProperty()
            if name not in kept:
                kept[name] = (a.GetTexture(), prop.GetLighting(), prop.GetColor(), prop.GetBackfaceCulling())
            tex, lit, col, cull = kept[name]
            if part:
                if a.GetTexture() is not None and a.GetTexture() is not tex:    # (a moon's map put on since it was
                    tex, col = a.GetTexture(), prop.GetColor()                  # kept, _map_on: given back by FULL)
                    kept[name] = (tex, lit, col, cull)
                key = name.split("body_", 1)[1]
                a.SetTexture(None)
                prop.SetLighting(False)
                prop.SetColor(0.0, 0.0, 0.0)
                prop.SetBackfaceCulling(False)                  # (the ship view's placement mirrors the mesh: its
                                                                # near faces were culled, the far wires seen through)
                if a.GetVisibility():
                    wname = f"{DYN}{name.replace(DYN, '')}_wire"
                    if self._draw_wire(wname, a, eye, WIRE_COLORS.get(key, WIRE_MOON if key in MOON_DATA
                                                                       else WIRE_PLANET)):
                        drawn.add(wname)
                parted.add(name)
            elif name in parted or a.GetTexture() is None and tex is not None or prop.GetLighting() != lit:
                a.SetTexture(tex)                     # (FULL: as built, whatever the body: an untextured unlit one
                prop.SetLighting(lit)                 # stayed black after PART before)
                prop.SetColor(*col)
                prop.SetBackfaceCulling(cull)
                parted.discard(name)
            elif a.GetTexture() is not None and a.GetTexture() is not tex:   # (a moon's map put on since: kept)
                kept[name] = (a.GetTexture(), lit, prop.GetColor(), cull)
        for wname in getattr(self, "_wires_drawn", set()) - drawn:      # (a wire not drawn this frame: hidden now)
            e = self._dyn.get(wname)
            if e is not None:
                e[2].SetVisibility(False)
        self._wires_drawn = drawn

    def _draw_wire(self, wname: str, body, eye: np.ndarray, color: str) -> bool:
        """A body's wire sphere a little outside the body's mesh, in the view's coordinates; its far side hidden by the
        body drawn black."""
        mesh_r = self.__dict__.setdefault("_wire_r", {})
        inp = body.GetMapper().GetInput()
        # (keyed by the C++ mesh and its points' time, not id(): the input's Python wrapper may be a temporary whose
        # id() is reused by another body's in the same frame, the Moon's wire drawn at the Earth's radius: the
        # flicker with a brutal zoom, user 13 December 2026)
        key = (inp.GetAddressAsString(inp.GetClassName()), inp.GetPoints().GetMTime())
        if key not in mesh_r:
            if len(mesh_r) > 256:                     # (a key per mesh and points' time: bounded over a session)
                mesh_r.clear()
            mesh_r[key] = float(np.linalg.norm(np.asarray(inp.GetPoints().GetData()), axis=1).max())
        m = body.GetUserMatrix()
        u = np.eye(4) if m is None else np.array([[m.GetElement(r, c) for c in range(4)] for r in range(4)])
        base = getattr(self, "_wire_base", None)
        if base is None:
            step = WIRE_STEP_DEG
            t = np.radians(np.linspace(0.0, 360.0, 145))
            segs = [np.c_[np.cos(t) * np.cos(lo), np.cos(t) * np.sin(lo), np.sin(t)]
                    for lo in np.radians(np.arange(0.0, 180.0, step))]
            segs += [np.c_[np.cos(la) * np.cos(t), np.cos(la) * np.sin(t), np.full_like(t, np.sin(la))]
                     for la in np.radians(np.arange(-90.0 + step, 90.0, step))]
            base = self._wire_base = segs
        c = u[:3, 3]
        lin = u[:3, :3] * (mesh_r[key] * 1.004)
        r_w = float(np.linalg.norm(lin[:, 0]))
        to_eye = eye - c
        if float(np.linalg.norm(to_eye)) <= r_w:
            return False
        pts, lines, n = [], [], 0                     # the whole grid: its far side hidden by the body drawn black
        for seg in base:                              # (depth), whatever the camera does between two frames
            pts.append(seg @ lin.T + c)
            lines.append(np.r_[len(seg), n + np.arange(len(seg))])
            n += len(seg)
        self._poly(wname, np.vstack(pts), lines=np.hstack(lines), color=color, line_width=1, lighting=False)
        return True

    def _show_sky(self) -> None:
        self.sky.set_visible(self._sky_on(), False)
        self._render()

    def _sky_on(self) -> bool:
        """The skybox shown: switched on and a scenario loaded (user, 13 December 2026: none before, the view black
        with WAITING FOR MISSION FILE)."""
        loaded = self.pending is not None or self.sc is not None
        n = getattr(self, "notice", None)
        if n is not None and n.mode == "wait" and loaded:
            n.set("off")
        return self.tg_sky.isChecked() and loaded

    def _bodies_shown(self) -> tuple:
        """The celestial objects of the ship and orbital views (user, 12 December 2026): the reference (central)
        body, the body it turns about, the bodies turning about it, and the Sun; nothing else (TEST_MOON_RV_ATTACK, about the
        Moon: the Moon, the Earth, the Sun)."""
        ref = self.truth.body.name
        if ref == "sun":
            parent, children = None, ("earth",) + tuple(PLANET_NAMES.values())
        elif ref == "moon":
            parent, children = "earth", ()
        elif ref in MOON_DATA:
            parent, children = MOON_DATA[ref]["planet"], ()
        else:                                          # the Earth or a planet: about the Sun, its moons about it
            parent = "sun"
            children = ("moon",) if ref == "earth" else tuple(m for m, d in MOON_DATA.items() if d["planet"] == ref)
        out = [ref] + ([parent] if parent else []) + list(children) + ["sun"]
        return tuple(dict.fromkeys(out))

    def _ship_bodies(self, r_ship: np.ndarray, m_ship: np.ndarray) -> None:
        """The Earth, the Moon and the Sun in the ship view (box "celestial objects", user 29 October 2026), at their
        true directions from the ship, textured and turned as in the global view (body-fixed -> ship frame), at
        their true distance and size."""
        bodies = self._bodies_at()
        self._sbody_args = (r_ship, m_ship)                # (a camera move that makes a dot a sphere: placed again)
        self._sbody_placed = set()                         # the spheres placed at this instant (_planet_marks)
        self._ship_discs = {}                              # key: (centre, radius) as drawn, for the clicks
        mats = {"earth": _earth_matrix(scn.epoch(self.sc), self.t),
                "moon": _moon_matrix(bodies["moon"] - bodies["earth"]), "sun": _sun_matrix(scn.epoch(self.sc), self.t)}
        mats.update({p: _iau_matrix(PLANET_DATA[p], scn.epoch(self.sc), self.t) for p in self._bodies_shown()
                     if p in PLANET_DATA})
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        px = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(self.plotter.ren_win.GetSize()[1], 1)
        pts, names = [], []
        self._planets_drawn = {}
        # (user, 12 December 2026: the other planets' moons left out of the ship and orbital views, always a dot on
        # their planet seen from the ship; the global view keeps them)
        for b in self._bodies_shown():
            rel = bodies[b] - r_ship                                       # km, ICRF axes
            rng = float(np.linalg.norm(rel))
            rad_true = self._body_radius(b)
            if rng <= rad_true:
                continue
            dist, size = rng, rad_true
            centre = (rel / rng) @ m_ship * dist
            self._ship_discs[b] = (centre, size)
            name = f"{DYN}sbody_{b}"
            # (user, 12 December 2026: celestial objects cost 30 fps) a body under PLANET_MARK_PX on screen is a dot
            # (_planet_marks): its place kept, its sphere neither turned nor placed (hidden as unused); the Sun
            # always placed (its limb)
            if b != "sun" and size < PLANET_MARK_PX * px * float(np.linalg.norm(centre - pos)):
                self._planets_drawn[b] = (centre, size)
                pts.append(centre)
                names.append(b.capitalize())
                continue
            self._used.add(name)
            self._sbody_placed.add(b)
            e = self._dyn.get(name)
            if e is None and b in MOON_DATA:
                e = self._dyn[name] = [None, None, self._add_moon_mesh(self.plotter, b, name)]
            if e is None:
                tex = _sun_texture() if b == "sun" else _texture(b)
                col = SUN_COLOR if b == "sun" else PLANET_COLORS.get(b, EARTH_COLOR)
                act = self.plotter.add_mesh(_body_mesh(1.0), texture=tex, smooth_shading=True, culling="back",
                                            color=None if tex is not None else col,
                                            lighting=(b in ("earth", "moon")), ambient=0.12, name=name, render=False)
                e = self._dyn[name] = [None, None, act]
            if b in MOON_DATA:                                             # (two ephemeris calls: a moon wider than
                seen = size >= px * float(np.linalg.norm(centre - pos))    # a pixel only; 41 moons took 9 ms a frame)
                if seen or b not in self._moon_mats:
                    self._moon_mats[b] = self._moon_matrix_of(b, False)
                mats[b] = self._moon_mats[b]
            u = np.eye(4)
            shape = _shape_mesh(b) is not None                          # (a shape model: in km already)
            u[:3, :3] = (1.0 if shape else size) * (m_ship.T @ mats[b])
            u[:3, 3] = centre
            _set_user_matrix(e[2], u)
            e[2].SetVisibility(True)
            if b == "earth":                                               # the atmosphere's halo at the limb
                self._used.add(name + "_atm")
                h = self._dyn.get(name + "_atm")
                if h is None:
                    h = self._dyn[name + "_atm"] = [None, None, _add_atmosphere(self.plotter, name + "_atm")]
                ua = np.eye(4)
                ua[:3, :3], ua[:3, 3] = size * np.eye(3), centre
                _set_user_matrix(h[2], ua)
                h[2].SetVisibility(True)
            self._planets_drawn[b] = (centre, size)                         # a dot when too small (_planet_marks)
            if b in PLANET_DATA:
                if b == "saturn":
                    self._used.add(f"{DYN}sbody_saturn_rings")
                    h = self._dyn.get(f"{DYN}sbody_saturn_rings")
                    if h is None:
                        tex = _rings_texture()
                        h = self._dyn[f"{DYN}sbody_saturn_rings"] = [None, None, self.plotter.add_mesh(
                            _rings_mesh(), texture=tex, color=None if tex is not None else PLANET_COLORS["saturn"],
                            lighting=False, name=f"{DYN}sbody_saturn_rings", render=False)]
                    ur = np.eye(4)
                    ur[:3, :3], ur[:3, 3] = m_ship.T @ mats[b], centre
                    _set_user_matrix(h[2], ur)
                    h[2].SetVisibility(True)              # (hidden by PART or as a dot before: shown again)
            if b == "sun":                                                 # its halo, at its true size too
                self._used.add(name + "_halo")
                h = self._dyn.get(name + "_halo")
                if h is None:
                    h = self._dyn[name + "_halo"] = [None, None, _add_sun_halo(self.plotter, name + "_halo")]
                _place_halo(self.plotter, h[2], centre, size)
                self._used.add(name + "_limb")
                lb = self._dyn.get(name + "_limb")
                if lb is None:
                    lb = self._dyn[name + "_limb"] = [None, None, _add_sun_limb(self.plotter, name + "_limb")]
                lb[2].SetVisibility(True)
                self._limbs = [(lb[2], centre, size)]
                _place_limb(self.plotter, lb[2], centre, size)
                h[2].SetVisibility(True)
            pts.append(centre)
            names.append(b.capitalize())
        self._sbody_names = list(zip(pts, names))      # (named by _planet_marks, at each camera change too)
        return self._planet_marks()
