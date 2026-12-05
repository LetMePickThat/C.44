#!/usr/bin/env python3
"""RCS cuts -- exact polar plots of the S1 results in the three principal planes (no 3D projection).

Planes (ship frame since 1 December 2026, (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ: ser.frame), angle psi:
  el0       el = 0, psi = az                                   (plane nose / az 90, i.e. +Z / +X OBJ)
  az0_180   psi in [-90, 90]: az 0, el psi; else az 180, el 180 - psi   (plane nose / el 90, +Z / +Y OBJ)
  az90_270  psi in [-90, 90]: az 90, el psi; else az 270, el 180 - psi  (plane az 90 / el 90, +X / +Y OBJ, across the nose)
psi = 0 is the nose for el0 and az0_180, and az 90 (+X OBJ, face 0) for az90_270. Radius = RCS in dBsm with its m2
equivalent, one scale per OBJECT, the same for every band and every stage S1..S3 (user 5 Dec 2026; one scale per image
from 2 Dec 2026): [min - cuts.scale_margin_db, max + cuts.scale_margin_db], min over the co-polar curves (HH, VV) of
the three planes, max over every curve drawn, over every band and stage computed (a cross-polar curve below the bottom
is cut there, one with nothing above it is not drawn); title without the stage name (user 5 Dec 2026), rings every view.tick_step_db on its multiples; polarisations cuts.pols at the band centre (always; view.frequency sets the bubble only).
At the centre of each plot, the silhouette of the object (S0 mesh projected on the plane of the cut) in the plot's
orientation: the direction psi of the object points to psi on the plot (el0: nose up, az 90 right; az0_180: nose up,
el 90 right; az90_270: az 90 up, el 90 right), semi-transparent over the curves (under them it was hidden by the
dense curves near the floor), outlined (cuts.silhouette_edge_grey, silhouette_edge_pt); cuts.silhouette_frac,
silhouette_grey, silhouette_alpha (user 2 Dec 2026).

Outputs: <tool.out_dir>/<model>/<stage>/<model>_<stage>_cuts_<band>.png.

  python s1_cuts.py [model ...] [--stage S1|S2]

  python s1_cuts.py [model ...]
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser.params import load                       # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.units import label as rcs_label     # noqa: E402

def titles(P) -> dict:
    from ser.frame import axis_names
    n = axis_names(P)
    # each plane says what its 0° and 90° point to (review of 3 Dec 2026: "az 90° = +X" was read as the 90° tick)
    return {"el0": f"el = 0° ({n['nose']} / {n['az90']} OBJ plane)\n0° = nose {n['nose']}, 90° = {n['az90']} (az 90)",
            "az0_180": f"az = 0° / 180° ({n['nose']} / {n['el90']} OBJ plane)\n0° = nose {n['nose']}, 90° = {n['el90']} (el +90)",
            "az90_270": f"az = 90° / 270° ({n['az90']} / {n['el90']} OBJ plane)\n0° = {n['az90']} (az 90), 90° = {n['el90']} (el +90)"}
POL = {"HH": (0, 0), "HV": (0, 1), "VH": (1, 0), "VV": (1, 1)}


def cut(S: np.ndarray, az: np.ndarray, el: np.ndarray, plane: str):
    """(psi deg, S along the cut) from the regular grid S (n_el, n_az, ...)."""
    col = lambda a: int(np.argmin(np.abs(np.mod(az - a + 180, 360) - 180)))
    if plane == "el0":
        i = int(np.argmin(np.abs(el)))
        return np.append(az, 360.0), np.concatenate([S[i], S[i, :1]])
    a0, a1 = {"az0_180": (0.0, 180.0), "az90_270": (90.0, 270.0)}[plane]
    j0, j1 = col(a0), col(a1)
    up = S[:, j0]                                   # psi = el, -90..90
    back = S[::-1, j1][1:-1]                        # psi = 180 - el, from el 89 down to -89 -> psi 91..269
    psi = np.concatenate([el, 180.0 - el[::-1][1:-1], [270.0]])
    return psi, np.concatenate([up, back, up[:1]])


# in-plane axes of each cut in the aspect frame (x_s nose, y_s az 90, z_s el 90): (up = psi 0, right = psi 90)
PLANE_AXES = {"el0": (0, 1), "az0_180": (0, 2), "az90_270": (1, 2)}


def silhouette(P, name: str):
    """Triangles of the S0 mesh in the aspect frame, centred on the centre of their box, and that box's largest side."""
    from ser import frame as F
    m = np.load(OP.mesh(OP.root(P), name))
    Vs = np.asarray(m["V"], float) @ F.basis(P)                    # OBJ -> aspect (B orthonormal: inverse = B.T)
    lo_, hi_ = Vs.min(0), Vs.max(0)
    return (Vs - (lo_ + hi_) / 2)[m["T"]], float((hi_ - lo_).max())


