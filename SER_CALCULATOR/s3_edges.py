#!/usr/bin/env python3
"""S3 -- edge (fringe) correction added to S2, every direction of the grid, both radar bands (GPU, ser.edge_gpu).

Input: <tool.out_dir>/<model>/S0/<model>_mesh.npz (edges: ser.edges, physics.edge_kinds, physics.sharp_edge_deg, pieces of at
most physics.edge_segment_lambda wavelengths at the top of the band) and <tool.out_dir>/<model>/S2/<model>_S2.npz.

Outputs in <tool.out_dir>/<model>/S3/ (ser/outpaths.py): <model>_S3.npz (S_<band> = S2 + edges, Se_<band> = edges alone; same layout as S2),
<model>_S3.md (report), <model>_S3_<band>_<pol>.png (maps HH, VV, HV at the band centre), progress.txt.

  python s3_edges.py [model ...]
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, edges as ED, po                # noqa: E402
from ser.params import load                                 # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.progress import Progress                           # noqa: E402
from ser.stamp import check_obj, current                    # noqa: E402
import s1_po                                                # noqa: E402

LABEL = "PO-SBR + edges"


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-30))


def wmedian(x, w):
    o = np.argsort(x.ravel())
    return float(x.ravel()[o][np.searchsorted(np.cumsum(w.ravel()[o]), 0.5 * w.sum())])


def run_model(P, name: str, pr: Progress, out_dir: str, m, bands=None) -> None:
    from ser.edge_gpu import EdgeEngine
    from ser.sbr_gpu import expand, symmetry_bases
    if P.get("physics.edge_method") != "keller_minus_po":
        raise ValueError(f"{P.path}: physics.edge_method '{P.get('physics.edge_method')}' unknown (keller_minus_po)")
    if sorted(P.get("physics.edge_kinds")) != ["convex", "open"]:
        raise ValueError(f"{P.path}: physics.edge_kinds must be ['convex', 'open'] (the only ones coded)")
    s2p = OP.result(OP.root(P), name, "S2")
    if not os.path.exists(s2p):
        raise FileNotFoundError(f"{s2p}: run s2_sbr.py first")
    z2 = np.load(s2p)
    check_obj(P, name, z2, s2p)
    bands = bands or list(P.bands())
    missing = [b for b in bands if f"S_{b}" not in z2]
    if missing:
        raise FileNotFoundError(f"{s2p}: no {', '.join(missing)} band; run s2_sbr.py --bands {','.join(missing)} {name} first")
    pr.step(f"{name}: edges, ray-tracing scene, symmetry bases")
    ed = ED.extract(m["V"], m["T"], float(P.get("physics.sharp_edge_deg")))
    eng = EdgeEngine(m["V"], m["T"], batch=int(P.get("physics.gpu_batch")))
    eng2 = None
    if P.get("physics.edge_double"):
        from ser.edge2_gpu import Edge2Engine
        eng2 = Edge2Engine(m["V"], m["T"], batch=int(P.get("physics.gpu_batch")))
    for band in bands:                                # the peak directions of S2 must be those of this run
        bs = s1_po.band_set(m, band)
        if (f"peak_az_deg_{band}" not in z2 or not np.array_equal(z2[f"peak_az_deg_{band}"], bs["peak_az"])
                or not np.array_equal(z2[f"peak_el_deg_{band}"], bs["peak_el"])):
            raise RuntimeError(f"{s2p}: band {band} computed with other narrow-peak directions; run s2_sbr.py "
                               f"--bands {band} {name} first")
    res, stats = {}, {}
    t_all = time.perf_counter()
    # double diffraction in the step counter (user, 2 Dec 2026: in Ku it is most of the stage and showed nothing):
    # its runs (one per edge group, one per pair of groups) and their chunks counted before the first band
    dd = {}
    if eng2 is not None:
        pr.total += len(bands)
        for band in bands:
            pr.step(f"{name}: planning the double diffraction ({band})")
            f = po.band_freqs(P, band)
            seg2 = ED.segments(ed, float(P.get("physics.edge_pair_segment_lambda")) * po.C0 / (P.bands()[band][1] * 1e9))
            c2 = g2 = None
            if m.get("tri_mat") is not None:
                from ser import materials as MT
                c2, g2 = MT.edge_groups(m["tri_mat"], seg2["fa"], seg2["fb"], MT.library(P), m["mat_names"], f)
            if c2 is None or (len(g2) == 1 and np.allclose(g2[0][1], 1.0)):
                masks = [None]
            else:
                K = len(g2)
                masks = [c2 == ci for ci in range(K)] + [(c2 == ci) | (c2 == di) for ci in range(K) for di in range(ci + 1, K)]
            sub_ = lambda sg, sel: sg if sel is None else {kk: v[sel] for kk, v in sg.items()}
            nF = len(s1_po.band_set(m, band)["first"])
            chunks = [eng2.n_chunks(nF, len(f), sub_(seg2, mk)) for mk in masks]
            dd[band] = dict(seg2=seg2, c2=c2, g2=g2, chunks=chunks, run=0)
            pr.total += sum(chunks)
        pr.note(f"{name}: double diffraction planned, chunks per band: " +
                ", ".join(f"{b} {sum(d['chunks'])} ({len(d['chunks'])} runs)" for b, d in dd.items()))
    for band in bands:
        bs = s1_po.band_set(m, band)                  # grid + fine zones + this band's peak directions
        Fi = bs["first"]
        M = symmetry_bases(bs["U"], bs["Hs"], bs["Vs"], Fi, bs["inv"], m["mats"])
        planned = math.ceil(len(Fi) / int(P.get("physics.gpu_batch")))  # the chunks counted in main()
        f = po.band_freqs(P, band)
        lmax = float(P.get("physics.edge_segment_lambda")) * po.C0 / (P.bands()[band][1] * 1e9)
        seg = ED.segments(ed, lmax)
        args = (bs["U"][Fi], bs["Hs"][Fi], bs["Vs"][Fi], f)
        # materials (step M4): the pieces in classes of the materials of their two faces, each class weighted
        cls, keys, W = None, [(0, 0)], [np.ones(len(f), complex)]
        if m.get("tri_mat") is not None:
            from ser import materials as MT
            lib_ = MT.library(P)
            cls, grp = MT.edge_groups(m["tri_mat"], seg["fa"], seg["fb"], lib_, m["mat_names"], f)
            keys, W = [g_[0] for g_ in grp], [g_[1] for g_ in grp]
        sub = lambda sg, sel: {kk: v[sel] for kk, v in sg.items()}
        if cls is None or (len(keys) == 1 and np.allclose(W[0], 1.0)):          # one class of weight 1: as before
            Se, vis, sec = eng.run(*args, seg, lambda j, n, b=band: pr.chunk_step(f"{name} {b}: chunk {j}/{n}", j, n, planned))
        else:
            Se, vis, sec = 0, 0, 0.0
            for ci in range(len(keys)):
                S_, v_, s_ = eng.run(*args, sub(seg, cls == ci),
                                     (lambda j, n, b=band: pr.chunk_step(f"{name} {b}: chunk {j}/{n}", j, n, planned))
                                     if ci == 0 else None)
                Se, vis, sec = Se + W[ci][None, :, None, None] * S_, vis + v_, sec + s_
        npair, sec2, used = 0, 0.0, np.zeros(1)
        Sdd = np.zeros_like(Se)
        if eng2 is not None:
            seg2 = dd[band]["seg2"]
            rmin = float(P.get("physics.edge_pair_min_lambda")) * po.C0 / (P.bands()[band][1] * 1e9)
            D = dd[band]
            R = len(D["chunks"])

            def note(j, n, b=band, D=D, R=R):             # one counted step per chunk, named by run and band
                if j == 1:                                # next run with pairs (a run without any reports nothing)
                    D["run"] += 1
                    while D["run"] <= R and D["chunks"][D["run"] - 1] == 0:
                        D["run"] += 1
                r = D["run"]
                planned_ = D["chunks"][r - 1] if r - 1 < R else n
                pr.chunk_step(f"{name} double diffraction {r}/{R} {b}: chunk {j}/{n}", j, n, planned_)
            if cls is None or (len(keys) == 1 and np.allclose(W[0], 1.0)):
                Sdd, used, npair, sec2 = eng2.run(*args, seg2, note, rmin)
            else:
                # pairs inside a class c weighted w_c^2, across classes c, d by w_c w_d: S(c u d) - S(c) - S(d)
                c2, g2 = D["c2"], D["g2"]
                k2, W2 = [g_[0] for g_ in g2], [g_[1] for g_ in g2]
                single = {}
                for ci in range(len(k2)):
                    single[ci] = eng2.run(*args, sub(seg2, c2 == ci), note, rmin)
                Sdd = sum(W2[ci][None, :, None, None] ** 2 * single[ci][0] for ci in range(len(k2)))
                used = sum(single[ci][1] for ci in range(len(k2)))
                npair = sum(single[ci][2] for ci in range(len(k2)))
                sec2 = sum(single[ci][3] for ci in range(len(k2)))
                for ci in range(len(k2)):
                    for di in range(ci + 1, len(k2)):
                        both = eng2.run(*args, sub(seg2, (c2 == ci) | (c2 == di)), note, rmin)
                        cross = both[0] - single[ci][0] - single[di][0]
                        Sdd = Sdd + (W2[ci] * W2[di])[None, :, None, None] * cross
                        npair += both[2] - single[ci][2] - single[di][2]
                        sec2 += both[3]
                        used = used + both[1] - single[ci][1] - single[di][1]
            if P.get("physics.reciprocity") == "average":
                x = 0.5 * (Sdd[..., 0, 1] + Sdd[..., 1, 0])
                Sdd[..., 0, 1] = x
                Sdd[..., 1, 0] = x
        Sa = expand((Se + Sdd).astype(np.complex64), bs["inv"], M)
        Sd = expand(Sdd.astype(np.complex64), bs["inv"], M)
        res[band] = (f, Sa[:m["n_main"]].reshape(m["shape"] + Sa.shape[1:]), Sa[m["n_main"]:bs["n_fix"]],
                     Sd[:m["n_main"]].reshape(m["shape"] + Sd.shape[1:]), Sa[bs["n_fix"]:])
        stats[band] = dict(nseg=len(seg["mid"]), lmax=lmax, vis=float(np.mean(vis)), wall=sec, npair=npair,
                           used=float(np.mean(used)), wall2=sec2,
                           classes=[(kk, float(seg["length"][cls == ci].sum()) if cls is not None else float(seg["length"].sum()),
                                     W[ci][len(f) // 2]) for ci, kk in enumerate(keys)])
    pr.step(f"{name}: writing results, report, maps")
    G = m["G"]
    sv = dict(**current(P, name, "S3"), version=__version__, az_deg=G["az"], el_deg=G["el"], cone_az_deg=G["cone_az"],
              cone_el_deg=G["cone_el"], centre_obj_m=m["centre"], symmetries_used=np.array(m["syms"], dtype=str),
              frame=np.array([P.get("frame.nose_axis"), P.get("frame.az90_axis"), P.get("frame.el90_axis")]),
              note=np.array("S_<band> = S2 total + Se_<band> (edge fringe correction); S[..., f, i, j]: i receive, "
                            "j transmit, 0 H, 1 V; sigma = 4 pi |S|^2; phase reference = centre_obj_m"))
    tot = {}
    for band, (f, Sm, Sc, Sd, Sp) in res.items():
        St, Sct = z2[f"S_{band}"] + Sm, z2[f"S_cone_{band}"] + Sc
        tot[band] = (f, St, Sct)
        sv[f"f_{band}_hz"], sv[f"S_{band}"], sv[f"S_cone_{band}"] = f, St, Sct
        sv[f"Se_{band}"], sv[f"Se_cone_{band}"], sv[f"Sdd_{band}"] = Sm, Sc, Sd
        sv[f"S_peak_{band}"], sv[f"Se_peak_{band}"] = z2[f"S_peak_{band}"] + Sp, Sp
        bs = s1_po.band_set(m, band)
        sv[f"peak_az_deg_{band}"], sv[f"peak_el_deg_{band}"] = bs["peak_az"], bs["peak_el"]
    from ser.stamp import save_bands
    kept = save_bands(os.path.join(out_dir, f"{name}_S3.npz"), sv, list(res), P)
    pngs = s1_po.maps(P, name, out_dir, G, tot, "S3", LABEL, ("HH", "VV", "HV"))
    w = np.cos(np.radians(G["el"]))[:, None] * np.ones(len(G["az"]))[None, :]
    c = ed["counts"]
    r = [f"# S3 -- {name}: edge (fringe) correction added to S2", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; method {P.get('physics.edge_method')}; "
         f"symmetries used: {s1_po.syms_text(m)}; {s1_po.materials_text(P, m)}; {s1_po.peaks_text(m, list(res))}; GPU (NVIDIA Warp); total {(time.perf_counter() - t_all) / 60:.2f} min; "
         f"bands computed in this run: {', '.join(res)}{'; kept from an earlier run: ' + ', '.join(kept) if kept else ''}.", "",
         "## Edges", "",
         f"Sharp convex edges (normals >= {P.get('physics.sharp_edge_deg')} deg apart): {c['convex']} ({c['length_convex_m']:.1f} m); "
         f"open-sheet edges: {c['open']} ({c['length_open_m']:.1f} m). Left out: concave {c['concave_left_out']}, cracks "
         f"{c['cracks_left_out']}, edges of more than two faces {c['multi_face_left_out']}.", "",
         "| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |",
         "|---|---|---|---|---|---|---|---|"]
    for band, s in stats.items():
        r.append(f"| {band} | {s['lmax'] * 1e3:.1f} | {s['nseg']} | {s['vis']:.0f} | {s['wall']:.1f} | {s['npair']} | "
                 f"{s['used']:.0f} | {s['wall2']:.1f} |")
    if m.get("tri_mat") is not None:                  # edges by material (step M4)
        from ser import materials as MT
        pw_ = MT.edge_powers(P)
        r += ["", "## Edges by material (fringe terms of a perfect conductor times w = (q_a + q_b) / 2, q = rho^p, rho = "
              f"-(gamma_TE + gamma_TM) / 2 at normal incidence, p = {pw_['transparent']:g} for the transparent types, "
              f"{pw_['opaque']:g} for the others (physics.edge_rho_power); first-order approximation)", "",
              "| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |", "|---|---|---|---|---|"]
        for band, s_ in stats.items():
            for kk_, ln, w_ in s_["classes"]:
                fc = "; ".join(m["mat_names"][ka] + (" / " + m["mat_names"][kb] if kb >= 0 else " (open sheet edge)")
                               for ka, kb in (kk_ if isinstance(kk_, list) else [kk_]))
                r.append(f"| {band} | {fc} | {ln:.3f} | {w_.real:+.3f} {w_.imag:+.3f}j | {10 * np.log10(max(abs(w_) ** 2, 1e-30)):+.2f} |")
    r += ["", "## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)", "",
          "| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for band, (f, St, _) in tot.items():
        ic = len(f) // 2
        for pol in ("HH", "VV", "HV"):
            a, b = "HV".index(pol[0]), "HV".index(pol[1])
            s2 = db(4 * np.pi * np.abs(z2[f"S_{band}"][:, :, ic, a, b]) ** 2)
            s3 = db(4 * np.pi * np.abs(St[:, :, ic, a, b]) ** 2)
            se = db(4 * np.pi * np.abs(res[band][1][:, :, ic, a, b]) ** 2)
            sd = db(4 * np.pi * np.abs(res[band][3][:, :, ic, a, b]) ** 2)
            q5 = lambda x: x.ravel()[np.argsort(x.ravel())][np.searchsorted(np.cumsum(w.ravel()[np.argsort(x.ravel())]), 0.05 * w.sum())]
            r.append(f"| {band} | {pol} | {wmedian(s2, w):.1f} | {wmedian(s3, w):.1f} | {q5(s2):.1f} | {q5(s3):.1f} | "
                     f"{s2.min():.1f} | {s3.min():.1f} | {s3.max():.1f} | {wmedian(se, w):.1f} | {wmedian(sd, w):.1f} |")
    # the RCS along the frequencies of each band (user, 2 Dec 2026: 2-18 GHz in sub-bands): mean over the directions
    # (solid-angle weighted, linear power) and median, per frequency
    r += ["", "## RCS against frequency, S3 (dBsm over the az / el grid, solid-angle weighted: mean of the power, median)", "",
          "| Band | f (GHz) | Mean HH | Mean VV | Mean HV | Median HH | Median VV | Median HV |",
          "|---|---|---|---|---|---|---|---|"]
    for band, (f, St, _) in tot.items():
        for i_f in range(len(f)):
            p_ = {pol: 4 * np.pi * np.abs(St[:, :, i_f, "HV".index(pol[0]), "HV".index(pol[1])]) ** 2 for pol in ("HH", "VV", "HV")}
            mean_ = {k: 10 * np.log10(max(float((v * w).sum() / w.sum()), 1e-30)) for k, v in p_.items()}
            med_ = {k: wmedian(db(v), w) for k, v in p_.items()}
            r.append(f"| {band} | {f[i_f] / 1e9:.3f} | " + " | ".join(f"{mean_[k]:.1f}" for k in ("HH", "VV", "HV")) +
                     " | " + " | ".join(f"{med_[k]:.1f}" for k in ("HH", "VV", "HV")) + " |")
    r += ["", "Maps: " + ", ".join(f"`{p}`" for p in pngs) + "."]
    from ser.report import merge_kept
    md = os.path.join(out_dir, f"{name}_S3.md")
    r = merge_kept(md, r, kept, list(P.bands()))          # the bands kept from the earlier run stay in the report
    with open(md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")


def main(argv):
    P = load()
    from ser.stages import take_bands
    bands, argv = take_bands(P, argv)
    names = argv or list(P.get("models.names"))
    out = OP.root(P)
    pr = Progress(1, os.path.join(OP.common(out, "S3", make=True), "progress.txt"))
    pr.start_prep()                                   # the preparation shown step by step (user, 3 Dec 2026)
    prep = {n: s1_po.prepare(P, n, lambda t, n=n: pr.step(f"{n}: preparing, {t}")) for n in names}
    bat = int(P.get("physics.gpu_batch"))
    pr.set_total(sum(2 + s1_po.n_chunks_bands(P, m, bands, bat) for m in prep.values()))
    for n in names:
        run_model(P, n, pr, OP.sdir(out, n, "S3", make=True), prep[n], bands)
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
