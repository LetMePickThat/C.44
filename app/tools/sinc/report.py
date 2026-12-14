"""SINC: Documentation/fidelity/Sincerisation_report.md from tools/sinc/results/*.json (one table per model: measured gap,
tolerance, margin, state; the gaps out of tolerance gathered for SINC-d). Run from app/: python tools/sinc/report.py"""
from __future__ import annotations

import datetime
import os
import sys
from collections import defaultdict

from common import APP, TOL, load   # noqa: E402

OUT = os.path.join(APP, "Documentation", "fidelity", "Sincerisation_report.md")

SYNTHESIS = """## Synthesis for SINC-d (10 December 2026)

**Within tolerance**: S1 the engine against the plan (search and calibration x1.000, confirmation 0.97-1.03, the tracks
of a track file +0.03 % at 330, 430 and 520 s of TEST_MOON_RV_ATTACK); S4 the exact slice (an empty file gives the plan back
exactly, peak reserve 8 -> 7); S5 the engine's draws (false alarms within 1.6 sigma of their mean on every face, Pd of
the true echoes 0.1417 against 0.1430); S6 the look tables (C1); S2 on mission_example and TEST_MOON_VELOCITY_FRAME (raw
-11.2 .. +1.6 %, recalibrated within 7 %).

**Out of tolerance, grouped** (the user decides each in SINC-d):

| # | Model | Finding | Where |
|---|---|---|---|
| D1 | fast estimate (raw) | under-estimates S time and energy by 10-29 % on most missions with several volumes; recalibration on an exact run brings them within 8 % | veille500 (-22..-29 % uniform), synthetic_mix, frames, environment, redundancy_demo |
| D2 | fast estimate | sky noise: S time -64 .. +16 % per face, recalibration does not hold (-86 .. +51 %) | sky_demo |
| D3 | fast estimate | a saturated mission: the estimate fills every face to the load ceiling (1.6 MW each), the exact spends what each face needs (0.73-1.67 MW) | target_library (NOK) |
| D4 | fast track cost | the self-protection jammer and the clutter are ignored: -31 .. -100 % per face, 12 tracks unreachable for the exact and reachable for the fast cost | environment |
| D5 | fast track cost | sky noise ignored (cold sky by design, DI-3e): -32 .. -44 % for tracks in the Sun / Earth / Moon volumes | sky_demo |
| D6 | track cost (exact) | short range: the exact cost is not monotonic (200 km x8.5 the cost at 300 km, mission_example S02 L6), the fast cost misses it (x0.12); at 100 km -38 % | mission_example S02 |
| D7 | exact plan (arbiter) | the tracking budget counts the false alarms of a RELIEVED volume again (S02 of TEST_MOON_RV_ATTACK: 2.46 per revisit on top of S01's 2.41): the confirmation load of the false alarms twice; the engine draws S01's only | TEST_MOON_RV_ATTACK |

**SINC-d analysis** (10 December 2026, autonomy; measurements tools/sinc/d_findings.py, results D1 / D45 / D6; detail
and recommendations in Sincerisation_specification.md section 7, each fix the user's call):

| # | Cause found | Recommended |
|---|---|---|
| D1 | the exact's step 5.2 eclipse coupling (rho = S slot share) is missing from the fast estimate's instant profiles: with it each volume within -0.1 .. +4 % (plain -3 .. -25 %) | eclipse rho in the instant profiles (model change); S2 with an absolute floor too (tool) |
| D2 | the same coupling (EARTH: spacing 1.9 -> 1.4, then within 0.1 %), not the sky noise | D1's fix |
| D3 | the estimate is the rule without the exact's re-planning R3c: range 94 % at the revisits asked against 80 % and revisits x1.2-2.3; DEGRADED against NOK | accept for the MVP, 'indicative' shown; S2 judges a saturated mission by its verdict |
| D4 | the self-protection jammer is the only missing term of the fast track cost (and the 12 reachability disagreements); the clutter has no effect here, E_EARTH's gap is sky noise | jammer in the fast track cost (free) |
| D5 | sky noise only (T_sys 380-520 K): without it within -5 .. +12 % | T_sys of the direction in the fast track cost (0.07 s per new direction) |
| D6 | the fast cost's filter state on a range rounded UP (not prudent); with the state at its own range +0.4 .. +7.2 % everywhere; the exact's spikes are level thresholds (a marginal level 16 x dearer than L9) | state at the track's range; serve the cheapest tenable level >= asked (decision 23 revisited) |
| D7 | budget() prices a relieved volume's false alarms over its whole extent | scale its false alarms by its own planned positions (arbiter change, N3) |
"""




