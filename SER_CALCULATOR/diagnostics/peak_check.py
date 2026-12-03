"""Check of the 0.25 deg default step on a satellite (work 1, user 3 Dec 2026): around the strongest peaks of the
stored S3 result (S_<band>, centre frequency, HH and VV, local maxima of the az / el grid at least SEP_DEG apart),
a fine 2D window (step FINE_DEG, half width HALF_DEG, a multiple of the grid step so that the window holds the grid
nodes) computed with the same S2 + S3 engines as diagnostics/fine_sweep.py; per peak: the fine maximum against the
maximum at the grid nodes of the same run (the sampling loss alone), and the grid nodes of the run against the
stored result (the run reproduces the stage). No symmetry used. Writes out/<model>/S3/<model>_peak_check_<band>.md
and a progress file.
  python diagnostics/peak_check.py MODEL BAND [N_PEAKS]"""
import os, sys, time, math
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
from ser.params import load
from ser import frame as F, po, edges as ED, stamp as ST
from ser.progress import Progress
import s1_po, s2_sbr

name, band = sys.argv[1], sys.argv[2]
NPK = int(sys.argv[3]) if len(sys.argv) > 3 else 20
FINE_DEG = 0.025
SEP_DEG = 2.0
P = load()
g = ST.model_grid(P, name)
HALF_DEG = 1.5 * g
outd = os.path.join("out", name, "S3")
z = np.load(os.path.join(outd, f"{name}_S3.npz"))
az0, el0 = z["az_deg"], z["el_deg"]
Sst = z[f"S_{band}"]                                   # (el, az, f, 2, 2)
fst = z[f"f_{band}_hz"]
ic = len(fst) // 2
db = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))

# strongest local maxima (3 x 3, az wraps), HH and VV at the centre frequency
peaks = []
for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1))):
    X = db(Sst[:, :, ic, i, j])
    loc = np.ones_like(X, bool)
    for de in (-1, 0, 1):
        for da in (-1, 0, 1):
            if de == 0 and da == 0:
                continue
            Y = np.roll(X, da, 1)
            Y = np.roll(Y, de, 0)
            if de == 1:
                Y[0] = -np.inf
            if de == -1:
                Y[-1] = -np.inf
            loc &= X >= Y
    ie, ia = np.nonzero(loc)
    for e_, a_ in zip(ie, ia):
        peaks.append((X[e_, a_], pol, el0[e_], az0[a_]))
peaks.sort(key=lambda t: -t[0])
B0 = F.basis(P)
uvec = lambda a_, e_: np.asarray(F.obj_vectors(B0, np.array([a_]), np.array([e_]))[0], float).reshape(3)
chosen = []
for v, pol, e_, a_ in peaks:
    if abs(e_) > 89.0:                                 # the poles: az is degenerate there
        continue
    if all(np.degrees(np.arccos(np.clip(np.dot(uvec(a_, e_), uvec(a2, e2)), -1, 1))) > SEP_DEG for _, _, e2, a2 in chosen):
        chosen.append((v, pol, e_, a_))
    if len(chosen) >= NPK:
        break
del Sst

n = int(round(HALF_DEG / FINE_DEG))
off = np.arange(-n, n + 1) * FINE_DEG
A, E, W = [], [], []
for k, (v, pol, e_, a_) in enumerate(chosen):
    oa, oe = np.meshgrid(off, off)
    A.append((a_ + oa.ravel()) % 360)
    E.append(np.clip(e_ + oe.ravel(), -90, 90))
    W.append(np.full(oa.size, k))
az, el, wi = np.concatenate(A), np.concatenate(E), np.concatenate(W)
node = np.concatenate([((np.abs(np.round(oa.ravel() / g) * g - oa.ravel()) < 1e-9) &
                        (np.abs(np.round(oe.ravel() / g) * g - oe.ravel()) < 1e-9)) for _ in chosen
                       for oa, oe in [np.meshgrid(off, off)]])

m = s1_po.prepare(P, name)
B = F.basis(P)
nb = int(P.get("physics.max_bounces"))
bat = int(P.get("physics.gpu_batch"))
pr = Progress(3 * math.ceil(len(az) / bat) + 3, os.path.join(outd, f"{name}_peak_check_{band}_progress.txt"))
sbr = s2_sbr.engine(P, m)
from ser.edge_gpu import EdgeEngine
from ser.edge2_gpu import Edge2Engine
from ser import materials as MT
eng = EdgeEngine(m["V"], m["T"], batch=bat)
eng2 = Edge2Engine(m["V"], m["T"], batch=bat)
ed = ED.extract(m["V"], m["T"], float(P.get("physics.sharp_edge_deg")))
lib = MT.library(P)
sub = lambda sg, sel: {kk: v[sel] for kk, v in sg.items()}
U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, az, el))
f = po.band_freqs(P, band)
ftop = P.bands()[band][1] * 1e9
cb = lambda j, nn: pr.chunk_step(f"{name} peak check {band}: chunk {j}/{nn}", j, nn, nn)
t0 = time.perf_counter()
pr.step(f"{band}: SBR, {len(U)} directions, {len(chosen)} peaks")
Sb, *_ = sbr.run(U, Hs, Vs, f, po.ray_spacing(P, band), m["corners"], nb, cb)
S2 = Sb.sum(1)
pr.step(f"{band}: edges")
seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * po.C0 / ftop)
cls, grp = MT.edge_groups(m["tri_mat"], seg["fa"], seg["fb"], lib, m["mat_names"], f)
Se = 0
for ci, g_ in enumerate(grp):
    S_, *_ = eng.run(U, Hs, Vs, f, sub(seg, cls == ci), None)
    Se = Se + g_[1][None, :, None, None] * S_
