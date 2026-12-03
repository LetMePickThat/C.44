#!/usr/bin/env python3
"""Traveling-wave framing, 3 Dec 2026: does the per-edge traveling-wave form, with ONE coefficient C fitted on the
67.5 deg diamond (S band), also mend the two second shapes (45 deg diamond, 60 deg triangle)?

In the plate plane, HH (E in the plane, along the edges' binormal): first-order edges (numpy copy of the engine's
Keller - PO, convex polygon, an edge returns when the radar is on its outer side) plus, per edge, the Peters form
  S_tw = C sin(th) exp(j k u.(Pf + Pr)) exp(-j k L) (1 - exp(-j k L (1 - cos th))) / (j k (1 - cos th)),
th = angle between u and the edge, Pf = end nearer the radar. C fitted on the 67.5 deg diamond in S (median gap in the
tips zone), frozen. MoM and engine values read from out/_common/S3/checks.md (67.5 deg diamond) and checks_tw.md.
Scores per shape and band (HH): lobe cores / flanks (s3_checks criteria) and the median gap within
checks.s3_tw_tip_zone_deg of the tips; the numpy edges alone are printed against the engine to show they stand for it.
Reads files only, nothing written.

  python diagnostics/tw_second_shapes.py
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from ser.params import load                                         # noqa: E402

C0 = 299792458.0
HPX = 1.392
BANDS = ("S", "C", "X", "Ku")


def table(md, band, tag):
    blk = re.split(r"\n## ", md.split(f"## {band}: {tag}")[1])[0]
    a = np.array(re.findall(r"^\| (\d+) \| HH \| (-?[\d.]+) \| (-?[\d.]+) \|", blk, re.M), float)
    f = float(re.search(r"at ([\d.]+) GHz", blk).group(1)) * 1e9
    return a[:, 0], a[:, 1], a[:, 2], f


def diamond(a, sweep):
    half = np.radians(90 - sweep)
    L, W = a * np.cos(half), a * np.sin(half)
    return np.array([[L, 0], [0, W], [-L, 0], [0, -W]])


def triangle(a, apex):
    h = np.radians(apex / 2)
    H, Wb = a * np.cos(h), a * np.sin(h)
    return np.array([[2 * H / 3, 0], [-H / 3, Wb], [-H / 3, -Wb]])


def fields(P, ang, f):
    """First-order edges Se and traveling-wave basis Tw (C = 1), cut angle from the nose (+x), in the plate plane."""
    k = 2 * np.pi * f / C0
    cen = P.mean(0)
    n = len(P)
    Se = np.zeros(len(ang), complex)
    Tw = np.zeros(len(ang), complex)
    for i, th in enumerate(np.radians(ang)):
        u = np.array([np.cos(th), np.sin(th)])
        for e in range(n):
            p1, p2 = P[e], P[(e + 1) % n]
            l = np.linalg.norm(p2 - p1)
            t = (p2 - p1) / l
            nout = np.array([t[1], -t[0]])
            if np.dot(nout, (p1 + p2) / 2 - cen) < 0:
                nout = -nout
            c = np.dot(u, t)
            pf, pr = (p2, p1) if c > 0 else (p1, p2)
            ct = abs(c)
            st = np.sqrt(max(0.0, 1 - ct * ct))
            x = k * l * (1 - ct)
            integ = l if x < 1e-9 else (1 - np.exp(-1j * x)) / (1j * k * (1 - ct))
            Tw[i] += st * np.exp(1j * k * np.dot(u, pf + pr)) * np.exp(-1j * k * l) * integ
            if np.dot(u, nout) <= 0:
                continue
            if abs(c) < 1e-9:
                Se[i] += -l / (2 * np.pi) * np.exp(2j * k * np.dot(u, (p1 + p2) / 2))
            else:
                Se[i] += -(np.exp(2j * k * np.dot(u, p2)) - np.exp(2j * k * np.dot(u, p1))) / (2 * np.pi * 2j * k * c)
    return Se, Tw


def edge_lobes(P, f):
    """(normal angle from the nose in deg, half-power half-width, first-null half-width) per edge, in [0, 180]."""
    lam = C0 / f
    cen = P.mean(0)
    out = []
    for e in range(len(P)):
        p1, p2 = P[e], P[(e + 1) % len(P)]
        l = np.linalg.norm(p2 - p1)
        t = (p2 - p1) / l
        nn = np.array([t[1], -t[0]])
        if np.dot(nn, (p1 + p2) / 2 - cen) < 0:
            nn = -nn
        a = np.degrees(np.arctan2(nn[1], nn[0]))
        if -1e-6 <= a <= 180 + 1e-6:
            out.append((a, np.degrees(np.arcsin(min(1, HPX * lam / (2 * np.pi * l)))),
                        np.degrees(np.arcsin(min(1, lam / (2 * l))))))
    return out


def score(ang, mom, est, lobes, tipz, fl_db, null_db):
    gap = np.abs(est - mom)
    core, flank = [], []
    for nn, hc, hz in lobes:
        d = np.abs(ang - nn)
        z = d <= hz
        if not z.any():
            continue
        pk = mom[z].max()
        ok = mom >= mom.max() + null_db
        core += list(gap[(d <= hc) & ok])
        flank += list(gap[(d > hc) & z & (mom >= pk - fl_db) & ok])
    inl = np.zeros(len(ang), bool)
    for nn, hc, hz in lobes:
        inl |= np.abs(ang - nn) <= hz
    tip = ((ang <= tipz) | (ang >= 180 - tipz)) & ~inl
    mx = lambda v: max(v) if v else float("nan")
    return mx(core), mx(flank), float(np.median(gap[tip]))


dB = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))


def main():
    P = load()
    plates = P.get("checks.s3_mom_plates")
    tipz = float(P.get("checks.s3_tw_tip_zone_deg"))
    fl_db = float(P.get("checks.s3_lobe_flank_db"))
    null_db = float(P.get("checks.s3_null_db"))
    sw2, apex = float(P.get("checks.s3_tw_diamond_sweep_deg")), float(P.get("checks.s3_tw_triangle_apex_deg"))
    d = os.path.join(HERE, "out", "_common", "S3")
    md1 = open(os.path.join(d, "checks.md"), encoding="utf-8").read()
    md2 = open(os.path.join(d, "checks_tw.md"), encoding="utf-8").read()
    shapes = {"diamond 67.5": (md1, "diamond plate", lambda a: diamond(a, 67.5)),
              f"diamond {sw2:g}": (md2, "diamond plate", lambda a: diamond(a, sw2)),
              f"triangle {apex:g}": (md2, "triangle plate", lambda a: triangle(a, apex))}
    data = {}
    for sh, (md, tag, poly) in shapes.items():
        for b in BANDS:
            blks = [x for x in md.split(f"## {b}: {tag}")[1:]]
            # the right block: diamond 67.5 lives alone in checks.md; the 45 deg one is the only diamond of checks_tw.md
            ang, mom, eng, f = table(md, b, tag)
            Pv = poly(float(plates[b]))
            Se, Tw = fields(Pv, ang, f)
            data[sh, b] = (ang, mom, eng, f, Pv, Se, Tw)
    # fit C on the 67.5 deg diamond in S: median gap in the tips zone
    ang, mom, eng, f, Pv, Se, Tw = data["diamond 67.5", "S"]
    lob = edge_lobes(Pv, f)
    mags = np.logspace(-2.5, 0.3, 200)
    phs = np.linspace(0, 2 * np.pi, 144, endpoint=False)
    CC = (mags[:, None] * np.exp(1j * phs[None, :])).ravel()
    best = min(CC, key=lambda c: score(ang, mom, dB(Se + c * Tw), lob, tipz, fl_db, null_db)[2])
    print(f"C fitted on the 67.5 deg diamond, S, tips zone: |C| {abs(best):.3f}, phase {np.degrees(np.angle(best)):.0f} deg\n")
    print("shape | band | numpy edges vs engine (median dB) | cores: engine -> +TW | flanks: engine -> +TW | "
          "tips median: engine -> +TW | own best C for the tips: |C|, phase, tips")
    for (sh, b), (ang, mom, eng, f, Pv, Se, Tw) in data.items():
        lob = edge_lobes(Pv, f)
        e0 = score(ang, mom, eng, lob, tipz, fl_db, null_db)
        e1 = score(ang, mom, dB(Se + best * Tw), lob, tipz, fl_db, null_db)
        ok = mom >= mom.max() + null_db
        agree = float(np.median(np.abs(dB(Se)[ok] - eng[ok])))
        own = min(CC[::3], key=lambda c: score(ang, mom, dB(Se + c * Tw), lob, tipz, fl_db, null_db)[2])
        e2 = score(ang, mom, dB(Se + own * Tw), lob, tipz, fl_db, null_db)
        print(f"{sh:13s} | {b:2s} | {agree:4.2f} | {e0[0]:4.2f} -> {e1[0]:4.2f} | {e0[1]:5.2f} -> {e1[1]:5.2f} | "
              f"{e0[2]:5.2f} -> {e1[2]:5.2f} | {abs(own):.3f}, {np.degrees(np.angle(own)) % 360:3.0f} deg, {e2[2]:5.2f}")


if __name__ == "__main__":
    main()
