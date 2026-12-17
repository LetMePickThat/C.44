"""Worker-side volume meshing (no Qt): the mission volumes' meshes, their rim corners and pieces' limits, the lines' sources; the ground (central body) seen from the ship.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import math
from typing import Dict, Optional, Tuple
import numpy as np
import pyvista as pv
from radar.rf import geometry as cgeo
from ui.common.simview.constants import VOL_EDGE_DEG, VOL_REBUILD_DEG, VOL_SIL_CELLS


def _ground_view(nav) -> Optional[Tuple[np.ndarray, float]]:
    """G1 (user, 10 November 2026): the central body seen from the ship at the navigation of a volume build: the
    direction of its centre in the ship frame and its apparent radius (deg); None without an orbit. The volumes are
    cut by the ground (the useful range): they are rebuilt when it has moved by more than VOL_REBUILD_DEG."""
    if nav is None or not nav.has_orbit or not nav.body_radius_km:
        return None
    d = float(np.linalg.norm(nav.r))
    if d <= 0.0:
        return None
    u = nav.r_si.T @ (-np.asarray(nav.r, float) / d)
    return u, math.degrees(math.asin(min(1.0, float(nav.body_radius_km) / d)))


def _ground_moved(ref, now) -> bool:
    """True when the central body seen from the ship has turned or grown by more than VOL_REBUILD_DEG since ref."""
    if ref is None or now is None:
        return (ref is None) != (now is None)
    ang = math.degrees(math.acos(float(np.clip(ref[0] @ now[0], -1.0, 1.0))))
    return ang > VOL_REBUILD_DEG or abs(ref[1] - now[1]) > VOL_REBUILD_DEG


def _build_volume_meshes(specs: list) -> list:
    """A background rebuild's meshes (a worker thread): per (mesh key, (grid, volume, scan window, sky), whole) the
    entry of the mesh cache, (parts, outline) as _draw_volumes builds them, or the whole volume's parts alone for
    its limits with the zones on."""
    out = []
    for key, args, whole in specs:
        try:
            parts, outline = cgeo.build_sector_volumes_km_smooth(*args, whole=whole)
        except (KeyError, TypeError, ValueError):      # (left out, as _draw_volumes leaves it)
            continue
        parts = [(k, p_, None) for k, p_ in parts]
        lines = None                                   # (a whole volume: its lines' sources too, drawn with it;
        if whole:                                      # made after, they were missing 1 s at each rebuild, user)
            polys = [p_ for _k, p_, _o in parts if p_.n_points]
            try:
                lines = (polys, _volume_lines_source(polys)) if polys else None
            except Exception:                          # (made later by _vol_lines)
                lines = None
        out.append((key, parts if isinstance(key, tuple) else (parts, outline), lines))
    return out


VOL_CORNER_WINDOW_DEG = 0.5      # a rim's turn judged over this on each side (a corner cut across a cell, user 12 Dec 2026)


def _rim_corner_edges(p: np.ndarray, rim: np.ndarray, wall_tri: np.ndarray) -> np.ndarray:
    """The walls' radial edges at the corners of the cap's rim (rim: its edges, vertex pairs): where the rim turns by
    more than VOL_EDGE_DEG over VOL_CORNER_WINDOW_DEG on each side (the cut crosses a corner inside a cell, its fold
    split in two below the threshold: the corner's line was lost); one per corner (the most turned point)."""
    if not len(rim) or not len(wall_tri):
        return np.zeros((0, 2), np.int64)
    nb: Dict[int, list] = {}
    for i, j in rim.tolist():
        nb.setdefault(i, []).append(j)
        nb.setdefault(j, []).append(i)
    r = np.linalg.norm(p, axis=1)
    u = p / np.maximum(r, 1e-30)[:, None]
    w = math.radians(VOL_CORNER_WINDOW_DEG)

    def reach(v, prev):                              # the first point at least w away along the rim
        while True:
            nxt = [x for x in nb[v] if x != prev]
            if len(nb[v]) != 2 or not nxt:
                return None
            prev, v = v, nxt[0]
            if math.acos(max(-1.0, min(1.0, float(u[v] @ u[start])))) >= w:
                return v

    turn = {}
    for start, ns in nb.items():
        if len(ns) != 2:
            continue
        pb, pa = reach(ns[0], start), reach(ns[1], start)
        if pb is None or pa is None:
            continue
        x = u[start]
        tb = u[start] - u[pb]
        ta = u[pa] - u[start]
        tb -= x * (tb @ x)
        ta -= x * (ta @ x)
        nb_, na_ = np.linalg.norm(tb), np.linalg.norm(ta)
        if nb_ > 0 and na_ > 0:
            turn[start] = math.degrees(math.acos(max(-1.0, min(1.0, float(tb @ ta / (nb_ * na_))))))
    cand = np.asarray([v for v, t in turn.items() if t > VOL_EDGE_DEG], np.int64)
    if not len(cand):
        return np.zeros((0, 2), np.int64)
    tc = np.asarray([turn[v] for v in cand])
    near = (u[cand] @ u[cand].T) >= math.cos(w)          # (the candidates of one corner: within the window)
    rank = (tc[None, :] > tc[:, None]) | ((tc[None, :] == tc[:, None]) & (cand[None, :] < cand[:, None]))
    corners = cand[~(near & rank).any(axis=1)].tolist()   # (the most turned point of its corner)
    if not corners:
        return np.zeros((0, 2), np.int64)
    we = np.sort(np.vstack([wall_tri[:, [0, 1]], wall_tri[:, [1, 2]], wall_tri[:, [2, 0]]]), axis=1)
    we = np.unique(we, axis=0)
    cs = np.asarray(corners)
    out = []
    for v in cs:
        cand = we[(we[:, 0] == v) | (we[:, 1] == v)]
        for i, j in cand:
            o = j if i == v else i
            if r[o] < 1e-9 * r[v] or float(u[o] @ u[v]) > 1.0 - 1e-9:      # (radial: down to the inner range or the radar)
                out.append((i, j))
    return np.asarray(out, np.int64).reshape(-1, 2)


def _emit_alive(signal_of, value) -> None:
    """A background job's result sent to the view (signal_of: its signal, read here), unless the view was closed
    meanwhile."""
    try:
        signal_of().emit(value)
    except RuntimeError:                                  # (its window closed: nothing to show it in)
        pass


def _piece_limits(src: pv.PolyData, tags: np.ndarray) -> pv.PolyData:
    """A volume's limits from its pieces (C, user 12 December 2026; cgeo.PIECE_*): the edges where two pieces meet
    (cap and walls, walls and inner cap, the tangent cone's two rims), the tangent cone's free rim, and the walls'
    own folds by more than VOL_EDGE_DEG (a box's corners); never a line inside a cap, however steep (the ground near
    a horizon folded by more than VOL_EDGE_DEG at every refined triangle: strokes that were no limit)."""
    tri = src.faces.reshape(-1, 4)[:, 1:]
    n = max(src.n_points, 1)
    e = np.sort(np.stack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], axis=1), axis=2).reshape(-1, 2)
    c = np.repeat(np.arange(len(tri)), 3)
    key = e[:, 0].astype(np.int64) * n + e[:, 1]
    o = np.argsort(key, kind="stable")
    key, c, e = key[o], c[o], e[o]
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    cnt = np.diff(np.r_[first, len(key)])
    p = src.points
    e01, e12, e20 = p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 1]], p[tri[:, 0]] - p[tri[:, 2]]
    nrm = np.cross(e01, -e20)
    area2 = np.linalg.norm(nrm, axis=1)
    longest2 = np.max([np.einsum("ij,ij->i", x, x) for x in (e01, e12, e20)], axis=0)
    flat = area2 < 1e-4 * np.maximum(longest2, 1e-30)   # (a sliver: its normal is noise, no fold judged on it --
    nrm /= np.maximum(area2, 1e-30)[:, None]             # a wall on a cut's tiny segments filled a wedge with lines)
    two = first[cnt == 2]                                # (an edge of more than two cells: two pieces almost on
                                                         # one another, e.g. the volume's rim 0.06 deg from the dead
                                                         # cone's; left out, as the feature edges left it out)
    a, b = c[two], c[two + 1]
    fold = np.degrees(np.arccos(np.clip(np.abs(np.einsum("ij,ij->i", nrm[a], nrm[b])), 0.0, 1.0)))
    wall = cgeo.PIECE_WALL
    keep = (tags[a] != tags[b]) | ((tags[a] == wall) & (tags[b] == wall) & (fold > VOL_EDGE_DEG) & ~flat[a] & ~flat[b])
    one = first[cnt == 1]
    rim = one[tags[c[one]] == cgeo.PIECE_CONE]          # (the cone's rim on the ground side: its own points)
    cap_wall = two[((tags[a] == wall) ^ (tags[b] == wall)) & ((tags[a] <= cgeo.PIECE_GROUND) | (tags[b] <= cgeo.PIECE_GROUND))]
    seg = np.vstack([e[two][keep], e[rim], _rim_corner_edges(p, e[cap_wall], tri[tags == wall])])
    if not len(seg):
        return pv.PolyData()
    lines = np.column_stack([np.full(len(seg), 2), seg]).astype(np.int64).ravel()
    return pv.PolyData(p, lines=lines).clean()


