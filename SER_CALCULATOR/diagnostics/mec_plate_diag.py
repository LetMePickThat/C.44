#!/usr/bin/env python3
"""MEC framing, 3 Dec 2026, judge where Michaeli can win: PEC square plate (side checks.s3_mom_plates), DIAGONAL cut
(plane through two opposite corners), from the normal (0 deg) to grazing (90 deg) by 1 deg, HH (E normal to the cut
plane) and VV. No edge is seen on its Keller cone and no incidence grazes the plate (but the last point).

MoM (s3_checks.mom_cut, saved every 5 directions, cache out/_common/S3/mom_cache_plate_diag_<band>.npz) against
  engine   = PO + Keller - PO edges + double diffraction (s3_checks.po_edges, the S3 engines)
  + MEC    = the same with the first-order edges replaced by Michaeli's EECs (diagnostics/mec_proto.py)
Criteria of item 1 (specular lobe <= checks.s3_tol_specular_db, then up to checks.s3_off_max_angle_deg median <=
checks.s3_off_median_db and max <= checks.s3_off_max_db; beyond, grazing, documented); points below the MoM max +
checks.s3_null_db left out.

  python diagnostics/mec_plate_diag.py S        (one band per process)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import mec_proto as MP                                               # noqa: E402
import s3_checks as SC                                               # noqa: E402
from ser.params import load                                          # noqa: E402

C0 = 299792458.0


def main(band):
    P = load()
    bands = P.bands()
    a = float(P.get("checks.s3_mom_plates")[band])
    f = 0.5 * sum(bands[band]) * 1e9
    lam = C0 / f
    k = 2 * np.pi / lam
    th = np.arange(0.0, 90.0 + 1e-9, 1.0)
    d = np.array([1.0, 0.0, 1.0]) / np.sqrt(2)                       # the diagonal of the plate (plate in y = 0)
    ny = np.array([0.0, 1.0, 0.0])
    r = np.radians(th)
    U = np.sin(r)[:, None] * d + np.cos(r)[:, None] * ny
    Hs = np.tile(np.cross(ny, d), (len(th), 1))                      # normal to the cut plane
    Vs = np.cross(U, Hs)
    out = os.path.join(ROOT, "out", "_common", "S3")
    print(f"{band}: plate {a} m ({a / lam:.2f} lambda) at {f / 1e9:.3f} GHz, diagonal cut 0-90 deg", flush=True)
    Vm, Tm = SC.plate_mesh(a, float(P.get("checks.s3_mom_mesh_lambda")) * lam)
    key = np.array([a, f, float(P.get("checks.s3_mom_mesh_lambda")), 45.0] + list(th))
    t0 = time.perf_counter()
    Sm, ndof = SC.mom_cached(os.path.join(out, f"mom_cache_plate_diag_{band}.npz"), key, Vm, Tm, k, U, Hs, Vs)
    print(f"  method of moments {ndof} unknowns, {time.perf_counter() - t0:.0f} s", flush=True)
    Vp, Tp = SC.plate_mesh(a, a)
    Spo, Spe = SC.po_edges(P, Vp, Tp, U, Hs, Vs, f, band, bands)
    # first-order edges in numpy: Keller - PO (= the engine's) and MEC, the four edges, radar above (y1 = +y)
    h = a / 2
    C4 = [np.array(x) for x in ([-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h])]
    Sk = np.zeros((len(th), 2, 2), complex)
    Sx = np.zeros((len(th), 2, 2), complex)
    for i in range(len(th)):
        for e in range(4):
            p1, p2 = C4[e], C4[(e + 1) % 4]
            L = np.linalg.norm(p2 - p1)
            t = (p2 - p1) / L
            mid = 0.5 * (p1 + p2)
            e1 = -mid / np.linalg.norm(mid)                         # in the plate, away from the edge
            Sk[i] += MP.keller_S(U[i], Hs[i], Vs[i], t, e1, ny, 2 * np.pi, L, mid, k)
            Sx[i] += MP.mec_S(U[i], Hs[i], Vs[i], t, e1, ny, 2 * np.pi, L, mid, k)
    Snew = Spe - Sk + Sx
    dB = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
    spec = np.degrees(np.arcsin(min(1.0, lam / (2 * a))))
    amax = float(P.get("checks.s3_off_max_angle_deg"))
    null = float(P.get("checks.s3_null_db"))
    print(f"  closed form at the normal 4 pi A^2 / lambda^2 = {10 * np.log10(4 * np.pi * a ** 4 / lam ** 2):.2f} dBsm; "
          f"specular lobe <= {spec:.1f} deg; numpy Keller vs engine edges, median "
          f"{np.median(np.abs(dB(Spo + Sk)[:, 0, 0] - dB(Spe)[:, 0, 0])):.2f} dB (HH, double diffraction left in the engine)")
    print("  pol | specular max gap: engine / +MEC | off-specular (<= 70 deg) median: engine / +MEC | max: engine / +MEC | grazing (> 70) median: engine / +MEC")
    for pol, (ii, jj) in (("HH", (0, 0)), ("VV", (1, 1))):
        m, e0, e1_ = dB(Sm[:, ii, jj]), dB(Spe[:, ii, jj]), dB(Snew[:, ii, jj])
        ok = m >= m.max() + null
        g0, g1 = np.abs(e0 - m), np.abs(e1_ - m)
        sp, of, gr = ok & (th <= spec), ok & (th > spec) & (th <= amax), ok & (th > amax)
        f2 = lambda g, s, fn: f"{fn(g[s]):5.2f}" if s.any() else "  -  "
        print(f"  {pol} | {f2(g0, sp, np.max)} / {f2(g1, sp, np.max)} | {f2(g0, of, np.median)} / {f2(g1, of, np.median)} | "
              f"{f2(g0, of, np.max)} / {f2(g1, of, np.max)} | {f2(g0, gr, np.median)} / {f2(g1, gr, np.median)}")
    print("  detail every 5 deg: angle | HH MoM engine +MEC | VV MoM engine +MEC")
    for i in range(0, len(th), 5):
        print(f"  {th[i]:4.0f} | {dB(Sm[i, 0, 0]):7.2f} {dB(Spe[i, 0, 0]):7.2f} {dB(Snew[i, 0, 0]):7.2f} | "
              f"{dB(Sm[i, 1, 1]):7.2f} {dB(Spe[i, 1, 1]):7.2f} {dB(Snew[i, 1, 1]):7.2f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "S")
