#!/usr/bin/env python3
"""Work 3 (3 Dec 2026): the MoM current along the edges (diagnostics/edge_current.py) shows a strong free wave running
BACK toward the radar from the far end of each edge (the end the incident wave leaves), larger than the forward one:
it is launched at the far corner, not reflected from a wave launched at the near one. Form tested here, per edge:
  S_tw = C sin(th) exp(2 j k u.Pr) (1 - exp(-j k L (1 - cos th))) / (j k (1 - cos th))
Pr = far end (smallest u.r), th = angle between u and the edge direction Pr -> Pf. Unlike the near-end form
(tw_second_shapes.py) its phase holds the incident phase at Pr, with no exp(-j k L) of a trip along the edge.
One C fitted on the 67.5 deg diamond in S (tips median), frozen, judged on the three shapes and four bands (same
scores as tw_second_shapes.py); and the best C per case to see whether one fits all. Reads files only.

  python diagnostics/tw_far_launch.py
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import tw_second_shapes as TS                                         # noqa: E402
from ser.params import load                                           # noqa: E402


def far_basis(P, ang, f):
    k = 2 * np.pi * f / TS.C0
    n = len(P)
    Tw = np.zeros(len(ang), complex)
    for i, th in enumerate(np.radians(ang)):
        u = np.array([np.cos(th), np.sin(th)])
        for e in range(n):
            p1, p2 = P[e], P[(e + 1) % n]
            pr, pf = (p1, p2) if u @ p1 <= u @ p2 else (p2, p1)
            L = np.linalg.norm(pf - pr)
            ct = float(u @ (pf - pr)) / L
            st = np.sqrt(max(0.0, 1 - ct * ct))
            x = k * L * (1 - ct)
            integ = L if x < 1e-9 else (1 - np.exp(-1j * x)) / (1j * k * (1 - ct))
            Tw[i] += st * np.exp(2j * k * (u @ pr)) * integ
    return Tw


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
    data = {}
    for sh, (md, tag, poly) in shapes.items():
        for b in TS.BANDS:
            ang, mom, eng, f = TS.table(md, b, tag)
            Pv = poly(float(plates[b]))
            Se, _ = TS.fields(Pv, ang, f)
            data[sh, b] = (ang, mom, eng, f, Pv, Se, far_basis(Pv, ang, f))
    mags = np.logspace(-2.5, 0.5, 200)
    phs = np.linspace(0, 2 * np.pi, 144, endpoint=False)
    CC = (mags[:, None] * np.exp(1j * phs[None, :])).ravel()
    ang, mom, eng, f, Pv, Se, Tw = data["diamond 67.5", "S"]
    lob = TS.edge_lobes(Pv, f)
    best = min(CC, key=lambda c: TS.score(ang, mom, TS.dB(Se + c * Tw), lob, tipz, fl_db, null_db)[2])
    print(f"far-end launch, C fitted on the 67.5 deg diamond S tips: |C| {abs(best):.3f}, phase {np.degrees(np.angle(best)) % 360:.0f} deg\n")
    print("shape | band | cores: engine -> +TW | flanks: engine -> +TW | tips median: engine -> +TW | own best C: |C|, phase, tips")
    for (sh, b), (ang, mom, eng, f, Pv, Se, Tw) in data.items():
        lob = TS.edge_lobes(Pv, f)
        e0 = TS.score(ang, mom, eng, lob, tipz, fl_db, null_db)
        e1 = TS.score(ang, mom, TS.dB(Se + best * Tw), lob, tipz, fl_db, null_db)
        own = min(CC[::3], key=lambda c: TS.score(ang, mom, TS.dB(Se + c * Tw), lob, tipz, fl_db, null_db)[2])
        e2 = TS.score(ang, mom, TS.dB(Se + own * Tw), lob, tipz, fl_db, null_db)
        print(f"{sh:12s} | {b:2s} | {e0[0]:4.2f} -> {e1[0]:4.2f} | {e0[1]:5.2f} -> {e1[1]:5.2f} | {e0[2]:5.2f} -> {e1[2]:5.2f} | "
              f"{abs(own):.3f}, {np.degrees(np.angle(own)) % 360:3.0f} deg, {e2[2]:5.2f}")


if __name__ == "__main__":
    main()
