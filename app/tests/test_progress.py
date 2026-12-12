#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Progress of the exact calculation (Documentation/Exact_calculation_progress_specification.md, task b)."""
from __future__ import annotations

import pytest

from core.infra import progress as pg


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
    t0 = round(tr.t0, 3)                                         # (the file holds the times to the ms)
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


def test_progress_events_of_the_exact_calculation(tmp_path, monkeypatch):
    """Task c: the exact calculation with a progress file gives the same result as without; the file holds the sector
    (expected, begun, its frequency batches, its plan, ended) and the mission-level passes, and the measured
    durations are kept (the next calculation of the same mission expects its passes)."""
    import json
    from core.infra import mission as md
    from core.plan import optimizer as mo
    monkeypatch.setattr(pg, "DURATIONS_PATH", str(tmp_path / "durations.json"))
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    ref = mo.run(json.loads(json.dumps(mission)), workers=1)
    fp = str(tmp_path / "m.progress.txt")
    got = mo.run(json.loads(json.dumps(mission)), workers=1, progress_file=fp)

    def clean(x):
        return {k: v for k, v in x.items() if not str(k).startswith("_")} if isinstance(x, dict) else x
    assert json.dumps(clean(got), sort_keys=True, default=str) == json.dumps(clean(ref), sort_keys=True, default=str)
    ev = [ln.split("\t") for ln in open(fp, encoding="utf-8").read().splitlines() if "\t" in ln]
    kinds = [(e[1], e[2].split("|")[0]) for e in ev if e[1] != "options"]   # (P8: the options line first)
    assert kinds[0] == ("expect", "sector") and ("begin", "sector") in kinds and ("end", "sector") in kinds
    phases = [e[3] for e in ev if e[1] == "phase" and e[2].startswith("sector|")]   # (task k: the stages have their own)
    assert "frequencies" in phases and phases[-1] == "plan"
    assert any(e[1] == "begin" and e[2] == "stage|Verdict" for e in ev)
    assert pg.path() is None                                  # the events stopped with the calculation
    kept = pg.load_durations(str(tmp_path / "durations.json"))
    sectors = [k for k in kept if k.startswith("sector|")]
    assert len(sectors) == 1 and kept[sectors[0]]["total_s"] > 0 and "plan" in kept[sectors[0]]["phases"]
    mkey = pg.part_key("mission", mission["sectors"])
    assert ("stage|Verdict", "Verdict") in pg.stages(mkey, str(tmp_path / "durations.json"))
    tr = pg.Tracker(fp, {}, durations_path=str(tmp_path / "durations.json"))
    assert tr.state()["fraction"] == pytest.approx(1.0)


