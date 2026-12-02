"""FRAME -- aspect convention of the models (satellites validated on 30 November 2026; whole tool aligned on the
SHIP frame of the radar app on 1 December 2026, user).

OBJ axes = ship frame of app/radar_system.toml: +Z = axis and nose, faces at phi = 0 / 90 / 180 / 270 deg about Z,
phi from +X toward +Y. Aspect frame (x_s, y_s, z_s) = (frame.nose_axis, frame.az90_axis, frame.el90_axis) of the OBJ
= (+Z, +X, +Y): right-handed (cyclic). The nose stays at az 0 / el 0 as in the radar aspect tables; az +90 = +X
(face 0), el +90 = +Y (face 90), az 270 = -X (face 180), el -90 = -Y (face 270). Direction TO THE RADAR:
    u = (cos el cos az, cos el sin az, sin el)            in (x_s, y_s, z_s)
    off-nose angle theta = arccos(cos el cos az)          (as app/core/radar_model.py)
    H = e_az = (-sin az, cos az, 0),  V = e_el = (-sin el cos az, -sin el sin az, cos el),  (H, V, u) right-handed
az in [0, 360), el in [-90, 90]. The incident wave travels along -u. Same H, V at transmission and reception.
"""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np

_AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def basis(P) -> np.ndarray:
    """3x3 matrix whose COLUMNS are x_s, y_s, z_s expressed in the OBJ frame (OBJ = B @ satellite)."""
    try:
        cols = [np.array(_AXES[P.get(k)], float) for k in ("frame.nose_axis", "frame.az90_axis", "frame.el90_axis")]
    except KeyError as e:
        raise ValueError(f"{P.path}: frame axes must be one of {', '.join(_AXES)} ({e})") from None
    B = np.stack(cols, 1)
    if abs(np.linalg.det(B) - 1.0) > 1e-12:
        raise ValueError(f"{P.path}: frame.nose_axis, az90_axis, el90_axis must form a right-handed frame")
    return B


def neg(axis: str) -> str:
    """'+X' -> '-X' and back."""
    return ("-" if axis[0] == "+" else "+") + axis[1]


def axis_names(P) -> Dict[str, str]:
    """OBJ axis of each principal aspect direction: nose, tail, az90, az270, el90, el-90."""
    n, a, e = (P.get(k) for k in ("frame.nose_axis", "frame.az90_axis", "frame.el90_axis"))
    return {"nose": n, "tail": neg(n), "az90": a, "az270": neg(a), "el90": e, "el-90": neg(e)}


def frame_text(P) -> str:
    """'(x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ' for the reports."""
    n = axis_names(P)
    return f"(x_s, y_s, z_s) = ({n['nose']}, {n['az90']}, {n['el90']}) of the OBJ (ship frame)"


def from_aspect(B: np.ndarray, Vs: np.ndarray) -> np.ndarray:
    """Points given in the aspect frame (x_s nose, y_s az 90, z_s el 90) -> OBJ frame."""
    return np.asarray(Vs, float) @ B.T


def from_legacy(B: np.ndarray, V: np.ndarray) -> np.ndarray:
    """Points given in the convention of 30 Nov 2026 (nose +Y, el 90 +X, az 90 +Z of the OBJ), as the check shapes are
    built -> the OBJ frame of the current convention (same aspect, so the closed forms keep their directions)."""
    V = np.asarray(V, float)
    return from_aspect(B, V[:, [1, 2, 0]])


