"""EDGE_GPU -- fringe (edge) correction to physical optics, monostatic, on the GPU (step S3, NVIDIA Warp).

Formulation (user, 30 November 2026: option 1, to be checked against the method of moments): fringe = Keller's wedge
diffraction minus the physical-optics edge terms of the lit faces (the part S1 / S2 already count), per segment of
edge, integrated analytically along the segment. With phi the angle of the direction u projected on the plane normal
to the edge (wedge frame of ser.edges), n = alpha / pi, monostatic (phi = phi'):

  Keller bracket   d_s,h = (sin(pi/n) / n) [ 1 / (cos(pi/n) - 1)  -/+  1 / (cos(pi/n) - cos(2 phi / n)) ]
  PO, face 1 lit (phi < pi):              d_s,h -=  +/- tan(phi) / 2
  PO, face 2 lit (psi = alpha - phi < pi): d_s,h -=  +/- tan(psi) / 2
  S_qp += (l / 2 pi) sinc(k l (u.t)) exp(2 j k u.r_mid) [ f_s (q.b_s)(p.b_s) - f_h (q.b_h)(p.b_h) ]
  b_s = component of t normal to u (soft: E along the edge), b_h = u x b_s (hard)

The mapping l / 2 pi and the signs make the PO part of this formula equal to the exact edge term of the PO integral
of a face (checked analytically), so the singular terms cancel at the reflection boundaries. A segment counts only
when the radar sees it (one ray from its middle, off the edge along the exterior bisector) and lies in the exterior of
the wedge. Off the plane normal to the edge the formula is approximate (Keller cone), which the checks measure.
"""
from __future__ import annotations

import time

import numpy as np

import warp as wp

wp.config.quiet = True
wp.init()

_MAX_PART_BYTES = 1.5e9
SEG_PER_THREAD = 64


@wp.kernel
def _edge_kernel(mesh: wp.uint64, U: wp.array(dtype=wp.vec3), HV: wp.array(dtype=wp.vec3), VV: wp.array(dtype=wp.vec3),
                 MID: wp.array(dtype=wp.vec3), TT: wp.array(dtype=wp.vec3), E1: wp.array(dtype=wp.vec3),
                 Y1: wp.array(dtype=wp.vec3), LEN: wp.array(dtype=float), ALPHA: wp.array(dtype=float), nseg: int,
                 k: wp.array(dtype=float), nf: int, R: float, eps: float,
                 part: wp.array(dtype=wp.float64, ndim=3), nvis: wp.array(dtype=int, ndim=2)):
    i, blk = wp.tid()
    u = U[i]
    hq = HV[i]
    vq = VV[i]
    for s in range(nf * 8):
        part[i, blk, s] = wp.float64(0.0)
    cntv = int(0)
    pi = 3.14159265358979
    for jj in range(SEG_PER_THREAD):
        j = blk * SEG_PER_THREAD + jj
        if j < nseg:
            t = TT[j]
            cg = wp.dot(u, t)
            sb2 = 1.0 - cg * cg
            if sb2 > 1.0e-6:
                e1 = E1[j]
                y1 = Y1[j]
                al = ALPHA[j]
                up = u - cg * t
                phi = wp.atan2(wp.dot(up, y1), wp.dot(up, e1))
                if phi < 0.0:
                    phi = phi + 2.0 * pi
                if phi < al - 1.0e-6:
                    bis = wp.cos(0.5 * al) * e1 + wp.sin(0.5 * al) * y1
                    q = wp.mesh_query_ray(mesh, MID[j] + eps * bis, u, 4.0 * R)
                    if not q.result:
                        cntv += 1
                        # keep away from the exact reflection boundaries (both terms infinite, their difference finite)
                        if wp.abs(wp.cos(phi)) < 1.0e-3:
                            phi = phi + 2.0e-3
                        psi = al - phi
                        if wp.abs(wp.cos(psi)) < 1.0e-3:
                            phi = phi - 2.0e-3
                            psi = al - phi
                        nn = al / pi
                        cn = wp.cos(pi / nn)
                        a0 = wp.sin(pi / nn) / nn
                        g1 = 1.0 / (cn - 1.0)
                        g2 = 1.0 / (cn - wp.cos(2.0 * phi / nn))
                        fs = a0 * (g1 - g2)
                        fh = a0 * (g1 + g2)
                        if phi < pi:
                            tp = 0.5 * wp.tan(phi)
                            fs = fs - tp
                            fh = fh + tp
                        if psi < pi:
                            tq = 0.5 * wp.tan(psi)
                            fs = fs - tq
                            fh = fh + tq
                        bs = (t - cg * u) / wp.sqrt(sb2)
                        bh = wp.cross(u, bs)
                        hs = wp.dot(hq, bs)
                        vs = wp.dot(vq, bs)
                        hh = wp.dot(hq, bh)
                        vh = wp.dot(vq, bh)
                        cHH = fs * hs * hs - fh * hh * hh
                        cHV = fs * hs * vs - fh * hh * vh
                        cVV = fs * vs * vs - fh * vh * vh
                        L = LEN[j]
                        ur = wp.dot(u, MID[j])
                        for f in range(nf):
                            kk = k[f]
                            x = kk * L * cg
                            sc = float(1.0)
                            if wp.abs(x) > 1.0e-6:
                                sc = wp.sin(x) / x
                            amp = L / (2.0 * pi) * sc
                            ph = 2.0 * kk * ur
                            cr = amp * wp.cos(ph)
                            ci = amp * wp.sin(ph)
                            o = f * 8
                            part[i, blk, o + 0] = part[i, blk, o + 0] + wp.float64(cHH * cr)
                            part[i, blk, o + 1] = part[i, blk, o + 1] + wp.float64(cHH * ci)
                            part[i, blk, o + 2] = part[i, blk, o + 2] + wp.float64(cHV * cr)
                            part[i, blk, o + 3] = part[i, blk, o + 3] + wp.float64(cHV * ci)
                            part[i, blk, o + 4] = part[i, blk, o + 4] + wp.float64(cHV * cr)
                            part[i, blk, o + 5] = part[i, blk, o + 5] + wp.float64(cHV * ci)
                            part[i, blk, o + 6] = part[i, blk, o + 6] + wp.float64(cVV * cr)
                            part[i, blk, o + 7] = part[i, blk, o + 7] + wp.float64(cVV * ci)
    nvis[i, blk] = cntv


