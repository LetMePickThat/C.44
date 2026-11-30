"""FRAME -- aspect convention of the satellites (validated by the user on 30 November 2026).

Satellite frame (x_s, y_s, z_s) = (frame.nose_axis, frame.az90_axis, frame.el90_axis) of the OBJ = (+Y, +Z, +X):
right-handed, a cyclic permutation of the OBJ axes. Direction TO THE RADAR seen from the satellite:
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


def grids(P) -> Dict[str, np.ndarray]:
    """Main regular grid (el rows x az columns) and the fine cone around the nose (flat lists)."""
    if P.get("angles.grid_shape") != "az_el_regular":
        raise ValueError(f"{P.path}: angles.grid_shape '{P.get('angles.grid_shape')}' unknown (only 'az_el_regular')")
    g = float(P.get("angles.grid_deg"))
    f = float(P.get("angles.nose_fine_deg"))
    h = float(P.get("angles.nose_fine_half_deg"))
    for name, step in (("angles.grid_deg", g), ("angles.nose_fine_deg", f)):
        if abs(90.0 / step - round(90.0 / step)) > 1e-9:
            raise ValueError(f"{P.path}: {name} = {step} must divide 90 deg")
    az = np.arange(round(360.0 / g)) * g
    el = np.arange(round(180.0 / g) + 1) * g - 90.0
    n = round(h / f)
    pa, pe = np.meshgrid(np.arange(-n, n + 1) * f, np.arange(-n, n + 1) * f)
    keep = off_nose_deg(pa, pe) <= h + 1e-9
    return dict(az=az, el=el, cone_az=np.mod(pa[keep], 360.0), cone_el=pe[keep])
