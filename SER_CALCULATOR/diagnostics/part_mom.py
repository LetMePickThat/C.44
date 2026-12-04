"""Points 4 and 9 of the FR review (user 3 Dec 2026): one part of a model, the method against the method of moments
(HH / VV; HV added for point 8a, 4 Dec 2026).

The part: connected piece number RANK (by decreasing area) of the corrected mesh out/<model>/S0/<model>_mesh.npz, all
perfect conductor. Model: the S2 + S3 engines of the stages (PO + bounces, edges, double diffraction) on the part as
the stages see it. Reference: EFIE (bempp-cl, RWG) on the part remeshed by gmsh at lambda / N_LAMBDA (the corrected
mesh is too uneven for the MoM), long edges split after. Cut in a plane containing the axis of the part (its principal
axis of least inertia spread: the axis of a nozzle), from the axis (0 deg) to the opposite axis (180 deg), centre
frequency of each band. Writes OUTDIR/<model>_part<RANK>_mom.md; MoM results cached in OUTDIR. Nothing in out/.

  python diagnostics/part_mom.py MODEL RANK OUTDIR BANDS [N_LAMBDA] [STEP_DEG]
"""
import math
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


def part(name, rank):
    import scipy.sparse as sp
    import scipy.sparse.csgraph as cg
    z = np.load(os.path.join("out", name, "S0", f"{name}_mesh.npz"))
    V, T = z["V"].astype(float), z["T"]
    r = np.repeat(np.arange(len(T)), 3)
    M = sp.csr_matrix((np.ones(len(r)), (r, T.ravel())), shape=(len(T), len(V)))
    _, lab = cg.connected_components(M @ M.T, directed=False)
    area = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    order = np.argsort(-np.bincount(lab, weights=area))
    s = lab == order[rank]
    vi = np.unique(T[s])
    return V[vi], np.searchsorted(vi, T[s])


def remesh(V, T, h, stl):
    import gmsh
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    with open(stl, "w") as f:
        f.write("solid p\n")
        for t in T:
            a, b, c = V[t]
            n = np.cross(b - a, c - a)
            n = n / max(np.linalg.norm(n), 1e-30)
            f.write(f"facet normal {n[0]} {n[1]} {n[2]}\n outer loop\n" +
                    "".join(f"  vertex {p[0]} {p[1]} {p[2]}\n" for p in (a, b, c)) + " endloop\nendfacet\n")
        f.write("endsolid p\n")
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.merge(stl)
    gmsh.model.mesh.classifySurfaces(math.radians(40), True, True, math.pi)
    gmsh.model.mesh.createGeometry()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h / 4)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
    gmsh.model.mesh.generate(2)
    nt, nc, _ = gmsh.model.mesh.getNodes()
    X = nc.reshape(-1, 3)
    idx = {int(t): i for i, t in enumerate(nt)}
    _, _, en = gmsh.model.mesh.getElements(2)
    F = np.array([idx[int(x)] for x in en[0]]).reshape(-1, 3)
    gmsh.finalize()
    pd = vtk.vtkPolyData()
    p = vtk.vtkPoints()
    p.SetData(numpy_to_vtk(np.ascontiguousarray(X), deep=True))
    pd.SetPoints(p)
    ca = vtk.vtkCellArray()
    ca.SetCells(len(F), numpy_to_vtkIdTypeArray(np.hstack([np.full((len(F), 1), 3), F]).astype(np.int64).ravel(), deep=True))
    pd.SetPolys(ca)
    sub = vtk.vtkAdaptiveSubdivisionFilter()            # the few long edges gmsh leaves along its seams
    sub.SetInputData(pd)
    sub.SetMaximumEdgeLength(1.25 * h)
    sub.Update()
    cl = vtk.vtkCleanPolyData()
    cl.SetInputData(sub.GetOutput())
    cl.Update()
    X = vtk_to_numpy(cl.GetOutput().GetPoints().GetData()).astype(float)
    F = vtk_to_numpy(cl.GetOutput().GetPolys().GetConnectivityArray()).reshape(-1, 3)
    a = 0.5 * np.linalg.norm(np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]), axis=1)
    return X, F[a > 1e-12]


