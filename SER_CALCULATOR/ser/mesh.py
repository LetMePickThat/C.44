"""MESH -- OBJ reading, triangulation, welding, cleaning, topology, orientation and symmetry of the models (step S0).

Everything is vectorised with numpy / scipy except the ear clipping of the rare non-convex polygons and the walk of
the boundary loops. Coordinates stay in the OBJ frame (ship frame, nose frame.nose_axis = +Z), in metres (models.unit_m).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components
from scipy.spatial import cKDTree


# --------------------------------------------------------------------------------------------------------------------
# reading
@dataclass
class RawMesh:
    verts: np.ndarray                    # (N, 3) float64, metres
    polys: List[np.ndarray]              # vertex indices of each polygon (0-based)
    poly_obj: np.ndarray                 # (P,) object index of each polygon
    obj_names: List[str]


def read_obj(path: str, unit_m: float = 1.0) -> RawMesh:
    verts, polys, poly_obj, names = [], [], [], []
    cur = -1
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append(line.split()[1:4])
            elif line.startswith("f "):
                n = len(verts)
                idx = [int(t.split("/")[0]) for t in line.split()[1:]]
                polys.append(np.array([i - 1 if i > 0 else n + i for i in idx], dtype=np.int64))
                if cur < 0:
                    names.append("(none)")
                    cur = 0
                poly_obj.append(cur)
            elif line.startswith("o ") or line.startswith("g "):
                names.append(line.split(maxsplit=1)[1].strip() if len(line.split()) > 1 else "(unnamed)")
                cur = len(names) - 1
    v = np.asarray(verts, dtype=np.float64) * unit_m
    return RawMesh(v, polys, np.asarray(poly_obj, dtype=np.int64), names)


# --------------------------------------------------------------------------------------------------------------------
# triangulation
def _newell(p: np.ndarray) -> np.ndarray:
    """Newell normal of polygons p (k, n, 3) -> (k, 3), not normalised."""
    q = np.roll(p, -1, axis=1)
    return np.stack([((p[..., 1] - q[..., 1]) * (p[..., 2] + q[..., 2])).sum(1),
                     ((p[..., 2] - q[..., 2]) * (p[..., 0] + q[..., 0])).sum(1),
                     ((p[..., 0] - q[..., 0]) * (p[..., 1] + q[..., 1])).sum(1)], axis=1)


def _ear_clip(pts2: np.ndarray) -> List[Tuple[int, int, int]]:
    """Ear clipping of a simple polygon given in 2D (counter-clockwise or not)."""
    idx = list(range(len(pts2)))
    area = 0.5 * np.sum(pts2[:, 0] * np.roll(pts2[:, 1], -1) - np.roll(pts2[:, 0], -1) * pts2[:, 1])
    sgn = 1.0 if area >= 0 else -1.0
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10 * len(pts2) ** 2:
        guard += 1
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = pts2[i0], pts2[i1], pts2[i2]
            cr = sgn * ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
            if cr <= 0:
                continue
            inside = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                p = pts2[j]
                d1 = sgn * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))
                d2 = sgn * ((c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0]))
                d3 = sgn * ((a[0] - c[0]) * (p[1] - c[1]) - (a[1] - c[1]) * (p[0] - c[0]))
                if d1 >= 0 and d2 >= 0 and d3 >= 0:
                    inside = True
                    break
            if not inside:
                out.append((i0, i1, i2))
                idx.pop(k)
                break
        else:                                   # no ear found (degenerate polygon): fan the rest
            break
    for k in range(1, len(idx) - 1):
        out.append((idx[0], idx[k], idx[k + 1]))
    return out


@dataclass
class TriStats:
    n_polys_by_size: Dict[int, int] = field(default_factory=dict)
    n_nonconvex: int = 0
    max_nonplanarity_m: float = 0.0          # largest distance of a polygon vertex to its mean plane
    n_nonplanar: int = 0                     # polygons whose non-planarity exceeds the weld tolerance


def triangulate(raw: RawMesh, planar_tol_m: float, face_index: bool = False) -> Tuple[np.ndarray, np.ndarray, TriStats]:
    """Triangles (M, 3) and their object index (M,), or with face_index their source polygon index (the order of the
    'f' lines; materials, user 2 Dec 2026). Convex polygons are fanned, non-convex ones ear-clipped."""
    tag = np.arange(len(raw.polys)) if face_index else np.asarray(raw.poly_obj)
    st = TriStats()
    by_size: Dict[int, List[int]] = defaultdict(list)
    for i, p in enumerate(raw.polys):
        by_size[len(p)].append(i)
    tris, tobj = [], []
    for n, ids in sorted(by_size.items()):
        st.n_polys_by_size[n] = len(ids)
        if n < 3:
            continue
        P = np.stack([raw.polys[i] for i in ids])                      # (k, n)
        pts = raw.verts[P]                                              # (k, n, 3)
        nrm = _newell(pts)
        ln = np.linalg.norm(nrm, axis=1)
        nrm = nrm / np.where(ln > 0, ln, 1.0)[:, None]
        if n > 3:
            c = pts.mean(1)
            dist = np.abs(((pts - c[:, None, :]) * nrm[:, None, :]).sum(2)).max(1)
            st.max_nonplanarity_m = max(st.max_nonplanarity_m, float(dist.max()))
            st.n_nonplanar += int((dist > planar_tol_m).sum())
            e1 = np.roll(pts, -1, axis=1) - pts
            e2 = np.roll(e1, -1, axis=1)
            turn = (np.cross(e1, e2) * nrm[:, None, :]).sum(2)
            convex = (turn >= -1e-15).all(1)
        else:
            convex = np.ones(len(ids), bool)
        cv = np.nonzero(convex)[0]
        for k in range(1, n - 1):                                       # fan of the convex ones
            tris.append(np.stack([P[cv, 0], P[cv, k], P[cv, k + 1]], 1))
            tobj.append(tag[np.asarray(ids)[cv]])
        for j in np.nonzero(~convex)[0]:                                # ear clipping of the others
            st.n_nonconvex += 1
            u = pts[j, 1] - pts[j, 0]
            u /= np.linalg.norm(u) or 1.0
            w = np.cross(nrm[j], u)
            q = pts[j] - pts[j, 0]
            pts2 = np.stack([q @ u, q @ w], 1)
            for a, b, cc in _ear_clip(pts2):
                tris.append(np.array([[P[j, a], P[j, b], P[j, cc]]]))
                tobj.append(np.array([tag[ids[j]]]))
    return np.concatenate(tris).astype(np.int64), np.concatenate(tobj).astype(np.int64), st


# --------------------------------------------------------------------------------------------------------------------
# welding and cleaning
def weld(verts: np.ndarray, tol: float) -> Tuple[np.ndarray, np.ndarray]:
    """Merge vertices closer than tol (transitively). Returns (new vertices, old -> new index map)."""
    pairs = cKDTree(verts).query_pairs(tol, output_type="ndarray")
    n = len(verts)
    if len(pairs) == 0:
        return verts.copy(), np.arange(n)
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    cnt = np.bincount(lab)
    newv = np.zeros((lab.max() + 1, 3))
    np.add.at(newv, lab, verts)
    return newv / cnt[:, None], lab


def tri_area_normal(V: np.ndarray, T: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = 0.5 * np.linalg.norm(cr, axis=1)
    return a, cr / np.where(a > 0, 2 * a, 1.0)[:, None]


@dataclass
class CleanStats:
    n_collapsed: int = 0          # triangles with two identical vertices after welding
    n_degenerate: int = 0         # triangles below mesh.degenerate_area_m2
    n_duplicate_same: int = 0     # exact duplicates (same vertices, same winding): removed
    n_duplicate_opposite: int = 0 # back-to-back pairs (same vertices, opposite winding)
    n_merged: int = 0             # back-to-back pairs merged into one two-sided triangle (mesh.back_to_back = merge)


def clean(V: np.ndarray, T: np.ndarray, tobj: np.ndarray, min_area: float, merge_opposite: bool = True):
    """Remove collapsed, degenerate and exactly duplicated triangles. A back-to-back pair (zero-thickness double wall)
    is merged into ONE triangle flagged two-sided when merge_opposite, else both are kept and flagged.
    Returns (triangles, object index, two-sided flag, stats)."""
    st = CleanStats()
    bad = (T[:, 0] == T[:, 1]) | (T[:, 1] == T[:, 2]) | (T[:, 0] == T[:, 2])
    st.n_collapsed = int(bad.sum())
    T, tobj = T[~bad], tobj[~bad]
    a, _ = tri_area_normal(V, T)
    small = a < min_area
    st.n_degenerate = int(small.sum())
    T, tobj = T[~small], tobj[~small]
    # duplicates: same vertex set
    key = np.sort(T, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    # canonical winding of each triangle: rotate so the smallest index is first, then compare the 2nd index
    r = np.argmin(T, axis=1)
    rot = np.stack([T[np.arange(len(T)), r], T[np.arange(len(T)), (r + 1) % 3], T[np.arange(len(T)), (r + 2) % 3]], 1)
    wind = rot[:, 1]
    keep = np.ones(len(T), bool)
    dup_groups = np.nonzero(cnt > 1)[0]
    opposite = np.zeros(len(T), bool)
    if len(dup_groups):
        order = np.argsort(inv, kind="stable")
        starts = np.concatenate([[0], np.cumsum(np.bincount(inv))])
        for g in dup_groups:
            members = order[starts[g]:starts[g + 1]]
            seen = {}
            for m in members:
                w = int(wind[m])
                if w in seen:
                    keep[m] = False
                    st.n_duplicate_same += 1
                else:
                    seen[w] = m
            if len(seen) == 2:
                st.n_duplicate_opposite += 1
                a, b = sorted(seen.values())
                opposite[a] = True
                if merge_opposite:
                    keep[b] = False
                    st.n_merged += 1
                else:
                    opposite[b] = True
    return T[keep], tobj[keep], opposite[keep], st


# --------------------------------------------------------------------------------------------------------------------
# topology
@dataclass
class Topology:
    n_edges: int
    n_boundary: int
    n_manifold: int
    n_nonmanifold: int
    n_inconsistent: int                 # manifold edges traversed twice in the same direction
    comp: np.ndarray                    # (M,) component of each triangle
    comp_n_tris: np.ndarray
    comp_n_boundary: np.ndarray         # boundary edges per component
    comp_n_nonmanifold: np.ndarray
    boundary_edges: np.ndarray          # (B, 2) directed as in their triangle
    nonmanifold_edges: np.ndarray       # (K, 2)


def topology(T: np.ndarray, n_verts: int) -> Topology:
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])        # directed, edge k of triangle k % M
    M = len(T)
    tri_of = np.tile(np.arange(M), 3)
    lo, hi = E.min(1), E.max(1)
    ukey = lo * n_verts + hi
    uniq, uinv, ucnt = np.unique(ukey, return_inverse=True, return_counts=True)
    dkey = E[:, 0] * n_verts + E[:, 1]
    _, dcnt_inv, dcnt = np.unique(dkey, return_inverse=True, return_counts=True)
    ecount = ucnt[uinv]
    is_b, is_m, is_n = ecount == 1, ecount == 2, ecount > 2
    n_incons = int(((dcnt[dcnt_inv] > 1) & is_m).sum() // 2)
    # components through shared edges (manifold or not)
    order = np.argsort(uinv, kind="stable")
    su, st_ = uinv[order], tri_of[order]
    same = su[1:] == su[:-1]
    g = coo_matrix((np.ones(int(same.sum())), (st_[:-1][same], st_[1:][same])), shape=(M, M))
    nc, comp = connected_components(g, directed=False)
    cb = np.bincount(comp[tri_of[is_b]], minlength=nc)
    cn = np.bincount(comp[tri_of[is_n]], minlength=nc)
    nm_keys = uniq[ucnt > 2]
    return Topology(len(uniq), int((ucnt == 1).sum()), int((ucnt == 2).sum()), int((ucnt > 2).sum()), n_incons,
                    comp, np.bincount(comp, minlength=nc), cb, cn, E[is_b],
                    np.stack([nm_keys // n_verts, nm_keys % n_verts], 1))


def orient(V: np.ndarray, T: np.ndarray, topo: Topology) -> Tuple[np.ndarray, int, np.ndarray]:
    """Consistent winding inside every component (breadth-first over manifold edges), then outward by the sign of the
    signed volume of the component. Returns (oriented triangles, conflicts left, flipped-outward flag per component)."""
    M, n = len(T), len(V)
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    tri_of = np.tile(np.arange(M), 3)
    ukey = E.min(1) * n + E.max(1)
    fwd = E[:, 0] < E[:, 1]
    order = np.argsort(ukey, kind="stable")
    k = ukey[order]
    starts = np.nonzero(np.concatenate([[True], k[1:] != k[:-1]]))[0]
    cnt = np.diff(np.concatenate([starts, [len(k)]]))
    m = starts[cnt == 2]
    f1, f2 = tri_of[order[m]], tri_of[order[m + 1]]
    need_flip = (fwd[order[m]] == fwd[order[m + 1]]).astype(np.int8)    # same direction -> relative flip
    g = coo_matrix((np.ones(len(f1)), (f1, f2)), shape=(M, M)).tocsr()
    rel = {}
    for a, b, s in zip(f1.tolist(), f2.tolist(), need_flip.tolist()):
        rel[(a, b)] = s
        rel[(b, a)] = s
    flip = np.zeros(M, np.int8)
    done = np.zeros(M, bool)
    for seed in range(M):
        if done[seed]:
            continue
        nodes, pred = breadth_first_order(g, seed, directed=False, return_predecessors=True)
        done[nodes] = True
        for f in nodes[1:].tolist():
            p = int(pred[f])
            flip[f] = flip[p] ^ rel[(p, f)]
    conflicts = int(((flip[f1] ^ flip[f2]) != need_flip).sum())
    To = T.copy()
    To[flip == 1] = To[flip == 1][:, [0, 2, 1]]
    # outward: signed volume of each component about its centroid
    nc = topo.comp.max() + 1
    cen = np.zeros((nc, 3))
    np.add.at(cen, topo.comp, V[To].mean(1))
    cen /= np.bincount(topo.comp, minlength=nc)[:, None]
    p0, p1, p2 = (V[To[:, i]] - cen[topo.comp] for i in range(3))
    vol = np.bincount(topo.comp, weights=(p0 * np.cross(p1, p2)).sum(1) / 6.0, minlength=nc)
    out_flip = vol < 0
    sel = out_flip[topo.comp]
    To[sel] = To[sel][:, [0, 2, 1]]
    return To, conflicts, out_flip


def signed_volumes(V: np.ndarray, T: np.ndarray, comp: np.ndarray) -> np.ndarray:
    nc = comp.max() + 1
    cen = np.zeros((nc, 3))
    np.add.at(cen, comp, V[T].mean(1))
    cen /= np.bincount(comp, minlength=nc)[:, None]
    p0, p1, p2 = (V[T[:, i]] - cen[comp] for i in range(3))
    return np.bincount(comp, weights=(p0 * np.cross(p1, p2)).sum(1) / 6.0, minlength=nc)


# --------------------------------------------------------------------------------------------------------------------
# boundary loops
@dataclass
class Loop:
    n_edges: int
    perimeter_m: float
    area_m2: float                       # |vector area|
    diameter_m: float
    centroid: np.ndarray
    crack: bool                          # zero-width loop (T-junction, seam), not a real opening
    closed: bool                         # the walk came back to its start


def boundary_loops(V: np.ndarray, B: np.ndarray, crack_ratio: float) -> List[Loop]:
    nxt = defaultdict(list)
    for a, b in B.tolist():
        nxt[a].append(b)
    used = defaultdict(int)
    loops = []
    for a0, b0 in B.tolist():
        if used[(a0, b0)]:
            continue
        path = [a0]
        a, b = a0, b0
        used[(a, b)] = 1
        closed = False
        while True:
            path.append(b)
            if b == a0:
                closed = True
                break
            cand = [c for c in nxt[b] if not used[(b, c)]]
            if not cand:
                break
            a, b = b, cand[0]
            used[(a, b)] = 1
        P = V[np.asarray(path)]
        seg = np.diff(P, axis=0)
        per = float(np.linalg.norm(seg, axis=1).sum())
        c = P[:-1].mean(0)
        va = 0.5 * np.cross(P[:-1] - c, P[1:] - c).sum(0)
        area = float(np.linalg.norm(va))
        Q = P[:-1] if len(P) > 1 else P                      # largest chord of the loop (vertex to vertex)
        if len(Q) > 2000:
            Q = Q[np.linspace(0, len(Q) - 1, 2000).astype(int)]
        diam = float(np.sqrt(((Q[:, None, :] - Q[None, :, :]) ** 2).sum(-1).max())) if len(Q) > 1 else 0.0
        loops.append(Loop(len(path) - 1, per, area, diam, c, per > 0 and area / per ** 2 < crack_ratio, closed))
    return loops


# --------------------------------------------------------------------------------------------------------------------
# symmetries about the nose axis, defined in the aspect frame (x_s nose, y_s az 90, z_s el 90) and applied in the OBJ
# frame as B R B^T (B = ser.frame.basis); names in aspect terms so that they do not depend on the OBJ axes
def _rot_nose(deg: float) -> np.ndarray:
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


SYMMETRY_CANDIDATES = {
    "mirror el -> -el (plane nose / az 90)": np.diag([1.0, 1.0, -1.0]),
    "mirror az -> -az (plane nose / el 90)": np.diag([1.0, -1.0, 1.0]),
    "mirror az 90 <-> el 90 (diagonal plane)": np.array([[1.0, 0, 0], [0, 0, 1], [0, 1, 0]]),
    "rotation 180 deg about the nose": _rot_nose(180.0),
    "rotation 90 deg about the nose": _rot_nose(90.0),
    "rotation 120 deg about the nose": _rot_nose(120.0),
    "rotation 45 deg about the nose": _rot_nose(45.0),
}


def symmetry_obj(name: str, B: np.ndarray) -> np.ndarray:
    """The candidate 'name' as a matrix acting on OBJ vectors."""
    return B @ SYMMETRY_CANDIDATES[name] @ B.T


def _centred(V: np.ndarray, B: np.ndarray, center: bool) -> np.ndarray:
    """V moved so that the nose axis passes through the centre of the extent (across the nose only)."""
    if not center:
        return V
    c = 0.5 * (V.min(0) + V.max(0))
    n = B[:, 0]
    return V - (c - (c @ n) * n)


def symmetries_surface(V: np.ndarray, T: np.ndarray, B: np.ndarray, area_tol: float, quantile: float = 0.99,
                       center: bool = True) -> Dict[str, Tuple[float, float, float]]:
    """For each candidate: (share of the AREA whose transformed centroid lies farther than area_tol from the original
    surface, max distance to the surface over the transformed vertices and centroids, area-weighted quantile of the
    distance). The transform is taken about the nose axis through the centre of the extent across it.
    Unlike the vertex test, a shape meshed differently on both sides passes."""
    import open3d as o3d
    W = _centred(V, B, center)
    sc = o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.core.Tensor(W.astype(np.float32)), o3d.core.Tensor(T.astype(np.uint32)))
    cen = W[T].mean(1)
    A = 0.5 * np.linalg.norm(np.cross(W[T[:, 1]] - W[T[:, 0]], W[T[:, 2]] - W[T[:, 0]]), axis=1)
    out = {}
    for name in SYMMETRY_CANDIDATES:
        R = symmetry_obj(name, B)
        dc = sc.compute_distance(o3d.core.Tensor((cen @ R.T).astype(np.float32))).numpy().astype(np.float64)
        dv = sc.compute_distance(o3d.core.Tensor((W @ R.T).astype(np.float32))).numpy().astype(np.float64)
        o = np.argsort(dc)
        cw = np.cumsum(A[o])
        p99 = float(dc[o][min(len(o) - 1, np.searchsorted(cw, quantile * cw[-1]))])
        out[name] = (float(A[dc > area_tol].sum() / A.sum()), float(max(dc.max(), dv.max())), p99)
    return out


def symmetries(V: np.ndarray, B: np.ndarray, tol: float, center: bool = True) -> Dict[str, Tuple[float, float, float]]:
    """For each candidate: (fraction of vertices beyond tol, 99th percentile distance, max distance), the transform
    taken about the nose axis through the centre of the extent across it."""
    W = _centred(V, B, center)
    tree = cKDTree(W)
    out = {}
    for name in SYMMETRY_CANDIDATES:
        d, _ = tree.query(W @ symmetry_obj(name, B).T, k=1)
        out[name] = (float((d > tol).mean()), float(np.percentile(d, 99)), float(d.max()))
    return out


# --------------------------------------------------------------------------------------------------------------------
# writing
def write_obj(path: str, V: np.ndarray, T: np.ndarray, tobj: np.ndarray, obj_names: List[str], header: List[str],
              unit_m: float = 1.0) -> None:
    """Triangulated OBJ, one 'o' block per source object (original names), vertices in OBJ units (V / unit_m)."""
    lines = [f"# {h}" for h in header]
    lines += [f"v {x:.9g} {y:.9g} {z:.9g}" for x, y, z in (V / unit_m).tolist()]
    order = np.argsort(tobj, kind="stable")
    Ts, os_ = T[order] + 1, tobj[order]
    cuts = np.nonzero(np.diff(os_))[0] + 1
    for blk_T, blk_o in zip(np.split(Ts, cuts), np.split(os_, cuts)):
        if len(blk_T):
            lines.append(f"o {obj_names[int(blk_o[0])]}")
            lines += [f"f {a} {b} {c}" for a, b, c in blk_T.tolist()]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
