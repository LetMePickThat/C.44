#!/usr/bin/env python3
"""Effect on a model of the two open limits of the edges (points 10 and 11 of the FR review, framing validated by the
user 4 Dec 2026), on the 1 deg grid of the extract written by post_run.py (Documentation/Working_notes/data/
<model>_S2_S3_1deg.npz) and the S0 mesh; CPU, no recomputation of the model.

Point 10, traveling / guided waves (README known limit 'quiet sectors': the engine is 6-20 dB low near plate tips and
corners). UPPER BOUND of their effect: every straight edge of the model (sharp convex or open sheet edges of
ser.edges.extract, chained into straight lines) at least MIN_LAMBDA wavelengths long at the band centre gets, in the
cone of CONE_DEG about its axis (both ends), an added power
    sigma = |w|^2 (L^2 / pi) 10^(-TW_DB / 10) (p.t_perp)^2 (q.t_perp)^2
(L^2 / pi: the edge-normal peak of the edge; TW_DB: level of the guided-wave return below it, from the MoM of the
67.5 deg diamond tips; t_perp: the edge direction projected across the line of sight, normalised: a current along the
edge radiates that component; w: the S3 weight of the edge's class at the band centre). Added incoherently (no phase),
no shadowing (every edge seen from every direction): an upper bound. Reported: change of the total S3 at the band
centre and of the band-mean S3 (P3b of the extract), share of the sphere where it exceeds 1 / 3 dB, 95 % percentile,
max, per band and polarisation.

Point 11, edge-lobe flanks and nulls (7-21 dB off in the nulls on the plates, cores / flanks within the criteria). Part
of the sphere where it can matter: band centre, edges dominant (|Se|^2 > |S2|^2) and edges counting (|Se|^2 within
EDGE_DB of |S2|^2); band mean, P3b above P2b by > 3 dB / > 10 log10(1 + 10^(-EDGE_DB / 10)) dB; and the deep minima
that survive the band averaging (P3b more than NULL_DB below the median of its 3 x 3 neighbours) among the directions
where the edges count in the band mean: only there could a misplaced edge null show in the tables.

Shares and quantiles solid-angle weighted (cos el).

  python diagnostics/fr_edge_limits.py MODEL [BANDS]    (writes Documentation/Working_notes/<model>_edge_limits.md)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from ser.params import load                                    # noqa: E402
from ser import edges as ED, po, frame as F                     # noqa: E402
from ser import materials as MT                                 # noqa: E402
from ser.progress import Progress                               # noqa: E402
import s1_po                                                    # noqa: E402

NOTES = os.path.join(ROOT, "Documentation", "Working_notes")
# values validated by the user 4 Dec 2026 (framing a-f)
TW_DB = 10.0           # (a) guided-wave return below L^2 / pi (MoM, 67.5 deg diamond tips: -9 dB)
CONE_DEG = 20.0        # (b) half angle of the cone about the edge axis (tips zone of the 3 Dec checks)
MIN_LAMBDA = 2.0       # (c) straight edges at least this many wavelengths long at the band centre
EDGE_DB = 10.0         # (f) the edges 'count' when within this of S2 (= checks.s3_lobe_flank_db)
# technical values of the script (proposed, shown to the user before the run)
STRAIGHT_DEG = 1.0     # consecutive mesh edges chained into one straight line when within this of the line's direction
NULL_DB = 10.0         # a band-mean minimum 'survives' when this far below the median of its 3 x 3 neighbours
POLS = (("HH", 0, 0), ("VV", 1, 1), ("HV", 0, 1))
BANDS = ("S", "C", "X", "Ku")


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-30))


def wq(x, w, q):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][min(np.searchsorted(c, q * c[-1]), len(x) - 1)])


def straight_lines(ed, cls):
    """Chain the mesh edges into straight lines: same class, sharing a vertex, every piece within STRAIGHT_DEG of the
    line's chord. Greedy, longest pieces first. Returns [(L, t, class)]."""
    p1, p2 = ed["p1"], ed["p2"]
    allp = np.concatenate([p1, p2])
    _, vid = np.unique(np.round(allp, 7), axis=0, return_inverse=True)
    vid = vid.ravel()
    a, b = vid[: len(p1)], vid[len(p1):]
    inc = {}
    for i, (x, y) in enumerate(zip(a, b)):
        inc.setdefault(x, []).append(i)
        inc.setdefault(y, []).append(i)
    ln = np.linalg.norm(p2 - p1, axis=1)
    t = (p2 - p1) / np.maximum(ln, 1e-300)[:, None]
    cos_tol = np.cos(np.radians(STRAIGHT_DEG))
    used = np.zeros(len(p1), bool)
    lines = []
    for s in np.argsort(-ln):
        if used[s]:
            continue
        used[s] = True
        ends = [[a[s], p1[s]], [b[s], p2[s]]]                     # free vertex id and point at each end of the chain
        d = t[s].copy()
        grown = True
        while grown:
            grown = False
            for e in range(2):
                v = ends[e][0]
                for j in inc.get(v, ()):
                    if used[j] or cls[j] != cls[s]:
                        continue
                    if abs(float(t[j] @ d)) < cos_tol:
                        continue
                    nv, npnt = (b[j], p2[j]) if a[j] == v else (a[j], p1[j])
                    q0, q1 = (npnt, ends[1][1]) if e == 0 else (ends[0][1], npnt)
                    c = q1 - q0
                    cn = np.linalg.norm(c)
                    if cn <= 0 or abs(float(t[j] @ c) / cn) < cos_tol:
                        continue
                    used[j] = True
                    ends[e] = [nv, npnt]
                    d = c / cn
                    grown = True
                    break
        c = ends[1][1] - ends[0][1]
        L = float(np.linalg.norm(c))
        lines.append((L, c / max(L, 1e-300), int(cls[s])))
    return lines


