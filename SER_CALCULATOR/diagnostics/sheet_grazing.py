#!/usr/bin/env python3
"""Spurious grazing return of zero-thickness sheets (3 Dec 2026). The square plate of item 1 (principal cut from the
normal to edge-on) in HH = E normal to the plate (the hard case of the edges): the MoM falls as sin^4 of the grazing
angle (-6.5 dB from 15 to 10 deg, -12 dB from 10 to 5 deg, every band) and is exactly 0 edge-on (a flat sheet cannot
carry a current for E normal to it in its own plane), while the engine stays flat near -15 to -25 dBsm.
Cause tested: the FAR edge, seen across the sheet (phi ~ psi from its face, radar on the face side), gets the full
Keller hard term (f_h -> -1, the L^2 / pi of one edge) although the wave reaching it grazes the sheet past the near
edge. Variants of that far-edge hard term, judged against the MoM rows of checks.md (HH, 70-90 deg):
  engine   as is
  zero     far-edge term removed
  sin2     far-edge term x sin^2(psi) (psi = grazing angle seen from the sheet)
  UTD      far-edge term x T(x)^2, T(x) = 1/2 + exp(j pi/4) / sqrt(pi) int_0^x exp(-j t^2) dt,
           x = sqrt(2 k w) sin(psi / 2), w = width of sheet crossed from the near edge (exact half-plane surface
           field of the near edge, hard case: 2 u_inc T(x) on the face instead of 2 u_inc; once in, once out)
  UTD-dd   the same, double diffraction left out (T already holds the near edge's field: no double count):
           PO + near edges + far edges x T^2
  x2-min   far-edge term x min(1, 2 x^2)       (2 x^2 = k w sin^2(psi / 2) x 4 ~ k w psi^2: -> 0 at grazing)
  x2-exp   far-edge term x (1 - exp(-2 x^2))
  second table, double diffraction left out (PO + near + far x G): G = T^2, (2T - 1)^2 (transition that vanishes on
  the sheet plane: 0 at x = 0, 1 lit), min(1, 2 x^2), 1 - exp(-2 x^2); the near edges alone shown too
  third table, the two-face model: behind the near edge the exact half-plane field is 2 u T(x) on the lit face and
  2 u (1 - T(x)) on the other (x = sqrt(2 k s) sin(psi / 2), s = distance from the near edge along the travel);
  the sheet current follows the difference 2 u (2 T - 1) (0 edge-on, the full PO current far from grazing); the
  currents radiate in free space, so the factor enters ONCE: PO current x (2 T(x(s)) - 1) over the plate (numerical
  sum, scaled on the analytic PO at the normal), far edges x (2 T - 1) (single) or (2 T - 1)^2, near edges as they
  are, no double diffraction
Engine values from s3_checks.po_edges on the same plate (GPU, seconds); the far-edge term from the numpy copy of the
edge kernel (diagnostics/mec_proto.keller_S), removed / scaled. Reads checks.md, writes nothing.

  python diagnostics/sheet_grazing.py
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np
from scipy.special import fresnel

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import mec_proto as MP                                                # noqa: E402
import s3_checks as SC                                                # noqa: E402
from ser import frame as F                                            # noqa: E402
from ser.params import load                                           # noqa: E402

C0 = 299792458.0


def T(x):
    """Half-plane transition: 1/2 + exp(j pi/4) / sqrt(pi) int_0^x exp(-j t^2) dt (1 lit, 1/2 at the boundary)."""
    Sf, Cf = fresnel(np.sqrt(2 / np.pi) * x)
    return 0.5 + np.exp(1j * np.pi / 4) / np.sqrt(np.pi) * np.sqrt(np.pi / 2) * (Cf - 1j * Sf)


def crossing(Pc, mid, d):
    """Distance from mid back along -d (in the plane of the convex polygon Pc) to its far border."""
    best = 0.0
    n = len(Pc)
    for e in range(n):
        a, b = Pc[e], Pc[(e + 1) % n]
        M = np.stack([-d, a - b], 1)
        try:
            s_, t_ = np.linalg.lstsq(M, a - mid, rcond=None)[0]
        except np.linalg.LinAlgError:
            continue
        if s_ > 1e-9 and -1e-9 <= t_ <= 1 + 1e-9 and np.linalg.norm(M @ [s_, t_] - (a - mid)) < 1e-9:
            best = max(best, s_)
    return best


def main():
    P = load()
    B = F.basis(P)
    bands = P.bands()
    md = open(os.path.join(ROOT, "out", "_common", "S3", "checks.md"), encoding="utf-8").read()
    a0, a1, da = P.get("checks.s3_angles_deg")
    ang = np.arange(a0, a1 + 1e-9, da)
    dB = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
    print("band | angle | MoM | engine | far edge removed | far edge x sin^2 psi | far edge x T^2 (UTD) | UTD-dd | engine double diffraction | x2-min | x2-exp   (HH = E normal to the plate, dBsm)")
    rows2 = []
    rows3 = ["two-face model: band | angle | MoM | engine | PO-T + near + far x (2T-1) | same, far x (2T-1)^2 | PO-T alone | (2T-1)^2 with plain PO | (2T-1)^2 + engine double diffraction"]
    for b in ("S", "C", "X", "Ku"):
        blk = md.split(f"## {b}: plate")[1].split("\n## ")[0]
        mom = {int(x): float(y) for x, y in re.findall(r"^\| (\d+) \| HH \| (-?[\d.]+) \|", blk, re.M)}
        f = 0.5 * sum(bands[b]) * 1e9
        k = 2 * np.pi * f / C0
        a = float(P.get("checks.s3_mom_plates")[b])
        U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, ang, np.zeros_like(ang)))
        Vp, Tp = SC.plate_mesh(a, a)
        VpW = F.from_legacy(B, Vp)
        Spo, Spe = SC.po_edges(P, VpW, Tp, U, Hs, Vs, f, b, bands)
        lam = C0 / f
        Vf, Tf = SC.plate_mesh(a, lam / 20)
        VfW = F.from_legacy(B, Vf)
        cf = VfW[Tf].mean(1)
        Af = 0.5 * np.linalg.norm(np.cross(VfW[Tf[:, 1]] - VfW[Tf[:, 0]], VfW[Tf[:, 2]] - VfW[Tf[:, 0]]), axis=1)
        i0 = int(np.argmin(np.abs(ang)))                             # the normal: scale of the numerical PO sum
        cpo = Spo[i0, 0, 0] / (np.cos(np.radians(ang[i0])) * np.sum(Af * np.exp(2j * k * cf @ U[i0])))
        # the plate in the world frame: its normal and corners
        nrm = F.from_legacy(B, np.array([[0.0, 1.0, 0.0]]))[0] - F.from_legacy(B, np.zeros((1, 3)))[0]
        nrm /= np.linalg.norm(nrm)
        h = a / 2
        C4 = F.from_legacy(B, np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]]))
        cen = C4.mean(0)
        for i, th in enumerate(ang):
            if th < 70:
                continue
            u = U[i]
            ys = nrm if u @ nrm >= 0 else -nrm                       # the face the radar sees
            psi = np.arcsin(min(1.0, abs(u @ nrm)))
            far = np.zeros((2, 2), complex)
            farT = np.zeros((2, 2), complex)
            farA = np.zeros((2, 2), complex)
            farB = np.zeros((2, 2), complex)
            farD = np.zeros((2, 2), complex)
            farS = np.zeros((2, 2), complex)
            near = np.zeros((2, 2), complex)
            for e in range(4):
                p1, p2 = C4[e], C4[(e + 1) % 4]
                L = np.linalg.norm(p2 - p1)
                t = (p2 - p1) / L
                mid = 0.5 * (p1 + p2)
                e1 = (cen - mid) - ((cen - mid) @ t) * t
                e1 /= np.linalg.norm(e1)
                if 1 - (u @ t) ** 2 < 1e-6:                          # along the edge: skipped, as the engine
                    continue
                up = u - (u @ t) * t
                phi = np.mod(np.arctan2(up @ ys, up @ e1), 2 * np.pi)
                if phi < np.pi / 2:                                  # seen across the sheet from its face side
                    term = MP.keller_S(u, Hs[i], Vs[i], t, e1, ys, 2 * np.pi, L, mid, k)
                    far += term
                    dp = u - (u @ nrm) * nrm
                    dp /= np.linalg.norm(dp)
                    w = crossing(C4, mid, -dp)
                    x = np.sqrt(2 * k * w) * np.sin(psi / 2)
                    farT += term * T(x) ** 2
                    farA += term * min(1.0, 2 * x * x)
                    farB += term * (1 - np.exp(-2 * x * x))
                    farD += term * (2 * T(x) - 1) ** 2
                    farS += term * (2 * T(x) - 1)
                else:
                    near += MP.keller_S(u, Hs[i], Vs[i], t, e1, ys, 2 * np.pi, L, mid, k)
            v0 = Spe[i, 0, 0]
            v1 = v0 - far[0, 0]
            v2 = v0 - far[0, 0] * (1 - np.sin(psi) ** 2)
            v3 = v0 - far[0, 0] + farT[0, 0]
            v4 = Spo[i, 0, 0] + near[0, 0] + farT[0, 0]
            dd = v0 - Spo[i, 0, 0] - near[0, 0] - far[0, 0]
            v5 = v0 - far[0, 0] + farA[0, 0]
            v6 = v0 - far[0, 0] + farB[0, 0]
            m = mom.get(int(round(th)), float("nan"))
            dp0 = u - (u @ nrm) * nrm
            if np.linalg.norm(dp0) > 1e-9:
                dp0 /= np.linalg.norm(dp0)
                sx = np.array([crossing(C4, r, -dp0) for r in cf])
                wgt = 2 * T(np.sqrt(2 * k * sx) * np.sin(psi / 2)) - 1
            else:
                wgt = np.ones(len(cf))
            poT = cpo * np.cos(np.radians(th)) * np.sum(Af * wgt * np.exp(2j * k * cf @ u))
            r1 = poT + near[0, 0] + farS[0, 0]
            r2 = poT + near[0, 0] + farD[0, 0]
            r3 = Spo[i, 0, 0] + near[0, 0] + farD[0, 0]
            r4 = r2 + dd
            rows3.append(f"{b:2s} | {th:4.0f} | {m:7.2f} | {dB(v0):7.2f} | {dB(r1):7.2f} | {dB(r2):7.2f} | {dB(poT):7.2f} | {dB(r3):7.2f} | {dB(r4):7.2f}")
            G2 = [(Spo[i, 0, 0] + near[0, 0] + g[0, 0]) for g in (farT, farD, farA, farB)]
            rows2.append(f"{b:2s} | {th:4.0f} | {m:7.2f} | {dB(v0):7.2f} | near {dB(near[0, 0]):7.2f} | " + " | ".join(f"{dB(x):7.2f}" for x in G2))
            print(f"{b:2s} | {th:4.0f} | {m:7.2f} | {dB(v0):7.2f} | {dB(v1):7.2f} | {dB(v2):7.2f} | {dB(v3):7.2f} | {dB(v4):7.2f} | dd {dB(dd):7.2f} | {dB(v5):7.2f} | {dB(v6):7.2f}")

    print("\n".join(rows3))
    print("\nno double diffraction: band | angle | MoM | engine | near edges | G = T^2 | (2T-1)^2 | min(1, 2x^2) | 1 - exp(-2x^2)")
    print("\n".join(rows2))


if __name__ == "__main__":
    main()
