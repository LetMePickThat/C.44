#!/usr/bin/env python3
"""Prototype (numpy) of Michaeli's fringe equivalent edge currents (MEC) for the S3 edges, monostatic (framing of
3 Dec 2026, points 1-8). Source: Michaeli's untruncated fringe EECs as quoted by P. M. Johansen, IEEE Trans. AP 44(7),
1996, p. 990-991, eqs (1), (4)-(8); face B by the substitution beta0 -> pi - beta0, beta -> pi - beta,
phi0 -> N pi - phi0, phi -> N pi - phi (same paper, after (22)).

Local frame of a segment (= ser.edges): z = t, x = e1 (in face A, away from the edge), y = y1 (outward normal of face
A), face B at phi = N pi (alpha = N pi). Incidence s0 = -u, observation s = u (monostatic): cos beta0 = -u.t,
beta = pi - beta0, phi = phi0 = angle of u from e1 toward y1. Incident field E0 = p (unit), H0 = (1 / Z) s0 x E0.
Field (1): E = jk int (Z I s x (s x t) + M s x t) exp(-jks) / (4 pi s) dC; with exp(jk u.r) at the incidence and
exp(jk u.r) at the radiation, one segment of length l gives int exp(2jk u.r) = l sinc(k l u.t) exp(2jk u.r_mid), and
S_qp = q . E (unit incident field, sigma = 4 pi |S|^2, the engine's convention).

  python diagnostics/mec_proto.py          check (a): on the Keller cone, MEC = the engine's Keller - PO
"""
from __future__ import annotations

import numpy as np

Z = 1.0


def _alpha(mu):
    """(7)-(8): alpha = -j Log(mu + sqrt(mu^2 - 1)), the branch of (8)."""
    mu = complex(mu)
    if mu.real < -1:
        sq = -abs(np.sqrt(mu * mu - 1))
    elif mu.real > 1:
        sq = abs(np.sqrt(mu * mu - 1))
    else:
        sq = 1j * abs(np.sqrt(1 - mu * mu))
    return -1j * np.log(mu + sq)


def _face(b0, b, p0, p, N, Hz, Ez, k):
    """Face A contribution (4), (5): (M, I)."""
    s0, c0 = np.sin(b0), np.cos(b0)
    sb, cb = np.sin(b), np.cos(b)
    mu = (s0 * sb * np.cos(p) + c0 * (cb - c0)) / s0 ** 2
    a = _alpha(mu)
    U = 1.0 if np.pi - p0 > 0 else (0.5 if np.pi - p0 == 0 else 0.0)
    den = np.cos((np.pi - a) / N) - np.cos(p0 / N)
    t2 = np.sin((np.pi - a) / N) / (N * np.sin(a) * den)
    M = 2j * Z * Hz * np.sin(p) / (k * s0 * sb) * (U / (mu + np.cos(p0)) + t2)
    cotb, cotb0 = cb / sb, c0 / s0
    I = (2j / (k * N * s0 * den) * (Hz * np.sin((np.pi - a) / N) / np.sin(a) * (cotb * np.cos(p) - mu * cotb0)
                                     - Ez * np.sin(p0 / N) / (Z * s0))
         + 2j * U / (k * s0 * (mu + np.cos(p0))) * (Hz * (cotb * np.cos(p) + cotb0 * np.cos(p0)) - Ez * np.sin(p0) / (Z * s0))
         - 2j * cotb0 * Hz / (k * N * s0))
    return complex(M), complex(I)


def mec_currents(u, pol, t, e1, y1, al, k):
    """(M, I) of one segment for the incident polarisation pol (unit E), both faces."""
    N = al / np.pi
    cb0 = -float(u @ t)
    b0 = np.arccos(np.clip(cb0, -1, 1))
    b = np.pi - b0
    up = u - (u @ t) * t
    p0 = np.mod(np.arctan2(up @ y1, up @ e1), 2 * np.pi)
    H0 = np.cross(-u, pol) / Z
    Hz, Ez = float(H0 @ t), float(pol @ t)
    MA, IA = _face(b0, b, p0, p0, N, Hz, Ez, k)
    MB, IB = _face(np.pi - b0, np.pi - b, N * np.pi - p0, N * np.pi - p0, N, Hz, Ez, k)
    return MA + MB, IA + IB


