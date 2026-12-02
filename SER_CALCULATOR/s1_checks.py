#!/usr/bin/env python3
"""S1 checks -- the PO engine (ser.po) against closed forms, seen from the nose (az 0, el 0 = frame.nose_axis),
at every frequency of both bands (checks.cases, gap at most checks.tol_db). Run only with the user's OK.

  (shapes written in the convention of 30 Nov 2026 -- nose +Y, el 90 +X, az 90 +Z -- and turned onto the current OBJ frame by ser.frame.from_legacy: the aspects, hence the closed forms, are unchanged)
  square PEC plate, side 0.3 m, normal +Y          sigma = 4 pi A^2 / lambda^2
  PEC sphere, radius 0.5 m (icosphere)             sigma = pi a^2           (PO ripple ~ 1/(ka) not modelled)
  PEC cylinder, radius 0.2 m, length 1 m, axis +X  sigma = 2 pi a L^2 / lambda (broadside)

With physics.engine = gpu, a second part compares the GPU engine with the CPU reference (ser.po) on 200 directions of
every model and both bands (median and max gap in dB, relative gap of the complex amplitude).

Output: <tool.out_dir>/_common/S1/checks.md; exit code 1 if a case is outside the tolerance.

  python s1_checks.py
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, frame as F, po      # noqa: E402
from ser.params import load                       # noqa: E402
from ser.progress import Progress                 # noqa: E402

C0 = po.C0


def plate(a=0.3):
    h = a / 2
    V = np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]], float)
    return V, np.array([[0, 2, 1], [0, 3, 2]]), (lambda lam: 4 * np.pi * (a * a) ** 2 / lam ** 2), f"plate {a} m"


def sphere(a=0.5, level=6):
    t = (1 + 5 ** 0.5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    T = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        cache, T2 = {}, []

        def mid(i, j):
            k = (min(i, j), max(i, j))
            if k not in cache:
                m = V[i] + V[j]
                V.append(m / np.linalg.norm(m))
                cache[k] = len(V) - 1
            return cache[k]
        for i, j, k in T:
            a_, b_, c_ = mid(i, j), mid(j, k), mid(k, i)
            T2 += [(i, a_, c_), (j, b_, a_), (k, c_, b_), (a_, b_, c_)]
        T = T2
    return np.array(V) * a, np.array(T), (lambda lam: np.pi * a * a + 0 * lam), f"sphere a = {a} m ({len(T)} triangles)"


def cylinder(a=0.2, L=1.0, n=256):
    th = 2 * np.pi * np.arange(n) / n
    ring = np.stack([np.zeros(n), a * np.cos(th), a * np.sin(th)], 1)
    V = np.concatenate([ring + [-L / 2, 0, 0], ring + [L / 2, 0, 0], [[-L / 2, 0, 0], [L / 2, 0, 0]]])
    T = []
    for i in range(n):
        j = (i + 1) % n
        T += [(i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j)]
    return V, np.array(T), (lambda lam: 2 * np.pi * a * L ** 2 / lam), f"cylinder a = {a} m, L = {L} m, {n} sides"


CASES = {"plate": plate, "sphere": sphere, "cylinder": cylinder}


def engines(P, pr) -> list:
    """GPU against the CPU reference on 200 directions per model and band (same grid, same parameters)."""
    import s1_po
    from ser.po_gpu import GpuEngine
    r = ["", "## GPU engine against the CPU reference", "",
         "200 directions spread over the distinct ones of each model; sigma = 4 pi |S|^2 at every frequency.", "",
         "| Model | Band | Median gap (dB) | Max gap (dB) | Max relative gap of S | CPU time (s) | GPU time (s) |",
         "|---|---|---|---|---|---|---|"]
    for name in P.get("models.names"):
        m = s1_po.prepare(P, name)
        sel = m["first"][np.linspace(0, len(m["first"]) - 1, 200).round().astype(int)]
        U = m["U"][sel]
        po.init_worker(m["V"], m["T"])
        g = GpuEngine(m["V"], m["T"])
        for band in P.bands():
            pr.note(f"engines: {name} {band}")
            f, d = po.band_freqs(P, band), po.ray_spacing(P, band)
            Sc, _, _, tc = po.tube_po((U, 2 * np.pi * f / C0, d, m["corners"]))
            t0 = time.perf_counter()
            Sg, *_ = g.run(U, f, d, m["corners"])
            tg = time.perf_counter() - t0
            dc = 10 * np.log10(np.maximum(np.abs(Sc) ** 2, 1e-30))
            dg = 10 * np.log10(np.maximum(np.abs(Sg) ** 2, 1e-30))
            gap = np.abs(dg - dc)
            rel = np.abs(Sg - Sc).max() / np.abs(Sc).max()
            r.append(f"| {name} | {band} | {np.median(gap):.4f} | {gap.max():.3f} | {rel:.2e} | {tc:.1f} | {tg:.1f} |")
    return r


def main():
    P = load()
    names = list(P.get("checks.cases"))
    tol = float(P.get("checks.tol_db"))
    out_dir = os.path.join(P.path_of("tool.out_dir"), "_common", "S1")     # ser/outpaths.py: COMMON
    os.makedirs(out_dir, exist_ok=True)
    pr = Progress(len(names) * len(P.bands()), os.path.join(out_dir, "progress_checks.txt"))
    u = F.obj_vectors(F.basis(P), 0.0, 0.0)[0]
    r = [f"# S1 checks -- PO engine against closed forms", "", f"SER_CALCULATOR {__version__}; "
         f"{time.strftime('%Y-%m-%d %H:%M')}; seen from the nose (az 0, el 0 = {P.get('frame.nose_axis')} OBJ); tolerance {tol} dB.", "",
         "| Case | Band | f (GHz) | Closed form (dBsm) | PO (dBsm) | Gap (dB) | Within |", "|---|---|---|---|---|---|---|"]
    worst = 0.0
    for name in names:
        V, T, ref, label = CASES[name]()
        V = F.from_legacy(F.basis(P), V)
        eng = None
        if P.get("physics.engine") == "gpu":
            from ser.po_gpu import GpuEngine
            eng = GpuEngine(V, T)
        else:
            po.init_worker(V, T)
        lo, hi = V.min(0), V.max(0)
        corners = np.array([[x, y, w] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for w in (lo[2], hi[2])])
        for band in P.bands():
            pr.step(f"{label}, {band}")
            f = po.band_freqs(P, band)
            if eng is not None:
                S, *_ = eng.run(u[None, :], f, po.ray_spacing(P, band), corners)
            else:
                S, *_ = po.tube_po((u[None, :], 2 * np.pi * f / C0, po.ray_spacing(P, band), corners))
            for fi, s in zip(f, S[0]):
                e = 10 * np.log10(ref(C0 / fi))
                g = 10 * np.log10(4 * np.pi * abs(s) ** 2) - e
                worst = max(worst, abs(g))
                r.append(f"| {label} | {band} | {fi / 1e9:.3f} | {e:.2f} | {e + g:.2f} | {g:+.2f} | "
                         f"{'yes' if abs(g) <= tol else '**no**'} |")
    r += ["", f"Largest gap: {worst:.2f} dB ({'within' if worst <= tol else 'OUTSIDE'} the {tol} dB tolerance), "
          f"engine {P.get('physics.engine')}."]
    if P.get("physics.engine") == "gpu":
        r += engines(P, pr)
    with open(os.path.join(out_dir, "checks.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    pr.done()
    return 0 if worst <= tol else 1


if __name__ == "__main__":
    sys.exit(main())
