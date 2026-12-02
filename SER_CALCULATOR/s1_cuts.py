#!/usr/bin/env python3
"""RCS cuts -- exact polar plots of the S1 results in the three principal planes (no 3D projection).

Planes (ship frame since 1 December 2026, (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ: ser.frame), angle psi:
  el0       el = 0, psi = az                                   (plane nose / az 90, i.e. +Z / +X OBJ)
  az0_180   psi in [-90, 90]: az 0, el psi; else az 180, el 180 - psi   (plane nose / el 90, +Z / +Y OBJ)
  az90_270  psi in [-90, 90]: az 90, el psi; else az 270, el 180 - psi  (plane az 90 / el 90, +X / +Y OBJ, across the nose)
psi = 0 is the nose for el0 and az0_180, and az 90 (+X OBJ, face 0) for az90_270. Radius = RCS in dBsm on
[view.floor_dbsm, view.top_dbsm] with its m2 equivalent; polarisations cuts.pols at the band centre (always; view.frequency sets the bubble only).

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
from ser.units import label as rcs_label, ticks as rcs_ticks  # noqa: E402

def titles(P) -> dict:
    from ser.frame import axis_names
    n = axis_names(P)
    return {"el0": f"el = 0° (nose {n['nose']} / {n['az90']} OBJ plane)",
            "az0_180": f"az = 0° / 180° (nose {n['nose']} / {n['el90']} OBJ plane)",
            "az90_270": f"az = 90° / 270° ({n['az90']} / {n['el90']} OBJ plane)"}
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


from s1_view import take_stage, STAGES              # noqa: E402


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
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    # the cuts stay at the band centre whatever view.frequency (which sets the RCS bubble only; user, 1 Dec 2026)
    ticks = rcs_ticks(P)
    for name in names:
        out = OP.sdir(OP.root(P), name, stage)
        z = np.load(os.path.join(out, f"{name}_{stage}.npz"))
        for band in [b for b in P.bands() if f"S_{b}" in z]:      # the bands computed
            f = z[f"f_{band}_hz"]
            ic = len(f) // 2
            S = z[f"S_{band}"][:, :, ic]
            fig, axs = plt.subplots(1, len(planes), subplot_kw=dict(projection="polar"), figsize=(6.2 * len(planes), 6.8),
                                    dpi=200)
            axs = np.atleast_1d(axs)
            for ax, plane in zip(axs, planes):
                for pol, ls in zip(pols, ("-", "--", ":", "-.")):
                    i, j = POL[pol]
                    psi, s = cut(S[..., i, j], z["az_deg"], z["el_deg"], plane)
                    db = 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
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
            fig.suptitle(f"{name}, {stage} ({STAGES[stage]}), {band} {f[ic] / 1e9:.3f} GHz -- RCS in dBsm (m²); "
                         f"0° = nose (az 90° = {P.get('frame.az90_axis')} OBJ for the last plane)", fontsize=11)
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