def mec_S(u, H, V, t, e1, y1, al, L, mid, k):
    """2 x 2 S (rows q = H, V; columns p = H, V) of one segment."""
    S = np.zeros((2, 2), complex)
    st = np.cross(u, t)
    sst = np.cross(u, st)
    x = k * L * float(u @ t)
    integ = L * (np.sin(x) / x if abs(x) > 1e-9 else 1.0) * np.exp(2j * k * float(u @ mid))
    for jp, p in enumerate((H, V)):
        M, I = mec_currents(u, p, t, e1, y1, al, k)
        E = 1j * k / (4 * np.pi) * (Z * I * sst + M * st) * integ
        S[0, jp], S[1, jp] = H @ E, V @ E
    return S


def keller_S(u, H, V, t, e1, y1, al, L, mid, k):
    """numpy copy of ser/edge_gpu.py (Keller - PO), without the visibility ray."""
    cg = float(u @ t)
    up = u - cg * t
    phi = np.mod(np.arctan2(up @ y1, up @ e1), 2 * np.pi)
    if abs(np.cos(phi)) < 1e-3:                    # the kernel's shift off the exact reflection boundaries
        phi += 2e-3
    psi = al - phi
    if abs(np.cos(psi)) < 1e-3:
        phi -= 2e-3
        psi = al - phi
    nn = al / np.pi
    cn, a0 = np.cos(np.pi / nn), np.sin(np.pi / nn) / nn
    g1, g2 = 1 / (cn - 1), 1 / (cn - np.cos(2 * phi / nn))
    fs, fh = a0 * (g1 - g2), a0 * (g1 + g2)
    if phi < np.pi:
        fs, fh = fs - 0.5 * np.tan(phi), fh + 0.5 * np.tan(phi)
    if psi < np.pi:
        fs, fh = fs - 0.5 * np.tan(psi), fh + 0.5 * np.tan(psi)
    bs = (t - cg * u) / np.sqrt(1 - cg * cg)
    bh = np.cross(u, bs)
    x = k * L * cg
    amp = L / (2 * np.pi) * (np.sin(x) / x if abs(x) > 1e-9 else 1.0) * np.exp(2j * k * float(u @ mid))
    S = np.zeros((2, 2), complex)
    for iq, q in enumerate((H, V)):
        for jp, p in enumerate((H, V)):
            S[iq, jp] = amp * (fs * (q @ bs) * (p @ bs) - fh * (q @ bh) * (p @ bh))
    return S


def frame(u):
    """Any H, V pair normal to u."""
    a = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    H = np.cross(a, u)
    H /= np.linalg.norm(H)
    return H, np.cross(u, H)


def check_cone():
    """(a) Keller cone (u normal to the edge): MEC against the engine for wedges N = 1.25 ... 2, phi over the exterior."""
    k = 2 * np.pi / 0.1
    t, e1 = np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])
    y1 = np.array([0.0, 1.0, 0.0])
    mid = np.array([0.03, -0.02, 0.0])
    print("N | phi (deg) | |S| MEC / engine, HH and VV (dB) | phase MEC - engine (deg)")
    worst = 0.0
    for N in (1.25, 1.5, 1.75, 2.0):
        for phd in (10, 30, 60, 80, 100, 135, 170, 179):
            ph = np.radians(phd)
            if ph >= N * np.pi:
                continue
            u = np.cos(ph) * e1 + np.sin(ph) * y1
            H, V = frame(u)
            Sm = mec_S(u, H, V, t, e1, y1, N * np.pi, 0.3, mid, k)
            Sk = keller_S(u, H, V, t, e1, y1, N * np.pi, 0.3, mid, k)
            r = [20 * np.log10(abs(Sm[i, i]) / abs(Sk[i, i])) if abs(Sk[i, i]) > 1e-12 else np.nan for i in (0, 1)]
            d = [np.degrees(np.angle(Sm[i, i] / Sk[i, i])) if abs(Sk[i, i]) > 1e-12 else np.nan for i in (0, 1)]
            worst = max(worst, np.nanmax(np.abs(r)))
            print(f"{N:4.2f} | {phd:3d} | {r[0]:+7.3f} {r[1]:+7.3f} | {d[0]:+7.1f} {d[1]:+7.1f}")
    print(f"largest magnitude gap on the cone: {worst:.3f} dB")


if __name__ == "__main__":
    check_cone()
