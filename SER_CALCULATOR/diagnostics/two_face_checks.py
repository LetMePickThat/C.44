#!/usr/bin/env python3
"""Checks of the two-face sheet model (diagnostics/two_face.py, 3 Dec 2026) against the cached MoM, no new MoM:
  1  square plate, principal cut (item 1, checks.md), HH, 0-90 deg            every band
  2  square plate, diagonal cut (mom_cache_plate_diag_<band>.npz), HH and VV   bands with a cache
  3  in-plane cuts of the 67.5 / 45 deg diamonds and the 60 deg triangle: VV (E normal to the plate; MoM exactly 0)
Printed: engine (PO + edges + double diffraction, s3_checks.po_edges) and the model (weighted PO + near edges + far
edges corrected, no double diffraction), gaps to the MoM by angle zone. Reads caches and reports, writes nothing.

  python diagnostics/two_face_checks.py
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import s3_checks as SC                                                # noqa: E402
import two_face as TF                                                 # noqa: E402
from ser import frame as F                                            # noqa: E402
from ser.params import load                                           # noqa: E402

C0 = 299792458.0
dB = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))


X0 = (None, 0.5, 1.0, 1.5, 2.0)            # option A (user 3 Dec 2026): the model only where x_c <= X0; None = everywhere


def x_crit(u, C, nrm, k):
    """x = sqrt(2 k D) sin(psi / 2), D = extent of the sheet along the in-plane travel (largest back distance)."""
    psi, dp, _ = TF.geometry(u, C, nrm, k)
    if dp is None:
        return np.inf if psi > 0.1 else 0.0
    D = max(TF.back_distance(C, c, dp) for c in C)
    return float(np.sqrt(2 * k * D) * np.sin(psi / 2))


def blend(U, C, nrm, k, Smodel, Sengine, x0):
    if x0 is None:
        return Smodel
    out = Sengine.copy()
    for i, u in enumerate(U):
        if x_crit(u, C, nrm, k) <= x0:
            out[i] = Smodel[i]
    return out


def model(U, Hs, Vs, C, nrm, k, Vf, Tf, c0, Spo, Spe):
    """weighted PO + near + far corrected + the engine's double diffraction (Spe - Spo - numpy edges) without p-p."""
    cf, Af = TF.facets(Vf, Tf)
    out = np.zeros((len(U), 2, 2), complex)
    for i, u in enumerate(U):
        near, far, farc = TF.edges(u, Hs[i], Vs[i], C, nrm, k)
        dd = Spe[i] - Spo[i] - near - far
        p, s_ = TF.ps_basis(u, nrm)
        D = TF.to_ps(dd, Hs[i], Vs[i], p, s_)
        D[0, 0] = 0.0
        out[i] = TF.po(u, Hs[i], Vs[i], C, nrm, k, cf, Af, c0) + near + farc + TF.from_ps(D, Hs[i], Vs[i], p, s_)
    return out


def calib(P, B, f, k, a, lam, legacy):
    """c0: analytic PO of the square at its normal / unweighted numerical sum."""
    U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, np.array([0.0]), np.zeros(1)))
    Vp, Tp = SC.plate_mesh(a, a)
    Vf, Tf = SC.plate_mesh(a, lam / 20)
    VpW, VfW = F.from_legacy(B, Vp), F.from_legacy(B, Vf)
    nrm = F.from_legacy(B, np.array([[0.0, 1.0, 0.0]]))[0] - F.from_legacy(B, np.zeros((1, 3)))[0]
    Spo, _ = SC.po_edges(P, VpW, Tp, U, Hs, Vs, f, "S", P.bands())
    cf, Af = TF.facets(VfW, Tf)
    h = a / 2
    C = F.from_legacy(B, np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]]))
    S1 = TF.po(U[0], Hs[0], Vs[0], C, nrm / np.linalg.norm(nrm), k, cf, Af, 1.0, weighted=False)
    return Spo[0, 0, 0] / S1[0, 0]


def zones(th, m, e, null):
    ok = m >= m.max() + null
    g = np.abs(e - m)
    r = []
    for lo, hi in ((0, 50), (50, 70), (70, 85), (85, 90.1)):
        s = ok & (th >= lo) & (th < hi)
        r.append(f"{np.median(g[s]):5.2f}/{np.max(g[s]):5.2f}" if s.any() else "  -  ")
    z = np.isclose(th, 90.0) & (m < -200)
    if z.any():
        r.append(f"edge-on {e[z][0]:7.1f}")
    return " | ".join(r)