def silhouette_mask(tri, size: float, plane: str, frac: float, n: int = 1200) -> np.ndarray:
    """(n, n) coverage in [0, 1] of the projected triangles over the square of the plot diameter (row 0 at the top):
    the plain union, drawn off screen, so that it can be shown at one opacity (overlapping triangles drawn one by
    one at an alpha would darken one another)."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.collections import PolyCollection
    from matplotlib.figure import Figure
    iu, ir = PLANE_AXES[plane]
    r = size / frac / 2                                              # half the plot diameter, in metres
    fig = Figure(figsize=(1, 1), dpi=n)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-r, r)
    ax.set_ylim(-r, r)
    ax.axis("off")
    ax.add_collection(PolyCollection(tri[:, :, [ir, iu]], facecolors="k", edgecolors="k", linewidths=0.3))
    fig.canvas.draw()
    return 1.0 - np.asarray(fig.canvas.buffer_rgba(), float)[..., 0] / 255.0


def draw_silhouette(ax, mask: np.ndarray, grey: float, alpha: float, edge_grey: float, edge_pt: float) -> None:
    """The silhouette over the curves of the polar plot (psi clockwise from up: right = psi 90 axis, up = psi 0)."""
    rgba = np.zeros(mask.shape + (4,))
    rgba[..., :3] = grey
    rgba[..., 3] = alpha * mask
    ins = ax.inset_axes([0, 0, 1, 1], zorder=3)                     # over the curves (zorder 2)
    ins.imshow(rgba, extent=(0, 1, 0, 1), interpolation="antialiased")
    if edge_pt > 0:                                                 # outline: the half-coverage line of the mask
        n = mask.shape[0]
        g = (np.arange(n) + 0.5) / n
        ins.contour(g, g[::-1], mask, levels=[0.5], colors=[(edge_grey,) * 3], linewidths=edge_pt)
        ins.set_xlim(0, 1)
        ins.set_ylim(0, 1)
    ins.axis("off")
    ins.patch.set_visible(False)


from s1_view import take_stage, STAGES              # noqa: E402

CUT_STAGES = ("S1", "S2", "S3")


def object_curves(P, name: str, planes, pols) -> dict:
    """(stage, band) -> (band-centre frequency Hz, {(plane, pol): (psi deg, dBsm)}) for every stage and band computed."""
    res = {}
    for st in CUT_STAGES:
        fn = os.path.join(OP.sdir(OP.root(P), name, st), f"{name}_{st}.npz")
        if not os.path.exists(fn):
            continue
        with np.load(fn) as z:
            for band in [b for b in P.bands() if f"S_{b}" in z.files]:
                f = z[f"f_{band}_hz"]
                ic = len(f) // 2
                S = z[f"S_{band}"][:, :, ic]
                curves = {}
                for plane in planes:
                    for pol in pols:
                        psi, s = cut(S[..., POL[pol][0], POL[pol][1]], z["az_deg"], z["el_deg"], plane)
                        curves[plane, pol] = psi, 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
                res[st, band] = float(f[ic]), curves
    return res


def scale_of(allc: dict, margin: float):
    """(lo, hi) dBsm of the object: min of the co-polar curves - margin, max of every curve + margin."""
    every = [db for _, cv in allc.values() for db in [d for _, d in cv.values()]]
    co = [d for _, cv in allc.values() for (_, pol), (_, d) in cv.items() if pol[0] == pol[1]] or every
    return float(np.min([d.min() for d in co])) - margin, float(np.max([d.max() for d in every])) + margin


def main(argv):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ser.fonts import use_in_matplotlib
    P = load()
    use_in_matplotlib(P)                           # the single font of the products (view.font)
    stage, argv = take_stage(argv)
    names = argv or list(P.get("models.names"))
    planes = list(P.get("cuts.planes"))
    pols = list(P.get("cuts.pols"))
    margin, step = float(P.get("cuts.scale_margin_db")), float(P.get("view.tick_step_db"))
    # the cuts stay at the band centre whatever view.frequency (which sets the RCS bubble only; user, 1 Dec 2026)
    for name in names:
        out = OP.sdir(OP.root(P), name, stage)
        allc = object_curves(P, name, planes, pols)
        if stage not in {st for st, _ in allc}:
            raise SystemExit(f"{name}: no {stage} results")
        # one scale per object, the same for every band, view and stage (user, 5 Dec 2026: the cuts of one object
        # compare at a glance from one band to another): min of the co-polar curves - margin, max of every curve +
        # margin, over every band and every stage computed (S1..S3)
        lo, hi = scale_of(allc, margin)
        ticks = np.arange(np.ceil(lo / step) * step, hi, step)
        tri, size = silhouette(P, name)
        masks = {pl: silhouette_mask(tri, size, pl, float(P.get("cuts.silhouette_frac"))) for pl in planes}
        for (st, band), (fc, curves) in allc.items():
            if st != stage:
                continue
            fig, axs = plt.subplots(1, len(planes), subplot_kw=dict(projection="polar"), figsize=(6.2 * len(planes), 6.8),
                                    dpi=200)
            axs = np.atleast_1d(axs)
            for ax, plane in zip(axs, planes):
                draw_silhouette(ax, masks[plane], float(P.get("cuts.silhouette_grey")),
                                float(P.get("cuts.silhouette_alpha")), float(P.get("cuts.silhouette_edge_grey")),
                                float(P.get("cuts.silhouette_edge_pt")))
                for pol, ls in zip(pols, ("-", "--", ":", "-.")):
                    psi, db = curves[plane, pol]
                    if db.max() <= lo:                    # nothing above the bottom (HV zero by symmetry): not drawn
                        continue
                    ax.plot(np.radians(psi), np.clip(db, lo, hi), ls, lw=0.9, label=pol)
                ax.set_ylim(lo, hi)
                ax.set_yticks(ticks)
                ax.set_yticklabels([rcs_label(float(t), " ") if lo < t < hi else "" for t in ticks], fontsize=6.5)
                ax.set_rlabel_position(157.5)          # labels along a quiet radius, one per ring
                for lab in ax.get_yticklabels():
                    lab.set_bbox(dict(facecolor="white", edgecolor="none", alpha=0.75, pad=0.6))
                ax.set_theta_zero_location("N")
                ax.set_theta_direction(-1)
                ax.set_xticks(np.radians(np.arange(0, 360, 30)))
                ax.set_title(titles(P)[plane], fontsize=10, pad=14)
                ax.legend(loc="lower right", fontsize=7, bbox_to_anchor=(1.12, -0.08))
                ax.grid(True, lw=0.4)
            # no stage name (S1..S3, unclear to a reader outside the tool) and no note on the angles (user, 5 Dec 2026)
            fig.suptitle(f"{name}, {STAGES[stage]}, {band} band {fc / 1e9:.3f} GHz -- RCS in dBsm (m²)", fontsize=11)
            fig.tight_layout()
            fn = os.path.join(out, f"{name}_{stage}_cuts_{band}.png")
            from s1_view import replace_file           # an image viewer may hold the old picture open
            fig.savefig(fn[:-4] + ".tmp.png")
            replace_file(fn[:-4] + ".tmp.png", fn)
            plt.close(fig)
            print(fn, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
