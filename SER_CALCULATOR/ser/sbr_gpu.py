"""SBR_GPU -- shooting and bouncing rays with physical optics at every hit, full polarisation (step S2, NVIDIA Warp).

The ray grid of S1 (ser.po_gpu: spacing d = lambda_top / rays_per_lambda over the projection of the model's extent)
is shot along -u. Every ray carries the incident electric field of BOTH transmit polarisations (H and V of the
direction, frame convention of 30 November 2026), unit amplitude, and its tube axes f1, f2 (the tube stays a d x d
square: facets are flat, reflection keeps the cross section). At hit n (n = 1 .. physics.max_bounces):

  * contribution: the PO current J = 2 n x H_n of the hit facet (n facing the incoming ray, direction dirn) radiates
    toward the radar if the return path to the radar is clear (one visibility ray; always clear at the first hit):
        A_qp += -(j k / 2 pi) (d^2 / |n.dirn|) [ (q.dirn)(n.E_p) - (q.E_p)(n.dirn) ] sinc(k d c1 / 2) sinc(k d c2 / 2)
                exp(j k (R - L_n + u.r_n))
    with L_n the path from the shooting plane, c_i = w.f_i - (w.dirn)(n.f_i)/(n.dirn), w = u - dirn (exact phase
    over the tube footprint on the facet). At the first hit this is exactly the S1 formula (S_HH = S_VV, no HV).
  * reflection on the PEC: E <- 2 (n.E) n - E, dirn <- dirn - 2 (n.dirn) n, f_i mirrored likewise.

sigma_qp = 4 pi |S_qp|^2, S[..., i, j]: i = receive (0 H, 1 V), j = transmit. Phases and sincs in float32,
accumulation in float64 (per thread over its row of rays, then over rows).
"""
from __future__ import annotations

import time
from typing import Tuple

import numpy as np

import warp as wp

wp.config.quiet = True
wp.init()

_MAX_PART_BYTES = 1.5e9          # GPU memory for the partial sums of one launch (speed only, no effect on the results)


