"""Radar in the loop (roadmap step 6.4, Documentation/radar/Radar_in_the_loop_specification.md)."""
import ast
import os

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LOOP = os.path.join(os.path.dirname(HERE), "radar", "loop")


def test_loop_never_imports_the_world():
    """6.4-1 b (decisions I4, I5): the radar's package imports nothing of the world (truth/, sim/: the world gives it functions)."""
    bad = []
    for name in sorted(os.listdir(LOOP)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(LOOP, name), encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), name)
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""]
            bad += [f"{name}: {m}" for m in mods if m.split(".")[0] in ("sim", "truth")]
    assert not bad, bad


def test_interface_types():
    """6.4-1 b: a look checks its fields; an echo carries measurable quantities only (no id, no class)."""
    from dataclasses import fields
    from radar.loop import interface as itf
    assert itf.INTERFACE_VERSION == 5
    lk = itf.Look(look_id=0, t_s=1.5, face=2, band="S", dir_ship=(0.0, 0.6, 0.8), freq_ghz=2.8, pol="V",
                  waveform="W1", hpbw_deg=1.2)
    assert lk.face == 2
    for bad in ({"band": "X"}, {"pol": "C"}, {"face": 4}, {"dir_ship": (0.0, 1.0, 1.0)}, {"freq_ghz": 0.0}):
        kw = dict(look_id=0, t_s=0.0, face=0, band="S", dir_ship=(0.0, 0.0, 1.0), freq_ghz=2.8, pol="V",
                  waveform="W1", hpbw_deg=1.0)
        kw.update(bad)
        with pytest.raises(ValueError):
            itf.Look(**kw)
    names = {f.name for f in fields(itf.Echo)}
    assert not names & {"id", "oid", "object_id", "cls", "class_", "identity", "classes"}
    assert itf.Echo(look_id=0, range_km=10.0, range_rate_mps=-5.0, off_u_deg=0.1, off_v_deg=0.0,
                    rcs_dbsm=-10.0).snr_db is None


def test_plan_select_compare_rebuild(tmp_path):
    """6.4-1 c (I1, I6, I7): the kept calculation at t_nav_s is selected (none, or the mission changed: refused with a
    message); the rebuilt result must equal the kept one (floats within the tolerance, "_" keys left out); the plan is
    cached next to the mission and read back without a new calculation."""
    import copy
    import math
    from radar.loop import plan as lp
    kept = {"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.8}, "load": 0.5, "ok": True}],
            "verdict": {"state": "OK"}, "_computed_local": "06 Dec 18:00"}
    entries = [{"exact": kept, "t_s": 10.0, "mission_sig": "abc", "mission": {"sectors": []}},
               {"exact": {"x": 1}, "t_s": 20.0, "mission_sig": "abc", "mission": {}}]
    assert lp.select(entries, 10.0, "abc") is entries[0]
    with pytest.raises(lp.PlanError, match="no exact calculation kept at t = 30 s"):
        lp.select(entries, 30.0, "abc")
    with pytest.raises(lp.PlanError, match="the mission changed"):
        lp.select(entries, 10.0, "other")
    same = {"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.8 * (1 + 1e-12)}, "load": 0.5, "ok": True,
                         "_plan": object()}], "verdict": {"state": "OK"}}
    assert lp.compare(same, kept) == []
    assert lp.compare({"a": [1.0, float("nan")]}, {"a": [1.0, float("nan")]}) == []
    diff = lp.compare({"sectors": [{"id": "S01", "frequency": {"freq_ghz": 2.9}, "load": 0.5, "ok": False}],
                       "verdict": {"state": "NOK"}, "extra": 1}, kept)
    assert len(diff) == 4 and any("freq_ghz" in d for d in diff) and any("verdict/state" in d for d in diff)
    assert not math.isclose(2.9, 2.8)
    path = lp.cache_path(str(tmp_path / "m.json"), "abcdef0123456789xyz", 10.0)
    assert path.endswith("m.plan_abcdef0123456789_10.000.pkl")
    assert lp.cache_path(str(tmp_path / "m.json"), "abcdef0123456789xyz", 10.0, "LIGHT").endswith(
        "m.plan_abcdef0123456789_10.000_light.pkl")                    # (a type of plan per file, 11 December 2026)
    calls = []

    def run(mission, keep_plans=False, progress_cb=None, diagnostics=True):
        calls.append((keep_plans, diagnostics))
        return copy.deepcopy(same)
    p =lp.rebuild(entries[0], path, run)
    assert calls == [(True, False)] and p["result"]["sectors"][0]["id"] == "S01" and p["t_s"] == 10.0
    assert lp.rebuild(entries[0], path, run)["mission_sig"] == "abc" and calls == [(True, False)]      # (from the cache)
    # (user, 11 December 2026: no version lock) a rebuilt plan that differs is played, its differences carried
    p2 = lp.rebuild(entries[0], None, lambda m, keep_plans=False, progress_cb=None, diagnostics=True:
                    {"sectors": [], "verdict": {}})
    assert p2["differs"] and p2["result"] == {"sectors": [], "verdict": {}}
    assert "differs" not in p


def test_oracle_echoes():
    """6.4-1 d (I3, I5, O1, O3): a look commanded at a body gives its echo (range, range rate, zero offsets, RCS at
    the look's frequency and polarisation = the run's geometry at a record, for a table body (RV, FR) and a class
    body (SHIP)); 2 HPBW off the axis the echo is still there with its offset, 4 HPBW off there is none; the scoring
    row names the body, the echo does not."""
    import math
    import numpy as np
    from radar.plan import optimizer as opt
    from radar.loop.interface import Look
    from truth import geometry as geo
    from truth import oracle as so
    from truth import propagate as prop
    from test_sim import _orbit_sc
    rel = {"type": "relative", "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 100.0}
    objs = [{"id": "A", "class": "RV", "state": dict(rel, range_km=50.0),
             "attitude": [{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 20.0}}]},
            {"id": "S", "class": "SHIP", "state": dict(rel, range_km=80.0, phi_deg=120.0, eps_deg=10.0)}]
    sc = _orbit_sc(4.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr)
    orc = so.Oracle(sc, tr, g)
    t = 2.0
    k = int(np.argmin(np.abs(g.t_s - t)))
    assert g.t_s[k] == pytest.approx(t)
    m = tr.attitude("ship", t)
    r, _v = geo.states_at(tr, t)
    ra = r[0] + m @ geo.ARRAY_KM

    def look(oid, off_deg=0.0, look_id=0):
        d = (r[tr.row(oid)] - ra) @ m
        d /= np.linalg.norm(d)
        f, _w, _u, _v2 = opt.face_of(np.array([d[0]]), np.array([d[1]]), np.array([d[2]]))
        if off_deg:                                     # turned about an axis normal to it
            ax = np.cross(d, [0.0, 0.0, 1.0])
            ax /= np.linalg.norm(ax)
            a = math.radians(off_deg)
            d = d * math.cos(a) + np.cross(ax, d) * math.sin(a)
        return Look(look_id=look_id, t_s=t, face=int(f[0]), band="S", dir_ship=tuple(float(x) for x in d),
                    freq_ghz=geo.F_S_GHZ, pol="V", waveform="W", hpbw_deg=1.0)
    for oid in ("A", "S"):
        j = g.ids.index(oid)
        e = orc.look(look(oid, look_id=j))
        assert len(e) == 1 and abs(e[0].off_u_deg) < 1e-6 and abs(e[0].off_v_deg) < 1e-6
        assert e[0].range_km == pytest.approx(g.range_km[k, j], rel=1e-9)
        assert e[0].range_rate_mps == pytest.approx(g.range_rate_mps[k, j], abs=1e-6)
        assert e[0].rcs_dbsm == pytest.approx(g.rcs_s_dbsm[k, j], abs=1e-6)
        assert orc.scoring[-1] == (j, 0, oid)
    e2 = orc.look(look("A", off_deg=2.0, look_id=10))
    assert len(e2) == 1 and math.hypot(e2[0].off_u_deg, e2[0].off_v_deg) == pytest.approx(2.0, abs=1e-6)
    assert orc.look(look("A", off_deg=4.0, look_id=11)) == []
    assert so.CONE_HPBW == 3.0


