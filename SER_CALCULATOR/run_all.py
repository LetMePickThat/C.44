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
from ser.stamp import current, of_npz             # noqa: E402
from ser.stages import name as stage_name         # noqa: E402

STAGES = [("S0", "s0_mesh_check.py", "S0/{m}_mesh.npz"),
          ("S1", "s1_po.py", "S1/{m}_S1.npz"),
          ("S2", "s2_sbr.py", "S2/{m}_S2.npz"),
          ("S3", "s3_edges.py", "S3/{m}_S3.npz")]
IMAGE_STAGES = ("S1", "S2", "S3")


def stale(P, out: str, m: str, rel: str, st: str) -> bool:
    path = os.path.join(out, rel.format(m=m))
    if not os.path.exists(path):
        return True
    with np.load(path) as z:
        return of_npz(z) != current(P, m, st)


def run(cmd, pr: Progress, label: str) -> None:
    pr.step(label)
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable] + cmd, cwd=HERE, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-4000:] + r.stderr[-4000:])
        raise SystemExit(f"{label}: failed (exit {r.returncode})")
    pr.note(f"{label}: {time.perf_counter() - t0:.1f} s")


def main(argv):
    force, images = "--force" in argv, "--images" in argv
    names_arg = [a for i, a in enumerate(argv) if not a.startswith("--") and not (i and argv[i - 1] == "--until")]
    P = load()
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
    plan = {}
    for m in names:
        todo, after = [], force
        for st, _, rel in stages:
            after = after or stale(P, out, m, rel, st)
            if after:
                todo.append(st)
        plan[m] = todo
    imgs = {m: [st for st in IMAGE_STAGES if (st in plan[m] or images) and any(s[0] == st for s in stages)]
            for m in names}
    if "--plan" in argv:
        for m in names:
            print(f"{m}: compute {', '.join(map(stage_name, plan[m])) or 'nothing (up to date)'}; "
                  f"images {', '.join(map(stage_name, imgs[m])) or 'none'}")
        return
    n = sum(len(v) for v in plan.values()) + sum(3 * len(v) for v in imgs.values())
    pr = Progress(max(n, 1), os.path.join(out, "progress_run_all.txt"))
    for m in names:
        pr.note(f"{m}: to compute {', '.join(map(stage_name, plan[m])) or 'nothing (up to date)'}")
    # one model after the other, its stages then its images (user, 1 Dec 2026): a finished model can be studied while
    # the next ones are computed
    for m in names:
        for st, script, _ in stages:
            if st in plan[m]:
                run([script, m], pr, f"{m}: {stage_name(st)}")
        for st in imgs[m]:
            run(["s1_maps.py", m, "--stage", st], pr, f"{m}: {stage_name(st)} az / el maps")
            run(["s1_cuts.py", m, "--stage", st], pr, f"{m}: {stage_name(st)} polar cuts")
            run(["s1_view.py", m, "--no-window", "--stage", st], pr, f"{m}: {stage_name(st)} RCS bubbles")
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
