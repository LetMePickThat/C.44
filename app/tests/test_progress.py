#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Progress of the exact calculation (Documentation/Exact_calculation_progress_specification.md, task b)."""
from __future__ import annotations

import pytest

from core import progress as pg


def _line(fh, t, *f):
    fh.write("\t".join([f"{t:.3f}"] + [str(x) for x in f]) + "\n")


def test_progress_tracker(tmp_path):
    """Weights from the last measured durations (P1), the bar moved by the sub-steps done and never past the end of
    the one running nor backwards, the label of the parts running, the durations kept for the next calculation;
    events written by set / begin / phase / end."""
    fp, dp = str(tmp_path / "m.progress.txt"), str(tmp_path / "durations.json")
    a, b = pg.part_key("sector", {"id": "A"}), pg.part_key("sector", {"id": "B"})
    tr = pg.Tracker(fp, {a: ("Sector A (1/2)", 1.0), b: ("Sector B (2/2)", 3.0)}, durations_path=dp)
    assert tr.est[a] == tr.est[b] == pg.DEFAULT_PART_S          # nothing measured yet
    t0 = tr.t0
    with open(fp, "w", encoding="utf-8") as fh:
        _line(fh, t0, "begin", a, "Sector A (1/2)")
        _line(fh, t0 + 1, "phase", a, "frequencies", 0, 4)
        _line(fh, t0 + 3, "phase", a, "frequencies", 2, 4)      # half of the first of 4 phases
    s = tr.state(now=t0 + 3)
    assert s["fraction"] == pytest.approx(0.5 * (0.5 * 0.25))
    assert "Sector A (1/2) - frequencies 2/4" in s["label"]
    late = tr.state(now=t0 + 1000)["fraction"]                  # never past the end of the sub-step running
    assert late == pytest.approx(0.5 * (0.75 * 0.25))
    with open(fp, "a", encoding="utf-8") as fh:
        _line(fh, t0 + 10, "phase", a, "plan", 0, 1)
        _line(fh, t0 + 12, "end", a)
        _line(fh, t0 + 12, "begin", b, "Sector B (2/2)")
    s = tr.state(now=t0 + 12)
    assert s["fraction"] == pytest.approx(0.5) and s["label"].startswith("Sector B")
    with open(fp, "a", encoding="utf-8") as fh:
        _line(fh, t0 + 13, "begin", "stage|verdict", "Verdict")       # a part not known at the start
    assert tr.state(now=t0 + 13)["fraction"] >= 0.5 - 1e-12             # weighed in, the bar does not go back
    with open(fp, "a", encoding="utf-8") as fh:
        _line(fh, t0 + 20, "end", b)
        _line(fh, t0 + 21, "end", "stage|verdict")
    assert tr.state(now=t0 + 21)["fraction"] == pytest.approx(1.0)
    tr.finish(sizes={a: 1.0, b: 3.0})
    kept = pg.load_durations(dp)
    assert kept[a]["total_s"] == pytest.approx(12.0) and kept[a]["phases"]["frequencies"] == pytest.approx(9.0)
    tr2 = pg.Tracker(fp, {a: ("A", 1.0), pg.part_key("sector", {"id": "C"}): ("C", 2.0)}, durations_path=dp)
    assert tr2.est[a] == pytest.approx(12.0)
    assert tr2.est[pg.part_key("sector", {"id": "C"})] == pytest.approx(2.0 * 12.0)   # never measured: size x the
    # median rate of the parts measured (12 s per unit for A, 8 / 3 for B: the upper median of two)
    # events
    ev = str(tmp_path / "ev.txt")
    pg.set(ev)
    try:
        pg.begin("k|1", "Part")
        pg.phase("k|1", "plan", 1, 2)
        pg.end("k|1")
    finally:
        pg.set(None)
    lines = open(ev, encoding="utf-8").read().splitlines()
    assert [ln.split("\t")[1] for ln in lines if "\t" in ln] == ["begin", "phase", "end"]
    assert sum(ln.startswith("step ") for ln in lines) == 3
