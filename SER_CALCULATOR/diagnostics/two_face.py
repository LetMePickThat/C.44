#!/usr/bin/env python3
"""Two-face model of a zero-thickness PEC sheet near grazing (3 Dec 2026), any incidence, flat convex polygon.

Behind the edge where the wave enters the sheet (near edge), the exact half-plane field on the lit face is 2 u T(x),
on the other face 2 u (1 - T(x)), x = sqrt(2 k s) sin(psi / 2), s = distance from the entry border along the
in-plane travel, psi = grazing angle. The sheet current follows the difference 2 u (2 T - 1): 0 edge-on (the wave
with E in the plane of incidence, p, meets the boundary condition by itself), the PO current far from grazing.
Only the p component (E in the plane of incidence = hard for the sheet) is affected; the s component (E tangential
to the sheet) is not transparent at grazing and keeps the engine's values.

  total = PO with the p current x (2 T(x(r)) - 1)                (once: currents radiate in free space)
        + near edges as they are                                 (their Keller hard term already vanishes edge-on)
        + far edges with their p-p part x g^2, p-s / s-p parts x g, s-s part as is   (g = 2 T - 1 at the far edge)
        + engine double diffraction without its p-p part          (the transition holds the p near -> far coupling)
"far edge": seen across the sheet from the radar's side (phi < pi / 2 from its face). The far-edge g^2 is the
variant that fits the square plate (single g: 7-9 dB high at 85 deg); not derived, a tested hypothesis.

Functions only; used by sheet_grazing.py (principal cut) and two_face_checks.py (diagonal cut, in-plane shapes).
"""
from __future__ import annotations

import os
import sys

import numpy as np
from scipy.special import fresnel

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mec_proto as MP                                                # noqa: E402


def T(x):
    """Half-plane transition 1/2 + exp(j pi/4) / sqrt(pi) int_0^x exp(-j t^2) dt (1 lit, 1/2 on the boundary)."""
    x = np.asarray(x, float)
    Sf, Cf = fresnel(np.sqrt(2 / np.pi) * x)
    return 0.5 + np.exp(1j * np.pi / 4) / np.sqrt(np.pi) * np.sqrt(np.pi / 2) * (Cf - 1j * Sf)


def back_distance(C, r, d):
    """Distance from r along +d (toward the radar, in the sheet plane) to the border of the convex polygon C."""
    best = 0.0
    n = len(C)
    for e in range(n):
        a, b = C[e], C[(e + 1) % n]
        M = np.stack([d, b - a], 1)
        sol, *_ = np.linalg.lstsq(M, a - r, rcond=None)
        s_, t_ = sol[0], -sol[1]
        if s_ > -1e-12 and -1e-9 <= t_ <= 1 + 1e-9 and np.linalg.norm(M @ np.array([s_, -t_]) - (a - r)) < 1e-9:
            best = max(best, s_)
    return best


def ps_basis(u, nrm):
    """p, s unit vectors (normal to u) of the plane of incidence (u, nrm); edge-on u in the plane: p = nrm."""
    s = np.cross(nrm, u)
    if np.linalg.norm(s) < 1e-12:
        s = np.cross(u, [1.0, 0, 0]) if abs(u[0]) < 0.9 else np.cross(u, [0, 1.0, 0])
    s /= np.linalg.norm(s)
    p = np.cross(s, u)
    return p, s


def geometry(u, C, nrm, k):
    """psi, in-plane direction toward the radar (or None edge-on), the lit face normal."""
    ys = nrm if u @ nrm >= 0 else -nrm
    psi = float(np.arcsin(min(1.0, abs(u @ nrm))))
    dp = u - (u @ nrm) * nrm
    nd = np.linalg.norm(dp)
    return psi, (dp / nd if nd > 1e-9 else None), ys


def g_at(C, r, u, nrm, k):
    psi, dp, _ = geometry(u, C, nrm, k)
    if dp is None:                                   # along the normal: fully lit; edge-on cannot reach here
        return 1.0 + 0j
    s = back_distance(C, r, dp)
    return complex(2 * T(np.sqrt(2 * k * s) * np.sin(psi / 2)) - 1)


def to_ps(S, H, V, p, s):
    """S in (H, V) -> (p, s): rows received, columns transmitted."""
    R = np.array([[p @ H, p @ V], [s @ H, s @ V]])
    return R @ S @ R.T


def from_ps(S, H, V, p, s):
    R = np.array([[p @ H, p @ V], [s @ H, s @ V]])
    return R.T @ S @ R


def edges(u, H, V, C, nrm, k):
    """First-order edges (numpy Keller - PO): (near sum, far sum as is, far sum corrected), 2 x 2 in (H, V)."""
    psi, dp, ys = geometry(u, C, nrm, k)
    p, s = ps_basis(u, nrm)
    cen = np.mean(C, 0)
    near = np.zeros((2, 2), complex)
    far = np.zeros((2, 2), complex)
    farc = np.zeros((2, 2), complex)
    n = len(C)
    for e in range(n):
        p1, p2 = C[e], C[(e + 1) % n]
        L = np.linalg.norm(p2 - p1)
        t = (p2 - p1) / L
        if 1 - (u @ t) ** 2 < 1e-6:
            continue
        mid = 0.5 * (p1 + p2)
        e1 = (cen - mid) - ((cen - mid) @ t) * t
        e1 /= np.linalg.norm(e1)
        up = u - (u @ t) * t
        phi = np.mod(np.arctan2(up @ ys, up @ e1), 2 * np.pi)
        term = MP.keller_S(u, H, V, t, e1, ys, 2 * np.pi, L, mid, k)
        if phi < np.pi / 2:
            far += term
            g = g_at(C, mid, u, nrm, k)
            Sp = to_ps(term, H, V, p, s)
            Sp = Sp * np.array([[g * g, g], [g, 1.0]])
            farc += from_ps(Sp, H, V, p, s)
        else:
            near += term
    return near, far, farc


def po(u, H, V, C, nrm, k, cf, Af, c0, weighted=True):
    """PO of the sheet, numerical sum over facets (centroids cf, areas Af) scaled by c0 (from the analytic PO at the
    normal); the p incident component x g(r) when weighted."""
    ys = nrm if u @ nrm >= 0 else -nrm
    p, s = ps_basis(u, nrm)
    ph = np.exp(2j * k * cf @ u)
    gw = np.array([g_at(C, r, u, nrm, k) for r in cf]) if weighted else np.ones(len(cf))
    S = np.zeros((2, 2), complex)
    for jp, pol in enumerate((H, V)):
        ap, as_ = pol @ p, pol @ s
        for part, amp, w in ((p, ap, gw), (s, as_, np.ones(len(cf)))):
            if abs(amp) < 1e-15:
                continue
            Hin = np.cross(-u, part)
            J = 2 * np.cross(ys, Hin)
            integ = np.sum(Af * w * ph)
            for iq, q in enumerate((H, V)):
                S[iq, jp] += c0 * amp * (q @ J) * integ
    return S


def facets(Vw, Tm):
    cf = Vw[Tm].mean(1)
    Af = 0.5 * np.linalg.norm(np.cross(Vw[Tm[:, 1]] - Vw[Tm[:, 0]], Vw[Tm[:, 2]] - Vw[Tm[:, 0]]), axis=1)
    return cf, Af
