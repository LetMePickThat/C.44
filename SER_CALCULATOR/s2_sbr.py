#!/usr/bin/env python3
"""S2 -- shooting and bouncing rays (physical optics at every hit, up to physics.max_bounces), full polarisation,
every direction of the grid, both radar bands (GPU engine ser.sbr_gpu).

Input: <tool.out_dir>/<model>/S0/<model>_mesh.npz; the directions, bands, frequencies and ray densities of S1. Symmetric
directions are computed once and rebuilt with their H / V bases (ser.sbr_gpu.symmetry_bases).

Outputs in <tool.out_dir>/<model>/S2/ (ser/outpaths.py): <model>_S2.npz (S_<band> total and Sb_<band> per bounce order, [[HH, HV], [VH, VV]],
complex, sigma = 4 pi |S|^2; same layout as S1), <model>_S2.md (report), <model>_S2_<band>_<pol>.png (maps HH, VV, HV
at the band centre), progress.txt.

  python s2_sbr.py [model ...]
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, frame as SF, po               # noqa: E402
from ser.params import load                                 # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.progress import Progress                           # noqa: E402
import s1_po                                                # noqa: E402

LABEL = "PO-SBR"


def engine(P, m):
    if P.get("physics.engine") != "gpu":
        raise ValueError(f"{P.path}: S2 runs on the GPU engine only (physics.engine = gpu)")
    from ser.sbr_gpu import SbrEngine
    if m.get("tri_mat") is not None:                  # materials (step M2)
        from ser import materials as MT
        lib, names = MT.library(P), m["mat_names"]
        return SbrEngine(m["V"], m["T"], batch=int(P.get("physics.gpu_batch")), tri_mat=m["tri_mat"],
                         mat_table=lambda fr: MT.tables(lib, names, fr),
                         transparent=MT.transparent_flags(lib, names))           # slab / sheet: ray tree (M3)
    return SbrEngine(m["V"], m["T"], batch=int(P.get("physics.gpu_batch")))


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-30))


def run_model(P, name: str, pr: Progress, out_dir: str, m, nb: int, bands=None) -> None:
    from ser.sbr_gpu import expand, symmetry_bases
    pr.step(f"{name}: building the ray-tracing scene ({len(m['T'])} triangles), symmetry bases")
    eng = engine(P, m)
    res, stats = {}, {}
    t_all = time.perf_counter()
    for band in (bands or list(P.bands())):
        bs = s1_po.band_set(m, band)                  # grid + fine zones + this band's peak directions
        F = bs["first"]
        M = symmetry_bases(bs["U"], bs["Hs"], bs["Vs"], F, bs["inv"], m["mats"])
        planned = math.ceil(len(F) / int(P.get("physics.gpu_batch")))   # the chunks counted in main()
        f = po.band_freqs(P, band)
        d = po.ray_spacing(P, band)
        t0 = time.perf_counter()
        Sb, rays, hits, _ = eng.run(bs["U"][F], bs["Hs"][F], bs["Vs"][F], f, d, m["corners"], nb,
                                    lambda j, n, b=band: pr.chunk_step(f"{name} {b}: chunk {j}/{n}", j, n, planned))
        wall = time.perf_counter() - t0
        St_raw = Sb.sum(1)
        raw_gap = float(np.abs(St_raw[..., 0, 1] - St_raw[..., 1, 0]).max() / np.abs(St_raw).max())
        if P.get("physics.reciprocity") == "average":
            x = 0.5 * (Sb[..., 0, 1] + Sb[..., 1, 0])
            Sb[..., 0, 1] = x
            Sb[..., 1, 0] = x
        elif P.get("physics.reciprocity") != "none":
            raise ValueError(f"{P.path}: physics.reciprocity '{P.get('physics.reciprocity')}' unknown (average or none)")
        Sa = expand(Sb.astype(np.complex64), bs["inv"], M)               # (n_dir, nb, nf, 2, 2)
        Sm = Sa[:m["n_main"]].reshape(m["shape"] + Sa.shape[1:])
        res[band] = (f, Sm, Sa[m["n_main"]:bs["n_fix"]], Sa[bs["n_fix"]:])
        stats[band] = dict(d=d, rays_mean=float(rays.mean()), hits_mean=hits.mean(0), wall=wall, raw_gap=raw_gap)
    pr.step(f"{name}: writing results, report, maps")
    G = m["G"]
    from ser.stamp import current
    sv = dict(**current(P, name, "S2"), version=__version__, az_deg=G["az"], el_deg=G["el"], cone_az_deg=G["cone_az"], cone_el_deg=G["cone_el"],
              centre_obj_m=m["centre"], symmetries_used=np.array(m["syms"], dtype=str), max_bounces=nb,
              frame=np.array([P.get("frame.nose_axis"), P.get("frame.az90_axis"), P.get("frame.el90_axis")]),
              note=np.array("S[..., f, i, j]: i receive, j transmit, 0 H, 1 V; sigma = 4 pi |S|^2; phase reference = "
                            "centre_obj_m; S_<band> = sum over the bounce orders of Sb_<band>[:, :, order]"))
    tot = {}
    for band, (f, Sm, Sc, Sp) in res.items():
        St, Sct = Sm.sum(2), Sc.sum(1)
        tot[band] = (f, St, Sct)
        sv[f"f_{band}_hz"], sv[f"S_{band}"], sv[f"S_cone_{band}"] = f, St, Sct
        sv[f"Sb_{band}"], sv[f"Sb_cone_{band}"] = Sm, Sc
        sv[f"S_peak_{band}"], sv[f"Sb_peak_{band}"] = Sp.sum(1), Sp
        bs = s1_po.band_set(m, band)
        sv[f"peak_az_deg_{band}"], sv[f"peak_el_deg_{band}"] = bs["peak_az"], bs["peak_el"]
        sv[f"ray_spacing_{band}_m"] = stats[band]["d"]
    from ser.stamp import save_bands
    kept = save_bands(os.path.join(out_dir, f"{name}_S2.npz"), sv, list(res), P)
    pngs = s1_po.maps(P, name, out_dir, G, tot, "S2", LABEL, ("HH", "VV", "HV"))

    w = (np.cos(np.radians(G["el"]))[:, None] * np.ones(len(G["az"]))[None, :]).ravel()
    w = w / w.sum()
    r = [f"# S2 -- {name}: shooting and bouncing rays, physical optics at every hit, up to {nb} bounces", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; mesh `out/{name}/S0/{name}_mesh.npz` "
         f"({len(m['T'])} triangles); frame {SF.frame_text(P)}, H = e_az, V = e_el; "
         f"symmetries used: {s1_po.syms_text(m)}; {s1_po.materials_text(P, m)}; GPU (NVIDIA Warp); bands computed in this run: {', '.join(res)}"
         f"{'; kept from an earlier run: ' + ', '.join(kept) if kept else ''}.", "",
         f"Directions: {len(m['U'])}, of which {len(m['first'])} computed; {s1_po.peaks_text(m, list(res))}; "
         f"total {(time.perf_counter() - t_all) / 60:.1f} min.", "",
         "## Computation", "",
         "| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |",
         "|---|---|---|---|---|---|"]
    for band, s in stats.items():
        f = res[band][0]
        r.append(f"| {band} | {f[0] / 1e9:.3f}–{f[-1] / 1e9:.3f} ({len(f)}) | {s['d'] * 1e3:.2f} | {s['rays_mean']:.3g} | "
                 f"{' / '.join(f'{h:.3g}' for h in s['hits_mean'])} | {s['wall'] / 60:.2f} |")
    r += ["", "## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)", "",
          "| Band | " + " | ".join(f"bounce {b + 1}" for b in range(nb)) + " | total / bounce 1 (dB, ratio) |",
          "|---|" + "---|" * nb + "---|"]
    for band, (f, Sm, *_) in res.items():
        p_b = [float(((np.abs(Sm[:, :, b]) ** 2).sum(axis=(-1, -2)).mean(-1).ravel() * w).sum()) for b in range(nb)]
        p_t = float(((np.abs(Sm.sum(2)) ** 2).sum(axis=(-1, -2)).mean(-1).ravel() * w).sum())
        r.append(f"| {band} | " + " | ".join(f"{100 * x / sum(p_b):.1f} %" for x in p_b) + f" | {db(p_t / p_b[0]):+.2f} |")
    r += ["", "## RCS at the band center (dBsm; median = solid-angle weighted)", "",
          "| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |",
          "|---|---|---|---|---|---|---|"]
    for band, (f, Sm, *_) in res.items():
        ic = len(f) // 2
        i0 = int(np.argmin(np.abs(G["el"])))
        for pol in ("HH", "VV", "HV"):
            a, b_ = "HV".index(pol[0]), "HV".index(pol[1])
            s = db(4 * np.pi * np.abs(Sm[:, :, :, ic, a, b_].sum(2)) ** 2)
            s1 = db(4 * np.pi * np.abs(Sm[:, :, 0, ic, a, b_]) ** 2)
            i, j = np.unravel_index(np.argmax(s), s.shape)
            med = lambda x: x.ravel()[np.argsort(x.ravel())][np.searchsorted(np.cumsum(w[np.argsort(x.ravel())]), 0.5)]
            r.append(f"| {band} | {f[ic] / 1e9:.3f} | {pol} | {s[i0, 0]:.1f} | {s.max():.1f} ({G['az'][j]:.0f}°, "
                     f"{G['el'][i]:.0f}°) | {med(s):.1f} | {med(s1):.1f} |")
    r += ["", f"## Reciprocity (monostatic: HV = VH; physics.reciprocity = {P.get('physics.reciprocity')})", "",
          "| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |",
          "|---|---|---|"]
    for band, (f, Sm, *_) in res.items():
        St = Sm.sum(2)
        r.append(f"| {band} | {stats[band]['raw_gap']:.2e} | {np.abs(St[..., 0, 1] - St[..., 1, 0]).max() / np.abs(St).max():.2e} |")
    r += ["", "Maps: " + ", ".join(f"`{p}`" for p in pngs) + "."]
    from ser.report import merge_kept
    md = os.path.join(out_dir, f"{name}_S2.md")
    r = merge_kept(md, r, kept, list(P.bands()))          # the bands kept from the earlier run stay in the report
    with open(md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")


def main(argv):
    P = load()
    nb = int(P.get("physics.max_bounces"))
    from ser.stages import take_bands
    bands, argv = take_bands(P, argv)
    names = argv or list(P.get("models.names"))
    out = OP.root(P)
    pr = Progress(1, os.path.join(OP.common(out, "S2", make=True), "progress.txt"))
    pr.start_prep()                                   # the preparation shown step by step (user, 3 Dec 2026)
    prep = {n: s1_po.prepare(P, n, lambda t, n=n: pr.step(f"{n}: preparing, {t}")) for n in names}
    bat = int(P.get("physics.gpu_batch"))
    pr.set_total(sum(2 + s1_po.n_chunks_bands(P, m, bands, bat) for m in prep.values()))
    for n in names:
        run_model(P, n, pr, OP.sdir(out, n, "S2", make=True), prep[n], nb, bands)
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