class EdgeEngine:
    """Scene (for the visibility rays) and edge segments of one model. run(U, H, V, freqs, seg) ->
    (S (n, nf, 2, 2) complex fringe correction, visible segments per direction (n,), seconds)."""

    def __init__(self, V: np.ndarray, T: np.ndarray, device: str = "cuda:0", batch: int = 256):
        self.device, self.batch = device, batch
        self.points = wp.array(V.astype(np.float32), dtype=wp.vec3, device=device)
        self.indices = wp.array(T.astype(np.int32).ravel(), dtype=int, device=device)
        self.mesh = wp.Mesh(points=self.points, indices=self.indices)
        self.R = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3
        self.eps = 1.0e-4

    def run(self, U, Hs, Vs, freqs, seg, on_chunk=None):
        k = 2 * np.pi * np.asarray(freqs, float) / 299792458.0
        nf, n, ns = len(k), len(U), len(seg["mid"])
        S = np.zeros((n, nf, 2, 2), np.complex128)
        vis = np.zeros(n, np.int64)
        if ns == 0:
            return S, vis, 0.0
        dev = self.device
        arr = lambda x, dt: wp.array(np.ascontiguousarray(x.astype(np.float32) if x.dtype.kind == "f" else x), dtype=dt, device=dev)
        segs = [arr(seg["mid"], wp.vec3), arr(seg["t"], wp.vec3), arr(seg["e1"], wp.vec3), arr(seg["y1"], wp.vec3),
                arr(seg["length"], float), arr(seg["alpha"], float)]
        nblk = (ns + SEG_PER_THREAD - 1) // SEG_PER_THREAD
        batch = max(1, min(self.batch, int(_MAX_PART_BYTES // (nblk * nf * 8 * 8))))
        kd = wp.array(k.astype(np.float32), dtype=float, device=dev)
        n_chunks = (n + batch - 1) // batch
        t0 = time.perf_counter()
        for c, i0 in enumerate(range(0, n, batch)):
            sl = slice(i0, min(n, i0 + batch))
            m = sl.stop - sl.start
            part = wp.zeros((m, nblk, nf * 8), dtype=wp.float64, device=dev)
            nv = wp.zeros((m, nblk), dtype=int, device=dev)
            wp.launch(_edge_kernel, dim=(m, nblk), device=dev,
                      inputs=[self.mesh.id, arr(U[sl], wp.vec3), arr(Hs[sl], wp.vec3), arr(Vs[sl], wp.vec3)] + segs +
                             [ns, kd, nf, float(self.R), float(self.eps), part, nv])
            p = part.numpy().sum(1).reshape(m, nf, 4, 2)
            S[sl] = (p[..., 0] + 1j * p[..., 1]).reshape(m, nf, 2, 2)
            vis[sl] = nv.numpy().sum(1)
            if on_chunk:
                on_chunk(c + 1, n_chunks)
        return S, vis, time.perf_counter() - t0
