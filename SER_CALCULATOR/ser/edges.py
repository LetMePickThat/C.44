"""EDGES -- the diffracting edges of a repaired mesh (step S3) and their wedge geometry.

Kept: sharp CONVEX edges between two faces (angle between the outward normals >= physics.sharp_edge_deg) and the
edges of open sheets (half-planes, exterior angle 2 pi). Left out: edges of more than two faces, zero-width cracks
(boundary edges lying on another boundary edge), concave edges (inner corners, whose interactions are the multiple
bounces of S2).

Local wedge frame of an edge (t along the edge): e1 = in face 1, away from the edge, normal to t; y1 = outward normal
of face 1 (the exterior side); angles phi measured from e1 toward y1 through the exterior; face 2 at phi = alpha
(exterior angle, alpha = n pi, n in (1, 2]).
"""
from __future__ import annotations

from typing import Dict

import numpy as np
from scipy.spatial import cKDTree


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-300)


def extract(V: np.ndarray, T: np.ndarray, sharp_deg: float, crack_tol: float = 1e-4) -> Dict[str, np.ndarray]:
    """Edges as arrays: p1, p2 (ends), t, e1, y1, alpha, kind (0 convex wedge, 1 open sheet); plus counts."""
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    nrm = _unit(c)
    cen = V[T].mean(1)
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    tri = np.tile(np.arange(len(T)), 3)
    key = np.sort(E, 1)
    uk, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    order = np.argsort(inv, kind="stable")
    start = np.concatenate([[0], np.cumsum(cnt)])
    # two-face edges
    m2 = np.nonzero(cnt == 2)[0]
    fa, fb = tri[order[start[m2]]], tri[order[start[m2] + 1]]
    p1, p2 = V[uk[m2, 0]], V[uk[m2, 1]]
    t = _unit(p2 - p1)
    mid = 0.5 * (p1 + p2)

    def in_face(f):
        d = cen[f] - mid
        d = d - (d * t).sum(1, keepdims=True) * t
        return _unit(d)
    e1, e2, y1 = in_face(fa), in_face(fb), nrm[fa]
    ang_n = np.degrees(np.arccos(np.clip((nrm[fa] * nrm[fb]).sum(1), -1, 1)))
    phi2 = np.mod(np.arctan2((e2 * y1).sum(1), (e2 * e1).sum(1)), 2 * np.pi)      # face 2 seen from face 1
    convex = phi2 > np.pi + 1e-9
    keep2 = (ang_n >= sharp_deg) & convex
    # open sheet edges
    m1 = np.nonzero(cnt == 1)[0]
    f1 = tri[order[start[m1]]]
    q1, q2 = V[uk[m1, 0]], V[uk[m1, 1]]
    tq = _unit(q2 - q1)
    midq = 0.5 * (q1 + q2)
    dq = cen[f1] - midq
    dq = _unit(dq - (dq * tq).sum(1, keepdims=True) * tq)
    # cracks: an open edge whose midpoint lies on another open edge (samples every <= 1 mm along the open edges)
    crack = np.zeros(len(m1), bool)
    if len(m1) > 1:
        Lq = np.linalg.norm(q2 - q1, axis=1)
        ns = np.maximum(2, np.ceil(Lq / 1e-3).astype(int) + 1)
        own = np.repeat(np.arange(len(m1)), ns)
        s = np.concatenate([np.linspace(0, 1, k) for k in ns])
        pts = q1[own] + s[:, None] * (q2 - q1)[own]
        tree = cKDTree(pts)
        for i, near in enumerate(tree.query_ball_point(midq, crack_tol)):
            crack[i] = any(own[j] != i for j in near)
    keep1 = ~crack
    out = dict(
        p1=np.concatenate([p1[keep2], q1[keep1]]), p2=np.concatenate([p2[keep2], q2[keep1]]),
        t=np.concatenate([t[keep2], tq[keep1]]), e1=np.concatenate([e1[keep2], dq[keep1]]),
        y1=np.concatenate([y1[keep2], nrm[f1][keep1]]),
        alpha=np.concatenate([phi2[keep2], np.full(int(keep1.sum()), 2 * np.pi)]),
        kind=np.concatenate([np.zeros(int(keep2.sum()), np.int32), np.ones(int(keep1.sum()), np.int32)]),
        fa=np.concatenate([fa[keep2], f1[keep1]]), fb=np.concatenate([fb[keep2], np.full(int(keep1.sum()), -1)]))
    out["counts"] = dict(convex=int(keep2.sum()), concave_left_out=int(((ang_n >= sharp_deg) & ~convex).sum()),
                         open=int(keep1.sum()), cracks_left_out=int(crack.sum()), multi_face_left_out=int((cnt > 2).sum()),
                         length_convex_m=float(np.linalg.norm(p2 - p1, axis=1)[keep2].sum()),
                         length_open_m=float(np.linalg.norm(q2 - q1, axis=1)[keep1].sum()))
    return out


def segments(ed: Dict[str, np.ndarray], max_len: float) -> Dict[str, np.ndarray]:
    """Split every edge into equal pieces no longer than max_len: mid, t, length, e1, y1, alpha per piece."""
    L = np.linalg.norm(ed["p2"] - ed["p1"], axis=1)
    k = np.maximum(1, np.ceil(L / max_len).astype(int))
    own = np.repeat(np.arange(len(L)), k)
    j = np.concatenate([np.arange(n) for n in k]) if len(k) else np.zeros(0, int)
    frac = (j + 0.5) / k[own]
    mid = ed["p1"][own] + frac[:, None] * (ed["p2"] - ed["p1"])[own]
    return dict(mid=mid, t=ed["t"][own], length=(L / k)[own], e1=ed["e1"][own], y1=ed["y1"][own],
                alpha=ed["alpha"][own], kind=ed["kind"][own], fa=ed["fa"][own], fb=ed["fb"][own], edge=own)
