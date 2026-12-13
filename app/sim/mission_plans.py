#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MISSION_PLANS -- every plan of a mission computed beforehand, at the instants of the scenario where a change of plan
is needed (Documentation/Mission_plans_specification.md, user 11 December 2026: "remove the notion of base plan").
World side: the instants and the mission at each instant come from the scenario (navigation, sky); the radar side
(radar/loop/) only receives the plans.

  instants(world)             [(t_s, why)] of a new plan (MP-1): the start; the ship turned by REPLAN_ATTITUDE_DEG
                              (one per turn); a body moved by sky_trigger_deg / changed its apparent size by
                              sky_trigger_dist_pct (not while the ship turns); a body or a jammer entering or leaving a volume; at the latest every
                              REPLAN_PERIOD_S; scanned every SCAN_STEP_S
  compute(path, kind, ...)    the plans of the work file at every instant, of type kind (EXACT = REFERENCE, RULES =
                              RULES STANDARD, LIGHT = RULES LIGHT) (MP-2): each plan to a file next to the work file
                              (<work file>.mission_plans/<kind>_<signature>/t_<t>.pkl), an instant whose file is there
                              for the same mission skipped (resume); returns the summary kept in the mission
  current(mission, path)      the set of mission plans the play uses (MP-3): the set the user defined as played when
                              it is valid, else the most recently computed complete set whose signature is the
                              mission's, with its files; None else
  set_played(path, kind)      the set the user defines as played (None: automatic, the newest valid)
  load_plan(path, entry, t)   the detailed plan of one instant ({"version", "t_s", "mission_sig", "result",
                              "mission"}: the format of radar/loop/replan.swap_engine)

Command line: python -m sim.mission_plans <work file> [--kind EXACT|RULES|LIGHT] [--instants]
"""
from __future__ import annotations

import copy
import json
import math
import os
import pickle
import sys
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import numpy as np

from infra.params import P

from truth import engine
from . import document
from . import run as srun

KEY = document.MISSION_PLANS_KEY                 # the mission's section (derived: never in its signature)
VERSION = 1
SCAN_STEP_S = float(P.get("tool.mission_plans.scan_step_s"))
SKY_TRIGGER_DEG = float(P.get("tool.mission_plans.sky_trigger_deg"))           # a body moved this much (ship frame)
SKY_TRIGGER_DIST = float(P.get("tool.mission_plans.sky_trigger_dist_pct")) / 100.0   # or its apparent size changed
KINDS = ("EXACT", "RULES", "LIGHT")


class MissionPlansError(Exception):
    pass


@dataclass
class World:
    path: str
    mission: dict                                # the working mission (its flight plan's scenario linked)
    sig: str
    sc: dict
    truth: object
    navigation: object
    duration_s: float

    def mission_at(self, t: float) -> dict:
        return engine.mission_at(self.sc, self.truth, float(t), mission=self.mission)[0]

    def nav(self, t: float) -> dict:
        return self.navigation.message(float(t))


def world(path: str, progress_cb: Optional[Callable[[str, float], None]] = None) -> World:
    """The work file's world: its mission, its scenario's run (computed when missing), the navigation."""
    say = progress_cb or (lambda _s, _f: None)
    path = os.path.abspath(path)
    try:
        doc = document.load(path)
    except document.DocumentError as exc:
        raise MissionPlansError(str(exc)) from None
    if doc.scenario is None:
        raise MissionPlansError(f"{os.path.basename(path)}: no scenario, the mission plans need one")
    mission = document.working_mission(doc, path)
    fp = document.flight_plan_path(doc.scenario)
    npz = engine.journal_paths(fp)[0]
    if not os.path.exists(npz):
        say("computing the run of the flight plan", 0.0)
        srun.run(fp, progress_cb)
    sc, truth, _g, _nav, _meta = engine.load_journal(npz)
    duration = float(truth.t_s[-1]) if len(truth.t_s) else 0.0
    return World(path, mission, document.mission_signature(mission), sc, truth, engine.Navigation(sc, truth), duration)


# ----------------------------------------------------------------------------- MP-1 instants
def _points(phi_deg: float, eps_deg: float, radius_deg: float) -> np.ndarray:
    """(phi, eps) of a disk's centre and 8 points of its limb (radius capped at 89 deg)."""
    from radar.rf import frames
    c = frames.unit(phi_deg, eps_deg)
    pts = [(phi_deg, eps_deg)]
    r = math.radians(min(max(radius_deg, 0.0), 89.0))
    if r > 0.0:
        a = np.array([0.0, 0.0, 1.0]) if abs(c[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        e1 = np.cross(c, a)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(c, e1)
        for k in range(8):
            psi = k * math.pi / 4.0
            d = math.cos(r) * c + math.sin(r) * (math.cos(psi) * e1 + math.sin(psi) * e2)
            pts.append(frames.angles(d))
    return np.array(pts, float)


def _inside(mission_t: dict) -> frozenset:
    """{(object id, volume id)}: the bodies (any point of the disk) and the jammers (their direction) inside each
    volume of the mission at t (its volumes resolved in the ship frame at t)."""
    from radar.plan import optimizer as mo
    from radar.rf import frames
    m, _ = frames.resolve(copy.deepcopy(mission_t))
    g = m.get("global", {})
    sph = mo._sphere(float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0)))
    sky = g.get("sky") or {}
    objs = [(str(b["id"]), _points(b["phi_deg"], b["eps_deg"], b.get("angular_radius_deg", 0.0)))
            for b in sky.get("bodies", [])]
    objs += [(f"jammer {j['id']}", _points(j["phi_deg"], j["eps_deg"], 0.0)) for j in sky.get("jammers", [])]
    out = set()
    for sec in m.get("sectors", []):
        msk = sph.mask(sec)
        for oid, pts in objs:
            i = np.clip(np.floor((pts[:, 0] % 360.0) / (360.0 / sph.n_phi)).astype(int), 0, sph.n_phi - 1)
            j = np.clip(np.floor((pts[:, 1] + 90.0) / (180.0 / sph.n_eps)).astype(int), 0, sph.n_eps - 1)
            if msk[i, j].any():
                out.add((oid, str(sec.get("id"))))
    return frozenset(out)


