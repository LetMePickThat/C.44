#!/usr/bin/env python3
"""Work 3 (quiet sectors too low, 3 Dec 2026): WHERE on the plate is the field the engine misses?

For a few directions where the engine is far below the MoM, the MoM surface current minus the PO current (the
"fringe" current, the whole current in the plate plane where PO is zero) is radiated zone by zone (the RWG unknowns
grouped by where they sit): corners (within CORNER_LAMBDA of a vertex), edges (within EDGE_LAMBDA of an edge, outside
the corners), interior (the rest). The zones add up to the whole fringe field exactly. Printed per direction: MoM,
engine (PO + edges + double diffraction), the fringe field (MoM - PO) and each zone's share, in dBsm.

PO current 2 n x H_inc on the lit side, projected on the RWG space; its far field is set to the engine's PO by one
complex factor fitted over the directions (checked: the spread of that factor is printed).

  python diagnostics/fringe_zones.py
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
CORNER_LAMBDA = 0.5
EDGE_LAMBDA = 0.25
BAND = "S"


def seg_dist(X, A, B):
    d = B - A
    t = np.clip(((X - A) @ d) / (d @ d), 0, 1)
    return np.linalg.norm(X - (A + t[:, None] * d), axis=1)


def _po(bempp, j0, u, k):
    """PO current j0 exp(j k u.x) (the incident phase, s0 = -u), numba callable with its constants closed over."""
    @bempp.complex_callable
    def f(x, n, domain_index, result):
        result[:] = j0 * np.exp(1j * k * np.dot(x, u))
    return f


def solve(V, T, k, U, Hs, Vs, corners, nrm):
    """MoM per direction and polarisation, split by zone; PO far field of the projected PO current."""
    import bempp_cl.api as bempp
    import scipy.linalg as sla
    grid = bempp.Grid(np.ascontiguousarray(V.T), np.ascontiguousarray(T.T.astype(np.uint32)))
    rwg = bempp.function_space(grid, "RWG", 0)
    snc = bempp.function_space(grid, "SNC", 0)
    A = bempp.operators.boundary.maxwell.electric_field(rwg, rwg, snc, k).weak_form()
    A = A.A if hasattr(A, "A") else A.to_dense()
    lu = sla.lu_factor(A)
    # where each unknown sits: mean of the centroids of its elements
    l2g, mult = np.asarray(rwg.local2global), np.asarray(rwg.local_multipliers)
    cen = V[T].mean(1)
    pos = np.zeros((rwg.global_dof_count, 3))
    cnt = np.zeros(rwg.global_dof_count)
    for e in range(len(T)):
        for j in range(3):
            if mult[e, j] != 0:
                pos[l2g[e, j]] += cen[e]
                cnt[l2g[e, j]] += 1
    pos /= np.maximum(cnt, 1)[:, None]
    lam = 2 * np.pi / k
    nc = len(corners)
    dc = np.min([np.linalg.norm(pos - c, axis=1) for c in corners], 0)
    de = np.min([seg_dist(pos, corners[i], corners[(i + 1) % nc]) for i in range(nc)], 0)
    zone = np.where(dc <= CORNER_LAMBDA * lam, 0, np.where(de <= EDGE_LAMBDA * lam, 1, 2))
    out = []
    for i, u in enumerate(U):
        ff = bempp.operators.far_field.maxwell.electric_field(rwg, u.reshape(3, 1), k)
        res = {}
        for jp, p in enumerate((Hs[i], Vs[i])):
            g = bempp.GridFunction(rwg, fun=SC._trace(bempp, np.asarray(p, float), -np.asarray(u, float), float(k)),
                                   dual_space=snc)
            c = sla.lu_solve(lu, g.projections(snc))
            q = Hs[i] if jp == 0 else Vs[i]
            S_of = lambda coef: complex(q @ (-(ff * bempp.GridFunction(rwg, coefficients=coef))[:, 0]))
            parts = [S_of(np.where(zone == z, c, 0)) for z in (0, 1, 2)]
            # PO current on the lit side: 2 n x H, H = s0 x E (s0 = -u), unit impedance (scale fitted below)
            sgn = 1.0 if u @ nrm >= 0 else -1.0
            n_lit = sgn * nrm
            Hinc = np.cross(-u, p)

            gpo = bempp.GridFunction(rwg, fun=_po(bempp, 2 * np.cross(n_lit, Hinc), np.asarray(u, float), float(k)),
                                     dual_space=rwg)
            cpo = gpo.coefficients
            po_parts = [S_of(np.where(zone == z, cpo, 0)) for z in (0, 1, 2)]
            res[jp] = (sum(parts), parts, sum(po_parts), po_parts)
        out.append(res)
    return out, zone


def main():
    P = load()
    B = F.basis(P)
    lo, hi = P.bands()[BAND]
    f = 0.5 * (lo + hi) * 1e9
    lam = C0 / f
    k = 2 * np.pi / lam
    a = float(P.get("checks.s3_mom_plates")[BAND])
    h = float(P.get("checks.s3_mom_mesh_lambda")) * lam
    bands = P.bands()
    db = lambda s: 10 * np.log10(max(4 * np.pi * abs(s) ** 2, 1e-30))
    cases = []
    # in-plane cuts (legacy plane x = 0, cut from the nose at el 0)
    half = np.radians(90 - 67.5)
    Ld, Wd = a * np.cos(half), a * np.sin(half)
    cases.append(("diamond 67.5", SC.diamond_mesh(a, h, 67.5), SC.diamond_mesh(a, a, 67.5),
                  [np.array(x) for x in ([0, Ld, 0], [0, 0, Wd], [0, -Ld, 0], [0, 0, -Wd])], [0.0, 10.0, 170.0], "inplane"))
    Ht, Wt = a * np.cos(np.radians(30)), a * np.sin(np.radians(30))
    cases.append(("triangle 60", SC.triangle_mesh(a, h, 60.0), SC.triangle_mesh(a, a, 60.0),
                  [np.array(x) for x in ([0, 2 * Ht / 3, 0], [0, -Ht / 3, Wt], [0, -Ht / 3, -Wt])], [0.0, 10.0, 170.0], "inplane"))
    hp = a / 2
    cases.append(("square diag", SC.plate_mesh(a, h), SC.plate_mesh(a, a),
                  [np.array(x) for x in ([-hp, 0, -hp], [hp, 0, -hp], [hp, 0, hp], [-hp, 0, hp])], [40.0, 60.0, 75.0], "diag"))
    for name, (Vm, Tm), (Vp, Tp), corners, angs, kind in cases:
        angs = np.array(angs)
        if kind == "inplane":
            Vm, Vp = F.from_legacy(B, Vm), F.from_legacy(B, Vp)
            corners = [F.from_legacy(B, c.reshape(1, 3))[0] for c in corners]
            nrm = F.from_legacy(B, np.array([[1.0, 0, 0]]))[0] - F.from_legacy(B, np.zeros((1, 3)))[0]
            U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, angs, np.zeros_like(angs)))
        else:
            d = np.array([1.0, 0, 1.0]) / np.sqrt(2)
            nrm = np.array([0.0, 1.0, 0.0])
            r = np.radians(angs)
            U = np.sin(r)[:, None] * d + np.cos(r)[:, None] * nrm
            Hs = np.tile(np.cross(nrm, d), (len(angs), 1))
            Vs = np.cross(U, Hs)
        nrm = nrm / np.linalg.norm(nrm)
        res, zone = solve(Vm, Tm, k, U, Hs, Vs, corners, nrm)
        Spo, Spe = SC.po_edges(P, Vp, Tp, U, Hs, Vs, f, BAND, bands)
        print(f"\n== {name}, {BAND} {f / 1e9:.1f} GHz, side {a} m; unknowns: corners {int((zone == 0).sum())}, edges "
              f"{int((zone == 1).sum())}, interior {int((zone == 2).sum())}")
        # one complex factor maps the projected PO far field to the engine's PO
        num, den = [], []
        for i in range(len(angs)):
            for jp in (0, 1):
                if abs(Spo[i, jp, jp]) > 1e-9:
                    num.append(Spo[i, jp, jp])
                    den.append(res[i][jp][2])
        fac = np.sum(np.conj(den) * np.array(num)) / max(np.sum(np.abs(den) ** 2), 1e-300) if num else 1.0
        if num:
            spread = [abs(n_ / (fac * d_)) for n_, d_ in zip(num, den)]
            print(f"   PO factor |{abs(fac):.3f}| phase {np.degrees(np.angle(fac)):.0f} deg, ratio spread {min(spread):.2f}-{max(spread):.2f}")
        print("   angle pol | MoM | engine | fringe MoM - PO | corners | edges | interior   (dBsm; zones of the fringe)")
        for i, th in enumerate(angs):
            for jp, pol in ((0, "HH"), (1, "VV")):
                tot, parts, pot, po_parts = res[i][jp]
                fr = [parts[z] - fac * po_parts[z] for z in (0, 1, 2)]
                print(f"   {th:5.0f} {pol} | {db(tot):7.2f} | {db(Spe[i, jp, jp]):7.2f} | {db(sum(fr)):7.2f} | "
                      f"{db(fr[0]):7.2f} | {db(fr[1]):7.2f} | {db(fr[2]):7.2f}")


if __name__ == "__main__":
    main()
