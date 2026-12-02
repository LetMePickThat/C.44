#!/usr/bin/env python3
"""BENCH_SBR -- speed bench and profile of the S2 GPU engine (ser.sbr_gpu), several models and both bands, on a fixed
sample of directions (user, 2 Dec 2026: kernel work, never tuned on one model).

For each model and band: N directions spread evenly over the computed directions of the model, three runs:
  full      max_bounces, every frequency          -> the reference S and the time per direction
  nf1       max_bounces, one frequency            -> t(full) - t(nf1) = the per-frequency work (phases, sincs,
                                                     materials, sums), t(nf1) ~ the ray tracing
  nb1       first bounce only, every frequency    -> share of the bounces >= 2
plus the rays shot, the rays hitting the model (share missed = rays wasted outside the silhouette).

  python tools/bench_sbr.py [--n 256] [--models FR,US_B,CYL_D25_L100,F-117A] [--bands S,Ku] [--tag ref]
      writes out/_common/bench/bench_<tag>.md and bench_<tag>.npz (S of the 'full' runs, for comparing a new kernel
      with --compare TAG: max |dS| / max |S| per model and band)
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from ser.params import load                    # noqa: E402
from ser.progress import Progress              # noqa: E402
from ser import outpaths as OP                 # noqa: E402


def arg(argv, name, default):
    return argv[argv.index(name) + 1] if name in argv else default


def main(argv):
    P = load()
    n_dir = int(arg(argv, "--n", "256"))
    models = arg(argv, "--models", "FR,US_B,CYL_D25_L100,F-117A").split(",")
    bands = arg(argv, "--bands", ",".join(P.bands())).split(",")
    tag = arg(argv, "--tag", "ref")
    cmp_tag = arg(argv, "--compare", "")
    out = OP.common(OP.root(P), "bench", make=True)
    pr = Progress(len(models) * (1 + 3 * len(bands)) + 1, os.path.join(out, f"progress_{tag}.txt"))
    import s1_po
    import s2_sbr
    nb = int(P.get("physics.max_bounces"))
    rows, saved = [], {}
    for name in models:
        pr.step(f"{name}: mesh check if needed, scene")
        if not os.path.exists(OP.mesh(OP.root(P), name)):
            r = subprocess.run([sys.executable, "s0_mesh_check.py", name], cwd=HERE, capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(r.stdout[-3000:] + r.stderr[-3000:])
        m = s1_po.prepare(P, name)
        eng = s2_sbr.engine(P, m)
        kernel = "tree" if eng.tree else ("materials" if eng.tri_mat is not None else "pec")
        F = m["first"][np.linspace(0, len(m["first"]) - 1, min(n_dir, len(m["first"]))).round().astype(int)]
        U, H, V = m["U"][F], m["Hs"][F], m["Vs"][F]
        from ser import po
        eng.run(U[:2], H[:2], V[:2], po.band_freqs(P, bands[0])[:2], po.ray_spacing(P, bands[0]) * 4, m["corners"], nb)
        eng.run(U[:2], H[:2], V[:2], po.band_freqs(P, bands[0])[:1], po.ray_spacing(P, bands[0]) * 4, m["corners"], 1)
        for band in bands:
            f, d = po.band_freqs(P, band), po.ray_spacing(P, band)
            res = {}
            if not rows and band == bands[0]:            # the GPU clocks up on the first heavy work: one untimed run
                eng.run(U, H, V, f, d, m["corners"], nb)  # (2 Dec 2026: FR first measured 1.36 instead of 0.45 ms)
            for run, (ff, bb) in (("full", (f, nb)), ("nf1", (f[:1], nb)), ("nb1", (f, 1))):
                pr.step(f"{name} {band}: {run} ({len(F)} directions)")
                S, rays, hits, wall = eng.run(U, H, V, ff, d, m["corners"], bb)
                res[run] = (S, rays, hits, wall)
            S, rays, hits, wall = res["full"]
            saved[f"{name}|{band}"] = S
            ms = lambda r: 1e3 * res[r][3] / len(F)
            rows.append(dict(model=name, band=band, kernel=kernel, tri=len(m["T"]), n=len(F), full=ms("full"),
                             nf1=ms("nf1"), nb1=ms("nb1"), rays=float(rays.mean()), hit1=float(hits[:, 0].mean()),
                             hitn=float(hits[:, 1:].sum(1).mean()) if nb > 1 else 0.0, nf=len(f)))
            pr.note(f"{name} {band}: {rows[-1]['full']:.1f} ms / direction")
    pr.step("report")
    np.savez_compressed(os.path.join(out, f"bench_{tag}.npz"), **{k.replace("|", "__"): v for k, v in saved.items()})
    L = [f"# S2 GPU engine bench -- {tag}", "",
         f"{time.strftime('%Y-%m-%d %H:%M')}; {n_dir} directions per model spread over its computed directions; "
         f"max_bounces {nb}; times per direction (ms), whole run / directions.", "",
         "| Model | Band | Kernel | Triangles | full | 1 frequency | 1st bounce only | per-frequency share | "
         "bounces >= 2 share | rays / dir | rays hitting (bounce 1) | missed | hits bounces >= 2 / dir |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        per_f = (r["full"] - r["nf1"]) / r["full"]
        L.append(f"| {r['model']} | {r['band']} | {r['kernel']} | {r['tri']} | {r['full']:.2f} | {r['nf1']:.2f} | "
                 f"{r['nb1']:.2f} | {100 * per_f:.0f} % | {100 * (r['full'] - r['nb1']) / r['full']:.0f} % | "
                 f"{r['rays']:.3g} | {r['hit1']:.3g} | {100 * (1 - r['hit1'] / r['rays']):.0f} % | {r['hitn']:.3g} |")
    if cmp_tag:
        ref = np.load(os.path.join(out, f"bench_{cmp_tag}.npz"))
        L += ["", f"## Against {cmp_tag} (max |dS| / max |S|, every bounce order, frequency, polarisation)", "",
              "| Model | Band | gap |", "|---|---|---|"]
        for k, S in saved.items():
            R = ref[k.replace("|", "__")]
            L.append(f"| {k.split('|')[0]} | {k.split('|')[1]} | {np.abs(S - R).max() / np.abs(R).max():.2e} |")
    with open(os.path.join(out, f"bench_{tag}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
