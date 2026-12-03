#!/usr/bin/env python3
"""Check (b) of the MEC prototype (framing 3 Dec 2026): the three plates cut in their own plane (67.5 / 45 deg diamonds,
60 deg triangle), HH, first-order edges, Keller - PO (= the engine) against Michaeli's EECs, both against the MoM of
checks.md / checks_tw.md, with the s3_checks criteria (lobe cores, flanks, tips median).

In the plate plane the incidence grazes both faces (phi0 = pi for an edge seen from outside): the MEC is evaluated
just above and just below the plane (u tilted by +-DELTA about the plate) and averaged. Variants: edges counted only
from outside (as the engine), or every edge (the far edges, seen across the plate, too). Reads files only.

  python diagnostics/mec_shapes.py
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import mec_proto as MP                                               # noqa: E402
import tw_second_shapes as TS                                        # noqa: E402
from ser.params import load                                          # noqa: E402

DELTA = 1e-4


def cut(Pv, ang, f, method, every):
    k = 2 * np.pi * f / TS.C0
    n = len(Pv)
    cen = Pv.mean(0)
    z = np.array([0.0, 0.0, 1.0])
    out = np.zeros(len(ang), complex)
    for i, th in enumerate(np.radians(ang)):
        u0 = np.array([np.cos(th), np.sin(th), 0.0])
        H = np.array([-np.sin(th), np.cos(th), 0.0])
        for e in range(n):
            p1 = np.r_[Pv[e], 0.0]
            p2 = np.r_[Pv[(e + 1) % n], 0.0]
            L = np.linalg.norm(p2 - p1)
            t = (p2 - p1) / L
            nout = np.cross(t, z)
            if nout @ (np.r_[cen, 0.0] - (p1 + p2) / 2) > 0:
                nout = -nout
            if not every and u0 @ nout <= 0:
                continue
            e1, y1 = -nout, z
            mid = (p1 + p2) / 2
            if method == "keller":
                S = MP.keller_S(u0, H, z, t, e1, y1, 2 * np.pi, L, mid, k)[0, 0]
            else:
                S = 0
                for sg in (1, -1):
                    u = u0 + sg * DELTA * z
                    u /= np.linalg.norm(u)
                    Hs = np.cross(z, u) if abs(u @ z) < 0.99 else H
                    Hs /= np.linalg.norm(Hs)
                    Vs = np.cross(u, Hs)
                    S = S + 0.5 * MP.mec_S(u, Hs, Vs, t, e1, y1, 2 * np.pi, L, mid, k)[0, 0]
            out[i] += S
    return out


def main():
    P = load()
    plates = P.get("checks.s3_mom_plates")
    tipz, fl_db, null_db = (float(P.get(x)) for x in ("checks.s3_tw_tip_zone_deg", "checks.s3_lobe_flank_db", "checks.s3_null_db"))
    d = os.path.join(os.path.dirname(HERE), "out", "_common", "S3")
    md1 = open(os.path.join(d, "checks.md"), encoding="utf-8").read()
    md2 = open(os.path.join(d, "checks_tw.md"), encoding="utf-8").read()
    shapes = {"diamond 67.5": (md1, "diamond plate", lambda a: TS.diamond(a, 67.5)),
              "diamond 45": (md2, "diamond plate", lambda a: TS.diamond(a, 45.0)),
              "triangle 60": (md2, "triangle plate", lambda a: TS.triangle(a, 60.0))}
    print("shape | band | engine column vs numpy Keller (median dB) | cores / flanks / tips median (dB): "
          "Keller | MEC outside edges | MEC every edge")
    for sh, (md, tag, poly) in shapes.items():
        for b in TS.BANDS:
            ang, mom, eng, f = TS.table(md, b, tag)
            Pv = poly(float(plates[b]))
            lob = TS.edge_lobes(Pv, f)
            res = []
            for meth, every in (("keller", False), ("mec", False), ("mec", True)):
                est = TS.dB(cut(Pv, ang, f, meth, every))
                res.append(TS.score(ang, mom, est, lob, tipz, fl_db, null_db))
                if meth == "keller":
                    ok = mom >= mom.max() + null_db
                    agree = float(np.median(np.abs(est[ok] - eng[ok])))
            print(f"{sh:12s} | {b:2s} | {agree:4.2f} | " + " | ".join(f"{c:5.2f} / {fl:5.2f} / {tp:5.2f}" for c, fl, tp in res))


if __name__ == "__main__":
    main()