def test_journals_and_driver(tmp_path, monkeypatch):
    """6.4-1 e (I1, I7): the radar journal and the scoring file read back what was written (versions checked); the
    driver reads the work file as the preparation does, plays its mission plans or, without them, RULES LIGHT online
    (said), and hands the radar its inputs as functions (navigation message at t, oracle) and writes both files next to the mission."""
    import json
    from infra import mission as cm
    from radar.loop import journal as lj
    from radar.loop import plan as lp
    from radar.loop.interface import Echo, Look
    from sim import document
    from sim import radar_run as rr
    from test_sim import _orbit_sc
    lk = Look(look_id=3, t_s=1.25, face=1, band="Ku", dir_ship=(1.0, 0.0, 0.0), freq_ghz=14.0, pol="H",
              waveform="KU7", hpbw_deg=0.3)
    ec = [Echo(look_id=3, range_km=12.5, range_rate_mps=-40.0, off_u_deg=0.01, off_v_deg=-0.02, rcs_dbsm=-12.0),
          Echo(look_id=3, range_km=13.0, range_rate_mps=5.0, off_u_deg=0.0, off_v_deg=0.0, rcs_dbsm=-3.0, snr_db=14.0)]
    p = str(tmp_path / "j.radar.npz")
    lj.write(p, {"a": 1}, [lk], ec)
    back = lj.read(p)
    assert back["meta"] == {"a": 1} and back["looks"] == [lk] and back["echoes"] == ec
    lj.write(p, {}, [], [])
    assert lj.read(p)["looks"] == [] and lj.read(p)["echoes"] == []
    sp = str(tmp_path / "j.scoring.npz")
    rr.write_scoring(sp, {}, [(3, 0, "A"), (3, 1, "E/RV#2")])
    assert rr.read_scoring(sp) == [(3, 0, "A"), (3, 1, "E/RV#2")]
    # the driver on a work file
    sc = _orbit_sc(3.0, [{"id": "A", "class": "RV", "state": {"type": "relative", "range_km": 50.0, "phi_deg": 0.0,
                                                               "eps_deg": 0.0, "v_close_mps": 0.0}}], step=0.1)
    mission = cm.empty_mission()
    mission["t_nav_s"] = 1.0
    wp = str(tmp_path / "work.json")
    with open(wp, "w", encoding="utf-8") as fh:
        json.dump({"format_version": 1, "mission": mission, "scenario": sc}, fh)
    # no plan of base (user, 11 December 2026, Mission_plans_specification.md): without mission plans the play starts
    # at t = 0 on a RULES LIGHT plan computed at once (cached), re-planned online, and says so (decision 6)
    from radar.estimate import rules
    from sim import mission_plans as mps
    calls = []
    monkeypatch.setattr(rules, "plan", lambda m, kind=None, **kw: calls.append(kind) or
                        {"sectors": [], "verdict": {"state": "OK"}, "planner": {"kind": kind}})
    doc = document.load(wp)
    sig = document.mission_signature(document.working_mission(doc, wp))
    assert document.playable(wp)[2] == document.NO_PLANS
    setup = rr.prepare(wp)
    assert calls == ["LIGHT"] and setup.plan_set is None and "RULES LIGHT" in setup.notice
    assert setup.inputs.meta["t_nav_s"] == 0.0 and setup.inputs.meta["mission_sig"] == sig
    rr.prepare(wp)
    assert calls == ["LIGHT"]                                    # (the start plan taken from its cache)
    nav = setup.inputs.nav(1.0)
    assert "q_ship_to_icrf" in nav
    assert isinstance(setup.inputs.oracle(Look(look_id=0, t_s=1.0, face=0, band="S", dir_ship=(0.0, 0.0, 1.0), freq_ghz=2.8,
                                               pol="V", waveform="W", hpbw_deg=1.0)), list)
    # a set of mission plans: played at their instants, no notice
    summ = mps.compute(wp, "LIGHT", the_instants=[(0.0, "start"), (2.0, "period")])
    assert summ["complete"] and [r["t_s"] for r in summ["instants"]] == [0.0, 2.0]
    mps.save_summary(wp, summ)
    assert document.playable(wp)[2] == "OK"
    setup = rr.prepare(wp)
    assert setup.plan_set is not None and setup.notice == "" and setup.inputs.meta["plans"] == "mission plans LIGHT"
    pre = setup.replanner(background=False)
    assert pre.instants == [0.0, 2.0] and pre.at(1.5) == 0.0 and pre.at(2.5) == 2.0 and pre.load(2.0)["t_s"] == 2.0
    again = mps.compute(wp, "LIGHT", the_instants=[(0.0, "start"), (2.0, "period")])
    assert all(r["reused"] for r in again["instants"])           # (resume: the files kept)
    # the parameter file changed (user, 13 December 2026): the set neither played nor taken again
    real_stamp = mps.params_stamp
    monkeypatch.setattr(mps, "params_stamp", lambda: "changed000000000")
    m_now = document.working_mission(document.load(wp), wp)
    assert mps.state(m_now, wp, summ) == mps.STATE_PARAMS and mps.current(m_now, wp) is None
    assert document.playable(wp)[2] == document.NO_PLANS
    fresh = mps.compute(wp, "LIGHT", the_instants=[(0.0, "start"), (2.0, "period")])
    assert not any(r["reused"] for r in fresh["instants"]) and fresh["store"] != summ["store"]
    monkeypatch.setattr(mps, "params_stamp", real_stamp)
    assert mps.current(document.working_mission(document.load(wp), wp), wp)["kind"] == "LIGHT"
    # the set defined as played (user, 13 December 2026): chosen when valid, else the newest valid
    rs = mps.compute(wp, "RULES", the_instants=[(0.0, "start"), (2.0, "period")])
    mps.save_summary(wp, rs)
    mission_now = lambda: document.working_mission(document.load(wp), wp)   # noqa: E731
    assert mps.current(mission_now(), wp)["kind"] == "RULES"                 # (the newest)
    assert mps.set_played(wp, "LIGHT")["played"] == "LIGHT"
    assert mps.current(mission_now(), wp)["kind"] == "LIGHT"
    mps.save_summary(wp, mps.compute(wp, "RULES", the_instants=[(0.0, "start"), (2.0, "period")]))
    assert mps.current(mission_now(), wp)["kind"] == "LIGHT"                 # (the choice kept by a new calculation)
    assert "played" not in mps.set_played(wp, None)
    assert mps.current(mission_now(), wp)["kind"] == "RULES"
    mps.set_played(wp, "RULES")
    assert mps.delete_set(wp, "RULES") == {"sets": [s for s in mission_now()[mps.KEY]["sets"]]}
    assert mps.current(mission_now(), wp)["kind"] == "LIGHT"                 # (the chosen set gone: the newest valid)
    rp, spp = rr.run(wp)
    assert rp == str(tmp_path / "work.radar.npz") and spp == str(tmp_path / "work.scoring.npz")
    assert lj.read(rp)["meta"]["mission"] == "work.json" and rr.read_scoring(spp) == []
    assert lj.read(rp)["meta"]["engine"] == "fast"
    assert [r["t_s"] for r in lj.read(rp)["meta"]["replans"]] == [2.0]   # (the plan of t = 2 s swapped in)
    rr.run(wp, python=True)
    assert lj.read(rp)["meta"]["engine"] == "python" and rr.read_scoring(spp) == []


def test_plan_identity_without_diagnostics():
    """I6 b (user, 6 December 2026): the rebuilt plan skips the operator's diagnostics; the identity check leaves out
    the saturation table, the redundancies, their verdict summary, the redundancy advice (the others renumbered) and
    the saturation warnings, and still sees any other difference."""
    from radar.loop import plan as lp
    kept = {"sectors": [{"id": "S01", "freq_ghz": 2.8}], "saturation": {"brackets": {"a": 3}},
            "redundancy": [{"sector": "S02"}], "warnings": ["saturation: bracket a has none", "other"],
            "verdict": {"state": "OK", "saturation": {"x": 1}, "redundancy": [1],
                        "advice": [{"n": 1, "kind": "redundancy"}, {"n": 2, "kind": "range_km", "note": "x"}]}}
    rebuilt = {"sectors": [{"id": "S01", "freq_ghz": 2.8}], "warnings": ["other"],
               "verdict": {"state": "OK", "saturation": {"x": 0},
                           "advice": [{"n": 1, "kind": "range_km", "note": "x"}]}}
    assert lp.compare(lp.without_diagnostics(rebuilt), lp.without_diagnostics(kept)) == []
    rebuilt["sectors"][0]["freq_ghz"] = 2.9
    assert len(lp.compare(lp.without_diagnostics(rebuilt), lp.without_diagnostics(kept))) == 1


@pytest.fixture(scope="module")
def small_plan():
    """A one-sector mission computed with its plans kept (as the rebuilt plan of a run), shared by the R1 tests."""
    import json
    from infra import mission as md
    from radar.plan import optimizer as mo
    sec = dict(md.new_sector([]), eps_min_deg=-60.0, eps_max_deg=60.0, phi_min_deg=0.0, phi_max_deg=90.0,
               range_km=500.0)
    mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
    res = mo.run(json.loads(json.dumps(mission)), workers=1, keep_plans=True, diagnostics=False)
    return mission, res