def instants(w: World, progress_cb: Optional[Callable[[float], None]] = None) -> List[Tuple[float, str]]:
    """[(t_s, why)] of a new plan over the scenario (MP-1, decision 1)."""
    from radar.estimate import rules
    from radar.loop import replan as lr
    att = lr.Replanner(lambda t: {}, 0.0, lr.REPLAN_PERIOD_S, nav=w.nav)
    out = [(0.0, "start")]
    m0 = w.mission_at(0.0)
    t_ref, sky_ref, ins_ref = 0.0, m0["global"].get("sky"), _inside(m0)
    n = int(math.floor(w.duration_s / SCAN_STEP_S + 1e-9))
    for k in range(1, n + 1):
        t = k * SCAN_STEP_S
        if progress_cb is not None and k % 10 == 0:
            progress_cb(t / max(w.duration_s, 1e-9))
        why = None
        if att.attitude_due(t_ref, t):
            why = "attitude"
        mt = w.mission_at(t)
        sky = mt["global"].get("sky")
        ins = _inside(mt)
        if why is None and ins != ins_ref:
            ch = sorted(ins ^ ins_ref)
            why = "enters / leaves a volume: " + ", ".join(f"{o} {'in' if (o, v) in ins else 'out of'} {v}"
                                                           for o, v in ch[:4])
        # (a body's move caused by the ship's turn is the attitude rule's: no sky trigger while the ship turns faster
        # than replan_settle_dps, user 11 December 2026)
        turning = lr.turned_deg(w.nav, max(0.0, t - 1.0), t) >= lr.REPLAN_SETTLE_DPS * min(1.0, t)
        if why is None and not turning and not rules.sky_close(sky_ref, sky, SKY_TRIGGER_DEG, SKY_TRIGGER_DIST):
            why = "sky"
        if why is None and lr.REPLAN_PERIOD_S > 0.0 and t - t_ref >= lr.REPLAN_PERIOD_S - 1e-9:
            why = "period"
        if why is not None:
            out.append((float(t), why))
            t_ref, sky_ref, ins_ref = t, sky, ins
    return out


