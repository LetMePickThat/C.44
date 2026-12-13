#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RULE PLANNER P1 -- where the exact calculation's time goes (cProfile of radar.plan.optimizer.run, sequential, one mission).
    python tools/rule_planner/profile_exact.py tests/missions/mission_example.json [n_lines] [--rules | --light]
Writes tools/rule_planner/results/profile_<mission>[_rules].txt (cumulative time per function); --rules: the
rule-based planner (radar/estimate/rules.py) instead of the exact; --light: the LIGHT planner (spec section 8)."""
import cProfile
import io
import os
import pstats
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)
os.environ.setdefault("RADAR_WORKERS", "1")

from radar.plan import optimizer as mo  # noqa: E402


def main() -> None:
    use_rules = "--rules" in sys.argv
    use_light = "--light" in sys.argv
    args = [a for a in sys.argv[1:] if a not in ("--rules", "--light")]
    path = args[0]
    n = int(args[1]) if len(args) > 1 else 60
    mis = mo.load_mission(path)
    if use_rules or use_light:
        mis.setdefault("global", {})["planner"] = "LIGHT" if use_light else "RULES"
    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    mo.run(mis, workers=1)
    pr.disable()
    wall = time.perf_counter() - t0
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(n)
    name = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(HERE, "results", f"profile_{name}{'_light' if use_light else '_rules' if use_rules else ''}.txt")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"wall {wall:.1f} s\n" + s.getvalue())
    print(f"wall {wall:.1f} s -> {out}")


if __name__ == "__main__":
    main()
