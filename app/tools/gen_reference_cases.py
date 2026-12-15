#!/usr/bin/env python3
"""Generates Documentation/reference/Reference_cases.md, the reference cases of the frozen model (step 5.6, user 5 December 2026).

    python tools/gen_reference_cases.py

Part A, verification matrix: for every model section of the design reference (Documentation/reference/design/radar_design.tex),
the tests its "Validity, limitations and verification" subsection cites, with what each checks (first sentence of the
test's docstring); then the tests the reference does not cite, by file. The citation lives in the reference only: this
document is derived, never edited by hand.
Part B, reference missions: the archive tests/reference/<version>/ (tests/freeze_reference.py), one sheet per case:
what it exercises (CASES below), mission verdict, limiting resource, key figures (testbench.key_figures).
Test values, not radar performance.
"""
from __future__ import annotations

import ast
import glob
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import testbench as tb  # noqa: E402

TEX = os.path.join(ROOT, "Documentation", "reference", "design", "radar_design.tex")
OUT = os.path.join(ROOT, "Documentation", "reference", "Reference_cases.md")
GROUPING_SECTIONS = ("Other functions", "Software")

# What each case exercises (written from the mission files, 5 December 2026; reviewed by the user)
CASES = {
    "model": "The radar alone, without a mission: range of the long-range search waveform at 2.8 GHz on the boresight "
             "and at 70 deg of scan for the ST, RV and SHIP classes; search positions per face at 2.7, 2.8 and "
             "2.9 GHz; environment terms with the Sun, the Moon and the Earth on the boresight of face 0; Ku look and "
             "confirmation tables.",
    "mission_example": "The illustrative mission, ship frame, no sky, no tracking: S01 box (1000 m2, 5000 km, "
                       "revisit 20 s), S02 cap (0.135 m2, 10-25 km/s, 500 km, revisit 5 s), S03 box over the sphere "
                       "above -40 deg (3000 m2, 8000 km, revisit 120 s): the basic path of the search optimiser, the "
                       "verdict and the detection of a redundancy (S02 detects the target of S03).",
    "mission_example_csv": "Sectors S01 and S02 of the illustrative mission read from a CSV file (box and cap): the "
                           "CSV reader of the mission files.",
    "mission_veille500": "Forward 30 deg cone split per face (ST class, 1000 m2, 8000 km, revisit 120 s) and a KV "
                         "search up to 75 deg of elevation (0.135 m2, 25 km/s, 500 km, revisit 20 s): a mission "
                         "bound by the energy of the faces, verdict NOK on one P4 constraint.",
    "mission_redundancy_demo": "Ten sectors in pairs (A / B: trimmed, edge, short and long revisit, fine grid, "
                               "self-protection at 20 km): the redundancy search, its advice and the overlap "
                               "between faces.",
    "mission_synthetic_mix": "A forward cap (1000 m2, 6000 km, revisit 120 s), a KV box with a tracking bracket "
                             "(0.135 m2, 25 km/s, 500 km, revisit 20 s) and a ship-class box confirmed in KU7 (3000 "
                             "m2, 3000 km, revisit 60 s): search, Ku confirmation and tracking budgets together.",
    "mission_sky_demo": "A sky in the ship frame: the Sun inside sector SUN, the Earth limb in sector EARTH, the "
                        "Moon in sector MOON with Ku tracking, a galactic frame: sky noise, blinding and T_sys "
                        "budgets of the volumes.",
    "mission_target_library": "One sector per class of the target library (RV, RV retro, SHIP, DEBRIS, DECOY): RCS, "
                              "fluctuation, coherence time and discrimination taken from the library.",
    "mission_environment": "An Earth cap at 21000 km (ship class, surface shadow and clutter, ionosphere: 50 TECU, "
                           "20000 nT), an RV with a self-protection jammer at 500 km, a 10 m2 volume under stand-off "
                           "jamming at 3000 km: environment terms, jammers and burn-through.",
    "mission_frames": "Low Earth orbit at 400 km, 51.6 deg, ship pointed to the nadir; one sector per frame (ship, "
                      "inertial, RTN, limb, an inertial axis) with an inertial sky consistent with the navigation: "
                      "the frames of the volumes.",
}


def tex_citations():
    """[(section title, [test names])] in the order of the reference."""
    out, cur, sec = [], None, ""
    # (the whole \code{...} is the test's name: \code{tests/test\_track.py}, a file, is no test named "tests")
    pat = re.compile(r"\\code\{(test(?:\\_(?:\\allowbreak\{\})?|[A-Za-z0-9])+)\}")
    for line in open(TEX, encoding="utf-8").read().splitlines():
        s = re.match(r"\\section\{(.*?)\}", line)
        if s:
            sec = s.group(1)
            cur = (sec, [])
            out.append(cur)
        s = re.match(r"\\subsection\{(.*?)\}", line)
        if s and sec in GROUPING_SECTIONS:   # sections made of several topics: one entry per subsection
            cur = ({"Tests": "Test bench and infrastructure"}.get(s.group(1), s.group(1)), [])
            out.append(cur)
        for c in pat.findall(line):
            name = c.replace("\\allowbreak{}", "").replace("\\_", "_")
            if cur is not None and name not in cur[1]:
                cur[1].append(name)
    return [(t, names) for t, names in out if names]


