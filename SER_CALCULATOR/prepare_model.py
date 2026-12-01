#!/usr/bin/env python3
"""Preparation of an OBJ for the RCS calculator: axes turned to the frame of the tool, openings closed.

The tool works in the SHIP frame of the radar app (user, 1 Dec 2026): nose on frame.nose_axis (+Z), el = +90 deg on
frame.el90_axis (+Y, face 90), az = +90 deg on frame.az90_axis (+X, face 0). This script reads a source OBJ (never
modified), turns it by the proper rotation that brings the given model axes of the nose and of el +90 onto those
axes, welds it (mesh.weld_tol_m), closes every boundary loop by a flat cap
(ear clipping in the mean plane of the loop, winding opposite to the open edges so that the part stays consistently
oriented) and writes the result to models.dir as <name>.obj (triangles, one 'o' block per source object). S0 then
checks and repairs that file like any other model.

  python prepare_model.py SOURCE.obj NAME --nose=-Z --el90=-Y [--keep-open]   (write "=": a value starting with "-")
  (the app's LP_NISO.obj: nose -Z, ship +Y = model -Y, i.e. the 180 deg turn about X of ship.model_nose_axis)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import mesh as M                       # noqa: E402
from ser.params import load                     # noqa: E402

AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def rotation(P, nose: str, el90: str) -> np.ndarray:
    """Proper rotation R (OBJ_tool = R @ OBJ_model) taking the model axes of the nose and of el +90 onto
    frame.nose_axis and frame.el90_axis (their cross product follows, det +1)."""
    mn, me = np.array(AXES[nose], float), np.array(AXES[el90], float)
    if abs(mn @ me) > 0:
        raise SystemExit(f"--nose {nose} and --el90 {el90} must be perpendicular")
    tn, te = (np.array(AXES[P.get(k)], float) for k in ("frame.nose_axis", "frame.el90_axis"))
    return np.stack([tn, te, np.cross(tn, te)], 1) @ np.stack([mn, me, np.cross(mn, me)], 1).T


def loops_of(B: np.ndarray) -> list:
    """Closed boundary loops, each as the list of its vertices in the direction of the open edges."""
    nxt = defaultdict(list)
    for a, b in B.tolist():
        nxt[a].append(b)
    used, loops = set(), []
    for a0, b0 in B.tolist():
        if (a0, b0) in used:
            continue
        path, a, b = [a0], a0, b0
        used.add((a, b))
        while b != a0:
            path.append(b)
            cand = [c for c in nxt[b] if (b, c) not in used]
            if not cand:
                raise SystemExit(f"boundary walk not closed at vertex {b}: open edge chain, cannot be capped")
            a, b = b, cand[0]
            used.add((a, b))
        loops.append(path)
    return loops


def cap(V: np.ndarray, loop: list, centre_index: int) -> tuple:
    """Flat cap of one loop, triangles traversing its edges backwards. A loop that is star-shaped about its centroid
    is fanned from a new vertex there (no flat triangle even where loop vertices are aligned, which ear clipping
    would produce and S0 would remove, leaving a crack); any other loop is ear-clipped.
    Returns (triangles, new vertex or None, area, planarity, number of near-flat triangles)."""
    idx = np.asarray(loop[::-1])
    P = V[idx]
    c = P.mean(0)
    va = 0.5 * np.cross(P - c, np.roll(P, -1, 0) - c).sum(0)
    area = float(np.linalg.norm(va))
    n = va / (area or 1.0)
    u = P[0] - c
    u -= (u @ n) * n
    u /= np.linalg.norm(u) or 1.0
    w = np.cross(n, u)
    q = P - c
    p2 = np.stack([q @ u, q @ w], 1)
    p2n = np.roll(p2, -1, 0)
    cr = p2[:, 0] * p2n[:, 1] - p2[:, 1] * p2n[:, 0]                  # twice the area of each fan triangle
    tiny = 1e-6 * area
    if (cr > tiny).all() or (cr < -tiny).all():
        tri = np.stack([idx, np.roll(idx, -1), np.full(len(idx), centre_index)], 1)
        new = c
        a2 = np.abs(cr) / 2
    else:
        tri = np.asarray([(idx[a], idx[b], idx[d]) for a, b, d in M._ear_clip(p2)], np.int64)
        new = None
        Q = V[tri]
        a2 = 0.5 * np.linalg.norm(np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]), axis=1)
    return tri.astype(np.int64), new, area, float(np.abs(q @ n).max()), int((a2 < tiny).sum())


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source")
    ap.add_argument("name")
    ap.add_argument("--nose", required=True, choices=AXES, help="model axis of the nose (becomes frame.nose_axis)")
    ap.add_argument("--el90", required=True, choices=AXES, help="model axis of el = +90 deg (becomes frame.el90_axis)")
    ap.add_argument("--keep-open", action="store_true", help="turn only, do not close the openings")
    a = ap.parse_args(argv)
    P = load()
    dst = os.path.join(P.path_of("models.dir"), f"{a.name}.obj")
    if os.path.abspath(dst) == os.path.abspath(a.source):
        raise SystemExit("the source would be overwritten: give another name")
    unit, tol = float(P.get("models.unit_m")), float(P.get("mesh.weld_tol_m"))
    raw = M.read_obj(a.source, unit)
    T, tobj, _ = M.triangulate(raw, tol)
    V, lab = M.weld(raw.verts, tol)
    T = lab[T]
    T, tobj, _, _ = M.clean(V, T, tobj, float(P.get("mesh.degenerate_area_m2")), False)
    R = rotation(P, a.nose, a.el90)
    V = V @ R.T
    topo = M.topology(T, len(V))
    n_open = len(topo.boundary_edges)
    caps, info = [], []
    if not a.keep_open and n_open:
        vobj = np.zeros(len(V), np.int64)
        vobj[T.ravel()] = np.repeat(tobj, 3)
        extra = []
        for loop in loops_of(topo.boundary_edges):
            t, new, area, dev, flat = cap(V, loop, len(V) + len(extra))
            if new is not None:
                extra.append(new)
            caps.append((t, np.full(len(t), vobj[loop[0]])))
            info.append((len(loop), area, dev, new is not None, flat))
        if extra:
            V = np.vstack([V, np.asarray(extra)])
        T = np.concatenate([T] + [t for t, _ in caps])
        tobj = np.concatenate([tobj] + [o for _, o in caps])
    left = len(M.topology(T, len(V)).boundary_edges)
    hdr = [f"{a.name}: prepared for SER_CALCULATOR on {time.strftime('%Y-%m-%d %H:%M')} from {os.path.basename(a.source)}",
           f"rotation to the ship frame: model {a.nose} -> {P.get('frame.nose_axis')} (nose), model {a.el90} -> "
           f"{P.get('frame.el90_axis')} (el +90), model {next(k for k, d in AXES.items() if tuple(R.T @ np.array(AXES[P.get('frame.az90_axis')])) == d)} -> "
           f"{P.get('frame.az90_axis')} (az +90)",
           f"openings closed: {len(info)} flat caps ({sum(len(t) for t, _ in caps)} triangles), "
           f"open edges {n_open} -> {left}"]
    M.write_obj(dst, V, T, tobj, raw.obj_names, hdr, unit)
    for h in hdr:
        print(h)
    if info:
        ar = np.array(info)
        print(f"caps: area {ar[:, 1].sum():.1f} m² in all, largest {ar[:, 1].max():.1f} m²; "
              f"largest distance of a loop to its plane {ar[:, 2].max():.3f} m; "
              f"{int(ar[:, 3].sum())} fanned from their centre, {len(ar) - int(ar[:, 3].sum())} ear-clipped; "
              f"near-flat cap triangles {int(ar[:, 4].sum())}")
    print("written", dst)


if __name__ == "__main__":
    main(sys.argv[1:])
