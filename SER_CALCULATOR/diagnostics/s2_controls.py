"""Controls of the S2 settings on a model (user 3 Dec 2026, FR first): ray density and depth of the ray tree.

Same S2 engine as the stage (s2_sbr.engine, materials included), on a fixed set of directions: N quasi-uniform
directions over the sphere (Fibonacci, equal solid angle) plus the strongest local maxima of the stored S3 result
(the peaks, exact directions). Every variant is compared with the base run (the settings of ser_params.toml) on the
same directions, per band, centre frequency and all frequencies, HH / VV / HV:
  rays x2    physics.rays_per_lambda doubled (ray spacing / 2): convergence of the ray grid
  bounces 4  physics.max_bounces 4;  bounces 5: 5
  cross 4    ser.materials.MAX_CROSSINGS 2 -> 4 (transparent surfaces crossed on the way back)
  deep       bounces 5, crossings 4, ser.materials.BRANCH_MIN 0.03 -> 0.01
Nothing is written in out/: the peak directions and the report go to OUTDIR. Parameter file and module constants of
the tool unchanged on disk (the variants are passed to the engine or patched in this process only).

  python diagnostics/s2_controls.py peaks MODEL OUTDIR [N_PEAKS]     CPU: the peak directions of the stored S3 result
  python diagnostics/s2_controls.py run MODEL OUTDIR BANDS [N_DIRS] [VARIANTS]    GPU: the variants (comma lists)
"""
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser.params import load                                  # noqa: E402
from ser import frame as F, po, stamp as ST                  # noqa: E402
from ser import materials as MT                              # noqa: E402
from ser.progress import Progress                            # noqa: E402

SEP_DEG = 2.0
VARIANTS = {"rays x2": dict(rpl=2.0), "bounces 4": dict(nb=4), "bounces 5": dict(nb=5), "cross 4": dict(cross=4),
            "deep": dict(nb=5, cross=4, branch=0.01)}
db = lambda s: 10 * np.log10(np.maximum(4 * np.pi * np.abs(s) ** 2, 1e-30))


def peaks(name, outdir, npk):
    """The npk strongest local maxima (HH and VV, centre frequency, >= SEP_DEG apart, poles left out) per band."""
    P = load()
    z = np.load(os.path.join("out", name, "S3", f"{name}_S3.npz"))
    az0, el0 = z["az_deg"], z["el_deg"]
    B = F.basis(P)
    uvec = lambda a_, e_: np.asarray(F.obj_vectors(B, np.array([a_]), np.array([e_]))[0], float).reshape(3)
    res = {}
    for key in z.files:
        if not (key.startswith("S_") and key.count("_") == 1):
            continue
        band = key[2:]
        S = z[key]
        ic = S.shape[2] // 2
        cand = []
        for pol, ij in (("HH", (0, 0)), ("VV", (1, 1))):
            X = db(S[:, :, ic, ij[0], ij[1]])
            loc = np.ones_like(X, bool)
            for de in (-1, 0, 1):
                for da in (-1, 0, 1):
                    if de or da:
                        Y = np.roll(np.roll(X, da, 1), de, 0)
                        if de == 1:
                            Y[0] = -np.inf
                        if de == -1:
                            Y[-1] = -np.inf
                        loc &= X >= Y
            ie, ia = np.nonzero(loc)
            cand += [(float(X[e_, a_]), pol, float(el0[e_]), float(az0[a_])) for e_, a_ in zip(ie, ia)]
        del S
        cand.sort(key=lambda t: -t[0])
        chosen = []
        for v, pol, e_, a_ in cand:
            if abs(e_) > 89.0:
                continue
            if all(np.degrees(np.arccos(np.clip(uvec(a_, e_) @ uvec(a2, e2), -1, 1))) > SEP_DEG for _, _, e2, a2 in chosen):
                chosen.append((v, pol, e_, a_))
            if len(chosen) >= npk:
                break
        res[band] = chosen
        print(band, len(chosen), "peaks, strongest", chosen[0] if chosen else None, flush=True)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, f"{name}_peaks.json"), "w") as f:
        json.dump(res, f, indent=1)


def fibonacci(n):
    """n directions (az, el in deg) quasi-uniform over the sphere: equal solid angle each."""
    i = np.arange(n) + 0.5
    zc = 1 - 2 * i / n
    el = np.degrees(np.arcsin(zc))
    az = np.degrees(np.pi * (1 + 5 ** 0.5) * i) % 360
    return az, el


