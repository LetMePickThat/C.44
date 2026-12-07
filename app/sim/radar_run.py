#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_RUN -- the driver of a run of the radar in the loop (step 6.4-1 e, Documentation/Radar_in_the_loop_specification.md).
World side: it reads the work file as the mission preparation does (sim/document.working_mission), selects the exact
calculation kept at the mission's instant t_nav_s and rebuilds its detailed plan (loop/plan.py: refused when there is
none, when the mission changed, when the rebuilt plan differs), loads the run of the flight plan (computed when
missing, as the preparation does), then hands the radar its inputs as plain functions (loop.interface.RadarInputs:
the navigation stream and the oracle's answer to a look): the radar never sees the world.

Outputs next to the mission file (I7): the radar journal <mission>.radar.npz (loop/journal.py) and the scoring file
<mission>.scoring.npz (the association echo -> body, Truth side, for 6.6). Step 6.4-1: no look executed yet (6.4-2).

Command line: python -m sim.radar_run <work file>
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


def scoring_path(mission_path: str) -> str:
    """<mission>.scoring.npz next to the mission file (I7)."""
    return f"{os.path.splitext(mission_path)[0]}.scoring.npz"


def prepare(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
            stage_cb: Optional[Callable[[str], None]] = None) -> Setup:
    """The run's setup from the work file at path (RadarRunError / loop.plan.PlanError with the reason). The rebuild
    of the plan writes the progress of the exact calculation next to the work file (<work file>.progress.txt, as the
    mission preparation: core/progress.py) and its checkpoints (<work file>.rebuild.checkpoints/: a rebuild
    interrupted resumes after its last part done, core/checkpoint.py); stage_cb(text): each mission-level pass."""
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
    say("rebuilding the plan of the kept exact calculation", 0.0)
    stem = os.path.splitext(path)[0]
    plan = lp.rebuild(entry, lp.cache_path(path, sig, t_nav),
                      progress_cb=lambda done, total, _sid: say("rebuilding the plan: sectors", done / max(total, 1)),
                      progress_file=stem + ".progress.txt", checkpoint_dir=stem + ".rebuild.checkpoints",
                      stage_cb=stage_cb)
    fp = document.flight_plan_path(doc.scenario)
    npz = engine.journal_paths(fp)[0]
    if not os.path.exists(npz):
        say("computing the run of the flight plan", 0.0)
        srun.run(fp, progress_cb)
    sc, truth, g, _nav, meta = engine.load_journal(npz)
    oracle = Oracle(sc, truth, g)
    navigation = engine.Navigation(sc, truth)
    duration = float(truth.t_s[-1]) if len(truth.t_s) else 0.0
    run_meta = {"mission": os.path.basename(path), "mission_sig": sig, "t_nav_s": t_nav,
                "scenario": sc["meta"].get("name"), "duration_s": duration, "interface_version": INTERFACE_VERSION,
                "plan_version": lp.PLAN_VERSION, "model_version": meta.get("model_version"),
                "params_hash": meta.get("params_hash")}
    inputs = RadarInputs(plan=plan, nav=lambda t: navigation.message(float(t)), oracle=lambda lk: oracle.look(lk),
                         meta=run_meta)
    return Setup(path, inputs, oracle, duration)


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


def run(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
        stage_cb: Optional[Callable[[str], None]] = None) -> Tuple[str, str]:
    """A run of the radar in the loop on the work file at path: (radar journal, scoring file) written next to it.
    Step 6.4-1: the inputs are prepared and the journals written, no look executed yet (6.4-2)."""
    setup = prepare(path, progress_cb, stage_cb)
    looks, echoes = [], []                     # 6.4-2: the radar executes its plan here
    rp, sp = lj.radar_path(setup.path), scoring_path(setup.path)
    lj.write(rp, setup.inputs.meta, looks, echoes)
    write_scoring(sp, setup.inputs.meta, setup.oracle.scoring)
    return rp, sp


def main(argv: List[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m sim.radar_run <work file>")
        return 2
    try:
        t0 = time.time()
        rp, sp = run(argv[0], lambda s, f: print(f"[radar run] {s} {100 * f:.0f} %", flush=True),
                     lambda text: print(f"[radar run] {time.time() - t0:7.0f} s  {text}", flush=True))
    except (RadarRunError, lp.PlanError) as exc:
        print(f"[radar run] refused: {exc}")
        return 1
    print(f"[radar run] written: {rp}, {sp}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
