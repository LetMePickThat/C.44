#!/usr/bin/env python3
"""Point 4 of the FR review, way B of the README (method of moments of the whole model, values validated by the user
5 Dec 2026: 2 GHz, lambda / 10 reference + lambda / 8 convergence check, PEC). FIRST STEP, no MoM: state of the S0
mesh of the model as a MoM surface, to plan the remesh of its parts.

Per connected part (S0 components, by decreasing area): triangles, area, size (bounding-box diagonal), ka at FREQ
(a = half the diagonal), closed or open (boundary edges), share of two-sided (sheet) triangles, self-intersecting
triangles (pymeshlab), estimated RWG unknowns at lambda / 8 and / 10 (area / (sqrt(3) / 4 h^2) triangles, 1.5 unknowns
per triangle: a lower bound, gmsh refines small features).
Between parts: pairs whose boxes overlap (enlarged by lambda / 10): intersecting triangles (pymeshlab on the union of
the pair, minus each part's own) and the smallest gap between the parts (surface samples, KD-tree; parts closer than
the mesh size touch for the MoM: shared or fused surfaces needed).

  python diagnostics/mom_mesh_check.py MODEL [FREQ_HZ]
  (writes Documentation/Working_notes/<model>_mom_mesh.md and <model>_mom_mesh_progress.txt)
"""
from __future__ import annotations

import importlib.util
import math
import os
import sys
import time

import numpy as np

# pymeshlab: its plugins (booleans, alpha wrap, ...) find their DLLs only with the package folder on the DLL path
# (Windows Store Python, 5 Dec 2026)
_pm = importlib.util.find_spec("pymeshlab")
if _pm is not None and hasattr(os, "add_dll_directory"):
    os.add_dll_directory(os.path.dirname(_pm.origin))
import pymeshlab                                                  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser.progress import Progress                                 # noqa: E402

C0 = 299792458.0
NOTES = os.path.join(ROOT, "Documentation", "Working_notes")
SAMPLE_PER_LAMBDA = 40          # surface samples per wavelength for the gaps (lambda / 40 = 3.7 mm at 2 GHz)


def self_intersections(V, T):
    """Number of triangles pymeshlab flags as intersecting another triangle of the same mesh."""
    if len(T) < 2:
        return 0, np.zeros(len(T), bool)
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=np.ascontiguousarray(V, float),
                               face_matrix=np.ascontiguousarray(T, np.int32)))
    ms.compute_selection_by_self_intersections_per_face()
    sel = ms.current_mesh().face_selection_array().astype(bool)
    return int(sel.sum()), sel


def samples(V, T, step):
    """Vertices plus points on each triangle at about `step` spacing (barycentric grid)."""
    pts = [V[np.unique(T)]]
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    lmax = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                            np.linalg.norm(a - c, axis=1)]), axis=0)
    nsub = np.clip(np.ceil(lmax / step).astype(int), 1, 30)
    for n in np.unique(nsub):
        idx = nsub == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        m = (i + j) <= n
        u, v = i[m] / n, j[m] / n
        w = 1 - u - v
        P = (w[None, :, None] * a[idx][:, None] + u[None, :, None] * b[idx][:, None] + v[None, :, None] * c[idx][:, None])
        pts.append(P.reshape(-1, 3))
    return np.concatenate(pts)