def test_look_tables_snr_within_tolerance(tmp_path, small_plan):
    """RMPv2 R1 b (decision C1, the user, 7 December 2026): the SNR read in the look tables (radar/loop/tables.py) at any
    scan angle of a bin and any range stays within tool.loop.snr_table_tol_db of the full model (montecarlo.bin_model
    solved at that very angle, the plan's waveform, Pfa and pulse scale); the tables are cached and read back."""
    import math
    from radar.plan import montecarlo as mc
    from radar.plan import optimizer as mo
    from radar.rf import radar_model as rm
    from radar.loop import tables as lt
    mission, res = small_plan
    sec = mission["sectors"][0]
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}
    path = str(tmp_path / "m.plan_test.tables.pkl")
    tabs = lt.load_or_build(plan, mission, path)
    assert os.path.exists(path) and lt.load_or_build(plan, mission, path).sectors.keys() == tabs.sectors.keys()
    st = tabs.sectors[sec["id"]]
    p = res["sectors"][0]["_plan"]
    tgt = mo.sector_target(sec)
    worst, checked = 0.0, 0
    for i in map(int, np.flatnonzero(st.valid)):
        w = p["wf"][i]
        r_c = rm.solve(w, st.freq_ghz, float(st.theta_deg[i]), tgt).range_km
        for dth in (-0.45, 0.3):
            th = float(st.theta_deg[i]) + dth
            if st.bin_of(th) != i or th < 0.0 or th > rm.band_for_frequency(st.freq_ghz).scan_limit_deg(st.freq_ghz):
                continue                             # (B1: the last planned bin may sit at the scan limit)
            reach = float(p["range_km"][i]) * rm.solve(w, st.freq_ghz, th, tgt).range_km / r_c \
                * float(p["pulse_scale"][i]) ** 0.25
            bm = mc.bin_model(w, st.freq_ghz, th, tgt, sec, float(p["pfa"][i]), p.get("beam_spacing_hpbw"), reach,
                              bool(p["short"][i]))
            for frac in (0.3, 1.0):
                r = frac * float(st.r_bin_km[i])
                full = bm.x_avail_db + 40.0 * math.log10(bm.r_bin_km / r)
                worst = max(worst, abs(st.snr_db(th, r, st.rcs_ref_dbsm + 3.0) - 3.0 - full))
                checked += 1
    assert checked > 10 and worst <= lt.SNR_TOL_DB, f"worst {worst:.3f} dB over {checked} checks"


class _ListSource:
    """A source of given tasks (the online scheduler's interface: next_t, pop)."""

    def __init__(self, tasks):
        self.tasks = sorted(tasks, key=lambda x: x.release)
        self.next_t = self.tasks[0].release if self.tasks else float("inf")

    def pop(self):
        task = self.tasks.pop(0)
        self.next_t = self.tasks[0].release if self.tasks else float("inf")
        return task


def _bare_scheduler(lanes_by_band):
    from radar.loop import schedule as ls
    o = ls.OnlineScheduler.__new__(ls.OnlineScheduler)
    o.lanes = lanes_by_band
    o.t = {b: 0.0 for b in ls.BANDS}
    o._slots = {b: [] for b in ls.BANDS}
    o.plans, o.look_id = {}, 0
    o.align = True
    o.thermal, o._g = ls.FaceThermal({}), {}           # V6.56.1 (no plan: the heat never sheds here)
    return o


def test_online_scheduler_equals_the_offline_rule():
    """RMPv2 R1 c (B1): with a single face the online scheduler starts every task when the offline rule of step 4.3
    does (montecarlo._greedy: priority then deadline, no preemption, recharge pauses), advanced in several steps."""
    from radar.plan import montecarlo as mc
    from radar.loop import schedule as ls
    rng = np.random.default_rng(5)
    tasks = []
    for n in range(400):
        prio = (int(rng.integers(0, 5)), int(rng.integers(0, 2)))
        rel = float(rng.uniform(0.0, 2.0))
        tasks.append(ls.Task(rel, prio, rel + float(rng.uniform(0.0, 0.5)), float(rng.uniform(1e-4, 8e-3)),
                             f"c{prio}", "search"))
    lim, ratio = 0.05, 0.3
    delay, pauses = mc._greedy([(x.release, x.prio, x.deadline, x.duration) for x in tasks], lim, ratio)
    want = sorted(x.release + d for x, d in zip(tasks, delay))
    lane = ls._Lane(0, "S", [_ListSource(tasks)], lim, ratio)
    o = _bare_scheduler({"S": [lane], "Ku": []})
    got = []
    for t_end in (0.3, 0.31, 1.0, 1.7, 10.0):
        got += [e.t_s for e in o.advance(t_end)]
    assert len(got) == len(tasks) and len(lane.pauses) == pauses
    assert np.allclose(sorted(got), want, rtol=0, atol=1e-12)


def test_online_scheduler_common_slots_and_harmonic():
    """RMPv2 R1 c (B3): the faces transmit a band in common slots (never overlapping, every task inside one, a slot
    as long as its longest task); a Ku task of a harmonic face never overlaps an S slot."""
    from radar.loop import schedule as ls
    rng = np.random.default_rng(7)

    def lane(face, band, n, harmonic=False):
        ts = []
        for _ in range(n):
            rel = float(rng.uniform(0.0, 1.0))
            ts.append(ls.Task(rel, (4, 0), rel + 1.0, float(rng.uniform(1e-4, 4e-3)), "x", "search"))
        ln = ls._Lane(face, band, [_ListSource(ts)], 1e9, 0.0)
        ln.harmonic = harmonic
        return ln
    o = _bare_scheduler({"S": [lane(k, "S", 150) for k in range(4)],
                         "Ku": [lane(0, "Ku", 100, True), lane(1, "Ku", 100)]})
    ev = o.advance(50.0)
    assert len(ev) == 4 * 150 + 200
    for b in ("S", "Ku"):
        sl = o.slots(b)
        assert all(sl[i][1] <= sl[i + 1][0] + 1e-15 for i in range(len(sl) - 1))
        for e in (x for x in ev if x.band == b):
            assert any(a - 1e-15 <= e.t_s and e.t_s + e.duration_s <= c + 1e-12 for a, c in sl)
    s_sl = o.slots("S")
    for e in (x for x in ev if x.band == "Ku" and x.face == 0):
        assert not any(a < e.t_s + e.duration_s and c > e.t_s for a, c in s_sl)


def test_online_scheduler_on_a_plan(small_plan):
    """RMPv2 R1 c: on a computed plan the online scheduler gives search looks (unit ship directions on their face,
    the plan's frequency and waveforms) and calibrations, increasing look ids, reproducible with the seed."""
    from radar.plan import optimizer as mo
    from radar.plan import scheduler as sch
    from radar.loop import schedule as ls
    mission, res = small_plan
    m = sch.mission_for_replay(mission, res)
    a = ls.OnlineScheduler(m, res, seed=3).advance(3.0)
    b = ls.OnlineScheduler(m, res, seed=3).advance(3.0)
    looks = [lk for e in a for lk in e.looks]
    # look ids: unique, numbered in creation order (two faces in one slot may be created out of the sorted order)
    assert looks and sorted(lk.look_id for lk in looks) == list(range(len(looks)))
    assert [(e.t_s, e.face, e.kind) for e in a] == [(e.t_s, e.face, e.kind) for e in b]
    assert any(e.kind == "cal" for e in a)
    o = ls.OnlineScheduler(m, res, seed=3)
    ev = o.advance(3.0)
    faces = {e.face for e in ev if e.band == "S"}
    if len(faces) > 1:                               # B3: the faces share the common slots (idle faces join them)
        assert len(o.slots("S")) < 0.8 * sum(1 for e in ev if e.band == "S")
    f = res["sectors"][0]["_plan"]["freq_ghz"]
    for lk in looks:
        d = np.array(lk.dir_ship)
        n = np.array(mo.face_frame(mo.FACE_PHI[lk.face])[0])
        assert d @ n > 0.0 and lk.freq_ghz == f and lk.waveform


def test_online_calibrations_staggered_per_face_and_band(small_plan):
    """RMPv2 engine calibration phase (spec section 8, Q2-Q3): face k and band b release their first calibration at
    (k x cal_phase_face_frac + [Ku] cal_phase_ku_frac) x the interval, all distinct, then one per interval: exactly N
    over N intervals; phase (0, 0) gives every calibration at t = 0 (the offline rule's window)."""
    from radar.plan import scheduler as sch
    from radar.loop import schedule as ls
    mission, res = small_plan
    m = sch.mission_for_replay(mission, res)

    def cal_sources(o):
        return [(ln.face, ln.band, s) for b in ls.BANDS for ln in o.lanes[b] for s in ln.sources
                if s.c.kind == "cal" and s.c.s > 0 and s.c.rho > 0]
    got = cal_sources(ls.OnlineScheduler(m, res, seed=3))
    assert len(got) == 8                              # 4 faces x 2 bands
    firsts = []
    for k, b, s in got:
        per = float(s.c.period)
        assert s.next_t == pytest.approx(ls.cal_phase_frac(k, b) * per, abs=1e-12)
        firsts.append(round(s.next_t / per, 9))
        n_int = 3
        rel = [s.pop().release for _ in range(n_int + 1)]
        assert sum(1 for t in rel if t < n_int * per) == n_int
        assert np.allclose(np.diff(rel), per, rtol=0, atol=1e-9)
    assert len(set(firsts)) == 8                      # no two faces / bands released together
    assert all(s.next_t == 0.0 for _k, _b, s in cal_sources(ls.OnlineScheduler(m, res, seed=3, cal_phase=(0, 0))))


