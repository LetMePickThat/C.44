"""Point 2 of the FR review (user 3 Dec 2026): edges of non-metal faces, against the method of moments.

Reference: square plate of side checks.s3_mom_plates[band], a zero-thickness resistive sheet R_s (ohm/sq), EFIE with
the resistive boundary condition E_tan = R_s J (bempp-cl, RWG, mesh checks.s3_mom_mesh_lambda); the normalisation of
the R_s term (+1, Gram matrix of the RWG basis) checked on the plate at normal incidence (MoM sheet / MoM PEC against gamma = -1 / (1 + 2 R_s / Z0)).
Model: the same plate as two triangles of material resistive_sheet R_s; PO by the S2 engine (materials), plus the
perfect-conductor fringe times w and the double diffraction times w^2, w = rho^p (rho at normal incidence):
  current  p = 1 (S3 until 3 Dec 2026);  rho2  p = 2
Case "gfrp": the gfrp slab of the parameter file in the model, its thin-layer sheet in the MoM, R_s = j Z0 / (k t
(eps_r* - 1)) in the e^{-i omega t} convention of bempp (valid while k t sqrt(eps_r) << 1: the S band).
(A kernel weighting each face by its reflection at its own incidence, Luebbers / Burnside-Burgener heuristic, was
tried on 3 Dec 2026: no better than p = 1; removed.) Principal cut from the normal to edge-on (in the plane normal to
two edges), HH and VV, centre frequency of the band. MoM results cached in CACHE_DIR. Nothing written in out/.

  python diagnostics/sheet_edge_mom.py OUTDIR CACHE_DIR BANDS CASES       e.g. ... S,Ku 100,377  or  ... S gfrp
"""
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser.params import load                                    # noqa: E402
from ser import edges as ED, frame as F, po, materials as MT   # noqa: E402
import s3_checks as SC                                         # noqa: E402

Z0 = 376.730313668
C0 = po.C0


def mom_sheet(V, T, k, U, Hs, Vs, rs, cfac):
    """Monostatic S (n, 2, 2) of a resistive sheet (EFIE + cfac (R_s / Z0) identity); one LU for every direction."""
    import bempp_cl.api as bempp
    import scipy.linalg as sla
    grid = bempp.Grid(np.ascontiguousarray(V.T), np.ascontiguousarray(T.T.astype(np.uint32)))
    rwg = bempp.function_space(grid, "RWG", 0)
    snc = bempp.function_space(grid, "SNC", 0)
    A = bempp.operators.boundary.maxwell.electric_field(rwg, rwg, snc, k).weak_form()
    A = A.A if hasattr(A, "A") else A.to_dense()
    if rs:
        Mi = bempp.operators.boundary.sparse.identity(rwg, rwg, rwg).weak_form()     # Gram of RWG: <R_s J, f>
        Mi = Mi.A if hasattr(Mi, "A") else Mi.to_dense()
        A = A + cfac * (rs / Z0) * np.asarray(Mi.todense() if hasattr(Mi, "todense") else Mi)
    lu = sla.lu_factor(A)
    out = np.zeros((len(U), 2, 2), complex)
    for i, u in enumerate(U):
        ff = bempp.operators.far_field.maxwell.electric_field(rwg, u.reshape(3, 1), k)
        for jp, p in enumerate((Hs[i], Vs[i])):
            g = bempp.GridFunction(rwg, fun=SC._trace(bempp, np.asarray(p, float), -np.asarray(u, float), float(k)),
                                   dual_space=snc)
            sol = bempp.GridFunction(rwg, coefficients=sla.lu_solve(lu, g.projections(snc)))
            Fv = -(ff * sol)[:, 0]
            out[i, 0, jp] = Hs[i] @ Fv
            out[i, 1, jp] = Vs[i] @ Fv
    return out, rwg.global_dof_count


def cached(path, fn):
    if os.path.exists(path):
        z = np.load(path)
        return z["S"], int(z["ndof"])
    S, nd = fn()
    np.savez(path, S=S, ndof=nd)
    return S, nd