def main():
    P = load()
    B = F.basis(P)
    bands = P.bands()
    null = float(P.get("checks.s3_null_db"))
    plates = P.get("checks.s3_mom_plates")
    out = os.path.join(ROOT, "out", "_common", "S3")
    md1 = open(os.path.join(out, "checks.md"), encoding="utf-8").read()
    md2 = open(os.path.join(out, "checks_tw.md"), encoding="utf-8").read()
    print("gaps to the MoM, median/max dB, zones 0-50 | 50-70 | 70-85 | 85-90 deg (points within the null threshold)")
    for b in ("S", "C", "X", "Ku"):
        f = 0.5 * sum(bands[b]) * 1e9
        lam = C0 / f
        k = 2 * np.pi / lam
        a = float(plates[b])
        c0 = calib(P, B, f, k, a, lam, True)
        # 1 principal cut
        blk = md1.split(f"## {b}: plate")[1].split("\n## ")[0]
        rows = re.findall(r"^\| (\d+) \| HH \| (-?[\d.]+) \|", blk, re.M)
        th = np.array([float(x) for x, _ in rows])
        m = np.array([float(y) for _, y in rows])
        U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, th, np.zeros_like(th)))
        Vp, Tp = SC.plate_mesh(a, a)
        Vf, Tf = SC.plate_mesh(a, lam / 20)
        Spo, Spe = SC.po_edges(P, F.from_legacy(B, Vp), Tp, U, Hs, Vs, f, b, bands)
        nrm = F.from_legacy(B, np.array([[0.0, 1.0, 0.0]]))[0] - F.from_legacy(B, np.zeros((1, 3)))[0]
        nrm /= np.linalg.norm(nrm)
        h = a / 2
        C = F.from_legacy(B, np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]]))
        Sm = model(U, Hs, Vs, C, nrm, k, F.from_legacy(B, Vf), Tf, c0, Spo, Spe)
        print(f"\n{b}: square principal HH   engine {zones(th, m, dB(Spe[:, 0, 0]), null)}")
        for x0 in X0:
            Sx = blend(U, C, nrm, k, Sm, Spe, x0)
            print(f"{b}: square principal HH   x0 {str(x0):4s} {zones(th, m, dB(Sx[:, 0, 0]), null)}")
        # 2 diagonal cut
        cache = os.path.join(out, f"mom_cache_plate_diag_{b}.npz")
        if os.path.exists(cache):
            thd = np.arange(0.0, 90.0 + 1e-9, 1.0)
            d = np.array([1.0, 0.0, 1.0]) / np.sqrt(2)
            ny = np.array([0.0, 1.0, 0.0])
            r = np.radians(thd)
            Ud = np.sin(r)[:, None] * d + np.cos(r)[:, None] * ny
            Hd = np.tile(np.cross(ny, d), (len(thd), 1))
            Vd = np.cross(Ud, Hd)
            Vm, Tm = SC.plate_mesh(a, float(P.get("checks.s3_mom_mesh_lambda")) * lam)
            key = np.array([a, f, float(P.get("checks.s3_mom_mesh_lambda")), 45.0] + list(thd))
            Smo, _ = SC.mom_cached(cache, key, Vm, Tm, k, Ud, Hd, Vd)
            Spd, Sed = SC.po_edges(P, Vp, Tp, Ud, Hd, Vd, f, b, bands)
            Cd = np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]])
            Smd = model(Ud, Hd, Vd, Cd, ny, k, Vf, Tf, c0, Spd, Sed)
            for pol, ii in (("HH", 0), ("VV", 1)):
                mm = dB(Smo[:, ii, ii])
                print(f"{b}: square diagonal {pol}    engine    {zones(thd, mm, dB(Sed[:, ii, ii]), null)}")
                for x0 in X0:
                    Sx = blend(Ud, Cd, ny, k, Smd, Sed, x0)
                    print(f"{b}: square diagonal {pol}    x0 {str(x0):4s} {zones(thd, mm, dB(Sx[:, ii, ii]), null)}")
        # 3 in-plane VV of the three shapes (MoM 0): the model's level
        half = np.radians(90 - 67.5)
        shapes = {"diamond 67.5": [[0, a * np.cos(half), 0], [0, 0, a * np.sin(half)], [0, -a * np.cos(half), 0], [0, 0, -a * np.sin(half)]]}
        h45 = np.radians(90 - 45 / 2 * 2) / 2
        shapes["diamond 45"] = [[0, a * np.cos(np.radians(22.5)), 0], [0, 0, a * np.sin(np.radians(22.5))],
                                [0, -a * np.cos(np.radians(22.5)), 0], [0, 0, -a * np.sin(np.radians(22.5))]]
        Ht, Wt = a * np.cos(np.radians(30)), a * np.sin(np.radians(30))
        shapes["triangle 60"] = [[0, 2 * Ht / 3, 0], [0, -Ht / 3, Wt], [0, -Ht / 3, -Wt]]
        ang = np.arange(0.0, 180.0 + 1e-9, 5.0)
        Ui, Hi, Vi = (x.reshape(-1, 3) for x in F.obj_vectors(B, ang, np.zeros_like(ang)))
        nx = F.from_legacy(B, np.array([[1.0, 0, 0]]))[0] - F.from_legacy(B, np.zeros((1, 3)))[0]
        nx /= np.linalg.norm(nx)
        for name, cor in shapes.items():
            Cw = F.from_legacy(B, np.array(cor, float))
            vv = []
            for i, u in enumerate(Ui):
                near, far, farc = TF.edges(u, Hi[i], Vi[i], Cw, nx, k)
                vv.append(dB((near + farc)[1, 1]))
            print(f"{b}: {name} in-plane VV model edges: max {max(vv):7.1f} dBsm (MoM 0)")


if __name__ == "__main__":
    main()
