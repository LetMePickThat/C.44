#!/usr/bin/env python3
"""Point 4 of the FR review, way B (method of moments of the whole model). SECOND STEP, no MoM: one closed surface
for the MoM. The S0 mesh is an assembly of open, interpenetrating parts (diagnostics/mom_mesh_check.py, 5 Dec 2026:
67 open parts, 70 intersecting pairs, 4 self-intersecting parts), unusable as an EFIE surface (buried and crossing
surfaces carry fictitious currents). The whole assembly is wrapped by the alpha wrap of pymeshlab (CGAL): one
watertight, 2-manifold surface; values validated by the user 5 Dec 2026: alpha 3 mm (smallest detail kept), offset
0.3 mm (inflation). Then isotropic remeshing (pymeshlab) at lambda / 10 (reference) and lambda / 8 (convergence check)
at FREQ, sharp edges above FEATURE_DEG kept.

Checks reported: watertightness, genus, connected components, boundary / non-manifold edges, self-intersections;
Hausdorff distance wrap -> S0 and S0 -> wrap (the wrap must stay within ~offset of the visible surface; large S0 -> wrap
values are buried surfaces, expected); per remesh: triangles, RWG unknowns (= edges of a closed surface), edge length
statistics against h, minimum angle, matrix size (dense complex).

Writes the meshes to out/<model>/mom/<model>_wrap*.npz (V, T; not in git) and
Documentation/Working_notes/<model>_mom_wrap.md, progress in <model>_mom_wrap_progress.txt (with a heartbeat every
30 s inside the long filters).

  python diagnostics/mom_wrap.py MODEL [FREQ_HZ] [ALPHA_MM] [OFFSET_MM]
"""
from __future__ import annotations

import importlib.util
import os
import sys
import threading
import time

import numpy as np

_pm = importlib.util.find_spec("pymeshlab")
if _pm is not None and hasattr(os, "add_dll_directory"):
    os.add_dll_directory(os.path.dirname(_pm.origin))       # plugins (alpha wrap) find their DLLs (5 Dec 2026)
import pymeshlab                                              # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser.progress import Progress                             # noqa: E402

C0 = 299792458.0
NOTES = os.path.join(ROOT, "Documentation", "Working_notes")
FEATURE_DEG = 30.0              # dihedral angle above which the remeshing keeps an edge sharp
REMESH_ITER = 10
HAUSDORFF_SAMPLES = 2_000_000


class Heartbeat:
    """Notes 'still running' in the progress file every `every` s while a long filter runs."""
    def __init__(self, pr, what, every=30.0):
        self.pr, self.what, self.every, self.stop = pr, what, every, threading.Event()
        self.t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        t0 = time.perf_counter()
        while not self.stop.wait(self.every):
            self.pr.note(f"{self.what}: still running ({time.perf_counter() - t0:.0f} s)")

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.stop.set()
        self.t.join()


def mesh_stats(V, T):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    L = np.linalg.norm(V[ue[:, 0]] - V[ue[:, 1]], axis=1)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    ang = []
    for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
        u, v = q - p, r - p
        cs = np.einsum("ij,ij->i", u, v) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-30)
        ang.append(np.degrees(np.arccos(np.clip(cs, -1, 1))))
    amin = np.min(np.stack(ang), axis=0)
    return dict(nt=len(T), nv=len(V), ne=len(ue), nb=int((cnt == 1).sum()), nnm=int((cnt > 2).sum()), L=L, amin=amin)


def topo(ms):
    t = ms.get_topological_measures()
    return {k: t.get(k) for k in ("is_mesh_two_manifold", "boundary_edges", "connected_components_number",
                                  "genus", "non_two_manifold_edges", "non_two_manifold_vertices")}


def self_int(ms):
    ms.compute_selection_by_self_intersections_per_face()
    n = int(ms.current_mesh().face_selection_array().sum())
    ms.set_selection_none()
    return n


def hausdorff(ms, a, b, maxd):
    r = ms.get_hausdorff_distance(sampledmesh=a, targetmesh=b, samplevert=True, sampleface=True,
                                  samplenum=HAUSDORFF_SAMPLES, maxdist=pymeshlab.PureValue(maxd))
    return r


