#!/usr/bin/env python3
"""RESTAMP -- carry the results of a model over to a new tool version WITHOUT recomputing, when the compute code did
not change between the two versions (user, 5 Dec 2026: 0.8.0 -> 1.0.0, FR and FR_B).

Refuses a stage file whose stamp is not current apart from the version (other OBJ or other parameters: recompute it).
Rewrites in each stage file (S0 mesh, S1..S3 results): tool_version and the per-band stamps stamp_<band>, and adds
`restamp` = "computed with <old>, stamped <new> on <date>, compute code unchanged" (kept from an earlier restamp).
Progress in out/_common/restamp_progress.txt.

  python tools/restamp.py OLD_VERSION MODEL [MODEL ...]
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser import __version__, outpaths as OP, stamp            # noqa: E402
from ser.params import load                                   # noqa: E402
from ser.progress import Progress                             # noqa: E402

STAGES = ("S0", "S1", "S2", "S3")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    old, models = argv[0], argv[1:]
    P = load()
    out = OP.root(P)
    jobs = []
    for m in models:
        for st in STAGES:
            path = OP.mesh(out, m) if st == "S0" else OP.result(out, m, st)
            if os.path.exists(path):
                jobs.append((m, st, path))
    pr = Progress(len(jobs), os.path.join(out, "_common", "restamp_progress.txt"))
    for m, st, path in jobs:
        pr.step(f"{m} {st}: {os.path.basename(path)}")
        cur = stamp.current(P, m, st)
        want_old = dict(cur, tool_version=old)
        with np.load(path) as z:
            sv = {k: z[k] for k in z.files}
        keys = ["tool_version"] if st == "S0" else [k for k in sv if k.startswith("stamp_")]
        for k in keys:
            got = stamp.of_npz(sv) if k == "tool_version" else json.loads(str(sv[k]))
            if got != want_old and got != cur:
                raise SystemExit(f"{path} [{k}]: stamp {got} is not {want_old}: other OBJ or parameters, recompute it")
        sv["tool_version"] = np.array(__version__)
        for k in keys:
            if k.startswith("stamp_"):
                sv[k] = np.array(json.dumps({**json.loads(str(sv[k])), "tool_version": __version__}))
        if "restamp" not in sv:
            sv["restamp"] = np.array(f"computed with {old}, stamped {__version__} on {time.strftime('%Y-%m-%d')}, "
                                     "compute code unchanged")
        tmp = path[:-4] + ".restamp.npz"
        np.savez_compressed(tmp, **sv)
        os.replace(tmp, path)
        pr.note(f"{len(keys)} stamp(s) -> {__version__}")
    pr.done()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
