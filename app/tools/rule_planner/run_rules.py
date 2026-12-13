#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RULE PLANNER -- the rule-based plan of one mission, timed (development helper).
    python tools/rule_planner/run_rules.py tests/missions/mission_example.json [out.json]"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from radar.plan import optimizer as mo  # noqa: E402
from radar.estimate import rules  # noqa: E402


def main() -> None:
    mis = mo.load_mission(sys.argv[1])
    t0 = time.perf_counter()
    out = rules.plan(mis, workers=1)
    print(f"wall {time.perf_counter() - t0:.1f} s, verdict {out.get('verdict', {}).get('status')}")
    for r in out["sectors"]:
        print(f"  {r['id']:<10} {r['status']:<9} f {r.get('frequency', {}).get('freq_ghz')} "
              f"sp {r.get('beam_spacing_hpbw', r.get('grid_spacing_hpbw'))}")
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump(out, f, default=str)


if __name__ == "__main__":
    main()
