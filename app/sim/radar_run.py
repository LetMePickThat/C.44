#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_RUN -- the driver of a run of the radar in the loop (step 6.4-1 e, Documentation/radar/Radar_in_the_loop_specification.md).
World side: it reads the work file as the mission preparation does (sim/document.working_mission), takes its current
mission plans (sim/mission_plans.py: every plan computed beforehand, played at their instants; user, 11 December 2026,
Documentation/radar/Mission_plans_specification.md) or, without them, a RULES LIGHT plan of t = 0 re-planned online
(decision 6), loads the run of the flight plan (computed when missing, as the preparation does), then hands the radar its inputs as plain functions (radar.loop.interface.RadarInputs:
the navigation stream and the oracle's answer to a look): the radar never sees the world.

Outputs next to the mission file (I7): the radar journal <mission>.radar.npz (radar/loop/journal.py) and the scoring file
<mission>.scoring.npz (the association echo -> body, Truth side, for 6.6). Step 6.4-1: no look executed yet (6.4-2).

Real-time model (RT-6 and RT-6b, Documentation/radar/Realtime_pointing_model.md section 12, 13 December 2026): prepare(model=) chooses
the model played: "realtime" (the live plan computed again on triggers and adopted in place by the running engine,
radar/loop/replan.RealTimePlans, computed off the play's path and adopted a lag later; the Player's default,
tool.display.rt.player_model), "mission_plans" (the current set;
none: RULES LIGHT online, said), "light_online"; None: the former automatic rule (the mission plans when current, else
RULES LIGHT online, said). Headless, the same RealTimePlans at the same check instants (played = headless).

MANUAL-ID (user, 14 December 2026): run(operator=) replays the operator's actions recorded by the Player
(radar/loop/operator.py, <work file>.operator.json) at their instants; the radar journal keeps those applied.
MANUAL-CHAR (user, 14 December 2026): the operator's characterisations (class) replayed the same way.

Real-time truth (RTT-3, user 15 December 2026, Documentation/truth/Realtime_truth_specification.md): prepare(stream=True)
needs no journal: the scenario's truth is propagated while the radar plays (truth.stream.TruthStream, its geometry and
surfaces table block by block), the oracle, the navigation and the mission at t read it through a StreamWorld, which
keeps their views of the record as it grows; run(stream=True) advances the stream before each stretch of the engine
(the same truth to the bit, so the same radar result as on the journal); the Player's engine process plays with it.

Command line: python -m sim.radar_run <work file> [--seed N] [--t-end s] [--model realtime|plans|light] [--speed x]
              [--operator [file]] [--stream]