def main(name, rank, outdir, bands_, nl, step):
    P = load()
    bands = P.bands()
    os.makedirs(outdir, exist_ok=True)
    V, T = part(name, rank)
    c = V.mean(0)
    w, vec = np.linalg.eigh(np.cov((V - c).T))
    # axis: the principal direction farthest from the other two (a body of revolution: the lone eigenvalue)
    gaps = [abs(w[0] - w[1]) + abs(w[0] - w[2]), abs(w[1] - w[0]) + abs(w[1] - w[2]), abs(w[2] - w[0]) + abs(w[2] - w[1])]
    ax = vec[:, int(np.argmax(gaps))]
    pp = np.cross(ax, [0, 0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0, 0])
    pp /= np.linalg.norm(pp)
    th = np.radians(np.arange(0.0, 180.0 + 1e-9, step))
    U = np.cos(th)[:, None] * ax + np.sin(th)[:, None] * pp            # toward the radar, in the plane (ax, pp)
    Vs = -np.sin(th)[:, None] * ax + np.cos(th)[:, None] * pp          # V: in the cut plane
    Hs = np.cross(Vs, U)                                               # H: normal to the cut plane
    area = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1).sum()
    ext = np.ptp((V - c) @ vec, axis=0)
    db = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
    L = [f"# {name}, part {rank} against the method of moments (perfect conductor; points 4 and 9, 3 Dec 2026)", "",
         f"Part: {len(T)} triangles of the corrected mesh, area {area:.4f} m2, extents {ext[0]:.3f} / {ext[1]:.3f} / "
         f"{ext[2]:.3f} m, axis {np.round(ax, 3).tolist()}. Cut in the plane (axis, {np.round(pp, 3).tolist()}): 0 deg = "
         f"looking along +axis, 180 deg = along -axis; H normal to the plane, V in it. Model = S2 + S3 engines (PO, "
         f"{P.get('physics.max_bounces')} interactions, edges, double diffraction) on the part as the stages see it; MoM = "
         f"EFIE on the part remeshed at lambda / {nl:g}. Gap = model - MoM (dB); points more than 30 dB below the MoM "
         f"maximum of the cut left out of the statistics.", ""]
    summ, hv = [], []
    for band in bands_:
        f = 0.5 * (bands[band][0] + bands[band][1]) * 1e9
        lam = C0 / f
        k = 2 * np.pi / lam
        t0 = time.perf_counter()
        Vm, Tm = remesh(V, T, lam / nl, os.path.join(outdir, f"{name}_part{rank}_{band}.stl"))
        cache = os.path.join(outdir, f"{name}_part{rank}_mom_{band}.npz")
        key = np.array([f, nl, step, len(Tm)], float)
        if os.path.exists(cache) and np.array_equal(np.load(cache)["key"], key):
            Sm, nd = np.load(cache)["S"], int(np.load(cache)["ndof"])
        else:
            print(f"{band}: MoM on {len(Tm)} triangles", flush=True)
            Sm, nd = SC.mom_cut(Vm, Tm, k, U, Hs, Vs)
            np.savez(cache, key=key, S=Sm, ndof=nd)
        tm = time.perf_counter() - t0
        Spo, Spe = SC.po_edges(P, V, T, U, Hs, Vs, f, band, bands)
        a_ = 0.5 * np.linalg.norm(np.cross(Vm[Tm[:, 1]] - Vm[Tm[:, 0]], Vm[Tm[:, 2]] - Vm[Tm[:, 0]]), axis=1).sum()
        rad = 0.5 * float(np.max(ext))
        L += [f"## {band}: {f / 1e9:.3f} GHz, ka (half the largest extent) {k * rad:.1f}; MoM {nd} unknowns on {len(Tm)} "
              f"triangles (area {a_:.4f} m2), {tm:.0f} s", "",
              "| Angle (deg) | MoM HH | PO+bounces HH | full model HH | MoM VV | PO+bounces VV | full model VV | "
              "MoM HV | PO+bounces HV | full model HV |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for q in range(len(th)):
            L.append(f"| {np.degrees(th[q]):g} | {db(Sm[q, 0, 0]):.1f} | {db(Spo[q, 0, 0]) - db(Sm[q, 0, 0]):+.1f} | "
                     f"{db(Spe[q, 0, 0]) - db(Sm[q, 0, 0]):+.1f} | {db(Sm[q, 1, 1]):.1f} | "
                     f"{db(Spo[q, 1, 1]) - db(Sm[q, 1, 1]):+.1f} | {db(Spe[q, 1, 1]) - db(Sm[q, 1, 1]):+.1f} | "
                     f"{db(Sm[q, 0, 1]):.1f} | {db(Spo[q, 0, 1]):.1f} | {db(Spe[q, 0, 1]):.1f} |")
        for pol, i in (("HH", 0), ("VV", 1)):
            dm = db(Sm[:, i, i])
            use = dm >= dm.max() - 30
            mean = lambda s: 10 * np.log10(np.mean(4 * np.pi * np.abs(s[:, i, i]) ** 2))
            summ.append((band, k * rad, pol, np.median(np.abs(db(Spo[:, i, i]) - dm)[use]),
                         np.median(np.abs(db(Spe[:, i, i]) - dm)[use]), np.max(np.abs(db(Spe[:, i, i]) - dm)[use]),
                         mean(Sm), mean(Spo), mean(Spe)))
        # cross polarisation (point 8a, user 4 Dec 2026): absolute levels (a gap in dB means nothing in deep nulls)
        pw = lambda s_, i, j: float(np.mean(4 * np.pi * np.abs(s_[:, i, j]) ** 2))
        lv = lambda x: 10 * math.log10(max(x, 1e-30))
        hv.append((band, k * rad, lv(pw(Sm, 0, 1)), lv(pw(Spo, 0, 1)), lv(pw(Spe, 0, 1)),
                   lv(pw(Sm, 0, 1)) - lv(0.5 * (pw(Sm, 0, 0) + pw(Sm, 1, 1))),
                   lv(pw(Spe, 0, 1)) - lv(0.5 * (pw(Spe, 0, 0) + pw(Spe, 1, 1))),
                   float(np.median(db(Sm[:, 0, 1]))), float(np.median(db(Spe[:, 0, 1])))))
        L.append("")
        with open(os.path.join(outdir, f"{name}_part{rank}_mom.md"), "w", encoding="utf-8") as fo:
            fo.write("\n".join(L) + "\n")
    L += ["## Summary", "", "| Band | ka | Pol | median |gap| PO+bounces | median |gap| full | max |gap| full | "
          "mean over the cut: MoM / PO+bounces / full (dBsm) |", "|---|---|---|---|---|---|---|"]
    for b, ka, pol, m1, m2, mx, a1, a2, a3 in summ:
        L.append(f"| {b} | {ka:.1f} | {pol} | {m1:.2f} | {m2:.2f} | {mx:.1f} | {a1:.1f} / {a2:.1f} / {a3:.1f} |")
    with open(os.path.join(outdir, f"{name}_part{rank}_mom.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L) + "\n")
    L += ["", "Cross polarisation HV (S[..., 0, 1], receive H, transmit V), dBsm: mean over the cut MoM / PO+bounces / "
          "full; HV mean below the co-pol mean (HH, VV) of the MoM / of the full model; median over the cut MoM / full", "",
          "| Band | ka | mean HV MoM / PO+bounces / full | HV - co-pol MoM / full (dB) | median HV MoM / full |",
          "|---|---|---|---|---|"]
    for b, ka, a1, a2, a3, r1, r3, m1, m3 in hv:
        L.append(f"| {b} | {ka:.1f} | {a1:.1f} / {a2:.1f} / {a3:.1f} | {r1:.1f} / {r3:.1f} | {m1:.1f} / {m3:.1f} |")
    with open(os.path.join(outdir, f"{name}_part{rank}_mom.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L) + "\n")
    print("\n".join(L[-(len(summ) + len(hv) + 10):]))


if __name__ == "__main__":
    a = sys.argv
    main(a[1], int(a[2]), a[3], a[4].split(","), float(a[5]) if len(a) > 5 else 10.0, float(a[6]) if len(a) > 6 else 2.0)