def tw_power(U, Hs, Vs, lines, w2, lam):
    """Added guided-wave power (dir, pol) of the straight lines >= MIN_LAMBDA lam, sigma in m^2."""
    out = np.zeros((len(U), 3))
    cos_c = np.cos(np.radians(CONE_DEG))
    n_used, L_used = 0, 0.0
    for L, t, c in lines:
        if L < MIN_LAMBDA * lam or w2[c] <= 0:
            continue
        n_used += 1
        L_used += L
        ct = U @ t
        sel = np.abs(ct) >= cos_c
        if not sel.any():
            continue
        tp = t[None, :] - ct[sel, None] * U[sel]
        tp /= np.maximum(np.linalg.norm(tp, axis=1, keepdims=True), 1e-300)
        ah, av = (Hs[sel] * tp).sum(1), (Vs[sel] * tp).sum(1)
        s0 = w2[c] * L * L / np.pi * 10 ** (-TW_DB / 10)
        for k, (x, y) in enumerate(((ah, ah), (av, av), (ah, av))):
            out[sel, k] += s0 * x * x * y * y
    return out, n_used, L_used


def change_rows(ref_db, add, W):
    ch = db(10 ** (ref_db / 10) + add) - ref_db
    return (f"{100 * W[ch > 1].sum():.2f} % | {100 * W[ch > 3].sum():.2f} % | {wq(ch, W, 0.95):.2f} | "
            f"{ch.max():.1f}")


def neighbour_median(P):
    """Median of the 3 x 3 neighbours (azimuth wraps, elevation clamped) of a (el, az) map."""
    st = []
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di == 0 and dj == 0:
                continue
            x = np.roll(P, dj, axis=1)
            x = np.concatenate([x[:1], x, x[-1:]])[1 + di: 1 + di + P.shape[0]]
            st.append(x)
    return np.median(np.array(st), axis=0)


