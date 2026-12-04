#!/usr/bin/env python3
"""Edge cross-polarisation split by material class (point 8b of the FR review, user 4 Dec 2026).

S3 adds the first-order edge fringe class by class (classes of the materials of the two faces of each piece, merged
when their weights agree: ser.materials.edge_groups, the rows of the FR_S3.md table), each class weighted by its w, but
it stores only the sum. This script recomputes each class apart, on the 1 deg grid of the extract written by
post_run.py (Documentation/Working_notes/data/<model>_S2_S3_1deg.npz), at the band centre, and reports:

1. Consistency: sum of the weighted classes against the stored first-order edges (Se - Sdd of the extract).
2. Per class: length, |w|^2, solid-angle weighted median of its weighted fringe in HH / VV / HV, share of the sphere
   where it carries more than DOMINANT of the HV power of the edges (incoherent shares of the weighted classes).
3. Effect on S3 HV of removing each class (S3 - w_c S_c): median of S3 HV without it, median change, share of the
   sphere where |change| > 1 dB.
Double diffraction left out (-60 to -77 dBsm on FR, handover of 4 Dec 2026); it stays in the stored S3.

  python diagnostics/edge_hv_classes.py MODEL [BANDS] [--cpu]   (writes Documentation/Working_notes/<model>_edge_hv_classes.md)
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from ser.params import load                                    # noqa: E402
from ser import edges as ED, po, frame as F, outpaths as OP     # noqa: E402
from ser import materials as MT                                 # noqa: E402
from ser.progress import Progress                               # noqa: E402
import s1_po                                                    # noqa: E402

NOTES = os.path.join(ROOT, "Documentation", "Working_notes")
DOMINANT = 0.5        # a class dominates a direction when it carries more than this share of the edge HV power
CHANGE_DB = 1.0       # removing a class matters in a direction when S3 HV changes by more than this
POLS = (("HH", 0, 0), ("VV", 1, 1), ("HV", 0, 1))


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-30))


def wmed(x, w):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, 0.5 * c[-1])])


def label(names, keys):
    """'a / b' per class of a group, 'a (open sheet edge)' for one face."""
    return "; ".join(f"{names[a]} (open sheet edge)" if b < 0 else f"{names[a]} / {names[b]}" for a, b in keys)


def main(name, bands, device):
    P = load()
    t0 = time.perf_counter()
    ext = np.load(os.path.join(NOTES, "data", f"{name}_S2_S3_1deg.npz"))
    m = s1_po.prepare(P, name)
    V, T = m["V"], m["T"]
    if m.get("tri_mat") is None:
        raise RuntimeError(f"{name}: no materials assigned, nothing to split")
    lib, names = MT.library(P), m["mat_names"]
    ed = ED.extract(V, T, float(P.get("physics.sharp_edge_deg")))
    B = F.basis(P)
    az, el = ext["az_deg"], ext["el_deg"]
    AZ, EL = np.meshgrid(az, el)
    U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, AZ.ravel(), EL.ravel()))
    W = np.cos(np.radians(EL.ravel()))
    W = W / W.sum()
    from ser.edge_gpu import EdgeEngine
    batch = int(P.get("physics.gpu_batch"))
    eng = EdgeEngine(V, T, device=device, batch=batch)
    plan = {}
    for band in bands:
        f = po.band_freqs(P, band)
        fc = np.array([float(ext[f"f_{band}_hz"][len(ext[f'f_{band}_hz']) // 2])])
        if abs(fc[0] - f[len(f) // 2]) > 1.0:
            raise RuntimeError(f"{band}: band centre of the extract {fc[0]:.0f} Hz != parameters {f[len(f) // 2]:.0f} Hz")
        seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * po.C0 / (P.bands()[band][1] * 1e9))
        cls, grp = MT.edge_groups(m["tri_mat"], seg["fa"], seg["fb"], lib, names, f)
        plan[band] = (f, fc, seg, cls, grp)
    per = math.ceil(len(U) / batch)
    pr = Progress(sum(len(p[4]) * per for p in plan.values()) + len(bands) + 1,
                  os.path.join(NOTES, f"{name}_edge_hv_classes_progress.txt"))
    pr.note(f"{name}: {len(U)} directions (1 deg), bands {', '.join(bands)}, device {device}")
    L = [f"# {name}: edge cross-polarisation split by material class (point 8b)", "",
         f"Grid of the 1 deg extract (`data/{name}_S2_S3_1deg.npz`, {len(U)} directions), band centre, first-order "
         f"edge fringe recomputed class by class ({device}); classes = the groups of the S3 report "
         f"(ser.materials.edge_groups), each weighted by its w at the band centre; double diffraction left out "
         f"(it stays in S3). Medians solid-angle weighted, dBsm (sigma = 4 pi |S|^2). 'Dominant' = more than "
         f"{100 * DOMINANT:.0f} % of the HV power of the weighted classes (incoherent shares); 'without' = S3 - w_c S_c.", ""]
    for band in bands:
        f, fc, seg, cls, grp = plan[band]
        tb = time.perf_counter()
        sub = lambda sel: {kk: v[sel] for kk, v in seg.items()}
        ic = len(f) // 2
        Sc, wc = [], []
        for ci, (keys, w) in enumerate(grp):
            S_, _, _ = eng.run(U, Hs, Vs, fc, sub(cls == ci),
                               lambda j, n, b=band, c=ci: pr.chunk_step(f"{name} {b}: class {c + 1}/{len(grp)}, chunk {j}/{n}", j, n, per))
            Sc.append(S_[:, 0])
            wc.append(complex(w[ic]))
        pr.step(f"{name} {band}: tables")
        Sw = np.array([w * s for w, s in zip(wc, Sc)])                 # (class, dir, 2, 2)
        Ssum = Sw.sum(0)
        S2 = {p: ext[f"S2_{band}_{p}"].ravel().astype(complex) for p, _, _ in POLS}
        Se = {p: ext[f"Se_{band}_{p}"].ravel().astype(complex) for p, _, _ in POLS}
        Sd = {p: ext[f"Sdd_{band}_{p}"].ravel().astype(complex) for p, _, _ in POLS}
        L += [f"## {band}, {fc[0] / 1e9:.3f} GHz ({len(seg['mid'])} pieces, {len(grp)} classes, "
              f"{time.perf_counter() - tb:.0f} s)", "", "### Consistency with the stored S3", "",
              "| Pol | max |sum - stored| / max |stored| | median |sum - stored| / |stored| | median sum | median stored |",
              "|---|---|---|---|---|"]
        for p, i, j in POLS:
            ref = Se[p] - Sd[p]
            x = Ssum[:, i, j]
            d = np.abs(x - ref)
            L.append(f"| {p} | {d.max() / np.abs(ref).max():.1e} | {np.median(d / (np.abs(ref) + 1e-30)):.1e} | "
                     f"{wmed(db(4 * np.pi * np.abs(x) ** 2), W):.1f} | {wmed(db(4 * np.pi * np.abs(ref) ** 2), W):.1f} |")
        hv = lambda s: s[..., 0, 1]                                    # as the extract (S[..., 0, 1])
        Phv = 4 * np.pi * np.abs(hv(Sw)) ** 2                          # (class, dir)
        share = Phv / (Phv.sum(0, keepdims=True) + 1e-40)
        S3hv = S2["HV"] + Se["HV"]
        m3 = wmed(db(4 * np.pi * np.abs(S3hv) ** 2), W)
        m2 = wmed(db(4 * np.pi * np.abs(S2["HV"]) ** 2), W)
        me = wmed(db(4 * np.pi * np.abs(hv(Ssum)) ** 2), W)
        L += ["", f"S2 HV median {m2:.1f}, S3 HV median {m3:.1f} ({m3 - m2:+.1f} dB), first-order edges HV median "
              f"{me:.1f} dBsm.", "", "### Per class", "",
              "| Class | Length (m) | |w|^2 (dB) | HH med | VV med | HV med | HV dominant | S3 HV med without | "
              "change of the S3 HV med | |change| > 1 dB |", "|---|---|---|---|---|---|---|---|---|---|"]
        rows = []
        for ci, (keys, _) in enumerate(grp):
            ln = float(seg["length"][cls == ci].sum())
            med = {p: wmed(db(4 * np.pi * np.abs(Sw[ci][:, i, j]) ** 2), W)
                   for p, i, j in POLS}
            wo = S3hv - hv(Sw[ci])
            ch = 20 * np.log10((np.abs(wo) + 1e-30) / (np.abs(S3hv) + 1e-30))
            mwo = wmed(db(4 * np.pi * np.abs(wo) ** 2), W)
            rows.append((med["HV"], f"| {label(names, keys)} | {ln:.3f} | {10 * np.log10(abs(wc[ci]) ** 2 + 1e-30):.2f} | "
                         f"{med['HH']:.1f} | {med['VV']:.1f} | {med['HV']:.1f} | {100 * W[share[ci] > DOMINANT].sum():.1f} % | "
                         f"{mwo:.1f} | {mwo - m3:+.2f} | {100 * W[np.abs(ch) > CHANGE_DB].sum():.1f} % |"))
        L += [r for _, r in sorted(rows, key=lambda t: -t[0])]
        L.append("")
        del Sc, Sw, Ssum
    L.append(f"Total {time.perf_counter() - t0:.0f} s.")
    fn = os.path.join(NOTES, f"{name}_edge_hv_classes.md")
    open(fn, "w", encoding="utf-8").write("\n".join(L) + "\n")
    pr.step(f"{name}: report written")
    pr.done()
    print(fn)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0], a[1].split(",") if len(a) > 1 else ["S"], "cpu" if "--cpu" in sys.argv else "cuda:0")
