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
  SPAWN    DW-1 (dynamic world, user 15 December 2026: "RV n'est qu'un exemple, le moteur doit aussi gérer
            l'apparition de débris, de STs, de ships"): bodies added to the world during the play, rows of the truth
            that did not exist (truth/stream.TruthStream._rebuild: the record grows, its past copied row by row):
           launch item:  {"n": >= 1, "target", "block": "auto" | "+Y" | "-Y"}   (the ownship's LAUNCH without its t_s:
                          appended to ship.launches, its RVs "ship/RV#k" numbered after the others; the target a plain
                          truth name or a reference {"source": "truth" | "track" | "manual", "id"}, RV-1)
           object item:  an OBJECT without t_appear_s (it appears at the event's instant), its state "relative" (from
                          the ship at its appearance: the only state given at the appearance; an absolute state is the
                          body's at t = 0)
           group item:   a GROUP without t_appear_s (n bodies around a body existing at the event's instant: debris,
                          decoys)
  check(sc, ev)     the problems of an event against a scenario (empty: it can be added)
  apply(sc, ev)     a copy of the scenario with the event in it (the waypoint inserted in time order, B3)
  apply_all(sc, evs) the same for a list of events, in their order
  effective_t(t_req, horizon, step_s)  the effective instant (V7): the first step boundary at or after both
  REMOVE   (RTT-5a3, user 15 December 2026) {"kind": "remove", "t_s", "item": {"ref": a LINE's ref, "type": the
            item's type, "t_s": the item's instant}}: an item of the scenario or a live one taken away (M5-M7); its
            instant at the item's own (the item still to come: it is gone), or later for a burn under way (cut
            short there, M4 as amended by the user: a burn under way is stopped by removing its line); type and
            instant checked against the item (M6: a replay on another scenario never removes another item)
  LINE     {"key": "plan:manoeuvres:<k>" | "plan:attitude:<k>" (the item's index in the scenario's own list) |
            "live:<id>", "ref": {"src": "plan", "list", "index"} | {"src": "live", "id"}, "kind": "manoeuvre" |
            "attitude", "t_s", "end_s" (a burn's end; the instant for the others), "item": as an event's}: the
            ownship's impulses, burns and waypoints of the run (lines(): the Player's OWNSHIP MANOEUVRES, every one
            alike, M2 as amended: no origin shown)
  check_remove(base, events, ev)  the problems of a REMOVE against the run of base with events
  lines(base, events)             the LINEs of that run, in time order
  draft(item, t_s) / from_draft(m)    the manoeuvre node's draft (RTT-5a2: the scenario's manoeuvre format with its
                    t_s, edited in place by ui/common/maneuver_node.py) from and back to (t_asked_s, item)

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

KINDS = ("manoeuvre", "attitude")                         # the ownship's manoeuvres (OWNSHIP MANOEUVRES' dialog)
SPAWN_KINDS = ("launch", "object", "group")               # DW-1: bodies added to the world
REMOVE = "remove"                                         # RTT-5a3: an item of the run taken away
MANOEUVRE_TYPES = ("impulse", "burn")                    # B1
ATTITUDE_TYPES = tuple(t for t in att.TYPES if t != "target")   # B2, B4
FRAMES = ("rtn", "pnr", "inertial")
_EPS = 1e-9


def event(eid: int, kind: str, t_req_s: float, t_s: float, item: dict) -> dict:
    """One event in its form (item copied)."""
    return {"id": int(eid), "kind": str(kind), "t_req_s": float(t_req_s), "t_s": float(t_s),
            "item": copy.deepcopy(item)}


def launch_times(t_eff: float, step_s: float) -> tuple:
    """(User, 16 December 2026, P2) A live launch authorised at t_eff (its effective instant) leaves
    sim.rv_launch.prep_delay_s later, on a step boundary: (t_auth_s, t_s of its departure)."""
    from . import rv_launch as kl
    return float(t_eff), effective_t(float(t_eff) + kl.RV.prep_delay_s, 0.0, step_s)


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


def _span_msg(duration: float) -> str:
    """The instants an event may take (DW-5, F5: no upper bound without an end date)."""
    return f"the instant must lie in ]0, {duration:g}[ s" if math.isfinite(duration) else "the instant must be > 0 s"


def check(sc: dict, ev: dict) -> List[str]:
    """The problems of the event ev against the (normalised) scenario sc; empty: it can be added."""
    err: List[str] = []
    kind, item = ev.get("kind"), ev.get("item")
    t = ev.get("t_s")
    duration = scn.duration(sc)                    # (DW-5, F5: math.inf without an end date)
    if kind not in KINDS + SPAWN_KINDS:
        return [f"kind must be one of {', '.join(KINDS + SPAWN_KINDS)}"]
    if not isinstance(item, dict):
        return ["item: a dict is needed"]
    if not isinstance(t, (int, float)) or not (0.0 < float(t) < duration):
        return [_span_msg(duration)]
    t = float(t)
    if kind in SPAWN_KINDS:
        return _check_spawn(sc, ev)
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


