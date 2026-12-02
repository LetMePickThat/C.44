#!/usr/bin/env python3
"""RENDER_ALL -- every final image of one model in one process: for each stage given, the az / el maps (s1_maps.py),
the polar cuts (s1_cuts.py) and the RCS bubbles (s1_view.py --no-window).

One step of run_all.py per model (user, 2 Dec 2026: the renders were three steps per stage, each a new Python process
loading matplotlib and VTK again); prints 'step j/N' lines (ser.progress format) that run_all follows live.

  python render_all.py MODEL --stages S2,S3
"""
from __future__ import annotations

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import matplotlib                                     # noqa: E402
matplotlib.use("Agg")

from ser.stages import name as stage_name             # noqa: E402

KINDS = (("az / el maps", "s1_maps", []), ("polar cuts", "s1_cuts", []), ("RCS bubbles", "s1_view", ["--no-window"]))


def main(argv):
    if "--stages" not in argv:
        raise SystemExit("usage: python render_all.py MODEL --stages S2,S3")
    i = argv.index("--stages")
    stages = [s for s in argv[i + 1].split(",") if s]
    rest = argv[:i] + argv[i + 2:]
    if len(rest) != 1:
        raise SystemExit("usage: python render_all.py MODEL --stages S2,S3")
    m = rest[0]
    import importlib
    n, j, t0 = len(stages) * len(KINDS), 0, time.perf_counter()
    for st in stages:
        for label, mod, extra in KINDS:
            j += 1
            print(f"step {j}/{n}  {time.perf_counter() - t0:7.1f} s  {m}: {stage_name(st)} {label}", flush=True)
            r = importlib.import_module(mod).main([m] + extra + ["--stage", st])
            if r:
                raise SystemExit(f"{mod}.py {m} --stage {st}: exit {r}")
    print(f"done in {time.perf_counter() - t0:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
