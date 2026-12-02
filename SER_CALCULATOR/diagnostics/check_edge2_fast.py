"""Point 1 check (user 3 Dec 2026): double diffraction, former kernel against the fast one, same pieces, same pairs,
on a sample of directions of several models and bands: result gap and speed. Step counter in the progress file."""
import os, sys, time, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # SER_CALCULATOR
sys.path.insert(0, ROOT); os.chdir(ROOT)
from ser.params import load
from ser import edges as ED, po
from ser.edge2_gpu import Edge2Engine
import s1_po
SP = sys.argv[1]; prog = os.path.join(SP, "edge2_check_progress.txt"); open(prog, "w").close()
P = load()
MODELS = ["CYL_D25_L100", "FR", "US_B", "F-117A"]; BANDS = ["S", "Ku"]; NDIR = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
t0 = time.time(); N = len(MODELS) * len(BANDS); n = [0]
def step(t):
    n[0] += 1; line = f"step {n[0]}/{N}  {time.time() - t0:7.1f} s  {t}"; print(line, flush=True); open(prog, "a").write(line + "\n")
rows = []
for name in MODELS:
    m = s1_po.prepare(P, name)
    ed = ED.extract(m["V"], m["T"], float(P.get("physics.sharp_edge_deg")))
    rng = np.random.default_rng(0)
    Fi = m["first"]; sel = np.sort(rng.choice(len(Fi), min(NDIR, len(Fi)), replace=False)); idx = Fi[sel]
    for band in BANDS:
        step(f"{name} {band}")
        f = po.band_freqs(P, band)
        seg2 = ED.segments(ed, float(P.get("physics.edge_pair_segment_lambda")) * po.C0 / (P.bands()[band][1] * 1e9))
        rmin = float(P.get("physics.edge_pair_min_lambda")) * po.C0 / (P.bands()[band][1] * 1e9)
        res = {}
        for fast in (False, True):
            e = Edge2Engine(m["V"], m["T"], batch=int(P.get("physics.gpu_batch")), fast=fast)
            e.run(m["U"][idx[:8]], m["Hs"][idx[:8]], m["Vs"][idx[:8]], f, seg2, None, rmin)     # compile / warm up
            t = time.perf_counter()
            Sdd, used, npair, sec = e.run(m["U"][idx], m["Hs"][idx], m["Vs"][idx], f, seg2, None, rmin)
            res[fast] = (Sdd, used, time.perf_counter() - t, npair, getattr(e, "n_pairs_valid", None), e.n_pairs_on_face)
        A, B = res[False][0], res[True][0]
        scale = np.abs(A).max()
        gap = np.abs(B - A).max() / scale if scale > 0 else 0.0
        pa, pb = 4 * np.pi * np.abs(A) ** 2, 4 * np.pi * np.abs(B) ** 2
        strong = pa > 1e-3 * pa.max()
        ddb = np.abs(10 * np.log10(np.maximum(pb[strong], 1e-30) / np.maximum(pa[strong], 1e-30)))
        rows.append(dict(model=name, band=band, dirs=len(idx), pairs=res[False][3], on_face=res[False][5], kept=res[True][4],
                         used_equal=bool(np.array_equal(res[False][1], res[True][1])), gap=gap,
                         ddb_max=float(ddb.max()) if ddb.size else 0.0, ddb_med=float(np.median(ddb)) if ddb.size else 0.0,
                         t_old=res[False][2], t_new=res[True][2]))
        r = rows[-1]
        print(f"   pairs {r['pairs']}, on face {r['on_face']}, kept {r['kept']}; used per direction equal: {r['used_equal']}; "
              f"max |S_new - S_old| / max |S_old| = {r['gap']:.2e}; dB gap (cells within 30 dB of the max) median "
              f"{r['ddb_med']:.2e}, max {r['ddb_max']:.2e}; time {r['t_old']:.1f} s -> {r['t_new']:.1f} s (x{r['t_old'] / max(r['t_new'], 1e-9):.1f})", flush=True)
import json
json.dump(rows, open(os.path.join(SP, "edge2_check.json"), "w"), indent=1)
print(f"done in {time.time() - t0:.1f} s")