def all_tests():
    """name -> (file, first sentence of the docstring)."""
    tests = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "tests", "test_*.py"))):
        for n in ast.parse(open(f, encoding="utf-8").read()).body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
                d = " ".join((ast.get_docstring(n) or "").split())
                m = re.match(r"(.+?[^.]\.)(\s|$)", d)        # up to the first full stop (not an ellipsis)
                d = m.group(1) if m else d
                if len(d) > 240:                              # long first sentences cut at a word
                    d = d[:240].rsplit(" ", 1)[0] + " ..."
                tests[n.name] = (os.path.basename(f), d or "(no docstring)")
    return tests


def cell(s: str) -> str:
    return s.replace("|", "\\|")


def fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) < 1e5 else f"{v:,.0f}"
    return "-" if v is None else str(v)


def main() -> int:
    man_path = os.path.join(tb.REFERENCE_DIR, tb.REFERENCE_VERSION, "MANIFEST.json")
    man = json.load(open(man_path, encoding="utf-8"))
    cites, tests = tex_citations(), all_tests()
    cited = {t for _, names in cites for t in names}
    unknown = sorted(cited - set(tests))
    if unknown:
        print(f"the reference cites tests that do not exist: {unknown}")
        return 1
    L = ["# Reference cases of the frozen model", "",
         "This document is **generated** by `tools/gen_reference_cases.py`; do not edit it by hand. It holds the "
         "reference cases of step 5.6: the verification matrix of the model (part A) and the reference missions of "
         "the frozen model (part B). The values of part B come from the test missions: **they are test values, not "
         "the performance of the radar**.", "",
         f"- Model version: **{man['model_version']}**; stamp of the values `{man['values_stamp']}`; archived on "
         f"{man['date']} at commit `{man['commit']}`",
         f"- Generated on {time.strftime('%Y-%m-%d')}",
         f"- Tests: {len(tests)}; cited by the design reference: {len(cited)}; not cited: {len(tests) - len(cited)}",
         "", "## A. Verification matrix", "",
         "For every model of the design reference (`Documentation/reference/design/radar_design.tex`), the tests that its "
         "subsection *Validity, limitations and verification* cites, and what each checks (first sentence of the "
         "docstring of the test). The kinds of evidence are described in the reference, section *How the model is "
         "verified*: closed forms and scaling laws, hand derivations, exactness of the shortcuts, consistency of the "
         "caches, Monte-Carlo against the analytic model.", ""]
    for title, names in cites:
        L += [f"### {title}", "", "| Test | File | What it checks |", "|---|---|---|"]
        L += [f"| `{n}` | {tests[n][0]} | {cell(tests[n][1])} |" for n in names]
        L.append("")
    L += ["### Tests not cited by the design reference", "",
          "The scenario simulator (`test_sim.py`): it builds the flight and the truth, outside the radar model that "
          "the design reference describes. Any other test listed here is a check that no section cites yet.", "",
          "| Test | File | What it checks |", "|---|---|---|"]
    L += [f"| `{n}` | {f} | {cell(d)} |" for n, (f, d) in tests.items() if n not in cited]
    L += ["", "## B. Reference missions", "",
          f"The outputs of every case of the test bench, archived once in `tests/reference/{man['model_version']}/` "
          "and never refrozen (unlike the snapshots of `tests/snapshots/`). `tests/test_reference.py` compares the "
          f"current outputs with them at a relative tolerance of {man['rel_tol']:g} and reports a gap without failing "
          "(`tests/.reference_diff_last.md`): a later version of the model may differ, the gap stays traced. "
          "**Test values, not radar performance.**", ""]
    for case in man["cases"]:
        d = tb.load_reference(case)
        L += [f"### {case}", "", CASES.get(case, "(no description)"), ""]
        v = d.get("run", {}).get("verdict")
        if v:
            c = v["counts"]
            lim = v["limiting"]
            L += [f"- Verdict: **{v['state']}** ({', '.join(f'{k} {c[k]}' for k in ('OK', 'ALERT', 'DEGRADED', 'NOK'))}"
                  f" constraints); NOK priorities: {', '.join(v['nok_priorities']) or 'none'}",
                  f"- Limiting resource: {lim['resource']} of {lim['object']}, load {lim['load']:.3f} "
                  f"(ceiling {v['load_ceiling']:g})"]
            wr = v.get("with_reuse", {}).get("limiting")
            if wr:
                L.append(f"- With the margin reuse: {wr['resource']} of {wr['object']}, load {wr['load']:.3f}")
            L.append("")
        kf = tb.key_figures(case, d)
        L += ["| Key figure | Value |", "|---|---|"] + [f"| {k} | {fmt(x)} |" for k, x in kf.items()] + [""]
    open(OUT, "w", encoding="utf-8").write("\n".join(L))
    print(f"{OUT}: {len(cites)} sections, {len(cited)} tests cited, {len(tests) - len(cited)} not cited, "
          f"{len(man['cases'])} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
