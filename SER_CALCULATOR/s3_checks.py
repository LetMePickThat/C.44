#!/usr/bin/env python3
"""S3 checks -- PO + edges against the method of moments (Bempp-cl, EFIE, RWG / SNC), at the band centres.

  0. the method of moments itself against the Mie series (PEC sphere, ka ~ 1.5): normalisation sigma = 4 pi |F|^2
  (shapes written in the convention of 30 Nov 2026 -- nose +Y, el 90 +X, az 90 +Z -- and turned onto the current OBJ frame by ser.frame.from_legacy: the aspects, hence the closed forms, are unchanged)
  1. square PEC plate (side checks.s3_mom_plates per band, normal +Y = the nose), cut from the normal (az 0) to
     edge-on (az 90, toward +Z) in the plane normal to two of its edges, HH and VV: gap of PO (S2 engine) and of
     PO + edges (S3 engine) to the method of moments; criteria checks.s3_tol_specular_db within the specular lobe
     (main lobe, |angle| <= asin(lambda / 2 L), its first null) and checks.s3_tol_off_db outside, points deeper than checks.s3_null_db below the
     reference maximum left out. Closed forms recalled: 4 pi A^2 / lambda^2 at the normal; edge-on, one edge
     L^2 / pi for E along the edge in the plate plane (VV here; HH vanishes edge-on), the two edges interfering.
  2. diamond PEC plate (review of 3 Dec 2026: the edge term alone, as on the swept edges of the F-117A): side
     checks.s3_mom_plates, edges swept by checks.s3_diamond_sweep_deg, cut in the plate plane from the nose
     (checks.s3_diamond_angles_deg); the field in the plate plane (HH here) gives the edge-normal returns, PO is zero;
     criteria in each edge lobe (HH): core (half-power) <= checks.s3_diamond_tol_db, flanks within
     checks.s3_lobe_flank_db of the lobe peak <= checks.s3_lobe_flank_tol_db; elsewhere (nulls, corners, tips) documented.
  3. second shapes for the traveling waves (framing of 3 Dec 2026, point 3: judged on another shape than the 67.5 deg
     diamond): diamond swept checks.s3_tw_diamond_sweep_deg and isosceles triangle of apex checks.s3_tw_triangle_apex_deg
     (apex on the nose, equal sides checks.s3_mom_plates), same cut and criterion as item 2; median gap near the tips
     (within checks.s3_tw_tip_zone_deg of the nose and of the tail, edge lobes left out) documented.

Output: <tool.out_dir>/_common/S3/checks.md; exit code 1 if a criterion fails. Run only with the user's OK.

  python s3_checks.py              every item -> checks.md
  python s3_checks.py --tw-only    item 3 only -> checks_tw.md
  python s3_checks.py --tw-only --bands X     item 3, band X only -> checks_tw_X.md (each MoM cached as soon as done)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, edges as ED, frame as F, po      # noqa: E402
from ser.params import load                                    # noqa: E402
from ser.progress import Progress                              # noqa: E402

C0 = po.C0


def plate_mesh(a: float, h: float):
    n = max(2, int(np.ceil(a / h)))
    x = np.linspace(-a / 2, a / 2, n + 1)
    X, Z = np.meshgrid(x, x, indexing="ij")
    V = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1)
    idx = np.arange(V.shape[0]).reshape(n + 1, n + 1)
    T = []
    for i in range(n):
        for j in range(n):
            p, q, r, s = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
            T += [(p, q, r), (p, r, s)]
    return V, np.array(T)


def diamond_mesh(a: float, h: float, sweep_deg: float):
    """Diamond of side a in the legacy plane x = 0 (normal +X = el 90), long diagonal on +Y (the nose), edges swept by
    sweep_deg (the nose half-angle is 90 - sweep): the affine image of an n x n square grid."""
    half = np.radians(90.0 - sweep_deg)
    L, W = a * np.cos(half), a * np.sin(half)
    n = max(1, int(np.ceil(a / h)))
    s = np.linspace(0, 1, n + 1)
    S_, T_ = np.meshgrid(s, s, indexing="ij")
    lf, nose, tail = np.array([0, 0, -W]), np.array([0, L, 0]), np.array([0, -L, 0])
    V = lf + S_.ravel()[:, None] * (nose - lf) + T_.ravel()[:, None] * (tail - lf)
    idx = np.arange(V.shape[0]).reshape(n + 1, n + 1)
    T = []
    for i in range(n):
        for j in range(n):
            a0, b0, c0, d0 = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
            T += [[a0, b0, c0], [a0, c0, d0]]
    return V, np.array(T)


def triangle_mesh(a: float, h: float, apex_deg: float):
    """Isosceles triangle of equal sides a and apex angle apex_deg in the legacy plane x = 0 (normal +X = el 90), apex
    on +Y (the nose), centroid at 0: a subdivided triangle grid of n = a / h steps per side."""
    half = np.radians(apex_deg / 2)
    H, Wb = a * np.cos(half), a * np.sin(half)
    A = np.array([0, 2 * H / 3, 0])
    Bc, Cc = np.array([0, -H / 3, Wb]), np.array([0, -H / 3, -Wb])
    n = max(1, int(np.ceil(a / h)))
    idx, V = {}, []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            idx[i, j] = len(V)
            V.append(A + i / n * (Bc - A) + j / n * (Cc - A))
    T = []
    for i in range(n):
        for j in range(n - i):
            T.append([idx[i, j], idx[i + 1, j], idx[i, j + 1]])
            if i + j + 1 < n:
                T.append([idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]])
    return np.array(V), np.array(T)


def po_edges(P, Vp, Tp, U, Hs, Vs, f, band, bands):
    """PO (S2 engine) and PO + edges (S3 engines: edges, double diffraction) of a plate at one frequency."""
    from ser.sbr_gpu import SbrEngine
    from ser.edge_gpu import EdgeEngine
    lo, hi = Vp.min(0), Vp.max(0)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    d = po.ray_spacing(P, band)
    Sb, *_ = SbrEngine(Vp, Tp).run(U, Hs, Vs, np.array([f]), d, corners, int(P.get("physics.max_bounces")))
    Spo = Sb.sum(1)[:, 0]
    ed = ED.extract(Vp, Tp, float(P.get("physics.sharp_edge_deg")))
    seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * C0 / (bands[band][1] * 1e9))
    Se, *_ = EdgeEngine(Vp, Tp).run(U, Hs, Vs, np.array([f]), seg)
    Spe = Spo + Se[:, 0]
    if P.get("physics.edge_double"):
        from ser.edge2_gpu import Edge2Engine
        seg2 = ED.segments(ed, float(P.get("physics.edge_pair_segment_lambda")) * C0 / (bands[band][1] * 1e9))
        Sdd, _, npair, _ = Edge2Engine(Vp, Tp).run(U, Hs, Vs, np.array([f]), seg2, None,
                                                   float(P.get("physics.edge_pair_min_lambda")) * C0 / (bands[band][1] * 1e9))
        x = 0.5 * (Sdd[..., 0, 1] + Sdd[..., 1, 0])
        Sdd[..., 0, 1] = x
        Sdd[..., 1, 0] = x
        Spe = Spe + Sdd[:, 0]
    return Spo, Spe


def mom_cached(path, key, V, T, k, U, Hs, Vs):
    if os.path.exists(path) and np.array_equal(np.load(path)["key"], key):
        zc = np.load(path)
        return zc["S"], int(zc["ndof"])
    part = path[:-4] + "_part.npz"            # directions done so far (user 3 Dec 2026: save as often as possible)
    Sm, ndof = mom_cut(V, T, k, U, Hs, Vs, part, key)
    np.savez(path, key=key, S=Sm, ndof=ndof)
    if os.path.exists(part):
        os.remove(part)
    return Sm, ndof


def _trace(bempp, p, d, k):
    """Tangential trace n x ... of the incident plane wave p exp(j k d.x) (numba callable, constants closed over)."""
    @bempp.complex_callable
    def tt(x, n, domain_index, result):
        result[:] = np.cross(p * np.exp(1j * k * np.dot(x, d)), n)
    return tt


PART_EVERY = 5          # directions between two saves of a partial MoM cut


def mom_cut(V, T, k, U, Hs, Vs, part=None, key=None):
    """Monostatic S (n, 2, 2) of a PEC surface by the EFIE, one LU for every direction and polarisation. part: a file
    where the directions done are saved every PART_EVERY directions, read back at the start (same key) so that a
    stopped run resumes after its last save (the matrix and its LU are rebuilt)."""
    import bempp_cl.api as bempp
    import scipy.linalg as sla
    grid = bempp.Grid(np.ascontiguousarray(V.T), np.ascontiguousarray(T.T.astype(np.uint32)))
    rwg = bempp.function_space(grid, "RWG", 0)
    snc = bempp.function_space(grid, "SNC", 0)
    A = bempp.operators.boundary.maxwell.electric_field(rwg, rwg, snc, k).weak_form()
    A = A.A if hasattr(A, "A") else A.to_dense()
    lu = sla.lu_factor(A)
    out = np.zeros((len(U), 2, 2), complex)
    done = 0
    if part and os.path.exists(part):
        zp = np.load(part)
        if np.array_equal(zp["key"], key) and zp["S"].shape == out.shape:
            done = int(zp["done"])
            out[:done] = zp["S"][:done]
            print(f"  method of moments: resumed at direction {done + 1} / {len(U)} ({os.path.basename(part)})", flush=True)
    for i, u in enumerate(U):
        if i < done:
            continue
        ff = bempp.operators.far_field.maxwell.electric_field(rwg, u.reshape(3, 1), k)
        for jp, p in enumerate((Hs[i], Vs[i])):
            g = bempp.GridFunction(rwg, fun=_trace(bempp, np.asarray(p, float), -np.asarray(u, float), float(k)),
                                   dual_space=snc)
            sol = bempp.GridFunction(rwg, coefficients=sla.lu_solve(lu, g.projections(snc)))
            Fv = -(ff * sol)[:, 0]
            out[i, 0, jp] = Hs[i] @ Fv
            out[i, 1, jp] = Vs[i] @ Fv
        if part and ((i + 1) % PART_EVERY == 0 or i + 1 == len(U)):
            np.savez(part, key=key, S=out, done=i + 1)
    return out, rwg.global_dof_count


def mie_check(k):
    import bempp_cl.api as bempp
    from scipy.special import spherical_jn as jn, spherical_yn as yn
    import s1_checks
    a = 1.5 / k
    Vv, Tt, _, _ = s1_checks.sphere(a, 3)
    u = np.array([[0.0, 0.0, 1.0]])
    S, _ = mom_cut(Vv, Tt, k, u, np.array([[1.0, 0, 0]]), np.array([[0, 1.0, 0]]))
    x, s = k * a, 0
    for n in range(1, 40):
        j, y = jn(n, x), yn(n, x)
        h = j + 1j * y
        dj, dh = jn(n, x, True), jn(n, x, True) + 1j * yn(n, x, True)
        s += (-1) ** n * (2 * n + 1) * (j / h - (j + x * dj) / (h + x * dh))
    mie = (2 * np.pi / k) ** 2 / (4 * np.pi) * abs(s) ** 2
    return 10 * np.log10(4 * np.pi * abs(S[0, 0, 0]) ** 2 / mie)


def main(argv=()):
    P = load()
    tw_only = "--tw-only" in argv
    only = None                     # --bands C,X: those bands only (item 3, one process per band; user 3 Dec 2026)
    for q, x in enumerate(argv):
        if x == "--bands" and q + 1 < len(argv):
            only = [b.strip() for b in argv[q + 1].split(",") if b.strip()]
    tol_s = float(P.get("checks.s3_tol_specular_db"))
    amax, tol_med, tol_o = (float(P.get(k)) for k in ("checks.s3_off_max_angle_deg", "checks.s3_off_median_db",
                                                       "checks.s3_off_max_db"))
    null = float(P.get("checks.s3_null_db"))
    a0, a1, da = P.get("checks.s3_angles_deg")
    ang = np.arange(a0, a1 + 1e-9, da)
    out_dir = os.path.join(P.path_of("tool.out_dir"), "_common", "S3")     # ser/outpaths.py: COMMON
    os.makedirs(out_dir, exist_ok=True)
    bands = P.bands()
    if only:
        bad = [b for b in only if b not in bands]
        if bad or not tw_only:
            raise SystemExit(f"--bands: unknown band {', '.join(bad)}" if bad else "--bands goes with --tw-only")
        bands = {b: bands[b] for b in bands if b in only}
    plates = P.get("checks.s3_mom_plates")
    missing = [b for b in bands if b not in plates]
    if missing:
        raise ValueError(f"{P.path}: checks.s3_mom_plates has no plate side for {', '.join(missing)}")
    sweep, tol_d = float(P.get("checks.s3_diamond_sweep_deg")), float(P.get("checks.s3_diamond_tol_db"))
    d0, d1, dd_ = P.get("checks.s3_diamond_angles_deg")
    ang_d = np.arange(d0, d1 + 1e-9, dd_)
    sweep2, apex = float(P.get("checks.s3_tw_diamond_sweep_deg")), float(P.get("checks.s3_tw_triangle_apex_deg"))
    pr = Progress(4 * len(bands) if tw_only else 1 + 8 * len(bands), os.path.join(out_dir, "progress_checks.txt"))
    B = F.basis(P)
    fc = {b: 0.5 * (lo + hi) * 1e9 for b, (lo, hi) in bands.items()}
    if tw_only:                 # item 3 alone (3 Dec 2026: the other items unchanged, their report kept in checks.md)
        r = ["# S3 checks, item 3 -- second shapes for the traveling waves, PO + edges against the method of moments", "",
             f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; edge method {P.get('physics.edge_method')}, "
             f"double diffraction {P.get('physics.edge_double')}; criteria (HH): edge-lobe cores {tol_d} dB, flanks "
             f"within {P.get('checks.s3_lobe_flank_db')} dB of the lobe peak {P.get('checks.s3_lobe_flank_tol_db')} dB; "
             f"points below reference max {null:+.0f} dB left out.", ""]
        ok = True
        for band in bands:
            a = float(plates[band])
            ok = diamond(P, r, pr, out_dir, B, band, a, fc[band], sweep2, tol_d, ang_d, null, bands, f"diamond{sweep2:g}") and ok
            ok = triangle(P, r, pr, out_dir, B, band, a, fc[band], apex, tol_d, ang_d, null, bands) and ok
        r += [f"All criteria met: {'yes' if ok else '**no**'}."]
        rep_name = "checks_tw.md" if not only else f"checks_tw_{'_'.join(bands)}.md"
        with open(os.path.join(out_dir, rep_name), "w", encoding="utf-8") as fh:
            fh.write("\n".join(r) + "\n")
        pr.done()
        return 0 if ok else 1
    r = ["# S3 checks -- PO + edges against the method of moments", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; edge method {P.get('physics.edge_method')}, double diffraction {P.get('physics.edge_double')}; "
         f"criteria: {tol_s} dB in the specular lobe; outside it up to {amax:.0f} deg from the normal, median <= {tol_med} dB and "
         f"max <= {tol_o} dB; beyond {amax:.0f} deg (grazing) documented only; points below reference max {null:+.0f} dB left out.", ""]
    pr.step("method of moments against Mie (PEC sphere, ka = 1.5, S band center)")
    gap_mie = mie_check(2 * np.pi * fc[list(bands)[0]] / C0)
    r += [f"Method of moments against the Mie series (PEC sphere, ka = 1.5): {gap_mie:+.3f} dB.", ""]
    ok = abs(gap_mie) < 0.2
    for band in bands:
        f = fc[band]
        lam = C0 / f
        k = 2 * np.pi / lam
        a = float(plates[band])
        U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, ang, np.zeros_like(ang)))
        pr.step(f"{band}: method of moments, plate {a} m at {f / 1e9:.3f} GHz")
        Vm, Tm = plate_mesh(a, float(P.get("checks.s3_mom_mesh_lambda")) * lam)
        Vm = F.from_legacy(B, Vm)
        t0 = time.perf_counter()
        key = np.array([a, f, float(P.get("checks.s3_mom_mesh_lambda"))] + list(ang))
        Sm, ndof = mom_cached(os.path.join(out_dir, f"mom_cache_{band}.npz"), key, Vm, Tm, k, U, Hs, Vs)
        tm = time.perf_counter() - t0
        pr.step(f"{band}: PO and PO + edges")
        Vp, Tp = plate_mesh(a, a)                                  # two triangles: PO is exact on a flat plate
        Vp = F.from_legacy(B, Vp)
        Spo, Spe = po_edges(P, Vp, Tp, U, Hs, Vs, f, band, bands)
        spec = np.degrees(np.arcsin(min(1.0, lam / (2 * a))))     # main specular lobe: up to its first null
        r += [f"## {band}: plate {a} m ({a / lam:.2f} lambda) at {f / 1e9:.3f} GHz; method of moments {ndof} unknowns "
              f"({tm:.0f} s); specular lobe |angle| <= {spec:.1f} deg", "",
              f"Closed forms: normal 4 pi A^2 / lambda^2 = {10 * np.log10(4 * np.pi * a ** 4 / lam ** 2):.2f} dBsm; "
              f"edge-on, one edge L^2 / pi = {10 * np.log10(a * a / np.pi):.2f} dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: "
              f"0 to {10 * np.log10(4 * a * a / np.pi):.2f} dBsm).", "",
              "| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |",
              "|---|---|---|---|---|---|---|---|"]
        summary = []
        for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1))):
            offg = []
            dm = 10 * np.log10(np.maximum(4 * np.pi * np.abs(Sm[:, i, j]) ** 2, 1e-30))
            dp = 10 * np.log10(np.maximum(4 * np.pi * np.abs(Spo[:, i, j]) ** 2, 1e-30))
            de = 10 * np.log10(np.maximum(4 * np.pi * np.abs(Spe[:, i, j]) ** 2, 1e-30))
            for q, th in enumerate(ang):
                used = dm[q] >= dm.max() + null
                g = abs(de[q] - dm[q])
                if not used:
                    crit = "null, left out"
                elif th <= spec:
                    good = g <= tol_s
                    ok = ok and good
                    crit = f"specular, <= {tol_s:g} dB: " + ("yes" if good else "**no**")
                elif th <= amax:
                    good = g <= tol_o
                    ok = ok and good
                    offg.append(g)
                    crit = f"off, <= {tol_o:g} dB: " + ("yes" if good else "**no**")
                else:
                    crit = "grazing, documented"
                r.append(f"| {th:.0f} | {pol} | {dm[q]:.2f} | {dp[q]:.2f} | {dp[q] - dm[q]:+.2f} | {de[q]:.2f} | "
                         f"{de[q] - dm[q]:+.2f} | {crit} |")
            med = float(np.median(offg)) if offg else 0.0
            ok = ok and med <= tol_med
            summary.append(f"{pol}: median off-specular gap {med:.2f} dB (<= {tol_med:g}: {'yes' if med <= tol_med else '**no**'})")
            r.append("")
        r += ["; ".join(summary) + ".", ""]
        ok = diamond(P, r, pr, out_dir, B, band, a, f, sweep, tol_d, ang_d, null, bands) and ok
        ok = diamond(P, r, pr, out_dir, B, band, a, f, sweep2, tol_d, ang_d, null, bands, f"diamond{sweep2:g}") and ok
        ok = triangle(P, r, pr, out_dir, B, band, a, f, apex, tol_d, ang_d, null, bands) and ok
    r += [f"All criteria met: {'yes' if ok else '**no**'}."]
    with open(os.path.join(out_dir, "checks.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    pr.done()
    return 0 if ok else 1


def diamond(P, r, pr, out_dir, B, band, a, f, sweep, tol, ang, null, bands, cache="diamond") -> bool:
    """Item 2 of the docstring: the diamond plate in its own plane; appends its table to r, returns the criterion."""
    lam = C0 / f
    title = (f"diamond plate, side {a} m ({a / lam:.2f} lambda), edges swept {sweep:g} deg, at {f / 1e9:.3f} GHz")
    mesh = lambda h: diamond_mesh(a, h, sweep)
    normals = ((sweep, a), (180.0 - sweep, a))  # (normal from the nose in deg, edge length): the edges make 90 - sweep with the nose axis
    return plate_in_plane(P, r, pr, out_dir, B, band, a, f, tol, ang, null, bands, title, mesh, normals,
                          np.array([a, f, sweep, float(P.get("checks.s3_mom_mesh_lambda"))] + list(ang)), cache)


def triangle(P, r, pr, out_dir, B, band, a, f, apex, tol, ang, null, bands) -> bool:
    """Item 3: isosceles triangle, apex on the nose, in its own plane."""
    lam = C0 / f
    title = f"triangle plate, equal sides {a} m ({a / lam:.2f} lambda), apex {apex:g} deg on the nose, at {f / 1e9:.3f} GHz"
    mesh = lambda h: triangle_mesh(a, h, apex)
    normals = ((90.0 - apex / 2, a), (180.0, 2 * a * np.sin(np.radians(apex / 2))))   # an equal side (in the cut's half plane), the base
    return plate_in_plane(P, r, pr, out_dir, B, band, a, f, tol, ang, null, bands, title, mesh, normals,
                          np.array([a, f, -apex, float(P.get("checks.s3_mom_mesh_lambda"))] + list(ang)), "triangle")


HALF_POWER_X = 1.392      # sin x / x = 1 / sqrt 2: the half-power point of an edge lobe, k L sin(d) = 1.392


def plate_in_plane(P, r, pr, out_dir, B, band, a, f, tol, ang, null, bands, title, mesh, normals, key, cache) -> bool:
    """A flat PEC plate cut in its own plane from the nose (items 2 and 3): MoM (cached in mom_cache_<cache>_<band>.npz)
    against PO + edges, HH. Two criteria per edge lobe (user 3 Dec 2026): (1) core, within the half-power half-width
    asin(1.392 lambda / (2 pi L)) of the edge normal, |gap| <= tol; (2) flanks, within the first-null half-width
    asin(lambda / (2 L)) and no more than checks.s3_lobe_flank_db below the lobe peak (MoM), |gap| <=
    checks.s3_lobe_flank_tol_db. Deeper flanks, nulls, VV and the rest of the cut documented; median gap near the tips
    (outside the edge lobes) documented."""
    lam = C0 / f
    k = 2 * np.pi / lam
    U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, ang, np.zeros_like(ang)))
    pr.step(f"{band}: method of moments, {title}")
    Vm, Tm = mesh(float(P.get("checks.s3_mom_mesh_lambda")) * lam)
    t0 = time.perf_counter()
    Sm, ndof = mom_cached(os.path.join(out_dir, f"mom_cache_{cache}_{band}.npz"), key, F.from_legacy(B, Vm), Tm, k, U, Hs, Vs)
    tm = time.perf_counter() - t0
    pr.step(f"{band}: {cache}, PO and PO + edges")
    Vp, Tp = mesh(a)                                               # coarse: PO is exact on a flat plate
    Spo, Spe = po_edges(P, F.from_legacy(B, Vp), Tp, U, Hs, Vs, f, band, bands)
    fl_db, fl_tol = float(P.get("checks.s3_lobe_flank_db")), float(P.get("checks.s3_lobe_flank_tol_db"))
    tipz = float(P.get("checks.s3_tw_tip_zone_deg"))
    lob = [(nn, L, np.degrees(np.arcsin(min(1.0, HALF_POWER_X * lam / (2 * np.pi * L)))),
            np.degrees(np.arcsin(min(1.0, lam / (2 * L))))) for nn, L in normals]      # (normal, length, core, null)
    r += [f"## {band}: {title}; method of moments {ndof} unknowns ({tm:.0f} s); cut in the plate plane from the nose; "
          "edge lobes " + ", ".join(f"{nn:g} deg (L {L:.3g} m, core +-{c:.2f}, null +-{z:.1f})" for nn, L, c, z in lob), "",
          f"Closed form at an edge normal, one edge of length L, E along it: L^2 / pi ({10 * np.log10(a * a / np.pi):.2f} dBsm for "
          f"L = {a} m). HH: E in the plate plane (the edge returns); VV: E normal to the plate (vanishes, documented). PO is "
          f"zero in the plate plane. Criteria (HH): core <= {tol:g} dB; flanks within {fl_db:g} dB of the lobe peak <= {fl_tol:g} dB.", "",
          "| Angle from nose (deg) | Pol | MoM (dBsm) | PO + edges (dBsm) | Gap (dB) | Criterion |", "|---|---|---|---|---|---|"]
    ok_c, ok_f, gc, gf, tips = True, True, [], [], []
    for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1))):
        dm = 10 * np.log10(np.maximum(4 * np.pi * np.abs(Sm[:, i, j]) ** 2, 1e-30))
        de = 10 * np.log10(np.maximum(4 * np.pi * np.abs(Spe[:, i, j]) ** 2, 1e-30))
        peak = [dm[np.abs(ang - nn) <= z].max() if (np.abs(ang - nn) <= z).any() else -np.inf for nn, L, c, z in lob]
        for q, th in enumerate(ang):
            g = de[q] - dm[q]
            m = int(np.argmin([abs(th - nn) for nn, L, c, z in lob]))
            dist, core, zero = abs(th - lob[m][0]), lob[m][2], lob[m][3]
            crit = "documented"
            if pol == "HH" and dist <= zero and dm[q] >= dm.max() + null:
                if dist <= core:
                    good = abs(g) <= tol
                    ok_c, crit = ok_c and good, f"lobe core, <= {tol:g} dB: " + ("yes" if good else "**no**")
                    gc.append(abs(g))
                elif dm[q] >= peak[m] - fl_db:
                    good = abs(g) <= fl_tol
                    ok_f, crit = ok_f and good, f"lobe flank, <= {fl_tol:g} dB: " + ("yes" if good else "**no**")
                    gf.append(abs(g))
            if pol == "HH" and (th <= tipz or th >= 180.0 - tipz) and dist > zero:
                tips.append(abs(g))
            r.append(f"| {th:.0f} | {pol} | {dm[q]:.2f} | {de[q]:.2f} | {g:+.2f} | {crit} |")
        r.append("")
    mx = lambda v: f"{max(v):.2f}" if v else "nan"
    r += [f"{cache} {band}: largest HH gap in the lobe cores {mx(gc)} dB (<= {tol:g}: {'yes' if ok_c else '**no**'}), on the "
          f"flanks {mx(gf)} dB (<= {fl_tol:g}: {'yes' if ok_f else '**no**'}); median HH gap within {tipz:g} deg of the tips "
          f"(documented) {np.median(tips) if tips else float('nan'):.2f} dB.", ""]
    return ok_c and ok_f


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
