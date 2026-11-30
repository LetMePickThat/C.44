"""REFINE -- finer facets on the curved surfaces of a mesh (cylinders, cones, domes, fillets), sharp edges kept.

Curved surface = faces meeting at less than `crease_deg` (= physics.sharp_edge_deg, the same limit as the edges of S3).
Every corner of every face carries a normal: the area-weighted mean of the normals of the faces around that vertex
that lie within `crease_deg` of the face (a sharp edge therefore keeps one normal per side). An edge whose end
normals (on one of its faces) differ by more than `max_deg` is split at the midpoint of the point-normal cubic
through its ends (exact to second order on a circle: a 32-sided cylinder split twice is a 128-sided one, its new
vertices on the circle); the faces are split into 2, 3 or 4 (conforming, no T-junction); the new corner normals are
the normalised mean of the edge's end normals on that face. Repeated until no edge exceeds `max_deg` (at most
`max_levels` times). Flat faces are never split by themselves (guard: a face is curved only when its three corner normals are smoothed),
only to stay conforming with a curved neighbour; edges shorter than `min_chord` are not split (facets already
smaller than the wavelength scale: no ripple).
"""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-300)


def corner_normals(V: np.ndarray, T: np.ndarray, crease_deg: float) -> np.ndarray:
    """(M, 3, 3) normal at each corner of each face."""
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    nf = _unit(c)
    w = 0.5 * np.linalg.norm(c, axis=1)
    M = len(T)
    face = np.repeat(np.arange(M), 3)
    vert = T.ravel()
    o = np.argsort(vert, kind="stable")
    vs, fs = vert[o], face[o]
    starts = np.nonzero(np.concatenate([[True], vs[1:] != vs[:-1]]))[0]
    ends = np.concatenate([starts[1:], [len(vs)]])
    cosc = np.cos(np.radians(crease_deg))
    CN = np.zeros((M, 3, 3))
    pos = {}
    for a, b in zip(starts, ends):
        star = fs[a:b]
        n = nf[star]
        same = (n @ n.T) >= cosc                         # (k, k): faces of the star within the crease of each other
        acc = _unit(same.astype(float) @ (n * w[star, None]))
        v = vs[a]
        for f, nn in zip(star, acc):
            pos.setdefault(f, {})[v] = nn
    for f in range(M):
        d = pos[f]
        for i in range(3):
            CN[f, i] = d[T[f, i]]
    return CN


