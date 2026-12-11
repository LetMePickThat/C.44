#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_RUN -- the driver of a run of the radar in the loop (step 6.4-1 e, Documentation/Radar_in_the_loop_specification.md).
World side: it reads the work file as the mission preparation does (sim/document.working_mission), selects the exact
calculation kept at the mission's instant t_nav_s and rebuilds its detailed plan (loop/plan.py: refused when there is
none or when the mission changed; a rebuilt plan that differs is played, the differences said), loads the run of the flight plan (computed when
missing, as the preparation does), then hands the radar its inputs as plain functions (loop.interface.RadarInputs:
the navigation stream and the oracle's answer to a look): the radar never sees the world.

Outputs next to the mission file (I7): the radar journal <mission>.radar.npz (loop/journal.py) and the scoring file
<mission>.scoring.npz (the association echo -> body, Truth side, for 6.6). Step 6.4-1: no look executed yet (6.4-2).

Command line: python -m sim.radar_run <work file> [--seed N] [--t-end s]
"""
from __future__ import annotations

import json
import time
import os
import sys
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np

from loop import journal as lj
from loop import plan as lp
from loop.interface import INTERFACE_VERSION, RadarInputs

from . import document, engine
from . import run as srun
from .oracle import Oracle

SCORING_VERSION = 1


class RadarRunError(Exception):
    pass


@dataclass
class Setup:
    path: str                                  # the work file
    inputs: RadarInputs                        # what the radar gets
    oracle: Oracle                             # the world's side (scoring rows)
    duration_s: float
    mission: Optional[dict] = None             # the kept calculation's mission (RMPv2 R1 f: the engine's plan)
    plan_cache: Optional[str] = None           # the plan's cache file (the look tables are cached next to it)
    seed: int = 1


def scoring_path(mission_path: str) -> str:
    """<mission>.scoring.npz next to the mission file (I7)."""
    return f"{os.path.splitext(mission_path)[0]}.scoring.npz"


def prepare(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
            stage_cb: Optional[Callable[[str], None]] = None, seed: Optional[int] = None) -> Setup:
    """The run's setup from the work file at path (RadarRunError / loop.plan.PlanError with the reason). The rebuild
    of the plan writes the progress of the exact calculation next to the work file (<work file>.progress.txt, as the
    mission preparation: core/infra/progress.py) and its checkpoints (<work file>.rebuild.checkpoints/: a rebuild
    interrupted resumes after its last part done, core/infra/checkpoint.py); stage_cb(text): each mission-level pass."""
    say = progress_cb or (lambda _s, _f: None)
    path = os.path.abspath(path)
    try:
        doc = document.load(path)
    except document.DocumentError as exc:
        raise RadarRunError(str(exc)) from None
    if doc.scenario is None:
        raise RadarRunError(f"{os.path.basename(path)}: no scenario, the radar in the loop needs one")
    mission = document.working_mission(doc, path)
    sig = document.mission_signature(mission)
    t_nav = float(mission[document.LINK_KEY]["t_s"])
    entry = lp.select(document.kept_entries(mission.get(document.RESULTS_KEY)), t_nav, sig)
    say("rebuilding the plan of the kept calculation", 0.0)
    stem = os.path.splitext(path)[0]
    from core.estimate import rules as _rules_k
    plan_cache = lp.cache_path(path, sig, t_nav, _rules_k.planner_of(entry.get("exact")))
    plan = lp.rebuild(entry, plan_cache,
                      progress_cb=lambda done, total, _sid: say("rebuilding the plan: sectors", done / max(total, 1)),
                      progress_file=stem + ".progress.txt", checkpoint_dir=stem + ".rebuild.checkpoints",
                      stage_cb=stage_cb)
    if plan.get("differs"):
        n = len(plan["differs"])
        say(f"the rebuilt plan differs from the kept calculation ({n}{'+' if n >= lp.MAX_DIFFS else ''} values: model or "
            f"parameters changed since); the current model's plan is played", 1.0)
    fp = document.flight_plan_path(doc.scenario)
    npz = engine.journal_paths(fp)[0]
    if not os.path.exists(npz):
        say("computing the run of the flight plan", 0.0)
        srun.run(fp, progress_cb)
    sc, truth, g, _nav, meta = engine.load_journal(npz)
    from loop.engine import DEFAULT_SEED
    seed = DEFAULT_SEED if seed is None else int(seed)
    oracle = Oracle(sc, truth, g, seed=seed)                   # RMPv2 R1 d: the Truth RCS drawn per look
    navigation = engine.Navigation(sc, truth)
    duration = float(truth.t_s[-1]) if len(truth.t_s) else 0.0
    run_meta = {"mission": os.path.basename(path), "mission_sig": sig, "t_nav_s": t_nav,
                "scenario": sc["meta"].get("name"), "duration_s": duration, "interface_version": INTERFACE_VERSION,
                "plan_version": lp.PLAN_VERSION, "model_version": meta.get("model_version"), "seed": seed,
                "params_hash": meta.get("params_hash"), "plan_differs": len(plan.get("differs") or [])}
    inputs = RadarInputs(plan=plan, nav=lambda t: navigation.message(float(t)), oracle=lambda lk: oracle.look(lk),
                         meta=run_meta, oracle_many=lambda lks: oracle.look_many(lks),
                         oracle_candidates=oracle.candidates, nav_many=navigation.many)
    return Setup(path, inputs, oracle, duration, mission, plan_cache, seed)


def write_scoring(path: str, meta: dict, rows: Sequence[Tuple[int, int, str]]) -> None:
    """The scoring file: per echo given, (look_id, echo index within the look, body id)."""
    z = {"scoring_version": np.array(SCORING_VERSION), "interface_version": np.array(INTERFACE_VERSION),
         "meta": np.array(json.dumps(meta, default=str, ensure_ascii=False)),
         "look_id": np.array([r[0] for r in rows], np.int64), "echo_index": np.array([r[1] for r in rows], np.int64),
         "body_id": np.array([r[2] for r in rows], "U64")}
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        np.savez(fh, **z)
    os.replace(tmp, path)


def read_scoring(path: str) -> List[Tuple[int, int, str]]:
    with np.load(path, allow_pickle=False) as z:
        if int(z["scoring_version"]) != SCORING_VERSION:
            raise ValueError(f"{path}: scoring_version {int(z['scoring_version'])}, this tool reads {SCORING_VERSION}")
        return [(int(a), int(b), str(c)) for a, b, c in zip(z["look_id"], z["echo_index"], z["body_id"])]


def mission_at_fn(setup: Setup) -> Callable[[float], dict]:
    """The world's answer to the radar's re-planning (rule-based planner P6): the kept mission with the navigation
    and the sky of the scenario at t (sim/engine.mission_at; the radar never computes where a body is)."""
    sc, truth = setup.oracle.sc, setup.oracle.truth
    base = setup.mission or {"global": {}, "sectors": []}
    return lambda t: engine.mission_at(sc, truth, float(t), mission=base)[0]


def run(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
        stage_cb: Optional[Callable[[str], None]] = None, seed: Optional[int] = None,
        t_end_s: Optional[float] = None, python: bool = False,
        replan_period_s: Optional[float] = None) -> Tuple[str, str]:
    """A run of the radar in the loop on the work file at path, headless at full speed (RMPv2 R1 f, mode A1): the
    engine (loop/engine.py) advanced to the end of the scenario (or t_end_s), (radar journal, scoring file) written
    next to it. The progress (step n, elapsed, scenario time, looks, detections) goes to stage_cb and to
    <work file>.radar_progress.txt. The fast engine (loop/fastengine.py, RMPv2 R1 g); python: the Python engine
    (loop/engine.py, the reference: its false alarms drawn otherwise, the same laws). replan_period_s (rule-based
    planner P6): the plan computed again by the rules every this much scenario time (loop/replan.py; None: the
    parameter tool.loop.replan_period_s; 0: the plan of t_nav throughout); the re-plannings logged in the meta."""
    from loop.engine import Engine, tables_cache_path
    from loop.fastengine import FastEngine
    setup = prepare(path, progress_cb, stage_cb, seed)
    if stage_cb:
        stage_cb("look tables and online scheduler")
    eng = (Engine if python else FastEngine)(setup.inputs, setup.mission or {"global": {}, "sectors": []}, seed=setup.seed,
                 tables_path=tables_cache_path(setup.plan_cache))
    t_end = setup.duration_s if t_end_s is None else min(float(t_end_s), setup.duration_s)
    prog = f"{os.path.splitext(setup.path)[0]}.radar_progress.txt"
    t0 = time.time()
    counts = {"n": 0, "looks": 0, "det": 0}

    def tick(t: float, st) -> None:
        counts["n"] += 1
        counts["looks"] += st.n_looks if hasattr(st, "n_looks") else len(st.looks)
        counts["det"] += len(st.detections)
        line = (f"step {counts['n']} | elapsed {time.time() - t0:.1f} s | scenario {t:.1f} / {t_end:.1f} s | "
                f"looks {counts['looks']} | detections {counts['det']}")
        with open(prog, "w", encoding="utf-8") as fh:
            fh.write(line + "\n")
        if stage_cb and (counts["n"] % 10 == 0 or t >= t_end - 1e-9):
            stage_cb(line)
    from loop import replan as lr
    from core.estimate import rules as _rules
    period = lr.REPLAN_PERIOD_S if replan_period_s is None else float(replan_period_s)
    rpl = lr.Replanner(mission_at_fn(setup), float(setup.inputs.meta["t_nav_s"]), period,
                       nav=setup.inputs.nav) if not python else None
    looks, echoes, dets, conf = [], [], [], []
    t_ref = float(setup.inputs.meta["t_nav_s"])          # the instant of the plan played (gap A4)
    lost = np.zeros(4, np.int64)
    conf_ecl = np.zeros(4, np.int64)
    while eng.t < t_end - 1e-9:
        t_k = rpl.next_after(eng.t) if rpl is not None else None
        t_stop = t_end if t_k is None else min(t_end, t_k)
        if rpl is not None and rpl.attitude_deg > 0.0:
            t_stop = min(t_stop, eng.t + 1.0)              # (gap A4: the attitude checked every second)
        seg = eng.run_to(t_stop, 1.0, tick)
        looks.extend(seg.looks)
        echoes.extend(seg.echoes)
        dets.extend(seg.detections)
        looks.extend(getattr(seg, "conf_looks", ()))            # gap E: the confirmations
        echoes.extend(getattr(seg, "conf_echoes", ()))
        conf.extend(getattr(seg, "confirm", ()))
        conf_ecl += np.asarray(getattr(seg, "conf_eclipsed", np.zeros(4)), np.int64)[:4]
        lost += np.asarray(getattr(seg, "lost", np.zeros(4)), np.int64)[:4]
        why = None
        if rpl is not None and t_stop < t_end - 1e-9:
            if t_k is not None and abs(t_stop - t_k) <= 1e-9:
                why = "period"
            elif rpl.attitude_due(t_ref, t_stop):
                why = "attitude"
        if why is not None:
            if stage_cb:
                stage_cb(f"re-planning ({_rules.display_name(lr.REPLAN_PLANNER)}) at t = {t_stop:g} s ({why})")
            plan = rpl.plan_at(t_stop)
            rpl.log[-1]["why"] = why
            t_ref = t_stop
            eng = lr.swap_engine(eng, plan, t_stop, setup.seed)
            if stage_cb:
                stage_cb(f"re-planned at t = {t_stop:g} s in {rpl.log[-1]['wall_s']:.1f} s "
                         f"({rpl.log[-1]['volumes_ok']}/{rpl.log[-1]['volumes']} volumes planned"
                         f"{', sky of the previous plan' if rpl.log[-1].get('sky_reused') else ''})")
    meta = dict(setup.inputs.meta, t_end_s=t_end, run_s=time.time() - t0, engine="python" if python else "fast",
                lost_by_rotation=[int(x) for x in lost],
                confirmations={s: sum(1 for c in conf if c["status"] == s) for s in ("confirmed", "rejected")},
                confirmation_echoes_eclipsed=[int(x) for x in conf_ecl],
                replan_period_s=period if rpl is not None else 0.0, replans=rpl.log if rpl is not None else [])
    rp, sp = lj.radar_path(setup.path), scoring_path(setup.path)
    lj.write(rp, meta, looks, echoes, dets, conf)
    write_scoring(sp, meta, setup.oracle.scoring)
    return rp, sp


def main(argv: List[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m sim.radar_run", description="radar in the loop, headless run")
    ap.add_argument("work_file")
    ap.add_argument("--seed", type=int, default=None, help="session seed (default [tool.loop] seed)")
    ap.add_argument("--t-end", type=float, default=None, help="stop at this scenario time (s)")
    ap.add_argument("--python", action="store_true", help="the Python engine (the reference) instead of the fast one")
    ap.add_argument("--replan", type=float, default=None,
                    help="re-plan by the rules every this many seconds of scenario time (0: never; default "
                         "[tool.loop] replan_period_s)")
    a = ap.parse_args(argv)
    try:
        t0 = time.time()
        rp, sp = run(a.work_file, lambda s, f: print(f"[radar run] {s} {100 * f:.0f} %", flush=True),
                     lambda text: print(f"[radar run] {time.time() - t0:7.0f} s  {text}", flush=True),
                     seed=a.seed, t_end_s=a.t_end, python=a.python, replan_period_s=a.replan)
    except (RadarRunError, lp.PlanError) as exc:
        print(f"[radar run] refused: {exc}")
        return 1
    print(f"[radar run] written: {rp}, {sp}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