def main(name, bands):
    P = load()
    t0 = time.perf_counter()
    pr = Progress(3 + 2 * len(bands), os.path.join(NOTES, f"{name}_edge_limits_progress.txt"))
    pr.step(f"{name}: extract and mesh")
    ext = np.load(os.path.join(NOTES, "data", f"{name}_S2_S3_1deg.npz"))
    m = s1_po.prepare(P, name)
    V, T = m["V"], m["T"]
    lib, names = MT.library(P), m["mat_names"]
    ed = ED.extract(V, T, float(P.get("physics.sharp_edge_deg")))
    tri_mat = m["tri_mat"] if m.get("tri_mat") is not None else np.zeros(len(T), int)
    if m.get("tri_mat") is None:
        names = [MT.default_material(P)]
    cls, keys = MT.edge_classes(tri_mat, ed["fa"], ed["fb"])
    pr.step(f"{name}: straight lines ({len(ed['p1'])} mesh edges)")
    lines = straight_lines(ed, cls)
    Ls = np.array([x[0] for x in lines])
    B = F.basis(P)
    az, el = ext["az_deg"], ext["el_deg"]
    AZ, EL = np.meshgrid(az, el)
    U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, AZ.ravel(), EL.ravel()))
    W = np.cos(np.radians(EL.ravel()))
    W = W / W.sum()
    c = ed["counts"]
    L = [f"# {name}: effect of the open edge limits (points 10 and 11 of the review)", "",
         f"Grid of the 1 deg extract (`data/{name}_S2_S3_1deg.npz`, {len(U)} directions); shares, percentiles "
         f"solid-angle weighted; dBsm, sigma = 4 pi |S|^2. Values validated by the user 4 Dec 2026: TW_DB {TW_DB:g} dB, "
         f"cone {CONE_DEG:g} deg, edges >= {MIN_LAMBDA:g} lambda, EDGE_DB {EDGE_DB:g} dB; script values: straight "
         f"lines within {STRAIGHT_DEG:g} deg, surviving minima {NULL_DB:g} dB under the 3 x 3 median.", "",
         f"Edges: {c['convex']} convex ({c['length_convex_m']:.2f} m) + {c['open']} open ({c['length_open_m']:.2f} m) "
         f"mesh edges -> {len(lines)} straight lines; longest {Ls.max():.3f} m; lines >= 0.1 / 0.2 / 0.5 m: "
         f"{(Ls >= 0.1).sum()} / {(Ls >= 0.2).sum()} / {(Ls >= 0.5).sum()}.", ""]
    L10 = ["## Point 10: guided waves, upper bound (added incoherently, no shadowing)", "",
           "Change of the total = 10 log10(1 + sigma_tw / sigma_S3); 'centre' against S3 at the band centre, 'band "
           "mean' against P3b.", "",
           "| Band | lines used (length) | Pol | centre > 1 dB | > 3 dB | 95 % (dB) | max (dB) | band mean > 1 dB | "
           "> 3 dB | 95 % (dB) | max (dB) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    L11 = ["## Point 11: where the edge lobes (flanks, nulls) can matter", "",
           f"Centre: edges dominant |Se|^2 > |S2|^2, counting |Se|^2 > |S2|^2 - {EDGE_DB:g} dB. Band mean: P3b - P2b > 3 dB "
           f"(edges dominant) / > {10 * np.log10(1 + 10 ** (-EDGE_DB / 10)):.2f} dB (counting). Surviving minima: P3b "
           f"more than {NULL_DB:g} dB under the median of its 3 x 3 neighbours, among the directions where the edges "
           f"count in the band mean (share of the sphere).", "",
           "| Band | Pol | centre dominant | centre counting | band mean dominant | band mean counting | "
           "surviving minima (all) | surviving minima where edges count |", "|---|---|---|---|---|---|---|---|"]
    for band in bands:
        f = po.band_freqs(P, band)
        fc = float(ext[f"f_{band}_hz"][len(ext[f"f_{band}_hz"]) // 2])
        lam = po.C0 / fc
        pr.step(f"{name} {band}: guided-wave bound")
        w2 = np.array([abs(MT.edge_weight(lib, names, k, [fc])[0]) ** 2 for k in keys])
        add, n_used, L_used = tw_power(U, Hs, Vs, lines, w2, lam)
        pr.step(f"{name} {band}: tables")
        thr = 10 * np.log10(1 + 10 ** (-EDGE_DB / 10))
        for k, (p, _, _) in enumerate(POLS):
            S2 = ext[f"S2_{band}_{p}"].ravel().astype(complex)
            Se = ext[f"Se_{band}_{p}"].ravel().astype(complex)
            P3c = db(4 * np.pi * np.abs(S2 + Se) ** 2)
            P2b = ext[f"P2b_{band}_{p}_dbsm"].astype(float)
            P3b = ext[f"P3b_{band}_{p}_dbsm"].astype(float)
            L10.append(f"| {band} | {n_used} ({L_used:.2f} m) | {p} | {change_rows(P3c, add[:, k], W)} | "
                       f"{change_rows(P3b.ravel(), add[:, k], W)} |")
            e2, s2 = np.abs(Se) ** 2, np.abs(S2) ** 2
            dom, cnt = e2 > s2, e2 > s2 * 10 ** (-EDGE_DB / 10)
            dd = (P3b - P2b).ravel()
            bdom, bcnt = dd > 3.0, dd > thr
            surv = (P3b < neighbour_median(P3b) - NULL_DB).ravel()
            L11.append(f"| {band} | {p} | {100 * W[dom].sum():.1f} % | {100 * W[cnt].sum():.1f} % | "
                       f"{100 * W[bdom].sum():.1f} % | {100 * W[bcnt].sum():.1f} % | {100 * W[surv].sum():.2f} % | "
                       f"{100 * W[surv & bcnt].sum():.2f} % |")
    L += L10 + [""] + L11 + ["", f"Total {time.perf_counter() - t0:.0f} s."]
    fn = os.path.join(NOTES, f"{name}_edge_limits.md")
    open(fn, "w", encoding="utf-8").write("\n".join(L) + "\n")
    pr.step(f"{name}: report written")
    pr.done()
    print(fn)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0], a[1].split(",") if len(a) > 1 else list(BANDS))