def refine(V: np.ndarray, T: np.ndarray, attrs: Dict[str, np.ndarray], crease_deg: float, max_deg: float,
           max_levels: int = 5, min_chord: float = 0.0) -> Tuple[np.ndarray, np.ndarray, Dict[str, np.ndarray], dict]:
    """Refined (V, T, per-face attributes) and stats {levels, split_edges per level, triangles before / after}."""
    CN = corner_normals(V, T, crease_deg)
    nf = _unit(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
    # guard: a face is curved only if its three corner normals are all smoothed (differ from its own normal); the
    # panels next to a true fold of less than crease_deg keep a corner on their own normal and stay flat
    curved = ((CN * nf[:, None, :]).sum(2) < np.cos(np.radians(0.1))).all(1)
    cosmax = np.cos(np.radians(max_deg))
    st = dict(triangles_before=len(T), split_per_level=[])
    attrs = {k: np.asarray(v) for k, v in attrs.items()}
    for _ in range(max_levels):
        M = len(T)
        a_l = np.array([0, 1, 2])
        b_l = np.array([1, 2, 0])
        ea, eb = T[:, a_l].ravel(), T[:, b_l].ravel()                     # edge e of face f at index 3 f + e
        na, nb = CN[:, a_l].reshape(-1, 3), CN[:, b_l].reshape(-1, 3)
        cs = (na * nb).sum(1)
        cs[~np.repeat(curved, 3)] = 1.0                                   # flat faces never ask for a split
        key = np.minimum(ea, eb).astype(np.int64) * (len(V) + 1) + np.maximum(ea, eb)
        uk, inv = np.unique(key, return_inverse=True)
        inv = inv.ravel()
        cmin = np.full(len(uk), 2.0)
        np.minimum.at(cmin, inv, cs)
        elen = np.linalg.norm(V[uk % (len(V) + 1)] - V[uk // (len(V) + 1)], axis=1)
        split_e = (cmin < cosmax) & (elen > min_chord)
        if not split_e.any():
            break
        st["split_per_level"].append(int(split_e.sum()))
        # the incidence with the largest bend of each edge gives the new point
        best = np.full(len(uk), -1)
        cand = np.nonzero(split_e[inv] & (cs <= cmin[inv] + 1e-15))[0]
        best[inv[cand]] = cand
        sel = np.nonzero(split_e)[0]
        bi = best[sel]
        p0, p1 = V[ea[bi]], V[eb[bi]]
        n0, n1 = na[bi], nb[bi]
        w01 = ((p1 - p0) * n0).sum(1, keepdims=True)
        w10 = ((p0 - p1) * n1).sum(1, keepdims=True)
        mid = 0.5 * (p0 + p1) - (w01 * n0 + w10 * n1) / 8.0
        new_id = -np.ones(len(uk), np.int64)
        new_id[sel] = len(V) + np.arange(len(sel))
        V = np.concatenate([V, mid])
        mid_of = new_id[inv].reshape(M, 3)                                 # midpoint vertex of edge e of face f, or -1
        mnorm = _unit(na + nb).reshape(M, 3, 3)                            # this face's normal at each edge midpoint
        flags = mid_of >= 0
        nsplit = flags.sum(1)
        newT, newN, src = [], [], []
        keep = nsplit == 0
        newT.append(T[keep])
        newN.append(CN[keep])
        src.append(np.nonzero(keep)[0])
        # rotate each split face so that its pattern is canonical
        for k in (1, 2, 3):
            fs = np.nonzero(nsplit == k)[0]
            if not len(fs):
                continue
            fl = flags[fs]
            if k == 1:
                r = np.argmax(fl, 1)                                       # the split edge becomes edge 0
            elif k == 2:
                r = (np.argmin(fl, 1) + 1) % 3                             # the unsplit edge becomes edge 2
            else:
                r = np.zeros(len(fs), int)
            idx = (r[:, None] + np.arange(3)[None, :]) % 3
            v = np.take_along_axis(T[fs], idx, 1)
            vn = np.take_along_axis(CN[fs], idx[..., None].repeat(3, 2), 1)
            m = np.take_along_axis(mid_of[fs], idx, 1)
            mn = np.take_along_axis(mnorm[fs], idx[..., None].repeat(3, 2), 1)
            v0, v1, v2, m0, m1, m2 = v[:, 0], v[:, 1], v[:, 2], m[:, 0], m[:, 1], m[:, 2]
            N0, N1, N2, M0, M1, M2 = vn[:, 0], vn[:, 1], vn[:, 2], mn[:, 0], mn[:, 1], mn[:, 2]
            if k == 1:
                tris = [((v0, m0, v2), (N0, M0, N2)), ((m0, v1, v2), (M0, N1, N2))]
            elif k == 2:
                tris = [((m0, v1, m1), (M0, N1, M1)), ((v0, m0, m1), (N0, M0, M1)), ((v0, m1, v2), (N0, M1, N2))]
            else:
                tris = [((v0, m0, m2), (N0, M0, M2)), ((m0, v1, m1), (M0, N1, M1)), ((m2, m1, v2), (M2, M1, N2)),
                        ((m0, m1, m2), (M0, M1, M2))]
            for (a, b, c), (A, Bn, C) in tris:
                newT.append(np.stack([a, b, c], 1))
                newN.append(np.stack([A, Bn, C], 1))
                src.append(fs)
        T = np.concatenate(newT)
        CN = np.concatenate(newN)
        s = np.concatenate(src)
        attrs = {k_: v_[s] for k_, v_ in attrs.items()}
        curved = curved[s]
    st["levels"] = len(st["split_per_level"])
    st["triangles_after"] = len(T)
    return V, T, attrs, st