def test_progress_dialog_of_rmp(tmp_path, monkeypatch):
    """Task d: the dialog of the exact calculation shows the Tracker's fraction (0-1000), the elapsed time, the time
    left and the part running with its sub-step (offscreen)."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from types import SimpleNamespace
    from PyQt5.QtWidgets import QApplication
    from suite.calc_progress import CalcProgress, options_text
    from suite.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    fp = str(tmp_path / "m.progress.txt")
    tr = pg.Tracker(fp, {}, durations_path=str(tmp_path / "d.json"))
    with open(fp, "w", encoding="utf-8") as fh:
        _line(fh, tr.t0, "expect", "sector|a", "Sector S01 (1/2)", "")
        _line(fh, tr.t0, "expect", "sector|b", "Sector S02 (2/2)", "")
        _line(fh, tr.t0, "begin", "sector|a", "Sector S01 (1/2)")
        _line(fh, tr.t0, "end", "sector|a")
        _line(fh, tr.t0, "begin", "sector|b", "Sector S02 (2/2)")
        _line(fh, tr.t0, "phase", "sector|b", "frequencies", 0, 10)
    dlg = CalcProgress(None, "Exact calculation", options_text({"global": {"compute_saturation": True}}))
    assert "saturation table ON" in dlg.lbl_options.text()
    assert "saturation table OFF" in options_text({"global": {}})
    me = SimpleNamespace(_progress_dlg=dlg, _tracker=tr)
    MainWindow._show_progress(me)
    app.processEvents()
    assert 500 <= dlg.bar.value() < 1000
    text = dlg.lbl_text.text()
    assert "elapsed" in text and "left" in text and "Sector S02 (2/2) - frequencies 0/10" in text
    from PyQt5.QtWidgets import QMessageBox     # (11 December 2026: Cancel asks for a confirmation first; answered
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))   # Yes, no window)
    asked = []                                  # P5: Cancel asks once, the window stays and says so
    dlg.cancel_requested.connect(lambda: asked.append(1))
    dlg.show()
    dlg.btn_cancel.click()
    dlg.close()                                 # (closing = Cancel, already asked: nothing more)
    MainWindow._show_progress(me)
    app.processEvents()
    assert asked == [1] and dlg.isVisible() and "Cancelling" in dlg.lbl_text.text()
    assert not dlg.btn_cancel.isEnabled() and dlg.windowModality() == 0   # (Qt.NonModal: P6)
    dlg.finish()


def test_cancel_inside_the_mission_level_passes():
    """P5 (user, 7 December 2026): a stop asked during a mission-level pass ends the calculation within one assembly
    (cancelled, no result), instead of the end of the pass; the next calculation is not affected."""
    import time
    from core.infra import mission as md
    from core.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    asked = {"stop": False, "t": None, "stages": []}

    def stage(text):
        asked["stages"].append(text.split(":")[0])
        if text.startswith("Assembly") and not asked["stop"]:
            asked["stop"], asked["t"] = True, time.perf_counter()
    out = mo.run(mission, workers=1, cancel_cb=lambda: asked["stop"], stage_cb=stage)
    assert out["cancelled"] and out["sectors"] == []
    assert asked["stages"] == ["Assembly"]                       # stopped in the first assembly, nothing after
    assert pg.get_cancel() is None
    again = mo.run(mission, workers=1)
    assert not again.get("cancelled") and again["sectors"]


def _plain(x):
    """The result as plain values (arrays as lists), for a comparison."""
    import numpy as np
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return _plain(x.tolist())
    if isinstance(x, np.generic):
        return x.item()
    return x


def test_resume_after_an_interruption(tmp_path):
    """P7 (user, 7 December 2026): every part of the exact calculation written as soon as it is done; a run
    interrupted after k parts, then run again, resumes after the last part done (parts read back, fewer written)
    and gives the result of an uninterrupted run; the checkpoints removed at the end; another mission (or other
    parameters, model, options) does not use them."""
    from core.infra import checkpoint as ckp
    from core.infra import mission as md
    from core.plan import optimizer as mo
    import os
    from testbench import differences
    a = dict(md.new_sector([]), id="S01", eps_min_deg=-30.0, eps_max_deg=30.0, phi_min_deg=0.0, phi_max_deg=90.0,
             range_km=500.0)
    b = dict(md.new_sector(["S01"]), id="S02", eps_min_deg=-20.0, eps_max_deg=40.0, phi_min_deg=60.0, phi_max_deg=150.0,
             range_km=400.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [a, b]}
    ref = _plain(mo.run(mission, workers=1))
    folder = str(tmp_path / "m.checkpoints")
    full = {}

    def counted(**kw):
        seen = {}
        real = ckp.start

        def spy(*args, **kws):
            seen["ck"] = real(*args, **kws)
            return seen["ck"]
        ckp.start = spy
        try:
            return mo.run(mission, workers=1, checkpoint_dir=folder, **kw), seen["ck"]
        finally:
            ckp.start = real
    out, ck = counted()                                  # (an uninterrupted run with checkpoints: the parts it has)
    assert not differences(ref, _plain(out)) and not os.path.exists(folder)
    full["parts"], full["hits"] = ck.saved, ck.hits      # (hits: a sector asked twice with the same content)
    assert full["parts"] >= 5, full                       # (2 sectors and the assemblies at least)
    for k in (1, full["parts"] // 2, full["parts"] - 1):  # interrupted after the first, the middle and the last part
        with pytest.raises(ckp.Interrupted):
            mo.run(mission, workers=1, checkpoint_dir=folder, _stop_after=k)
        assert os.path.isdir(folder)
        out, ck = counted()
        assert ck.hits == full["hits"] + k and ck.saved == full["parts"] - k, (k, ck.hits, ck.saved, full)
        diff = differences(ref, _plain(out))
        assert not diff, (k, diff[:5])
        assert not os.path.exists(folder)                 # (removed once the calculation ended)
    with pytest.raises(ckp.Interrupted):                  # another mission: the parts of the first not used
        mo.run(mission, workers=1, checkpoint_dir=folder, _stop_after=2)
    other = dict(mission, sectors=[dict(a, range_km=450.0), b])
    real = ckp.start
    hits = []
    for f in (folder, str(tmp_path / "fresh.checkpoints")):   # (its own repeats only: as in a fresh folder)
        seen = {}
        ckp.start = lambda *x, **y: seen.setdefault("ck", real(*x, **y))
        try:
            mo.run(other, workers=1, checkpoint_dir=f)
        finally:
            ckp.start = real
        hits.append(seen["ck"].hits)
    assert hits[0] == hits[1], hits


def test_resume_with_a_volume_relieved_in_full(tmp_path, monkeypatch):
    """V6.53.8 (user, 9 December 2026, option b): a volume relieved in full (RELIEVED) has the in-mission revisit of
    the volumes that relieve it (the slowest of them), set by the mission totals; a calculation interrupted at any
    part, even inside the relief pass, then resumed gives the whole result of an uninterrupted run (the key was
    missing after a resume: the relieved volume's first plan read back from its checkpoint, written before the
    mission totals). The pair A5_SHORT / B5_LONG of mission_redundancy_demo."""
    from core.infra import checkpoint as ckp
    from core.infra import mission as md
    from core.plan import optimizer as mo
    from core.plan import redundancy as red
    from testbench import differences
    monkeypatch.setattr(red, "RELIEF_ON", True)
    common = dict(shape="box", swerling=1, v_close_min_mps=100.0, confirm_mode="auto", new_targets_per_rr=1.0)
    a = dict(md.new_sector([]), id="A5_SHORT", phi_min_deg=310.0, phi_max_deg=340.0, eps_min_deg=0.0, eps_max_deg=20.0,
             rcs_m2=0.01, range_km=500.0, rr_target_s=5.0, v_close_max_mps=2000.0, **common)
    b = dict(md.new_sector(["A5_SHORT"]), id="B5_LONG", phi_min_deg=320.0, phi_max_deg=330.0, eps_min_deg=5.0,
             eps_max_deg=15.0, rcs_m2=1000.0, range_km=3000.0, rr_target_s=10.0, v_close_max_mps=3000.0,
             allow_ambiguous=True, **common)       # (V6.57.0: A5_SHORT's trains are ambiguous at 3000 km over 12 % of
    mission = {"global": md.empty_mission()["global"], "sectors": [a, b]}   # the scan; B allows it: relieved in full)
    raw = mo.run(mission, workers=1)
    by_id = {r["id"]: r for r in raw["sectors"]}
    assert by_id["B5_LONG"]["status"] == "RELIEVED" and by_id["B5_LONG"]["relieved_by"] == ["A5_SHORT"], by_id
    assert by_id["B5_LONG"]["rr_est_mission_s"] == by_id["A5_SHORT"]["rr_est_mission_s"]     # (option b)
    ref = _plain(raw)
    folder = str(tmp_path / "m.checkpoints")
    seen = {}
    real = ckp.start
    monkeypatch.setattr(ckp, "start", lambda *x, **y: seen.setdefault("ck", real(*x, **y)))
    out = mo.run(mission, workers=1, checkpoint_dir=folder)
    n_parts = seen["ck"].saved
    monkeypatch.setattr(ckp, "start", real)
    assert not differences(ref, _plain(out)) and n_parts >= 5, n_parts
    for k in sorted({1, n_parts // 2, n_parts - 2, n_parts - 1}):   # (the last parts: inside the relief pass)
        with pytest.raises(ckp.Interrupted):
            mo.run(mission, workers=1, checkpoint_dir=folder, _stop_after=k)
        diff = differences(ref, _plain(mo.run(mission, workers=1, checkpoint_dir=folder)))
        assert not diff, (k, diff[:5])


def test_progress_counters_inside_the_passes(tmp_path):
    """P9 (user, 7 December 2026): inside a mission-level pass, the counters shown ("assembly 2 - Ku budget 3/8");
    phases never measured: the bar on the pass's expected duration; measured: on their shares; a mission never
    computed expects the passes of the last calculation, the saturation table only when asked."""
    fp, dp = str(tmp_path / "m.progress.txt"), str(tmp_path / "durations.json")
    s = "stage|Reallocation"
    t0 = 1000.0
    with open(fp, "w", encoding="utf-8") as fh:
        _line(fh, t0, "begin", s, "Reallocation")
        _line(fh, t0 + 10, "phase", s, "assembly 1 - Ku budget", 3, 8)
    tr = pg.Tracker(fp, {}, dp)
    tr.known[s] = {"label": "Reallocation", "total_s": 100.0}
    tr.est[s] = 100.0
    st = tr.state(now=t0 + 20)
    assert "Reallocation - assembly 1 - Ku budget 3/8" in st["label"]
    assert st["fraction"] == pytest.approx(0.20, abs=0.01)            # (20 s of the 100 expected)
    with open(fp, "a", encoding="utf-8") as fh:
        _line(fh, t0 + 30, "phase", s, "assembly 1 - other budgets", 0, 1)
        _line(fh, t0 + 40, "phase", s, "assembly 2 - Ku budget", 8, 8)
        _line(fh, t0 + 50, "end", s)
    tr.state(now=t0 + 50)
    tr.finish(mission_key="mission|A")
    rec = pg.load_durations(dp)[s]
    assert list(rec["phases"]) == ["assembly 1 - Ku budget", "assembly 1 - other budgets", "assembly 2 - Ku budget"]
    fp2 = str(tmp_path / "m2.progress.txt")                            # the next calculation: the measured shares
    with open(fp2, "w", encoding="utf-8") as fh:
        _line(fh, t0, "begin", s, "Reallocation")
        _line(fh, t0 + 1, "phase", s, "assembly 2 - Ku budget", 4, 8)
    tr2 = pg.Tracker(fp2, {}, dp)
    f2 = tr2.state(now=t0 + 1)["fraction"]
    assert f2 == pytest.approx((20 + 10 + 0.5 * 10) / 40, abs=0.02)   # (shares 20, 10, 10 s: half of the third)
    assert pg.stages("mission|never", dp) == pg.stages("mission|A", dp) == [(s, "Reallocation")]