def test_oracle_draws_the_rcs_per_look():
    """RMPv2 R1 d (C2, C3, C7, E3, E4): with a session seed the oracle draws the RCS of each echo per look: a body
    with a calculator table (RV -> FR) log-normal with the cell's spread, its mean power kept; a class body (SHIP,
    SW1/2) a Gamma power of shape 1, mean 1; the same seed gives the same draws; no seed: the mean (6.4-1)."""
    import math
    from radar.plan import optimizer as opt
    from radar.loop.interface import Look
    from truth import geometry as geo
    from truth import oracle as so
    from truth import propagate as prop
    from truth import rcs_truth as rt
    from test_sim import _orbit_sc
    rel = {"type": "relative", "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 100.0}
    objs = [{"id": "A", "class": "RV", "state": dict(rel, range_km=50.0),
             "attitude": [{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 20.0}}]},
            {"id": "S", "class": "SHIP", "state": dict(rel, range_km=80.0, phi_deg=120.0, eps_deg=10.0)}]
    sc = _orbit_sc(4.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr)
    t = 2.0
    m = tr.attitude("ship", t)
    r, _v = geo.states_at(tr, t)
    ra = r[0] + m @ geo.ARRAY_KM

    def look(oid):
        d = (r[tr.row(oid)] - ra) @ m
        d /= np.linalg.norm(d)
        f, _w, _u, _v2 = opt.face_of(np.array([d[0]]), np.array([d[1]]), np.array([d[2]]))
        return Look(look_id=0, t_s=t, face=int(f[0]), band="S", dir_ship=tuple(float(x) for x in d),
                    freq_ghz=geo.F_S_GHZ, pol="V", waveform="W", hpbw_deg=1.0)
    mean = {oid: so.Oracle(sc, tr, g).look(look(oid))[0].rcs_dbsm for oid in ("A", "S")}
    orc = so.Oracle(sc, tr, g, seed=11)
    n = 6000
    draws = {oid: np.array([orc.look(look(oid))[0].rcs_dbsm for _ in range(n)]) for oid in ("A", "S")}
    again = so.Oracle(sc, tr, g, seed=11)
    assert [again.look(look("A"))[0].rcs_dbsm for _ in range(5)] == list(draws["A"][:5])
    # table body: the spread of the cell, the mean power
    j = orc.ids.index("A")
    assert orc.files[j]
    mb = orc._body_matrix(j, t, orc._record(t))
    lk = look("A")
    to_radar = -(r[tr.row("A")] - ra) / np.linalg.norm(r[tr.row("A")] - ra)
    e_tx = m @ so._FACES[lk.face][2]
    e = e_tx - (e_tx @ to_radar) * to_radar
    e /= np.linalg.norm(e)
    el, az, psi = rt.aspect(mb[None], to_radar[None], e[None])
    sd = float(rt.table(orc.files[j]).spread_db("S", geo.F_S_GHZ, el, az, psi)[0])
    assert sd > 0.0
    assert float(np.std(draws["A"])) == pytest.approx(sd, rel=0.05)
    p_mean = 10.0 * math.log10(float(np.mean(10.0 ** (draws["A"] / 10.0))))
    assert p_mean == pytest.approx(mean["A"], abs=3.0 * sd / math.sqrt(n) * 3.0 + 0.05)
    # class body: exponential power (SW1/2), mean 1
    x = 10.0 ** ((draws["S"] - mean["S"]) / 10.0)
    assert float(np.mean(x)) == pytest.approx(1.0, abs=0.05) and float(np.var(x)) == pytest.approx(1.0, abs=0.12)


def test_outcome_of_a_look(small_plan):
    """RMPv2 R1 e (C1, C4, C5, B3, E5, O3): the SNR of an echo on the beam axis is the look table's, minus the
    structure's path loss; half a TX beam width off the axis the TX gain costs about 3 dB; a strong echo is always
    detected, a very weak one never, one returning in a common slot never; the false alarms per look average the
    plan's mean per pointing; the same seed gives the same outcome."""
    import math
    from radar.plan import scheduler as sch
    from radar.loop import outcome as lo
    from radar.loop import schedule as ls
    from radar.loop import tables as lt
    from radar.loop.interface import Echo
    mission, res = small_plan
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}
    tabs = lt.build(plan, mission)
    o = ls.OnlineScheduler(sch.mission_for_replay(mission, res), res, seed=2)
    lk = next(x for e in o.advance(2.0) for x in e.looks)
    sid, i = ls.parse_plan_ref(lk.waveform)
    st = tabs.sectors[sid]
    oc = lo.Outcome(tabs, seed=4)
    n_f = oc._faces[lk.face][0]
    theta = math.degrees(math.acos(float(np.asarray(lk.dir_ship) @ n_f)))
    r = 0.5 * float(st.r_bin_km[i])
    on = Echo(look_id=lk.look_id, range_km=r, range_rate_mps=-100.0, off_u_deg=0.0, off_v_deg=0.0,
              rcs_dbsm=st.rcs_ref_dbsm)
    base = float(st.x_avail_db[i]) + 40.0 * math.log10(float(st.r_bin_km[i]) / r) \
        + 40.0 * math.log10(float(np.interp(theta, st.theta_deg, st.h)) / float(st.h[i]))
    assert oc.mean_snr_db(lk, on) == pytest.approx(base, abs=1e-9)
    masked = Echo(**{**on.__dict__, "path_loss_db": 4.0})
    assert oc.mean_snr_db(lk, masked) == pytest.approx(base - 4.0, abs=1e-9)
    from radar.rf import radar_model as rm
    single = [x for e in o.advance(6.0) for x in e.looks
              if st.models.get(ls.parse_plan_ref(x.waveform)[1]) is not None
              and st.models[ls.parse_plan_ref(x.waveform)[1]].tx_beam is not None]
    if single:                                     # a single-beam look: the TX gain at its real offset
        lk1 = single[0]
        bm1 = st.models[ls.parse_plan_ref(lk1.waveform)[1]]
        on1 = Echo(**{**on.__dict__, "look_id": lk1.look_id})
        half = math.degrees(0.5 * bm1.tx_beam.hpbw * rm.lambda_m(lk1.freq_ghz) / rm.ARRAY_ENVELOPE_M)
        _nf, e_u, _ev, _dc, a_h, _av = oc._local_axes(lk1)
        off = Echo(**{**on1.__dict__, "off_u_deg": half / max(abs(float(a_h @ e_u)), 1e-3)})
        tx_loss = oc.mean_snr_db(lk1, on1) - oc.mean_snr_db(lk1, off)
        assert 2.0 < tx_loss < 4.5
    else:                                          # partition beams only: their TX lattice loss is drawn per look
        assert all(m.tx_samples is not None for m in st.models.values())
    strong = Echo(**{**on.__dict__, "rcs_dbsm": st.rcs_ref_dbsm + 40.0})
    weak = Echo(**{**on.__dict__, "rcs_dbsm": st.rcs_ref_dbsm - 60.0})
    got = [oc.look(lk, [strong, weak]) for _ in range(300)]
    assert all(any(d.echo_index == 0 for d in det) for _e, det in got)
    assert not any(d.echo_index == 1 for _e, det in got for d in det)
    assert all(e[0].snr_db is not None for e, _d in got)
    t_rx = lk.t_s + 2.0 * strong.range_km / lo.C_KMPS
    assert not any(d.echo_index == 0 for _ in range(100)
                   for d in oc.look(lk, [strong], [(t_rx - 1e-6, t_rx + 1e-6)])[1])
    oc_fa = lo.Outcome(tabs, seed=9, fa_per_pointing={(sid, lk.face): 0.2}, volume={sid: (500.0, 1000.0)})
    counts = [sum(d.echo_index == -1 for d in oc_fa.look(lk, [])[1]) for _ in range(20000)]
    assert float(np.mean(counts)) == pytest.approx(0.2, abs=4.0 * math.sqrt(0.2 / 20000))
    a = lo.Outcome(tabs, seed=5).look(lk, [on] * 5)
    b = lo.Outcome(tabs, seed=5).look(lk, [on] * 5)
    assert a == b