def model(P, Vp, Tp, U, Hs, Vs, f, band, mat, bands):
    """(PO, {option: PO + edges}) of the two-triangle plate of material mat at frequency f."""
    from ser.sbr_gpu import SbrEngine
    from ser.edge_gpu import EdgeEngine
    from ser.edge2_gpu import Edge2Engine
    lib = {"sheet": mat}
    names = ["sheet"]
    tri = np.zeros(len(Tp), np.int32)
    fr = np.array([f])
    lo, hi = Vp.min(0), Vp.max(0)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    eng = SbrEngine(Vp, Tp, tri_mat=tri, mat_table=lambda q: MT.tables(lib, names, q),
                    transparent=MT.transparent_flags(lib, names))
    Sb, *_ = eng.run(U, Hs, Vs, fr, po.ray_spacing(P, band), corners, int(P.get("physics.max_bounces")))
    Spo = Sb.sum(1)[:, 0]
    ed = ED.extract(Vp, Tp, float(P.get("physics.sharp_edge_deg")))
    ftop = bands[band][1] * 1e9
    seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * C0 / ftop)
    ee = EdgeEngine(Vp, Tp)
    w = MT.rho(lib["sheet"], fr)[0]
    Spec, *_ = ee.run(U, Hs, Vs, fr, seg)
    ws = {"current": w, "rho2": w * w}
    out = {kk: Spo + wk * Spec[:, 0] for kk, wk in ws.items()}
    if P.get("physics.edge_double"):
        seg2 = ED.segments(ed, float(P.get("physics.edge_pair_segment_lambda")) * C0 / ftop)
        Sdd, *_ = Edge2Engine(Vp, Tp).run(U, Hs, Vs, fr, seg2, None,
                                          float(P.get("physics.edge_pair_min_lambda")) * C0 / ftop)
        x = 0.5 * (Sdd[..., 0, 1] + Sdd[..., 1, 0])
        Sdd[..., 0, 1] = x
        Sdd[..., 1, 0] = x
        for kk in out:
            out[kk] = out[kk] + ws[kk] ** 2 * Sdd[:, 0]
    return Spo, out


def case(P, name, k):
    """(label, MoM R_s (bempp convention), model material, normal gamma of the model) of a case: a real R_s, or gfrp."""
    if name == "gfrp":
        mat = dict(MT.library(P)["gfrp"])
        er = MT._cplx(mat["eps_r"])
        rs = 1j * Z0 / (k * float(mat["thickness_m"]) * (np.conj(er) - 1))
        lab = (f"gfrp slab {1e3 * float(mat['thickness_m']):g} mm, eps {er.real:g} {er.imag:+g}j; MoM thin-layer sheet "
               f"R_s = {rs.real:.1f} {rs.imag:+.1f}j ohm (k t sqrt(eps) = {k * float(mat['thickness_m']) * abs(er) ** 0.5:.2f})")
    else:
        rs = float(name)
        mat = {"type": "resistive_sheet", "rs_ohm_sq": rs}
        lab = f"R_s = {rs:g} ohm/sq"
    f_hz = k * C0 / (2 * np.pi)
    g = MT.reflection(mat, f_hz, np.array([1.0]))[0][0]
    tt = MT.transmission(mat, f_hz, np.array([1.0]))[0][0]
    return lab, rs, mat, g, tt


