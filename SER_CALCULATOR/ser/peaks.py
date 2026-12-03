"""PEAKS -- directions of the narrow RCS peaks predicted from the geometry, added to the fine directions of a model
(narrow-peak issue, framing validated by the user on 3 Dec 2026, points 1-8).

Facets (option A, fine zones): a flat region (connected triangles whose normals stay within peaks.flat_tol_deg of
each other) has its specular peak at its normal, lobe (null to null) lambda / L_i across each of its two principal
extents L_1, L_2. A zone is made only for a region whose peak reaches peaks.facet_min_dbsm (4 pi A^2 |Gamma|^2 /
lambda^2 at the top of the band, Gamma of its material at normal incidence) and whose lobe is narrower than
peaks.narrow_steps steps of the model's grid in at least one axis; along such an axis: +-peaks.zone_half_lobes lobes
by lobe / peaks.zone_step_per_lobe, along a wide axis the normal only. Both sides for a two-sided (open) region.
Regions whose normals agree within a quarter of the narrowest lobe share one zone (the largest one kept).

Edges (option B, one row): a straight edge (collinear mesh edges chained within peaks.edge_collinear_deg) returns on
the great circle of the directions normal to it, lobe lambda / L across; its circle is sampled every
peaks.edge_step_deg along, on the circle only, in the exterior of the wedge, when L^2 / pi |w|^2 reaches
peaks.edge_min_dbsm (w = edge weight of its materials, ser.materials). Parallel edges share their circle.

Directions are returned in az / el of the aspect frame (ser.frame), per band, and as the union over the bands.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

C0 = 299792458.0


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-300)


def _to_azel(B: np.ndarray, u_obj: np.ndarray):
    us = np.asarray(u_obj, float) @ B                 # OBJ -> aspect frame (B columns = aspect axes in the OBJ)
    az = np.mod(np.degrees(np.arctan2(us[:, 1], us[:, 0])), 360.0)
    el = np.degrees(np.arcsin(np.clip(us[:, 2], -1.0, 1.0)))
    return az, el


def flat_regions(V: np.ndarray, T: np.ndarray, tol_deg: float) -> np.ndarray:
    """(n_tri,) label of the flat region of every triangle: neighbours (shared edge) with normals within tol_deg."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    nrm = _unit(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    E.sort(axis=1)
    tri = np.tile(np.arange(len(T)), 3)
    o = np.lexsort((E[:, 1], E[:, 0]))
    E, tri = E[o], tri[o]
    same = np.flatnonzero(np.all(E[1:] == E[:-1], axis=1))
    a, b = tri[same], tri[same + 1]
    keep = (nrm[a] * nrm[b]).sum(1) >= np.cos(np.radians(tol_deg))
    g = coo_matrix((np.ones(int(keep.sum())), (a[keep], b[keep])), shape=(len(T), len(T)))
    return connected_components(g, directed=False)[1]


def facet_list(V, T, lab, two_sided, refl_tri) -> List[dict]:
    """One entry per flat region: normal, area, two principal axes and extents, two-sided flag, |Gamma|^2 per band."""
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = 0.5 * np.linalg.norm(cr, axis=1)
    nrm = _unit(cr)
    out = []
    order = np.argsort(lab, kind="stable")
    cut = np.flatnonzero(np.diff(lab[order])) + 1
    for idx in np.split(order, cut):
        A = float(a[idx].sum())
        if A <= 0:
            continue
        n = _unit((nrm[idx] * a[idx, None]).sum(0))
        P_ = V[T[idx]].reshape(-1, 3)
        c = P_.mean(0)
        Q = P_ - c
        Q = Q - (Q @ n)[:, None] * n
        _, _, vt = np.linalg.svd(Q, full_matrices=False)
        e1 = _unit(vt[0] - (vt[0] @ n) * n)
        e2 = np.cross(n, e1)
        L1, L2 = float(np.ptp(Q @ e1)), float(np.ptp(Q @ e2))
        out.append(dict(n=n, A=A, e1=e1, e2=e2, L1=L1, L2=L2, two=bool(two_sided[idx].any()),
                        r2={b: float(np.sum(a[idx] * refl_tri[b][idx]) / A) for b in refl_tri}))
    return out


