"""PO_GPU -- the S1 ray-tube physical optics of ser.po on the GPU (NVIDIA Warp), physics.engine = gpu.

Same physics, same ray grid, same formulas as ser.po.tube_po (see its docstring): first hit only (exact shadowing),
two-sided surfaces, analytic footprint integral d^2 sinc(k d p1) sinc(k d p2) exp(2 j k (R - t)). Ray casting
(BVH of wp.Mesh) and the phase sums run in one kernel: one thread per (direction, row of the ray grid) walks its row,
accumulates every frequency in float64, and writes a partial sum; the rows are summed afterwards. Phases and sincs in
float32 (phase error ~1e-4 rad at Ku over the model sizes), accumulation in float64.
"""
from __future__ import annotations

import time
from typing import Tuple

import numpy as np

import warp as wp

wp.config.quiet = True
wp.init()

MAX_NF = 64


@wp.kernel
def _tube_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), E1: wp.array(dtype=wp.vec3), E2: wp.array(dtype=wp.vec3),
                 A0: wp.array(dtype=float), B0: wp.array(dtype=float), NA: wp.array(dtype=int),
                 NB: wp.array(dtype=int), k: wp.array(dtype=float), nf: int, d: float, R: float,
                 part: wp.array(dtype=wp.float64, ndim=4), nhit: wp.array(dtype=int, ndim=2)):
    i, row = wp.tid()
    if row >= NA[i]:
        return
    u = U[i]
    e1 = E1[i]
    e2 = E2[i]
    a = A0[i] + float(row) * d
    base = R * u + a * e1
    dirn = -u
    hits = int(0)
    for f in range(nf):
        part[i, row, f, 0] = wp.float64(0.0)
        part[i, row, f, 1] = wp.float64(0.0)
    for col in range(NB[i]):
        org = base + (B0[i] + float(col) * d) * e2
        q = wp.mesh_query_ray(mesh, org, dirn, 4.0 * R)
        if q.result:
            n = q.normal
            nu = wp.dot(n, u)
            if wp.abs(nu) > 1.0e-9:
                hits += 1
                p1 = wp.dot(n, e1) / nu
                p2 = wp.dot(n, e2) / nu
                s = R - q.t
                for f in range(nf):
                    kk = k[f]
                    x1 = kk * d * p1
                    x2 = kk * d * p2
                    s1 = float(1.0)
                    s2 = float(1.0)
                    if wp.abs(x1) > 1.0e-6:
                        s1 = wp.sin(x1) / x1
                    if wp.abs(x2) > 1.0e-6:
                        s2 = wp.sin(x2) / x2
                    w = d * d * s1 * s2
                    ph = 2.0 * kk * s
                    part[i, row, f, 0] = part[i, row, f, 0] + wp.float64(w * wp.cos(ph))
                    part[i, row, f, 1] = part[i, row, f, 1] + wp.float64(w * wp.sin(ph))
    nhit[i, row] = hits


def _frame(u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    a = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(u, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(u, e1)


class GpuEngine:
    """Ray-tracing scene of one model on the GPU; run() has the signature of ser.po.run without the pool."""

    def __init__(self, V: np.ndarray, T: np.ndarray, device: str = "cuda:0", batch: int = 256):
        self.device = device
        self.batch = batch
        self.points = wp.array(V.astype(np.float32), dtype=wp.vec3, device=device)
        self.indices = wp.array(T.astype(np.int32).ravel(), dtype=int, device=device)
        self.mesh = wp.Mesh(points=self.points, indices=self.indices)
        self.R = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3

    def run(self, U: np.ndarray, freqs: np.ndarray, d: float, corners: np.ndarray, chunk: int = 0, on_chunk=None):
        k = (2 * np.pi * freqs / 299792458.0).astype(np.float64)
        nf = len(k)
        if nf > MAX_NF:
            raise ValueError(f"at most {MAX_NF} frequencies per band on the GPU engine")
        n = len(U)
        E1, E2 = np.zeros((n, 3)), np.zeros((n, 3))
        A0, B0 = np.zeros(n), np.zeros(n)
        NA, NB = np.zeros(n, np.int32), np.zeros(n, np.int32)
        for i, u in enumerate(U):
            e1, e2 = _frame(u)
            pa, pb = corners @ e1, corners @ e2
            na = max(1, int(np.ceil((pa.max() - pa.min()) / d)))
            nb = max(1, int(np.ceil((pb.max() - pb.min()) / d)))
            E1[i], E2[i] = e1, e2
            A0[i] = (pa.min() + pa.max()) / 2 - (na - 1) / 2 * d
            B0[i] = (pb.min() + pb.max()) / 2 - (nb - 1) / 2 * d
            NA[i], NB[i] = na, nb
        S = np.zeros((n, nf), np.complex128)
        hits = np.zeros(n, np.int64)
        kd = wp.array(k.astype(np.float32), dtype=float, device=self.device)
        batch = chunk or self.batch
        n_chunks = (n + batch - 1) // batch
        t0 = time.perf_counter()
        for j, i0 in enumerate(range(0, n, batch)):
            sl = slice(i0, min(n, i0 + batch))
            m = sl.stop - sl.start
            max_na = int(NA[sl].max())
            arr = lambda x, dt: wp.array(np.ascontiguousarray(x), dtype=dt, device=self.device)
            part = wp.zeros((m, max_na, nf, 2), dtype=wp.float64, device=self.device)
            nh = wp.zeros((m, max_na), dtype=int, device=self.device)
            wp.launch(_tube_kernel, dim=(m, max_na), device=self.device,
                      inputs=[self.mesh.id, arr(U[sl].astype(np.float32), wp.vec3), arr(E1[sl].astype(np.float32), wp.vec3),
                              arr(E2[sl].astype(np.float32), wp.vec3), arr(A0[sl].astype(np.float32), float),
                              arr(B0[sl].astype(np.float32), float), arr(NA[sl], int), arr(NB[sl], int), kd, nf,
                              float(d), float(self.R), part, nh])
            p = part.numpy().sum(1)                                     # (m, nf, 2)
            I = p[..., 0] + 1j * p[..., 1]
            S[sl] = -(1j * k[None, :] / (2 * np.pi)) * I
            hits[sl] = nh.numpy().sum(1)
            if on_chunk:
                on_chunk(j + 1, n_chunks)
        busy = time.perf_counter() - t0
        rays = NA.astype(np.int64) * NB
        return S, rays, hits, busy
