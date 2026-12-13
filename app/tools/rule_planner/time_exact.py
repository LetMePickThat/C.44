#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RULE PLANNER P5 -- the computing time of the exact on the ablation's cases (the time dimension of the ablation).
The exact (radar.plan.optimizer.run, default workers, the machine's pool) timed on each case of tools/rule_planner/
ablation.py; its results are not compared here (the frozen references and the kept calculations are the exact's).

    python tools/rule_planner/time_exact.py [--only name,name] [--skip-work]

Writes tools/rule_planner/results/time_exact.json (wall seconds per case), a progress line per case in
time_exact.progress.txt, and each reference mission's exact result in results/exact/<case>.json: the ablation
compares to it rather than to the frozen reference when it exists (a model change since the freeze, e.g. the relief's
false alarms of 10 December 2026, without refreezing).
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)

import ablation as ab  # noqa: E402


def main(argv: list) -> int:
    only, skip_work = None, "--skip-work" in argv
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    from radar.plan import optimizer as mo
    out_p = os.path.join(ab.RES, "time_exact.json")
    done = json.load(open(out_p, encoding="utf-8")) if os.path.exists(out_p) else {}
    todo = [c for c in ab.cases(only, skip_work) if c[0] not in done]
    prog = open(os.path.join(ab.RES, "time_exact.progress.txt"), "a", encoding="utf-8")
    t_all = time.perf_counter()
    for n, (name, (kind, path), _ex) in enumerate(todo, 1):
        line = f"step {n}/{len(todo)}  elapsed {time.perf_counter() - t_all:.0f} s  case {name}"
        print(line, flush=True)
        prog.write(line + "\n")
        prog.flush()
        mission = ab.load_mission(kind, path)
        t0 = time.perf_counter()
        res = mo.run(mission)
        done[name] = time.perf_counter() - t0
        if kind == "mission":
            os.makedirs(ab.EXACT_DIR, exist_ok=True)
            with open(os.path.join(ab.EXACT_DIR, name + ".json"), "w", encoding="utf-8") as f:
                json.dump(res, f, default=float)
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)
    prog.write(f"done in {time.perf_counter() - t_all:.0f} s\n")
    prog.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
