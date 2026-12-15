#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LIVE_EVENTS -- the ownship's manoeuvres added while the scenario plays (lot RTT-5a, user 15 December 2026;
Documentation/truth/Realtime_truth_specification.md section 3.6, decisions B1-B12 of the decision journal).

An event is a propulsive manoeuvre or an attitude waypoint of the ownship, in the scenario's own formats
(truth/scenario.py MANOEUVRE, truth/attitude.py WAYPOINT), added at an instant of the play. The truth stream
(truth/stream.TruthStream.inject) takes the scenario with the event in it from its last checkpoint strictly before
the event: the record before the event is unchanged, the run after it is the run of the scenario that held the event
from the start (to the bit).

  EVENT    {"id": int (the play's numbering, from 1), "kind": "manoeuvre" | "attitude", "t_req_s": the instant the
            operator asked, "t_s": the effective instant (the first sim.step_s boundary at or after the radar engine's
            judged horizon, decided by the caller), "item": the manoeuvre or the waypoint without its t_s}
           manoeuvre item: {"type": "impulse", "dv_mps": [x, y, z], "frame"} | {"type": "burn", "duration_s",
                             "accel_mps2": [x, y, z], "frame"}              (frame "rtn" | "pnr" | "inertial")
           attitude item:  {"rate_dps", "attitude": ATTITUDE}               (every type but "target", B4)
  check(sc, ev)     the problems of an event against a scenario (empty: it can be added)
  apply(sc, ev)     a copy of the scenario with the event in it (the waypoint inserted in time order, B3)
  apply_all(sc, evs) the same for a list of events, in their order
  effective_t(t_req, horizon, step_s)  the effective instant (V7): the first step boundary at or after both

Limits (B7, B8): no bound on a burn's acceleration nor an impulse, as in the scenario editor (user, 15 December 2026:
B7 option c, until the coupled-thrust lot gives the ship a maximum thrust); a waypoint's rate at most
repointing.rate_max_dps; a burn may not overlap another burn of the ownship (scenario or live); a waypoint not at the
instant of another one.
"""
from __future__ import annotations

import copy
import math
from typing import List, Optional

from . import attitude as att
from . import scenario as scn

KINDS = ("manoeuvre", "attitude")
MANOEUVRE_TYPES = ("impulse", "burn")                    # B1
ATTITUDE_TYPES = tuple(t for t in att.TYPES if t != "target")   # B2, B4
FRAMES = ("rtn", "pnr", "inertial")
_EPS = 1e-9


def event(eid: int, kind: str, t_req_s: float, t_s: float, item: dict) -> dict:
    """One event in its form (item copied)."""
    return {"id": int(eid), "kind": str(kind), "t_req_s": float(t_req_s), "t_s": float(t_s),
            "item": copy.deepcopy(item)}


def effective_t(t_req: float, horizon: float, step_s: float) -> float:
    """V7: the first sim.step_s boundary at or after the asked instant and the engine's judged horizon."""
    t = max(float(t_req), float(horizon))
    return math.ceil(t / step_s - 1e-9) * step_s


def _vec(x) -> bool:
    return (isinstance(x, (list, tuple)) and len(x) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in x))


def _burns(sc: dict) -> List[tuple]:
    return [(float(m["t_s"]), float(m["t_s"]) + float(m["duration_s"])) for m in sc["ship"].get("manoeuvres", [])
            if m.get("type") == "burn"]


def check(sc: dict, ev: dict) -> List[str]:
    """The problems of the event ev against the (normalised) scenario sc; empty: it can be added."""
    err: List[str] = []
    kind, item = ev.get("kind"), ev.get("item")
    t = ev.get("t_s")
    duration = float(sc["meta"]["duration_s"])
    if kind not in KINDS:
        return [f"kind must be one of {', '.join(KINDS)}"]
    if not isinstance(item, dict):
        return ["item: a dict is needed"]
    if not isinstance(t, (int, float)) or not (0.0 < float(t) < duration):
        return [f"the instant must lie in ]0, {duration:g}[ s"]
    t = float(t)
    if kind == "manoeuvre":
        typ = item.get("type")
        if typ not in MANOEUVRE_TYPES:
            return [f"manoeuvre type must be one of {', '.join(MANOEUVRE_TYPES)}"]
        if item.get("frame", "rtn") not in FRAMES:
            err.append(f"frame must be one of {', '.join(FRAMES)}")
        if typ == "impulse":
            if not _vec(item.get("dv_mps")):
                err.append("dv_mps needs 3 numbers")
        else:
            d = item.get("duration_s")
            if not isinstance(d, (int, float)) or isinstance(d, bool) or not d > 0.0:
                err.append("duration_s must be > 0")
            if not _vec(item.get("accel_mps2")):
                err.append("accel_mps2 needs 3 numbers")
            if not err:
                t1 = t + float(d)
                for b0, b1 in _burns(sc):
                    if t < b1 - _EPS and b0 < t1 - _EPS:
                        err.append(f"the burn overlaps another burn of the ship ({b0:g} - {b1:g} s)")
                        break
    else:
        a = item.get("attitude")
        if not isinstance(a, dict) or a.get("type") not in ATTITUDE_TYPES:
            return [f"attitude type must be one of {', '.join(ATTITUDE_TYPES)}"]
        wps = sc["ship"]["attitude"]
        if any(abs(float(w["t_s"]) - t) < _EPS for w in wps):
            err.append(f"the ship already has a waypoint at {t:g} s")
        else:
            new = _with_waypoint(wps, t, item)
            e2: List[str] = []
            att.validate(new, "ship.attitude", e2, duration, {}, "ship")
            err += e2
    return err


def _with_waypoint(wps: List[dict], t: float, item: dict) -> List[dict]:
    w = copy.deepcopy(item)
    w["t_s"] = float(t)
    out = [copy.deepcopy(x) for x in wps if float(x["t_s"]) < t] + [w] + \
          [copy.deepcopy(x) for x in wps if float(x["t_s"]) > t]
    att.normalise([w])
    return out


def apply(sc: dict, ev: dict) -> dict:
    """A copy of sc with the event in it: a manoeuvre appended to the ship's, a waypoint inserted in time order
    (B3: the scenario's later waypoints kept)."""
    s = copy.deepcopy(sc)
    item = ev["item"]
    if ev["kind"] == "manoeuvre":
        m = copy.deepcopy(item)
        m["t_s"] = float(ev["t_s"])
        m.setdefault("frame", "rtn")
        s["ship"].setdefault("manoeuvres", []).append(m)
    else:
        s["ship"]["attitude"] = _with_waypoint(s["ship"]["attitude"], float(ev["t_s"]), item)
    return s


def apply_all(sc: dict, evs: List[dict]) -> dict:
    """sc with every event of evs, in their order."""
    for ev in evs:
        sc = apply(sc, ev)
    return sc


def first_t(evs: List[dict]) -> Optional[float]:
    """The earliest effective instant of a list of events (None: empty)."""
    return min((float(e["t_s"]) for e in evs), default=None)
