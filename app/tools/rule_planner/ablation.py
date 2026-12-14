#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RULE PLANNER P5 -- ablation of the rule-based planner against the exact (Documentation/radar/Rule_planner_specification.md).

For every case (the frozen reference missions of the latest version, tests/reference/<version>/mission_*.json, their
inputs in tests/missions/; the work files TEST_MOON_RV_ATTACK and TEST_MOON_VELOCITY_FRAME, their mission at t_nav as the GUI builds it,
against their latest kept exact calculation): the rule-based plan (radar/estimate/rules.plan), timed, and per volume and per
mission the gap to the exact: status, frequency, beam spacing, range at the worst scan, the largest face energy and S
time shares, their sums, the verdict (counts, state), the allocation, the peak; a verdict OK in the exact that is not
OK with the rules flagged "!!" (decision 4: no threshold, the gap reported).

    python tools/rule_planner/ablation.py [variant] [--set '{"spacing_time_hpbw": 1.8}'] [--only name,name] [--skip-work]
                                          [--light]   (the LIGHT planner, spec section 8, instead of RULES)

Writes tools/rule_planner/results/ablation_<variant>.json and .md, a progress line per case in
ablation_<variant>.progress.txt (step n / total, elapsed, case).
"""
from __future__ import annotations

import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)

WORK_FILES = ("TEST_MOON_RV_ATTACK.json", "TEST_MOON_VELOCITY_FRAME.json")
RES = os.path.join(HERE, "results")
EXACT_DIR = os.path.join(RES, "exact")         # (time_exact.py: the exact recomputed with the current model)


def _latest_reference() -> str:
    dirs = [d for d in glob.glob(os.path.join(APP, "tests", "reference", "V*")) if os.path.isdir(d)]
    return max(dirs, key=lambda d: tuple(int(x) for x in os.path.basename(d)[1:].split(".")))


def cases(only=None, skip_work=False):
    ref = _latest_reference()
    for f in sorted(glob.glob(os.path.join(ref, "mission_*.json"))):
        name = os.path.basename(f)[:-5]
        if only and name not in only:
            continue
        mpath = os.path.join(APP, "tests", "missions", name + ".json")
        if not os.path.exists(mpath):
            continue
        fresh = os.path.join(EXACT_DIR, name + ".json")
        if os.path.exists(fresh):
            yield name, ("mission", mpath), (lambda f=fresh: json.load(open(f, encoding="utf-8")))
        else:
            yield name, ("mission", mpath), (lambda f=f: json.load(open(f, encoding="utf-8"))["run"])
    if skip_work:
        return
    for wf in WORK_FILES:
        name = wf[:-5]
        if only and name not in only:
            continue
        p = os.path.join(APP, "scenarios", wf)
        if os.path.exists(p):
            yield name, ("work", p), (lambda p=p: _kept_exact(p))


def _kept_exact(p: str):
    d = json.load(open(p, encoding="utf-8"))
    kept = (d.get("results") or {}).get("kept") or []
    return kept[-1]["exact"] if kept and kept[-1].get("exact") else None


def load_mission(kind: str, path: str) -> dict:
    from radar.plan import optimizer as mo
    if kind == "mission":
        return mo.load_mission(path)
    from sim import document as doc_m
    mission, _alerts = doc_m.mission_for_calc(doc_m.load(path))
    return mission


def _faces_max(r: dict, key: str) -> float:
    return max((float(v.get(key, 0.0)) for v in (r.get("faces") or {}).values()), default=0.0)


def _faces_sum(r: dict, key: str) -> float:
    return sum(float(v.get(key, 0.0)) for v in (r.get("faces") or {}).values())


def volume_row(r: dict) -> dict:
    rng = r.get("range_km") or {}
    return {"status": r.get("status"), "freq_ghz": (r.get("frequency") or {}).get("freq_ghz"),
            "spacing": r.get("beam_spacing_hpbw"),
            "range_worst_km": rng.get("at_worst_scan") if isinstance(rng, dict) else None,
            "range_asked_km": rng.get("requested") if isinstance(rng, dict) else None,
            "short_pct": rng.get("positions_short_of_range_pct") if isinstance(rng, dict) else None,
            "e_max": _faces_max(r, "energy_fraction"), "t_max": _faces_max(r, "time_fraction"),
            "e_sum": _faces_sum(r, "energy_fraction"), "t_sum": _faces_sum(r, "time_fraction"),
            "positions": float(r.get("positions_total") or 0.0),
            "modes": sorted({f"{(b.get('wf') or {}).get('tx_mode')}x{(b.get('wf') or {}).get('b_tx')}"
                             for b in r.get("wf_by_bin", [])}),
            "rr_est_s": r.get("rr_est_mission_s")}


def mission_row(res: dict) -> dict:
    v = res.get("verdict") or {}
    pa = res.get("power_allocation") or {}
    mr = res.get("margin_reuse") or {}
    faces = {}
    for k, f in (res.get("faces_total") or {}).items():
        faces[k] = {"e": float(f.get("energy_fraction", 0.0)), "t": float(f.get("time_fraction", 0.0))}
    return {"verdict_state": v.get("state"), "counts": v.get("counts"),
            "nok": [c["id"] for c in v.get("constraints", []) if c.get("state") == "NOK"],
            "not_ok": {c["id"]: c.get("state") for c in v.get("constraints", []) if c.get("state") != "OK"},
            "limiting": v.get("limiting"), "allocation": pa.get("status"),
            "partial": [p.get("label") for p in pa.get("partial", [])],
            "peak": (res.get("peak") or {}).get("status"), "faces": faces,
            "rr_real_s": {s: x.get("rr_real_s") for s, x in (mr.get("sectors") or {}).items()},
            "relief": sorted((res.get("relief") or {}).keys()),
            "global_passes": (res.get("global_opt") or {}).get("passes"),
            "replans": (res.get("confirmation") or {}).get("replans")}


def compare(ex: dict, ru: dict) -> dict:
    vols = {}
    ex_s = {r["id"]: r for r in ex.get("sectors", [])}
    for r in ru.get("sectors", []):
        e = ex_s.get(r["id"])
        vols[r["id"]] = {"exact": volume_row(e) if e else None, "rules": volume_row(r)}
    me, mr = mission_row(ex), mission_row(ru)
    red = sorted(set(mr["not_ok"]) - set(me["not_ok"]))       # OK in the exact, not OK with the rules
    better = sorted(set(me["not_ok"]) - set(mr["not_ok"]))
    return {"volumes": vols, "mission": {"exact": me, "rules": mr}, "ok_to_not_ok": red, "not_ok_to_ok": better}


def _ratio(a, b):
    try:
        return float(b) / float(a) if float(a) > 0 else None
    except (TypeError, ValueError):
        return None


def _fmt(x, d=2):
    return "-" if x is None else (f"{x:.{d}f}" if isinstance(x, float) else str(x))


def markdown(variant: str, rows: list) -> str:
    out = [f"# Rule planner ablation, variant {variant}", "",
           "Per volume: exact -> rules. e / t: the largest face energy / S time share; ratio rules / exact.", "",
           "| case | volume | status | f GHz | spacing | range worst km (asked) | e max | t max | e sum x | t sum x |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        c = row["compare"]
        for vid, v in c["volumes"].items():
            e, r = v["exact"] or {}, v["rules"]
            out.append(f"| {row['case']} | {vid} | {e.get('status')} -> {r['status']} | {_fmt(e.get('freq_ghz'), 3)} -> "
                       f"{_fmt(r['freq_ghz'], 3)} | {_fmt(e.get('spacing'), 1)} -> {_fmt(r['spacing'], 1)} | "
                       f"{_fmt(e.get('range_worst_km'))} -> {_fmt(r['range_worst_km'])} ({_fmt(r['range_asked_km'])}) | "
                       f"{_fmt(e.get('e_max'), 3)} -> {_fmt(r['e_max'], 3)} | {_fmt(e.get('t_max'), 3)} -> "
                       f"{_fmt(r['t_max'], 3)} | {_fmt(_ratio(e.get('e_sum'), r['e_sum']))} | "
                       f"{_fmt(_ratio(e.get('t_sum'), r['t_sum']))} |")
    out += ["", "| case | rules s | verdict exact -> rules | NOK / ALERT exact -> rules | allocation | peak | "
            "OK -> not OK (!!) | not OK -> OK |", "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        c = row["compare"]
        me, mr = c["mission"]["exact"], c["mission"]["rules"]
        ce, cr = me.get("counts") or {}, mr.get("counts") or {}
        out.append(f"| {row['case']} | {row['rules_s']:.0f} | {me['verdict_state']} -> {mr['verdict_state']} | "
                   f"{ce.get('NOK', 0)}/{ce.get('ALERT', 0)} -> {cr.get('NOK', 0)}/{cr.get('ALERT', 0)} | "
                   f"{me['allocation']} -> {mr['allocation']} | {me['peak']} -> {mr['peak']} | "
                   f"{'!! ' + ', '.join(c['ok_to_not_ok']) if c['ok_to_not_ok'] else ''} | "
                   f"{', '.join(c['not_ok_to_ok'])} |")
    return "\n".join(out) + "\n"


def main(argv: list) -> int:
    variant, only, skip_work, planner = "baseline", None, False, "RULES"
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--set":
            os.environ["RADAR_RULES_SET"] = argv[i + 1]       # (before radar.estimate.rules is imported: workers inherit it)
            i += 2
            continue
        if a == "--only":
            only = set(argv[i + 1].split(","))
            i += 2
            continue
        if a == "--skip-work":
            skip_work = True
        elif a == "--light":
            planner = "LIGHT"
        else:
            variant = a
        i += 1
    from radar.estimate import rules
    os.makedirs(RES, exist_ok=True)
    base = os.path.join(RES, f"ablation_{variant}")
    todo = list(cases(only, skip_work))
    t_all = time.perf_counter()
    rows = []
    prog = open(base + ".progress.txt", "w", encoding="utf-8")
    for n, (name, (kind, path), exact_of) in enumerate(todo, 1):
        line = f"step {n}/{len(todo)}  elapsed {time.perf_counter() - t_all:.0f} s  case {name}"
        print(line, flush=True)
        prog.write(line + "\n")
        prog.flush()
        ex = exact_of()
        if ex is None:
            continue
        mission = load_mission(kind, path)
        t0 = time.perf_counter()
        ru = rules.plan(mission, kind=planner)
        dt = time.perf_counter() - t0
        rows.append({"case": name, "rules_s": dt, "compare": compare(ex, ru)})
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump({"variant": variant, "set": os.environ.get("RADAR_RULES_SET"), "rows": rows}, f, indent=1,
                      default=str)
        with open(base + ".md", "w", encoding="utf-8") as f:
            f.write(markdown(variant, rows))
    line = f"done {len(rows)} cases in {time.perf_counter() - t_all:.0f} s -> {base}.md"
    print(line)
    prog.write(line + "\n")
    prog.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