def _volume_lines_source(polys: list):
    """What a volume's lines are taken from (a worker thread: VTK lets the others run), its parts joined and their
    points merged within a tolerance (exactly, the seams stayed open; vtkCleanPolyData took 2 s, the static one
    0.4 s): (its limits, the edges folding by more than VOL_EDGE_DEG; the light mesh of its silhouette, decimated to
    VOL_SIL_CELLS triangles at most, faces ordered alike: the silhouette compares neighbours)."""
    from vtkmodules.vtkFiltersCore import vtkStaticCleanPolyData
    merged = polys[0] if len(polys) == 1 else polys[0].append_polydata(*polys[1:])
    f = vtkStaticCleanPolyData()
    f.SetInputData(merged)
    f.SetTolerance(1e-6)
    f.Update()
    src = pv.wrap(f.GetOutput()).triangulate()
    tags = np.asarray(src.cell_data["piece"]) if "piece" in src.cell_data else None
    src = pv.PolyData(src.points, src.faces)           # (its faces only: no stray line or vertex)
    if tags is not None and len(tags) == src.n_cells:
        limits = _piece_limits(src, tags)
    else:
        limits = src.extract_feature_edges(feature_angle=VOL_EDGE_DEG, boundary_edges=False, non_manifold_edges=False,
                                           feature_edges=True, manifold_edges=False)
    if src.n_cells > VOL_SIL_CELLS:
        src = src.decimate(1.0 - VOL_SIL_CELLS / src.n_cells)
    src = src.compute_normals(cell_normals=True, point_normals=False, consistent_normals=True, split_vertices=False)
    return limits, src