# ----------------------------------------------------------------------------- MP-2 calculation and storage
def params_stamp() -> str:
    """The stamp of the parameter values the plans are computed with (infra.params.values_stamp: every value of
    radar_system.toml the computations use; user, 13 December 2026: a set computed before a change of the parameter
    file is neither taken again nor played)."""
    from infra.params import values_stamp
    return values_stamp()


def store_dir(path: str, kind: str, sig: str, stamp: str = "") -> str:
    name = f"{kind.lower()}_{sig[:16]}" + (f"_{stamp[:8]}" if stamp else "")
    return os.path.join(f"{os.path.splitext(os.path.abspath(path))[0]}.mission_plans", name)


def _plan_file(folder: str, t: float) -> str:
    return os.path.join(folder, f"t_{float(t):010.3f}.pkl")


def _summary_of(res: dict) -> dict:
    faces = res.get("faces_total") or {}
    return {"verdict": (res.get("verdict") or {}).get("state"),
            "energy_max": max((float(v.get("energy_fraction", 0.0)) for v in faces.values()), default=0.0),
            "time_max": max((float(v.get("time_fraction", 0.0)) for v in faces.values()), default=0.0),
            "volumes": {str(r.get("id")): r.get("status") for r in res.get("sectors", [])}}


def _scans_and_tables(plan: dict, mission: dict, f: str) -> None:
    """What the play would compute at the swap, computed with the plan (user, 11 December 2026: the Player stopped
    about 20 s at each change of plan): the scans of its volumes (plan["scans"]) and its look tables (next to its
    file, radar/loop/tables)."""
    from radar.plan import scheduler as sch
    from radar.loop import schedule as ls
    from radar.loop import tables as lt
    mm = sch.mission_for_replay(copy.deepcopy(mission), plan["result"])
    if plan.get("scans") is None:
        plan["scans"] = ls.scans_of(mm, plan["result"])
    lt.load_or_build({k: v for k, v in plan.items() if k != "mission"}, mm, lt.cache_path(f))


def _write(f: str, plan: dict) -> None:
    tmp = f"{f}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        pickle.dump(plan, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, f)


def _plan_one(mission: dict, kind: str, t: float) -> dict:
    from radar.estimate import rules
    from radar.plan import optimizer as mo
    if kind == "EXACT":
        m = copy.deepcopy(mission)
        m.setdefault("global", {})["planner"] = "EXACT"
        return mo.run(m, keep_plans=True, diagnostics=False)
    if kind == "LIGHT":                                    # (LIGHT lever a: the sky of the previous instant reused)
        with rules.replan_reuse(mission, float(t), caller="mission_plans"):
            return rules.plan(mission, kind="LIGHT", keep_plans=True, diagnostics=False)
    return rules.plan(mission, kind=kind, keep_plans=True, diagnostics=False)