def facet_zones(F: List[dict], lam: float, grid_deg: float, p: dict, band: str):
    """Directions (OBJ frame) of the fine zones of one band and the number of regions that got one."""
    lim = 10 ** (p["facet_min_dbsm"] / 10)
    narrow = np.radians(p["narrow_steps"] * grid_deg)
    cand = []
    for f in F:
        sig = 4 * np.pi * f["A"] ** 2 * f["r2"][band] / lam ** 2
        lobes = [lam / max(f["L1"], 1e-9), lam / max(f["L2"], 1e-9)]
        if sig < lim or min(lobes) >= narrow:
            continue
        for s in ((1.0, -1.0) if f["two"] else (1.0,)):
            cand.append((sig, s * f["n"], f["e1"], f["e2"], lobes))
    cand.sort(key=lambda c: -c[0])
    kept = []
    for c in cand:                                      # parallel regions: one zone, the strongest one kept
        if not any(np.degrees(np.arccos(np.clip(c[1] @ k[1], -1, 1))) < np.degrees(min(min(c[4]), min(k[4]))) / 4
                   for k in kept):
            kept.append(c)
    U = []
    for _, n, e1, e2, lobes in kept:
        axes = []
        for lb in lobes:
            if lb < narrow:
                m = int(round(p["zone_half_lobes"] * p["zone_step_per_lobe"]))
                axes.append(np.arange(-m, m + 1) * lb / p["zone_step_per_lobe"])
            else:
                axes.append(np.zeros(1))
        A_, B_ = np.meshgrid(axes[0], axes[1], indexing="ij")
        U.append(_unit(n[None, :] + np.tan(A_.ravel())[:, None] * e1[None, :] + np.tan(B_.ravel())[:, None] * e2[None, :]))
    return (np.concatenate(U) if U else np.zeros((0, 3))), len(kept)


def straight_edges(ed: Dict[str, np.ndarray], collinear_deg: float) -> List[dict]:
    """Chains of collinear edges of ser.edges.extract sharing an end: t, length, (e1, y1, alpha) of the first one,
    member edges."""
    p1, p2, t = ed["p1"], ed["p2"], ed["t"]
    n = len(t)
    if n == 0:
        return []
    key = lambda x: tuple(np.round(x, 6))
    ends = {}
    for i in range(n):
        for x in (p1[i], p2[i]):
            ends.setdefault(key(x), []).append(i)
    cosl = np.cos(np.radians(collinear_deg))
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for js in ends.values():
        for x in range(len(js)):
            for y in range(x + 1, len(js)):
                i, j = js[x], js[y]
                same_kind = ed["kind"][i] == ed["kind"][j] and abs(ed["alpha"][i] - ed["alpha"][j]) < 1e-3
                if same_kind and abs(t[i] @ t[j]) >= cosl and abs(ed["y1"][i] @ ed["y1"][j]) >= cosl:
                    parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    out = []
    for mem in groups.values():
        i0 = mem[0]
        tt = t[i0]
        s = np.concatenate([p1[mem] @ tt, p2[mem] @ tt])
        out.append(dict(t=tt, L=float(s.max() - s.min()), e1=ed["e1"][i0], y1=ed["y1"][i0], alpha=float(ed["alpha"][i0]),
                        members=mem))
    return out


def edge_circles(S: List[dict], w2: np.ndarray, p: dict):
    """Directions (OBJ frame) on the circles of the strong straight edges (same for every band) and the circle count;
    w2[i] = |w|^2 of straight edge i (min over the bands, so a circle is kept for every band where it is strong)."""
    lim = 10 ** (p["edge_min_dbsm"] / 10)
    step = np.radians(p["edge_step_deg"])
    cand = sorted([(e["L"] ** 2 / np.pi * w2[i], e) for i, e in enumerate(S) if e["L"] ** 2 / np.pi * w2[i] >= lim],
                  key=lambda c: -c[0])
    kept, U = [], []
    tol = np.cos(np.radians(p["edge_collinear_deg"]))
    for sig, e in cand:
        par = [k for k in kept if abs(k["t"] @ e["t"]) >= tol]
        # exterior directions of this wedge: phi in (0, alpha) from e1 toward y1 (ser.edges frame)
        phi = np.arange(step / 2, e["alpha"], step)
        dirs = np.cos(phi)[:, None] * e["e1"][None, :] + np.sin(phi)[:, None] * e["y1"][None, :]
        if par:                                       # parallel to a kept circle: only its directions not yet sampled
            have = np.concatenate([k["dirs"] for k in par])
            near = (dirs @ have.T).max(1) >= np.cos(step / 2)
            dirs = dirs[~near]
        e = dict(e, dirs=dirs)
        kept.append(e)
        if len(dirs):
            U.append(dirs)
    return (np.concatenate(U) if U else np.zeros((0, 3))), len(kept)