def run(name, outdir, bands, ndir, variants):
    import s1_po
    import s2_sbr
    P = load()
    with open(os.path.join(outdir, f"{name}_peaks.json")) as f:
        pk = json.load(f)
    m = s1_po.prepare(P, name)
    B = F.basis(P)
    nb0 = int(P.get("physics.max_bounces"))
    bat = int(P.get("physics.gpu_batch"))
    cr0, br0 = MT.MAX_CROSSINGS, MT.BRANCH_MIN
    az_u, el_u = fibonacci(ndir)
    nsteps = sum(1 + len(variants) for _ in bands)
    pr = Progress(nsteps, os.path.join(outdir, f"{name}_s2_controls_progress.txt"))
    eng = s2_sbr.engine(P, m)
    L = [f"# {name}: controls of the S2 settings (ray density, depth of the ray tree)", "",
         f"S2 engine of the stage (materials), {ndir} quasi-uniform directions (Fibonacci, equal solid angle) + the "
         f"strongest local maxima of the stored S3 result (exact directions). Base: rays_per_lambda "
         f"{P.get('physics.rays_per_lambda')}, max_bounces {nb0}, MAX_CROSSINGS {cr0}, BRANCH_MIN {br0}. "
         f"Mean = mean of the power over the uniform directions (dBsm); |d| = |variant - base| per direction (dB), "
         f"directions where both are below base median - 20 dB left out; peaks = the peak directions, variant - base "
         f"(dB, signed).", ""]
    summary = {}
    for band in bands:
        pkl = pk.get(band, [])
        az = np.concatenate([az_u, [p[3] for p in pkl]])
        el = np.concatenate([el_u, [p[2] for p in pkl]])
        U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, az, el))
        f = po.band_freqs(P, band)
        d0 = po.ray_spacing(P, band)
        res = {}
        for vname in ["base"] + variants:
            v = {} if vname == "base" else VARIANTS[vname]
            MT.MAX_CROSSINGS, MT.BRANCH_MIN = int(v.get("cross", cr0)), float(v.get("branch", br0))
            nb = int(v.get("nb", nb0))
            d = d0 / float(v.get("rpl", 1.0))
            pr.step(f"{band}: {vname} ({len(U)} directions, spacing {d * 1e3:.2f} mm, bounces {nb}, crossings "
                    f"{MT.MAX_CROSSINGS}, branch {MT.BRANCH_MIN})")
            t0 = time.perf_counter()
            Sb, *_ = eng.run(U, Hs, Vs, f, d, m["corners"], nb)
            S = Sb.sum(1)
            x = 0.5 * (S[..., 0, 1] + S[..., 1, 0])
            S[..., 0, 1] = x
            S[..., 1, 0] = x
            ordp = (4 * np.pi * np.abs(Sb) ** 2).sum(axis=(2, 3, 4))[:ndir].mean(0)   # power per bounce order
            res[vname] = (S, time.perf_counter() - t0, ordp / ordp.sum())
            MT.MAX_CROSSINGS, MT.BRANCH_MIN = cr0, br0
        ic = len(f) // 2
        Sb0, t_b, o_b = res["base"]
        L += [f"## {band} ({f[0] / 1e9:.2f}-{f[-1] / 1e9:.2f} GHz, centre {f[ic] / 1e9:.3f} GHz, {len(pkl)} peaks)", "",
              "| Run | Time (s) | Power by bounce order (%) | Pol | Mean, centre f | Mean, all f | Median |d| centre f | "
              "95 % |d| centre f | Median |d| all f | Peaks: median | Peaks: min / max |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        summary[band] = {}
        for vname, (S, t_, o_) in res.items():
            for pol, (i, j) in (("HH", (0, 0)), ("VV", (1, 1)), ("HV", (0, 1))):
                Xv, Xb = db(S[..., i, j]), db(Sb0[..., i, j])
                mean_c = 10 * np.log10(np.mean(10 ** (Xv[:ndir, ic] / 10)))
                mean_a = 10 * np.log10(np.mean(10 ** (Xv[:ndir] / 10)))
                cut = np.median(Xb[:ndir, ic]) - 20
                keep = (Xv[:ndir, ic] > cut) | (Xb[:ndir, ic] > cut)
                dc = np.abs(Xv[:ndir, ic] - Xb[:ndir, ic])[keep]
                keep_a = (Xv[:ndir] > cut) | (Xb[:ndir] > cut)
                da = np.abs(Xv[:ndir] - Xb[:ndir])[keep_a]
                dp = (Xv[ndir:, ic] - Xb[ndir:, ic]) if len(pkl) else np.zeros(1)
                order = " / ".join(f"{100 * q:.1f}" for q in o_) if pol == "HH" else ""
                L.append(f"| {vname} | {t_:.0f} | {order} | {pol} | {mean_c:.2f} | {mean_a:.2f} | {np.median(dc):.2f} | "
                         f"{np.percentile(dc, 95):.2f} | {np.median(da):.2f} | {np.median(dp):+.2f} | "
                         f"{dp.min():+.2f} / {dp.max():+.2f} |")
                summary[band][f"{vname} {pol}"] = dict(mean_c=float(mean_c), med_d=float(np.median(dc)),
                                                       p95_d=float(np.percentile(dc, 95)), peaks_med=float(np.median(dp)))
        L.append("")
        with open(os.path.join(outdir, f"{name}_s2_controls.md"), "w", encoding="utf-8") as fo:
            fo.write("\n".join(L) + "\n")
        np.savez_compressed(os.path.join(outdir, f"{name}_s2_controls_{band}.npz"), az=az, el=el, f=f,
                            **{f"S_{k.replace(' ', '_')}": v[0][:, ic] for k, v in res.items()})
    with open(os.path.join(outdir, f"{name}_s2_controls.json"), "w") as fo:
        json.dump(summary, fo, indent=1)
    pr.done() if hasattr(pr, "done") else None
    print("\n".join(L))


if __name__ == "__main__":
    mode, name, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    if mode == "peaks":
        peaks(name, outdir, int(sys.argv[4]) if len(sys.argv) > 4 else 30)
    else:
        bands = sys.argv[4].split(",")
        ndir = int(sys.argv[5]) if len(sys.argv) > 5 else 3000
        var = sys.argv[6].split(",") if len(sys.argv) > 6 else list(VARIANTS)
        run(name, outdir, bands, ndir, var)