def sat_vectors(az_deg: np.ndarray, el_deg: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """u, H, V in the satellite frame, shape (..., 3)."""
    a, e = np.radians(az_deg), np.radians(el_deg)
    ca, sa, ce, se = np.cos(a), np.sin(a), np.cos(e), np.sin(e)
    u = np.stack([ce * ca, ce * sa, se], -1)
    h = np.stack([-sa, ca, np.zeros_like(a)], -1)
    v = np.stack([-se * ca, -se * sa, ce], -1)
    return u, h, v


def obj_vectors(B: np.ndarray, az_deg, el_deg):
    """u, H, V in the OBJ frame."""
    return tuple(x @ B.T for x in sat_vectors(np.asarray(az_deg, float), np.asarray(el_deg, float)))


def off_nose_deg(az_deg, el_deg) -> np.ndarray:
    return np.degrees(np.arccos(np.clip(np.cos(np.radians(el_deg)) * np.cos(np.radians(az_deg)), -1.0, 1.0)))


def side_band(step_deg: float, half_deg: float) -> Tuple[np.ndarray, np.ndarray]:
    """(az, el) in deg of the fine side band: off-nose angle 90 +- half_deg by step_deg, all around the nose axis (roll)
    by step_deg (user, 1 Dec 2026: the narrow broadside lobe was sampled every 1 deg near +-X but finely near the
    grid poles +-Y, so the RCS of a symmetric model looked asymmetric). Empty if half_deg <= 0."""
    if half_deg <= 0:
        return np.zeros(0), np.zeros(0)
    n = round(half_deg / step_deg)
    th = np.radians(90.0 + np.arange(-n, n + 1) * step_deg)                       # off-nose angle
    ph = np.radians(np.arange(round(360.0 / step_deg)) * step_deg)                # roll about the nose
    TH, PH = np.meshgrid(th, ph)
    x, y, zz = np.cos(TH), np.sin(TH) * np.cos(PH), np.sin(TH) * np.sin(PH)       # aspect frame (nose, az 90, el 90)
    az = np.mod(np.degrees(np.arctan2(y, x)), 360.0)
    el = np.degrees(np.arcsin(np.clip(zz, -1.0, 1.0)))
    return az.ravel(), el.ravel()


def n_directions(P, step: float = None) -> int:
    """Number of directions of the grids at that step (main grid + fine zones), before the symmetries."""
    G = grids(P, step)
    return len(G["az"]) * len(G["el"]) + len(G["cone_az"])


def grids(P, step: float = None) -> Dict[str, np.ndarray]:
    """Main regular grid (el rows x az columns) at step deg (angles.grid_deg by default; a model's own step:
    ser.stamp.model_grid) and the fine directions (flat lists, stored as 'cone' by every stage): the fine cone around
    the nose, then the fine side band around the directions normal to the nose (side_band); no fine directions when
    the grid is as fine as they are (user, 2 Dec 2026)."""
    if P.get("angles.grid_shape") != "az_el_regular":
        raise ValueError(f"{P.path}: angles.grid_shape '{P.get('angles.grid_shape')}' unknown (only 'az_el_regular')")
    g = float(step) if step else float(P.get("angles.grid_deg"))
    f = float(P.get("angles.nose_fine_deg"))
    h = float(P.get("angles.nose_fine_half_deg"))
    for name, step in (("angles.grid_deg", g), ("angles.nose_fine_deg", f)):
        if abs(90.0 / step - round(90.0 / step)) > 1e-9:
            raise ValueError(f"{P.path}: {name} = {step} must divide 90 deg")
    az = np.arange(round(360.0 / g)) * g
    el = np.arange(round(180.0 / g) + 1) * g - 90.0
    if g <= f + 1e-9:                                   # the grid is already as fine as the fine zones
        e0 = np.zeros(0)
        return dict(az=az, el=el, cone_az=e0, cone_el=e0, n_nose_cone=0)
    n = round(h / f)
    pa, pe = np.meshgrid(np.arange(-n, n + 1) * f, np.arange(-n, n + 1) * f)
    keep = off_nose_deg(pa, pe) <= h + 1e-9
    sa, se = side_band(float(P.get("angles.side_fine_deg")), float(P.get("angles.side_fine_half_deg")))
    return dict(az=az, el=el, cone_az=np.concatenate([np.mod(pa[keep], 360.0), sa]),
                cone_el=np.concatenate([pe[keep], se]), n_nose_cone=int(keep.sum()))
