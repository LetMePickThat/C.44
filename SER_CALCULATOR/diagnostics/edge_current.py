#!/usr/bin/env python3
"""Work 3 (3 Dec 2026): the MoM current along each edge of the plates cut in their own plane (HH, PO = 0 there, so the
whole current is the fringe one), where the engine misses the most.

Per edge: the current along the edge J.t on the elements within STRIP_LAMBDA of it, binned by position s from the
first end (p1 -> p2, the polygon order), and fitted by least squares as
  J.t(s) = a exp(j k (u.t) s)  +  b exp(-j k s)  +  c exp(+j k s)
a: driven by the incident field (its phase along the edge); b: a free wave running p1 -> p2 at the speed of light;
c: one running p2 -> p1. |b|, |c| against |a| tell whether a traveling wave is there, which way it runs and how
much returns from the far corner (|c| / |b| near the p2 end). Residual of the fit printed. Relative values only.

  python diagnostics/edge_current.py
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import s3_checks as SC                                                # noqa: E402
from ser import frame as F                                            # noqa: E402
from ser.params import load                                           # noqa: E402

C0 = 299792458.0
STRIP_LAMBDA = 0.25
BIN_LAMBDA = 0.1
BAND = "S"


def main():
    import bempp_cl.api as bempp
    import scipy.linalg as sla
    P = load()
    B = F.basis(P)
    lo, hi = P.bands()[BAND]
    f = 0.5 * (lo + hi) * 1e9
    lam = C0 / f
    k = 2 * np.pi / lam
    a = float(P.get("checks.s3_mom_plates")[BAND])
    h = float(P.get("checks.s3_mom_mesh_lambda")) * lam
    half = np.radians(90 - 67.5)
    Ld, Wd = a * np.cos(half), a * np.sin(half)
    Ht, Wt = a * np.cos(np.radians(30)), a * np.sin(np.radians(30))
    cases = [("diamond 67.5", SC.diamond_mesh(a, h, 67.5), [[0, Ld, 0], [0, 0, Wd], [0, -Ld, 0], [0, 0, -Wd]], (0.0, 10.0)),
             ("triangle 60", SC.triangle_mesh(a, h, 60.0), [[0, 2 * Ht / 3, 0], [0, -Ht / 3, Wt], [0, -Ht / 3, -Wt]], (0.0, 10.0))]
    for name, (Vm, Tm), cor, angs in cases:
        V = F.from_legacy(B, Vm)
        C = F.from_legacy(B, np.array(cor, float))
        grid = bempp.Grid(np.ascontiguousarray(V.T), np.ascontiguousarray(Tm.T.astype(np.uint32)))
        rwg = bempp.function_space(grid, "RWG", 0)
        snc = bempp.function_space(grid, "SNC", 0)
        A = bempp.operators.boundary.maxwell.electric_field(rwg, rwg, snc, k).weak_form()
        A = A.A if hasattr(A, "A") else A.to_dense()
        lu = sla.lu_factor(A)
        cen = V[Tm].mean(1)
        U, Hs, _ = (x.reshape(-1, 3) for x in F.obj_vectors(B, np.array(angs), np.zeros(len(angs))))
        print(f"\n== {name}, {BAND} {f / 1e9:.1f} GHz, side {a} m ({a / lam:.1f} lambda), HH; corners in polygon order, "
              "edge e runs from corner e to corner e+1")
        for i, th in enumerate(angs):
            u, p = U[i], Hs[i]
            g = bempp.GridFunction(rwg, fun=SC._trace(bempp, np.asarray(p, float), -np.asarray(u, float), float(k)),
                                   dual_space=snc)
            sol = bempp.GridFunction(rwg, coefficients=sla.lu_solve(lu, g.projections(snc)))
            J = sol.evaluate_on_element_centers().T                     # (n_elem, 3)
            print(f"  -- {th:g} deg from the nose")
            print("   edge | L (lambda) | u.t | |b| / |a|  |c| / |a|  (free waves p1->p2, p2->p1) | fit residual | "
                  "|J.t| per lambda / 2 from p1 (relative)")
            for e in range(len(C)):
                p1, p2 = C[e], C[(e + 1) % len(C)]
                L = np.linalg.norm(p2 - p1)
                t = (p2 - p1) / L
                s = (cen - p1) @ t
                dist = np.linalg.norm(cen - p1 - s[:, None] * t, axis=1)
                sel = (dist <= STRIP_LAMBDA * lam) & (s > 0) & (s < L)
                nb = max(4, int(round(L / (BIN_LAMBDA * lam))))
                edges_ = np.linspace(0, L, nb + 1)
                sb, jb = [], []
                for q in range(nb):
                    m = sel & (s >= edges_[q]) & (s < edges_[q + 1])
                    if m.any():
                        sb.append(s[m].mean())
                        jb.append((J[m] @ t).mean())
                sb, jb = np.array(sb), np.array(jb)
                ut = float(u @ t)
                M = np.stack([np.exp(1j * k * ut * sb), np.exp(-1j * k * sb), np.exp(1j * k * sb)], 1)
                cf, *_ = np.linalg.lstsq(M, jb, rcond=None)
                res = np.linalg.norm(M @ cf - jb) / max(np.linalg.norm(jb), 1e-300)
                ref = max(abs(cf[0]), 1e-300)
                prof = np.abs(jb) / max(np.abs(jb).max(), 1e-300)
                step = max(1, int(round(0.5 / BIN_LAMBDA)))
                print(f"   {e} | {L / lam:4.2f} | {ut:+.2f} | {abs(cf[1]) / ref:6.2f}  {abs(cf[2]) / ref:6.2f} | {res:.2f} | "
                      + " ".join(f"{x:.2f}" for x in prof[::step]))


if __name__ == "__main__":
    main()