def test_engine_played_equals_headless(small_plan, tmp_path):
    """RMPv2 R1 f (A1, T8): one engine for both modes: advanced by the play clock's steps (0.05 s) it gives exactly
    the looks, echoes and detections of the headless run (1 s steps) with the same seed; every look is answered by the
    oracle and judged; the journal reads the detections back."""
    from radar.loop import engine as le
    from radar.loop import journal as lj
    from radar.loop.interface import Echo, RadarInputs
    mission, res = small_plan
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}

    def oracle(lk):                                  # one strong echo on the axis of every look, two weak off it
        return [Echo(look_id=lk.look_id, range_km=200.0, range_rate_mps=-300.0, off_u_deg=0.0, off_v_deg=0.0,
                     rcs_dbsm=20.0),
                Echo(look_id=lk.look_id, range_km=450.0, range_rate_mps=50.0, off_u_deg=0.5, off_v_deg=-0.3,
                     rcs_dbsm=-30.0)]
    inputs = RadarInputs(plan=plan, nav=lambda t: {}, oracle=oracle)
    tp = str(tmp_path / "t.tables.pkl")
    a = le.Engine(inputs, mission, seed=8, tables_path=tp)
    played = le.Step(0.0, 0.0)
    while a.t < 3.0 - 1e-12:
        st = a.advance(le.PLAY_STEP_S)
        played.looks += st.looks
        played.echoes += st.echoes
        played.detections += st.detections
    b = le.Engine(inputs, mission, seed=8, tables_path=tp).run_to(3.0, 1.0)
    assert played.looks and played.looks == b.looks and played.echoes == b.echoes
    assert played.detections == b.detections
    assert len(b.echoes) == 2 * len(b.looks) and all(e.snr_db is not None for e in b.echoes)
    strong = [d for d in b.detections if d.echo_index == 0]
    assert len(strong) >= 0.8 * len(b.looks)
    p = str(tmp_path / "j.radar.npz")
    lj.write(p, {}, b.looks, b.echoes, b.detections)
    assert lj.read(p)["detections"] == b.detections


def _fast_inputs(res):
    from radar.loop.interface import Echo, RadarInputs
    plan = {"version": 1, "t_s": None, "mission_sig": "test", "result": res}

    def oracle(lk):                                  # one strong echo near the axis, one weak off it
        return [Echo(look_id=lk.look_id, range_km=200.0, range_rate_mps=-300.0, off_u_deg=0.05, off_v_deg=0.0,
                     rcs_dbsm=12.0),
                Echo(look_id=lk.look_id, range_km=450.0, range_rate_mps=50.0, off_u_deg=0.5, off_v_deg=-0.3,
                     rcs_dbsm=-10.0)]
    return RadarInputs(plan=plan, nav=lambda t: {}, oracle=oracle)


def test_fast_scheduler_equals_the_online_scheduler(small_plan):
    """RMPv2 R1 g (spec section 9): the compiled scheduler gives exactly the events (instants, durations, kinds,
    priorities, releases, looks with their ids and geometry), the common slots and the recharge pauses of the Python
    online scheduler, advanced in uneven steps; then with two faces made harmonic, overloaded, a short contiguous
    limit (pauses), from small buffers (heap growth by the release bound, flushes, buffer and slot growth, a refill of
    the Poisson draws)."""
    import copy
    from radar.plan import scheduler as sch
    from radar.loop import fastsched as fs
    from radar.loop import schedule as ls
    mission, res = small_plan
    m = sch.mission_for_replay(mission, res)
    for seed, harm in ((1, False), (3, True)):
        r2 = copy.deepcopy(res)
        if harm:
            r2.setdefault("scheduler", {})["harmonic_faces"] = [0, 2]
        a = ls.OnlineScheduler(m, r2, seed=seed)
        if harm:                                     # overloaded faces (search 2e5 x faster), a short contiguous limit
            for band in ls.BANDS:
                for ln in a.lanes[band]:
                    ln.lim, ln.ratio = 1e-6, 0.5
                    for src in ln.sources:
                        if src.c.kind == "search":
                            src.c.period /= 2e5
                            src.next_t /= 2e5
                    ln.nr = min(x.next_t for x in ln.sources)
        b = fs.FastScheduler(m, r2, seed=seed, heap_cap=64, ev_cap=256, sl_cap=8, base=copy.deepcopy(a))
        ea, eb = [], []
        for t_end in ((0.003, 0.0031, 0.017, 0.03, 0.04, 0.05) if harm else (0.3, 0.31, 1.7, 3.0, 10.0, 30.0)):
            ea += a.advance(t_end)
            eb += b.events_as_objects(b.advance(t_end))
            b._handle(fs.REFILL)                     # (a refill between two steps changes no draw)
        assert ea and ea == eb
        assert sum(len(e.looks) for e in ea) > 100
        assert np.array_equal(np.array(a.slots("S")).reshape(-1, 2), b.slots("S"))
        assert np.array_equal(np.array(a.slots("Ku")).reshape(-1, 2), b.slots("Ku"))
        assert a.pauses() == b.pauses()
        assert {e.kind for e in ea} >= {"cal", "search"}
        if harm:
            assert sum(len(v) for v in a.pauses().values()) > 0


def test_heat_sheds_search_then_resumes_identically(small_plan):
    """V6.56.1 (phase 2 of the cooling, user 12 December 2026): a face whose loop buffer fills sheds P5 then P4 (its
    tier-4 search waits), resumes under shed_resume_frac; the compiled scheduler follows the same heat and levels
    (same events), advanced in other steps; the state comes back with a snapshot. The buffer made small, the removal
    nil, then large, to drive the levels."""
    import copy
    from radar.plan import scheduler as sch
    from radar.loop import fastsched as fs
    from radar.loop import schedule as ls
    mission, res = small_plan
    m = sch.mission_for_replay(mission, res)
    a = ls.OnlineScheduler(m, res, seed=2)
    assert any(int(s_.c.prio[0]) == 4 for ln in a.lanes["S"] for s_ in ln.sources if s_.c.kind == "search")
    b = fs.FastScheduler(m, res, seed=2, base=copy.deepcopy(a))
    for th in (a.thermal, b.thermal):
        th.buffer_j, th.q_out_w = 2e5, 0.0
    ea, eb = [], []
    for t_end in (0.7, 1.3, 2.9, 4.0):
        ea += a.advance(t_end)
    for t_end in (0.25, 2.0, 4.0):
        eb += b.events_as_objects(b.advance(t_end))
    assert ea == eb
    lv = a.thermal.level.copy()
    assert int(lv.max()) == 2 and np.array_equal(lv, b.thermal.level)
    hot = [f for f in range(4) if lv[f] == 2]
    t_held = min(t for t, f, _o, new, _x in a.thermal.transitions if new == 2 and f in hot)
    late = [e for e in ea if e.kind == "search" and e.face in hot and e.release_s > t_held + ls.THERMAL_STEP_S]
    assert not late                                   # P4 search of a hot face no longer released
    assert a.thermal.status()[hot[0]][2]              # alert: above the buffer
    snap = b.snapshot()
    for th in (a.thermal, b.thermal):
        th.q_out_w = 1e9                              # the removal drains the buffers: the search resumes
    ea2 = a.advance(6.0)
    eb2 = b.events_as_objects(b.advance(6.0))
    assert ea2 == eb2 and int(a.thermal.level.max()) == 0
    assert any(e.kind == "search" and e.face in hot and e.release_s > 4.0 for e in ea2)
    b.restore(snap)
    assert np.array_equal(b.thermal.level, lv) and b.src_held.any()


def test_fast_engine_equals_the_python_engine(small_plan, tmp_path):
    """RMPv2 R1 g (N2, N3): without false alarms the fast engine gives exactly the Python engine's looks, echoes and
    detections; with them, it is the same in the played mode (0.05 s steps) and headless (1 s steps); the oracle's
    pre-filter on arrays leaves the looks it drops without echo. (Shortened by the user, 13 December 2026: 2 s, 1 s,
    1 s instead of 20 s, 4 s, 3 s; about 600 detections per simulated second, about 10 s of computation each.)"""
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    mission, res = small_plan
    inputs = _fast_inputs(res)
    tp = str(tmp_path / "t.tables.pkl")
    a = le.Engine(inputs, mission, seed=8, tables_path=tp)
    b = fe.FastEngine(inputs, mission, seed=8, tables_path=tp)
    a.outcome.fa = {}
    b.p_fa[:] = 0.0
    ra, rb = a.run_to(2.0, 1.0), b.run_to(2.0, 1.0)
    assert ra.looks and ra.looks == rb.looks and ra.echoes == rb.echoes
    assert ra.detections and ra.detections == rb.detections
    assert rb.n_looks == len(rb.looks) and [e.t_s for e in ra.events] == [e.t_s for e in rb.events]
    c = fe.FastEngine(inputs, mission, seed=8, tables_path=tp)
    c.p_fa[c.p_valid] = 0.05
    steps = []
    while c.t < 1.0 - 1e-12:
        steps.append(c.advance(le.PLAY_STEP_S))
    played = fe.FastStep.merge(steps, c.sched)
    d = fe.FastEngine(inputs, mission, seed=8, tables_path=tp)
    d.p_fa[d.p_valid] = 0.05
    head = d.run_to(1.0, 1.0)
    assert played.looks == head.looks and played.echoes == head.echoes and played.detections == head.detections
    assert any(x.echo_index == -1 for x in head.detections)
    import dataclasses
    e = fe.FastEngine(dataclasses.replace(inputs, oracle_candidates=lambda ts, dd, hh: np.arange(len(ts)) % 2 == 0),
                      mission, seed=8, tables_path=tp)
    e.p_fa[:] = 0.0
    re_ = e.run_to(1.0, 1.0)
    asked = {x.look_id for x in re_.echoes}
    assert asked and len(asked) < re_.n_looks and len(re_.echoes) == 2 * len(asked)


