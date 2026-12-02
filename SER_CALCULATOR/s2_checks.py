#!/usr/bin/env python3
"""S2 checks -- the SBR engine (ser.sbr_gpu) against closed forms, seen from the nose (u = nose, H = az 90, V = el 90),
at every frequency of both bands; gap at most checks.s2_tol_db. Run only with the user's OK.

  (shapes written in the convention of 30 Nov 2026 -- nose +Y, el 90 +X, az 90 +Z -- and turned onto the current OBJ frame by ser.frame.from_legacy: the aspects, hence the closed forms, are unchanged)
  dihedral 90 deg, plates a x b = 0.3 x 0.3 m, fold along +X (V), opening toward the radar:
      sigma_HH = sigma_VV = 8 pi a^2 b^2 / lambda^2, HV ~ 0
  the same dihedral rolled 45 deg about the line of sight: sigma_HV = 8 pi a^2 b^2 / lambda^2, HH ~ VV ~ 0
  square trihedral, edge 0.3 m, axis toward the radar: sigma_HH = sigma_VV = 12 pi a^4 / lambda^2, HV ~ 0
and the consistency of the first bounce with S1 (ser.po_gpu) on 200 directions of every model (relative gap of S).

Output: <tool.out_dir>/_common/S2/checks.md; exit code 1 if a case is outside the tolerance.

  python s2_checks.py
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, frame as F, po      # noqa: E402
from ser.params import load                       # noqa: E402
from ser.progress import Progress                 # noqa: E402

C0 = po.C0


def plate(o, ea, eb, na=1, nb=1):
    """Quad o + s ea + t eb (s, t in [0, 1]) as 2 na nb triangles."""
    s, t = np.meshgrid(np.linspace(0, 1, na + 1), np.linspace(0, 1, nb + 1), indexing="ij")
    V = (o + s[..., None] * ea + t[..., None] * eb).reshape(-1, 3)
    idx = np.arange((na + 1) * (nb + 1)).reshape(na + 1, nb + 1)
    T = []
    for i in range(na):
        for j in range(nb):
            a, b, c, d = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
            T += [(a, b, c), (a, c, d)]
    return V, np.array(T)


def merge(parts):
    Vs, Ts, off = [], [], 0
    for V, T in parts:
        Vs.append(V)
        Ts.append(T + off)
        off += len(V)
    return np.concatenate(Vs), np.concatenate(Ts)


def rot(axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    t = np.radians(deg)
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def dihedral(a=0.3, b=0.3, roll=0.0):
    s2 = 1 / np.sqrt(2)
    o = np.array([-a / 2, 0, 0])
    V, T = merge([plate(o, [a, 0, 0], b * np.array([0, s2, s2])), plate(o, [a, 0, 0], b * np.array([0, s2, -s2]))])
    V = V @ rot([0, 1, 0], roll).T
    return V, T, 8 * np.pi * (a * b) ** 2


def trihedral(a=0.3):
    z = np.zeros(3)
    V, T = merge([plate(z, [a, 0, 0], [0, a, 0]), plate(z, [0, a, 0], [0, 0, a]), plate(z, [0, 0, a], [a, 0, 0])])
    ax = np.ones(3) / np.sqrt(3)                    # corner axis -> +Y (toward the radar)
    c = np.cross(ax, [0, 1, 0])
    V = V @ rot(c, np.degrees(np.arccos(ax[1]))).T
    return V, T, 12 * np.pi * a ** 4


def corners_of(V):
    lo, hi = V.min(0), V.max(0)
    return np.array([[x, y, w] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for w in (lo[2], hi[2])])


def main():
    from ser.sbr_gpu import SbrEngine
    from ser.po_gpu import GpuEngine
    import s1_po
    P = load()
    tol = float(P.get("checks.s2_tol_db"))
    nb = int(P.get("physics.max_bounces"))
    out_dir = os.path.join(P.path_of("tool.out_dir"), "_common", "S2")     # ser/outpaths.py: COMMON
    os.makedirs(out_dir, exist_ok=True)
    pr = Progress(3 * len(P.bands()) + len(P.get("models.names")), os.path.join(out_dir, "progress_checks.txt"))
    u, h, v = F.obj_vectors(F.basis(P), 0.0, 0.0)
    cases = [("dihedral 0.3 x 0.3 m, fold along V", dihedral(), [(0, 0), (1, 1)], [(0, 1)]),
             ("dihedral rolled 45 deg", dihedral(roll=45.0), [(0, 1), (1, 0)], [(0, 0), (1, 1)]),
             ("square trihedral, edge 0.3 m", trihedral(), [(0, 0), (1, 1)], [(0, 1)])]
    pn = {(0, 0): "HH", (0, 1): "HV", (1, 0): "VH", (1, 1): "VV"}
    r = [f"# S2 checks -- SBR engine against closed forms", "", f"SER_CALCULATOR {__version__}; "
         f"{time.strftime('%Y-%m-%d %H:%M')}; seen from the nose (u = {P.get('frame.nose_axis')} OBJ, H = {P.get('frame.az90_axis')}, V = {P.get('frame.el90_axis')}); up to {nb} bounces; "
         f"tolerance {tol} dB on the expected polarisations; the others are given relative to the expected one.", "",
         "| Case | Band | f (GHz) | Closed form (dBsm) | Expected pols (dBsm) | Gap (dB) | Other pols, rel. (dB) | Within |",
         "|---|---|---|---|---|---|---|---|"]
    worst = 0.0
    for label, (V, T, ref), want, other in cases:
        V = F.from_legacy(F.basis(P), V)
        eng = SbrEngine(V, T)
        for band in P.bands():
            pr.step(f"{label}, {band}")
            f = po.band_freqs(P, band)
            S, *_ = eng.run(u[None], h[None], v[None], f, po.ray_spacing(P, band), corners_of(V), nb)
            St = S[0].sum(0)                                            # (nf, 2, 2)
            for fi, s in zip(f, St):
                e = 10 * np.log10(ref * (fi / C0) ** 2)
                got = [10 * np.log10(4 * np.pi * abs(s[p]) ** 2) for p in want]
                oth = [10 * np.log10(max(4 * np.pi * abs(s[p]) ** 2, 1e-30)) - e for p in other]
                g = max(abs(x - e) for x in got)
                worst = max(worst, g)
                r.append(f"| {label} | {band} | {fi / 1e9:.3f} | {e:.2f} | "
                         f"{', '.join(f'{pn[p]} {x:.2f}' for p, x in zip(want, got))} | {g:.2f} | "
                         f"{', '.join(f'{pn[p]} {x:.0f}' for p, x in zip(other, oth))} | {'yes' if g <= tol else '**no**'} |")
    r += ["", f"Largest gap: {worst:.2f} dB ({'within' if worst <= tol else 'OUTSIDE'} the {tol} dB tolerance).", "",
          "## First bounce of S2 against S1", "", "200 directions spread over the distinct ones of each model, both bands, "
          "every frequency; S2 bounce 1 (HH and VV) against the S1 engine.", "",
          "| Model | Band | Max relative gap of S (HH, VV) | Max |HV| at bounce 1 / max |S| |", "|---|---|---|---|"]
    worst_rel = 0.0
    for name in P.get("models.names"):
        pr.step(f"first bounce vs S1: {name}")
        m = s1_po.prepare(P, name)
        sel = m["first"][np.linspace(0, len(m["first"]) - 1, 200).round().astype(int)]
        e2, e1 = SbrEngine(m["V"], m["T"]), GpuEngine(m["V"], m["T"])
        for band in P.bands():
            f, d = po.band_freqs(P, band), po.ray_spacing(P, band)
            S2, *_ = e2.run(m["U"][sel], m["Hs"][sel], m["Vs"][sel], f, d, m["corners"], 1)
            S1, *_ = e1.run(m["U"][sel], f, d, m["corners"])
            b1 = S2[:, 0]
            pk = np.abs(S1).max()
            rel = max(np.abs(b1[..., 0, 0] - S1).max(), np.abs(b1[..., 1, 1] - S1).max()) / pk
            worst_rel = max(worst_rel, rel)
            r.append(f"| {name} | {band} | {rel:.2e} | {max(np.abs(b1[..., 0, 1]).max(), np.abs(b1[..., 1, 0]).max()) / pk:.1e} |")
    r += ["", f"Largest relative gap of the first bounce: {worst_rel:.1e} (criterion 1e-4)."]
    with open(os.path.join(out_dir, "checks.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    pr.done()
    return 0 if (worst <= tol and worst_rel <= 1e-4) else 1


if __name__ == "__main__":
    sys.exit(main())