@wp.kernel
def _sbr_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                E1: wp.array(dtype=wp.vec3), E2: wp.array(dtype=wp.vec3), A0: wp.array(dtype=float),
                B0: wp.array(dtype=float), NA: wp.array(dtype=int), NB: wp.array(dtype=int),
                k: wp.array(dtype=float), nf: int, nbounce: int, d: float, R: float, eps: float,
                part: wp.array(dtype=wp.float64, ndim=3), nhit: wp.array(dtype=int, ndim=3)):
    i, row = wp.tid()
    if row >= NA[i]:
        return
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    e1 = E1[i]
    e2 = E2[i]
    base = R * u + (A0[i] + float(row) * d) * e1
    nslot = nbounce * nf * 8
    for s in range(nslot):
        part[i, row, s] = wp.float64(0.0)
    for b in range(nbounce):
        nhit[i, row, b] = 0
    for col in range(NB[i]):
        pos = base + (B0[i] + float(col) * d) * e2
        dirn = -u
        f1 = e1
        f2 = e2
        EH = hq
        EV = vq
        L = float(0.0)
        alive = int(1)
        for b in range(nbounce):
            if alive == 1:
                q = wp.mesh_query_ray(mesh, pos, dirn, 4.0 * R)
                if q.result:
                    n = q.normal
                    nd = wp.dot(n, dirn)
                    if nd > 0.0:
                        n = -n
                        nd = -nd
                    if nd < -1.0e-9:
                        L = L + q.t
                        pos = pos + q.t * dirn
                        vis = int(1)
                        if b > 0:
                            qv = wp.mesh_query_ray(mesh, pos + eps * n, u, 4.0 * R)
                            if qv.result:
                                vis = 0
                        if vis == 1:
                            nhit[i, row, b] = nhit[i, row, b] + 1
                            w = u - dirn
                            wd = wp.dot(w, dirn)
                            c1 = wp.dot(w, f1) - wd * wp.dot(n, f1) / nd
                            c2 = wp.dot(w, f2) - wd * wp.dot(n, f2) / nd
                            area = d * d / (-nd)
                            qdh = wp.dot(hq, dirn)
                            qdv = wp.dot(vq, dirn)
                            neh = wp.dot(n, EH)
                            nev = wp.dot(n, EV)
                            aHH = area * (qdh * neh - wp.dot(hq, EH) * nd)
                            aHV = area * (qdh * nev - wp.dot(hq, EV) * nd)
                            aVH = area * (qdv * neh - wp.dot(vq, EH) * nd)
                            aVV = area * (qdv * nev - wp.dot(vq, EV) * nd)
                            ur = wp.dot(u, pos)
                            for f in range(nf):
                                kk = k[f]
                                x1 = 0.5 * kk * d * c1
                                x2 = 0.5 * kk * d * c2
                                s1 = float(1.0)
                                s2 = float(1.0)
                                if wp.abs(x1) > 1.0e-6:
                                    s1 = wp.sin(x1) / x1
                                if wp.abs(x2) > 1.0e-6:
                                    s2 = wp.sin(x2) / x2
                                ph = kk * (R - L + ur)
                                cr = s1 * s2 * wp.cos(ph)
                                ci = s1 * s2 * wp.sin(ph)
                                o = (b * nf + f) * 8
                                part[i, row, o + 0] = part[i, row, o + 0] + wp.float64(aHH * cr)
                                part[i, row, o + 1] = part[i, row, o + 1] + wp.float64(aHH * ci)
                                part[i, row, o + 2] = part[i, row, o + 2] + wp.float64(aHV * cr)
                                part[i, row, o + 3] = part[i, row, o + 3] + wp.float64(aHV * ci)
                                part[i, row, o + 4] = part[i, row, o + 4] + wp.float64(aVH * cr)
                                part[i, row, o + 5] = part[i, row, o + 5] + wp.float64(aVH * ci)
                                part[i, row, o + 6] = part[i, row, o + 6] + wp.float64(aVV * cr)
                                part[i, row, o + 7] = part[i, row, o + 7] + wp.float64(aVV * ci)
                        EH = 2.0 * wp.dot(n, EH) * n - EH
                        EV = 2.0 * wp.dot(n, EV) * n - EV
                        f1 = f1 - 2.0 * wp.dot(f1, n) * n
                        f2 = f2 - 2.0 * wp.dot(f2, n) * n
                        dirn = dirn - 2.0 * nd * n
                        pos = pos + eps * n
                    else:
                        alive = 0
                else:
                    alive = 0


