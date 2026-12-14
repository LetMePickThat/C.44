#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ATTITUDE -- attitudes flown by waypoints (roadmap step 6.3, pass S3a; framing G1-G2 validated by the user on
28 October 2026). The ownship, and the objects of classes SHIP and RV, fly a list of waypoints:

  WAYPOINT  {"t_s": start of the slew (the first point: 0, the initial attitude, no slew),
             "rate_dps": slew rate (not on the first point; at most repointing.rate_max_dps),
             "attitude": ATTITUDE}
  ATTITUDE  {"type": "fixed", "frame": "orbital" | "inertial", "yaw_deg", "pitch_deg", "roll_deg"}
          | {"type": "prograde" | "retrograde" | "normal+" | "normal-" | "radial_out" | "radial_in", "roll_deg"}
          | {"type": "target", "id": object id ("ship" for an object aiming at the ownship) or a launched RV
             "<launcher>/RV#<k>" not of the body's own (user, 14 December 2026), "roll_deg"}
             (the target must exist at the waypoint's time: an RV from its launch; once gone, "target missing")

Axes of a flying body (user): Z the roll axis (the nose; the four radar faces of the ownship lie around it, the ship
frame of step 3.0), the XZ plane its "horizontal" (roll 0 = wings flat), the attitude measured against the orbital
plane:
  - orbital reference (yaw = pitch = roll = 0): Z along track T = N x R, Y = the orbit normal N = r x v, X = -R
    (toward the central body); the XZ plane is the orbital plane;
  - angles in the aircraft order: yaw about Y (positive: nose toward +X), then pitch about the new X (positive: nose
    up, toward +Y), then roll about the new Z (positive: +X wing down); "inertial": the same angles from the central body's equatorial axes;
  - a direction attitude (prograde = +v, normal+ = +N, radial_out = +R, target = line of sight, ...) puts Z along the
    direction and X in the orbital plane (X = N x Z; for a direction along the normal, X along the velocity), then
    roll_deg about Z.
Slews (G1): from t_s the body turns toward the waypoint's attitude, then holds it (follows it when it moves) until the
next point. One law at every step: a follower limited in angular acceleration (repointing.accel_max_dps2) and in rate
(the point's rate_dps until the attitude is reached, then repointing.rate_max_dps to follow it), with the attitude's
own rate fed forward: toward a fixed attitude it is the trapezoid, toward a moving one it follows and saturates by
itself. Logged events: a slew not finished when the next point starts, a held attitude lost by more than
HOLD_TOL_DEG (rate or acceleration limit), a target that does not exist. Bounds per class (limits()): the ownship
and SHIP the ownship's repointing.* (user, 28 October 2026), RV the RV agility sim.rv_launch.slew_rate_dps /
slew_accel_dps2 (360 deg/s, 360 deg/s2; step D1-Q5 of Documentation/truth/RV_flight_specification.md, 6 December 2026).
"""
from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from radar.rf import frames
from infra.params import P

from . import fast
from . import rv_launch as kl

TYPES = ("fixed", "prograde", "retrograde", "normal+", "normal-", "radial_out", "radial_in", "target")
FIXED_FRAMES = ("orbital", "inertial")
KINDS = {"prograde": 2, "retrograde": 3, "normal+": 4, "normal-": 5, "radial_out": 6, "radial_in": 7, "target": 8}
                                                    # (sim/fast._goal; 0 and 1: fixed, orbital and inertial)
FLYING_CLASSES = ("SHIP", "RV")                    # object classes that may fly waypoints (user)
RATE_MAX_DPS = float(P.get("repointing.rate_max_dps"))
ACCEL_MAX_DPS2 = float(P.get("repointing.accel_max_dps2"))
REACHED_TOL_DEG = 0.01                              # the slew is over below this error (then the rate limit is the max)
HOLD_TOL_DEG = 0.1                                  # a held attitude farther than this is logged


def limits(cls: str = "") -> Tuple[float, float]:
    """(rate_max_dps, accel_max_dps2) of a body flying waypoints: the RV agility for the class RV (D1-Q5), else the
    ownship's repointing limits (the ownship, SHIP)."""
    if cls == "RV":
        return float(kl.RV.slew_rate_dps), float(kl.RV.slew_accel_dps2)
    return RATE_MAX_DPS, ACCEL_MAX_DPS2


# ----------------------------------------------------------------------------- rotations
def rot_x(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def rot_y(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def cross3(a, b) -> np.ndarray:
    """a x b of two 3-vectors (np.cross costs ~20 us on 3 components: the attitudes call it at every step; speed of
    the propagation, user, 29 October 2026)."""
    a0, a1, a2 = float(a[0]), float(a[1]), float(a[2])
    b0, b1, b2 = float(b[0]), float(b[1]), float(b[2])
    return np.array([a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0])


def norm3(a) -> float:
    """|a| of a 3-vector (as cross3: np.linalg.norm is slow on 3 components)."""
    a0, a1, a2 = float(a[0]), float(a[1]), float(a[2])
    return math.sqrt(a0 * a0 + a1 * a1 + a2 * a2)


def rot_z(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def euler(yaw_deg: float, pitch_deg: float, roll_deg: float) -> np.ndarray:
    """Body -> reference matrix of yaw (about Y, nose toward +X), pitch (about X, nose up toward +Y), roll (about Z,
    +X wing down), in that order."""
    return rot_y(math.radians(yaw_deg)) @ rot_x(-math.radians(pitch_deg)) @ rot_z(-math.radians(roll_deg))


def rotvec(m: np.ndarray) -> np.ndarray:
    """Rotation vector (axis x angle, rad) of a rotation matrix."""
    c = max(-1.0, min(1.0, (np.trace(m) - 1.0) / 2.0))
    a = math.acos(c)
    if a < 1e-9:
        return 0.5 * np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])
    if a > math.pi - 1e-6:                                   # near 180 deg: axis from the symmetric part
        b = (m + np.eye(3)) / 2.0
        k = int(np.argmax(np.diag(b)))
        ax = b[:, k] / math.sqrt(max(b[k, k], 1e-300))
        return ax * a
    return a / (2.0 * math.sin(a)) * np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])


def expm(w: np.ndarray) -> np.ndarray:
    """Rotation matrix of a rotation vector (Rodrigues)."""
    a = norm3(w)
    if a < 1e-12:
        return np.eye(3)
    k = w / a
    kx = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(a) * kx + (1.0 - math.cos(a)) * (kx @ kx)


def angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    """Angle between two attitudes (deg)."""
    return math.degrees(norm3(rotvec(a @ b.T)))


def slerp(q0: np.ndarray, q1: np.ndarray, u: float) -> np.ndarray:
    d = float(q0 @ q1)
    if d < 0.0:
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + u * (q1 - q0)
        return q / math.sqrt(float(q @ q))
    th = math.acos(d)
    return (math.sin((1.0 - u) * th) * q0 + math.sin(u * th) * q1) / math.sin(th)


# ----------------------------------------------------------------------------- reference and target attitudes
def orbital_axes(r: np.ndarray, v: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(R, T, N) unit vectors: radial, along track N x R, orbit normal r x v."""
    rr = r / norm3(r)
    n = cross3(r, v)
    n = n / norm3(n)
    return rr, cross3(n, rr), n


def orbital_reference(r: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Body -> ICRF matrix of the orbital reference attitude: X = -R, Y = N, Z = T."""
    rr, t, n = orbital_axes(r, v)
    return np.stack([-rr, n, t], axis=1)


def pointing(d: np.ndarray, r: np.ndarray, v: np.ndarray, roll_deg: float) -> np.ndarray:
    """Body -> ICRF matrix with Z along d, X in the orbital plane (N x Z; along the velocity when d is along N), then
    roll_deg about Z."""
    if fast.USE_NUMBA:
        return fast.pointing(np.asarray(d, float), np.asarray(r, float), np.asarray(v, float), math.radians(roll_deg))
    rr, t, n = orbital_axes(r, v)
    z = d / norm3(d)
    x = cross3(n, z)
    if norm3(x) < 1e-6:
        x = t - (t @ z) * z
    x = x / norm3(x)
    return np.stack([x, cross3(z, x), z], axis=1) @ rot_z(-math.radians(roll_deg))


def target_attitude(att: dict, r: np.ndarray, v: np.ndarray, target_pos: Optional[np.ndarray],
                    axes: np.ndarray = np.eye(3)) -> Optional[np.ndarray]:
    """Body -> ICRF matrix of an attitude for a body at (r, v); target_pos: the target's position for "target"
    (None: the target does not exist, no attitude)."""
    t = att["type"]
    if t == "fixed":
        e = euler(att["yaw_deg"], att["pitch_deg"], att["roll_deg"])
        return orbital_reference(r, v) @ e if att["frame"] == "orbital" else axes @ e
    rr, _, n = orbital_axes(r, v)
    d = {"prograde": v, "retrograde": -v, "normal+": n, "normal-": -n, "radial_out": rr, "radial_in": -rr}.get(t)
    if t == "target":
        if target_pos is None:
            return None
        d = target_pos - r
    return pointing(d, r, v, att["roll_deg"])


# ----------------------------------------------------------------------------- format
def validate(wps, tag: str, err: List[str], duration: float, targets: Dict[str, float], self_id: str,
             cls: str = "") -> None:
    """Problems of a waypoint list (targets: id -> appearance time of the objects that may be aimed at; cls: the
    body's class, its rate bound, limits())."""
    rate_max = limits(cls)[0]
    src = "sim.rv_launch.slew_rate_dps" if cls == "RV" else "repointing.rate_max_dps"
    if not isinstance(wps, list) or not wps:
        err.append(f"{tag}: a list of waypoints is needed ({{t_s, rate_dps, attitude}}, the first at t_s = 0)")
        return
    prev = -1.0
    for i, w in enumerate(wps):
        tg = f"{tag}[{i}]"
        if not isinstance(w, dict):
            err.append(f"{tg}: a dict is needed")
            continue
        t = w.get("t_s")
        if not isinstance(t, (int, float)) or isinstance(t, bool) or not (0.0 <= float(t) <= max(duration, 0.0)):
            err.append(f"{tg}: t_s must lie in [0, duration]")
            t = prev
        elif float(t) <= prev:
            err.append(f"{tg}: t_s must increase strictly")
        if i == 0 and t != 0.0 and isinstance(t, (int, float)):
            err.append(f"{tg}: the first waypoint is the initial attitude, at t_s = 0")
        if i > 0:
            rt = w.get("rate_dps")
            if not isinstance(rt, (int, float)) or isinstance(rt, bool) or not 0.0 < float(rt) <= rate_max:
                err.append(f"{tg}: rate_dps must lie in ]0, {rate_max:g}] ({src})")
        prev = float(t) if isinstance(t, (int, float)) else prev
        a = w.get("attitude")
        if not isinstance(a, dict) or a.get("type") not in TYPES:
            err.append(f"{tg}.attitude: type must be one of {', '.join(TYPES)}")
            continue
        for k in ("yaw_deg", "pitch_deg", "roll_deg") if a["type"] == "fixed" else ("roll_deg",):
            if k in a and (not isinstance(a[k], (int, float)) or isinstance(a[k], bool) or not math.isfinite(a[k])):
                err.append(f"{tg}.attitude: {k} must be a number")
        if a["type"] == "fixed" and a.get("frame", "orbital") not in FIXED_FRAMES:
            err.append(f"{tg}.attitude: frame must be {' or '.join(FIXED_FRAMES)}")
        if a["type"] == "target":
            oid = a.get("id")
            if oid == self_id or oid not in targets:
                err.append(f"{tg}.attitude: target '{oid}' is not an object of the scenario nor a launched RV "
                           f"of another launcher" + (" (itself)" if oid == self_id else ""))
            elif isinstance(t, (int, float)) and targets[oid] > float(t) + 1e-9:
                err.append(f"{tg}.attitude: target '{oid}' appears at {targets[oid]:g} s, after this waypoint")


def normalise(wps: List[dict]) -> None:
    for w in wps:
        a = w["attitude"]
        a.setdefault("roll_deg", 0.0)
        if a["type"] == "fixed":
            a.setdefault("frame", "orbital")
            a.setdefault("yaw_deg", 0.0)
            a.setdefault("pitch_deg", 0.0)


DEFAULT_SHIP = [{"t_s": 0.0, "attitude": {"type": "prograde", "roll_deg": 0.0}}]


# ----------------------------------------------------------------------------- the follower
class _Held:
    """A flyer's state: in its fleet's array once in a fleet (sim/fast.fleet_step), else its own."""

    def __init__(self, array: str):
        self.array = array

    def __set_name__(self, _owner, name: str) -> None:
        self.own = "_" + name

    def __get__(self, o, _owner=None):
        return getattr(o, self.own) if o._fleet is None else getattr(o._fleet, self.array)[o._j]

    def __set__(self, o, value) -> None:
        if o._fleet is None:
            setattr(o, self.own, value)
        else:
            getattr(o._fleet, self.array)[o._j] = value


class Fleet:
    """All the flyers of a run stepped at once by the compiled sim/fast.fleet_step (1000 objects: a third of the
    propagation went through Flyer.step, object by object); same steps, same events as Flyer.step. The flyers read and
    write their state in its arrays; Python only at a change of waypoint and at an event."""

    def __init__(self, flyers: Dict[int, "Flyer"], index: Dict[str, int]):
        self.flyers = [flyers[i] for i in sorted(flyers)]
        self.index = index
        n = len(self.flyers)
        self.rows = np.array([f.row for f in self.flyers], np.int64)
        self.kind, self.target = np.zeros(n, np.int64), np.full(n, -1, np.int64)
        self.roll, self.rate, self.next_t = np.zeros(n), np.zeros(n), np.zeros(n)
        self.fixed = np.zeros((n, 3, 3))
        self.M, self.W = np.zeros((n, 3, 3)), np.zeros((n, 3))
        self.phi, self.err = np.zeros(n), np.zeros(n)
        self.a_max = np.array([math.radians(f.accel_max_dps2) for f in self.flyers]).reshape(n)   # (per class)
        self.w_cap = np.array([math.radians(f.rate_max_dps) for f in self.flyers]).reshape(n)
        self.has = np.zeros(n, bool)
        self.reached, self.lost = np.zeros(n, bool), np.zeros(n, bool)
        self.flags = np.zeros(n, np.int64)
        self._hit = np.zeros(n, np.int64)             # (the flyers whose flags a step set)
        self._next_min = 0.0
        for j, f in enumerate(self.flyers):
            m, w, reached, lost, err = f.m, f.w, f.reached, f.lost, f._err_deg
            f._fleet, f._j = self, j
            if m is not None:
                f.m = m
            f.w, f.reached, f.lost, f._err_deg = w, reached, lost, err
            self._load(j)

    def _load(self, j: int) -> None:
        """The arrays of the current waypoint of flyer j."""
        f = self.flyers[j]
        a = f.wps[f.k]["attitude"]
        self.kind[j] = KINDS.get(a["type"], 0)
        self.roll[j] = math.radians(float(a.get("roll_deg", 0.0)))
        if a["type"] == "fixed":
            e = euler(a["yaw_deg"], a["pitch_deg"], a["roll_deg"])
            self.kind[j], self.fixed[j] = (0, e) if a["frame"] == "orbital" else (1, f.axes @ e)
        self.target[j] = self.index.get(a["id"], -1) if a["type"] == "target" else -1
        self.rate[j] = math.radians(f.rate_max_dps if f.k == 0 else float(f.wps[f.k]["rate_dps"]))
        self.next_t[j] = float(f.wps[f.k + 1]["t_s"]) if f.k + 1 < len(f.wps) else math.inf
        self._next_min = float(self.next_t.min())     # (step: Python only once a waypoint may be due)

    def step(self, t0: float, dt: float, x: np.ndarray, active: np.ndarray) -> None:
        """Advance the flyers of the active rows that have an attitude from t0 to t0 + dt; x (n, 6) at t0. The
        selection and the slews in one compiled call (P2, user 8 November 2026), Python only for a waypoint due and
        for the events."""
        if self._next_min <= t0 + 1e-9:                # a waypoint due, perhaps
            sel = np.flatnonzero(active[self.rows] & self.has)
            for j in sel[self.next_t[sel] <= t0 + 1e-9]:
                f = self.flyers[j]
                if not f.reached:
                    f.events.append({"t_s": t0, "kind": "slew not finished", "waypoint": f.k,
                                     "error_deg": float(f._err_deg)})
                f.k, f.reached, f.lost = f.k + 1, False, False
                self._load(j)
        nh = fast.fleet_step_all(self.rows, self.has, self.kind, self.roll, self.fixed, self.target, self.rate, active,
                                 x, dt, self.a_max, self.w_cap, REACHED_TOL_DEG, HOLD_TOL_DEG, self.M, self.W, self.phi,
                                 self.err, self.reached, self.lost, self.flags, self._hit)
        for j in self._hit[:nh]:
            f, flag = self.flyers[j], int(self.flags[j])
            if flag == 3:
                f.events.append({"t_s": t0, "kind": "target missing", "waypoint": f.k})
            elif flag == 1:
                f.events.append({"t_s": t0 + dt, "kind": "hold lost (rate or acceleration limit)", "waypoint": f.k,
                                 "error_deg": float(self.err[j])})
            else:
                f.events.append({"t_s": t0 + dt, "kind": "hold recovered", "waypoint": f.k})


class Flyer:
    """The attitude of one body along its waypoints, advanced step by step (step())."""

    w = _Held("W")
    reached = _Held("reached")
    lost = _Held("lost")
    _err_deg = _Held("phi")

    def __init__(self, row: int, wps: List[dict], axes: np.ndarray = np.eye(3), cls: str = ""):
        self._fleet: Optional[Fleet] = None
        self.rate_max_dps, self.accel_max_dps2 = limits(cls)          # (its class's bounds, D1-Q5)
        self._j = -1
        self._m: Optional[np.ndarray] = None
        self.row, self.wps, self.axes = row, wps, axes
        self.k = 0                                      # current waypoint
        self.w = np.zeros(3)                            # angular velocity (rad/s, ICRF)
        self.reached = True
        self.lost = False
        self._err_deg = 0.0
        self.events: List[dict] = []

    @property
    def m(self) -> Optional[np.ndarray]:
        """Body -> ICRF."""
        if self._fleet is None:
            return self._m
        return self._fleet.M[self._j] if self._fleet.has[self._j] else None

    @m.setter
    def m(self, value: Optional[np.ndarray]) -> None:
        if self._fleet is None:
            self._m = value
        else:
            self._fleet.M[self._j] = value
            self._fleet.has[self._j] = True

    def _goal(self, k: int, r, v, tpos) -> Optional[np.ndarray]:
        return target_attitude(self.wps[k]["attitude"], r, v, tpos, self.axes)

    def start(self, r: np.ndarray, v: np.ndarray, tpos: Callable[[str, float], Optional[np.ndarray]]) -> None:
        """The initial attitude (first waypoint) at t = 0."""
        g = self._goal(0, r, v, self._tp(0, tpos, 0.0))
        self.m = g if g is not None else np.eye(3)
        if g is None:
            self.events.append({"t_s": 0.0, "kind": "target missing", "waypoint": 0})

    def _tp(self, k: int, tpos, t: float):
        a = self.wps[k]["attitude"]
        return tpos(a["id"], t) if a["type"] == "target" else None

    def step(self, t0: float, dt: float, r: np.ndarray, v: np.ndarray, tpos) -> None:
        """Advance from t0 to t0 + dt; (r, v) the body's state at t0; tpos(id, t) a target's position (None: absent)."""
        nxt = self.k + 1
        if nxt < len(self.wps) and t0 >= float(self.wps[nxt]["t_s"]) - 1e-9:
            if not self.reached:
                self.events.append({"t_s": t0, "kind": "slew not finished", "waypoint": self.k,
                                    "error_deg": self._err_deg})
            self.k, self.reached, self.lost = nxt, False, False
        g0 = self._goal(self.k, r, v, self._tp(self.k, tpos, t0))
        g1 = self._goal(self.k, r + v * dt, v, self._tp(self.k, tpos, t0 + dt))
        if g0 is None or g1 is None:
            self.events.append({"t_s": t0, "kind": "target missing", "waypoint": self.k})
            self.w = np.zeros(3)
            return
        a_max = math.radians(self.accel_max_dps2)
        cap = math.radians(self.rate_max_dps if self.reached or self.k == 0 else float(self.wps[self.k]["rate_dps"]))
        if fast.USE_NUMBA:                                            # compiled (sim/fast.slew): the same steps
            self.m, self.w, phi, err = fast.slew(g0, g1, self.m, self.w, dt, a_max, cap,
                                                 math.radians(self.rate_max_dps))
            self._err_deg = math.degrees(phi)
            self._hold(t0, dt, err)
            return
        w_goal = rotvec(g1 @ g0.T) / dt                               # the attitude's own rate, fed forward
        e = rotvec(g0 @ self.m.T)
        phi = norm3(e)
        self._err_deg = math.degrees(phi)
        # the slew rate that still stops on the attitude after this step: w^2 = 2 a (phi - w dt / 2) (discrete time)
        h = 0.5 * a_max * dt
        sl = min(cap, -h + math.sqrt(h * h + 2.0 * a_max * phi), phi / dt) if phi > 0.0 else 0.0
        w_des = w_goal + (e / phi * sl if phi > 0.0 else 0.0)
        nd = norm3(w_des)
        w_cap = math.radians(self.rate_max_dps)
        if nd > w_cap:
            w_des *= w_cap / nd
        dw = w_des - self.w
        ndw = norm3(dw)
        if ndw > a_max * dt:
            dw *= a_max * dt / ndw
        self.w = self.w + dw
        self.m = expm(self.w * dt) @ self.m
        self._hold(t0, dt, angle_deg(g1, self.m))

    def _hold(self, t0: float, dt: float, err: float) -> None:
        """The slew's state after a step: reached, hold lost, hold recovered (logged)."""
        if not self.reached and err < REACHED_TOL_DEG:
            self.reached = True
        elif self.reached and err > HOLD_TOL_DEG and not self.lost:
            self.lost = True
            self.events.append({"t_s": t0 + dt, "kind": "hold lost (rate or acceleration limit)", "waypoint": self.k,
                                "error_deg": err})
        elif self.lost and err < REACHED_TOL_DEG:
            self.lost = False
            self.events.append({"t_s": t0 + dt, "kind": "hold recovered", "waypoint": self.k})

    def quat(self) -> np.ndarray:
        return np.asarray(frames.matrix_to_quat(self.m))
