#!/usr/bin/env python3
"""S0 -- check and repair of the meshes, report per model.

For each model of models.names: read the OBJ, triangulate, weld (mesh.weld_tol_m), clean (collapsed, degenerate and
duplicate triangles; back-to-back pairs merged into one two-sided triangle when mesh.back_to_back = merge), topology
(open / non-manifold / inconsistent edges, components), consistent then outward winding, boundary loops (real openings
vs zero-width cracks), symmetries about the nose axis (frame.nose_axis) by distance to the surface (kept by angles.symmetry_rule), facet
sizes against the wavelengths of the radar bands. The repaired model is written to models.dir as
<model><models.repaired_suffix>.obj, then read back and checked against the repaired mesh.

Outputs in <tool.out_dir>/<model>/S0/ (ser/outpaths.py): <model>_S0.md (report), <model>_mesh.npz (repaired mesh + two-sided flags for S1),
S0_summary.md, progress.txt (step counter). The original OBJ files are never modified.

  python s0_mesh_check.py [model ...]
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, mesh as M          # noqa: E402
from ser.params import load                      # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.progress import Progress                # noqa: E402

C0 = 299792458.0
STAGES = 10


def fmt(x: float, nd: int = 3) -> str:
    return f"{x:.{nd}g}"


def run_model(P, name: str, pr: Progress, out_dir: str) -> dict:
    mdir = P.path_of("models.dir")
    path = os.path.join(mdir, f"{name}.obj")
    unit = float(P.get("models.unit_m"))
    tol = float(P.get("mesh.weld_tol_m"))
    b2b_rule = P.get("mesh.back_to_back")
    if b2b_rule not in ("merge", "keep"):
        raise ValueError(f"{P.path}: mesh.back_to_back must be 'merge' or 'keep', not '{b2b_rule}'")
    sym_rule = P.get("angles.symmetry_rule")
    if sym_rule != "surface":
        raise ValueError(f"{P.path}: angles.symmetry_rule '{sym_rule}' unknown (only 'surface')")
    lam_min = 299792458.0 / (max(hi for _, hi in P.bands().values()) * 1e9)
    sym_max = float(P.get("mesh.symmetry_max_frac_lambda")) * lam_min
    sym_atol = float(P.get("mesh.symmetry_area_tol_m"))
    sym_afrac = float(P.get("mesh.symmetry_area_frac_max"))
    sym_q = float(P.get("mesh.symmetry_area_quantile"))

    pr.step(f"{name}: reading OBJ")
    raw = M.read_obj(path, unit)
    pr.step(f"{name}: triangulation ({len(raw.polys)} polygons)")
    T, tface, tst = M.triangulate(raw, tol, face_index=True)     # source polygon of each triangle (materials)
    n_t_raw = len(T)
    pr.step(f"{name}: welding (tolerance {tol:g} m)")
    V, lab = M.weld(raw.verts, tol)
    T = lab[T]
    pr.step(f"{name}: cleaning (back-to-back pairs: {b2b_rule})")
    T, tface, two_sided, cst = M.clean(V, T, tface, float(P.get("mesh.degenerate_area_m2")), b2b_rule == "merge")
    tobj = np.asarray(raw.poly_obj)[tface]
    used = np.unique(T)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    V, T = V[used], remap[T]
    pr.step(f"{name}: topology")
    topo0 = M.topology(T, len(V))
    pr.step(f"{name}: orientation")
    To, conflicts, out_flip = M.orient(V, T, topo0)
    rst = None
    from ser.stamp import refine_off
    no_refine = name in refine_off(P)
    if P.get("mesh.refine_curved") and not no_refine:
        V_src, T_src = V.copy(), To.copy()
        from ser.refine import refine
        lam_min = 299792458.0 / (max(hi for _, hi in P.bands().values()) * 1e9)
        n_before = len(To)
        V, To, at, rst = refine(V, To, dict(tri_obj=tobj, two_sided=two_sided, tri_face=tface), float(P.get("physics.sharp_edge_deg")),
                                float(P.get("mesh.refine_max_normal_deg")), int(P.get("mesh.refine_max_levels")),
                                float(P.get("mesh.refine_min_chord_lambda")) * lam_min)
        tobj, two_sided, tface = at["tri_obj"], at["two_sided"], at["tri_face"]
        topo0 = M.topology(To, len(V))
        # how far the refinement moved the surface (user, 2 Dec 2026: the F-117A came out rounded)
        import open3d as o3d
        sc_ = o3d.t.geometry.RaycastingScene()
        sc_.add_triangles(o3d.core.Tensor(V_src.astype(np.float32)), o3d.core.Tensor(T_src.astype(np.uint32)))
        dc_ = sc_.compute_distance(o3d.core.Tensor(V[To].mean(1).astype(np.float32))).numpy().astype(np.float64)
        dv_ = sc_.compute_distance(o3d.core.Tensor(V.astype(np.float32))).numpy().astype(np.float64)
        a_ = 0.5 * np.linalg.norm(np.cross(V[To[:, 1]] - V[To[:, 0]], V[To[:, 2]] - V[To[:, 0]]), axis=1)
        dev_tol = float(P.get("mesh.refine_warn_dev_m"))
        rst["moved_frac"] = float(a_[dc_ > dev_tol].sum() / max(a_.sum(), 1e-300))
        rst["moved_m2"] = float(a_[dc_ > dev_tol].sum())
        rst["max_dev_m"] = float(dv_.max())
        rst["warn"] = rst["moved_frac"] > float(P.get("mesh.refine_warn_area_frac"))
    topo = M.topology(To, len(V))
    vol = M.signed_volumes(V, To, topo.comp)
    pr.step(f"{name}: boundary loops")
    loops = M.boundary_loops(V, topo.boundary_edges, float(P.get("mesh.crack_ratio_max")))
    pr.step(f"{name}: symmetries")
    from ser import frame as F
    sym = M.symmetries_surface(V, To, F.basis(P), sym_atol, sym_q)
    sym_ok = {k: (v[2] <= sym_max and v[0] <= sym_afrac) for k, v in sym.items()}
    sym_used = [k for k, ok in sym_ok.items() if ok] if P.get("angles.use_symmetry") else []

    closed = (topo.comp_n_boundary == 0) & (topo.comp_n_nonmanifold == 0)
    from ser.stamp import current
    np.savez_compressed(os.path.join(out_dir, f"{name}_mesh.npz"), **current(P, name, "S0"), V=V, T=To, tri_obj=tobj, tri_face=tface,
                        obj_names=np.array(raw.obj_names), comp=topo.comp, two_sided=two_sided,
                        comp_closed=closed, boundary_edges=topo.boundary_edges,
                        nonmanifold_edges=topo.nonmanifold_edges, symmetries_used=np.array(sym_used, dtype=str))

    pr.step(f"{name}: writing the repaired OBJ")
    rep_name = f"{name}{P.get('models.repaired_suffix')}.obj"
    rep_path = os.path.join(mdir, rep_name)
    M.write_obj(rep_path, V, To, tobj, raw.obj_names, [
        f"{rep_name} -- repaired by SER_CALCULATOR {__version__} step S0, {time.strftime('%Y-%m-%d %H:%M')}",
        f"source: {name}.obj (unchanged); ship frame, nose {P.get('frame.nose_axis')}, 1 unit = {unit:g} m",
        f"triangulated, welded at {tol:g} m, collapsed / degenerate / duplicate triangles removed,",
        f"back-to-back pairs {'merged into one two-sided triangle' if b2b_rule == 'merge' else 'kept'} "
        f"({cst.n_duplicate_opposite}), winding consistent and outward per component",
        f"{len(V)} vertices, {len(To)} triangles; two-sided flags and symmetries in out/{name}/S0/{name}_mesh.npz"], unit)

    pr.step(f"{name}: read-back check")
    rb = M.read_obj(rep_path, unit)
    Trb = np.stack(rb.polys) if rb.polys else np.zeros((0, 3), np.int64)
    order = np.argsort(tobj, kind="stable")
    rb_ok = (len(rb.verts) == len(V) and Trb.shape == To.shape and np.array_equal(Trb, To[order])
             and float(np.abs(rb.verts - V).max()) <= 1e-6 * max(1.0, float(np.abs(V).max())))
    rb_dev = float(np.abs(rb.verts - V).max()) if len(rb.verts) == len(V) else float("nan")
    if not rb_ok:
        raise RuntimeError(f"{rep_path}: read-back differs from the repaired mesh (max vertex deviation {rb_dev:g} m)")

    # ---------------------------------------------------------------- report
    area, _ = M.tri_area_normal(V, To)
    el = np.linalg.norm(V[To] - V[np.roll(To, -1, axis=1)], axis=2).ravel()
    bands = P.bands()
    lam = {b: (C0 / (hi * 1e9), C0 / (lo * 1e9)) for b, (lo, hi) in bands.items()}
    bb0, bb1 = V.min(0), V.max(0)
    L = float(np.linalg.norm(bb1 - bb0))
    real = [lp for lp in loops if not lp.crack]
    cracks = [lp for lp in loops if lp.crack]
    nc = len(topo.comp_n_tris)
    r = [f"# S0 -- mesh {name}", "",
         f"Source: `models/{name}.obj` (unchanged); repaired model: `models/{rep_name}`; "
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}.",
         f"OBJ frame = ship frame (nose {P.get('frame.nose_axis')}, az +90 {P.get('frame.az90_axis')}, el +90 {P.get('frame.el90_axis')}), metres.", "",
         "## Geometry", "",
         "| Quantity | Value |", "|---|---|",
         f"| Objects | {len(raw.obj_names)} |",
         f"| Vertices read / after welding | {len(raw.verts)} / {len(V)} |",
         f"| Polygons read (by number of sides) | {', '.join(f'{k}: {v}' for k, v in tst.n_polys_by_size.items())} |",
         f"| Non-convex polygons (ear-clipped) | {tst.n_nonconvex} |",
         f"| Non-planar polygons (deviation > {tol:g} m) / max deviation | {tst.n_nonplanar} / {fmt(tst.max_nonplanarity_m)} m |",
         f"| Triangles before / after cleaning | {n_t_raw} / {len(To)} |",
         f"| Extent x × y × z | {' × '.join(f'{d:.3f}' for d in bb1 - bb0)} m (diagonal {L:.3f} m) |",
         f"| Total area (two-sided triangles counted once) | {area.sum():.4f} m² |",
         f"| Facet edges: median / 99 % / max | {fmt(np.median(el))} / {fmt(np.percentile(el, 99))} / {fmt(el.max())} m |",
         ]
    for b, (l0, l1) in lam.items():
        r.append(f"| λ {b} band ({bands[b][0]}–{bands[b][1]} GHz) | {l0 * 100:.2f}–{l1 * 100:.2f} cm; kL = {2 * np.pi * L / l1:.0f}–{2 * np.pi * L / l0:.0f} |")
    r += ["", "## Cleaning", "",
          "| Defect | Count | Treatment |", "|---|---|---|",
          f"| Triangles collapsed by welding | {cst.n_collapsed} | removed |",
          f"| Degenerate triangles (area < {P.get('mesh.degenerate_area_m2'):g} m²) | {cst.n_degenerate} | removed |",
          f"| Exact duplicates | {cst.n_duplicate_same} | removed |",
          f"| Back-to-back pairs (same vertices, opposite winding) | {cst.n_duplicate_opposite} | "
          f"{'merged into one two-sided triangle' if b2b_rule == 'merge' else 'both kept, flagged two-sided'} |",
          "", "## Refinement of the curved surfaces", "",
          (f"Faces meeting at less than {P.get('physics.sharp_edge_deg')} deg refined until neighbouring normals differ by at "
           f"most {P.get('mesh.refine_max_normal_deg')} deg, edges shorter than {P.get('mesh.refine_min_chord_lambda')} "
           f"lambda_min left: {rst['triangles_before']} -> {rst['triangles_after']} triangles in {rst['levels']} passes "
           f"(edges split per pass: {', '.join(map(str, rst['split_per_level'])) or 'none'}). Surface moved by more than "
           f"{1e3 * float(P.get('mesh.refine_warn_dev_m')):g} mm from the source: {100 * rst['moved_frac']:.2f} % of the "
           f"area ({rst['moved_m2']:.4g} m²); largest vertex displacement {1e3 * rst['max_dev_m']:.1f} mm."
           + (f" **WARNING: more than {100 * float(P.get('mesh.refine_warn_area_frac')):g} % of the area moved: the model "
              "is probably faceted (folds of less than physics.sharp_edge_deg that are true edges, rounded by the "
              "refinement); put it in models.refine_off (tick Faceted object (no auto-smoothing) in the GUI table).**" if rst["warn"] else "")
           if rst else ("Not refined: the model is in models.refine_off (faceted shape, folds kept sharp)." if no_refine
                        else "Not refined (mesh.refine_curved = false).")),
          "", "## Topology (after welding, cleaning, orientation and refinement)", "",
          "| Quantity | Value |", "|---|---|",
          f"| Edges: total / boundary / 2 faces / more than 2 faces | {topo.n_edges} / {topo.n_boundary} / {topo.n_manifold} / {topo.n_nonmanifold} |",
          f"| Inconsistent edges before / after orientation | {topo0.n_inconsistent} / {topo.n_inconsistent} |",
          f"| Orientation conflicts left (non-orientable surface or edges > 2 faces) | {conflicts} |",
          f"| Connected components: total / closed | {nc} / {int(closed.sum())} |",
          f"| Boundary loops: real openings / zero-width cracks | {len(real)} / {len(cracks)} |",
          f"| Two-sided triangles (merged back-to-back pairs) | {int(two_sided.sum())} |",
          "", "### Components", "",
          "| # | Objects | Triangles | Boundary edges | Edges > 2 faces | Closed | Signed volume (m³) | Flipped outward |",
          "|---|---|---|---|---|---|---|---|"]
    for c in np.argsort(-topo.comp_n_tris):
        objs = sorted({raw.obj_names[i] for i in np.unique(tobj[topo.comp == c])})
        r.append(f"| {c} | {', '.join(objs)} | {topo.comp_n_tris[c]} | {topo.comp_n_boundary[c]} | "
                 f"{topo.comp_n_nonmanifold[c]} | {'yes' if closed[c] else 'no'} | {vol[c]:.3e} | {'yes' if out_flip[c] else 'no'} |")
    r += ["", "### Largest real openings (loops of non-zero area)", "",
          "| Edges | Perimeter (m) | Area (m²) | Diameter (m) | Centre x, y, z (m) | Loop closed |", "|---|---|---|---|---|---|"]
    for lp in sorted(real, key=lambda x: -x.area_m2)[:15]:
        r.append(f"| {lp.n_edges} | {lp.perimeter_m:.4f} | {lp.area_m2:.3e} | {lp.diameter_m:.4f} | "
                 f"{lp.centroid[0]:.3f}, {lp.centroid[1]:.3f}, {lp.centroid[2]:.3f} | {'yes' if lp.closed else 'no'} |")
    if cracks:
        cp = np.array([lp.perimeter_m for lp in cracks])
        r += ["", f"Zero-width cracks: {len(cracks)}, total perimeter {cp.sum():.3f} m, longest {cp.max():.3f} m "
              "(T-junctions or unwelded seams; no effect in PO as long as both edges stay joined)."]
    r += ["", f"## Symmetries (distance of the transformed surface to the original, about the nose axis ({P.get('frame.nose_axis')}) through the centre of the extent across it)", "",
          f"Rule `{sym_rule}`: accepted when {sym_q * 100:g} % of the area lies within {sym_max * 1e3:.2f} mm "
          f"({P.get('mesh.symmetry_max_frac_lambda'):g} x the shortest radar wavelength) and at most "
          f"{sym_afrac * 100:g} % of the area lies beyond {sym_atol * 1e3:g} mm. A symmetry whose image of the az / el grid "
          "falls between grid points (rotation 90 deg about the nose) is valid but saves no computation.", "",
          f"| Transform | Area beyond {sym_atol * 1e3:g} mm | {sym_q * 100:g} % distance (area, mm) | Max distance (mm, information) | Accepted | Used |",
          "|---|---|---|---|---|---|"]
    for k, (afr, dmax, d99) in sym.items():
        r.append(f"| {k} | {afr * 100:.2f} % | {d99 * 1e3:.2f} | {dmax * 1e3:.2f} | {'yes' if sym_ok[k] else 'no'} | "
                 f"{'yes' if k in sym_used else 'no'} |")
    r += ["", "## Repaired model", "",
          f"`models/{rep_name}`: {len(V)} vertices, {len(To)} triangles, one `o` block per source object; "
          f"read back and identical to the repaired mesh (max vertex deviation {rb_dev:.2g} m)."]
    with open(os.path.join(out_dir, f"{name}_S0.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    return dict(name=name, rep=rep_name, n_tri=len(To), size=bb1 - bb0, area=float(area.sum()),
                n_boundary=topo.n_boundary, n_nonmanifold=topo.n_nonmanifold, conflicts=conflicts, n_comp=nc,
                n_closed=int(closed.sum()), n_real=len(real), n_cracks=len(cracks), b2b=cst.n_duplicate_opposite,
                sym=sym_used, near=[])


def main(argv):
    P = load()
    names = argv or list(P.get("models.names"))
    out = OP.root(P)
    out_dir = OP.common(out, "S0", make=True)                  # summary and progress, common to the models
    pr = Progress(STAGES * len(names), os.path.join(out_dir, "progress.txt"))
    res = [run_model(P, n, pr, OP.sdir(out, n, "S0", make=True)) for n in names]
    s = ["# S0 -- mesh summary", "", f"{time.strftime('%Y-%m-%d %H:%M')}, SER_CALCULATOR {__version__}.", "",
         "| Model | Repaired file | Triangles | Extent (m) | Area (m²) | Components (closed) | Boundary edges | Edges > 2 faces | Orientation conflicts | Real openings | Cracks | Back-to-back pairs merged | Symmetries used |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for d in res:
        s.append(f"| {d['name']} | `{d['rep']}` | {d['n_tri']} | {' × '.join(f'{x:.3f}' for x in d['size'])} | {d['area']:.3f} | "
                 f"{d['n_comp']} ({d['n_closed']}) | {d['n_boundary']} | {d['n_nonmanifold']} | {d['conflicts']} | "
                 f"{d['n_real']} | {d['n_cracks']} | {d['b2b']} | {'; '.join(d['sym']) or '—'} |")
    with open(os.path.join(out_dir, "S0_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(s) + "\n")
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