def compute(path: str, kind: str, progress_cb: Optional[Callable[[int, int, str], None]] = None,
            stage_cb: Optional[Callable[[str], None]] = None, cancel_cb: Optional[Callable[[], bool]] = None,
            the_instants: Optional[List[Tuple[float, str]]] = None) -> dict:
    """The plans of the work file at every instant (MP-2), of type kind; returns the summary to keep in the mission
    (KEY section: {kind: summary}). An instant already computed for this mission (its file there) is taken again."""
    from radar.estimate import rules
    from infra import progress as pgr
    from radar.plan import optimizer as mo
    from radar.rf import radar_model as rm
    from radar.loop.plan import PLAN_VERSION
    kind = str(kind).upper()
    if kind not in KINDS:
        raise MissionPlansError(f"type of plan {kind}: one of {', '.join(KINDS)}")
    stage = stage_cb or (lambda _s: None)
    stage("the scenario's run and navigation")
    w = world(path)
    stage("the instants of a new plan")
    ins = the_instants if the_instants is not None else instants(w)
    stamp = params_stamp()
    folder = store_dir(path, kind, w.sig, stamp)
    os.makedirs(folder, exist_ok=True)
    out = []
    t_all = time.perf_counter()
    prev = pgr.get_cancel()
    if cancel_cb is not None:
        pgr.set_cancel(cancel_cb)
    try:
        for i, (t, why) in enumerate(ins):
            if cancel_cb is not None and cancel_cb():
                break
            f = _plan_file(folder, t)
            rec = None
            if os.path.exists(f):
                try:
                    with open(f, "rb") as fh:
                        plan = pickle.load(fh)
                    if plan.get("version") == PLAN_VERSION and plan.get("world_sig") == w.sig \
                            and plan.get("params_stamp") == stamp:
                        rec = dict(plan["summary"], t_s=float(t), why=why, wall_s=plan.get("wall_s", 0.0), reused=True)
                        if plan.get("scans") is None:              # (a plan of before the scans kept: added)
                            stage(f"scans of the plan {i + 1} / {len(ins)} at t = {t:g} s")
                            _scans_and_tables(plan, plan["mission"], f)
                            _write(f, plan)
                except Exception:  # noqa: BLE001 -- a file that does not read is computed again
                    rec = None
            if rec is None:
                stage(f"{rules.display_name(kind)} plan {i + 1} / {len(ins)} at t = {t:g} s ({why})")
                m = w.mission_at(t)
                t0 = time.perf_counter()
                res = _plan_one(m, kind, t)
                if res.get("cancelled"):
                    break
                wall = time.perf_counter() - t0
                summ = _summary_of(res)
                plan = {"version": PLAN_VERSION, "t_s": float(t), "mission_sig": f"{kind.lower()}@{float(t):.3f}",
                        "result": res, "mission": m, "world_sig": w.sig, "params_stamp": stamp, "summary": summ,
                        "wall_s": wall, "why": why}
                stage(f"scans and look tables of the plan {i + 1} / {len(ins)}")
                _scans_and_tables(plan, m, f)
                _write(f, plan)
                rec = dict(summ, t_s=float(t), why=why, wall_s=wall, reused=False)
            out.append(rec)
            if progress_cb is not None:
                progress_cb(i + 1, len(ins), f"t = {t:g} s")
    except pgr.Cancelled:
        pass
    finally:
        pgr.set_cancel(prev)
    complete = len(out) == len(ins)
    from datetime import datetime
    return {"version": VERSION, "kind": kind, "mission_sig": w.sig, "computed": datetime.now().strftime("%d %b %H:%M"),
            "model_version": rm.MODEL_VERSION, "params_stamp": stamp, "complete": complete, "n_instants": len(ins), "instants": out,
            "store": os.path.relpath(folder, os.path.dirname(os.path.abspath(path))),
            "wall_s": time.perf_counter() - t_all}


def save_summary(path: str, summary: dict) -> None:
    """The summary written into the work file on disk (its other sections kept)."""
    sec = document.read_section(path, KEY) or {}
    document.save_sections(path, {KEY: with_summary({KEY: sec}, summary)}, check=False)


def with_summary(mission: dict, summary: dict) -> dict:
    """The mission's KEY section with this summary (one set per type of plan, the newest last)."""
    sec = dict(mission.get(KEY) or {})
    sets = [s for s in sec.get("sets", []) if s.get("kind") != summary.get("kind")]
    sets.append(summary)
    out = {"sets": sets}
    if sec.get("played"):
        out["played"] = sec["played"]
    return out


def set_played(path: str, kind: Optional[str]) -> dict:
    """The set the user defines as played (user, 13 December 2026), written into the work file on disk (its other
    sections kept); None: automatic (the newest valid set). -> the mission's KEY section."""
    sec = dict(document.read_section(path, KEY) or {})
    sec.pop("played", None)
    if kind:
        sec["played"] = kind
    document.save_sections(path, {KEY: sec}, check=False)
    return sec


def delete_set(path: str, kind: str) -> dict:
    """Delete the set of mission plans of this type (user, 12 December 2026): its folder of plan files and its
    summary in the work file on disk (its other sections kept). -> the mission's KEY section left."""
    import shutil
    sec = document.read_section(path, KEY) or {}
    root = os.path.abspath(f"{os.path.splitext(os.path.abspath(path))[0]}.mission_plans")
    keep = []
    for s in sec.get("sets", []):
        if s.get("kind") != kind:
            keep.append(s)
            continue
        folder = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(path)), s.get("store", "")))
        if s.get("store") and os.path.dirname(folder) == root and os.path.isdir(folder):   # (only a set's own folder)
            shutil.rmtree(folder)
    new = {"sets": keep}
    if sec.get("played") and sec["played"] != kind:
        new["played"] = sec["played"]
    document.save_sections(path, {KEY: new}, check=False)
    return new


