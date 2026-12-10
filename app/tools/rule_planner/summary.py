#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RULE PLANNER P5 -- summary of the ablation variants (tools/rule_planner/results/ablation_<variant>.json) and of the
exact's computing times (time_exact.json): per variant the spread of the energy and S time ratios rules / exact over
the volumes, the ranges short of the request, the verdicts that move, the computing time against the exact's.

    python tools/rule_planner/summary.py [variant ...]      (default: every ablation_*.json)

Writes tools/rule_planner/results/summary.md.
"""
from __future__ import annotations

import glob
import json
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def _q(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]


def variant(path: str, t_exact: dict) -> dict:
    d = json.load(open(path, encoding="utf-8"))
    e_r, t_r, short, worse, better, rows, cases = [], [], [], [], [], [], []
    for row in d["rows"]:
        c = row["compare"]
        cases.append(row["case"])
        for vid, v in c["volumes"].items():
            e, r = v["exact"] or {}, v["rules"]
            if e.get("e_sum") and r.get("e_sum") is not None and e["e_sum"] > 0:
                e_r.append((r["e_sum"] / e["e_sum"], f"{row['case']}/{vid}"))
            if e.get("t_sum") and r.get("t_sum") is not None and e["t_sum"] > 0:
                t_r.append((r["t_sum"] / e["t_sum"], f"{row['case']}/{vid}"))
            ra, rw, ew = r.get("range_asked_km"), r.get("range_worst_km"), e.get("range_worst_km")
            try:
                if rw is not None and ra is not None and float(rw) < float(ra) * 0.999 and (
                        ew is None or float(rw) < float(ew) * 0.999):
                    short.append(f"{row['case']}/{vid} {float(rw):.0f} km (asked {float(ra):.0f}, exact "
                                 f"{'-' if ew is None else f'{float(ew):.0f}'})")
            except (TypeError, ValueError):
                pass
            if e.get("status") != r.get("status"):
                worse.append(f"{row['case']}/{vid} status {e.get('status')} -> {r.get('status')}")
        worse += [f"{row['case']}: {x} OK -> not OK" for x in c["ok_to_not_ok"]]
        better += [f"{row['case']}: {x} not OK -> OK" for x in c["not_ok_to_ok"]]
        te = t_exact.get(row["case"])
        rows.append((row["case"], row["rules_s"], te))
    er = [x for x, _ in e_r]
    tr = [x for x, _ in t_r]
    return {"variant": d["variant"], "set": d.get("set"), "cases": cases, "n_vol": len(er),
            "e_median": st.median(er) if er else None, "e_p90": _q(er, 0.9), "e_max": max(e_r) if e_r else None,
            "e_min": min(e_r) if e_r else None, "t_median": st.median(tr) if tr else None, "t_p90": _q(tr, 0.9),
            "t_max": max(t_r) if t_r else None, "short": short, "worse": worse, "better": better, "times": rows}


def main(argv: list) -> int:
    t_exact = {}
    tp = os.path.join(RES, "time_exact.json")
    if os.path.exists(tp):
        t_exact = json.load(open(tp, encoding="utf-8"))
    names = argv[1:] or [os.path.basename(p)[9:-5] for p in sorted(glob.glob(os.path.join(RES, "ablation_*.json")))]
    out = ["# Rule planner ablation: summary", ""]
    for n in names:
        p = os.path.join(RES, f"ablation_{n}.json")
        if not os.path.exists(p):
            continue
        v = variant(p, t_exact)
        out += [f"## Variant {v['variant']}" + (f" (set {v['set']})" if v["set"] else ""), "",
                f"- cases: {', '.join(v['cases'])}; volumes compared: {v['n_vol']}",
                f"- energy rules / exact (sum over the faces, per volume): median x{v['e_median']:.3f}, 90 % x{v['e_p90']:.3f}, "
                f"best x{v['e_min'][0]:.3f} ({v['e_min'][1]}), worst x{v['e_max'][0]:.3f} ({v['e_max'][1]})"
                if v["e_median"] is not None else "- energy: -",
                f"- S time rules / exact: median x{v['t_median']:.3f}, 90 % x{v['t_p90']:.3f}, worst "
                f"x{v['t_max'][0]:.3f} ({v['t_max'][1]})" if v["t_median"] is not None else "- S time: -",
                f"- ranges short of the request and of the exact: {len(v['short'])}" +
                ("".join(f"\n  - {x}" for x in v["short"])),
                f"- worse (status / verdict OK -> not OK, flagged !!): {len(v['worse'])}" +
                ("".join(f"\n  - !! {x}" for x in v["worse"])),
                f"- better (not OK -> OK): {len(v['better'])}" + ("".join(f"\n  - {x}" for x in v["better"])),
                "", "| case | rules s | exact s | speed-up |", "|---|---|---|---|"]
        for case, rs, te in v["times"]:
            out.append(f"| {case} | {rs:.0f} | {'-' if te is None else f'{te:.0f}'} | "
                       f"{'-' if te is None else f'x{te / rs:.1f}'} |")
        out.append("")
    with open(os.path.join(RES, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