def test_fast_engine_draws_statistically_equal(small_plan, tmp_path):
    """RMPv2 R1 g (N2): with false alarms the fast engine draws other values than the Python engine (its own
    generators), with the same laws: over 4 seeds, the false alarms and the echo detections of the two engines agree
    within 3 sigma (Poisson), and the false alarms' mean range within 3 standard errors. (Shortened by the user, 13
    December 2026: 4 seeds of 1 s at Pfa 0.2 instead of 6 of 20 s at 0.05 -- the false alarms cost nothing, the
    simulated time does: about 800 false alarms, 2400 detections, a 12 % gap seen instead of 4 %, 62 min -> 35 s.)"""
    import math
    from radar.loop import engine as le
    from radar.loop import fastengine as fe
    mission, res = small_plan
    inputs = _fast_inputs(res)
    tp = str(tmp_path / "t.tables.pkl")
    n_fa, n_det, r_fa = [0, 0], [0, 0], [[], []]
    for seed in range(4):
        a = le.Engine(inputs, mission, seed=seed, tables_path=tp)
        b = fe.FastEngine(inputs, mission, seed=seed, tables_path=tp)
        b.p_fa[b.p_valid] = 0.2
        a.outcome.fa = {k: 0.2 for k in set(a.outcome.fa) | {(sid, f) for sid in b.sched.sector_ids
                                                              for f in range(4)}}
        for i, r in enumerate((a.run_to(1.0, 1.0), b.run_to(1.0, 1.0))):
            n_fa[i] += sum(x.echo_index == -1 for x in r.detections)
            n_det[i] += sum(x.echo_index >= 0 for x in r.detections)
            r_fa[i] += [x.range_km for x in r.detections if x.echo_index == -1]
    for n in (n_fa, n_det):
        assert n[0] > 50 and abs(n[0] - n[1]) <= 3.0 * math.sqrt(n[0] + n[1])
    se = math.sqrt(np.var(r_fa[0]) / len(r_fa[0]) + np.var(r_fa[1]) / len(r_fa[1]))
    assert abs(np.mean(r_fa[0]) - np.mean(r_fa[1])) <= 3.0 * se


def test_oracle_look_many_equals_one_at_a_time():
    """RMPv2 R1 g: the oracle's batch (vectorised pre-filter, then the exact look) gives exactly the echoes, the RCS
    draws and the scoring rows of the looks answered one at a time, on looks at the bodies, near them and far off."""
    import math
    from radar.plan import optimizer as opt
    from radar.loop.interface import Look
    from truth import geometry as geo
    from truth import oracle as so
    from truth import propagate as prop
    from test_sim import _orbit_sc
    rel = {"type": "relative", "phi_deg": 0.0, "eps_deg": 0.0, "v_close_mps": 900.0}
    objs = [{"id": "A", "class": "RV", "state": dict(rel, range_km=30.0),
             "attitude": [{"t_s": 0.0, "attitude": {"type": "target", "id": "ship", "roll_deg": 20.0}}]},
            {"id": "S", "class": "SHIP", "state": dict(rel, range_km=80.0, phi_deg=120.0, eps_deg=10.0)},
            {"id": "B", "class": "DECOY", "state": dict(rel, range_km=5.0, phi_deg=60.0, eps_deg=-20.0)}]
    sc = _orbit_sc(6.0, objs, step=0.1)
    tr = prop.propagate(sc)
    g = geo.geometry(sc, tr)
    rng = np.random.default_rng(3)
    looks = []
    for n in range(600):
        t = float(rng.uniform(0.2, 5.8))
        m = tr.attitude("ship", t)
        r, _v = geo.states_at(tr, t)
        ra = r[0] + m @ geo.ARRAY_KM
        oid = ("A", "S", "B")[n % 3]
        d = (r[tr.row(oid)] - ra) @ m
        d /= np.linalg.norm(d)
        if n % 4 == 1:                                   # near: up to 4 beam widths off
            ax = np.cross(d, rng.standard_normal(3))
            ax /= np.linalg.norm(ax)
            a = math.radians(float(rng.uniform(0.0, 4.0)))
            d = d * math.cos(a) + np.cross(ax, d) * math.sin(a)
        elif n % 4 == 2:                                 # anywhere
            d = rng.standard_normal(3)
            d /= np.linalg.norm(d)
        f, _w, _u, _v2 = opt.face_of(np.array([d[0]]), np.array([d[1]]), np.array([d[2]]))
        looks.append(Look(look_id=n, t_s=t, face=int(max(f[0], 0)), band="S", dir_ship=tuple(float(x) for x in d),
                          freq_ghz=geo.F_S_GHZ, pol="V", waveform="W", hpbw_deg=1.0))
    looks.sort(key=lambda x: x.t_s)
    a, b = so.Oracle(sc, tr, g, seed=4), so.Oracle(sc, tr, g, seed=4)
    one = [a.look(lk) for lk in looks]
    many = b.look_many(looks)
    assert many == one and a.scoring == b.scoring
    assert sum(len(e) for e in one) > 100 and sum(1 for e in one if not e) > 100
    # RT-PERF V1 (16 December 2026): the per-instant values prepared in batches (overlapping, as the fast engine's
    # rounds: a look left for a later round prepared again) give the same echoes, draws and scoring rows (the angle
    # offsets to rounding: the ship-frame directions are a matrix product per instant)
    c = so.Oracle(sc, tr, g, seed=4)
    ts = np.array([lk.t_s for lk in looks])
    prep = []
    for i, lk in enumerate(looks):
        if i % 50 == 0:
            c.prepare_many(ts[i:i + 80])
        prep.append(c.look(lk))
    assert len(c._prep) > 0 and c.scoring == a.scoring
    for e1, e2 in zip(one, prep):
        assert len(e1) == len(e2)
        for x, y in zip(e1, e2):
            assert (x.look_id, x.range_km, x.range_rate_mps, x.rcs_dbsm, x.path_loss_db) == \
                   (y.look_id, y.range_km, y.range_rate_mps, y.rcs_dbsm, y.path_loss_db)
            assert abs(x.off_u_deg - y.off_u_deg) < 1e-9 and abs(x.off_v_deg - y.off_v_deg) < 1e-9