pr.step(f"{band}: double diffraction")
seg2 = ED.segments(ed, float(P.get("physics.edge_pair_segment_lambda")) * po.C0 / ftop)
rmin = float(P.get("physics.edge_pair_min_lambda")) * po.C0 / ftop
c2, g2 = MT.edge_groups(m["tri_mat"], seg2["fa"], seg2["fb"], lib, m["mat_names"], f)
W2 = [g_[1] for g_ in g2]
single = {ci: eng2.run(U, Hs, Vs, f, sub(seg2, c2 == ci), None, rmin)[0] for ci in range(len(g2))}
Sdd = sum(W2[ci][None, :, None, None] ** 2 * single[ci] for ci in single)
for ci in range(len(g2)):
    for di in range(ci + 1, len(g2)):
        both = eng2.run(U, Hs, Vs, f, sub(seg2, (c2 == ci) | (c2 == di)), None, rmin)[0]
        Sdd = Sdd + (W2[ci] * W2[di])[None, :, None, None] * (both - single[ci] - single[di])
x = 0.5 * (Sdd[..., 0, 1] + Sdd[..., 1, 0]); Sdd[..., 0, 1] = x; Sdd[..., 1, 0] = x
S = S2 + Se + Sdd
el_s = time.perf_counter() - t0

# reproduction of the stage at the grid nodes
Sst = np.load(os.path.join(outd, f"{name}_S3.npz"))[f"S_{band}"]
ie = np.rint((el[node] - el0[0]) / g).astype(int)
ia = np.rint((az[node] % 360) / g).astype(int) % len(az0)
rep = np.abs(db(S[node][:, ic, 0, 0]) - db(Sst[ie, ia, ic, 0, 0]))
rep_v = np.abs(db(S[node][:, ic, 1, 1]) - db(Sst[ie, ia, ic, 1, 1]))
del Sst

L = [f"# {name}, {band}: peak check of the {g:g} deg step", "",
     f"{len(chosen)} strongest local maxima of the stored S3 result (centre f {f[ic] / 1e9:.3f} GHz, HH / VV, >= {SEP_DEG:g} deg "
     f"apart, poles left out); around each a {2 * HALF_DEG:g} x {2 * HALF_DEG:g} deg window at {FINE_DEG:g} deg, same engines, "
     f"{len(U)} directions, {el_s:.0f} s. Gap = fine max - max at the grid nodes of the same window (sampling loss).", "",
     f"Run against the stored result at the grid nodes, centre f: median {np.median(rep):.2f} dB, 95 % {np.percentile(rep, 95):.2f} dB (HH); "
     f"median {np.median(rep_v):.2f} dB, 95 % {np.percentile(rep_v, 95):.2f} dB (VV).", "",
     "| # | Peak (pol, el, az) | Stored (dBsm) | Fine max, centre f (offset el, az) | Grid nodes | Gap (dB) | Fine all f | Grid all f | Gap (dB) |",
     "|---|---|---|---|---|---|---|---|---|"]
gaps = []
for k, (v, pol, e_, a_) in enumerate(chosen):
    i = 0 if pol == "HH" else 1
    sel = wi == k
    X = db(S[sel][:, :, i, i])
    nd = node[sel]
    oa, oe = (q.ravel() for q in np.meshgrid(off, off))
    j = int(np.argmax(X[:, ic]))
    fc, gc = X[:, ic].max(), X[nd, ic].max()
    fa, ga = X.max(), X[nd].max()
    gaps.append((fc - gc, fa - ga))
    L.append(f"| {k + 1} | {pol}, {e_:+.2f}, {a_:.2f} | {v:.1f} | {fc:.1f} ({oe[j]:+.3f}, {oa[j]:+.3f}) | {gc:.1f} | {fc - gc:+.2f} | "
             f"{fa:.1f} | {ga:.1f} | {fa - ga:+.2f} |")
G = np.array(gaps)
L += ["", f"Sampling loss, centre f: median {np.median(G[:, 0]):.2f} dB, max {G[:, 0].max():.2f} dB; all f: median "
      f"{np.median(G[:, 1]):.2f} dB, max {G[:, 1].max():.2f} dB."]
open(os.path.join(outd, f"{name}_peak_check_{band}.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
pr.done()