def main(outdir, cache, bands_, cases):
    P = load()
    B = F.basis(P)
    bands = P.bands()
    plates = P.get("checks.s3_mom_plates")
    hm = float(P.get("checks.s3_mom_mesh_lambda"))
    ang = np.arange(0.0, 90.0 + 1e-9, 2.5)
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    db = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
    opts_ = ("current", "rho2")
    L = ["# Edges of transparent sheets: PO + edges against the method of moments (point 2, 3 Dec 2026)", "",
         "Square plate, principal cut from the normal (0 deg) to edge-on (90 deg), centre frequency. Edges: PEC fringe x w, "
         "double diffraction x w^2; current: w = rho (normal incidence), rho2: w = rho^2. Gap = model - MoM (dB); points "
         "more than 40 dB below the MoM maximum of the cut, the specular lobe and edge-on left out of the statistics.", ""]
    summ = []
    for band in bands_:
        a = float(plates[band])
        f = 0.5 * (bands[band][0] + bands[band][1]) * 1e9
        lam = C0 / f
        k = 2 * np.pi / lam
        U, Hs, Vs = (x.reshape(-1, 3) for x in F.obj_vectors(B, ang, np.zeros_like(ang)))
        Vm, Tm = SC.plate_mesh(a, hm * lam)
        Vm = F.from_legacy(B, Vm)
        Vp, Tp = SC.plate_mesh(a, a)
        Vp = F.from_legacy(B, Vp)
        t0 = time.perf_counter()
        # normalisation of the R_s term (+1 times the Gram matrix of RWG, found on 3 Dec 2026 among 1, -1, j, -j):
        # normal incidence, R_s = Z0 / 2 (gamma = -0.5)
        Spec0, nd = cached(os.path.join(cache, f"pec_{band}_n.npz"),
                           lambda: mom_sheet(Vm, Tm, k, U[:1], Hs[:1], Vs[:1], 0.0, 0))
        Sx, _ = cached(os.path.join(cache, f"cal_{band}_1.0.npz"),
                       lambda: mom_sheet(Vm, Tm, k, U[:1], Hs[:1], Vs[:1], Z0 / 2, 1.0))
        ratio = Sx[0, 0, 0] / Spec0[0, 0, 0]
        L += [f"## {band}: plate {a} m ({a / lam:.2f} lambda) at {f / 1e9:.3f} GHz, MoM {nd} unknowns; check of the R_s "
              f"term at normal incidence, R_s = Z0 / 2: MoM sheet / MoM PEC = {ratio:.3f} (sheet theory 0.500)", ""]
        for cname in cases:
            lab, rs, mat, g, tt = case(P, cname, k)
            tag = cname if cname == "gfrp" else f"{float(cname):g}"
            Sm, nd = cached(os.path.join(cache, f"sheet_{band}_{tag}.npz"),
                            lambda rs=rs: mom_sheet(Vm, Tm, k, U, Hs, Vs, rs, 1.0))
            Spo, opts = model(P, Vp, Tp, U, Hs, Vs, f, band, mat, bands)
            L += [f"### {lab}: model normal |gamma|^2 {20 * np.log10(abs(g)):.1f} dB, |T|^2 {20 * np.log10(max(abs(tt), 1e-15)):.1f} dB; "
                  f"MoM sheet / MoM PEC at normal incidence {Sm[0, 0, 0] / Spec0[0, 0, 0]:.3f} (model gamma / -1: "
                  f"{-g:.3f}); {time.perf_counter() - t0:.0f} s", "",
                  "| Angle | Pol | MoM | PO | " + " | ".join(opts_) + " |", "|---|---|---|---|" + "---|" * len(opts_)]
            for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1))):
                dm = db(Sm[:, i, j])
                cols = {kk: db(v[:, i, j]) for kk, v in opts.items()}
                dp = db(Spo[:, i, j])
                for q, th in enumerate(ang):
                    L.append(f"| {th:g} | {pol} | {dm[q]:.1f} | {dp[q] - dm[q]:+.1f} | " +
                             " | ".join(f"{cols[kk][q] - dm[q]:+.1f}" for kk in opts_) + " |")
                use = (dm >= dm.max() - 40) & (ang > np.degrees(np.arcsin(min(1.0, lam / (2 * a))))) & (ang < 89)
                st = {kk: (np.median(np.abs(cols[kk][use] - dm[use])), np.max(np.abs(cols[kk][use] - dm[use])))
                      for kk in cols}
                st["PO"] = (np.median(np.abs(dp[use] - dm[use])), np.max(np.abs(dp[use] - dm[use])))
                summ.append((band, tag, pol, st))
            L.append("")
    L += ["## Summary (off the specular lobe, edge-on left out: median / max |gap| in dB)", "",
          "| Band | Case | Pol | PO | " + " | ".join(opts_) + " |", "|---|---|---|---|" + "---|" * len(opts_)]
    for band, tag, pol, st in summ:
        L.append(f"| {band} | {tag} | {pol} | " + " | ".join(f"{st[kk][0]:.2f} / {st[kk][1]:.1f}"
                                                          for kk in ("PO",) + opts_) + " |")
    with open(os.path.join(outdir, "sheet_edge_mom.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L) + "\n")
    print("\n".join(L[-(len(summ) + 3):]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(","))