def test_player_clock_to_engine_adapter(small_plan, tmp_path, monkeypatch):
    """RMPv2 R5-min R5m-b1 (M10): the clock -> engine adapter. Advance: the played detections are the fast engine's,
    each placed at its range along the look's direction moved by its offsets; the rates per face. Restart (M8): a new
    engine at t with an empty state, its looks those of a full run from t on (the scheduler brought there, no look
    before t judged). Clock (M4): x achieved = x asked when the engine holds the pace; under a wall-time budget the
    clock slows down and the alert is raised; the speeds capped at the last of play_speeds; persistence (M6)."""
    from radar.loop import fastengine as fe
    from radar.loop import player as lp
    mission, res = small_plan
    # (the plan as asked, its margin reuse left out: played, this volume revisits at 1 s, not 30 s, and a restart at
    # 1.5 s falls inside a dwell of several looks, not the adapter's rule tested here; user 12 December 2026)
    res = {k: v for k, v in res.items() if k != "margin_reuse"}
    inputs = _fast_inputs(res)
    tp = str(tmp_path / "t.tables.pkl")
    make = lambda: fe.FastEngine(inputs, mission, seed=8, tables_path=tp)        # noqa: E731
    ref = make()
    steps = []
    while ref.t < 2.0 - 1e-12:
        steps.append(ref.advance(lp.PLAY_STEP_S))
    full = fe.FastStep.merge(steps, ref.sched)
    pl = lp.RadarPlayer(make)
    assert pl.advance_to(2.0) == pytest.approx(2.0)
    monkeypatch.setattr(lp, "REJECTED_PERSIST_S", lp.PERSIST_S)    # (every plot kept as long: all of them shown)
    shown = pl.plots_at(2.0)
    plots = [p for p, _a in shown]
    # (the detections up to the instant shown: the fast engine's last step may also give looks just after it)
    full.detections = [d for d in full.detections if d.t_s <= 2.0]
    assert full.detections and len(plots) == len(full.detections)
    assert all(0.0 < a <= 1.0 for _p, a in shown)
    looks = {lk.look_id: lk for lk in full.looks}
    for p, d in zip(plots, full.detections):
        assert p.t_s == d.t_s and p.range_km == d.range_km and p.false_alarm == (d.echo_index < 0)
        assert np.linalg.norm(p.pos_ship_km) == pytest.approx(d.range_km)
        if d.dir_meas is not None:                      # (confirmed: drawn at the measured direction, user 13 Dec)
            assert np.allclose(p.dir_ship, d.dir_meas)
            continue
        u_c = np.asarray(looks[d.look_id].dir_ship, float)
        off = np.degrees(np.arccos(np.clip(np.dot(p.dir_ship, u_c / np.linalg.norm(u_c)), -1.0, 1.0)))
        assert off == pytest.approx(np.hypot(d.off_u_deg, d.off_v_deg), abs=0.01)
    r = pl.rates()
    assert sum(v["looks_per_s"] for v in r.values()) > 0.0
    assert all(v["detections_per_s"] >= 0.0 and v["false_alarms_per_s"] >= 0.0 for v in r.values())
    rl = pl.recent_looks()                                      # M18: the recent pointings per face
    assert set(rl) == {0, 1, 2, 3} and sum(len(v) for v in rl.values()) > 0
    for f, items in rl.items():
        assert len(items) <= lp.RECENT_LOOKS_MAX and len(set(d for d, _b, _f in items)) == len(items)
        for d, band, fq in items:
            assert np.linalg.norm(d) == pytest.approx(1.0) and band in ("S", "Ku") and fq > 0.0
    t_last = max(p.t_s for p in pl._plots)                     # (the last step may go just past 2 s)
    assert pl.plots_at(t_last + lp.PERSIST_S) == []
    pl.restart(1.5)
    assert pl.t == pytest.approx(1.5) and pl.plots_at(1.5) == []
    pl.advance_to(2.0)
    assert all(p.t_s >= 1.5 for p, _a in pl.plots_at(2.0))
    again = make()
    again.start_at(1.5)
    st = again.advance(0.5)
    want = sorted(float(t) for t in full.lk_t if t >= 1.5)
    assert sorted(float(t) for t in st.lk_t) == pytest.approx(want)
    now = [0.0]
    wall = lambda: now[0]                                                       # noqa: E731
    pc = lp.PlayClock(lp.RadarPlayer(make, wall=wall), speed=10.0, wall=wall)
    pc.play()
    for _ in range(3):
        now[0] += 0.1
        pc.tick()
    assert pc.t == pytest.approx(3.0) and pc.achieved == pytest.approx(10.0) and not pc.alert

    def slow():                                                                  # every wall reading: 0.05 s later
        now[0] += 0.05
        return now[0]
    pc2 = lp.PlayClock(lp.RadarPlayer(make, wall=slow), speed=100.0, wall=slow, budget_s=0.0)
    pc2.play()
    for _ in range(3):
        pc2.tick()
    assert pc2.t < 3 * 100.0 * 0.1 and pc2.achieved < lp.PACE_ALERT_FRAC * 100.0 and pc2.alert
    pc2.seek(4.0)
    assert pc2.t == pytest.approx(4.0) and pc2.achieved is None
    assert pc2.set_speed(1000.0) == lp.SPEEDS[-1] == 100.0 and pc2.set_speed(40.0) == 30.0


def test_player_search_beams(small_plan, tmp_path):
    """RMPv2 R5-min M20: the search beams of a frame. The looks drawn in a frame covering (t_a, t_b] are those whose
    real transmission [t, t + dwell] meets it (paused: those transmitting at the instant), the search looks only; at
    most n_max, the latest. Each beam: its base on the face's aperture (in the face plane, within the octagon), its
    edge directions around the pointing at the real -3 dB beamwidth (the scan broadening along the scan plane only),
    its length the volume's range; a restart keeps no look before it. (The small plan's looks are quarter-face
    partition beams: their widths are the sub-aperture's.)"""
    from radar.rf import environment as env
    from radar.rf import radar_model as rm
    from radar.loop import fastengine as fe
    from radar.loop import player as lp
    from radar.loop.schedule import parse_plan_ref
    mission, res = small_plan
    inputs = _fast_inputs(res)
    tp = str(tmp_path / "t.tables.pkl")
    make = lambda: fe.FastEngine(inputs, mission, seed=8, tables_path=tp)        # noqa: E731
    ref = make()
    steps = []
    while ref.t < 2.0 - 1e-12:
        steps.append(ref.advance(lp.PLAY_STEP_S))
    full = fe.FastStep.merge(steps, ref.sched)
    ts = np.asarray(full.ev["t_s"])[full.lk_e]
    te = ts + np.asarray(full.ev["duration_s"])[full.lk_e]
    pl = lp.RadarPlayer(make)
    pl.advance_to(2.0)
    base, d, rng, face = pl.beams_between(1.0, 1.5, n_max=0)       # (all: the cap tested below)
    want = int(((ts <= 1.5) & (te > 1.0)).sum())
    assert want > 0 and len(rng) == want == len(base) == len(d) == len(face)
    paused = pl.beams_between(1.2, 1.2, n_max=0)
    assert len(paused[2]) == int(((ts <= 1.2) & (te >= 1.2)).sum())
    ranges = {s["id"]: float(s["range_km"]) for s in mission["sectors"]}
    assert all(any(r == pytest.approx(v) for v in ranges.values()) for r in rng)
    assert np.allclose(np.linalg.norm(d, axis=-1), 1.0)
    sel = (ts <= 1.5) & (te > 1.0)
    p = np.asarray(full.lk_p)[sel]
    s = ref.sched
    for j in range(len(rng)):
        n, eu, ev = (np.asarray(x) for x in env.face_frame(int(face[j])))
        c = env.array_centre_m(int(face[j]))
        assert np.allclose((base[j] - c) @ n, 0.0, atol=1e-9)              # on the face's plane
        assert np.linalg.norm(base[j] - c, axis=-1).max() < 0.6 * 4.2       # within the octagon (envelope 4.17 m)
        i = int(p[j])
        sid, ib = parse_plan_ref(s.p_ref[i])
        wf = s.plans[sid]["wf"][ib]
        kind = rm.tx_subaperture(wf)
        f = float(s.p_freq[i])
        k = rm.lambda_m(f) / rm.ARRAY_ENVELOPE_M
        if kind is None:                                                    # the real -3 dB widths in (u, v)
            du = dv = rm._pattern(f).tx.hpbw * k
        else:
            sa = rm.subaperture(wf.band, kind)
            du, dv = sa.hpbw_u * k, sa.hpbw_v * k
            off = np.linalg.norm(base[j].mean(axis=0) - c)                  # the base on its sub-aperture
            assert off > 0.5
        u0, v0 = (float(x) for x in s.p_uv[i])
        uu, vv = d[j] @ eu, d[j] @ ev
        if np.all(uu * uu + vv * vv < 0.9998):                              # (not clipped at the face's horizon)
            assert np.allclose(((uu - u0) / (du / 2)) ** 2 + ((vv - v0) / (dv / 2)) ** 2, 1.0, atol=1e-6)
    few = pl.beams_between(1.0, 1.5, n_max=3)
    assert len(few[2]) == 3
    pl.restart(1.5)
    assert len(pl.beams_between(1.0, 1.4)[2]) == 0