def f(x, nd=1, pct=True):
    if x is None:
        return "n/a"
    return f"{x:+.{nd}f} %" if pct else f"{x:.{nd}g}"


def rng(xs):
    xs = [x for x in xs if x is not None]
    return (min(xs), max(xs)) if xs else (None, None)


def s2(out: list, outs: list) -> None:
    d = load("S2")
    if not d:
        return
    tol = TOL["face_tol_pct"]
    out += ["## S2 fast estimate vs exact (test missions, per face)", "",
            f"Variant B raw (no calibration: a mission never computed exactly) judged at +/-{tol:g} %; variant C "
            "recalibrated on the same exact run, for information. Gap = estimate / exact - 1; n/a: the exact is below "
            "the floor (1 kW, 1e-5 of time).", "",
            "| Mission | B energy | B S time | B Ku time | B state | C energy | C S time | C Ku time | worst margin (B) |",
            "|---|---|---|---|---|---|---|---|---|"]
    for n, v in sorted(d.items()):
        if "error" in v:
            out.append(f"| {n} | error: {v['error'][:80]} | | | | | | | |")
            outs.append(("S2", n, "error", v["error"][:80]))
            continue
        cells, worst, bad = [], 0.0, []
        for tag in ("B_raw", "C_recalibrated"):
            rows = v["variants"][tag]["faces"]
            for q in ("energy_MW", "S_time", "Ku_time"):
                lo, hi = rng([r["gap_pct"] for r in rows if r["quantity"] == q])
                cells.append("n/a" if lo is None else f"{lo:+.1f} .. {hi:+.1f} %")
                if tag == "B_raw":
                    for r in rows:
                        if r["quantity"] == q and r["gap_pct"] is not None:
                            worst = max(worst, abs(r["gap_pct"]))
                            if r["state"] == "OUT":
                                bad.append(f"F{r['face']} {q} {r['gap_pct']:+.1f} %")
            if tag == "B_raw":
                cells.append("OUT" if bad else "OK")
        out.append(f"| {n} | " + " | ".join(cells) + f" | {tol - worst:+.1f} pts |")
        for b in bad:
            outs.append(("S2", n, b, f"tolerance {tol:g} %"))
    out.append("")


