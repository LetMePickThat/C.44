"""Point 8c of the FR review (4 Dec 2026): cross polarisation of the edge fringe against the method of moments.

The HV of S3 on FR comes from the first-order edge fringe of the opaque sheets (ram_generic, carbon_carbon; point 8b,
diagnostics/edge_hv_classes.py). The principal cuts of a square plate give HV = 0 by symmetry, so they say nothing on
it. Here: PEC plates (the square of side checks.s3_mom_plates[band], the diamond of the same side swept by
checks.s3_diamond_sweep_deg) seen along CONICAL cuts: polar angle THETA from the plate normal fixed, azimuth PHI about
the normal from 0 (along the first in-plane axis: an edge normal of the square, the nose of the diamond) to 90 deg.
Off PHI = 0 / 45 / 90 deg (square) or 0 / 90 deg (diamond) no symmetry plane contains the direction, so the MoM HV is
a real cross polarisation. Basis: V = theta-hat (in the plane of the normal and the direction), H = V x U as
part_mom.py; HV = S[..., 0, 1] (receive H, transmit V) as the stages.
Model: S2 + S3 engines (PO, bounces, edges, double diffraction; s3_checks.po_edges); MoM: EFIE (bempp-cl, RWG) on the
plate meshed at checks.s3_mom_mesh_lambda, cached in CACHE_DIR. Writes OUTDIR/edge_hv_mom.md. Nothing in out/.

  python diagnostics/edge_hv_mom.py OUTDIR CACHE_DIR BANDS [THETAS] [PHI_STEP]   e.g. ... S 30,60,80 2
"""
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser.params import load                      # noqa: E402
from ser import po                               # noqa: E402
import s3_checks as SC                           # noqa: E402

C0 = po.C0
NEAR_DB = 20.0       # statistics of the HV gap on the directions where the MoM HV is within this of its max on the ring


def db(s):
    return 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))


def ring(n, e1, e2, theta_deg, phis_deg):
    t, p = np.radians(theta_deg), np.radians(phis_deg)
    rad = np.cos(p)[:, None] * e1 + np.sin(p)[:, None] * e2
    U = np.sin(t) * rad + np.cos(t) * n
    Vs = np.cos(t) * rad - np.sin(t) * n                              # theta-hat
    Hs = np.cross(Vs, U)
    return U, Hs, Vs


def main(outdir, cache, bands_, thetas, step):
    P = load()
    bands = P.bands()
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    phis = np.arange(0.0, 90.0 + 1e-9, step)
    sweep = float(P.get("checks.s3_diamond_sweep_deg"))
    L = ["# Edge cross polarisation against the method of moments (point 8c, 4 Dec 2026)", "",
         f"PEC plates, conical cuts: polar angle theta from the normal, azimuth phi 0-90 deg by {step:g} deg (phi 0 = along "
         f"an edge normal of the square / the nose of the diamond, swept {sweep:g} deg). V = theta-hat, H = V x U, "
         f"HV = S[..., 0, 1]. Model = S2 + S3 engines (PO, edges, double diffraction); MoM = EFIE at "
         f"{P.get('checks.s3_mom_mesh_lambda'):g} lambda. HV gap statistics on the directions where the MoM HV is within "
         f"{NEAR_DB:g} dB of its maximum on the ring; co-pol gaps on the directions within 30 dB of the co-pol maximum.", ""]
    summ = []
    for band in bands_:
        f = 0.5 * (bands[band][0] + bands[band][1]) * 1e9
        lam = C0 / f
        k = 2 * np.pi / lam
        a = float(P.get("checks.s3_mom_plates")[band])
        h = float(P.get("checks.s3_mom_mesh_lambda")) * lam
        plates = {"square": (SC.plate_mesh(a, h), np.array([0, 1.0, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0])),
                  "diamond": (SC.diamond_mesh(a, h, sweep), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]),
                              np.array([0, 0, 1.0]))}
        for pn, ((V, T), n, e1, e2) in plates.items():
            for th in thetas:
                U, Hs, Vs = ring(n, e1, e2, th, phis)
                key = np.array([f, a, h, th, step, len(T), sweep if pn == "diamond" else 0.0], float)
                t0 = time.perf_counter()
                Sm, nd = SC.mom_cached(os.path.join(cache, f"edge_hv_{pn}_{band}_t{th:g}.npz"), key, V, T, k, U, Hs, Vs)
                tm = time.perf_counter() - t0
                Spo, Spe = SC.po_edges(P, V, T, U, Hs, Vs, f, band, bands)
                L += [f"## {band} {f / 1e9:.3f} GHz, {pn} {a:g} m (ka {k * a / 2:.1f}), theta {th:g} deg; MoM {nd} "
                      f"unknowns, {tm:.0f} s", "",
                      "| phi (deg) | MoM HH | full HH | MoM VV | full VV | MoM HV | PO HV | full HV |",
                      "|---|---|---|---|---|---|---|---|"]
                for q in range(len(phis)):
                    L.append(f"| {phis[q]:g} | {db(Sm[q, 0, 0]):.1f} | {db(Spe[q, 0, 0]):.1f} | {db(Sm[q, 1, 1]):.1f} | "
                             f"{db(Spe[q, 1, 1]):.1f} | {db(Sm[q, 0, 1]):.1f} | {db(Spo[q, 0, 1]):.1f} | "
                             f"{db(Spe[q, 0, 1]):.1f} |")
                L.append("")
                mh = db(Sm[:, 0, 1])
                near = mh >= mh.max() - NEAR_DB
                g_hv = db(Spe[:, 0, 1]) - mh
                mean = lambda s_, i, j: 10 * np.log10(max(float(np.mean(4 * np.pi * np.abs(s_[:, i, j]) ** 2)), 1e-30))
                co = []
                for i in (0, 1):
                    mc = db(Sm[:, i, i])
                    u_ = mc >= mc.max() - 30
                    co.append(float(np.median(np.abs(db(Spe[:, i, i]) - mc)[u_])))
                summ.append((band, pn, th, mean(Sm, 0, 1), mean(Spo, 0, 1), mean(Spe, 0, 1),
                             mean(Sm, 0, 1) - 10 * np.log10(0.5 * (10 ** (mean(Sm, 0, 0) / 10) + 10 ** (mean(Sm, 1, 1) / 10))),
                             float(np.median(g_hv[near])), float(np.median(np.abs(g_hv[near]))), co[0], co[1]))
                write(outdir, L, summ)
                print(f"{band} {pn} theta {th:g}: done ({tm:.0f} s MoM)", flush=True)
    write(outdir, L, summ)
    print("\n".join(table(summ)))


def table(summ):
    T = ["## Summary", "",
         "| Band | Plate | theta | mean HV MoM / PO / full (dBsm) | MoM HV - co-pol (dB) | HV gap full - MoM: median / "
         "median |gap| (dB) | co-pol median |gap| HH / VV |", "|---|---|---|---|---|---|---|"]
    for b, pn, th, m1, m2, m3, r, g, ga, c0, c1 in summ:
        T.append(f"| {b} | {pn} | {th:g} | {m1:.1f} / {m2:.1f} / {m3:.1f} | {r:.1f} | {g:+.1f} / {ga:.1f} | "
                 f"{c0:.1f} / {c1:.1f} |")
    return T


def write(outdir, L, summ):
    with open(os.path.join(outdir, "edge_hv_mom.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L[:4] + table(summ) + [""] + L[4:]) + "\n")


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3].split(","), [float(x) for x in (a[4].split(",") if len(a) > 4 else ["30", "60", "80"])],
         float(a[5]) if len(a) > 5 else 2.0)