def main(name, freq, alpha, offset):
    lam = C0 / freq
    hs = {"l10": lam / 10, "l8": lam / 8}
    t0 = time.perf_counter()
    outdir = os.path.join("out", name, "mom")
    os.makedirs(outdir, exist_ok=True)
    pr = Progress(9, os.path.join(NOTES, f"{name}_mom_wrap_progress.txt"))
    pr.step(f"{name}: load S0 mesh")
    z = np.load(os.path.join("out", name, "S0", f"{name}_mesh.npz"))
    V, T = z["V"].astype(float), z["T"].astype(np.int32)
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V, face_matrix=T), "S0")               # id 0
    pr.note(f"{len(V)} vertices, {len(T)} triangles, bbox diagonal {np.linalg.norm(np.ptp(V, axis=0)):.3f} m")

    pr.step(f"{name}: alpha wrap (alpha {alpha * 1000:g} mm, offset {offset * 1000:g} mm)")
    tw = time.perf_counter()
    with Heartbeat(pr, "alpha wrap"):
        ms.generate_alpha_wrap(alpha=pymeshlab.PureValue(alpha), offset=pymeshlab.PureValue(offset))     # id 1
    tw = time.perf_counter() - tw
    W = ms.current_mesh()
    Vw, Tw = W.vertex_matrix().copy(), W.face_matrix().copy()
    np.savez(os.path.join(outdir, f"{name}_wrap.npz"), V=Vw, T=Tw, alpha=alpha, offset=offset)
    pr.note(f"wrap: {len(Vw)} vertices, {len(Tw)} triangles, {tw:.0f} s")

    pr.step(f"{name}: wrap topology and self-intersections")
    tp_w = topo(ms)
    si_w = self_int(ms)
    pr.note(f"wrap: {tp_w}, {si_w} self-intersecting")

    pr.step(f"{name}: Hausdorff wrap <-> S0")
    with Heartbeat(pr, "Hausdorff"):
        h_ws = hausdorff(ms, 1, 0, 0.05)
        h_sw = hausdorff(ms, 0, 1, 0.05)
    pr.note(f"wrap -> S0 mean {h_ws['mean'] * 1000:.2f} mm, max {h_ws['max'] * 1000:.2f} mm; "
            f"S0 -> wrap mean {h_sw['mean'] * 1000:.2f} mm, max {h_sw['max'] * 1000:.2f} mm")

    rem = {}
    for key, h in hs.items():
        pr.step(f"{name}: isotropic remesh at {key.replace('l', 'lambda / ')} (h {h * 1000:.1f} mm)")
        ms.set_current_mesh(1)
        ms.generate_copy_of_current_mesh()
        with Heartbeat(pr, f"remesh {key}"):
            ms.meshing_isotropic_explicit_remeshing(iterations=REMESH_ITER, targetlen=pymeshlab.PureValue(h),
                                                    featuredeg=FEATURE_DEG)
        idx = ms.current_mesh_id()
        M = ms.current_mesh()
        Vr, Tr = M.vertex_matrix().copy(), M.face_matrix().copy()
        np.savez(os.path.join(outdir, f"{name}_wrap_{key}.npz"), V=Vr, T=Tr, h=h, freq=freq)
        pr.step(f"{name}: checks of the {key} remesh")
        st = mesh_stats(Vr, Tr)
        tp = topo(ms)
        si = self_int(ms)
        hd = hausdorff(ms, idx, 1, 0.05)
        rem[key] = dict(h=h, st=st, tp=tp, si=si, hd=hd)
        pr.note(f"{key}: {st['nt']} triangles, {st['ne']} unknowns ({st['ne'] ** 2 * 16 / 1e9:.1f} GB), "
                f"edges {np.median(st['L']) * 1000:.1f} mm median, min angle {st['amin'].min():.1f} deg, "
                f"{si} self-intersecting, to wrap max {hd['max'] * 1000:.2f} mm")

    fmt = lambda d: ", ".join(f"{k} {v}" for k, v in d.items())
    L = [f"# {name}: closed surface for the method of moments (way B, point 4)", "",
         f"S0 mesh {len(V)} vertices, {len(T)} triangles (67 open, interpenetrating parts: `{name}_mom_mesh.md`). "
         f"Alpha wrap (pymeshlab / CGAL) of the whole assembly, alpha {alpha * 1000:g} mm, offset {offset * 1000:g} mm "
         f"(user 5 Dec 2026); isotropic remeshing, {REMESH_ITER} iterations, sharp edges above {FEATURE_DEG:g} deg kept. "
         f"Frequency {freq / 1e9:g} GHz, lambda {lam * 1000:.1f} mm. Meshes in `out/{name}/mom/` (not in git).", "",
         "## Wrap", "",
         f"- {len(Vw)} vertices, {len(Tw)} triangles, {tw:.0f} s.",
         f"- Topology: {fmt(tp_w)}; self-intersecting triangles {si_w}.",
         f"- Hausdorff wrap -> S0 (how far the wrap is from the original surface): mean {h_ws['mean'] * 1000:.2f} mm, "
         f"RMS {h_ws['RMS'] * 1000:.2f} mm, max {h_ws['max'] * 1000:.2f} mm.",
         f"- Hausdorff S0 -> wrap (buried / inner surfaces give large values, expected): mean "
         f"{h_sw['mean'] * 1000:.2f} mm, RMS {h_sw['RMS'] * 1000:.2f} mm, max {h_sw['max'] * 1000:.2f} mm.", "",
         "## Remeshes", "",
         "| Mesh | h (mm) | Triangles | Unknowns (RWG) | Dense matrix (GB) | Edge length median / 5 % / 95 % / max (mm) | "
         "Min angle (deg) / share < 20 deg | Boundary / non-manifold edges | Self-intersecting | Components / genus | "
         "To wrap mean / max (mm) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, r in rem.items():
        st, Ls = r["st"], r["st"]["L"] * 1000
        L.append(f"| lambda / {key[1:]} | {r['h'] * 1000:.1f} | {st['nt']} | {st['ne']} | {st['ne'] ** 2 * 16 / 1e9:.1f} | "
                 f"{np.median(Ls):.1f} / {np.percentile(Ls, 5):.1f} / {np.percentile(Ls, 95):.1f} / {Ls.max():.1f} | "
                 f"{st['amin'].min():.1f} / {100 * (st['amin'] < 20).mean():.1f} % | {st['nb']} / {st['nnm']} | {r['si']} | "
                 f"{r['tp']['connected_components_number']} / {r['tp']['genus']} | "
                 f"{r['hd']['mean'] * 1000:.2f} / {r['hd']['max'] * 1000:.2f} |")
    L += ["", f"Total {time.perf_counter() - t0:.0f} s."]
    fn = os.path.join(NOTES, f"{name}_mom_wrap.md")
    open(fn, "w", encoding="utf-8").write("\n".join(L) + "\n")
    pr.step(f"{name}: report written")
    pr.done()
    print(fn)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], float(a[1]) if len(a) > 1 else 2e9, (float(a[2]) if len(a) > 2 else 3.0) / 1000,
         (float(a[3]) if len(a) > 3 else 0.3) / 1000)