def _frame(u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    a = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(u, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(u, e1)


class SbrEngine:
    """Ray-tracing scene of one model on the GPU. run(U, H, V, f, d, corners, n_bounce) ->
    (S (n, n_bounce, nf, 2, 2) complex, rays (n,), hits (n, n_bounce) contributing, seconds)."""

    def __init__(self, V: np.ndarray, T: np.ndarray, device: str = "cuda:0", batch: int = 256):
        self.device, self.batch = device, batch
        self.points = wp.array(V.astype(np.float32), dtype=wp.vec3, device=device)
        self.indices = wp.array(T.astype(np.int32).ravel(), dtype=int, device=device)
        self.mesh = wp.Mesh(points=self.points, indices=self.indices)
        self.R = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3
        self.eps = 1.0e-5 * max(1.0, self.R)

    def run(self, U, Hs, Vs, freqs, d, corners, n_bounce: int, on_chunk=None):
        k = 2 * np.pi * np.asarray(freqs, float) / 299792458.0
        nf, n = len(k), len(U)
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
        nslot = n_bounce * nf * 8
        per_dir = int(NA.max()) * nslot * 8
        batch = max(1, min(self.batch, int(_MAX_PART_BYTES // max(per_dir, 1))))
        S = np.zeros((n, n_bounce, nf, 2, 2), np.complex128)
        hits = np.zeros((n, n_bounce), np.int64)
        kd = wp.array(k.astype(np.float32), dtype=float, device=self.device)
        arr = lambda x, dt: wp.array(np.ascontiguousarray(x), dtype=dt, device=self.device)
        n_chunks = (n + batch - 1) // batch
        t0 = time.perf_counter()
        for j, i0 in enumerate(range(0, n, batch)):
            sl = slice(i0, min(n, i0 + batch))
            m = sl.stop - sl.start
            max_na = int(NA[sl].max())
            part = wp.zeros((m, max_na, nslot), dtype=wp.float64, device=self.device)
            nh = wp.zeros((m, max_na, n_bounce), dtype=int, device=self.device)
            f32 = lambda x: x.astype(np.float32)
            wp.launch(_sbr_kernel, dim=(m, max_na), device=self.device,
                      inputs=[self.mesh.id, arr(f32(U[sl]), wp.vec3), arr(f32(Hs[sl]), wp.vec3), arr(f32(Vs[sl]), wp.vec3),
                              arr(f32(E1[sl]), wp.vec3), arr(f32(E2[sl]), wp.vec3), arr(f32(A0[sl]), float),
                              arr(f32(B0[sl]), float), arr(NA[sl], int), arr(NB[sl], int), kd, nf, n_bounce,
                              float(d), float(self.R), float(self.eps), part, nh])
            p = part.numpy().sum(1).reshape(m, n_bounce, nf, 4, 2)
            I = (p[..., 0] + 1j * p[..., 1]).reshape(m, n_bounce, nf, 2, 2)
            S[sl] = -(1j * k[None, None, :, None, None] / (2 * np.pi)) * I
            hits[sl] = nh.numpy().sum(1)
            if on_chunk:
                on_chunk(j + 1, n_chunks)
        return S, NA.astype(np.int64) * NB, hits, time.perf_counter() - t0


# --------------------------------------------------------------------------------------------------------------------
# symmetries with the full polarisation
def symmetry_bases(U, Hs, Vs, first, inv, mats):
    """For every direction i, the 2x2 matrix M_i such that S_i = M_i S_rep M_i^T, rep = first[inv[i]] (S1 merged the
    poles and the symmetric directions by their direction alone; with cross polarisation the H / V bases differ).
    M[a, b] = a_i . (g b_rep), a in (H_i, V_i), b in (H_rep, V_rep), g the symmetry with g u_rep = u_i."""
    from ser.po import _group, _keys
    G = _group(mats)
    rep = first[inv]
    ku = _keys(U)
    g_of = np.full(len(U), -1)
    for gi, g in enumerate(G):
        hit = (g_of < 0) & (_keys(U[rep] @ g.T) == ku)
        g_of[hit] = gi
    if (g_of < 0).any():
        raise RuntimeError(f"{int((g_of < 0).sum())} directions without a symmetry mapping their representative")
    M = np.zeros((len(U), 2, 2))
    for gi, g in enumerate(G):
        sel = g_of == gi
        if not sel.any():
            continue
        gh, gv = Hs[rep[sel]] @ g.T, Vs[rep[sel]] @ g.T
        M[sel, 0, 0] = (Hs[sel] * gh).sum(1)
        M[sel, 0, 1] = (Hs[sel] * gv).sum(1)
        M[sel, 1, 0] = (Vs[sel] * gh).sum(1)
        M[sel, 1, 1] = (Vs[sel] * gv).sum(1)
    return M


def expand(S_first: np.ndarray, inv: np.ndarray, M: np.ndarray) -> np.ndarray:
    """S of the computed directions (n_first, ..., 2, 2) -> every direction, S_i = M_i S_rep M_i^T."""
    S = S_first[inv]
    return np.einsum("iab,i...bc,idc->i...ad", M, S, M, optimize=True)