# ----------------------------------------------------------------------------- MP-3 the play's set
STATE_CURRENT = "current"
STATE_PARAMS = "parameters changed"


def state(mission: dict, path: str, s: dict) -> str:
    """The state of a set: incomplete, stale (the mission or its scenario changed), parameters changed (the parameter
    file changed since, or a set of before the stamp: user, 13 December 2026), files missing, or current."""
    if not s.get("complete") or not s.get("instants"):
        return "incomplete"
    if s.get("mission_sig") != document.mission_signature(mission):
        return "stale"
    if s.get("params_stamp") != params_stamp():
        return STATE_PARAMS
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), s.get("store", ""))
    if not os.path.isdir(folder) or not all(os.path.exists(_plan_file(folder, r["t_s"])) for r in s["instants"]):
        return "files missing"
    return STATE_CURRENT


def valid(mission: dict, path: str, s: dict) -> bool:
    """A set can be played: complete, computed for this very mission (its signature) with the parameter values of now
    (its stamp), its files there."""
    return state(mission, path, s) == STATE_CURRENT


def current(mission: dict, path: str) -> Optional[dict]:
    """The set of mission plans the play uses: the one the user defined as played (set_played) when it is valid, else
    the newest valid set; None when there is none."""
    sec = mission.get(KEY) or {}
    sets = sec.get("sets", [])
    chosen = sec.get("played")
    if chosen:
        for s in sets:
            if s.get("kind") == chosen and valid(mission, path, s):
                return s
    for s in reversed(sets):
        if valid(mission, path, s):
            return s
    return None


def worst_verdict(entry: dict) -> Optional[str]:
    """The set's verdict: OK when every instant is OK, else the first other verdict met."""
    for r in entry.get("instants", []):
        if r.get("verdict") != "OK":
            return r.get("verdict") or "unknown"
    return "OK"


def plan_file(path: str, entry: dict, t: float) -> str:
    """The file of the plan of the instant t of a set."""
    return _plan_file(os.path.join(os.path.dirname(os.path.abspath(path)), entry["store"]), t)


def load_plan(path: str, entry: dict, t: float) -> dict:
    """The detailed plan of the instant t of a set (current())."""
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), entry["store"])
    f = _plan_file(folder, t)
    with open(f, "rb") as fh:
        plan = pickle.load(fh)
    from radar.loop import tables as lt
    out = {k: v for k, v in plan.items() if k not in ("world_sig", "summary", "wall_s", "why")}
    out["tables_path"] = lt.cache_path(f)
    return out


def instant_at(entry: dict, t: float) -> float:
    """The instant of the set whose plan holds at t (the last one at or before t; the first one before it)."""
    ts = [float(r["t_s"]) for r in entry["instants"]]
    before = [x for x in ts if x <= float(t) + 1e-9]
    return before[-1] if before else ts[0]


def next_after(entry: dict, t: float) -> Optional[float]:
    ts = [float(r["t_s"]) for r in entry["instants"]]
    after = [x for x in ts if x > float(t) + 1e-9]
    return after[0] if after else None


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Every plan of a mission computed beforehand (mission plans)")
    ap.add_argument("path")
    ap.add_argument("--kind", default="LIGHT", choices=KINDS)
    ap.add_argument("--instants", action="store_true", help="list the instants only")
    a = ap.parse_args(argv)
    if a.instants:
        w = world(a.path)
        t0 = time.perf_counter()
        ins = instants(w)
        print(f"{len(ins)} instants in {time.perf_counter() - t0:.1f} s:")
        for t, why in ins:
            print(f"  t = {t:7.1f} s  {why}")
        return 0
    summ = compute(a.path, a.kind, progress_cb=lambda d, n, s: print(f"  plan {d}/{n} ({s})", flush=True),
                   stage_cb=lambda s: print(s, flush=True))
    print(json.dumps({k: v for k, v in summ.items() if k != "instants"}, indent=1))
    if summ["complete"]:
        save_summary(a.path, summ)
        print(f"summary kept in {os.path.basename(a.path)} (section {KEY})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