def params(P) -> dict:
    keys = ("flat_tol_deg", "facet_min_dbsm", "narrow_steps", "zone_half_lobes", "zone_step_per_lobe",
            "edge_min_dbsm", "edge_step_deg", "edge_collinear_deg")
    return {k: float(P.get(f"peaks.{k}")) for k in keys}


def directions(P, name: str, V, T, two_sided, tri_mat, mat_names, grid_deg: float, B: np.ndarray,
               bands: Optional[list] = None) -> dict:
    """Fine peak directions of a model: dict(az, el (union over the bands), per_band {band: dict(n_facet_zones,
    n_facet_dirs)}, n_circles, n_edge_dirs, n_regions, n_straight_edges)."""
    from ser import edges as ED, materials as MT
    p = params(P)
    bands = bands or list(P.bands())
    ftop = {b: P.bands()[b][1] * 1e9 for b in bands}
    if tri_mat is None:
        refl = {b: np.ones(len(T)) for b in bands}
        w2 = None
    else:
        lib = MT.library(P)
        r2m = {b: np.array([abs(complex(MT.reflection(lib[m], ftop[b], np.array([1.0]))[0][0])) ** 2 for m in mat_names])
               for b in bands}
        refl = {b: r2m[b][tri_mat] for b in bands}
    lab = flat_regions(V, T, p["flat_tol_deg"])
    Fl = facet_list(V, T, lab, two_sided, refl)
    ed = ED.extract(V, T, float(P.get("physics.sharp_edge_deg")))
    Sg = straight_edges(ed, p["edge_collinear_deg"])
    if tri_mat is None:
        w2 = np.ones(len(Sg))
    else:
        w2 = np.ones(len(Sg))
        # rho as before physics.edge_rho_power (3 Dec 2026): the peak directions feed the S1 / S2 stamps, which that
        # parameter does not enter; and the powers given once (edge_powers() alone reads the parameter file per call:
        # S3 of FR spent 13 min here)
        pw1 = {"transparent": 1.0, "opaque": 1.0}
        for i, e in enumerate(Sg):
            j = e["members"][0]
            key = (int(tri_mat[ed["fa"][j]]), int(tri_mat[ed["fb"][j]]) if ed["fb"][j] >= 0 else -1)
            w2[i] = min(float(np.abs(MT.edge_weight(lib, mat_names, key, [ftop[b]], pw1)[0]) ** 2) for b in bands)
    Ue, nc = edge_circles(Sg, w2, p)
    per, Us = {}, [Ue]
    for b in bands:
        Uf, nz = facet_zones(Fl, C0 / ftop[b], grid_deg, p, b)
        Ub = _dedup(np.concatenate([Ue, Uf]))           # one list per band (user 3 Dec 2026, lever b)
        az_b, el_b = _to_azel(B, Ub)
        per[b] = dict(n_facet_zones=nz, n_facet_dirs=len(Uf), az=az_b, el=el_b)
        Us.append(Uf)
    az, el = _to_azel(B, _dedup(np.concatenate(Us)))
    return dict(az=az, el=el, per_band=per, n_circles=nc, n_edge_dirs=len(Ue), n_regions=len(Fl),
                n_straight_edges=len(Sg))


def _dedup(U: np.ndarray) -> np.ndarray:
    if not len(U):
        return np.zeros((0, 3))
    _, keep = np.unique(np.round(U, 7), axis=0, return_index=True)
    return U[np.sort(keep)]