def _check_spawn(sc: dict, ev: dict) -> List[str]:
    """DW-1: the problems of a launch, an object or a group added at the event's instant: its own form, then the
    scenario holding it checked whole (truth/scenario.validate: ids unique, classes, targets, references)."""
    kind, item = ev["kind"], ev["item"]
    if "t_s" in item or "t_appear_s" in item:
        return ["the instant is the event's (no t_s / t_appear_s in the item)"]
    if kind == "object":
        st = item.get("state")
        if not isinstance(st, dict) or st.get("type") != "relative":
            return ["an object added during the play needs a relative state (from the ship at its appearance)"]
    if kind == "group" and not isinstance(item.get("around"), str):
        return ["a group added during the play needs a body to appear around ('around')"]
    if kind == "launch":                                       # DW-4 L4: the cells a state of the ship
        from truth import cells as cl
        inv = cl.state_at(sc)                                  # (after every launch of the run, the later ones too)
        n = item.get("n")
        if inv is not None and isinstance(n, int) and n > cl.rounds_left(inv):
            return [f"VLS: {cl.rounds_left(inv)} round(s) left, {n} asked"]
    try:
        s = apply(sc, ev)
    except (KeyError, TypeError, ValueError) as e:
        return [f"{kind}: {e}"]
    return scn.validate(s)


def _with_waypoint(wps: List[dict], t: float, item: dict) -> List[dict]:
    """A copy of the waypoints with item at t (for the checks)."""
    w = copy.deepcopy(item)
    w["t_s"] = float(t)
    out = [copy.deepcopy(x) for x in wps if float(x["t_s"]) < t] + [w] + \
          [copy.deepcopy(x) for x in wps if float(x["t_s"]) > t]
    att.normalise([w])
    return out


def _key(ref: dict) -> str:
    return f"plan:{ref['list']}:{int(ref['index'])}" if ref.get("src") == "plan" else f"live:{int(ref['id'])}"


def _build(sc: dict, evs: List[dict]) -> tuple:
    """A copy of sc with the events, in their order, and the items of the run by their LINE key (the scenario's own
    impulses, burns and waypoints, then the live ones): (scenario, {key: the item's dict in the copy}). ValueError for
    a REMOVE of an item not in the run."""
    s = copy.deepcopy(sc)
    ship = s["ship"]
    ms = ship.setdefault("manoeuvres", [])
    refs = {f"plan:manoeuvres:{k}": m for k, m in enumerate(ms) if m.get("type") in MANOEUVRE_TYPES}
    refs.update({f"plan:attitude:{k}": w for k, w in enumerate(ship.get("attitude", []))})
    refs.update({f"plan:launches:{k}": la for k, la in enumerate(ship.get("launches", []))   # (DW-4 L7)
                 if not la.get("cancelled")})
    for ev in evs:
        item = ev["item"]
        if ev["kind"] == REMOVE:
            key = _key(item["ref"])
            obj = refs.pop(key, None)
            if obj is None:
                raise ValueError(f"no item {key} in the run")
            if "target" in obj and "n" in obj:                   # DW-4 L7: a launch taken away before it fired: kept,
                obj["cancelled"] = True                          # cancelled (the later RVs keep their numbers)
            elif float(ev["t_s"]) > float(obj["t_s"]) + _EPS:      # (a burn under way: cut short at the event)
                obj["duration_s"] = float(ev["t_s"]) - float(obj["t_s"])
                refs[key] = obj
            else:
                lst = ship["attitude"] if "attitude" in obj else ms
                lst[:] = [x for x in lst if x is not obj]
        elif ev["kind"] == "manoeuvre":
            m = copy.deepcopy(item)
            m["t_s"] = float(ev["t_s"])
            m.setdefault("frame", "rtn")
            ms.append(m)
            refs[f"live:{int(ev['id'])}"] = m
        elif ev["kind"] == "launch":                               # DW-1: appended (the former RVs keep their ids)
            la = copy.deepcopy(item)
            la["t_s"] = float(ev["t_s"])
            la.setdefault("block", "auto")
            ship.setdefault("launches", []).append(la)
            refs[f"live:{int(ev['id'])}"] = la                       # (L7: a line, cancellable until it fires)
        elif ev["kind"] in ("object", "group"):                    # DW-1: a body appearing at the event's instant
            o = copy.deepcopy(item)
            o["t_appear_s"] = float(ev["t_s"])
            s.setdefault("objects" if ev["kind"] == "object" else "groups", []).append(
                scn.normalise_body(o, group=ev["kind"] == "group"))
        else:
            w = copy.deepcopy(item)
            w["t_s"] = float(ev["t_s"])
            att.normalise([w])
            wps = ship["attitude"]
            k = next((j for j, x in enumerate(wps) if float(x["t_s"]) > w["t_s"]), len(wps))
            wps.insert(k, w)                                       # (B3: the later waypoints kept)
            refs[f"live:{int(ev['id'])}"] = w
    return s, refs


