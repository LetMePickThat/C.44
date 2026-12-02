"""Fine sweep of a model (review of 3 Dec 2026, item 3; user: 0.05 deg in S, 0.01 deg in Ku): the S2 + S3 engines
(SBR with materials, edges by material class, double diffraction) on chosen windows, no symmetry, then the fine
maximum of each window against the maximum at the whole-degree points of the same run.
  python fine_sweep.py MODEL OUTDIR"""
import os, sys, time, math
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # SER_CALCULATOR
sys.path.insert(0, ROOT); os.chdir(ROOT)
from ser.params import load
from ser import frame as F, po, edges as ED, outpaths as OP
from ser.progress import Progress
import s1_po, s2_sbr

name, outd = sys.argv[1], sys.argv[2]
STEP = {"S": 0.05, "Ku": 0.01}
# windows: (label, plane, centre psi, half width); el0: az = psi, el 0; az0_180: psi = el over the top (psi 90 = el +90,
# psi > 90 = az 180, el 180 - psi), psi -90 = el -90 (bottom)
WIN = [("edge normal az 67.5", "el0", 67.5, 3), ("edge normal az 112.5", "el0", 112.5, 3),
       ("edge normal az 247.5", "el0", 247.5, 3), ("edge normal az 292.5", "el0", 292.5, 3),
       ("top specular el +90", "az0_180", 90.0, 2), ("bottom specular el -90", "az0_180", -90.0, 2)]


def az_el(plane, psi):
    psi = np.asarray(psi, float)
    if plane == "el0":
        return psi % 360, np.zeros_like(psi)
    az = np.where(np.abs(psi) <= 90, 0.0, 180.0)
    el = np.where(psi > 90, 180 - psi, np.where(psi < -90, -180 - psi, psi))
    return az, el


P = load()
m = s1_po.prepare(P, name)
B = F.basis(P)
nb = int(P.get("physics.max_bounces"))
bands = ["S", "Ku"]
dirs = {}
for b in bands:
    A, E, idx = [], [], []
    for k, (lab, pl, c, hw) in enumerate(WIN):
        psi = np.arange(c - hw, c + hw + 1e-9, STEP[b])
        a, e = az_el(pl, psi)
        A.append(a); E.append(e); idx.append(np.full(len(psi), k))
    dirs[b] = (np.concatenate(A), np.concatenate(E), np.concatenate(idx))
bat = int(P.get("physics.gpu_batch"))
pr = Progress(sum(3 * math.ceil(len(dirs[b][0]) / bat) + 2 for b in bands), os.path.join(outd, "fine_sweep_progress.txt"))
sbr = s2_sbr.engine(P, m)
from ser.edge_gpu import EdgeEngine
from ser.edge2_gpu import Edge2Engine
from ser import materials as MT
eng = EdgeEngine(m["V"], m["T"], batch=bat)
eng2 = Edge2Engine(m["V"], m["T"], batch=bat)
ed = ED.extract(m["V"], m["T"], float(P.get("physics.sharp_edge_deg")))
lib = MT.library(P)
sub = lambda sg, sel: {kk: v[sel] for kk, v in sg.items()}
res = {}
for b in bands:
    az, el, wi = dirs[b]
    U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, az, el))
    f = po.band_freqs(P, b)
    ftop = P.bands()[b][1] * 1e9
    cb = lambda j, n, s=b: pr.chunk_step(f"{name} fine {s}: chunk {j}/{n}", j, n, n)
    pr.step(f"{b}: SBR, {len(U)} directions")
    Sb, *_ = sbr.run(U, Hs, Vs, f, po.ray_spacing(P, b), m["corners"], nb, cb)
    S2 = Sb.sum(1)
    pr.step(f"{b}: edges")
    seg = ED.segments(ed, float(P.get("physics.edge_segment_lambda")) * po.C0 / ftop)
    cls, grp = MT.edge_groups(m["tri_mat"], seg["fa"], seg["fb"], lib, m["mat_names"], f)
    Se = 0
    for ci, g_ in enumerate(grp):
        S_, *_ = eng.run(U, Hs, Vs, f, sub(seg, cls == ci), None)
        Se = Se + g_[1][None, :, None, None] * S_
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
    res[b] = dict(f=f, az=az, el=el, wi=wi, S=S2 + Se + Sdd, S2=S2)
np.savez(os.path.join(outd, f"{name}_fine.npz"), **{f"{k}_{b}": v for b, d in res.items() for k, v in d.items()})

# fine maximum against the points of the 1 deg grid (whole psi) of the same computation: the gap is the sampling alone
db = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))
L = [f"# Fine sweep of {name} (S {STEP['S']} deg, Ku {STEP['Ku']} deg) against the 1 deg points of the same run", "",
     "Max over the window, dBsm; 'all f' = max over the 11 frequencies of the band; 1 deg = the whole-degree points only.", "",
     "| Band | Window | Pol | Fine, centre f (at psi) | 1 deg, centre f | Gap (dB) | Fine, all f | 1 deg, all f | Gap (dB) |", "|---|---|---|---|---|---|---|---|---|"]
for b, d in res.items():
    ic = len(d["f"]) // 2
    L.append(f"| {b} | centre f = {d['f'][ic] / 1e9:.3f} GHz | | | | | | | |")
    for k, (lab, pl, c, hw) in enumerate(WIN):
        sel = d["wi"] == k
        psi = np.arange(c - hw, c + hw + 1e-9, STEP[b])
        whole = np.abs(psi - np.round(psi)) < 1e-6
        Sw = d["S"][sel]
        for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1))):
            x = db(Sw[:, :, i, j])
            fc, gc = x[:, ic].max(), x[whole, ic].max()
            fa, ga = x.max(), x[whole].max()
            L.append(f"| {b} | {lab} | {pol} | {fc:.1f} ({psi[int(np.argmax(x[:, ic]))]:.2f}) | {gc:.1f} | {fc - gc:+.1f} | {fa:.1f} | {ga:.1f} | {fa - ga:+.1f} |")
open(os.path.join(outd, f"{name}_fine.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
pr.done()
