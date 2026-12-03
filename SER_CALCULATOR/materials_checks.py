#!/usr/bin/env python3
"""MATERIALS CHECKS -- the material path of the GPU engine (step M2, user 2 Dec 2026). Run only with the user's OK.

  1. plate of every material of the library, seen face on, every frequency of both bands: |S / S_pec|^2 against the
     reflection coefficient |gamma(f, 0)|^2 of ser.materials (closed form of the layered surface), and the phase of
     S / S_pec against -gamma; gap at most checks.tol_db.
  2. the material kernel with an all-generic_metal table against the perfect-conductor kernel, 3 bounces, on 64
     directions of every model and both bands: relative gap of the complex amplitudes (float32 arithmetic, ~1e-6).
  3. (M3) a metal plate 7 and 11 cm behind each transparent sheet, face on: the bounce orders summed against the
     closed form of one round trip through the sheet, -(r - t^2 exp(-2 j k g)) (t^2 left out under BRANCH_MIN).
  4. (M3) energy of the transparent materials: |r|^2 + |t|^2 <= 1 at every angle, frequency and polarisation.

Output: <tool.out_dir>/_common/S2/materials_checks.md; exit code 1 if a case is outside the tolerance.

  python materials_checks.py
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, materials as MT, po          # noqa: E402
from ser.params import load                                 # noqa: E402
from ser.progress import Progress                           # noqa: E402

REL_MAX = 1e-4                       # check 2: relative gap allowed (float32 phases over the model sizes)


def main(argv):
    from ser.sbr_gpu import SbrEngine
    import s1_po
    P = load()
    lib = MT.library(P)
    names = list(lib)
    tol = float(P.get("checks.tol_db"))
    models = list(P.get("models.names"))
    out = os.path.join(P.path_of("tool.out_dir"), "_common", "S2")         # ser/outpaths.py: COMMON
    os.makedirs(out, exist_ok=True)
    pr = Progress(2 + len(models), os.path.join(out, "progress_materials_checks.txt"))
    ok = True
    r = ["# Materials checks -- the material path of the GPU engine", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; tolerance {tol} dB; "
         f"reflection tables by {MT.ANGLE_STEP_DEG} deg of incidence.", "",
         "## 1. Plate seen face on (0.3 m square), |S / S_pec|^2 against |gamma|^2", "",
         "| Material | Type | Band | Worst gap (dB) | Worst phase gap vs -gamma (deg) | |gamma|^2 at the band centre (dB) | Result |",
         "|---|---|---|---|---|---|---|"]
    pr.step("plate of every material")
    a = 0.3
    h = a / 2
    V = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], float)
    T = np.array([[0, 1, 2], [0, 2, 3]])
    corners = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-1e-3, 1e-3)])
    U, H, Vv = np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]), np.array([[0, 1.0, 0]])
    for band in P.bands():
        f = po.band_freqs(P, band)
        d = po.ray_spacing(P, band)
        ref, _, _, _ = SbrEngine(V, T).run(U, H, Vv, f, d, corners, 1)
        for i, nm in enumerate(names):
            S, _, _, _ = SbrEngine(V, T, tri_mat=np.full(2, i, np.int32),
                                   mat_table=lambda fr: MT.tables(lib, names, fr)).run(U, H, Vv, f, d, corners, 1)
            ratio = S[0, 0, :, 0, 0] / ref[0, 0, :, 0, 0]
            g = np.array([MT.reflection(lib[nm], ff, np.array([1.0]))[0][0] for ff in f])
            gap = np.abs(10 * np.log10(np.abs(ratio) ** 2 / np.abs(g) ** 2)).max()
            pgap = np.abs(np.angle(ratio / (-g), deg=True)).max()
            good = gap <= tol and pgap <= 1.0
            ok &= bool(good)
            r.append(f"| {nm} | {lib[nm]['type']} | {band} | {gap:.4f} | {pgap:.3f} | "
                     f"{10 * np.log10(abs(g[len(f) // 2]) ** 2):+.2f} | {'pass' if good else 'FAIL'} |")
    r += ["", "## 2. Material kernel with an all-generic_metal table against the perfect-conductor kernel (3 bounces)", "",
          "| Model | Band | Directions | material kernel: max |S - S_pec| / max |S_pec| | ray-tree kernel (M3) | Result |",
          "|---|---|---|---|---|---|"]
    for name in models:
        pr.step(f"{name}: material kernel vs perfect-conductor kernel")
        m = s1_po.prepare(P, name)
        sel = m["first"][np.linspace(0, len(m["first"]) - 1, 64).round().astype(int)]
        for band in P.bands():
            f = po.band_freqs(P, band)
            d = po.ray_spacing(P, band)
            args = (m["U"][sel], m["Hs"][sel], m["Vs"][sel], f, d, m["corners"], 3)
            S0, _, _, _ = SbrEngine(m["V"], m["T"]).run(*args)
            S1, _, _, _ = SbrEngine(m["V"], m["T"], tri_mat=np.zeros(len(m["T"]), np.int32),
                                    mat_table=lambda fr: MT.tables(lib, ["generic_metal"], fr)).run(*args)
            S2, _, _, _ = SbrEngine(m["V"], m["T"], tri_mat=np.zeros(len(m["T"]), np.int32),           # ray tree (M3)
                                    mat_table=lambda fr: MT.tables(lib, ["generic_metal", "plexiglas"], fr),
                                    transparent=np.array([0, 1])).run(*args)
            rel = float(np.abs(S1 - S0).max() / max(np.abs(S0).max(), 1e-30))
            rel2 = float(np.abs(S2 - S0).max() / max(np.abs(S0).max(), 1e-30))
            good = rel <= REL_MAX and rel2 <= REL_MAX
            ok &= good
            r.append(f"| {name} | {band} | {len(sel)} | {rel:.2e} | {rel2:.2e} | {'pass' if good else 'FAIL'} |")
    # 3. transparent materials (M3): a metal plate behind a sheet, face on, gap 7 and 11 cm, every frequency: the
    # sum of the bounce orders against the closed form of one round trip, -(r_sheet - t_sheet^2 exp(-2 j k g))
    r += ["", "## 3. Metal plate behind a transparent sheet, face on (one round trip through the sheet)", "",
          "| Sheet | Gap (cm) | Band | Worst gap (dB) | Worst phase gap (deg) | Result |", "|---|---|---|---|---|---|"]
    pr.step("transparent sheets over a metal plate")
    flags = MT.transparent_flags(lib, names)
    for sheet in [nm for nm in names if lib[nm]["type"] in MT.TRANSPARENT]:
        for g in (0.07, 0.11):
            V2 = np.vstack([V, V - [0, 0, g]])
            T2 = np.vstack([T, T + 4])
            tm = np.array([names.index(sheet)] * 2 + [names.index(MT.default_material(P))] * 2, np.int32)
            c2 = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-g, 1e-3)])
            for band in P.bands():
                f = po.band_freqs(P, band)
                d = po.ray_spacing(P, band)
                ref, _, _, _ = SbrEngine(V, T).run(U, H, Vv, f, d, corners, 1)
                S, _, _, _ = SbrEngine(V2, T2, tri_mat=tm, mat_table=lambda fr: MT.tables(lib, names, fr),
                                       transparent=flags).run(U, H, Vv, f, d, c2, 3)
                got = S[0].sum(0)[:, 0, 0] / ref[0, 0, :, 0, 0]
                exp = []
                for ff in f:
                    k_ = 2 * np.pi * ff / MT.C0
                    gs = MT.reflection(lib[sheet], ff, np.array([1.0]))[0][0]
                    ts = MT.transmission(lib[sheet], ff, np.array([1.0]))[0][0]
                    exp.append(-(gs - (ts ** 2 if abs(ts) >= MT.BRANCH_MIN else 0.0) * np.exp(-2j * k_ * g)))
                exp = np.array(exp)
                dbg = float(np.abs(20 * np.log10(np.abs(got) / np.abs(exp))).max())
                phg = float(np.abs(np.angle(got / exp, deg=True)).max())
                good = dbg <= tol and phg <= 2.0
                ok &= good
                r.append(f"| {sheet} | {g * 100:.0f} | {band} | {dbg:.4f} | {phg:.3f} | {'pass' if good else 'FAIL'} |")
    r += ["", "## 4. Energy of the transparent materials, |r|^2 + |t|^2 <= 1 (0 to 89.5 deg, both polarisations)", "",
          "| Material | Band | max (|r|^2 + |t|^2) | Result |", "|---|---|---|---|"]
    cs = np.cos(np.radians(np.arange(0.0, 89.6, 0.5)))
    for sheet in [nm for nm in names if lib[nm]["type"] in MT.TRANSPARENT]:
        for band in P.bands():
            e = 0.0
            for ff in po.band_freqs(P, band):
                rr = MT.reflection(lib[sheet], ff, cs)
                tt = MT.transmission(lib[sheet], ff, cs)
                e = max(e, float(np.max(np.abs(rr[0]) ** 2 + np.abs(tt[0]) ** 2)),
                        float(np.max(np.abs(rr[1]) ** 2 + np.abs(tt[1]) ** 2)))
            good = e <= 1.0 + 1e-9
            ok &= good
            r.append(f"| {sheet} | {band} | {e:.4f} | {'pass' if good else 'FAIL'} |")
    r += ["", f"Overall: {'PASS' if ok else 'FAIL'}."]
    fn = os.path.join(out, "materials_checks.md")
    with open(fn, "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    pr.done()
    print(fn)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