def s3(out: list, outs: list) -> None:
    d = load("S3")
    if not d:
        return
    tol, tolf = TOL["track_tol_pct"], TOL["track_face_tol_pct"]
    rows = [v for v in d.values() if "error" not in v]
    errs = [v for v in d.values() if "error" in v]
    out += ["## S3 fast cost of a track vs exact", "",
            f"{len(d)} test tracks ({len(errs)} errors). Per track judged at +/-{tol:g} %; per mission and face the sum "
            f"of the costs at +/-{tolf:g} %. The fast cost is under a cold sky by design (DI-3e).", ""]
    grp = defaultdict(list)
    for v in rows:
        grp[(v["mission"], "inside" if v["inside"] else "outside", v["level"])].append(v)
    out += ["| Mission | Where | Level | n | both reachable | reach disagree | gap min .. max | median | OUT |",
            "|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(grp):
        vs = grp[k]
        gs = sorted(v["gap_pct"] for v in vs if v["gap_pct"] is not None)
        dis = sum(not v["reach_agree"] for v in vs)
        nout = sum(v["state"] == "OUT" for v in vs)
        med = gs[len(gs) // 2] if gs else None
        out.append(f"| {k[0]} | {k[1]} | L{k[2]} | {len(vs)} | {len(gs)} | {dis} | "
                   + ("n/a" if not gs else f"{gs[0]:+.1f} .. {gs[-1]:+.1f} %") + f" | {f(med)} | {nout} |")
    out.append("")
    # per mission and face: the sums
    sums = defaultdict(lambda: [0.0, 0.0])
    for v in rows:
        if v["gap_pct"] is not None:
            s = sums[(v["mission"], v["face"])]
            s[0] += v["fast_cost"]
            s[1] += v["exact_cost"]
    out += ["| Mission | Face | sum fast / sum exact | state |", "|---|---|---|---|"]
    for (m, k), (a, b) in sorted(sums.items()):
        g = 100.0 * (a / b - 1.0) if b > 0 else None
        st = "n/a" if g is None else ("OK" if abs(g) <= tolf else "OUT")
        out.append(f"| {m} | F{k + 1} | {f(g)} | {st} |")
        if st == "OUT":
            outs.append(("S3", f"{m} F{k + 1}", f"sum of track costs {g:+.1f} %", f"tolerance {tolf:g} %"))
    out.append("")
    worst = sorted((v for v in rows if v["state"] == "OUT"), key=lambda v: -abs(v["gap_pct"]))[:10]
    if worst:
        out += ["Worst tracks out of tolerance:", "", "| Track | face | theta | exact why | gap |", "|---|---|---|---|---|"]
        for v in worst:
            out.append(f"| {v['key']} | F{v['face'] + 1} | {v['theta_deg']:.0f} deg | {v.get('exact_why') or ''} | "
                       f"{v['gap_pct']:+.1f} % |")
        out.append("")
    nd = [v for v in rows if not v["reach_agree"]]
    if nd:
        outs.append(("S3", "reachability", f"{len(nd)} tracks reachable by one model only",
                     "; ".join(sorted({(v.get('exact_why') or 'fast unreachable')[:60] for v in nd}))[:200]))
    nout = sum(v["state"] == "OUT" for v in rows)
    if nout:
        outs.append(("S3", "per track", f"{nout} of {len(rows)} tracks beyond +/-{tol:g} %", "see the table"))


def s4(out: list, outs: list) -> None:
    d = load("S4")
    if not d:
        return
    out += ["## S4 exact slice consistency", "", "| Mission | empty file = plan | differences | peak reserve (DI-4j) |",
            "|---|---|---|---|"]
    for n, v in sorted(d.items()):
        pr = v.get("peak_reserve")
        prs = "n/a" if not pr else f"{pr['volume']}: {pr['bracket_before']} -> {pr['bracket_with_one_live_track']} {pr['state']}"
        out.append(f"| {n} | {v['identity_state']} | {v['identity_diffs']} | {prs} |")
        if v["identity_state"] != "OK":
            outs.append(("S4", n, f"{v['identity_diffs']} values differ from the plan", str(v["first_diffs"][:3])[:200]))
        if pr and pr["state"] != "OK":
            outs.append(("S4", n, "peak reserve", str(pr)[:200]))
    out.append("")


def generic(name: str, title: str, out: list, outs: list) -> None:
    d = load(name)
    if not d:
        return
    out += [f"## {title}", ""] + d.get("_report_lines", []) + [""]
    for o in d.get("_outs", []):
        outs.append(tuple(o))


def main() -> int:
    out = ["# Sincerisation report (SINC)", "",
           f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M} by tools/sinc/report.py from tools/sinc/results/. "
           "Test values only: the gaps measure each model against the exact calculation (the arbiter), never the radar's "
           "performance. Tolerances: radar_system.toml [tool.sinc] (D, MVP values; Sincerisation_specification.md).", ""]
    outs: list = []
    body: list = []
    generic("S1", "S1 real-time engine vs plan", body, outs)
    s2(body, outs)
    s3(body, outs)
    s4(body, outs)
    generic("S5", "S5 engine statistics vs Monte-Carlo", body, outs)
    generic("S6", "S6 look tables vs full model", body, outs)
    out += [SYNTHESIS, "## Gaps out of tolerance (for SINC-d)", ""]
    if outs:
        out += ["| Model | Where | Gap | Note |", "|---|---|---|---|"] + [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in outs]
    else:
        out.append("none so far")
    out += [""] + body
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print(f"{OUT}: {len(outs)} gap(s) out of tolerance")
    return 0


if __name__ == "__main__":
    sys.exit(main())