def apply(sc: dict, ev: dict) -> dict:
    """A copy of sc with the event in it: a manoeuvre appended to the ship's, a waypoint inserted in time order
    (B3: the scenario's later waypoints kept). (A REMOVE needs the events before it: apply_all.)"""
    return _build(sc, [ev])[0]


def apply_all(sc: dict, evs: List[dict]) -> dict:
    """sc with every event of evs, in their order."""
    return _build(sc, evs)[0]


def lines(sc: dict, evs: List[dict]) -> List[dict]:
    """The LINEs of the run of sc with evs (the ownship's impulses, burns and waypoints), in time order."""
    _s, refs = _build(sc, evs)
    out = []
    for key, obj in refs.items():
        if key.startswith("live:"):
            ref = {"src": "live", "id": int(key[5:])}
        else:
            _p, lst, k = key.split(":")
            ref = {"src": "plan", "list": lst, "index": int(k)}
        t = float(obj["t_s"])
        if "target" in obj and "n" in obj:                         # DW-4 L7: a launch of the ownship
            kind, item, end = "launch", {"type": "launch", "n": int(obj["n"]), "target": obj["target"],
                                         "block": obj.get("block", "auto")}, t
        elif "attitude" in obj:
            kind, item = "attitude", {"rate_dps": float(obj.get("rate_dps", 0.0)),
                                      "attitude": copy.deepcopy(obj["attitude"])}
            end = t
        else:
            kind, item = "manoeuvre", {k: copy.deepcopy(v) for k, v in obj.items() if k != "t_s"}
            item.setdefault("frame", "rtn")
            end = t + (float(obj["duration_s"]) if obj["type"] == "burn" else 0.0)
        out.append({"key": key, "ref": ref, "kind": kind, "t_s": t, "end_s": end, "item": item})
    out.sort(key=lambda ln: (ln["t_s"], ln["key"]))
    return out


def remove_event(eid: int, line: dict, t_s: float) -> dict:
    """A REMOVE of the LINE line at t_s (its own instant, or later to cut a burn under way short)."""
    return event(eid, REMOVE, t_s, t_s, {"ref": dict(line["ref"]), "type": line["item"].get("type", "waypoint"),
                                         "t_s": float(line["t_s"])})


def check_remove(sc: dict, evs: List[dict], ev: dict) -> List[str]:
    """The problems of a REMOVE against the run of sc with evs (M4, M6): the item in the run, of the type and instant
    the event names, still to come at the event's instant, or a burn under way then."""
    item = ev.get("item")
    if not isinstance(item, dict) or not isinstance(item.get("ref"), dict):
        return ["remove: item with a ref needed"]
    duration = scn.duration(sc)                    # (DW-5, F5: math.inf without an end date)
    t = float(ev["t_s"])
    if not (0.0 < t < duration):
        return [_span_msg(duration)]
    key = _key(item["ref"])
    ln = next((x for x in lines(sc, evs) if x["key"] == key), None)
    if ln is None:
        return [f"no item {key} in the run (already removed?)"]
    if ln["item"].get("type", "waypoint") != item.get("type") or abs(ln["t_s"] - float(item.get("t_s", -1.0))) > 1e-6:
        return [f"item {key} is not the one named (type or instant differ)"]
    if t < ln["t_s"] - _EPS:
        return [f"the removal cannot come before the item ({ln['t_s']:g} s)"]
    if t > ln["t_s"] + _EPS and not (ln["item"].get("type") == "burn" and t < ln["end_s"] - _EPS):
        return [f"item {key} already executed ({ln['t_s']:g} s)"]
    return []


def draft(item: dict, t_s: float) -> dict:
    """The manoeuvre node's draft of a manoeuvre item (RTT-5a2): the scenario's manoeuvre with its instant."""
    m = {"type": item["type"], "frame": item.get("frame", "pnr"), "t_s": float(t_s)}
    if m["type"] == "impulse":
        m["dv_mps"] = [float(x) for x in item.get("dv_mps", (0.0, 0.0, 0.0))]
    else:
        m.update(accel_mps2=[float(x) for x in item.get("accel_mps2", (0.0, 0.0, 0.0))],
                 duration_s=float(item.get("duration_s", 10.0)))
    return m


def from_draft(m: dict) -> tuple:
    """(t_asked_s, item) of a draft; N4: ValueError for a zero vector (no empty manoeuvre in the journal)."""
    key = "dv_mps" if m["type"] == "impulse" else "accel_mps2"
    vec = [float(x) for x in m.get(key, (0.0, 0.0, 0.0))]
    if not any(abs(x) > 0.0 for x in vec):
        raise ValueError("the manoeuvre's vector is zero")
    item = {"type": m["type"], "frame": m.get("frame", "pnr"), key: vec}
    if m["type"] == "burn":
        item["duration_s"] = float(m["duration_s"])
    return float(m["t_s"]), item


def first_t(evs: List[dict]) -> Optional[float]:
    """The earliest effective instant of a list of events (None: empty)."""
    return min((float(e["t_s"]) for e in evs), default=None)