"""
from __future__ import annotations

import json
import math
import time
import os
import sys
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np

from radar.loop import journal as lj
from radar.loop import plan as lp
from radar.loop.interface import INTERFACE_VERSION, RadarInputs

from truth import engine
from . import document
from . import run as srun
from truth.oracle import Oracle

SCORING_VERSION = 1


class RadarRunError(Exception):
    pass


@dataclass
class Setup:
    path: str                                  # the work file
    inputs: RadarInputs                        # what the radar gets
    oracle: Oracle                             # the world's side (scoring rows)
    duration_s: float
    mission: Optional[dict] = None             # the mission of the first plan (RMPv2 R1 f: the engine's plan)
    plan_cache: Optional[str] = None           # the plan's cache file (the look tables are cached next to it)
    seed: int = 1
    plan_set: Optional[dict] = None            # the mission plans played (sim/mission_plans.current); None: online
    notice: str = ""                           # what the Player says once loaded (decision 6: no mission plans)
    model: str = "light_online"                # RT-6: the model played: realtime, mission_plans, light_online
    world: Optional["StreamWorld"] = None      # RTT-3: the truth propagated during the play (None: the journal's)

    def replanner(self, background: bool = True):
        """The plans of the play: the real-time model (RT-6: RealTimePlans, the same in the Player and headless); the
        mission plans at their instants (Mission_plans_specification.md); without a current set, the rule-based
        re-planning online (RULES LIGHT, decision 6): BackgroundReplanner in the Player, Replanner headless; None when
        the re-planning is off."""
        from radar.loop import replan as lr
        if self.model == "realtime":
            return lr.RealTimePlans(mission_at_fn(self, deep=False), self.inputs.nav, self.inputs.surfaces_at,
                                    (self.mission or {}).get("sectors", []),
                                    lr.ship_change_instants(self.oracle.sc))
        if self.plan_set is not None:
            from . import mission_plans as mps
            path, entry = self.path, self.plan_set
            return lr.PrecomputedPlans([r["t_s"] for r in entry["instants"]],
                                       lambda t: mps.load_plan(path, entry, t), entry.get("kind", ""),
                                       [r.get("why", "") for r in entry["instants"]])
        if lr.REPLAN_PERIOD_S <= 0:
            return None
        t_nav = float(self.inputs.meta["t_nav_s"])
        if background:
            return lr.BackgroundReplanner(mission_at_fn(self), t_nav, self.duration_s, nav=self.inputs.nav)
        return lr.Replanner(mission_at_fn(self), t_nav, lr.REPLAN_PERIOD_S, nav=self.inputs.nav)


def own_launches(sc: dict, t: float) -> List[dict]:
    """(ORT, user 16 December 2026) The ownship's launches made up to t ({t_s, n, block}; the cancelled ones left
    out): its fire control's log, what the CMS correlates its RVs' tracks with (never which body a track is)."""
    from truth import cells
    return [{"t_s": float(la["t_s"]), "n": int(la.get("n", 1)), "block": str(la.get("block", "auto"))}
            for la in cells.launches_of(sc) if not la.get("cancelled") and float(la["t_s"]) <= float(t) + 1e-9]


def scoring_path(mission_path: str) -> str:
    """<mission>.scoring.npz next to the mission file (I7)."""
    return f"{os.path.splitext(mission_path)[0]}.scoring.npz"


MODELS = ("realtime", "mission_plans", "light_online")      # RT-6, [D] #48: the models the play can play


def prepare(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
            stage_cb: Optional[Callable[[str], None]] = None, seed: Optional[int] = None,
            model: Optional[str] = None, stream: bool = False) -> Setup:
    """The run's setup from the work file at path (RadarRunError with the reason). No plan of base (user, 11 December
    2026, Mission_plans_specification.md): the play starts at t = 0 on the first of the mission plans when the mission
    has a current set (sim/mission_plans.current), else on a RULES LIGHT plan of t = 0 computed here (kept in a cache
    next to the work file), re-planned online during the play, and setup.notice says so (decision 6). model (RT-6,
    MODELS; None: that automatic rule): "realtime" starts on the same RULES LIGHT plan of t = 0, whose search plan
    the live plan of the start replaces at once (its tracking / scheduler / compute sections carried, [D] #44);
    "light_online" ignores the mission plans; "mission_plans" is the automatic rule. stream (RTT-3): the truth
    propagated as the play goes (StreamWorld, setup.world), no journal read or computed."""
    if model is not None and model not in MODELS:
        raise RadarRunError(f"model {model!r}: one of {', '.join(MODELS)}")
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
    from . import mission_plans as mps
    plan_set = mps.current(mission, path) if model in (None, "mission_plans") else None
    fp = document.flight_plan_path(doc.scenario)
    world = None
    from truth import scenario as _scn
    if _scn.endless(doc.scenario) and not stream:    # (DW-5b: no journal of a whole run without an end date)
        raise RadarRunError(f"{os.path.basename(path)}: the scenario has no end date: the truth must be propagated "
                            f"as the play goes (stream)")
    if stream:                                       # RTT-3: no journal, the truth propagated during the play
        say("real-time truth: kernels and the first seconds", 0.0)
        sc = json.loads(json.dumps(srun.load_scenario(fp), ensure_ascii=False))   # (as the journal keeps it)
        world = StreamWorld(sc)
        truth, g = world.truth, world.g
        meta = {"model_version": engine.rm.MODEL_VERSION, "params_hash": engine.params_hash()}
    else:
        npz = engine.journal_paths(fp)[0]
        if not os.path.exists(npz):
            say("computing the run of the flight plan", 0.0)
            srun.run(fp, progress_cb)
        sc, truth, g, _nav, meta = engine.load_journal(npz)
    from radar.loop.engine import DEFAULT_SEED
    seed = DEFAULT_SEED if seed is None else int(seed)
    oracle = Oracle(sc, truth, g, seed=seed)                   # RMPv2 R1 d: the Truth RCS drawn per look
    navigation = engine.Navigation(sc, truth)
    if world is not None:
        world.readers += [oracle, navigation]
        duration = world.duration
    else:
        duration = float(truth.t_s[-1]) if len(truth.t_s) else 0.0
    from radar.estimate import rules as _rules_k
    if plan_set is not None:
        t_nav = float(plan_set["instants"][0]["t_s"])
        say(f"{_rules_k.display_name(plan_set['kind'])} mission plans: {len(plan_set['instants'])} instants", 0.0)
        plan_cache = mps.plan_file(path, plan_set, t_nav)
        plan = mps.load_plan(path, plan_set, t_nav)
        notice = ""
    else:
        t_nav = 0.0
        plan_cache = lp.cache_path(path, sig, t_nav, "LIGHT")
        plan = _online_start_plan(mission, sc, truth, t_nav, plan_cache, say, stage_cb)
        notice = ("No current mission plans: the mission is played with RULES LIGHT re-planning online "
                  "(Calculate > Mission plans computes them)") if model in (None, "mission_plans") else ""
    mission_t = plan.pop("mission")
    run_meta = {"mission": os.path.basename(path), "mission_sig": sig, "t_nav_s": t_nav,
                "scenario": sc["meta"].get("name"), "interface_version": INTERFACE_VERSION,
                "duration_s": duration if math.isfinite(duration) else None,   # (DW-5b: None, no end date)
                "plan_version": lp.PLAN_VERSION, "model_version": meta.get("model_version"), "seed": seed,
                "params_hash": meta.get("params_hash"), "plan_differs": 0,
                "plans": (f"mission plans {plan_set['kind']}" if plan_set is not None else
                          "real-time" if model == "realtime" else "online LIGHT")}
    inputs = RadarInputs(plan=plan, nav=lambda t: navigation.message(float(t)), oracle=lambda lk: oracle.look(lk),
                         meta=run_meta, oracle_many=lambda lks: oracle.look_many(lks),
                         oracle_candidates=oracle.candidates, oracle_prepare=oracle.prepare_many,
                         nav_many=navigation.many, nav_matrix_many=navigation.matrices,
                         nav_states_many=navigation.states,
                         surfaces_at=world.surfaces_at if world is not None else _surfaces_at_fn(sc, truth),
                         own_launches=lambda t: own_launches(oracle.sc, t))   # (ORT: the scenario run, live ones in)
    played = "realtime" if model == "realtime" else ("mission_plans" if plan_set is not None else "light_online")
    return Setup(path, inputs, oracle, duration, mission_t, plan_cache, seed, plan_set, notice, played, world)


class StreamWorld:
    """The radar's world on a truth stream (RTT-3, user 15 December 2026): truth.stream.TruthStream with its geometry
    and surfaces table; the readers (the Oracle: truth and g; the Navigation, the DriftMeter: truth) are given views
    of the record so far, renewed when the record has grown past what they need. The engine is let advance up to
    readable_to: the last instant both the record and its geometry cover, less sim.stream.lead_min_s (the engine
    judges looks up to lookahead_s past its instant, the interpolation reads the next record, the oracle the nearest
    geometry sample). Headless: ensure(t) advances the stream in the caller's thread; played: a StreamWorker keeps
    the record sim.stream.lead_s ahead (start_worker) and allow(target) never waits (TRUTH LAG when it holds the
    play back). A seek back restores the stream's checkpoint before it (seek)."""

    def __init__(self, sc: dict):
        import contextlib
        from infra.params import P
        from truth.stream import TruthStream, warm_up
        warm_up()
        self.sc = sc
        self.stream = TruthStream(sc, with_geometry=True)
        self.worker = None
        self.margin = float(P.get("sim.stream.lead_min_s"))
        self.lead = float(P.get("sim.stream.lead_s"))
        self.step = float(P.get("sim.log_step_s"))
        self.surfaces = StreamSurfaces(self.stream)
        self.surfaces.auto = False                       # (updated with the views, under the stream's lock)
        self.readers: list = []
        self.lag = False
        self.rv_feed = None                              # (audit 5 C1) the RV feed source (sim.rv_link.RvSource):
                                                         #  its feed_horizon() caps what the record may cover
                                                         #  while a track-sourced RV is in flight (run() sets it)
        self._nolock = contextlib.nullcontext()
        self.truth = self.g = None
        self.stream.advance_to(min(self.lead, self.stream.duration))
        self._view()

    # ------------------------------------------------------------------ state
    @property
    def duration(self) -> float:
        """The play's end: the scenario's duration (math.inf without an end date, DW-5), or the end of the record once
        the run is over (ship lost)."""
        st = self.stream
        return st.t_avail if st.done else float(st.duration)

    @property
    def done(self) -> bool:
        return self.stream.done

    @property
    def readable_to(self) -> float:
        """The engine may advance up to here on the current views."""
        if self.truth.complete:
            return float("inf")
        return min(float(self.truth.t_s[-1]), float(self.g.t_s[-1])) - self.margin

    def _lock(self):
        return self.worker.lock if self.worker is not None else self._nolock

    def rv_over(self, kid: str) -> Optional[float]:
        """The current truth instant at which a RV's guidance is over, or None while it is unknown.
        Read only the current LiveSim state under the stream lock: never a future truth read. PN done needs
        no further target states; impact and self-destruction keep their recorded instants."""
        with self._lock():
            sim = self.stream.sim
            i = sim.idx.get(kid)
            if i is None:
                return None
            # (the arrays directly: rv_record() builds the record of every RV, and this is asked once per RV)
            ends = []
            if math.isfinite(float(sim.t_impact[i])):
                ends.append(float(sim.t_impact[i]))
            sd = float(sim.rv_t_sd[i])
            if math.isfinite(sd) and sd <= float(sim.t) + 1e-9:     # (as rv_record: only an end already reached)
                ends.append(sd)
            if ends:
                return min(ends)
            if bool(sim.pn_done[i]):
                return float(sim.t)                # PN done: no further target states are consumed
            return None

    def _view(self) -> None:
        """New views of the record for the readers."""
        with self._lock():
            st = self.stream
            if st.geo.n == 0:                            # (the first block of the geometry)
                st.geo.update()
            self.truth, self.g = st.truth(), st.geometry()
            self.surfaces.update()
        for r in self.readers:
            if hasattr(r, "set_world"):                  # (DW-3: the oracle takes added rows in, on the scenario
                r.set_world(self.stream.sc, self.truth, self.g)   #  run, live events included)
                continue
            r.truth = self.truth
            if hasattr(r, "g"):
                r.g = self.g

    def surfaces_at(self, t: float) -> tuple:
        return self.surfaces.at(t)

    # ------------------------------------------------------------------ advance
    def ensure(self, t: float) -> None:
        """The views readable up to t at least (the stream advanced here when needed, in the caller's thread)."""
        if t <= self.readable_to + 1e-9:
            return
        lim = min(float(t) + self.margin + self.step, self.stream.duration)
        if self.rv_feed is not None:                 # (audit 5 C1: the record at most up to the feed's horizon
            cap = self.rv_feed.feed_horizon()        #  while a track-sourced RV is in flight; the engine's
            if cap is not None:                      #  stretch then stops there, the push advances the horizon)
                lim = min(lim, cap)
        with self._lock():
            self.stream.advance_to(lim)
        self._view()

    def start_worker(self):
        from truth.stream import StreamWorker
        self.worker = StreamWorker(self.stream).start()
        return self.worker

    def stop(self) -> None:
        if self.worker is not None:
            self.worker.stop()

    def allow(self, target: float) -> float:
        """The play (the worker running): the instant the engine may advance to toward target, without waiting
        (lag set when it is short of target)."""
        w = self.worker
        if w is not None:
            w.set_play(target)
            if w.error is not None:
                raise RuntimeError(f"truth stream: {type(w.error).__name__}: {w.error}") from w.error
        if target > self.readable_to + 1e-9 and (self.stream.t_avail > float(self.truth.t_s[-1]) + 1e-9
                                                 or self.stream.done):
            self._view()
        got = min(float(target), self.readable_to)
        self.lag = got < float(target) - 1e-9
        return got

    def seek(self, t: float) -> None:
        """A seek of the play to t (back: the stream's checkpoint before t restored; on: advanced up to t)."""
        if self.worker is not None:
            self.worker.seek(t)
        else:
            self.stream.seek(t)
        self._view()
        self.ensure(t)


def _surface_types(sc: dict) -> dict:
    meta = sc["meta"]
    return {"sun": meta.get("sun_type", "sun"), "earth": meta.get("earth_type", "earth"), "moon": "moon"}


def surface_row(g, i: int, types: dict) -> tuple:
    """The bodies' surfaces in the ship frame at the instant i of the geometry g (radar/loop/ground.py): every body
    of a surface type not hidden behind a nearer one (as sky_at)."""
    from radar.rf import environment as env
    row = []
    dirs = g.body_dir_ship[i] / np.linalg.norm(g.body_dir_ship[i], axis=1)[:, None]
    for k, b in enumerate(g.body_names):
        typ = types.get(b)
        if typ not in env.SURFACES:
            continue
        rng, rad = float(g.body_range_km[i, k]), float(g.body_radius_deg[i, k])
        if any(float(g.body_range_km[i, j]) < rng                 # (hidden behind a nearer body: as sky_at)
               and math.degrees(math.acos(float(np.clip(dirs[k] @ dirs[j], -1.0, 1.0)))) + rad
               <= float(g.body_radius_deg[i, j]) for j in range(len(g.body_names)) if j != k):
            continue
        rad_km, gam = env.SURFACES[typ]
        d = np.asarray(g.body_dir_ship[i, k], float)
        d = d / np.linalg.norm(d)
        a = math.radians(float(g.body_radius_deg[i, k]))
        row.append(env.Surface(b.upper(), tuple(float(x) for x in d), rad_km, rad_km / math.sin(a),
                               tuple(10.0 ** (x / 10.0) for x in gam), None, None))
    return tuple(row)


def _surfaces_at_fn(sc: dict, truth, duration_s: Optional[float] = None):
    """t -> the bodies' surfaces in the ship frame of the scenario's sky at t (radar/loop/ground.py): a table over the whole
    run every ground.SKY_STEP_S, the geometry of every sample computed at once (display speed, user 12 December
    2026: the sky computed one instant at a time cost about 0.3 s of the engine thread per wall second at x100); the
    nearest sample is read (the gate samples the sky every SKY_STEP_S already)."""
    from radar.loop.ground import SKY_STEP_S
    from truth import geometry as geo
    end = float(truth.t_s[-1]) if duration_s is None else float(duration_s)
    ts = np.arange(0.0, end + SKY_STEP_S, SKY_STEP_S)
    types = _surface_types(sc)
    table = []
    for i0 in range(0, len(ts), 2000):               # (in chunks: the geometry carries every object too)
        g = geo.geometry(sc, truth, ts[i0:i0 + 2000])
        for i in range(len(g.body_dir_ship)):
            table.append(surface_row(g, i, types))
    step = SKY_STEP_S

    def at(t: float) -> tuple:
        return table[int(min(max(round(float(t) / step), 0), len(table) - 1))]
    return at


class StreamSurfaces:
    """The surfaces table of a truth stream (RTT-1 task 5, user 15 December 2026): its rows made from the stream's
    geometry as it grows (no geometry of its own: the sky step ground.SKY_STEP_S is the record interval), the same
    rows as _surfaces_at_fn's table at the same instants. at(t): the nearest sample, as _surfaces_at_fn's."""

    def __init__(self, stream):
        from radar.loop.ground import SKY_STEP_S
        from infra.params import P
        if stream.geo is None:
            raise ValueError("StreamSurfaces needs a TruthStream(with_geometry=True)")
        if abs(SKY_STEP_S - float(P.get("sim.log_step_s"))) > 1e-12:
            raise ValueError("StreamSurfaces needs tool.loop.ground_sky_step_s = sim.log_step_s")
        self.stream, self.step = stream, SKY_STEP_S
        self.types = _surface_types(stream.sc)
        self.table: list = []
        self._cuts = 0                                   # seeks back of the geometry taken into account

    def update(self) -> None:
        """Rows for the instants whose geometry exists (a seek back drops those after it)."""
        geo = self.stream.geo
        if len(geo.cuts) > self._cuts:                   # seeks back since the last call: rows after the lowest cut
            del self.table[min(geo.cuts[self._cuts:]):]
            self._cuts = len(geo.cuts)
        n = geo.n
        if len(self.table) > n:
            del self.table[n:]
        if len(self.table) < n:
            g = geo.view()
            for i in range(len(self.table), n):
                self.table.append(surface_row(g, i, self.types))

    auto = True                                          # (False: the owner calls update, StreamWorld)

    def at(self, t: float) -> tuple:
        if self.auto:
            self.update()
        return self.table[int(min(max(round(float(t) / self.step), 0), len(self.table) - 1))]


def _online_start_plan(mission: dict, sc: dict, truth, t: float, cache: str, say, stage_cb) -> dict:
    """Decision 6: the RULES LIGHT plan of t when the mission has no current mission plans (cached at cache)."""
    import pickle
    if os.path.exists(cache):
        try:
            with open(cache, "rb") as fh:
                plan = pickle.load(fh)
            if plan.get("version") == lp.PLAN_VERSION and "mission" in plan:
                return plan
        except Exception:  # noqa: BLE001 -- a cache that does not read is computed again
            pass
    from radar.estimate import rules
    say("no mission plans: the RULES LIGHT plan of the start", 0.0)
    m = engine.mission_at(sc, truth, float(t), mission=mission)[0]
    res = rules.plan(m, kind="LIGHT", keep_plans=True, diagnostics=False, stage_cb=stage_cb)
    plan = {"version": lp.PLAN_VERSION, "t_s": float(t), "mission_sig": f"light@{float(t):.3f}", "result": res,
            "mission": m}
    tmp = f"{cache}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        pickle.dump(plan, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, cache)
    return plan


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


def mission_at_fn(setup: Setup, deep: bool = True) -> Callable[[float], dict]:
    """The world's answer to the radar's re-planning (rule-based planner P6): the kept mission with the navigation
    and the sky of the scenario at t (sim/engine.mission_at; the radar never computes where a body is). deep False:
    no deep copy (the real-time model, [D] #47)."""
    base = setup.mission or {"global": {}, "sectors": []}
    orc = setup.oracle                               # (its truth read at each call: RTT-3 renews it as the record grows)
    return lambda t: engine.mission_at(orc.sc, orc.truth, float(t), mission=base, deep=deep)[0]


def run(path: str, progress_cb: Optional[Callable[[str, float], None]] = None,
        stage_cb: Optional[Callable[[str], None]] = None, seed: Optional[int] = None,
        t_end_s: Optional[float] = None, python: bool = False,
        replan_period_s: Optional[float] = None, model: Optional[str] = None,
        speed: float = 0.0, operator=None, stream: bool = False) -> Tuple[str, str]:
    """A run of the radar in the loop on the work file at path, headless at full speed (RMPv2 R1 f, mode A1): the
    engine (radar/loop/engine.py) advanced to the end of the scenario (or t_end_s), (radar journal, scoring file) written
    next to it. The progress (step n, elapsed, scenario time, looks, detections) goes to stage_cb and to
    <work file>.radar_progress.txt. The fast engine (radar/loop/fastengine.py, RMPv2 R1 g); python: the Python engine
    (radar/loop/engine.py, the reference: its false alarms drawn otherwise, the same laws). replan_period_s (rule-based
    planner P6): the plan computed again by the rules every this much scenario time (radar/loop/replan.py; None: the
    parameter tool.loop.replan_period_s; 0: the plan of t_nav throughout); the re-plannings logged in the meta. model
    (RT-6, prepare's): "realtime" plays the real-time model (RealTimePlans: the engine run to each check instant, the
    live plan adopted in place there, the same code as the Player); speed: the speed its rate cap counts with, and
    the run paced at x speed at most in wall time (so that its background sky sees the Player's wall time); 0: as
    fast as it goes, no rate cap. operator (MANUAL-ID, user 14 December 2026): the operator's actions to replay (a
    radar/loop/operator.OperatorLog, a list of its entries or the path of an operator file; None: none): the engine
    stopped exactly at each one's instant and the action applied there, as the Player did (played = headless); those
    applied are written in the radar journal (op.*). stream (RTT-3): the truth propagated as the run goes
    (prepare(stream=True)), advanced before each stretch of the engine: the same truth, so the same result."""
    from radar.loop.engine import Engine, tables_cache_path
    from radar.loop.fastengine import FastEngine
    from radar.loop import operator as lop           # MANUAL-ID: the operator's actions replayed at their instants
    ops = (operator if isinstance(operator, lop.OperatorLog) else lop.OperatorLog.load(operator)
           if isinstance(operator, str) else lop.OperatorLog(operator or ()))
    live = ops.events()                              # RTT-5a: the ownship's live events need the truth stream
    if live and not stream:
        stream = True
        if stage_cb:
            stage_cb(f"{len(live)} live event(s) of the ownship in the operator actions: truth propagated as the run "
                     f"goes (--stream)")
    setup = prepare(path, progress_cb, stage_cb, seed, model=model, stream=stream)
    if t_end_s is None and not math.isfinite(setup.duration_s):   # (DW-5b; DW-5d F8b: the last instant played)
        if ops.t_played_s is None:
            raise RadarRunError(f"{os.path.basename(path)}: the scenario has no end date: a headless run needs its "
                                f"end instant (t_end_s, or the operator file's last instant played)")
        t_end_s = ops.t_played_s
        if stage_cb:
            stage_cb(f"no end date: run to the last instant played, {t_end_s:g} s (operator file)")
    world = setup.world
    op_done: list = []
    from sim.rv_link import RvSource                 # (RV-3: the radar -> RV feed; the truth consumes it ahead)
    rv_src = RvSource(lambda: world.stream.sc) if world is not None else None
    if rv_src is not None:
        rv_src.set_rv_over(world.rv_over)             # current truth only, under the stream lock
        world.rv_feed = rv_src                        # (audit 5 C1: its horizon caps the record, ensure())
        world.stream.set_target_supply(rv_src.supply, rv_src.lost)   # (RV-4: the lost tracks' self-destructions)
    pending_live = sorted(live, key=lambda ev: float(ev["t_s"])) if world is not None else []
    if stage_cb:
        stage_cb("look tables and online scheduler")
    eng = (Engine if python else FastEngine)(setup.inputs, setup.mission or {"global": {}, "sectors": []}, seed=setup.seed,
                 tables_path=tables_cache_path(setup.plan_cache))
    t_end = setup.duration_s if t_end_s is None else min(float(t_end_s), setup.duration_s)
    end = [t_end]                                    # (RTT-3: brought in when the stream ends early, ship lost)

    def go(t_stop: float, cb, inject: bool = True):
        """The engine run to t_stop (the stream advanced first, RTT-3; a live event injected when reached)."""
        if inject and pending_live and float(pending_live[0]["t_s"]) <= float(t_stop) + 1e-9:
            ev = pending_live[0]
            if float(eng.t) < float(ev["t_s"]) - 1e-9:
                go(float(ev["t_s"]), cb, inject=False)
            if rv_src is not None and ev.get("kind") == "launch":
                tgt = (ev.get("item") or {}).get("target")
                if isinstance(tgt, dict) and tgt.get("source") == "track":
                    rv_src.push(eng.cm.tm.rv_history(int(tgt["id"])))
            world.stream.inject(ev)
            world._view()
            op_done.append(lop.event_entry(ev))
            pending_live.pop(0)
            return go(t_stop, cb)
        if rv_src is not None:                       # (RV-3: the engaged tracks pushed, their history primed)
            newly = rv_src.engaged(float(eng.t)) - eng.cm.tm.rv_engaged
            for tid in newly:
                rv_src.push(eng.cm.tm.rv_history(tid))
            eng.cm.tm.set_rv_engaged(rv_src.engaged(float(eng.t)))
        if world is not None:
            world.ensure(t_stop)
            if world.done and world.duration < end[0]:
                end[0] = world.duration
        t_run = min(t_stop, end[0])
        if world is not None:
            # (audit 5 C1: the record may stop at the feed's horizon while a track-sourced RV is in flight;
            #  the stretch stops there, the push below advances the horizon, the next stretch goes on; the same
            #  order ensure -> engine -> push as the Player, bit-equal between them)
            t_run = min(t_run, world.readable_to)
        seg = eng.run_to(t_run, 1.0, cb)
        if rv_src is not None:
            rv_src.push(getattr(seg, "rv_link", ()))
            rv_src.publish(float(eng.t))
        rv_msgs.extend(getattr(seg, "rv_link", ()))
        return seg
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
    from radar.loop import replan as lr
    from radar.estimate import rules as _rules
    period = lr.REPLAN_PERIOD_S if replan_period_s is None else float(replan_period_s)
    pre = setup.replanner(background=False) if setup.plan_set is not None and not python else None
    rt = setup.replanner() if setup.model == "realtime" and not python else None
    rpl = (lr.Replanner(mission_at_fn(setup), float(setup.inputs.meta["t_nav_s"]), period, nav=setup.inputs.nav)
           if not python and pre is None and rt is None and period > 0 else None)
    looks, echoes, dets, conf = [], [], [], []
    t_ref = float(setup.inputs.meta["t_nav_s"])          # the instant of the plan played (gap A4)
    lost = np.zeros(4, np.int64)
    conf_ecl = np.zeros(4, np.int64)
    trk_ev: list = []                               # gap F: the track events (opened / lost / dropped / level / mode)
    dl_msgs: list = []                              # the data link's messages (radar/loop/datalink.py, D8)
    ul_msgs: list = []                              # the uplink's messages (sim/datalink.py UplinkSource)
    rv_msgs: list = []                              # RV-3: the radar -> RV feed's messages (radar/loop/journal.py v18)
    from sim.datalink import UplinkSource
    ul_src = UplinkSource(lambda: (setup.oracle.sc, setup.oracle.truth))
    ul_src.reset(float(eng.t) - 1e-6)

    def op_stop(t_stop: float) -> Tuple[float, bool]:
        """(MANUAL-ID) The actions due now applied; t_stop brought to the next action's instant (True: so brought)."""
        op_done.extend(ops.apply_due(eng))
        t_o = ops.next_at(eng.t)
        return (t_o, True) if t_o is not None and t_o < t_stop - 1e-9 else (t_stop, False)
    if rt is not None:                                     # RT-6: the real-time model, the Player's code
        rt.speed = float(speed)

        def tick_rt(t: float, st) -> None:
            rt.take(eng_box[0], st)
            tick(t, st)
        eng_box = [eng]
        w_start, t_start = time.perf_counter(), float(eng.t)
    while rt is not None and eng.t < end[0] - 1e-9:
        t_c = rt.next_check(eng.t)
        if t_c <= eng.t + 1e-9:
            rec = rt.check(eng, t_c)
            if rec is not None and stage_cb and rec.get("error"):
                stage_cb(f"real-time update of t = {rec['t_asked_s']:g} s failed ({rec['error']}): plan kept")
            elif rec is not None and stage_cb and (rec["changed"] or rec["why"] not in ("period", "sky")):
                stage_cb(f"real-time update of t = {rec['t_asked_s']:g} s ({rec['why']}) at t = {t_c:g} s: "
                         f"{rec['plan_wall_s']:.2f} s (waited {rec['wait_s']:.2f} s), "
                         f"{'adopted' if rec['changed'] else 'unchanged'}, sky age {rec['sky_age_s']:.0f} s")
            continue
        seg = go(op_stop(min(end[0], t_c))[0], tick_rt)
        looks.extend(seg.looks)
        echoes.extend(seg.echoes)
        dets.extend(seg.detections)
        looks.extend(getattr(seg, "conf_looks", ()))
        echoes.extend(getattr(seg, "conf_echoes", ()))
        conf.extend(getattr(seg, "confirm", ()))
        trk_ev.extend(getattr(seg, "track_events", ()))
        dl_msgs.extend(getattr(seg, "datalink", ()))
        ul_new = ul_src.messages_to(float(eng.t))
        ul_msgs.extend(ul_new)
        eng.cm.tm.push_uplink(ul_new)                  # (UL-CORR: the tracker correlates them)
        conf_ecl += np.asarray(getattr(seg, "conf_eclipsed", np.zeros(4)), np.int64)[:4]
        lost += np.asarray(getattr(seg, "lost", np.zeros(4)), np.int64)[:4]
        if speed > 0.0:                                    # (paced at x speed at most: the Player's wall time)
            ahead = (float(eng.t) - t_start) / float(speed) - (time.perf_counter() - w_start)
            if ahead > 0.0:
                time.sleep(ahead)
    while eng.t < end[0] - 1e-9:
        if pre is not None:                                # mission plans: each at its instant
            t_k = pre.next_after(eng.t)
            t_stop, by_op = op_stop(end[0] if t_k is None else min(end[0], t_k))
            seg = go(t_stop, tick)
            looks.extend(seg.looks)
            echoes.extend(seg.echoes)
            dets.extend(seg.detections)
            looks.extend(getattr(seg, "conf_looks", ()))
            echoes.extend(getattr(seg, "conf_echoes", ()))
            conf.extend(getattr(seg, "confirm", ()))
            trk_ev.extend(getattr(seg, "track_events", ()))
            dl_msgs.extend(getattr(seg, "datalink", ()))
            ul_new = ul_src.messages_to(float(eng.t))
            ul_msgs.extend(ul_new)
            eng.cm.tm.push_uplink(ul_new)                  # (UL-CORR: the tracker correlates them)
            conf_ecl += np.asarray(getattr(seg, "conf_eclipsed", np.zeros(4)), np.int64)[:4]
            lost += np.asarray(getattr(seg, "lost", np.zeros(4)), np.int64)[:4]
            if t_k is not None and t_k < end[0] - 1e-9 and not by_op:
                if stage_cb:
                    stage_cb(f"mission plan of t = {t_k:g} s ({pre.whys.get(t_k, '')})")
                eng = lr.swap_engine(eng, pre.load(t_k), t_k, setup.seed)
                pre.current = t_k
                pre.log.append({"t_s": t_k, "why": pre.whys.get(t_k, ""), "precomputed": True})
            continue
        t_k = rpl.next_after(eng.t) if rpl is not None else None
        t_stop = end[0] if t_k is None else min(end[0], t_k)
        if rpl is not None and rpl.attitude_deg > 0.0:
            t_stop = min(t_stop, eng.t + 1.0)              # (gap A4: the attitude checked every second)
        t_stop, by_op = op_stop(t_stop)
        seg = go(t_stop, tick)
        looks.extend(seg.looks)
        echoes.extend(seg.echoes)
        dets.extend(seg.detections)
        looks.extend(getattr(seg, "conf_looks", ()))            # gap E: the confirmations
        echoes.extend(getattr(seg, "conf_echoes", ()))
        conf.extend(getattr(seg, "confirm", ()))
        trk_ev.extend(getattr(seg, "track_events", ()))
        dl_msgs.extend(getattr(seg, "datalink", ()))
        ul_new = ul_src.messages_to(float(eng.t))
        ul_msgs.extend(ul_new)
        eng.cm.tm.push_uplink(ul_new)                  # (UL-CORR: the tracker correlates them)
        conf_ecl += np.asarray(getattr(seg, "conf_eclipsed", np.zeros(4)), np.int64)[:4]
        lost += np.asarray(getattr(seg, "lost", np.zeros(4)), np.int64)[:4]
        why = None
        if rpl is not None and t_stop < end[0] - 1e-9 and not by_op:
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
    meta = dict(setup.inputs.meta, t_end_s=end[0], run_s=time.time() - t0, engine="python" if python else "fast",
                **({"truth": "stream"} if world is not None else {}),
                lost_by_rotation=[int(x) for x in lost],
                confirmations={s: sum(1 for c in conf if c["status"] == s) for s in ("confirmed", "rejected")},
                confirmation_echoes_eclipsed=[int(x) for x in conf_ecl],
                tracks={s: sum(1 for e in trk_ev if e["event"] == s) for s in ("opened", "lost", "dropped")},
                replan_period_s=period if rpl is not None else 0.0, model=setup.model,
                replans=pre.log if pre is not None else (rt.log if rt is not None else
                                                         (rpl.log if rpl is not None else [])))
    if rt is not None:
        rt.close()
    rp, sp = lj.radar_path(setup.path), scoring_path(setup.path)
    op_done.extend(ops.apply_due(eng))
    lj.write(rp, meta, looks, echoes, dets, conf, trk_ev, sorted(op_done, key=lambda e: e["t_s"]), dl_msgs, ul_msgs,
             rv_msgs)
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
    ap.add_argument("--model", choices=("realtime", "plans", "light"), default=None,
                    help="the model played (RT-6): realtime (the live plan), plans (the current mission plans, else "
                         "RULES LIGHT online), light (RULES LIGHT online); default: the mission plans when current, "
                         "else RULES LIGHT online")
    ap.add_argument("--operator", nargs="?", const="", default=None,
                    help="replay the operator's actions (MANUAL-ID, MANUAL-CHAR) of this file (default: <work file>.operator.json, "
                         "the last play's)")
    ap.add_argument("--speed", type=float, default=0.0,
                    help="realtime: the speed of the rate cap and the pace of the run (x; 0: as fast as it goes)")
    ap.add_argument("--stream", action="store_true",
                    help="the truth propagated as the run goes (RTT-3), no journal of the flight plan needed")
    a = ap.parse_args(argv)
    from radar.loop.operator import path_of as op_path_of
    try:
        t0 = time.time()
        rp, sp = run(a.work_file, lambda s, f: print(f"[radar run] {s} {100 * f:.0f} %", flush=True),
                     lambda text: print(f"[radar run] {time.time() - t0:7.0f} s  {text}", flush=True),
                     seed=a.seed, t_end_s=a.t_end, python=a.python, replan_period_s=a.replan,
                     model={"plans": "mission_plans", "light": "light_online"}.get(a.model, a.model), speed=a.speed,
                     operator=None if a.operator is None else (a.operator or op_path_of(a.work_file)),
                     stream=a.stream)
    except (RadarRunError, lp.PlanError) as exc:
        print(f"[radar run] refused: {exc}")
        return 1
    print(f"[radar run] written: {rp}, {sp}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
