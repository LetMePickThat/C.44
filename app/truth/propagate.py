#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROPAGATE -- the truth of a global scenario (roadmap step 6.2, pass S2; framing P1-P12 validated by the user on
28 October 2026). Every body of the scenario, the ship included, is integrated together in the inertial frame of the
central body (ICRF axes, km, km/s, s):
  - forces: two bodies + J2 about the body's pole (Earth: the ICRF Z axis, precession left out; Moon: the IAU pole),
    no drag (C1); plus the attraction of the other bodies (user, 29 October 2026, O1-O5: every body orbits its
    reference and pulls the objects): the Sun and the Moon around the Earth, the Sun and the Earth around the Moon,
    the differential term mu_b [(r_b - r) / |r_b - r|^3 - r_b / |r_b|^3] of a frame centred on the central body
    (and the planets, Mercury to Pluto, with sim.planets_gravity, and the major moons, [sim.moons], with
    sim.moons_gravity, user 29 October 2026),
    body positions from truth/ephemeris.py on a THIRD_BODY_STEP_S grid, cubic between its points; off with
    sim.third_body = false;
  - RK4 at the fixed step meta.step_s, a step split only at the exact time of an event (impulse, burn start or end,
    appearance, PN start at a given time) (C2);
  - manoeuvres (C3-C5): impulse (dv at t_s), burn (constant acceleration over its duration), in the object's own rtn
    frame (X radial, Y along track, Z = r x v, step 3.0), its pnr frame (X prograde along v, Y normal along r x v,
    Z radial in the orbit's plane, X x Y; the manoeuvre node's axes, user 29 October 2026) or in inertial axes; Singer (Gauss-Markov acceleration per
    inertial axis, exact discretisation, the class's a_max and maneuver_tau with the Singer intensity of
    radar/track/trackmodel without the filter's floor; seed meta.seed + row); proportional navigation toward the ship,
    a = N Vc (Omega x LOS), normal to the line of sight, bounded by the class's accel_max_mps2, from t_s or from the
    first step within start_range_km, until the range opens again (the miss distance is the closest approach over the
    step, relative motion linear within it), then ballistic;
  - an absolute state is given at the scenario epoch and propagated from t = 0, the object existing from t_appear_s;
    a relative state is resolved at t_appear_s from the ship (frame "ship": the ship's attitude at that step); a group
    draws its n objects around its reference at t_appear_s (isotropic Gaussian, seeded);
  - attitudes flown by waypoints (pass S3a, truth/attitude.py): the ownship and the SHIP / RV objects that have an
    "attitude" list, advanced at every step and recorded at every step (attitude() interpolates by SLERP);
  - standalone RVs (class RV, not launched, no waypoints; step D1 of RV_flight_specification.md): attitude type
    thrust in rv_m / rv_w (nose toward the commanded acceleration, burns + PN + Singer, from
    rv_launch.thrust_min_mps2, else the seeker on its pn target, else held; RV agility), recorded in Truth; their
    paths unchanged (fast.thrust_attitude_all);
  - RVs launched by the ship or a SHIP object (phase 6, Documentation/truth/RV_flight_specification.md; step C1): one
    row each, after every object and group member, in the order of scenario.launched_rvs (the rows before them keep
    their ranks: a scenario without launches gives the same results); an RV appears at its launch time t_s +
    rv_launch.salvo_offset_s (16 per 0.5 s), the ownship's in a cell of the block chosen at that instant (auto: the
    target's side, the sign of its ship-frame y; a full block hands over to the other), placed at the cell on the
    ship's attitude, an enemy ship's at rv_launch.enemy_launch_radius_m from its hull axis at mid-length, on the
    target's side; ejected (C2, C4-C5) at the launcher's velocity + w x r (its rotation) + eject_speed_mps along the
    cell normal (NISO: ship +-Y; enemy: the outward radial), its nose along that normal (rv_nose), its rotation the
    launcher's; then (C3) its attitude (rv_m, rv_w) slews from the ejection toward the predicted intercept point
    (target at constant velocity, |dr + dv tau| = V tau with V the motor's delta-v left; none: the target itself),
    bounded by its agility (slew_rate_dps, slew_accel_dps2, sim/fast.slew); the main motor ignites
    rv_launch.ignition_delay_s after the launch and thrusts motor_accel_mps2 along the real nose (mean of the nose
    at the two ends of the sub-step) until motor_dv_mps is spent; the end of the pitch-over is the first error
    below attitude.REACHED_TOL_DEG; while an RV under thrust is turning the steps are cut at turn_step_s; (C4) from
    the end of the pitch-over the proportional navigation (sim.pn_n, the PN start / miss / end machinery of the
    other guided rows, with a zero bound so that it adds nothing) gives the command a_c, realised by the motor along
    the real nose and the DACS normal to it (point C1: below 25 g the motor surplus along the line of sight, the nose
    on the 25 g resultant; 25 to 79.06 g exact, the nose in the plane (a_c, line of sight) with its projection on a_c
    = 25 g; above, saturated), the DACS spending at most dacs_dv - dacs_reserve during the burn (then the motor
    alone, a_c clipped to 25 g), after burn-out the nose on the target and the DACS alone (75 g, the rest of the
    budget); the RV's acceleration decided at the start of each sub-step and held over it; once the range opens
    (PN end) DACS off, attitude frozen, ballistic;
  - RV-2 (user, 17 December 2026: RVs on targets of every information source): a launched RV's target may be a
    supplied state (its launch's source "track"; RV-3 feeds it from the radar's data link): the guidance reads a
    target state given at each sub-step start (LiveSim.set_target_supply, held over the sub-step, extrapolated between
    updates by the supplier), the truth targets unchanged (their states copies of x: bit-equal); an RV waits, nose
    held, while its supplied target is unknown at t.
  - an object below the body's mean radius is marked impacted and stops; the ship below it (its own manoeuvres,
    user 29 October 2026: the radar is lost) ends the run there, its last record at the impact (Truth.t_s ends
    before meta.duration_s; nothing spawns after it).
The truth is recorded every sim.log_step_s (the playback interpolates with a cubic on position and velocity); the
.npz journal is pass S4 (D6).
"""
from __future__ import annotations

import copy
from functools import lru_cache
import math
import zlib
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from radar.rf import frames
from radar.rf import radar_model as rm
from radar.track import trackmodel as tm
from infra.params import P

from . import attitude as att
from . import fast
from . import rv_launch as kl
from . import rv_pointing as kpt
from . import ephemeris as eph
from . import scenario as scn

LOG_STEP_S = float(P.get("sim.log_step_s"))      # P4: recording interval of the truth
CHECKPOINT_S = float(P.get("sim.checkpoint_s"))  # L2: a full state of the fleet kept at every this (user)
RECORD_CHUNK_S = float(P.get("sim.record_chunk_s"))   # DW-1 (G3): the record's first capacity, doubled when full
SHIP_MANOEUVRE_CLASS = str(P.get("sim.ship_manoeuvre_class"))   # the ship's pn / singer: this class's bounds
SHIP_MANEUVER_TAU_S = float(P.get("sim.ship_maneuver_tau_s"))   # ... and this Singer time constant
THIRD_BODY = bool(P.get("sim.third_body"))       # O4: attraction of the other bodies
PLANETS_GRAVITY = bool(P.get("sim.planets_gravity"))   # ... the planets' too (user, 29 October 2026)
MOONS_GRAVITY = bool(P.get("sim.moons_gravity"))       # ... and the major moons' (user, 29 October 2026)
SUN_MU = float(P.get("sim.sun_mu_km3_s2"))       # O2
# (optimisation pass, 22 December 2026, MODEL_VERSION 6.74.0) a body whose differential attraction over the extent
# stays under the threshold is left out of the run (ThirdBodies); threshold 0: every body, as before
THIRD_MIN_ACCEL_KMPS2 = 1e-3 * float(P.get("sim.third_body_min_accel_mps2"))
THIRD_EXTENT_KM = float(P.get("sim.third_body_extent_km"))
THIRD_ACCEL_SAFETY = 2.0                         # ... the bound doubled: the body's distance read at the epoch only
PARALLEL_MIN_ROWS = int(P.get("sim.parallel_min_rows"))   # C2: gravity on all the cores from this many rows
_NO_BODIES, _NO_MU = np.zeros((0, 3)), np.zeros(0)  # no other body (sim.third_body false)
_NO_EXTRA = np.zeros((0, 3))                          # no acceleration held over the step (fast.rk4_step)
_NO_TGS = np.zeros((0, 6))                            # no supplied target state (fast.rk4_step, RV-2)
_NO_GRID = np.zeros((4, 0, 3))                       # ... their grid (fast.coast_path)
BURN_SUBSTEPS = 20                                 # manoeuvre node preview: a burn in this many RK4 steps at least
SEED_SINGER, SEED_GROUP = 0, 1                     # L3: the generators named [seed, this, crc32(row id)]
SEED_RV_DISPERSION = 2                             # the launch dispersion of a launched RV (rv_launch.N_DRAWS)


def row_seed(seed: int, kind: int, oid: str) -> list:
    """The seed of a row's generator by its name, not its rank (fork RADARv6_RS, user 8 November 2026: adding or
    removing an object leaves the other rows' draws as they were)."""
    return [int(seed), int(kind), zlib.crc32(oid.encode("utf-8"))]


THIRD_BODY_STEP_S = 60.0                         # O3: grid of the body positions (cubic between: error << 1 m)


_VIEW_THIRD: Dict[tuple, "ThirdBodies"] = {}


def view_third_bodies(central: str, epoch, span_s: float) -> "ThirdBodies":
    """The other bodies' grid for the views (free falls, the manoeuvre node's path), kept per central body and epoch
    and grown only when a longer span is asked (fork RADARv6_RS, 8 November 2026: built again at each previewed run,
    0.25 s of a node drag's 0.4 s). Not for the propagation itself, whose grid follows its own duration."""
    key = (central, str(epoch))
    got = _VIEW_THIRD.get(key)
    if got is None or got.span_s < span_s:
        if len(_VIEW_THIRD) > 4:
            _VIEW_THIRD.clear()
        got = _VIEW_THIRD[key] = ThirdBodies(central, epoch, span_s)
    return got


class ThirdBodies:
    """The other bodies seen from the central body over a run: positions on a grid, cubic (4-point Lagrange)
    between its points, and their differential attraction on positions r (O1)."""

    def __init__(self, central: str, epoch, duration_s: float):
        # DW-5 (F3, user 16 December 2026): duration_s math.inf (a play without an end date): the grid covers
        # sim.record_chunk_s at first and doubles its points each time a read goes past them (cover); each point is
        # computed on its own, so a grown grid holds the same bits as one sized for the whole run
        # every body but the central one (user, 30 October 2026: any body can be the central one): the Earth, the
        # Moon, the Sun, then the planets (sim.planets_gravity) and the major moons (sim.moons_gravity)
        b = scn.bodies()
        names = [x for x in ("earth", "moon", "sun") if x != central]
        names += [x for x in eph.PLANETS if PLANETS_GRAVITY and x != central]
        names += [x for x in eph.MOON_NAMES if MOONS_GRAVITY and x != central]
        mu = [SUN_MU if x == "sun" else float(b[x]["mu_km3_s2"]) for x in names]
        self.all_names = tuple(names)                    # (every body considered; names: those kept)
        if THIRD_MIN_ACCEL_KMPS2 > 0.0 and names:
            # the tide of a body of constant mu at distance d over an extent D around the central body is at most
            # about 2 mu D / d^3: under the threshold, the body is left out (near Jupiter its moons stay, around the
            # Moon they go: 41 moons and 8 planets cost a square root and a division per row and RK4 stage each)
            d = np.linalg.norm(self._at(names, central, epoch, 0.0), axis=1)
            tide = THIRD_ACCEL_SAFETY * 2.0 * np.asarray(mu) * THIRD_EXTENT_KM / np.maximum(d, 1e-9) ** 3
            keep = tide >= THIRD_MIN_ACCEL_KMPS2
            self.tide_kmps2 = dict(zip(names, (float(a) for a in tide)))
            names = [x for x, k in zip(names, keep) if k]
            mu = [m for m, k in zip(mu, keep) if k]
        self.names = tuple(names)
        self.mu = np.array(mu, float)
        self.t0 = -THIRD_BODY_STEP_S
        self.central, self.epoch = central, epoch
        span = float(duration_s) if math.isfinite(duration_s) else RECORD_CHUNK_S
        n = int(math.ceil(span / THIRD_BODY_STEP_S)) + 4
        self.pos = np.empty((0, len(names), 3))
        self._grow(n)
        self.span_s = float(duration_s)
        self._cache: Dict[float, np.ndarray] = {}          # the few instants of the current step (RK4 stages)

    @staticmethod
    def _at(names, central: str, epoch, t: float) -> np.ndarray:
        """(len(names), 3) the bodies' positions from the central body at t (km, ICRF axes): one grid point."""
        T = eph.centuries_tt(epoch, float(t))
        at = {"earth": np.zeros(3), "sun": eph.sun_icrf_km(T)}           # geocentric, then from the central body
        for x in list(names) + [central]:
            if x not in at:
                if x in eph._MOONS and eph._MOONS[x]["planet"] not in at:
                    at[eph._MOONS[x]["planet"]] = eph.planet_icrf_km(eph._MOONS[x]["planet"], T)
                at[x] = (at[eph._MOONS[x]["planet"]] + eph.satellite_planetocentric_km(x, T)
                         if x in eph._MOONS else eph.body_icrf_km(x, T))
        centre = at[central]
        return np.array([at[x] for x in names]).reshape(len(names), 3) - centre

    def _grow(self, n: int) -> None:
        """The grid's points up to n (those already there kept as they are)."""
        n0, names, central, epoch = len(self.pos), self.names, self.central, self.epoch
        ts = self.t0 + THIRD_BODY_STEP_S * np.arange(n0, n)
        pos = np.empty((n, len(names), 3))
        pos[:n0] = self.pos
        for k, t in enumerate(ts, n0):
            pos[k] = self._at(names, central, epoch, float(t))
        self.pos = pos
        self.t_cover = THIRD_BODY_STEP_S * (n - 3)       # (a read at t < t_cover finds its four points)

    def cover(self, t: float) -> None:
        """DW-5 (F3): the grid grown, its points doubled as often as needed, until a read at t finds its points."""
        if t < self.t_cover:
            return
        n = len(self.pos)
        while THIRD_BODY_STEP_S * (n - 3) <= t:
            n *= 2
        self._grow(n)

    def positions(self, t: float) -> np.ndarray:
        """(2, 3) positions (km) of the other bodies at t, from the central body (computed once per instant: the
        RK4 stages share t0 + h / 2, and t0 + h is the next step's t0)."""
        got = self._cache.get(t)
        if got is not None:
            return got
        if t >= self.t_cover:
            self.cover(t)
        if len(self._cache) > 8:
            self._cache.clear()
        x = (t - self.t0) / THIRD_BODY_STEP_S
        k = int(np.clip(math.floor(x), 1, len(self.pos) - 3))
        u = x - k
        w = np.array([-u * (u - 1.0) * (u - 2.0) / 6.0, (u + 1.0) * (u - 1.0) * (u - 2.0) / 2.0,
                      -(u + 1.0) * u * (u - 2.0) / 2.0, (u + 1.0) * u * (u - 1.0) / 6.0])
        out = np.einsum("k,kij->ij", w, self.pos[k - 1:k + 3])
        self._cache[t] = out
        return out

    def positions3(self, t0: float, h: float) -> np.ndarray:
        """(3, n, 3): positions(t0), positions(t0 + h / 2), positions(t0 + h); compiled in one call when numba runs
        (P1, user 8 November 2026: the same bits, 1.1 s of the 4.4 s of the Jupiter scenario went through here)."""
        if t0 + h >= self.t_cover:
            self.cover(t0 + h)
        if not fast.USE_NUMBA:
            return np.stack([self.positions(t0), self.positions(t0 + 0.5 * h), self.positions(t0 + h)])
        out = np.empty((3,) + self.pos.shape[1:])
        fast.grid_at3(self.pos, self.t0, THIRD_BODY_STEP_S, float(t0), float(h), out)
        return out

    def accel(self, r: np.ndarray, t: float) -> np.ndarray:
        """Differential attraction (km/s2) of the other bodies on positions r (n, 3) at t."""
        a = np.zeros_like(r)
        for mu, rb in zip(self.mu, self.positions(t)):
            d = rb - r
            dn = np.linalg.norm(d, axis=1)
            a += mu * (d / (dn ** 3)[:, None] - rb / float(np.linalg.norm(rb)) ** 3)
        return a

@dataclass
class Body:
    """The central body: mu (km3/s2), J2, equatorial and mean radii (km), unit pole (ICRF)."""
    name: str
    mu: float
    j2: float
    r_eq_km: float
    radius_km: float
    pole: np.ndarray

    @classmethod
    def of(cls, name: str) -> "Body":
        b = scn.bodies()[name]
        return cls(name, float(b["mu_km3_s2"]), float(b["j2"]), float(b["r_eq_km"]), float(b["radius_km"]),
                   frames.unit(float(b["pole_ra_deg"]), float(b["pole_dec_deg"])))

    def equator(self) -> np.ndarray:
        """Columns: its equatorial axes in ICRF (scn.equator_axes)."""
        return scn.equator_axes(self.name)

    def accel(self, r: np.ndarray) -> np.ndarray:
        """Two-body + J2 acceleration (km/s2) of positions r (n, 3)."""
        rn2 = np.einsum("ij,ij->i", r, r)
        rn = np.sqrt(rn2)
        a = -self.mu * r / (rn2 * rn)[:, None]
        if self.j2:
            z = r @ self.pole
            k = 1.5 * self.j2 * self.mu * self.r_eq_km ** 2 / (rn2 * rn2 * rn)
            a -= k[:, None] * ((1.0 - 5.0 * z * z / rn2)[:, None] * r + 2.0 * z[:, None] * self.pole)
        return a


def coast(body: Body, third: Optional[ThirdBodies], r: np.ndarray, v: np.ndarray, t0: float, duration_s: float,
          n_steps: int) -> np.ndarray:
    """Free fall of the states r, v (n, 3) at t0 over duration_s (user, 29 October 2026: the orbital velocity vector
    of the 3D views, the way the body would fly under the local gravity alone): the gravity of the run (two-body,
    J2, the other bodies when given), no burn, no guidance, no Singer acceleration; RK4 in n_steps equal steps.
    Positions (n_steps + 1, n, 3), NaN from where a path meets the central body's surface (and for NaN states)."""
    acc = _gravity(body, third)
    ok = np.isfinite(r[:, 0]) & np.isfinite(v[:, 0])
    out = np.full((n_steps + 1, len(r), 3), np.nan)
    if not ok.any():
        return out
    x, u = r[ok].astype(float), v[ok].astype(float)
    out[0, ok] = x
    h = duration_s / max(n_steps, 1)
    for k in range(n_steps):
        t = t0 + k * h
        k1v, k1a = u, acc(t, x)
        k2v, k2a = u + 0.5 * h * k1a, acc(t + 0.5 * h, x + 0.5 * h * k1v)
        k3v, k3a = u + 0.5 * h * k2a, acc(t + 0.5 * h, x + 0.5 * h * k2v)
        k4v, k4a = u + h * k3a, acc(t + h, x + h * k3v)
        x = x + h / 6.0 * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        u = u + h / 6.0 * (k1a + 2.0 * k2a + 2.0 * k3a + k4a)
        out[k + 1, ok] = x
    below = np.linalg.norm(out, axis=2) < body.radius_km                  # under the surface (NaN: False)
    out[np.maximum.accumulate(below, axis=0)] = np.nan
    return out


def _gravity(body: Body, third: Optional[ThirdBodies]) -> Callable[[float, np.ndarray], np.ndarray]:
    """The run's gravity (two bodies, J2, the other bodies when given) on positions (n, 3) at t, km/s2."""
    def acc(t: float, rr: np.ndarray) -> np.ndarray:
        if fast.USE_NUMBA:
            tpos, tmu = (third.positions(t), third.mu) if third is not None else (_NO_BODIES, _NO_MU)
            return fast.gravity(np.ascontiguousarray(rr), np.zeros_like(rr), body.mu, float(body.j2), body.r_eq_km,
                                body.pole, tpos, tmu)
        a = body.accel(rr)
        return a + third.accel(rr, t) if third is not None else a
    return acc


def preview_path(body: Body, third: Optional[ThirdBodies], r0: np.ndarray, v0: np.ndarray, t0: float, t1: float,
                 manoeuvres: List[dict], step_s: float):
    """One body from its state r0, v0 (3,) at t0 to t1 under the run's gravity with its own impulses and burns (the
    manoeuvre node's real-time preview, user 29 October 2026: no PN, no Singer, no other body's influence; the full
    propagation follows): RK4 at step_s, split at every manoeuvre time, a burn in BURN_SUBSTEPS steps at least.
    Returns (t (k,), r (k, 3), v (k, 3), pre): pre[j] the state (r, v) just before manoeuvre j (impulse: at t_s,
    burn: at its start), None when it falls outside [t0, t1] or after the surface is met; the path stops at the
    central body's surface."""
    acc = _gravity(body, third)
    ms = [m for m in manoeuvres if m.get("type") in ("impulse", "burn")]
    mine = {id(m) for m in ms}                             # (by identity: two manoeuvres may be equal)
    burns = [(float(m["t_s"]), float(m["t_s"]) + float(m["duration_s"]), m) for m in ms if m["type"] == "burn"]
    ev = {t0, t1}
    for m in ms:
        ev.add(float(m["t_s"]))
        if m["type"] == "burn":
            ev.add(float(m["t_s"]) + float(m["duration_s"]))
    ev = sorted(t for t in ev if t0 <= t <= t1)
    pre: List[Optional[tuple]] = [None] * len(manoeuvres)
    x, u = np.asarray(r0, float).copy(), np.asarray(v0, float).copy()
    ts, rs, vs = [t0], [x.copy()], [u.copy()]
    axes = body.equator()

    def force(t: float, rr: np.ndarray, vv: np.ndarray, run) -> np.ndarray:
        a = acc(t, rr[None])[0]
        for m in run:
            a = a + frame_matrix(m["frame"], rr, vv, axes) @ (1e-3 * np.asarray(m["accel_mps2"], float))
        return a

    for a, b in zip(ev[:-1], ev[1:]):
        for j, m in enumerate(manoeuvres):                   # the manoeuvres at a: their state before, the impulses
            if id(m) in mine and abs(float(m["t_s"]) - a) < 1e-9:
                pre[j] = (x.copy(), u.copy())
                if m["type"] == "impulse":
                    u = u + frame_matrix(m["frame"], x, u, axes) @ (1e-3 * np.asarray(m["dv_mps"], float))
        running = [(b0, b1, m) for b0, b1, m in burns if b0 - 1e-9 <= a < b1 - 1e-9]
        run = [m for _b0, _b1, m in running]
        h = step_s if not run else min(step_s, min(b1 - b0 for b0, b1, _m in running) / BURN_SUBSTEPS)
        n = max(1, int(math.ceil((b - a) / max(h, 1e-9) - 1e-9)))
        h = (b - a) / n
        if fast.USE_NUMBA and not run:                       # a free fall: compiled (8 November 2026)
            o_r, o_v = np.empty((n, 3)), np.empty((n, 3))
            grid, g_t0, g_step, tmu = ((third.pos, third.t0, THIRD_BODY_STEP_S, third.mu) if third is not None
                                       else (_NO_GRID, 0.0, 1.0, _NO_MU))
            done = fast.coast_path(x, u, a, h, n, grid, g_t0, g_step, tmu, body.mu, float(body.j2), body.r_eq_km,
                                   body.pole, body.radius_km, o_r, o_v)
            ts.extend(a + h * np.arange(1, done + 1))
            rs.extend(o_r[:done])
            vs.extend(o_v[:done])
            x, u = o_r[done - 1].copy(), o_v[done - 1].copy()
            if done < n:                                     # met the surface: the path stops there
                return np.array(ts), np.array(rs), np.array(vs), pre
            continue
        for k in range(n):
            t = a + k * h
            k1v, k1a = u, force(t, x, u, run)
            k2v, k2a = u + 0.5 * h * k1a, force(t + 0.5 * h, x + 0.5 * h * k1v, u + 0.5 * h * k1a, run)
            k3v, k3a = u + 0.5 * h * k2a, force(t + 0.5 * h, x + 0.5 * h * k2v, u + 0.5 * h * k2a, run)
            k4v, k4a = u + h * k3a, force(t + h, x + h * k3v, u + h * k3a, run)
            x = x + h / 6.0 * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
            u = u + h / 6.0 * (k1a + 2.0 * k2a + 2.0 * k3a + k4a)
            ts.append(t + h)
            rs.append(x.copy())
            vs.append(u.copy())
            if float(np.linalg.norm(x)) < body.radius_km:   # met the surface: the path stops there
                return np.array(ts), np.array(rs), np.array(vs), pre
    for j, m in enumerate(manoeuvres):                       # a manoeuvre at t1 exactly
        if id(m) in mine and pre[j] is None and abs(float(m["t_s"]) - t1) < 1e-9:
            pre[j] = (x.copy(), u.copy())
    return np.array(ts), np.array(rs), np.array(vs), pre


def elements_to_state(o: dict, mu: float) -> Tuple[np.ndarray, np.ndarray]:
    """(r km, v km/s) of Keplerian elements a, e, i, raan, argp, nu (closed orbit), in the axes they are given in."""
    a, e = float(o["a_km"]), float(o["e"])
    i, W, w, nu = (math.radians(float(o[k])) for k in ("i_deg", "raan_deg", "argp_deg", "nu_deg"))
    p = a * (1.0 - e * e)
    r_pf = p / (1.0 + e * math.cos(nu)) * np.array([math.cos(nu), math.sin(nu), 0.0])
    v_pf = math.sqrt(mu / p) * np.array([-math.sin(nu), e + math.cos(nu), 0.0])
    cW, sW, ci, si, cw, sw = math.cos(W), math.sin(W), math.cos(i), math.sin(i), math.cos(w), math.sin(w)
    m = np.array([[cW * cw - sW * sw * ci, -cW * sw - sW * cw * ci, sW * si],
                  [sW * cw + cW * sw * ci, -sW * sw + cW * cw * ci, -cW * si],
                  [sw * si, cw * si, ci]])
    return m @ r_pf, m @ v_pf


def state_to_elements(r: np.ndarray, v: np.ndarray, mu: float) -> dict:
    """The Keplerian elements of a state, in the axes of r and v: elements_to_state's inverse, angles in [0, 360) deg. A
    circular orbit counts its anomaly from the node (argp 0), an equatorial one its node from +X (raan 0)."""
    r, v = np.asarray(r, float), np.asarray(v, float)
    rn, h = float(np.linalg.norm(r)), np.cross(r, v)
    hn = float(np.linalg.norm(h))
    ev = ((v @ v - mu / rn) * r - (r @ v) * v) / mu
    e = float(np.linalg.norm(ev))
    n = np.array([-h[1], h[0], 0.0])
    nn = float(np.linalg.norm(n))
    node = n / nn if nn > 1e-9 * hn else np.array([1.0, 0.0, 0.0])
    side = np.cross(h / hn, node)
    if e > 1e-9:
        w = math.atan2(float(ev @ side), float(ev @ node))
        nu = math.atan2(float(r @ np.cross(h / hn, ev / e)), float(r @ ev / e))
    else:
        w, nu = 0.0, math.atan2(float(r @ side), float(r @ node))
    return {"type": "elements", "a_km": 1.0 / (2.0 / rn - (v @ v) / mu), "e": e,
            "i_deg": math.degrees(math.atan2(math.hypot(h[0], h[1]), h[2])),
            "raan_deg": math.degrees(math.atan2(node[1], node[0])) % 360.0, "argp_deg": math.degrees(w) % 360.0,
            "nu_deg": math.degrees(nu) % 360.0}


def pnr_matrix(r: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Columns X prograde (along v), Y normal (r x v), Z = X x Y radial (in the orbit's plane, outward, normal to v):
    the manoeuvre node's axes (user, 29 October 2026); v_icrf = M v_pnr; r, v (3,) or (n, 3)."""
    x = v / np.linalg.norm(v, axis=-1, keepdims=True)
    y = np.cross(r, v)
    y = y / np.linalg.norm(y, axis=-1, keepdims=True)
    z = np.cross(x, y)
    return np.stack([x, y, z], axis=-1)


def frame_matrix(frame: str, r: np.ndarray, v: np.ndarray, axes: np.ndarray) -> np.ndarray:
    """The matrix of a manoeuvre frame ("rtn", "pnr", "inertial": the central body's equatorial axes, axes, Body.equator)
    at the state r, v (3,) or (n, 3): v_icrf = M v."""
    if frame == "rtn":
        return rtn_matrix(r, v)
    if frame == "pnr":
        return pnr_matrix(r, v)
    return np.broadcast_to(axes, np.shape(r)[:-1] + (3, 3)).copy()


def rtn_matrix(r: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Columns X radial, Y = Z x X, Z = r x v (step 3.0): v_icrf = M v_rtn; r, v (3,) or (n, 3) -> (3, 3) or (n, 3, 3)."""
    x = r / np.linalg.norm(r, axis=-1, keepdims=True)
    z = np.cross(r, v)
    z = z / np.linalg.norm(z, axis=-1, keepdims=True)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=-1)


AHEAD_MODE = "raise"           # RTT-1 task 6 (user, 15 December 2026): a read of an incomplete truth (a stream's) at or
                               # past its last record: "raise" (TruthAhead), "clamp" (bounded just before the last
                               # record, one message per run: the play goes on)


class TruthAhead(RuntimeError):
    """A read of an incomplete truth (the record of a stream) past its last record (the interpolation would
    extrapolate), or at it for a read over the step that starts there (the ship's rate)."""


_AHEAD_SAID: set = set()


def _ahead(truth: "Truth", t: float, lim: float) -> float:
    if AHEAD_MODE == "clamp":
        if id(truth.t_s) not in _AHEAD_SAID:
            _AHEAD_SAID.add(id(truth.t_s))
            import logging
            logging.getLogger(__name__).warning("truth read at t = %.3f s past its record (last %.3f s): bounded",
                                                t, lim)
        return lim - 1e-6
    raise TruthAhead(f"truth read at t = {t:.3f} s: the record ends at {lim:.3f} s (incomplete: the next record is "
                     f"needed to interpolate)")


@dataclass
class Truth:
    """The propagated scenario: per row (0 = ship, then the objects, then the group members in order) its id, class,
    recorded states (t_s (n_log,), r_km and v_kms (n_log, n_rows, 3), NaN when the row does not exist), its appearance
    time, impact time, PN start and miss distance (NaN when none). Attitudes flown by waypoints, then those of the
    launched RVs (step D1, Q1: their attitude rv_m, nose = body Z): att_ids (the rows),
    att_q (n_att_t, n_att, 4) body -> ICRF quaternions at the instants att_t_s (those of the record, sim.log_step_s,
    user 29 October 2026: memory with many objects flying waypoints; NaN before the body exists),
    att_events (slews not finished, holds lost, targets missing). rv: the record of each launched RV (step C5,
    point C7 of Documentation/truth/RV_flight_specification.md), by its id, as known at the time of the record: launcher,
    target, block and cell (NISO), launch_time_s, ignition_time_s, pitchover_end_time_s, motor_end_time_s (None until
    reached), motor_dv_used_mps, dacs_dv_used_mps, dacs_budget_empty, miss_distance_m (= miss_km x 1000, None before
    the guidance), pn_done (the guidance ended: the range opens), self_destruct_time_s. att_jit (n_att, 3, m, 3): the pointing jitter terms of each attitude column (section 9 of
    Documentation/truth/RV_flight_specification.md: an RV's, zero amplitudes otherwise; empty: none), applied where the
    attitude is read (attitude(), geometry), not to the flight."""
    body: Body
    ids: List[str]
    classes: List[str]
    t_s: np.ndarray
    r_km: np.ndarray
    v_kms: np.ndarray
    t_appear_s: np.ndarray
    t_impact_s: np.ndarray
    t_pn_start_s: np.ndarray
    miss_km: np.ndarray
    group_of: List[Optional[str]] = field(default_factory=list)
    att_ids: List[str] = field(default_factory=list)
    att_t_s: np.ndarray = field(default_factory=lambda: np.zeros(0))
    att_q: np.ndarray = field(default_factory=lambda: np.zeros((0, 0, 4)))
    att_events: List[dict] = field(default_factory=list)
    rv: Dict[str, dict] = field(default_factory=dict)
    att_jit: np.ndarray = field(default_factory=lambda: np.zeros((0, 3, 0, 3)))
    complete: bool = True          # False: a stream's record so far (RTT-1): readable up to its last record (states,
                                   # attitudes), strictly before it for a read over the step that starts at t (rates)

    def readable(self, t: float, step: bool = False) -> float:
        """t, when the record can be read there: complete, or t at most the last record (step: strictly before it,
        a read over the step that starts at t); else TruthAhead or bounded (AHEAD_MODE)."""
        if self.complete:
            return t
        lim = float(self.t_s[-1])
        if t < lim - 1e-9 or (not step and t <= lim + 1e-9):
            return t
        return _ahead(self, float(t), lim)

    def readable_many(self, ts: np.ndarray) -> np.ndarray:
        """readable() for instants ts (an array, point reads)."""
        if self.complete or not len(ts):
            return ts
        lim = float(self.t_s[-1])
        top = float(np.max(ts))
        if top <= lim + 1e-9:
            return ts
        return np.minimum(ts, _ahead(self, top, lim))

    def attitude(self, oid: str, t_s: float) -> Optional[np.ndarray]:
        """Body -> ICRF matrix of a body flying waypoints, or of a launched RV, at t_s (SLERP between steps), with
        its pointing jitter (an RV, att_jit); None before it exists."""
        j = self.att_ids.index(oid)
        t_s = self.readable(t_s)
        t = self.att_t_s
        k = int(np.clip(np.searchsorted(t, t_s, side="right") - 1, 0, len(t) - 2))
        q0, q1 = self.att_q[k, j], self.att_q[k + 1, j]
        if (not self.complete and k + 2 == len(t) and t_s >= t[k + 1] - 1e-9 and np.isfinite(q1).all()
                and not np.isfinite(q0).all()):
            q0 = q1                                   # (a stream's last record, a body that appears there: its value,
                                                      # as the whole record reads it from that record and the next)
        if not (np.isfinite(q0).all() and np.isfinite(q1).all()):
            return None
        u = float(np.clip((t_s - t[k]) / (t[k + 1] - t[k]), 0.0, 1.0))
        q = att.slerp(q0, q1, u)
        if j < len(self.att_jit) and self.att_jit[j, :, :, 0].any():
            q = kpt.apply(np.asarray(q, float), kpt.quats(self.att_jit[j], np.array(float(t_s))))
        return frames.quat_to_matrix(q)

    def exists(self) -> np.ndarray:
        return np.isfinite(self.r_km[..., 0])

    def row(self, oid: str) -> int:
        return self.ids.index(oid)


def _nose_goal(m: np.ndarray, u: Optional[np.ndarray]) -> np.ndarray:
    """The attitude m turned the shortest way so that its nose (Z) lies on the unit vector u (None: m itself)."""
    if u is None:
        return m
    z0 = m[:, 2]
    ax = np.cross(z0, u)
    s_, c_ = float(np.linalg.norm(ax)), float(z0 @ u)
    if s_ < 1e-12:                                    # already on it, or opposite: half a turn about X
        return m if c_ > 0.0 else fast._expm(math.pi * m[:, 0]) @ m
    return fast._expm(ax / s_ * math.atan2(s_, c_)) @ m


class _Row:
    """Settings of one propagated row (manoeuvres, Singer, PN) and its spawn rule."""

    def __init__(self, oid: str, cls: str, spec: dict, group: Optional[str] = None, bound_cls: Optional[str] = None,
                 launch: Optional[Tuple[str, dict, int]] = None):
        # bound_cls: the class whose acceleration and Singer time bound the manoeuvres, when not the row's own (the
        # ship: no class of its own, sim.ship_manoeuvre_class); launch: a launched RV's (launcher id, launch, rank j
        # in the launch)
        self.id, self.cls, self.spec, self.group, self.launch = oid, cls, spec, group, launch
        self.t_appear = float(spec.get("t_appear_s", 0.0))
        bound = bound_cls or cls
        tgt = rm.target_for_sector({"id": oid, "target_type": bound, **spec.get("overrides", {})}) if bound else None
        self.a_max_kms2 = (tgt.accel_max_mps2 * 1e-3) if tgt is not None else 0.0
        ms = spec.get("manoeuvres", [])
        self.impulses = [m for m in ms if m["type"] == "impulse"]
        self.burns = [m for m in ms if m["type"] == "burn"]
        self.pn = next((m for m in ms if m["type"] == "pn"), None)
        sing = any(m["type"] == "singer" for m in ms)
        self.singer: Optional[Tuple[float, float]] = None
        if sing and tgt is not None and tgt.accel_max_mps2 > 0.0 and tgt.maneuver_tau_s > 0.0:
            s2 = tgt.accel_max_mps2 ** 2 / 3.0 * (1.0 + 4.0 * tm.P_MAX - tm.P0)      # Singer intensity (A3), m/s2
            self.singer = (math.sqrt(s2) * 1e-3, float(tgt.maneuver_tau_s))
        self.relative = spec.get("state", {}).get("type") == "relative"
        self.late = self.relative or bool(group) or launch is not None   # spawned at t_appear (not at t = 0)


def _rv_row(kid: str, owner: str, j: int, la: dict) -> _Row:
    """A launched RV's row (step C1): class RV, appearing at its launch time plus its salvo delay."""
    spec = {"t_appear_s": float(la["t_s"]) + kl.salvo_offset_s(j), "manoeuvres": [], "overrides": {}}
    return _Row(kid, "RV", spec, launch=(owner, la, j))


def _ship_row(sc: dict) -> _Row:
    """The ship's row: its manoeuvres (user, 29 October 2026), bounded by the class sim.ship_manoeuvre_class with
    the Singer time sim.ship_maneuver_tau_s; no class of its own."""
    spec = {"manoeuvres": sc["ship"].get("manoeuvres", []),
            "overrides": {"maneuver_tau_s": SHIP_MANEUVER_TAU_S}}
    return _Row("ship", "", spec, bound_cls=SHIP_MANOEUVRE_CLASS)


@lru_cache(maxsize=16)
def _jit_terms(seed: int, ids: tuple, rv: tuple, kp) -> np.ndarray:
    """(n_att, 3, m, 3) pointing jitter terms of the attitude columns ids (rv: an RV's or not), read-only."""
    out = np.zeros((len(ids), 3, kp.n_terms, 3))
    for j, (oid, is_rv) in enumerate(zip(ids, rv)):
        if is_rv:
            out[j] = kpt.terms(seed, oid, kp)
    out.flags.writeable = False
    return out


def rv_draws(seed: int, kid: str) -> Optional[np.ndarray]:
    """The launch dispersion of the launched RV kid (user, 6 December 2026): rv_launch.N_DRAWS standard normals
    from the scenario seed and its id (the same at every run, at every restart of the live run, whatever the other
    rows); None without dispersion ([sim.rv_launch] dispersion = false)."""
    if not kl.RV.dispersion:
        return None
    return np.random.default_rng(row_seed(seed, SEED_RV_DISPERSION, kid)).standard_normal(kl.N_DRAWS)


def ignition_delay_s(seed: int, kid: str) -> float:
    """A launched RV's ignition after its launch: rv_launch.ignition_delay_s, dispersed (step 3) by
    ignition_sigma_s, kept at least 10 % of the nominal delay."""
    d = kl.RV.ignition_delay_s
    z = rv_draws(seed, kid)
    return d if z is None else max(0.1 * d, d + kl.RV.ignition_sigma_s * float(z[3]))


def motor_accel_mps2(seed: int, kid: str) -> float:
    """A launched RV's main motor acceleration: rv_launch.motor_accel_mps2, dispersed (step 4) by
    motor_accel_sigma_pct (not clipped; 3 sigma below 100 % checked at load time); its delta-v stays
    motor_dv_mps (solid motor), so its burn time is motor_dv_mps / this (burn_time_s)."""
    a = kl.RV.motor_accel_mps2
    z = rv_draws(seed, kid)
    return a if z is None else a * (1.0 + 0.01 * kl.RV.motor_accel_sigma_pct * float(z[4]))


def burn_time_s(seed: int, kid: str) -> float:
    """A launched RV's burn time: the fixed delta-v over its own motor acceleration (step 4)."""
    return kl.RV.motor_dv_mps / motor_accel_mps2(seed, kid)


def _event_times(rows: List[_Row], groups: List[dict], duration: float, seed: int = 0) -> np.ndarray:
    ev = set()
    for w in rows:                                    # the ship's manoeuvres too (user, 29 October 2026)
        if w.late:
            ev.add(w.t_appear)
        if w.launch is not None:                      # a launched RV: its ignition and its burn-out (step C3)
            t_ign = w.t_appear + ignition_delay_s(seed, w.id)
            ev.update((t_ign, t_ign + burn_time_s(seed, w.id)))
        ev.update(float(m["t_s"]) for m in w.impulses)
        for m in w.burns:
            ev.update((float(m["t_s"]), float(m["t_s"]) + float(m["duration_s"])))
        if w.pn is not None and "t_s" in w.pn:
            ev.add(float(w.pn["t_s"]))
    ev.update(float(g["t_appear_s"]) for g in groups)
    return np.array(sorted(t for t in ev if 0.0 < t < duration))


class LiveSim:
    """The scenario simulated step by step (fork RADARv6_RS, live architecture, step L1, user 8 November 2026): the
    state of every row at the current time, advanced by step() / advance_to(), and its record (every sim.log_step_s)
    read at any moment by truth(). The same computation as the former one-block propagate, in the same order (the
    same results to the bit); propagate() is LiveSim run to the end. The run stops at the end date (meta.duration_s)
    or at the ship's impact."""

    rv_compiled = True                                    # RTT-1a: the launched RVs' control in one compiled call (False:
                                                          # the per-RV numpy loop, kept to compare)

    def __init__(self, sc: dict, third: Optional["ThirdBodies"] = None, par_min_rows: Optional[int] = None):
        # third: the other bodies' grid of a run of the same central body, epoch and duration, taken over (RTT-5a:
        # a live event rebuilds the run; the grid does not depend on the rows)
        self.sc = sc
        # (22 December 2026, performance) the rows from which this run uses the parallel kernels (the same bits
        # either way): sim.parallel_min_rows, or the caller's (a live stream: truth/stream.py, never parallel)
        self.par_min_rows = PARALLEL_MIN_ROWS if par_min_rows is None else int(par_min_rows)
        self.tag = 0                                      # (L5: what a caller knows of the edit it takes in)
        self._glue: Optional[tuple] = None               # (P3: the rows' arguments of the compiled step, _rk4_compiled)
        body = self.body = Body.of(sc["central_body"])
        self.third = (third if third is not None else self._third_bodies(body.name, sc)) if THIRD_BODY else None
        # DW-5 (F1, F4): duration math.inf for a play without an end date: the run ends at the ship's loss only
        self.duration, self.dt = scn.duration(sc), float(sc["meta"]["step_s"])
        self.endless = not math.isfinite(self.duration)
        seed = self.seed = int(sc["meta"]["seed"])
        self.n_log_every = max(1, int(round(LOG_STEP_S / self.dt)))
        self.groups = sc.get("groups", [])
        rows = self.rows = self.row_specs(sc)
        n = self.n = len(rows)
        self.idx = {w.id: i for i, w in enumerate(rows)}
        self.x = np.full((n, 6), np.nan)
        self.active = np.zeros(n, bool)
        self.spawned = np.zeros(n, bool)
        self.t_appear = np.array([w.t_appear for w in rows])
        self.t_impact = np.full(n, np.nan)
        self.t_pn = np.full(n, np.nan)
        self.miss = np.full(n, np.nan)
        self.pn_on = np.zeros(n, bool)
        self.pn_done = np.zeros(n, bool)
        self.rv_block = np.zeros(n, int)                 # a launched RV of the ownship: its block (+1 / -1), its cell
        self.rv_cell = np.full(n, -1)
        self.rv_nose = np.full((n, 3), np.nan)           # a launched RV's nose at its launch (ICRF unit vector)
        self.rv_m = np.full((n, 3, 3), np.nan)           # C3: its attitude (body -> ICRF), its rotation (rad/s, ICRF)
        self.rv_w = np.zeros((n, 3))
        self.rv_dir = np.zeros((n, 3))                   # the thrust direction of the current sub-step
        kr = [i for i, w in enumerate(rows) if w.launch is not None]
        self.rv_rows = np.array(kr, int)
        self.rv_tgt = np.full(n, -1, int)              # a launched RV's guidance target: a truth row, or -1 (RV-2:
        self.rv_ext = np.zeros(n, bool)                # a supplied target's state, source "track": rv_tgt unused)
        for i in kr:
            _src, tid = scn.target_ref(rows[i].launch[1])
            self.rv_tgt[i] = self.idx.get(tid, -1) if _src == "truth" else -1
            self.rv_ext[i] = _src is not None and _src != "truth"
        self._tgt_supply = None                        # RV-2: (kid, t) -> (r_km, v_kms) | None, set by the sim
        self._rv_lost = None                           # RV-4: (kid) -> the self-destruct truth instant | None
        self._tgt_memo: dict = {}                      # (audit 5 P8) (kid, t) -> a supplied target's state over one
                                                       #  step (the supplier asked up to 4 x per instant: _rv_control,
                                                       #  _rk4_compiled / _accel's stages, _pn_update at t1 and t0);
                                                       #  emptied at every step and on a restore (a seek back)
        self.rv_t_ign = np.full(n, np.nan)               # its ignition and burn-out times (from its launch time)
        self.rv_t_end = np.full(n, np.nan)
        self.rv_g = np.full(n, kl.RV.motor_accel_mps2)  # its main motor acceleration (m/s2, dispersion step 4)
        for i in kr:
            self.rv_t_ign[i] = rows[i].t_appear + ignition_delay_s(seed, rows[i].id)
            self.rv_g[i] = motor_accel_mps2(seed, rows[i].id)
            self.rv_t_end[i] = self.rv_t_ign[i] + kl.RV.motor_dv_mps / self.rv_g[i]
        self.rv_t_po = np.full(n, np.nan)                # the end of its pitch-over (error < REACHED_TOL_DEG)
        self.rv_acc = np.zeros((n, 3))                   # C4: its thrust acceleration over the sub-step (km/s2, ICRF)
        self.rv_on = np.zeros(n, bool)                   # ... applied (motor running or DACS firing)
        self.rv_dacs = np.zeros(n)                       # DACS delta-v spent (m/s)
        self.rv_t_sd = np.full(n, np.nan)                # (RV-4, RV-0.3) a track-guided RV's self-destruct instant
        self.axes = axes = body.equator()
        x, active, spawned = self.x, self.active, self.spawned

        x[0] = self._absolute(sc["ship"]["orbit"])
        active[0] = spawned[0] = True
        for i, w in enumerate(rows[1:], 1):
            if not w.late:
                x[i] = self._absolute(w.spec["state"])
                active[i] = spawned[i] = True

        # Singer states (km/s2 per inertial axis), one generator per row
        self.sing = [i for i, w in enumerate(rows) if w.singer is not None]
        self.rngs = {i: np.random.default_rng(row_seed(seed, SEED_SINGER, rows[i].id)) for i in self.sing}
        self.a_sing = np.zeros((n, 3))
        for i in self.sing:
            self.a_sing[i] = rows[i].singer[0] * self.rngs[i].standard_normal(3)
        self.pn_n = np.array([float(w.pn["n"]) if w.pn is not None else 0.0 for w in rows])
        self.a_max = np.array([w.a_max_kms2 for w in rows])
        burns = [(i, m) for i, w in enumerate(rows) for m in w.burns]
        self.b_row = np.array([i for i, _m in burns], int)
        self.b_t0 = np.array([float(m["t_s"]) for _i, m in burns])
        self.b_t1 = self.b_t0 + np.array([float(m["duration_s"]) for _i, m in burns])
        self.b_acc = np.array([1e-3 * np.asarray(m["accel_mps2"], float) for _i, m in burns]).reshape(-1, 3)
        self.b_frame = np.array([m["frame"] for _i, m in burns], object)
        # the launched RVs join the guided rows (C4): started by _rv_control at the end of their pitch-over (no
        # time, no range), their command their own (bound 0 here); miss and end as the others
        rv = [i for i, w in enumerate(rows) if w.launch is not None]
        self.pn_rows = np.array([i for i, w in enumerate(rows) if w.pn is not None] + rv, int)
        self.pn_t = np.array([float(rows[i].pn["t_s"]) if "t_s" in rows[i].pn else np.nan
                              for i in self.pn_rows if rows[i].pn is not None] + [np.nan] * len(rv))
        self.pn_r0 = np.array([float(rows[i].pn.get("start_range_km", np.nan))
                               for i in self.pn_rows if rows[i].pn is not None] + [np.nan] * len(rv))
        for i in rv:
            self.pn_n[i], self.a_max[i] = float(P.get("sim.pn_n")), 0.0
        # each guided row's target (user, 29 October 2026: OWNSHIP's own RV toward SHIP_1): "target" of its pn
        # manoeuvre, the ship (row 0) by default; a launched RV's: its launch's truth target, -1 when the state is
        # supplied (RV-2, source "track": rv_ext, rv_tgt)
        self.pn_tgt = np.zeros(n, int)
        for i in self.pn_rows:
            w = rows[i]
            self.pn_tgt[i] = (self.idx[w.pn.get("target", "ship")] if w.pn is not None
                              else self.rv_tgt[i])
        flyers = self.flyers = {0: att.Flyer(0, sc["ship"]["attitude"], axes)}
        flyers.update({i: att.Flyer(i, w.spec["attitude"], axes, w.cls) for i, w in enumerate(rows)
                       if i and "attitude" in w.spec and not w.group})
        self.now = 0.0                                    # time of the states in x (the targets are extrapolated)
        # rows appearing later (relative states, group members), spawned in row order once their time has come
        self.pending = np.array([i for i, w in enumerate(rows) if w.late], int)
        # impulses sorted by time (row order kept at equal times), found by bisection
        self.imp = sorted(((float(m["t_s"]), i, m) for i, w in enumerate(rows) for m in w.impulses), key=lambda e: e[0])
        self.imp_t = np.array([e[0] for e in self.imp])

        self.events = _event_times(rows, self.groups, self.duration, seed)
        if self.endless:                                  # (DW-5: steps and records without a bound)
            self.n_steps = n_log = math.inf
        else:
            self.n_steps = int(math.ceil(self.duration / self.dt - 1e-9))
            n_log = self.n_steps // self.n_log_every + 1 + (1 if self.n_steps % self.n_log_every else 0)
        self.n_log_full = n_log                           # (the records of the whole run)
        # DW-1 (G3, user 15 December 2026): the record allocated for RECORD_CHUNK_S at first, its capacity doubled
        # each time it is full (_ensure_log), never sized in advance for the whole run
        n_log = min(n_log, max(2, int(math.ceil(RECORD_CHUNK_S / (self.n_log_every * self.dt))) + 1))
        self.t_log = np.empty(n_log)
        self.r_log = np.full((n_log, n, 3), np.nan)
        self.v_log = np.full((n_log, n, 3), np.nan)
        self.att_rows = sorted(flyers)
        # D1 (Q2-Q4): the standalone RVs (class RV, not launched, group members included) without waypoints fly
        # the attitude type "thrust" in rv_m / rv_w (as the launched ones)
        self.thr_rows = np.array([i for i, w in enumerate(rows) if w.cls == "RV" and w.launch is None
                                  and i not in flyers], int)
        self.has_pn = np.array([w.pn is not None for w in rows], bool)
        # recorded attitude columns: the waypoint flyers, the standalone RVs, then the launched RVs (D1, Q1: rv_m)
        self.att_cols = self.att_rows + self.thr_rows.tolist() + self.rv_rows.tolist()
        self.att_rv = np.array(self.att_cols[len(self.att_rows):], np.int64)
        self.att_q = np.full((n_log, len(self.att_cols), 4), np.nan)    # at the recorded instants (sim.log_step_s)

        for i in self.att_rows:
            if spawned[i]:
                flyers[i].start(x[i, :3], x[i, 3:], self._tpos)
        self._spawn(0.0)
        for i in self.att_rows:                           # an initial attitude aimed at an object spawned at t = 0
            if flyers[i].events and flyers[i].events[-1]["kind"] == "target missing" and active[i]:
                flyers[i].events.pop()
                flyers[i].start(x[i, :3], x[i, 3:], self._tpos)
        self._impulses(0.0)
        self._pn_update(0.0, x.copy())
        self._record(0, 0.0)
        self.j_log, self.e_ptr = 1, 0
        self.k = 0                                        # the next step to take
        self.t = 0.0                                      # the time of the states
        self.done = self.n_steps == 0
        self.fleet = att.Fleet(flyers, self.idx) if fast.USE_NUMBA else None
        self.n_ck_every = max(1, int(round(CHECKPOINT_S / self.dt)))
        self.checkpoints: List[dict] = [self.checkpoint()]    # (L2) by time, the first one at t = 0

    @staticmethod
    def _third_bodies(central: str, sc: dict) -> ThirdBodies:
        """The other bodies' grid over the run (the scenario editor's preview keeps it from one run to the next)."""
        return ThirdBodies(central, scn.epoch(sc), scn.duration(sc))

    @staticmethod
    def row_specs(sc: dict) -> List[_Row]:
        """The rows of a scenario in order: the ship, the objects, the group members, then the launched RVs."""
        rows = [_ship_row(sc)] + [_Row(o["id"], o["class"], o) for o in sc["objects"]]
        for g in sc.get("groups", []):
            rows += [_Row(f"{g['id']}#{k}", g["class"], g, group=g["id"]) for k in range(int(g["n"]))]
        rows += [_rv_row(kid, owner, j, la) for kid, owner, j, la in scn.launched_rvs(sc)]
        return rows

    # ------------------------------------------------------------------ the scenario's states
    def _absolute(self, st: dict) -> np.ndarray:
        """A state of the scenario, in the central body's equatorial axes, in ICRF."""
        if st["type"] == "state":
            r, v = np.asarray(st["r_km"], float), np.asarray(st["v_kms"], float)
        else:
            r, v = elements_to_state(st, self.body.mu)
        return np.concatenate([self.axes @ r, self.axes @ v])

    def _tpos(self, oid: str, t: float) -> Optional[np.ndarray]:
        i = self.idx.get(oid)
        if i is None or not self.active[i]:
            return None
        return self.x[i, :3] + self.x[i, 3:] * (t - self.now)

    def _spawn(self, t: float) -> None:
        if not len(self.pending):
            return
        due = self.t_appear[self.pending] <= t + 1e-9
        if not due.any():
            return
        todo, self.pending = self.pending[due], self.pending[~due]
        x, axes = self.x, self.axes
        for i in todo.tolist():
            w = self.rows[i]
            if w.launch is not None:
                if w.launch[1].get("cancelled") or not self._launch_place(i, w):   # (DW-4 L7: taken away
                                                                                     #  before it fired: never leaves)
                    self.spawned[i] = True                # the launcher is gone: the RV never leaves
                    continue
            elif w.relative:
                st = w.spec["state"]
                d = frames.unit(float(st["phi_deg"]), float(st["eps_deg"]))
                rs, vs = x[0, :3], x[0, 3:]
                ship = st["frame"] == "ship"
                m = self.flyers[0].m if ship else axes
                los = m @ d
                ref = np.eye(3) if ship else axes
                ax1 = np.cross(los, ref[:, 2])
                if np.linalg.norm(ax1) < 1e-9:
                    ax1 = np.cross(los, ref[:, 0])
                ax1 /= np.linalg.norm(ax1)
                ax2 = np.cross(los, ax1)
                vt = st["v_transverse_mps"]
                x[i, :3] = rs + float(st["range_km"]) * los
                x[i, 3:] = vs + 1e-3 * (-float(st["v_close_mps"]) * los + vt[0] * ax1 + vt[1] * ax2)
            else:
                ref = self.idx[w.spec["around"]]
                if not self.active[ref]:
                    raise scn.ScenarioError(f"group '{w.group}': its reference '{w.spec['around']}' does not exist "
                                            f"at t = {t:g} s")
                g_rng = np.random.default_rng(row_seed(self.seed, SEED_GROUP, w.id))
                x[i, :3] = x[ref, :3] + 1e-3 * float(w.spec["pos_sigma_m"]) * g_rng.standard_normal(3)
                x[i, 3:] = x[ref, 3:] + 1e-3 * float(w.spec["vel_sigma_mps"]) * g_rng.standard_normal(3)
            self.active[i] = self.spawned[i] = True
            self.t_appear[i] = t
            if i in self.flyers:
                self.flyers[i].start(x[i, :3], x[i, 3:], self._tpos)

    def _hull(self, src: int) -> Tuple[np.ndarray, np.ndarray]:
        """(hull axis, angular velocity rad/s) of an enemy ship, ICRF: its +Z and rate when it flies waypoints, else
        the default attitude of the class SHIP (truth/geometry.py NOSE_RULES: nose on its inertial velocity), turning
        at the rate of that velocity's direction under the central body's gravity."""
        f = self.flyers.get(src)
        if f is not None and f.m is not None:
            return f.m[:, 2].copy(), np.array(f.w, float)
        r, v = self.x[src, :3], self.x[src, 3:]
        vn = float(np.linalg.norm(v))
        if vn < 1e-12:
            return np.array([0.0, 0.0, 1.0]), np.zeros(3)
        g = -self.body.mu * r / float(np.linalg.norm(r)) ** 3
        return v / vn, np.cross(v, g) / vn ** 2

    def _launch_place(self, i: int, w: _Row) -> bool:
        """Place a launched RV at its launch (steps C1-C2): the ownship's in its cell (block chosen now, cells
        counted from the RVs of this ship already launched), on the ship's attitude, relative to its centre of
        gravity; an enemy ship's enemy_launch_radius_m from its hull axis at mid-length (its centre of gravity), on the
        target's side; velocity = launcher's + w x r + eject_speed_mps along the cell normal, nose along it. False
        when the launcher no longer exists."""
        owner, la, _j = w.launch
        src = self.idx[owner]
        if not self.active[src]:
            return False
        x = self.x
        ti = self.idx.get(scn.target_ref(la)[1])
        to_tgt = x[ti, :3] - x[src, :3] if ti is not None and self.active[ti] else None
        if owner == "ship":
            from radar.rf import environment as env
            m = self.flyers[0].m                          # ship frame -> inertial
            wanted = {"+Y": 1, "-Y": -1}.get(la.get("block", "auto"), 0)
            if wanted == 0:                               # auto: the target's side (its ship-frame y), +Y without one
                d = m.T @ to_tgt if to_tgt is not None else np.ones(3)
                wanted = 1 if d[1] >= 0.0 else -1
            mine = np.array([r.launch is not None and r.launch[0] == "ship" for r in self.rows]) & self.spawned
            b, c = kl.pick_block(wanted, int((self.rv_block[mine] == 1).sum()),
                                 int((self.rv_block[mine] == -1).sum()))
            if b not in (-1, 1) or not 0 <= c < kl.RV.cells_per_block:
                self.rv_block[i], self.rv_cell[i] = 0, -1          # an unknown cell never crashes the launch
                return False
            self.rv_block[i], self.rv_cell[i] = b, c
            rel = m @ (kl.niso_cell(b, c) + env.ARRAY_FROM_CG_M)   # from the centre of gravity, m, ICRF
            normal = m[:, 1] * b                          # the cell's axis: ship +Y or -Y
            omega = np.array(self.flyers[0].w, float)
        else:
            axis, omega = self._hull(src)
            side = None
            if to_tgt is not None:
                side = to_tgt - (to_tgt @ axis) * axis
            if side is None or np.linalg.norm(side) < 1e-12:   # no target, or on the axis: any normal to the hull
                side = np.cross(axis, [0.0, 0.0, 1.0])
                if np.linalg.norm(side) < 1e-9:
                    side = np.cross(axis, [1.0, 0.0, 0.0])
            normal = side / np.linalg.norm(side)
            rel = kl.RV.enemy_launch_radius_m * normal
        z = self._rv_draws(w.id)
        speed = kl.RV.eject_speed_mps
        if z is not None:                                 # dispersion step 1: the ejection speed
            speed += kl.RV.eject_speed_sigma_mps * z[0]
            # step 2: the ejection direction tilted from the cell normal (two axes normal to it, Gaussian on each;
            # the nose leaves along it too: tip-off)
            e1 = np.cross(normal, [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0])
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(normal, e1)
            a1, a2 = np.radians(kl.RV.eject_dir_sigma_deg) * z[1:3]
            tilt = math.hypot(a1, a2)
            if tilt > 0.0:
                normal = math.cos(tilt) * normal + math.sin(tilt) * (a1 * e1 + a2 * e2) / tilt
        x[i, :3] = x[src, :3] + 1e-3 * rel
        x[i, 3:] = x[src, 3:] + 1e-3 * (np.cross(omega, rel) + speed * normal)
        self.rv_nose[i] = normal
        ref = m[:, 0] if owner == "ship" else axis      # its X: the ship's X (NISO), the hull axis (enemy)
        zx = np.cross(normal, ref)
        if np.linalg.norm(zx) < 1e-9:
            zx = np.cross(normal, [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0])
        ky = zx / np.linalg.norm(zx)
        self.rv_m[i] = np.column_stack([np.cross(ky, normal), ky, normal])
        self.rv_w[i] = omega
        return True

    def _rv_draws(self, kid: str) -> Optional[np.ndarray]:
        """rv_draws of this run's seed."""
        return rv_draws(self.seed, kid)

    def _rv_turning(self, t: float) -> bool:
        """A launched RV under thrust at t has not finished its pitch-over (the step is then cut at turn_step_s)."""
        kr = self.rv_rows
        if not len(kr):
            return False
        on = self.active[kr] & (self.rv_t_ign[kr] - 1e-9 <= t) & (t < self.rv_t_end[kr] - 1e-9)
        return bool((on & np.isnan(self.rv_t_po[kr])).any())

    def set_target_supply(self, supply, lost=None) -> None:
        """RV-2: the supplier of the launched RVs' target states (a launch of source "track"): (kid, t) ->
        (r_km, v_kms) or None (the target unknown at t). Queried at the sub-step instants; a state is held over
        the sub-step (a truth target's state is read at its start too), extrapolated between updates by the
        supplier itself (RV-3: the radar's estimate carried to t by the tracker's prediction). lost (RV-4):
        (kid) -> the truth instant of the RV's self-destruction or None (its target track not dropped-lost),
        consulted at each sub-step (RV-0.3)."""
        self._tgt_supply = supply
        self._rv_lost = lost

    def _rv_selfdestructs(self, t: float) -> None:
        """(RV-4, RV-0.3) The launched RVs of a supplied target whose lost deadline has come self-destruct at
        this sub-step: deactivated, the instant kept for the record. A PN-done RV is ballistic to its impact:
        left alone; a truth target never self-destructs."""
        if self._rv_lost is None or not len(self.rv_rows):
            return
        kr = self.rv_rows
        cand = kr[self.rv_ext[kr] & self.active[kr] & self.spawned[kr] & ~self.pn_done[kr] & np.isnan(self.rv_t_sd[kr])]
        for i in cand.tolist():
            d = self._rv_lost(self.rows[i].id)
            if d is not None and float(d) <= t + 1e-9:
                self.rv_t_sd[i] = float(t)
                self.active[i] = False
                self.pn_on[i] = False
                self.rv_on[i] = False
                self.rv_acc[i] = 0.0

    def _tgt_states(self, rows: np.ndarray, t: float, x: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray]:
        """(states (m, 6) at t, known (m,)) of the guided rows' targets: a truth target's state, a copy of x (the
        run's states or, for the previous instant, the caller's copy; bit-equal to the former index reads), or the
        supplier's state for a supplied target (NaN, False while unknown at t)."""
        m = len(rows)
        ts = np.full((m, 6), np.nan)
        ok = np.zeros(m, bool)
        if not m:
            return ts, ok
        ext = self.rv_ext[rows]
        tg = self.rv_tgt[rows]
        val = (tg >= 0) & ~ext
        if val.any():
            xx = self.x if x is None else x
            act = val.copy()
            act[val] = self.active[tg[val]]
            ts[act] = xx[tg[act]]
            ok |= act
        memo = self._tgt_memo
        for q in np.flatnonzero(ext):
            if self._tgt_supply is not None:
                key = (self.rows[rows[q]].id, float(t))
                got = memo.get(key)
                if got is None and key not in memo:
                    got = self._tgt_supply(key[0], key[1])
                    memo[key] = got                  # (audit 5 P8: one supplier call per (kid, t) per step)
                if got is not None:
                    ts[q] = np.concatenate([np.asarray(got[0], float), np.asarray(got[1], float)])
                    ok[q] = True
        return ts, ok

    def _rv_wanted(self, i: int, ts: np.ndarray, ok: bool, t: float) -> Optional[np.ndarray]:
        """The direction a launched RV wants its nose (C3): toward the predicted intercept point while its motor has
        delta-v left (target at constant velocity), else toward the target; None when the target is not known at
        t (RV-2: its state ts supplied)."""
        if not ok:
            return None
        dr, dv = ts[:3] - self.x[i, :3], ts[3:] - self.x[i, 3:]
        left = max(0.0, self.rv_t_end[i] - max(t, self.rv_t_ign[i]))
        vk = 1e-3 * self.rv_g[i] * left                  # the motor's delta-v left, km/s
        a, b, c = dv @ dv - vk * vk, 2.0 * (dr @ dv), dr @ dr
        tau = math.nan
        if abs(a) < 1e-15:
            tau = -c / b if b < 0.0 else math.nan
        else:
            disc = b * b - 4.0 * a * c
            if disc >= 0.0:
                roots = [(-b - math.sqrt(disc)) / (2.0 * a), (-b + math.sqrt(disc)) / (2.0 * a)]
                pos = [r for r in roots if r > 0.0]
                tau = min(pos) if pos else math.nan
        d = dr + dv * tau if math.isfinite(tau) else dr
        nd = float(np.linalg.norm(d))
        return d / nd if nd > 0.0 else None

    def _rv_command(self, i: int, ts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """(PN command a_c in m/s2, unit line of sight) of a guided launched RV toward its target's state ts
        (RV-2: supplied, or a copy of the truth row's) at the sub-step's start (sim.pn_n)."""
        los = ts[:3] - self.x[i, :3]
        vrel = ts[3:] - self.x[i, 3:]
        rn2 = float(los @ los)
        rn = math.sqrt(rn2)
        omega = np.cross(los, vrel) / rn2
        vc = -float(los @ vrel) / rn
        u = los / rn
        return 1e3 * self.pn_n[i] * vc * np.cross(omega, u), u

    def _rv_control(self, t: float, h: float, only: Optional[np.ndarray] = None) -> None:
        """The launched RVs over the sub-step t -> t + h (states at t): the wanted nose (intercept point before the
        end of the pitch-over, then the guidance C4), the attitude slewed toward it, the thrust direction (mean of the
        nose at the two ends), and the acceleration held over the sub-step (motor along that direction, DACS normal
        to it, its budget debited); only: a row mask (n,), the launched RVs outside it left as they are (the
        editor's preview steps them at two rates, sim/preview)."""
        kr = self.rv_rows
        if only is None:
            self.rv_on[:] = False
        elif len(kr):
            self.rv_on[kr[only[kr]]] = False
        if not len(kr) or h <= 0.0:
            return
        k = kl.RV
        d_m = k.dacs_accel_mps2
        live = (self.active[kr] & self.spawned[kr] & ~self.pn_done[kr]
                & ((t < self.rv_t_end[kr] - 1e-9) | self.pn_on[kr]))
        if only is not None:
            live &= only[kr]
        a_max = math.radians(k.slew_accel_dps2)
        w_cap = math.radians(k.slew_rate_dps)
        if fast.USE_NUMBA and self.rv_compiled:          # RTT-1a (user, 14 December 2026): every RV in one compiled
            rows = np.ascontiguousarray(kr[live])         # call, the same results to rounding; on all the cores from
            tgs, tok = self._tgt_states(kr[live], t)      # PARALLEL_MIN_ROWS RVs (RV-2: their targets' states at t)
            args = (float(t), float(h), rows, np.ascontiguousarray(tgs), np.ascontiguousarray(tok),
                    self.x, self.active, self.pn_on, self.pn_done, self.t_pn, self.pn_n, self.rv_t_ign,
                    self.rv_t_end, self.rv_g, self.rv_dacs, self.rv_m, self.rv_w, self.rv_dir, self.rv_acc,
                    self.rv_on, self.rv_t_po, float(d_m), float(k.dacs_in_burn_mps), float(k.dacs_dv_mps),
                    a_max, w_cap, float(att.REACHED_TOL_DEG))
            if len(rows) >= self.par_min_rows:            # (task 3, 15 December 2026: the same bits)
                with fast.PAR_LOCK:
                    started = fast.rv_control_par(*args)
            else:
                started = fast.rv_control_all(*args)
            if started:
                self._glue = None
            return
        tgs, tok = self._tgt_states(kr[live], t)
        for i, ts, ok in zip(kr[live].tolist(), tgs, tok.tolist()):
            burning = self.rv_t_ign[i] - 1e-9 <= t < self.rv_t_end[i] - 1e-9
            g_m = float(self.rv_g[i])                    # its own motor acceleration (dispersion step 4)
            guided = bool(self.pn_on[i]) and ok
            want = None                                   # the lateral acceleration wanted (m/s2), the DACS allowed
            dacs_left = 0.0
            if guided:
                a_c, u_los = self._rv_command(i, ts)
                am = float(np.linalg.norm(a_c))
                if burning:
                    dacs_left = max(0.0, k.dacs_in_burn_mps - self.rv_dacs[i])
                    if dacs_left <= 0.0 and am > g_m:     # motor alone: a_c clipped to 25 g (point C1, C6)
                        a_c, am = a_c * (g_m / am), g_m
                    if am < g_m:                          # rule C1(a): the surplus along the line of sight
                        res = a_c + math.sqrt(g_m * g_m - am * am) * u_los
                        u = res / g_m
                    else:                                 # 25 to 79.06 g: exact (saturated above)
                        top = math.hypot(g_m, d_m)         # largest resultant motor + DACS (C1)
                        if am > top:
                            a_c, am = a_c * (top / am), top
                        c = g_m / am
                        res = a_c
                        u = c * (a_c / am) + math.sqrt(max(0.0, 1.0 - c * c)) * u_los
                else:                                     # after burn-out: the seeker on the target, the DACS alone
                    dacs_left = max(0.0, k.dacs_dv_mps - self.rv_dacs[i])
                    res, u = a_c, u_los
                want = res
            else:
                u = self._rv_wanted(i, ts, ok, t)
            m = self.rv_m[i]
            z0 = m[:, 2].copy()
            goal = _nose_goal(m, u)                       # (no target: the attitude held)
            m2, w2, _phi, err = fast.slew(goal, goal, m, self.rv_w[i], h, a_max, w_cap, w_cap)
            self.rv_m[i], self.rv_w[i] = m2, w2
            d = z0 + m2[:, 2]
            d /= np.linalg.norm(d)
            self.rv_dir[i] = d
            acc = g_m * d if burning else np.zeros(3)
            if want is not None and dacs_left > 0.0:      # the DACS: what the motor misses, normal to the nose
                lat = want - acc
                lat -= (lat @ d) * d
                ln = float(np.linalg.norm(lat))
                cap = min(d_m, dacs_left / h)
                if ln > cap:
                    lat *= cap / ln
                    ln = cap
                acc = acc + lat
                self.rv_dacs[i] += ln * h
            if burning or float(np.linalg.norm(acc)) > 0.0:
                self.rv_acc[i] = 1e-3 * acc
                self.rv_on[i] = True
            if (not guided and u is not None and math.isnan(self.rv_t_po[i]) and err < att.REACHED_TOL_DEG
                    and burning):
                self.rv_t_po[i] = t + h                  # (point C2) the pitch-over ends, under thrust: PN from now
                if ok and not self.pn_done[i]:
                    self.pn_on[i], self.t_pn[i] = True, t + h
                    self._glue = None

    # ------------------------------------------------------------------ attitude type thrust (D1, Q2-Q4)
    def _thrust_start(self) -> None:
        """The standalone RVs that exist without an attitude yet get one: nose on their velocity relative to the ship
        (the former rule G5; none: toward the ship; on the ship: prograde), X in the orbital plane (as
        attitude.pointing, numpy), at rest."""
        tr = self.thr_rows
        if not len(tr):
            return
        for i in tr[self.active[tr] & self.spawned[tr] & np.isnan(self.rv_m[tr, 0, 0])].tolist():
            r, v = self.x[i, :3], self.x[i, 3:]
            d = v - self.x[0, 3:]
            if not float(np.linalg.norm(d)) > 1e-12:
                d = self.x[0, :3] - r
            if not float(np.linalg.norm(d)) > 1e-12:      # on the ship itself, at its speed: prograde
                d = v.copy()
            rr, t, n = att.orbital_axes(r, v)
            z = d / np.linalg.norm(d)
            xa = np.cross(n, z)
            if np.linalg.norm(xa) < 1e-6:
                xa = t - (t @ z) * z
            xa = xa / np.linalg.norm(xa)
            self.rv_m[i] = np.column_stack([xa, np.cross(z, xa), z])
            self.rv_w[i] = 0.0

    def _thrust_burns(self, rows: np.ndarray, t: float) -> np.ndarray:
        """The burns of the standalone RVs rows running at t ((k, 3) km/s2, ICRF; zeros when none)."""
        a = np.zeros((len(rows), 3))
        b_row = self.b_row
        if not len(b_row):
            return a
        pos = np.full(self.n, -1)
        pos[rows] = np.arange(len(rows))
        run = (self.b_t0 - 1e-9 <= t) & (t < self.b_t1 - 1e-9) & (pos[b_row] >= 0)
        if run.any():
            x = self.x
            ks, bi = pos[b_row[run]], b_row[run]
            acc = self.b_acc[run].copy()
            fr = self.b_frame[run]
            for name in ("rtn", "pnr"):
                rt = fr == name
                if rt.any():
                    acc[rt] = np.einsum("nij,nj->ni", frame_matrix(name, x[bi[rt], :3], x[bi[rt], 3:], self.axes),
                                        acc[rt])
            rt = fr == "inertial"
            acc[rt] = acc[rt] @ self.axes.T
            np.add.at(a, ks, acc)
        return a

    def _thrust_attitude(self, t: float, h: float) -> None:
        """The standalone RVs' attitudes over t -> t + h (states at t; attitude type thrust, D1 Q2-Q4): the
        commanded acceleration (burns, PN bounded by the class, Singer; gravity not counted), from
        rv_launch.thrust_min_mps2 on the nose toward it, else the seeker on the target of its pn manoeuvre, else
        held; slews bounded by the RV agility (slew_rate_dps, slew_accel_dps2); all the rows in one call of
        fast.thrust_attitude_all (on all the cores from sim.parallel_min_rows rows). The trajectory is not changed
        (V1)."""
        tr = self.thr_rows
        if not len(tr) or h <= 0.0:
            return
        self._thrust_start()
        rows = tr[self.active[tr] & self.spawned[tr]]
        if not len(rows):
            return
        k = kl.RV
        args = (self.x, self.rv_m, self.rv_w, rows.astype(np.int64), self._thrust_burns(rows, t), self.a_sing,
                self.pn_on, self.pn_tgt, self.active, self.has_pn, self.pn_n, self.a_max, float(h),
                float(k.thrust_min_mps2), math.radians(k.slew_accel_dps2), math.radians(k.slew_rate_dps))
        if fast.USE_NUMBA and len(rows) >= self.par_min_rows:   # on all the cores, the same bits
            with fast.PAR_LOCK:
                fast.thrust_attitude_par(*args)
        else:
            fast.thrust_attitude_all(*args)

    def _rv_burning(self, t0: float, act: np.ndarray) -> np.ndarray:
        """The launched RVs with a thrust (motor or DACS) over the current sub-step (rows)."""
        kr = self.rv_rows
        if not len(kr):
            return kr
        return kr[act[kr] & self.rv_on[kr]]

    def _impulses(self, t: float) -> None:
        lo, hi = np.searchsorted(self.imp_t, t - 1e-9), np.searchsorted(self.imp_t, t + 1e-9, side="right")
        for _t, i, m in self.imp[lo:hi]:
            if self.active[i]:
                dv = 1e-3 * np.asarray(m["dv_mps"], float)
                self.x[i, 3:] += frame_matrix(m["frame"], self.x[i, :3], self.x[i, 3:], self.axes) @ dv

    # ------------------------------------------------------------------ the forces and the integration
    def _accel(self, t0: float, tb: float, xs: np.ndarray, act: np.ndarray) -> np.ndarray:
        """d/dt of the active states xs (k, 6) at tb, during a sub-step that starts at t0 (burns decided at t0)."""
        body, third, n, axes = self.body, self.third, self.n, self.axes
        r, v = xs[:, :3], xs[:, 3:]
        if fast.USE_NUMBA:                            # compiled: gravity, J2, Singer and the other bodies at once
            tpos, tmu = (third.positions(tb), third.mu) if third is not None else (_NO_BODIES, _NO_MU)
            args = (np.ascontiguousarray(r), np.ascontiguousarray(self.a_sing[act]), body.mu, float(body.j2),
                    body.r_eq_km, body.pole, tpos, tmu)
            if len(r) >= self.par_min_rows:           # C2: on all the cores, the same bits
                with fast.PAR_LOCK:
                    a = fast.gravity_par(*args)
            else:
                a = fast.gravity(*args)
        else:
            a = body.accel(r) + self.a_sing[act]
            if third is not None:
                a = a + third.accel(r, tb)
        rows_act = np.flatnonzero(act)
        b_row = self.b_row
        if len(b_row):                                # the burns running at t0, on the active rows
            pos = np.full(n, -1)
            pos[rows_act] = np.arange(len(rows_act))
            run = (self.b_t0 - 1e-9 <= t0) & (t0 < self.b_t1 - 1e-9) & (pos[b_row] >= 0)
            if run.any():
                ks = pos[b_row[run]]
                acc = self.b_acc[run].copy()
                fr = self.b_frame[run]
                for name in ("rtn", "pnr"):
                    rt = fr == name
                    if rt.any():
                        acc[rt] = np.einsum("nij,nj->ni", frame_matrix(name, r[ks[rt]], v[ks[rt]], axes), acc[rt])
                rt = fr == "inertial"
                acc[rt] = acc[rt] @ axes.T
                np.add.at(a, ks, acc)
        kb = self._rv_burning(t0, act)
        if len(kb):                                   # C3-C4: the launched RVs' motor and DACS (_rv_control)
            pos = np.full(n, -1)
            pos[rows_act] = np.arange(len(rows_act))
            a[pos[kb]] += self.rv_acc[kb]
        on = np.flatnonzero(self.pn_on[rows_act])
        if len(on):                                   # each guided row toward its target, when the target exists
            where = np.full(n, -1)
            where[rows_act] = np.arange(len(rows_act))
            tg = where[self.pn_tgt[rows_act[on]]]
            on, tg = on[tg >= 0], tg[tg >= 0]
        if len(on) and fast.USE_NUMBA:                # compiled PN command
            fast.pn_command(a, np.ascontiguousarray(r), np.ascontiguousarray(v), on, tg, self.pn_n[rows_act[on]],
                            self.a_max[rows_act[on]])
        elif len(on):
            los = r[tg] - r[on]                                       # object -> target
            vrel = v[tg] - v[on]
            rn2 = np.einsum("ij,ij->i", los, los)
            rn = np.sqrt(rn2)
            omega = np.cross(los, vrel) / rn2[:, None]
            vc = -np.einsum("ij,ij->i", los, vrel) / rn
            cmd = self.pn_n[rows_act[on]][:, None] * vc[:, None] * np.cross(omega, los / rn[:, None])
            nm = np.linalg.norm(cmd, axis=1)
            lim = self.a_max[rows_act[on]]
            cmd *= np.where(nm > lim, lim / np.maximum(nm, 1e-300), 1.0)[:, None]
            a[on] += cmd
        onx = np.flatnonzero(self.pn_on[rows_act] & self.rv_ext[rows_act])
        if len(onx):                                  # RV-2: the supplied-target rows (never an index into r / v)
            tsx, okx = self._tgt_states(rows_act[onx], t0)
            onx, tsx = onx[okx], tsx[okx]
            if len(onx):
                if fast.USE_NUMBA:
                    fast.pn_command_x(a, np.ascontiguousarray(r), np.ascontiguousarray(v), onx,
                                      np.ascontiguousarray(tsx), self.pn_n[rows_act[onx]],
                                      self.a_max[rows_act[onx]])
                else:
                    los = tsx[:, :3] - r[onx]                       # object -> target (as pn_command_x)
                    vrel = tsx[:, 3:] - v[onx]
                    rn2 = np.einsum("ij,ij->i", los, los)
                    rn = np.sqrt(rn2)
                    omega = np.cross(los, vrel) / rn2[:, None]
                    vc = -np.einsum("ij,ij->i", los, vrel) / rn
                    cmd = self.pn_n[rows_act[onx]][:, None] * vc[:, None] * np.cross(omega, los / rn[:, None])
                    nm = np.linalg.norm(cmd, axis=1)
                    lim = self.a_max[rows_act[onx]]
                    cmd *= np.where(nm > lim, lim / np.maximum(nm, 1e-300), 1.0)[:, None]
                    a[onx] += cmd
        return np.concatenate([v, a], axis=1)

    def _rk4(self, t0: float, h: float) -> None:
        act = self.active.copy()
        if fast.USE_NUMBA:
            extra = self._held_accel(t0, act)
            if extra is not False:                    # C3: the whole step compiled (no burn: the same bits; RTT-1a
                self._rk4_compiled(t0, h, act, extra)  # task 4: the held thrusts too, to rounding)
                return
        y = self.x[act]
        k1 = self._accel(t0, t0, y, act)
        k2 = self._accel(t0, t0 + 0.5 * h, y + 0.5 * h * k1, act)
        k3 = self._accel(t0, t0 + 0.5 * h, y + 0.5 * h * k2, act)
        k4 = self._accel(t0, t0 + h, y + h * k3, act)
        self.x[act] = y + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

    def _burning(self, t0: float, act: np.ndarray) -> bool:
        """A burn of an active row, or a launched RV's motor, runs at t0 (the step then goes the numpy way, _accel)."""
        if len(self._rv_burning(t0, act)):
            return True
        b_row = self.b_row
        if not len(b_row):
            return False
        return bool(((self.b_t0 - 1e-9 <= t0) & (t0 < self.b_t1 - 1e-9) & act[b_row]).any())

    def _held_accel(self, t0: float, act: np.ndarray):
        """The accelerations held over the sub-step from t0 on the active rows ((k, 3) km/s2, in their order): the
        launched RVs' motor and DACS (rv_acc) and the running inertial burns; None when there is none; False when a
        burn in a frame turning with the state (rtn, pnr) runs (the step then goes the numpy way, _accel) (RTT-1a
        task 4, user 15 December 2026)."""
        extra, pos = None, None
        b_row = self.b_row
        if len(b_row):
            run = (self.b_t0 - 1e-9 <= t0) & (t0 < self.b_t1 - 1e-9) & act[b_row]
            if run.any():
                if (self.b_frame[run] != "inertial").any():
                    return False
                rows_act = np.flatnonzero(act)
                pos = np.full(self.n, -1)
                pos[rows_act] = np.arange(len(rows_act))
                extra = np.zeros((len(rows_act), 3))
                np.add.at(extra, pos[b_row[run]], self.b_acc[run] @ self.axes.T)
        kb = self._rv_burning(t0, act)
        if len(kb):
            if extra is None:
                rows_act = np.flatnonzero(act)
                pos = np.full(self.n, -1)
                pos[rows_act] = np.arange(len(rows_act))
                extra = np.zeros((len(rows_act), 3))
            extra[pos[kb]] += self.rv_acc[kb]
        return extra

    def _rk4_compiled(self, t0: float, h: float, act: np.ndarray, extra: Optional[np.ndarray] = None) -> None:
        """_rk4 by fast.rk4_step (C3): the guided rows and their targets, the other bodies at the step's three
        instants and the Singer accelerations gathered once for the four stages (_accel does it at each); the rows'
        part kept from step to step while the active and guided rows stay the same (P3, user 8 November 2026)."""
        third = self.third
        key = (act.tobytes(), self.pn_on.tobytes())
        glue = self._glue
        if glue is None or glue[0] != key:
            glue = self._glue = (key,) + self._rk4_rows_glue(act)
        _key, rows_act, on, tg, gain, lim, onx, gainx, limx, a_sing, par = glue
        tsx = _NO_TGS                                   # (RV-2: the supplied targets' states at t0, filtered per call)
        if len(onx):
            tsx_all, okx = self._tgt_states(rows_act[onx], t0)
            onx, gainx, limx = onx[okx], gainx[okx], limx[okx]
            tsx = np.ascontiguousarray(tsx_all[okx])
        if self.sing:                                 # (Singer: new accelerations at each step)
            a_sing = np.ascontiguousarray(self.a_sing[act])
        if third is not None:
            tpos3, tmu = third.positions3(t0, h), third.mu
        else:
            tpos3, tmu = np.zeros((3, 0, 3)), _NO_MU
        b = self.body
        has_extra = extra is not None
        args = (self.x, rows_act, float(h), tpos3, tmu, b.mu, float(b.j2), b.r_eq_km, b.pole, a_sing, on, tg, gain,
                lim, np.ascontiguousarray(onx), tsx, np.ascontiguousarray(gainx), np.ascontiguousarray(limx), par,
                extra if has_extra else _NO_EXTRA, has_extra)
        if par:
            with fast.PAR_LOCK:
                fast.rk4_step(*args)
        else:
            fast.rk4_step(*args)

    def _rk4_rows_glue(self, act: np.ndarray) -> tuple:
        """The rows' arguments of fast.rk4_step for the active rows act: (active rows, guided ones among them and
        their targets' places in it, their gains and acceleration bounds, the guided ones toward a supplied target
        (RV-2: their states per call), the Singer accelerations, parallel)."""
        rows_act = np.flatnonzero(act)
        on = np.flatnonzero(self.pn_on[rows_act])
        onx = on[self.rv_ext[rows_act[on]]]           # RV-2: a supplied target is never a place in the active rows
        if len(on):
            where = np.full(self.n, -1)
            where[rows_act] = np.arange(len(rows_act))
            tg = where[self.pn_tgt[rows_act[on]]]
            keep = ~self.rv_ext[rows_act[on]]
            on, tg = on[keep][tg[keep] >= 0], tg[keep][tg[keep] >= 0]
        else:
            tg = on
        return (rows_act, on.astype(np.int64), tg.astype(np.int64), np.ascontiguousarray(self.pn_n[rows_act[on]]),
                np.ascontiguousarray(self.a_max[rows_act[on]]), onx.astype(np.int64),
                np.ascontiguousarray(self.pn_n[rows_act[onx]]), np.ascontiguousarray(self.a_max[rows_act[onx]]),
                np.ascontiguousarray(self.a_sing[act]), len(rows_act) >= self.par_min_rows)

    def _pn_update(self, t: float, prev: np.ndarray, t0: Optional[float] = None) -> None:
        """Start PN (time or range), end it when the range opens; miss = closest approach of the step (linear); all
        the guided rows at once. t: the step's end, its start's states in prev; t0: the step's start (RV-2: the
        supplied targets' states asked of the supplier at t0 and t; defaults to t: both the same)."""
        pn_rows, x, active = self.pn_rows, self.x, self.active
        if not len(pn_rows):
            return
        tgs, tok = self._tgt_states(pn_rows, t)
        if fast.USE_NUMBA:                            # compiled, the selection too (P3): the same steps row by row
            tgp, _ = self._tgt_states(pn_rows, t if t0 is None else t0, x=prev)
            fast.pn_update_all(x, prev, pn_rows, np.ascontiguousarray(tgs), np.ascontiguousarray(tgp),
                               np.ascontiguousarray(tok), active, t, self.pn_t, self.pn_r0, self.pn_on,
                               self.pn_done, self.t_pn, self.miss)
            return
        sel = pn_rows[active[pn_rows] & ~self.pn_done[pn_rows] & tok]     # (the target known at t)
        if not len(sel):
            return
        k_t = np.searchsorted(pn_rows, sel)
        ts = tgs[k_t]
        tp = self._tgt_states(sel, t if t0 is None else t0, x=prev)[0]
        was_on = self.pn_on[sel]
        los = ts[:, :3] - x[sel, :3]
        off = sel[~was_on]
        if len(off):                                  # not guided yet: start at its time or within its range
            rng_km = np.sqrt(np.einsum("ij,ij->i", los[~was_on], los[~was_on]))
            start = np.where(np.isfinite(self.pn_t[k_t[~was_on]]), t >= self.pn_t[k_t[~was_on]] - 1e-9,
                             rng_km <= self.pn_r0[k_t[~was_on]])
            self.pn_on[off[start]] = True
            self.t_pn[off[start]] = t
        g = sel[was_on]
        if len(g):                                    # guided: the step's closest approach, the end when it opens
            d0 = tp[was_on][:, :3] - prev[g, :3]
            d1 = los[was_on]
            dd = d1 - d0
            u = np.clip(-np.einsum("ij,ij->i", d0, dd) / np.maximum(np.einsum("ij,ij->i", dd, dd), 1e-300), 0.0, 1.0)
            c = d0 + u[:, None] * dd
            closest = np.sqrt(np.einsum("ij,ij->i", c, c))
            self.miss[g] = np.where(np.isfinite(self.miss[g]), np.minimum(self.miss[g], closest), closest)
            opens = np.einsum("ij,ij->i", d1, ts[was_on][:, 3:] - x[g, 3:]) > 0.0   # range rate > 0: it opens
            self.pn_on[g[opens]] = False
            self.pn_done[g[opens]] = True

    def _impacts(self, t: float) -> bool:
        """The rows below the surface at t marked impacted; True when the ship is (the run ends: it stays
        active for its last record)."""
        if fast.USE_NUMBA:                            # compiled (P3), the same norm to the bit
            return bool(fast.impacts(self.x, self.active, float(self.body.radius_km), float(t), self.t_impact))
        r = np.linalg.norm(self.x[:, :3], axis=1)
        hit = self.active & (r < self.body.radius_km)
        if hit.any():
            self.t_impact[hit] = t
            self.active[hit & (np.arange(self.n) > 0)] = False
        return bool(hit[0])

    # ------------------------------------------------------------------ the record
    def _ensure_log(self, j: int) -> None:
        """DW-1 (G3): the record's capacity at least j + 1 records, doubled as often as needed (the arrays replaced:
        the views a reader holds stay valid on the former ones)."""
        n = len(self.t_log)
        if j < n:
            return
        m = n
        while m <= j:
            m *= 2
        m = max(min(m, self.n_log_full), j + 1)

        def bigger(a, fill):
            out = np.full((m,) + a.shape[1:], fill, a.dtype)
            out[:n] = a
            return out
        self.t_log = bigger(self.t_log, np.nan)
        self.r_log, self.v_log = bigger(self.r_log, np.nan), bigger(self.v_log, np.nan)
        self.att_q = bigger(self.att_q, np.nan)

    def _record(self, j: int, t: float) -> None:
        """Record j, each row built whole then written at once (user, 15 December 2026: the record may be read
        from another process while a seek or a live event writes it again, truth/shared.py: a reader still on
        the former record sees whole rows, never a row half emptied)."""
        self._ensure_log(j)
        ex = self.active & (self.t_appear <= t + 1e-9)
        r_row = np.full(self.r_log.shape[1:], np.nan)
        v_row = np.full(self.v_log.shape[1:], np.nan)
        r_row[ex], v_row[ex] = self.x[ex, :3], self.x[ex, 3:]
        q_row = np.full(self.att_q.shape[1:], np.nan)
        for jj, i in enumerate(self.att_rows):
            if self.flyers[i].m is not None and self.active[i]:
                q_row[jj] = self.flyers[i].quat()
        self._thrust_start()
        na = len(self.att_rows)
        kc = self.att_rv
        if len(kc):                                       # the RVs' attitudes (D1), in one call
            ok = self.active[kc] & self.spawned[kc] & np.isfinite(self.rv_m[kc, 0, 0])
            fast.quats_of(self.rv_m, kc, ok, q_row[na:])
        self.r_log[j], self.v_log[j], self.att_q[j] = r_row, v_row, q_row
        self.t_log[j] = t

    # ------------------------------------------------------------------ checkpoints (L2)
    _STATE = ("x", "active", "spawned", "t_appear", "t_impact", "t_pn", "miss", "pn_on", "pn_done", "a_sing",
              "rv_block", "rv_cell", "rv_nose", "rv_m", "rv_w", "rv_dir", "rv_t_po", "rv_acc", "rv_on",
              "rv_dacs", "rv_t_sd")
    _FLEET = ("M", "W", "phi", "err", "has", "reached", "lost", "flags")

    def checkpoint(self) -> dict:
        """The full state of the fleet now (fork RADARv6_RS, live architecture L2): states, appearances, impacts,
        guidance, Singer and its generators, attitudes (waypoint, slew, events), the clock and the record's length.
        The event pointer, the rows still to appear and the current waypoints' arrays are not kept: restore() takes
        them again from the scenario (an edited one too, L3)."""
        ids = [w.id for w in self.rows]
        ck = {k: getattr(self, k).copy() for k in self._STATE}
        ck.update(ids=ids, t=self.t, k=self.k, now=self.now, j_log=self.j_log, done=self.done,
                  rngs={ids[i]: copy.deepcopy(g.bit_generator.state) for i, g in self.rngs.items()},
                  flyers={ids[i]: (f.k, copy.deepcopy(f.events)) for i, f in self.flyers.items()})
        if self.fleet is not None:
            ck["fleet_ids"] = [ids[f.row] for f in self.fleet.flyers]
            ck["fleet"] = {k: getattr(self.fleet, k).copy() for k in self._FLEET}
        else:
            ck["own"] = {ids[i]: (None if f.m is None else f.m.copy(), np.array(f.w, float).copy(), f.reached,
                                  f.lost, f._err_deg) for i, f in self.flyers.items()}
        return ck

    def checkpoint_before(self, t: float) -> dict:
        """The last checkpoint at or before t (the first one, t = 0, at least)."""
        ts = [c["t"] for c in self.checkpoints]
        return self.checkpoints[max(0, int(np.searchsorted(ts, t + 1e-9, side="right")) - 1)]

    def restore(self, ck: dict, source: Optional["LiveSim"] = None) -> None:
        """Back to the state of the checkpoint ck (one of this run's, or of a run of the same rows): the record and
        the checkpoints after it dropped, the run goes on from there with the same results as in one stretch.
        source: the run ck comes from, when it is another one (L3: the scenario edited after ck); its record and
        checkpoints up to ck are taken over (the past before an edit stays right)."""
        ids = [w.id for w in self.rows]
        self._glue = None
        here = {oid: i for i, oid in enumerate(ids)}
        old = {oid: i for i, oid in enumerate(ck["ids"])}
        new_rows = np.array([i for i, oid in enumerate(ids) if oid in old], int)     # the rows the checkpoint has
        old_rows = np.array([old[ids[i]] for i in new_rows], int)
        if source is not None and source is not self:
            j = ck["j_log"]
            self._ensure_log(j)
            src = {w.id: i for i, w in enumerate(source.rows)}
            cols = np.array([i for i, oid in enumerate(ids) if oid in src], int)
            scol = np.array([src[ids[i]] for i in cols], int)
            self.t_log[:j] = source.t_log[:j]
            self.r_log[:j] = np.nan
            self.v_log[:j] = np.nan
            self.r_log[:j, cols], self.v_log[:j, cols] = source.r_log[:j, scol], source.v_log[:j, scol]
            satt = {source.rows[i].id: jj for jj, i in enumerate(source.att_cols)}
            self.att_q[:j] = np.nan
            for jj, i in enumerate(self.att_cols):
                if ids[i] in satt:
                    self.att_q[:j, jj] = source.att_q[:j, satt[ids[i]]]
            self.checkpoints = [c for c in source.checkpoints if c["t"] <= ck["t"] + 1e-9]
        # the rows the checkpoint does not have appear after it (sim/live.first_change): as before they exist
        fresh = np.ones(self.n, bool)
        fresh[new_rows] = False
        self.x[fresh] = np.nan
        self.active[fresh] = self.spawned[fresh] = self.pn_on[fresh] = self.pn_done[fresh] = False
        self.t_appear[fresh] = [self.rows[i].t_appear for i in np.flatnonzero(fresh)]
        self.t_impact[fresh] = self.t_pn[fresh] = self.miss[fresh] = np.nan
        sing_fresh = [i for i in self.sing if fresh[i]]
        self.a_sing[fresh] = 0.0
        # DW-1 (user, 15 December 2026): a row the checkpoint does not have (an object added to the run, a live
        # event) takes its Singer state as in a run holding it from the start: its first draw, then one update per
        # step up to the checkpoint (every row's generator advances at every step, spawned or not)
        for i in sing_fresh:
            s, tau = self.rows[i].singer
            g = self.rngs[i] = np.random.default_rng(row_seed(self.seed, SEED_SINGER, self.rows[i].id))
            a = s * g.standard_normal(3)
            for kk in range(int(ck["k"])):
                t0, t1 = kk * self.dt, min((kk + 1) * self.dt, self.duration)
                f = math.exp(-(t1 - t0) / tau)
                a = f * a + s * math.sqrt(1.0 - f * f) * g.standard_normal(3)
            self.a_sing[i] = a
        self.rv_block[fresh], self.rv_cell[fresh], self.rv_nose[fresh] = 0, -1, np.nan
        self.rv_m[fresh], self.rv_w[fresh], self.rv_dir[fresh], self.rv_t_po[fresh] = np.nan, 0.0, 0.0, np.nan
        self.rv_acc[fresh], self.rv_on[fresh], self.rv_dacs[fresh] = 0.0, False, 0.0
        for k in self._STATE:
            getattr(self, k)[new_rows] = ck[k][old_rows]
        late = np.array([w.late for w in self.rows], bool) & self.spawned
        spec_t = np.array([w.t_appear for w in self.rows])
        self.t_appear[~late] = spec_t[~late]              # (appearance times of the scenario given, edited ones too)
        self.t, self.k, self.now, self.j_log, self.done = ck["t"], ck["k"], ck["now"], ck["j_log"], ck["done"]
        for oid, state in ck["rngs"].items():
            if oid in here and here[oid] in self.rngs:
                self.rngs[here[oid]].bit_generator.state = copy.deepcopy(state)
        for oid, (k, events) in ck["flyers"].items():
            if oid in here and here[oid] in self.flyers:
                self.flyers[here[oid]].k, self.flyers[here[oid]].events = k, copy.deepcopy(events)
        if self.fleet is not None:
            mine = {ids[f.row]: j for j, f in enumerate(self.fleet.flyers)}
            for jo, oid in enumerate(ck.get("fleet_ids", [])):
                if oid in mine:
                    for k, a in ck["fleet"].items():
                        getattr(self.fleet, k)[mine[oid]] = a[jo]
            for j in range(len(self.fleet.flyers)):
                self.fleet._load(j)
        else:
            for oid, (m, w, reached, lost, err) in ck.get("own", {}).items():
                if oid in here and here[oid] in self.flyers:
                    f = self.flyers[here[oid]]
                    f.m, f.w = (None if m is None else m.copy()), w.copy()
                    f.reached, f.lost, f._err_deg = reached, lost, err
        late = np.array([w.late for w in self.rows], bool)
        self.pending = np.flatnonzero(late & ~self.spawned)
        self.e_ptr = int(np.searchsorted(self.events, self.t - 1e-6))   # (the step skips those up to its start)
        # the record after the checkpoint is no longer emptied here (user, 15 December 2026: a reader in another
        # process still on the former record read NaN rows, the ship's attitude None): every read stops at j_log,
        # and _record writes each row whole again as the run goes on
        self.checkpoints = [c for c in self.checkpoints if c["t"] <= self.t + 1e-9]
        if not self.checkpoints or self.checkpoints[-1]["t"] < self.t - 1e-9:
            self.checkpoints.append(ck)
        self._tgt_memo = {}                          # (audit 5 P8: states memoised over a step are of the discarded
                                                     #  stretch, the future recomputed with the picture as it is now)

    # ------------------------------------------------------------------ advancing
    def step(self) -> bool:
        """One step (meta.step_s, split at the events inside it); False once the run is over (end date, ship lost)."""
        if self.done:
            return False
        self._tgt_memo = {}                          # (audit 5 P8: the supplier's states over this step only)
        k, dt, x, active = self.k, self.dt, self.x, self.active
        events = self.events
        t0, t1 = k * dt, min((k + 1) * dt, self.duration)
        prev = x.copy()
        self.now = t0
        if self.fleet is not None:                        # attitudes advanced on the states at the step start
            self.fleet.step(t0, t1 - t0, x, active)
        else:
            for i in self.att_rows:
                if active[i] and self.flyers[i].m is not None:
                    self.flyers[i].step(t0, t1 - t0, x[i, :3], x[i, 3:], self._tpos)
        self._thrust_attitude(t0, t1 - t0)                # (D1: the standalone RVs, the same way)
        t = t0
        while self.e_ptr < len(events) and events[self.e_ptr] <= t0 + 1e-9:
            self.e_ptr += 1
        while True:                                       # sub-steps split at the events inside the step
            t_end = events[self.e_ptr] if self.e_ptr < len(events) and events[self.e_ptr] < t1 - 1e-9 else t1
            cut = False
            if self._rv_turning(t) and t_end > t + kl.RV.turn_step_s + 1e-9:
                t_end, cut = t + kl.RV.turn_step_s, True   # C3: an RV under thrust turning: finer sub-steps
            if t_end > t + 1e-12:
                self._rv_selfdestructs(t)              # (RV-4: a lost track's RV, its deadline come)
                self._rv_control(t, t_end - t)
                self._rk4(t, t_end - t)
            t = t_end
            if t >= t1 - 1e-12:
                break
            if cut:
                continue
            self.e_ptr += 1
            self._spawn(t)
            self._impulses(t)
            if self._impacts(t):
                break
        self.k = k + 1
        if np.isfinite(self.t_impact[0]):                 # the ship met the surface: the run ends there
            self._record(self.j_log, t)
            self.j_log += 1
            self.t, self.done = t, True
            return False
        self._spawn(t1)
        if self.e_ptr < len(events) and abs(events[self.e_ptr] - t1) < 1e-9:
            self._impulses(t1)
        for i in self.sing:                               # Singer: exact Gauss-Markov update over the step
            s, tau = self.rows[i].singer
            f = math.exp(-(t1 - t0) / tau)
            self.a_sing[i] = f * self.a_sing[i] + s * math.sqrt(1.0 - f * f) * self.rngs[i].standard_normal(3)
        ship_lost = self._impacts(t1)
        self._pn_update(t1, prev, t0)
        if ship_lost or (k + 1) % self.n_log_every == 0 or k == self.n_steps - 1:
            self._record(self.j_log, t1)
            self.j_log += 1
        self.t = t1
        self.done = ship_lost or self.k >= self.n_steps
        if not self.done and self.k % self.n_ck_every == 0:
            self.checkpoints.append(self.checkpoint())
        return not self.done

    def advance_to(self, t: float, progress_cb=None) -> None:
        """Steps until the states reach t (or the run is over)."""
        while not self.done and self.t < t - 1e-9:
            self.step()
            if progress_cb and (self.k - 1) % 1000 == 0:
                progress_cb(self.k - 1, self.n_steps)

    def run(self, progress_cb=None) -> "LiveSim":
        """To the end date (or the ship's impact)."""
        if self.endless:
            raise ValueError("the scenario has no end date (meta.duration_s): a run to its end is not possible")
        self.advance_to(self.duration, progress_cb)
        return self

    def truth(self) -> Truth:
        """The record so far (views of the record arrays: they grow as the run goes on)."""
        j, rows = self.j_log, self.rows
        return Truth(body=self.body, ids=[w.id for w in rows], classes=[w.cls for w in rows], t_s=self.t_log[:j],
                     r_km=self.r_log[:j], v_kms=self.v_log[:j], t_appear_s=self.t_appear, t_impact_s=self.t_impact,
                     t_pn_start_s=self.t_pn, miss_km=self.miss, group_of=[w.group for w in rows],
                     att_ids=[rows[i].id for i in self.att_cols], att_t_s=self.t_log[:j].copy(),
                     att_q=self.att_q[:j],
                     att_events=[dict(e, id=rows[i].id) for i in self.att_rows for e in self.flyers[i].events],
                     rv=self.rv_record(), att_jit=self._att_jit())

    def _att_jit(self) -> np.ndarray:
        """The pointing jitter terms of the attitude columns (section 9 of RV_flight_specification.md): an RV's
        (class RV: launched, standalone, flying waypoints), zero amplitudes for the other bodies."""
        ids = tuple(self.rows[i].id for i in self.att_cols)
        rv = tuple(self.rows[i].cls == "RV" for i in self.att_cols)
        return _jit_terms(self.seed, ids, rv, kpt.KP)

    def rv_record(self) -> Dict[str, dict]:
        """The record of each launched RV at the current time (step C5, point C7): times reached so far (None
        before), delta-v spent by the motor (25 g over the burn run so far, up to an impact) and the DACS, budget
        empty, miss distance in m (the guided rows' miss_km x 1000), pn_done (guidance ended, range opening),
        self_destruct_time_s."""
        k = kl.RV
        out: Dict[str, dict] = {}

        def when(v: float, now: float) -> Optional[float]:
            return float(v) if math.isfinite(v) and v <= now + 1e-9 else None
        for i in self.rv_rows.tolist():
            w = self.rows[i]
            owner, la, _j = w.launch
            gone = self.spawned[i] and not math.isfinite(self.rv_nose[i, 0])    # the launcher was gone: no launch
            launched = bool(self.spawned[i]) and not gone
            now = self.t
            for cap in (self.t_impact[i], self.rv_t_sd[i]):          # (RV-4: an RV's life caps at its self-destruct)
                if math.isfinite(float(cap)):
                    now = min(now, float(cap))
            burn = max(0.0, min(now, self.rv_t_end[i]) - self.rv_t_ign[i]) if launched else 0.0
            dacs = float(self.rv_dacs[i])
            out[w.id] = {
                "launcher": owner, "target": scn.target_ref(la)[1],
                "block": int(self.rv_block[i]) if self.rv_block[i] else None,
                "cell": int(self.rv_cell[i]) if self.rv_cell[i] >= 0 else None,
                "launched": launched,
                "launch_time_s": float(self.t_appear[i]) if launched else None,
                "ignition_time_s": when(self.rv_t_ign[i], now) if launched else None,
                "pitchover_end_time_s": when(self.rv_t_po[i], now),
                "motor_end_time_s": when(self.rv_t_end[i], now) if launched else None,
                "motor_dv_used_mps": float(self.rv_g[i]) * burn,
                "dacs_dv_used_mps": dacs,
                "dacs_budget_empty": dacs >= k.dacs_dv_mps - 1e-6,
                "miss_distance_m": 1e3 * float(self.miss[i]) if math.isfinite(self.miss[i]) else None,
                "pn_done": bool(self.pn_done[i]),
                "self_destruct_time_s": when(self.rv_t_sd[i], now)}
        return out


def propagate(sc: dict, progress_cb=None) -> Truth:
    """The truth of a normalised scenario (truth.scenario.load): LiveSim run to the end."""
    return LiveSim(sc).run(progress_cb).truth()
