#!/usr/bin/env python3
"""RUN_ALL -- the whole RCS pipeline for the models of models.names, recomputing only what changed, then its images, model by model.

For each model and each stage (S0 mesh check, S1 PO, S2 SBR, S3 edges when present), the stage is run when its
output is missing or its stamp (sha256 of the OBJ, sha256 of the parameter values, tool version: ser.stamp) differs
from the current one, and then every later stage of that model is run too. The images of every stage run (maps are
az / el maps s1_maps.py, polar cuts s1_cuts.py and RCS bubbles s1_view.py --no-window) are made right after that
model's stages, before the next model starts (user, 1 Dec 2026: a finished model can be studied during the run).

Adding a model: put <name>.obj in models.dir and add <name> to models.names in ser_params.toml, then run this.
Changing a model or a parameter: run this; only the stale results are recomputed.

  python run_all.py [model ...] [--force] [--images]
      --force   recompute every stage of the models named (all by default)
      --images  also redraw the images of the stages not recomputed
      --plan    only print what would be computed
      --until SX  stop after stage SX (S0, S1, S2, S3)
      --bands S,Ku  compute only these bands (default every radar band); the others already computed are kept
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ser.params import load                       # noqa: E402
from ser.progress import Progress                 # noqa: E402
from ser.stamp import band_state, current, of_npz  # noqa: E402
from ser.stages import take_bands                 # noqa: E402
from ser.materials import assign_path             # noqa: E402
from ser.stages import name as stage_name         # noqa: E402

STAGES = [("S0", "s0_mesh_check.py", "{m}/S0/{m}_mesh.npz"),          # layout: ser/outpaths.py
          ("S1", "s1_po.py", "{m}/S1/{m}_S1.npz"),
          ("S2", "s2_sbr.py", "{m}/S2/{m}_S2.npz"),
          ("S3", "s3_edges.py", "{m}/S3/{m}_S3.npz")]
IMAGE_STAGES = ("S1", "S2", "S3")


def stale(P, out: str, m: str, rel: str, st: str, band: str = "") -> bool:
    """A stage file of a model is to be computed: missing or another stamp; S1..S3 per band (ser.stamp.band_state)."""
    path = os.path.join(out, rel.format(m=m))
    if st == "S0" or not band:
        if not os.path.exists(path):
            return True
        with np.load(path) as z:
            if st == "S0" and "tri_face" not in z.files and os.path.exists(assign_path(P, m)):
                return True                          # materials need the face index of the newer mesh check
            return of_npz(z) != current(P, m, st)
    return band_state(P, m, st, path, band) != "ok"


def run(cmd, pr: Progress, label: str) -> float:
    pr.step(label)
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable] + cmd, cwd=HERE, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-4000:] + r.stderr[-4000:])
        raise SystemExit(f"{label}: failed (exit {r.returncode})")
    dt = time.perf_counter() - t0
    pr.note(f"{label}: {dt:.1f} s")
    return dt


def main(argv):
    force, images = "--force" in argv, "--images" in argv
    P = load()
    bands = list(P.bands())
    if "--bands" in argv:                            # compute S, Ku or both (user, 1 Dec 2026)
        i = argv.index("--bands")
        bands, rest = take_bands(P, argv[i:])
        argv = argv[:i] + rest
    names_arg = [a for i, a in enumerate(argv) if not a.startswith("--") and not (i and argv[i - 1] == "--until")]
    names = names_arg or list(P.get("models.names"))
    unknown = [n for n in names if n not in P.get("models.names")]
    if unknown:
        raise SystemExit(f"not in models.names of {P.path}: {', '.join(unknown)}")
    out = P.path_of("tool.out_dir")
    stages = [s for s in STAGES if os.path.exists(os.path.join(HERE, s[1]))]
    if "--until" in argv:
        last = argv[argv.index("--until") + 1]
        if last not in [s[0] for s in stages]:
            raise SystemExit(f"--until must be one of {', '.join(s[0] for s in stages)}")
        stages = stages[:[s[0] for s in stages].index(last) + 1]
    # plan: per model, the stages to run and, for S1..S3, the bands each must compute (a band is recomputed from the
    # first stage where it is missing or stale, and in every later stage; a new mesh check redoes every band)
    plan = {}
    for m in names:
        todo, s0_new = [], force
        after = {b: force for b in bands}
        for st, _, rel in stages:
            if st == "S0":
                s0_new = s0_new or stale(P, out, m, rel, st)
                if s0_new:
                    todo.append((st, []))
                    after = {b: True for b in bands}
                continue
            run_b = []
            for b in bands:
                after[b] = after[b] or stale(P, out, m, rel, st, b)
                if after[b]:
                    run_b.append(b)
            if run_b:
                todo.append((st, run_b))
        plan[m] = todo
    imgs = {m: [st for st in IMAGE_STAGES if (any(t[0] == st for t in plan[m]) or images) and any(s[0] == st for s in stages)]
            for m in names}

    def what(m):
        return ", ".join(stage_name(st) + (f" ({'/'.join(b)})" if b else "") for st, b in plan[m]) or "nothing (up to date)"
    if "--plan" in argv:
        for m in names:
            print(f"{m}: compute {what(m)}; images {', '.join(map(stage_name, imgs[m])) or 'none'}")
        return
    n = sum(len(v) for v in plan.values()) + sum(3 * len(v) for v in imgs.values())
    pr = Progress(max(n, 1), os.path.join(out, "_common", "progress_run_all.txt"))
    for m in names:
        pr.note(f"{m}: to compute {what(m)}")
    scripts = {st: sc for st, sc, _ in stages}
    # one model after the other, its stages then its images (user, 1 Dec 2026): a finished model can be studied while
    # the next ones are computed
    for m in names:
        for st, bs in plan[m]:
            dt = run(([scripts[st]] + (["--bands", ",".join(bs)] if bs else []) + [m]), pr,
                     f"{m}: {stage_name(st)}" + (f" ({'/'.join(bs)})" if bs else ""))
            from ser import stage_times
            stage_times.record(out, m, st, dt, bs)           # shown in the GUI table (user, 2 Dec 2026)
        for st in imgs[m]:
            run(["s1_maps.py", m, "--stage", st], pr, f"{m}: {stage_name(st)} az / el maps")
            run(["s1_cuts.py", m, "--stage", st], pr, f"{m}: {stage_name(st)} polar cuts")
            run(["s1_view.py", m, "--no-window", "--stage", st], pr, f"{m}: {stage_name(st)} RCS bubbles")
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
