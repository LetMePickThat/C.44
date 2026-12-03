#!/usr/bin/env python3
"""Check of the narrow-peak directions (ser/peaks.py), engines only, no stage run: does a peak missed by the 1 deg grid
come back with the added directions?

  1. facet: PEC square plate (peaks.check side), normal placed in the middle of a grid cell; S2 engine (PO) on the grid
     points around the normal and on the facet-zone directions; reference 4 pi A^2 / lambda^2.
  2. edge: PEC rectangular plate with long edges of 2 m, edge direction oblique to the grid; S3 first-order edge
     engine on the grid points near the edge circle and on the circle directions; reference L^2 / pi (E along the edge,
     direction in the plate plane).
Band Ku (centre frequency). Output printed. Run only with the user's OK.

  python tools/check_peaks.py
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ser import edges as ED, frame as F, peaks as PK, po            # noqa: E402
from ser.params import load                                         # noqa: E402

C0 = po.C0
BAND = "Ku"


def plate(n, e1, e2, a, b):
    """Two triangles: centre 0, sides a along e1 and b along e2."""
    c = [(-a / 2) * e1 + (-b / 2) * e2, (a / 2) * e1 + (-b / 2) * e2, (a / 2) * e1 + (b / 2) * e2, (-a / 2) * e1 + (b / 2) * e2]
    return np.array(c), np.array([[0, 1, 2], [0, 2, 3]])


def frame_at(B, az, el):
    u, h, v = (np.asarray(x, float).reshape(3) for x in F.obj_vectors(B, az, el))
    return u, h, v


def grid_dirs(B, step=1.0):
    az = np.arange(round(360 / step)) * step
    el = np.arange(round(180 / step) + 1) * step - 90
    AZ, EL = np.meshgrid(az, el)
    return AZ.ravel(), EL.ravel()


def db(S):
    return 10 * np.log10(np.maximum(4 * np.pi * np.abs(S) ** 2, 1e-30))


def main():
    P = load()
    B = F.basis(P)
    f = po.band_freqs(P, BAND)
    ic = len(f) // 2
    lam = C0 / f[ic]
    AZ, EL = grid_dirs(B)
    Ug, Hg, Vg = (x.reshape(-1, 3) for x in F.obj_vectors(B, AZ, EL))

    # ---- 1. facet
    from ser.sbr_gpu import SbrEngine
    n, e1, e2 = frame_at(B, 45.5, 30.5)                    # normal in the middle of a 1 deg cell
    a = 0.5
    V, T = plate(n, e1, e2, a, a)
    r = PK.directions(P, "check", V, T, np.ones(len(T), bool), None, None, 1.0, B, bands=[BAND])
    pa, pe = r["per_band"][BAND]["az"], r["per_band"][BAND]["el"]
    Up, Hp, Vp = (x.reshape(-1, 3) for x in F.obj_vectors(B, pa, pe))
    near = Ug @ n >= np.cos(np.radians(3.0))
    lo, hi = V.min(0) - 0.01, V.max(0) + 0.01
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    eng = SbrEngine(V, T)
    d = po.ray_spacing(P, BAND)
    Sg = eng.run(Ug[near], Hg[near], Vg[near], f, d, corners, 1)[0].sum(1)[:, ic]
    Sp = eng.run(Up, Hp, Vp, f, d, corners, 1)[0].sum(1)[:, ic]
    ref = 10 * np.log10(4 * np.pi * a ** 4 / lam ** 2)
    hh_g, hh_p = db(Sg[:, 0, 0]), db(Sp[:, 0, 0])
    print(f"1. facet: plate {a} m, normal at az 45.5 / el 30.5, {BAND} {f[ic] / 1e9:.3f} GHz, lobe {np.degrees(lam / a):.2f} deg; "
          f"{len(pa)} zone directions ({r['per_band'][BAND]['n_facet_zones']} zone)")
    print(f"   closed form 4 pi A^2 / lambda^2 = {ref:.2f} dBsm; max on the grid (within 3 deg) {hh_g.max():.2f} dBsm "
          f"({hh_g.max() - ref:+.2f} dB); max on the zone {hh_p.max():.2f} dBsm ({hh_p.max() - ref:+.2f} dB)")

    # ---- 2. edge
    from ser.edge_gpu import EdgeEngine
    t = np.asarray(frame_at(B, 20.3, 10.7)[0])            # edge direction, oblique to the grid
    nn = np.cross(t, np.asarray(frame_at(B, 110.0, 0.0)[0]))
    nn /= np.linalg.norm(nn)
    w = np.cross(nn, t)
    L, W = 2.0, 0.3
    V2, T2 = plate(nn, t, w, L, W)
    r2 = PK.directions(P, "check", V2, T2, np.ones(len(T2), bool), None, None, 1.0, B, bands=[BAND])
    ca, ce = r2["per_band"][BAND]["az"], r2["per_band"][BAND]["el"]
    Uc, Hc, Vc = (x.reshape(-1, 3) for x in F.obj_vectors(B, ca, ce))
    oncirc = np.abs(Ug @ t) <= np.sin(np.radians(1.0))
    ed = ED.extract(V2, T2, float(P.get("physics.sharp_edge_deg")))
    seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * C0 / (P.bands()[BAND][1] * 1e9))
    e2g = EdgeEngine(V2, T2)
    Seg = e2g.run(Ug[oncirc], Hg[oncirc], Vg[oncirc], f, seg)[0][:, ic]
    Sec = e2g.run(Uc, Hc, Vc, f, seg)[0][:, ic]
    pol = lambda S: db(np.linalg.svd(S, compute_uv=False)[:, 0])   # best polarisation (largest singular value)
    ref2 = 10 * np.log10(L * L / np.pi)
    gq, cq = pol(Seg), pol(Sec)
    # in the plate plane (the closed form): circle directions within 2 deg of the plate plane
    inpl = np.abs(Uc @ nn) <= np.sin(np.radians(2.0))
    print(f"2. edge: plate {L} x {W} m, edge along az 20.3 / el 10.7, lobe {np.degrees(lam / L):.2f} deg; "
          f"{r2['n_circles']} circles, {len(ca)} circle directions; edges first order only (no PO, no double diffraction)")
    print(f"   closed form L^2 / pi = {ref2:.2f} dBsm (E along the edge, in the plate plane); grid points within 1 deg of "
          f"the circle: {int(oncirc.sum())}, their max {gq.max():.2f} dBsm; circle directions max {cq.max():.2f} dBsm, "
          f"in the plate plane {cq[inpl].max() if inpl.any() else float('nan'):.2f} dBsm")
    # the same aspect seen by the grid and by the circle: for each circle direction, the nearest grid point
    gmed = np.median(gq)
    print(f"   median over the grid points near the circle {gmed:.2f} dBsm vs over the circle {np.median(cq):.2f} dBsm "
          f"({np.median(cq) - gmed:+.2f} dB)")


if __name__ == "__main__":
    main()