def test_player_export_to_display(small_plan, tmp_path):
    """Display speed point 1 (user, 12 December 2026): the engine process sends, turn by turn, the looks started in
    each span (each once) and what the steps added; the display's copy (ui.common.radar_layer._Mirror) gives the same
    beams, plots and confirmation states as the player itself."""
    from radar.loop import fastengine as fe
    from radar.loop import player as lp
    from ui.common.radar_layer import _Mirror
    from ui.common.radar_process import TrackEncoder
    mission, res = small_plan
    inputs = _fast_inputs(res)
    tp = str(tmp_path / "t.tables.pkl")
    pl = lp.RadarPlayer(lambda: fe.FastEngine(inputs, mission, seed=8, tables_path=tp))
    pl.start_export()
    mir = _Mirror()
    mir2, enc = _Mirror(), TrackEncoder()           # (RT-PERF P2 / P3: the engine process's own formats)
    t_sent, starts = 0.0, []
    for t in np.arange(0.1, 2.0 + 1e-9, 0.1):
        pl.advance_to(float(t))
        data = {"t": float(pl.t), "export": pl.drain_export()}
        exp = data["export"]
        data2 = {"t": data["t"], "export": dict(exp, tracks=enc.encode(exp["tracks"]))
                 if exp.get("tracks") is not None else exp}
        b_f, b_du, b_dv, b_k, b_s, b_uv, rng2, c0, c1 = pl.beams_started(t_sent, pl.t, n_max=0, params=True)
        if len(rng2):
            data2["beams"] = {"v": 2, "face": np.asarray(b_f, np.int8), "du": np.asarray(b_du, float),
                              "dv": np.asarray(b_dv, float), "kind": np.asarray(b_k, np.int8),
                              "sub": np.asarray(b_s, np.int8), "uv": np.asarray(b_uv, float),
                              "rng": np.asarray(rng2, float), "t0": np.asarray(c0, float), "t1": np.asarray(c1, float)}
        base, d, rng, face, b0, b1 = pl.beams_started(t_sent, pl.t, n_max=0)
        starts.append(b0)
        t_sent = pl.t
        if len(rng):
            data["beams"] = (base, d, rng, face, b0, b1)
        mir.take(data)
        mir2.take(data2)
        assert mir2.tracks == mir.tracks and [list(x) for x in mir2.tracks] == [list(x) for x in mir.tracks]
    b0 = np.concatenate(starts)                     # (each look once: as many as the looks started in (0, 2])
    assert len(b0) == len(pl.beams_started(0.0, 2.0, n_max=0)[4]) > 0
    for ta, tb in ((1.0, 1.5), (1.2, 1.2), (1.9, 2.0)):
        want = pl.beams_between(ta, tb, n_max=lp.BEAM_MAX)
        got = mir.beams_between(ta, tb)
        assert len(got[2]) == len(want[2])
        o_w, o_g = np.lexsort(want[1][:, 0, :].T), np.lexsort(got[1][:, 0, :].T)
        assert np.allclose(got[0][o_g], want[0][o_w]) and np.allclose(got[1][o_g], want[1][o_w])
        assert np.allclose(got[2][o_g], want[2][o_w])
        got2 = mir2.beams_between(ta, tb)               # (the numbers expanded by the display: the same beams)
        o_2 = np.lexsort(np.asarray(got2[1][:, 0, :], float).T)
        assert len(got2[2]) == len(want[2]) and np.array_equal(got2[2][o_2], want[2][o_w])
        assert np.array_equal(np.asarray(got2[1], np.float32)[o_2], want[1].astype(np.float32)[o_w])
        assert np.array_equal(np.asarray(got2[0], np.float32)[o_2], want[0].astype(np.float32)[o_w])
    assert [(p.t_s, op) for p, op in mir.plots_at(2.0)] == [(p.t_s, op) for p, op in pl.plots_at(2.0)]
    assert all(mir.plot_status(p) == pl.plot_status(p) for p, _op in pl.plots_at(2.0))


def test_track_codec_round_trip():
    """RT-PERF P2 (17 December 2026): the tracks sent as one float array plus the slow fields that changed
    (ui/common/radar_process TrackEncoder / TrackDecoder) are rebuilt as the same rows, keys in the same order; a row
    of another shape is sent whole; a track gone is forgotten on both sides."""
    from ui.common.radar_process import TrackDecoder, TrackEncoder

    def row(tid, t, lvl, probs):
        return {"track": tid, "t_s": t, "r_km": [1.0 + t, 2.0, 3.0], "v_kmps": [0.1, 0.2, 0.3 * t], "level": lvl,
                "sigma_deg": 0.01 * t, "sigma_r_km": 0.5, "class_probs": dict(probs),
                "char": {"rcs_s": (1.0, None, 1), "speed_kmps": 0.3 + t, "sigma_speed_kmps": 0.01}, "mode": "ku"}
    turns = [[row(1, 0.5, 1, {"a": 1.0}), row(2, 0.5, 2, {})],
             [row(1, 1.0, 1, {"a": 1.0}), row(2, 1.0, 3, {"b": 0.5}), {"track": 3, "t_s": 1.0, "r_km": None}],
             [row(2, 1.5, 3, {"b": 0.5})]]
    enc, dec = TrackEncoder(), TrackDecoder()
    sent = []
    for rows in turns:
        msg = enc.encode(rows)
        sent.append(sorted(msg["slow"]))
        got = dec.decode(msg)
        assert got == rows and [list(x) for x in got] == [list(x) for x in rows]
        assert [list(x["char"]) for x in got if "char" in x] == [list(x["char"]) for x in rows if "char" in x]
    assert sent == [[1, 2], [2, 3], []] and set(dec._slow) == {2} and set(enc._sent) == {2}


def test_ground_gate_asks_a_failed_sky_sample_again():
    """C3 (17 December 2026): a sky sample the world could not give is counted, gives no surface for that call and is
    asked again at the next call (no longer cached as "no surface"); a sample given is cached."""
    from radar.loop.ground import GroundGate
    calls = []

    def surf(t):
        calls.append(t)
        if len(calls) == 1:
            raise RuntimeError("truth not computed that far yet")
        return ()
    g = GroundGate(surf, step_s=1.0)
    d = np.array([[1.0, 0.0, 0.0]])
    assert np.isinf(g.ranges([0.2], d, [0.0])).all() and g.n_errors == 1 and "RuntimeError" in g.last_error
    assert np.isinf(g.ranges([0.3], d, [0.0])).all() and len(calls) == 2
    g.ranges([0.4], d, [0.0])
    assert len(calls) == 2 and g.n_errors == 1


def test_look_trusted_and_look_info_room():
    """RT-PERF P9 (17 December 2026): Look.trusted (the engine's hot path) builds the same look as Look() without its
    checks; M5: ConfirmManager.info_room drops the oldest half of look_info beyond INFO_MAX, the newest kept."""
    import types
    from radar.loop.confirm import ConfirmManager
    from radar.loop.interface import Look
    kw = dict(look_id=7, t_s=1.25, face=2, band="Ku", dir_ship=(0.0, 0.6, 0.8), freq_ghz=16.0, pol="V",
              waveform="A:ku", hpbw_deg=0.4)
    a, b = Look(**kw), Look.trusted(**kw)
    assert a == b and hash(a) == hash(b) and repr(a) == repr(b)
    with pytest.raises(Exception):
        b.t_s = 2.0
    cm = types.SimpleNamespace(look_info={k: (float(k), 0.1) for k in range(11)}, INFO_MAX=10)
    ConfirmManager.info_room(cm)
    assert list(cm.look_info) == list(range(6, 11))


def test_load_meters_cost_the_sources_again_after_an_update(monkeypatch):
    """C1 / V6.69.0 (17 December 2026): the RADAR STATUS loads (LiveLoad) and the margin reuse meter (radar/rt/play
    ReuseMeter) cost the sources again when the scheduler's generation moves (FastScheduler.adopt renumbers them in
    place) or when the scheduler is another one (a restart), never otherwise; radar/loop/live_load.inj_kind tells a
    Ku track update ("track N" job, or no job) from a confirmation stage."""
    import types
    from radar.loop import live_load as lv
    from radar.rt import play
    calls = []

    def costs(self, eng):                     # (the costs themselves: the plan's; here only when they are asked)
        calls.append((type(self).__name__, eng.sched.name, eng.sched.generation))
        key = (eng.sched, eng.sched.generation)
        if isinstance(self, lv.LiveLoad):
            self._src_cost, self._inj_arr, self._sched_id = np.zeros((0, 3)), np.zeros((4, 2, 2, 3)), key
        else:
            self._cost, self._inj_arr, self._sid, self._key = np.zeros((0, 5)), np.zeros((4, 2, 2, 3)), [], key
    monkeypatch.setattr(lv.LiveLoad, "_costs", costs)
    monkeypatch.setattr(play.ReuseMeter, "_costs", costs)
    eng = types.SimpleNamespace(sched=types.SimpleNamespace(name="a", generation=0, _jobs={}))
    ll, rm = lv.LiveLoad(1.0), play.ReuseMeter(window_s=1.0, grid=4)

    def step(t):
        ll.take(eng, t, {})
        rm.take(eng, types.SimpleNamespace(t0_s=t - 0.1, t1_s=t, ev={}))
    step(0.1)
    step(0.2)
    eng.sched.generation = 1
    step(0.3)
    eng.sched = types.SimpleNamespace(name="b", generation=1, _jobs={})
    step(0.4)
    assert [c[1:] for c in calls if c[0] == "LiveLoad"] == [("a", 0), ("a", 1), ("b", 1)]
    assert [c[1:] for c in calls if c[0] == "ReuseMeter"] == [("a", 0), ("a", 1), ("b", 1)]
    sch = types.SimpleNamespace(_jobs={1: ("track 3", (1, 0)), 2: ("confirmation", (2, 0))})
    assert lv.inj_kind(sch, np.array([-1, 1, 2, 5])).tolist() == [1, 1, 0, 0]
