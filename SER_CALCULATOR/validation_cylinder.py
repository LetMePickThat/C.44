#!/usr/bin/env python3
"""VALIDATION_CYLINDER -- the cylinder of the MathWorks rcscylinder example, in the layout of its figure
(https://www.mathworks.com/help/radar/ref/rcscylinder.html, "Circular Cylinder RCS as Function of Elevation":
r = 0.125 m, height 1 m, 3.5 GHz, az 0, el -90:0.5:90, RCS in dBsm, -50 to +10 dB) (user, 1 Dec 2026).

The model CYL_D25_L100 (same cylinder, axis = nose +Z) is computed by the normal pipeline in the radar bands (no
3.5 GHz band: the pattern scales with lambda, level of the broadside peak 1 / lambda, lobes lambda / h, end caps
1 / lambda^2). MathWorks' elevation is measured from the plane normal to the axis: el_MW = 90 deg - (angle from the
nose), the cut lies in a plane containing the axis (here az 0 / 180, nose and +Y OBJ; any such plane for a circular
cylinder). Curves: HH and VV (MathWorks gives no polarisation; our total = HH + VV + HV + VH would be ~ 3 dB above)
at the band centre (one frequency, as MathWorks), single bounce (S1, PO) and bounces + edges (S3); closed form for
reference: PO of the curved side, k r h^2 cos(psi) sinc^2(k h sin psi) (psi from broadside), plus PO of the two flat
end discs, (4 pi A^2 / lambda^2) cos^2(t) [2 J1(x) / x]^2, x = 2 k r sin t (t from the disc normal), added in power.

Writes <tool.out_dir>/_common/validation/<model>_rcscylinder_<band>.png and <model>_rcscylinder.md.

  python validation_cylinder.py [MODEL] [--icons] (default CYL_D25_L100; --icons: a copy <...>_icons.png with the
                                                  cylinder at its orientation under each elevation tick, nothing else)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import frame as F                        # noqa: E402
from ser.params import load                       # noqa: E402
from ser import outpaths as OP                    # noqa: E402

C = 299792458.0                                   # r and h read from the model's mesh (CYL_D25_L100: the MathWorks one)


def cut(P, z):
    """Grid points of the half-plane az 0 / 180 on the +Y side: (el_MW in deg, sorted indices (i_el, j_az))."""
    B = F.basis(P)
    nose = np.asarray(F.obj_vectors(B, 0.0, 0.0)[0], float)
    az, el = z["az_deg"], z["el_deg"]
    pts = []
    for a in (0.0, 180.0):
        j = int(np.argmin(np.abs(np.mod(az - a + 180.0, 360.0) - 180.0)))
        for i in np.flatnonzero(el >= 0.0):
            u = np.asarray(F.obj_vectors(B, az[j], el[i])[0], float)
            th = np.degrees(np.arccos(np.clip(u @ nose, -1.0, 1.0)))
            pts.append((90.0 - th, i, j))
    pts.sort()
    e = np.array([p[0] for p in pts])
    keep = np.r_[True, np.diff(e) > 1e-6]        # the pole el 90 belongs to both azimuths
    return e[keep], [(p[1], p[2]) for p, k in zip(pts, keep) if k]


def closed_form(el_mw_deg, f_hz, R_M, H_M):
    from scipy.special import j1
    lam = C / f_hz
    k = 2 * np.pi / lam
    psi = np.radians(el_mw_deg)                   # from broadside
    x = k * H_M * np.sin(psi)
    side = k * R_M * H_M ** 2 * np.cos(psi) * np.sinc(x / np.pi) ** 2
    t = np.radians(90.0 - np.abs(el_mw_deg))      # from the normal of the disc facing the radar
    xd = 2 * k * R_M * np.sin(t)
    a = np.pi * R_M ** 2
    jinc = np.where(np.abs(xd) < 1e-9, 1.0, 2 * j1(xd) / np.where(np.abs(xd) < 1e-9, 1.0, xd))
    caps = 4 * np.pi * a ** 2 / lam ** 2 * np.cos(t) ** 2 * jinc ** 2
    return side + caps, k * R_M * H_M ** 2, 4 * np.pi * a ** 2 / lam ** 2


def draw_icons(fig, ax, ticks, r_m, h_m) -> None:
    """Under each elevation tick, the cylinder as the radar sees it (user, 1 Dec 2026): the radar is below the icon
    (grey arrow), the cylinder is drawn in the cut plane, its nose end (+Z) in red; at el_MW the angle between the
    axis and the direction to the radar is 90 deg - el_MW (+90: nose toward the radar, 0: broadside, -90: tail)."""
    from matplotlib.patches import FancyArrow, Polygon
    fig.canvas.draw()
    size = 0.052                                             # icon side, share of the figure width
    W, H = fig.get_size_inches()
    hs = size * W / H                                       # the same side in figure-height units
    lab_bottom = min(t.get_window_extent().y0 for t in ax.get_xticklabels()) / fig.bbox.height
    for el in ticks:
        x = fig.transFigure.inverted().transform(ax.transData.transform((el, ax.get_ylim()[0])))[0]
        ia = fig.add_axes([x - size / 2, lab_bottom - hs - 0.006, size, hs])
        ia.set_xlim(-1, 1)
        ia.set_ylim(-1, 1)
        ia.set_aspect("equal")
        ia.axis("off")
        a = np.radians(-el)                                  # the nose direction in the icon (down = toward the radar)
        u = np.array([np.cos(a), np.sin(a)])
        n = np.array([-u[1], u[0]])
        L = 0.62
        R = max(0.07, L * r_m / h_m)                         # radius at the model's proportions (kept visible)
        c = np.array([0.0, 0.18])
        q = [c - L * u - R * n, c + L * u - R * n, c + L * u + R * n, c - L * u + R * n]
        ia.add_patch(Polygon(q, closed=True, fc="0.72", ec="0.25", lw=0.8))
        nq = [c + 0.78 * L * u - R * n, c + L * u - R * n, c + L * u + R * n, c + 0.78 * L * u + R * n]
        ia.add_patch(Polygon(nq, closed=True, fc="tab:red", ec="0.25", lw=0.8))      # nose end
        ia.add_patch(FancyArrow(0.0, -1.0, 0.0, 0.32, width=0.05, head_width=0.2, head_length=0.14,
                                length_includes_head=True, color="0.45", lw=0))     # from the radar (below)


def main(argv):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ser.fonts import use_in_matplotlib
    P = load()
    use_in_matplotlib(P)
    icons = "--icons" in argv                               # a copy of the figure with the cylinder under each tick
    argv = [a for a in argv if a != "--icons"]
    name = argv[0] if argv else "CYL_D25_L100"
    out = P.path_of("tool.out_dir")
    od = OP.common(out, "validation")
    os.makedirs(od, exist_ok=True)
    db = lambda s: 10 * np.log10(np.maximum(s, 1e-30))
    with np.load(OP.mesh(out, name)) as m:
        ext = m["V"].max(0) - m["V"].min(0)
    nose = np.abs(np.asarray(F.obj_vectors(F.basis(P), 0.0, 0.0)[0], float))
    H_M = float(ext @ nose)                                 # along the axis (nose)
    R_M = float(0.25 * (ext.sum() - H_M))                   # half the mean of the two other extents
    rows = []
    # single bounce = the first bounce order kept by S2 (Sb_<band>[:, :, 0]): S1 is no longer run (user, 2 Dec 2026)
    with np.load(OP.result(out, name, "S2")) as z1_, np.load(OP.result(out, name, "S3")) as z3_:
        have = [b for b in P.bands() if f"Sb_{b}" in z1_ and f"S_{b}" in z3_]
    for band in have:
        fig, ax = plt.subplots(figsize=(10, 6.9 if icons else 6), dpi=150)
        for st, ls in (("S1", "-"), ("S3", "--")):
            z = np.load(OP.result(out, name, "S2" if st == "S1" else st))
            f = z[f"f_{band}_hz"]
            ic = len(f) // 2
            e, ij = cut(P, z)
            S = z[f"Sb_{band}"][:, :, 0, ic] if st == "S1" else z[f"S_{band}"][:, :, ic]
            for pol, col in (("HH", "tab:blue"), ("VV", "tab:red")):
                i_, j_ = "HV".index(pol[0]), "HV".index(pol[1])
                s = np.array([4 * np.pi * abs(S[i, j, i_, j_]) ** 2 for i, j in ij])
                ax.plot(e, db(s), ls, color=col, lw=1.2 if st == "S1" else 1.0,
                        label=f"{pol}, {'single bounce (PO)' if st == 'S1' else 'bounces + edges'}")
                k0 = int(np.argmin(np.abs(e)))
                ke = [int(np.argmin(np.abs(e - 90))), int(np.argmin(np.abs(e + 90)))]
                rows.append((band, f[ic], st, pol, db(s[k0]), db(s[ke[0]]), db(s[ke[1]]), db(s.max())))
        ee = np.linspace(-90, 90, 1441)
        cf, s_side, s_cap = closed_form(ee, f[ic], R_M, H_M)
        ax.plot(ee, db(cf), color="0.35", lw=0.9, label="closed form: PO side + PO end discs")
        rows.append((band, f[ic], "closed form", "-", db(s_side), db(s_cap), db(s_cap), db(cf.max())))
        ax.set_ylim(-50, max(10.0, float(np.ceil(db(cf.max()) / 5 + 0.4) * 5)))
        ax.set_xlim(-90, 90)
        ax.set_xticks(np.arange(-90, 91, 15))
        ax.grid(True, alpha=0.4)
        ax.set_xlabel("Elevation (deg), MathWorks convention: 0 = broadside, +90 = along the axis (nose)")
        ax.set_ylabel("RCS (dBsm)")
        ax.set_title(f"{name}: circular cylinder RCS, r = {R_M:.3f} m, h = {H_M:.3f} m, {band} {f[ic] / 1e9:.3f} GHz "
                     f"(MathWorks example: 3.5 GHz)")
        ax.legend(loc="lower center", fontsize=8, ncol=3)
        fn = os.path.join(od, f"{name}_rcscylinder_{band}{'_icons' if icons else ''}.png")
        fig.tight_layout()
        if icons:
            fig.subplots_adjust(bottom=0.2)
            ax.xaxis.labelpad = 52                               # the axis title under the icons
            draw_icons(fig, ax, ax.get_xticks(), R_M, H_M)
            fig.text(0.99, 0.008, "Icons: radar below (grey arrow), cylinder in the cut plane, nose (+Z) in red",
                     ha="right", va="bottom", fontsize=7, color="0.3")
        fig.savefig(fn)
        plt.close(fig)
        print(fn, flush=True)
    if icons:
        return 0
    md = [f"# {name} -- cylinder of the MathWorks rcscylinder example", "",
          f"{time.strftime('%Y-%m-%d %H:%M')}; r = {R_M:.3f} m, h = {H_M:.3f} m (from the mesh); cut in a plane containing the axis; band "
          "center; el_MW = 90 deg - angle from the nose.", "",
          "| Band | f (GHz) | Result | Pol | Broadside el 0 (dBsm) | Nose end el +90 | Tail end el -90 | Max |",
          "|---|---|---|---|---|---|---|---|"]
    md += [f"| {b} | {f_ / 1e9:.3f} | {st} | {p} | {a:+.1f} | {n:+.1f} | {t:+.1f} | {m:+.1f} |"
           for b, f_, st, p, a, n, t, m in rows]
    md += ["", "Closed form row: broadside = 2 pi r h^2 / lambda, ends = 4 pi (pi r^2)^2 / lambda^2 (flat disc, normal "
           "incidence); max of the PO side + discs curve. MathWorks cylinder (r 0.125 m, h 1 m) at 3.5 GHz: broadside "
           "+9.6 dBsm, ends +6.2 dBsm."]
    fn = os.path.join(od, f"{name}_rcscylinder.md")
    open(fn, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(fn)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