def main(name, freq):
    from scipy.spatial import cKDTree
    lam = C0 / freq
    h8, h10 = lam / 8, lam / 10
    t0 = time.perf_counter()
    pr = Progress(10 ** 6, os.path.join(NOTES, f"{name}_mom_mesh_progress.txt"))
    pr.start_prep()
    pr.step(f"{name}: load S0 mesh")
    z = np.load(os.path.join("out", name, "S0", f"{name}_mesh.npz"))
    V, T, comp = z["V"].astype(float), z["T"], z["comp"]
    two = z["two_sided"].astype(bool)
    closed_flag = z["comp_closed"].astype(bool)
    nc = int(comp.max()) + 1
    area_t = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    order = np.argsort(-np.bincount(comp, weights=area_t, minlength=nc))
    pr.set_total(nc + 2)                                        # parts, pair search; pairs added when known

    parts = []
    for r, c in enumerate(order):
        pr.step(f"{name}: part {r} (component {c})")
        s = comp == c
        vi = np.unique(T[s])
        Vp, Tp = V[vi], np.searchsorted(vi, T[s])
        lo, hi = Vp.min(0), Vp.max(0)
        diag = float(np.linalg.norm(hi - lo))
        A = float(area_t[s].sum())
        # boundary edges of the part (edges used by one triangle)
        e = np.sort(np.concatenate([Tp[:, [0, 1]], Tp[:, [1, 2]], Tp[:, [2, 0]]]), axis=1)
        _, cnt = np.unique(e, axis=0, return_counts=True)
        nb, nnm = int((cnt == 1).sum()), int((cnt > 2).sum())
        nsi, sel_own = self_intersections(Vp, Tp)
        n8 = 1.5 * A / (math.sqrt(3) / 4 * h8 ** 2)
        n10 = 1.5 * A / (math.sqrt(3) / 4 * h10 ** 2)
        parts.append(dict(rank=r, comp=int(c), V=Vp, T=Tp, lo=lo, hi=hi, diag=diag, A=A, nt=int(s.sum()),
                          ka=2 * math.pi / lam * diag / 2, closed=bool(closed_flag[c]), nb=nb, nnm=nnm,
                          two=float(two[s].mean()), nsi=nsi, sel=sel_own, n8=n8, n10=n10))
        pr.note(f"{s.sum()} triangles, {A:.4f} m2, ka {parts[-1]['ka']:.1f}, "
                f"{'closed' if closed_flag[c] else f'open ({nb} boundary edges)'}, {nsi} self-intersecting")

    pr.step(f"{name}: pairs with overlapping boxes")
    pad = h10
    pairs = [(i, j) for i in range(nc) for j in range(i + 1, nc)
             if np.all(parts[i]["lo"] - pad <= parts[j]["hi"]) and np.all(parts[j]["lo"] - pad <= parts[i]["hi"])]
    pr.note(f"{len(pairs)} pairs of {nc * (nc - 1) // 2}")
    pr.set_total(len(pairs) + 1)
    trees = {}
    step = lam / SAMPLE_PER_LAMBDA
    res = []
    for k, (i, j) in enumerate(pairs):
        pi_, pj = parts[i], parts[j]
        pr.step(f"{name}: pair {k + 1}/{len(pairs)}: parts {i} / {j}")
        for q in (i, j):
            if q not in trees:
                pts = samples(parts[q]["V"], parts[q]["T"], step)
                trees[q] = (cKDTree(pts), pts)
        d, _ = trees[i][0].query(trees[j][1], k=1)
        gap = float(d.min())
        Vu = np.vstack([pi_["V"], pj["V"]])
        Tu = np.vstack([pi_["T"], pj["T"] + len(pi_["V"])])
        n_u, sel = self_intersections(Vu, Tu)
        own = np.concatenate([pi_["sel"], pj["sel"]])
        cross = int((sel & ~own).sum())
        res.append(dict(i=i, j=j, gap=gap, cross=cross))
        pr.note(f"gap {gap * 1000:.2f} mm, {cross} triangles crossing the other part")

    # report
    N8, N10 = sum(p["n8"] for p in parts), sum(p["n10"] for p in parts)
    mem = lambda n: n * n * 16 / 1e9
    touch = [r for r in res if r["cross"] > 0 or r["gap"] < h10]
    L = [f"# {name}: S0 mesh as a method-of-moments surface (way B, point 4)", "",
         f"Frequency {freq / 1e9:g} GHz, lambda {lam * 1000:.1f} mm, h = lambda / 8 {h8 * 1000:.1f} mm, lambda / 10 "
         f"{h10 * 1000:.1f} mm. S0 mesh {len(V)} vertices, {len(T)} triangles, {nc} parts; non-manifold edges in "
         f"S0: {len(z['nonmanifold_edges'])}, boundary edges {len(z['boundary_edges'])}. Gaps from surface samples "
         f"at lambda / {SAMPLE_PER_LAMBDA} ({step * 1000:.1f} mm; a gap is exact to about that).", "",
         "## Summary", "",
         f"- Parts closed / open: {sum(p['closed'] for p in parts)} / {sum(not p['closed'] for p in parts)}; "
         f"with self-intersections: {sum(p['nsi'] > 0 for p in parts)} "
         f"({sum(p['nsi'] for p in parts)} triangles); ka < 10: {sum(p['ka'] < 10 for p in parts)}.",
         f"- Estimated unknowns (lower bound): lambda / 8 {N8:,.0f} ({mem(N8):.1f} GB dense complex), "
         f"lambda / 10 {N10:,.0f} ({mem(N10):.1f} GB).",
         f"- Pairs with overlapping boxes: {len(pairs)}; intersecting: {sum(r['cross'] > 0 for r in res)}; closer "
         f"than lambda / 10 without intersecting: {sum(r['cross'] == 0 and r['gap'] < h10 for r in res)}; "
         f"in contact (gap < 1 mm): {sum(r['gap'] < 1e-3 for r in res)}.", "",
         "## Parts", "",
         "| Rank | Comp | Triangles | Area (m2) | Size (m) | ka | Closed | Boundary edges | Non-manifold | Sheet share | "
         "Self-intersecting | Unknowns l/8 | Unknowns l/10 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in parts:
        L.append(f"| {p['rank']} | {p['comp']} | {p['nt']} | {p['A']:.4f} | {p['diag']:.3f} | {p['ka']:.1f} | "
                 f"{'yes' if p['closed'] else 'no'} | {p['nb']} | {p['nnm']} | {100 * p['two']:.0f} % | {p['nsi']} | "
                 f"{p['n8']:,.0f} | {p['n10']:,.0f} |")
    L += ["", "## Pairs touching for the MoM (intersecting, or gap < lambda / 10)", "",
          "| Part | Part | Gap (mm) | Triangles crossing |", "|---|---|---|---|"]
    for r in sorted(touch, key=lambda r: r["gap"]):
        L.append(f"| {r['i']} | {r['j']} | {r['gap'] * 1000:.2f} | {r['cross']} |")
    L += ["", f"Total {time.perf_counter() - t0:.0f} s."]
    fn = os.path.join(NOTES, f"{name}_mom_mesh.md")
    open(fn, "w", encoding="utf-8").write("\n".join(L) + "\n")
    pr.step(f"{name}: report written")
    pr.done()
    print(fn)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], float(a[1]) if len(a) > 1 else 2e9)
