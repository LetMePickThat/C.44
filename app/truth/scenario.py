#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCENARIO -- the format of a global scenario (roadmap step 6.1, pass S1; framing A1-E3 validated by the user on
28 October 2026). A scenario is a JSON file, validated on load with clear messages, then normalised (defaults filled).
It describes the WORLD only (the radar is the mission file it cites); values of the model live in [sim].

  {"meta": {"name": str, "epoch_utc": ISO 8601, "duration_s": > 0, or absent / null: a play without an end date
            (DW-5, user 16 December 2026, F1: it ends at the ship's loss or when the player stops; the test
            scenarios keep theirs), "step_s": > 0 (default sim.step_s),
            "seed": int (default 1), "nav_errors": bool (default false: the navigation is the truth),
            "log_nav": bool (default false: the 100 Hz navigation is not stored in the journal),
            "sun_type": a sun type of [sky.tb_k] (default "sun"), "earth_type": an earth type (default "earth")},
   "central_body": any body of bodies(): "earth" (default), "moon", "sun", a planet, a major moon,
   "mission": path of the mission-preparation file (optional, relative to the scenario),
   "ship": {"name": the ship's name in the views (default "OWNSHIP"; no effect on the physics), "orbit": ORBIT,
            "attitude": [WAYPOINT, ...] (truth/attitude.py; default prograde, roll 0),
            "launches": [LAUNCH, ...] (optional, default none)},
   "objects": [OBJECT, ...], "groups": [GROUP, ...]}

  ORBIT     {"type": "state", "r_km": [x, y, z], "v_kms": [x, y, z]}   (the central body's equatorial axes, equator_axes,
                                                                        from its centre)
          | {"type": "elements", "a_km", "e", "i_deg", "raan_deg", "argp_deg", "nu_deg"}
  WAYPOINT  {"t_s", "rate_dps", "attitude": fixed in the orbital or inertial frame | prograde | retrograde | normal+ |
             normal- | radial_out | radial_in | toward a target}            (format and axes: truth/attitude.py, pass S3a)
  OBJECT    {"id": str, "class": a class of the target library, "identity": one of IDENTITIES (default "pending"),
             "overrides": {class keys} (optional),
             "attitude": [WAYPOINT, ...] (optional, classes SHIP and RV; else the class's default attitude),
             "t_appear_s": >= 0 (default 0), "jammer": a jammer class (optional),
             "rcs_offset_db": the object's RCS against its class mean (optional; else drawn once from the class
             spread, truth/geometry.py G6; with an RCS file: added to the table, 0 by default),
             "rcs_file": a model of assets/truth/rcs (its truth table, truth/rcs_truth.py) | "none" (the class's model)
             (optional; default [sim.rcs_files] of its class),
             "state": ORBIT | RELATIVE, "manoeuvres": [MANOEUVRE, ...] (optional),
             "launches": [LAUNCH, ...] (optional, class SHIP only)}
  (the ship also takes "manoeuvres": [MANOEUVRE, ...] (optional, user 29 October 2026): its pn needs a target
   other than itself; pn and singer bounded by sim.ship_manoeuvre_class, Singer time sim.ship_maneuver_tau_s)
  (and "cells": {"packs": ..., "cells": ...} (optional): the launch cells' inventory, truth/cells.py, display only)
  RELATIVE  {"type": "relative", "range_km": > 0, "phi_deg", "eps_deg" (direction from the ship, in "frame": "ship"
             (default) or "inertial": the central body's equatorial axes), "v_close_mps": closing speed, "v_transverse_mps": [a, b] (optional, along
             the two axes normal to the line of sight; default 0)}            resolved at t_appear_s by the propagation
  MANOEUVRE {"type": "impulse", "t_s", "dv_mps": [x, y, z], "frame": "rtn" (default) | "pnr" | "inertial"}
          | {"type": "burn", "t_s", "duration_s", "accel_mps2": [x, y, z], "frame": "rtn" | "pnr" | "inertial"}
            (pnr: prograde, normal, radial, the manoeuvre node's axes, truth/propagate.py pnr_matrix)
          | {"type": "singer"}            random manoeuvre of the class (accel_max, maneuver_tau), seeded
          | {"type": "pn", "n": navigation constant (default sim.pn_n), "start_range_km" | "t_s",
             "target": "ship" (default) | an object id | a group member "<group>#<k>" | a launched RV
                       "<launcher>/RV#<k>" (user, 14 December 2026), never the row itself nor one of its own RVs}
                                          terminal guidance toward the target, bounded by the class's acceleration;
                                          it waits for the target to exist (an RV before its launch)
  GROUP     {"id", "class", "identity" (its members'), "n": >= 1, "around": an object id or "ship", "pos_sigma_m",
             "vel_sigma_mps", "t_appear_s",
             "overrides", "manoeuvres", "rcs_offset_db", "rcs_file"}   n objects drawn around the reference object at t_appear_s (decoys, debris)
  LAUNCH    {"t_s": in [0, duration] (and >= the ship object's t_appear_s), "n": >= 1 RVs fired,
             "target": "ship" | an object id | a group member "<group>#<k>" | a launched RV "<launcher>/RV#<k>",
                       never the launcher itself nor one of its own RVs (no other limit, user 6 December 2026),
                       or a reference {"source": "truth" | "track" | "manual", "id": ...} (RV-1): a plain name is a
                       truth target (the test scenarios unchanged); "track" (RV-3): id the track number (an integer),
                       the RV waits for the track to exist, fed by the radar's periodic RV feed; "manual" reserved
                       for RV-8, refused by validate until then; a truth id is the same vocabulary as the plain name
             "block": "auto" (default: the target's side) | "+Y" | "-Y"   (the ownship only)}
            RVs launched by a ship (phase 6, Documentation/truth/RV_flight_specification.md): each becomes a row of class
            RV, identity of its launcher, internal id from the launcher's STABLE id: "ship/RV#<k>" for the ownship,
            "<object id>/RV#<k>" for a SHIP object, k = 0, 1, ... over the launcher's launches in list order
            (launched_rvs); ship.name never enters an id. A block's cells all used: the next RVs take the other
            block; the enemy ships have no cell limit (gameplay, user 6 December 2026). The ids of the objects and
            groups may not contain "/" (reserved for the launched RVs).
"""
from __future__ import annotations

import copy
import json
import math
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.rf import frames
from radar.rf import radar_model as rm
from infra.params import P

from . import attitude as att
from . import rcs_truth as rt
from . import cells
from . import rv_launch as kl

FORMAT_VERSION = 1
# the identities an object can be given (user, 29 October 2026; default "pending"). For later (radar in the loop,
# step 6.4): a "friendly" object is assumed cooperative and shared on the tactical data links, so OWNSHIP knows its
# position and kinematics; the others (pending, unknown, neutral, suspect, hostile) are not cooperative, share
# nothing and are known to OWNSHIP only through its own sensors (detection, tracking, classification)
IDENTITIES = ("pending", "unknown", "neutral", "friendly", "suspect", "hostile")
COOPERATIVE = ("friendly",)                       # shared on the tactical data links (step 6.4)
DEFAULT_IDENTITY = "pending"
DEFAULT_SHIP_NAME = "OWNSHIP"                     # the ship's name when the file gives none (user: renamable)
_MAN_TYPES = ("impulse", "burn", "singer", "pn")
LAUNCH_CLASSES = ("SHIP",)                        # the object classes that may launch RVs (and the ownship)
BLOCKS = ("auto", "+Y", "-Y")                     # NISO launch blocks (sim.rv_launch.niso_*)
RV_TAG = "/RV#"                                 # "<launcher id>/RV#<k>", the launcher id "ship" for the ownship
_FRAMES = ("rtn", "pnr", "inertial")


_BODIES: Optional[Dict[str, dict]] = None


def bodies() -> Dict[str, dict]:
    """The bodies a scenario can have as its central body (user, 30 October 2026: any celestial body): the Earth and
    the Moon ([sim.bodies]), the Sun (sim.sun_*, its IAU pole), the planets ([sim.planets]) and the major moons
    ([sim.moons]: J2 0, their pole their orbit's normal in 2050, the moons being locked on their planets); each mu,
    J2, equatorial and mean radii, pole. Empty when [sim.bodies] is missing from the parameter file (validate()
    says so)."""
    global _BODIES
    if _BODIES is not None:
        return _BODIES
    try:
        out = {k: dict(v) for k, v in P.section("sim.bodies").items()}
    except KeyError:
        return {}
    from truth import ephemeris as eph
    rot = dict(P.get("sim.sun_rotation"))
    out["sun"] = {"mu_km3_s2": float(P.get("sim.sun_mu_km3_s2")), "j2": float(P.get("sim.sun_j2")),
                  "r_eq_km": float(P.get("sim.sun_radius_km")), "radius_km": float(P.get("sim.sun_radius_km")),
                  "pole_ra_deg": float(rot["pole_ra_deg"]), "pole_dec_deg": float(rot["pole_dec_deg"])}
    for k, v in P.section("sim.planets").items():
        v = dict(v)
        out[k] = {key: float(v[key]) for key in ("mu_km3_s2", "j2", "r_eq_km", "radius_km", "pole_ra_deg",
                                                  "pole_dec_deg")}
    T2050 = 0.5
    for k, v in eph.moons().items():
        pole = eph.orbit_pole(k, T2050)
        out[k] = {"mu_km3_s2": float(v["mu_km3_s2"]), "j2": 0.0, "r_eq_km": float(v["radius_km"]),
                  "radius_km": float(v["radius_km"]),
                  "pole_ra_deg": math.degrees(math.atan2(pole[1], pole[0])) % 360.0,
                  "pole_dec_deg": math.degrees(math.asin(max(-1.0, min(1.0, float(pole[2])))))}
    _BODIES = out
    return out


def equator_axes(body: str) -> np.ndarray:
    """Columns: the axes of a central body's equatorial frame in ICRF (user, 1 November 2026): Z the pole about which
    the body turns anticlockwise (the IAU pole, reversed for Venus or Uranus: an inclination below 90 deg is an orbit
    in the sense of its rotation), X the ascending node of its equator on the ICRF equator. The orbits of a scenario are
    given in these axes. The Earth: ICRF itself."""
    b = bodies()[body]
    z = frames.unit(float(b["pole_ra_deg"]), float(b["pole_dec_deg"]))
    if body in P.section("sim.planets") and float(P.get(f"sim.planets.{body}")["rate_deg_day"]) < 0.0:
        z = -z
    x = np.cross([0.0, 0.0, 1.0], z)
    n = float(np.linalg.norm(x))
    if n < 1e-9:
        return np.eye(3) if z[2] > 0.0 else np.diag([1.0, -1.0, -1.0])
    x = x / n
    return np.column_stack([x, np.cross(z, x), z])


def equatorial_orbit(body: str) -> dict:
    """The circular orbit in a body's equatorial plane, in the sense of its rotation, at sim.new_body_orbit_radii
    equatorial radii: the ship's orbit when the central body changes (user, 30 October 2026)."""
    b = bodies()[body]
    return {"type": "elements", "a_km": float(P.get("sim.new_body_orbit_radii")) * b["r_eq_km"], "e": 0.0,
            "i_deg": 0.0, "raan_deg": 0.0, "argp_deg": 0.0, "nu_deg": 0.0}


def sky_types(body: str) -> List[str]:
    """Body types of [sky.tb_k] for a body ("sun" -> sun, sun_quiet, sun_active)."""
    return [p.path.split(".")[2] for p in P if p.path.startswith("sky.tb_k.")
            and p.path.split(".")[2].split("_")[0] == body]


def jammer_classes() -> List[str]:
    return list(dict.fromkeys(p.path.split(".")[1] for p in P if p.path.startswith("jammers.")))


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _vec(x, n: int = 3) -> bool:
    return isinstance(x, (list, tuple)) and len(x) == n and all(_num(v) for v in x)


def _check_orbit(o, tag: str, err: List[str], relative_ok: bool) -> None:
    if not isinstance(o, dict) or "type" not in o:
        err.append(f"{tag}: a dict with a 'type' is needed")
        return
    t = o["type"]
    if t == "state":
        if not _vec(o.get("r_km")) or not _vec(o.get("v_kms")):
            err.append(f"{tag}: 'state' needs r_km and v_kms, 3 numbers each (km, km/s, the central body's equatorial axes)")
    elif t == "elements":
        miss = [k for k in ("a_km", "e", "i_deg", "raan_deg", "argp_deg", "nu_deg") if not _num(o.get(k))]
        if miss:
            err.append(f"{tag}: 'elements' needs numbers for {', '.join(miss)}")
        elif not (0.0 <= float(o["e"]) < 1.0) or float(o["a_km"]) <= 0.0:
            err.append(f"{tag}: elements need 0 <= e < 1 and a_km > 0 (closed orbits only)")
    elif t == "relative" and relative_ok:
        for k in ("range_km", "phi_deg", "eps_deg", "v_close_mps"):
            if not _num(o.get(k)):
                err.append(f"{tag}: 'relative' needs a number for {k}")
        if _num(o.get("range_km")) and float(o["range_km"]) <= 0.0:
            err.append(f"{tag}: range_km must be > 0")
        if o.get("frame", "ship") not in ("ship", "inertial"):
            err.append(f"{tag}: frame must be 'ship' or 'inertial'")
        if "v_transverse_mps" in o and not _vec(o["v_transverse_mps"], 2):
            err.append(f"{tag}: v_transverse_mps needs 2 numbers")
    else:
        allowed = "state, elements" + (", relative" if relative_ok else "")
        err.append(f"{tag}: type '{t}' unknown ({allowed})")


def _check_manoeuvres(ms, tag: str, err: List[str], duration: float) -> None:
    if not isinstance(ms, list):
        err.append(f"{tag}: manoeuvres must be a list")
        return
    for i, m in enumerate(ms):
        tg = f"{tag}.manoeuvres[{i}]"
        t = m.get("type") if isinstance(m, dict) else None
        if t not in _MAN_TYPES:
            err.append(f"{tg}: type must be one of {', '.join(_MAN_TYPES)}")
            continue
        if t in ("impulse", "burn"):
            if not _num(m.get("t_s")) or not (0.0 <= float(m["t_s"]) <= duration):
                err.append(f"{tg}: t_s must lie in [0, duration]")
            if m.get("frame", "rtn") not in _FRAMES:
                err.append(f"{tg}: frame must be 'rtn', 'pnr' or 'inertial'")
        if t == "impulse" and not _vec(m.get("dv_mps")):
            err.append(f"{tg}: dv_mps needs 3 numbers")
        if t == "burn":
            if not _num(m.get("duration_s")) or float(m["duration_s"]) <= 0.0:
                err.append(f"{tg}: duration_s must be > 0")
            if not _vec(m.get("accel_mps2")):
                err.append(f"{tg}: accel_mps2 needs 3 numbers")
        if t == "pn":
            if "n" in m and (not _num(m["n"]) or float(m["n"]) <= 0.0):
                err.append(f"{tg}: n must be > 0")
            if ("start_range_km" in m) == ("t_s" in m):
                err.append(f"{tg}: give either start_range_km or t_s")


def launched_rvs(sc: dict) -> List[Tuple[str, str, int, dict]]:
    """Every RV launched in a scenario, in a stable order (the ownship first, then the SHIP objects in list order;
    within a launcher its launches in list order): (RV id, launcher id, rank in the launch, the launch). The launcher
    id is "ship" for the ownship, the object's id otherwise; malformed entries are skipped (validate() reports them)."""
    out: List[Tuple[str, str, int, dict]] = []
    owners = [("ship", sc.get("ship"))] + [(o.get("id"), o) for o in sc.get("objects", [])
                                            if isinstance(o, dict) and o.get("class") in LAUNCH_CLASSES]
    for owner, o in owners:
        if not isinstance(o, dict) or not isinstance(owner, str) or not isinstance(o.get("launches"), list):
            continue
        k = 0
        for la in o["launches"]:
            if not isinstance(la, dict) or not isinstance(la.get("n"), int) or isinstance(la.get("n"), bool):
                continue
            for j in range(max(la["n"], 0)):
                out.append((f"{owner}{RV_TAG}{k}", owner, j, la))
                k += 1
    return out


def launcher_of(kid: str) -> Optional[str]:
    """The launcher id of a launched RV's id ("ship" or an object id), None for any other id."""
    head, sep, k = kid.rpartition(RV_TAG)
    return head if sep and head and k.isdigit() else None


TARGET_SOURCES = ("truth", "track", "manual")      # RV-1: a launch's target reference (track: RV-3, manual: RV-8)


def target_ref(la: dict) -> Tuple[Optional[str], Optional[object]]:
    """The launch's target reference (RV-1): (source, id); a plain name is ("truth", the name). The id of a
    "track" source is the track number (an integer, RV-3). A malformed reference gives (None, None) or the
    partial values (validate() reports the problems)."""
    tgt = la.get("target")
    if isinstance(tgt, str):
        return "truth", tgt
    if isinstance(tgt, dict):
        tid = tgt.get("id")
        if isinstance(tid, bool) or (not isinstance(tid, str) and not isinstance(tid, int)) or \
                (isinstance(tid, str) and not tid) or (isinstance(tid, int) and tid < 0):
            tid = None
        return tgt.get("source"), tid
    return None, None


def _check_rcs_file(o: dict, tag: str, err: List[str]) -> None:
    """rcs_file (step F): a model that has a truth table in assets/truth/rcs, or "none"."""
    if "rcs_file" in o:
        ok = rt.models()
        if o["rcs_file"] != rt.NONE and o["rcs_file"] not in ok:
            err.append(f"{tag}: rcs_file must be one of {', '.join(ok + [rt.NONE])} (assets/truth/rcs/<model>_truth.npz)")


def _check_launches(o: dict, tag: str, err: List[str], duration: float, is_ship: bool) -> None:
    """The form of a launcher's launches (the targets are checked once every id is known)."""
    ls = o.get("launches", [])
    if not isinstance(ls, list):
        err.append(f"{tag}: launches must be a list")
        return
    t0 = 0.0 if is_ship or not _num(o.get("t_appear_s", 0.0)) else float(o.get("t_appear_s", 0.0))
    for i, la in enumerate(ls):
        tg = f"{tag}.launches[{i}]"
        if not isinstance(la, dict):
            err.append(f"{tg}: a dict is needed")
            continue
        if not _num(la.get("t_s")) or not (t0 <= float(la["t_s"]) <= duration):
            err.append(f"{tg}: t_s must lie in [{'0' if is_ship else 't_appear_s'}, duration]")
        n = la.get("n")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            err.append(f"{tg}: n must be an integer >= 1")
        tgt = la.get("target")
        if isinstance(tgt, str):
            if not tgt:
                err.append(f"{tg}: a target is needed ('ship', an object, a group member or a launched RV)")
        elif isinstance(tgt, dict):
            src, tid = target_ref(la)
            if sorted(tgt) != ["id", "source"] or src not in TARGET_SOURCES or tid is None or \
                    (src == "truth" and not isinstance(tid, str)) or (src == "track" and
                                                                      (not isinstance(tid, int) or isinstance(tid, bool))):
                err.append(f"{tg}: target must be a name or a reference "
                           f"{{'source': 'truth', 'id': a target name}} | {{'source': 'track', 'id': a track number}}")
            elif src == "manual":
                err.append(f"{tg}: target source 'manual' is reserved, not implemented yet (RV-8)")
        else:
            err.append(f"{tg}: a target is needed ('ship', an object, a group member or a launched RV)")
        if "block" in la:
            if not is_ship:
                err.append(f"{tg}: block is for the ownship only (an enemy ship fires from a single point)")
            elif la["block"] not in BLOCKS:
                err.append(f"{tg}: block must be one of {', '.join(BLOCKS)}")
        if "cancelled" in la and not isinstance(la["cancelled"], bool):
            err.append(f"{tg}: cancelled must be true or false")
        if "t_auth_s" in la and (not is_ship or not _num(la["t_auth_s"]) or not _num(la.get("t_s"))
                                   or not 0.0 <= float(la["t_auth_s"]) <= float(la["t_s"])):
            err.append(f"{tg}: t_auth_s (the ownship's authorisation, P2) must lie in [0, t_s]")
        bad = sorted(set(la) - {"t_s", "n", "target", "block", "cancelled", "t_auth_s"})   # (t_auth_s: user 16 Dec
                                                                                             #  2026, the preparation)   # (cancelled: DW-4 L7, a launch taken
                                                                                 #  away before it fired)
        if bad:
            err.append(f"{tg}: keys not known: {', '.join(bad)}")


def validate(sc: dict) -> List[str]:
    """Every problem of a scenario, as clear messages (empty list = valid)."""
    err: List[str] = []
    if not isinstance(sc, dict):
        return ["the scenario must be a JSON object"]
    meta = sc.get("meta")
    duration = 0.0
    if not isinstance(meta, dict):
        err.append("meta: a dict is needed (name, epoch_utc, duration_s)")
    else:
        try:
            datetime.fromisoformat(str(meta.get("epoch_utc", "")).replace("Z", "+00:00"))
        except ValueError:
            err.append("meta.epoch_utc: an ISO 8601 date is needed, e.g. 2050-01-01T00:00:00Z")
        if meta.get("duration_s") is None:            # DW-5 (F1): no end date
            duration = math.inf
        elif not _num(meta.get("duration_s")) or float(meta["duration_s"]) <= 0.0:
            err.append("meta.duration_s must be > 0 (or absent / null: no end date)")
        else:
            duration = float(meta["duration_s"])
        if "step_s" in meta and (not _num(meta["step_s"]) or float(meta["step_s"]) <= 0.0):
            err.append("meta.step_s must be > 0")
        if "seed" in meta and not isinstance(meta["seed"], int):
            err.append("meta.seed must be an integer")
        for k in ("nav_errors", "log_nav"):
            if k in meta and not isinstance(meta[k], bool):
                err.append(f"meta.{k} must be true or false")
        for k, b in (("sun_type", "sun"), ("earth_type", "earth")):
            if k in meta and meta[k] not in sky_types(b):
                err.append(f"meta.{k} must be one of {', '.join(sky_types(b))} ([sky.tb_k])")
    body = sc.get("central_body", "earth")
    if not bodies():
        err.append(f"[sim.bodies] missing from {P.path}: the central bodies (mu, J2, radii) are needed")
    elif body not in bodies():
        err.append(f"central_body '{body}' unknown ({', '.join(bodies())}, from [sim.bodies])")
    ship = sc.get("ship")
    if not isinstance(ship, dict):
        err.append("ship: a dict with an orbit is needed")
    else:
        _check_orbit(ship.get("orbit"), "ship.orbit", err, relative_ok=False)
        _check_manoeuvres(ship.get("manoeuvres", []), "ship", err, duration)
        _check_launches(ship, "ship", err, duration, is_ship=True)
        if "cells" in ship:                     # the launch cells' inventory
            n_err = len(err)
            cells.check(ship["cells"], "ship.cells", err)
            if len(err) == n_err:               # only a well-formed inventory can be consumed
                inv = cells.build(ship["cells"])
                ls = ship.get("launches", [])
                if isinstance(ls, list) and all(isinstance(la, dict) and _num(la.get("t_s")) for la in ls):
                    for k, la in sorted(enumerate(ls), key=lambda p: float(p[1]["t_s"])):
                        if not isinstance(la, dict) or la.get("cancelled"):
                            continue
                        n = la.get("n", 1)
                        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                            continue            # _check_launches already reports the invalid n
                        left = cells.rounds_left(inv)
                        taken = cells.consume(inv, n)
                        if len(taken) < n:
                            err.append(f"ship.launches[{k}]: VLS: {left} round(s) left, {n} asked")
        name = ship.get("name", DEFAULT_SHIP_NAME)
        if not isinstance(name, str) or not name.strip():
            err.append("ship: its name must be a non-empty text")
    ids = set()
    classes = set(rm.TARGETS)
    jams = set(jammer_classes())
    for i, o in enumerate(sc.get("objects", [])):
        tag = f"objects[{i}]" + (f" ({o.get('id')})" if isinstance(o, dict) and o.get("id") else "")
        if not isinstance(o, dict):
            err.append(f"{tag}: a dict is needed")
            continue
        oid = o.get("id")
        if not isinstance(oid, str) or not oid:
            err.append(f"{tag}: an id (text) is needed")
        elif oid in ids:
            err.append(f"{tag}: id '{oid}' used twice")
        elif "/" in oid:
            err.append(f"{tag}: id '{oid}' may not contain '/' (reserved for the launched RVs)")
        ids.add(oid)
        if isinstance(ship, dict) and oid == ship_name(sc):
            err.append(f"{tag}: id '{oid}' is the ship's name")
        if o.get("class") not in classes:
            err.append(f"{tag}: class must be one of {', '.join(sorted(classes))}")
        if o.get("identity", DEFAULT_IDENTITY) not in IDENTITIES:
            err.append(f"{tag}: identity must be one of {', '.join(IDENTITIES)}")
        if "overrides" in o:
            bad = [k for k in o["overrides"] if k not in rm.SECTOR_TARGET_KEYS + ("v_close_max_mps",)]
            if bad:
                err.append(f"{tag}: overrides not known: {', '.join(bad)}")
        if "rcs_offset_db" in o and not _num(o["rcs_offset_db"]):
            err.append(f"{tag}: rcs_offset_db must be a number (dB)")
        _check_rcs_file(o, tag, err)
        if "jammer" in o and o["jammer"] not in jams:
            err.append(f"{tag}: jammer must be one of {', '.join(sorted(jams))}")
        if not _num(o.get("t_appear_s", 0.0)) or not (0.0 <= float(o.get("t_appear_s", 0.0)) <= max(duration, 0.0)):
            err.append(f"{tag}: t_appear_s must lie in [0, duration]")
        _check_orbit(o.get("state"), f"{tag}.state", err, relative_ok=True)
        _check_manoeuvres(o.get("manoeuvres", []), tag, err, duration)
        if "launches" in o:
            if o.get("class") not in LAUNCH_CLASSES:
                err.append(f"{tag}: only the classes {', '.join(LAUNCH_CLASSES)} launch RVs (launches)")
            else:
                _check_launches(o, tag, err, duration, is_ship=False)
        if "attitude" in o and o.get("class") not in att.FLYING_CLASSES:
            err.append(f"{tag}: only the classes {', '.join(att.FLYING_CLASSES)} fly waypoints (attitude)")
    for i, g in enumerate(sc.get("groups", [])):
        tag = f"groups[{i}]" + (f" ({g.get('id')})" if isinstance(g, dict) and g.get("id") else "")
        if not isinstance(g, dict):
            err.append(f"{tag}: a dict is needed")
            continue
        if not isinstance(g.get("id"), str) or g["id"] in ids or (isinstance(ship, dict) and g.get("id") == ship_name(sc)):
            err.append(f"{tag}: a unique id is needed (not the ship's name either)")
        elif "/" in g["id"]:
            err.append(f"{tag}: id '{g['id']}' may not contain '/' (reserved for the launched RVs)")
        ids.add(g.get("id"))
        if g.get("class") not in classes:
            err.append(f"{tag}: class must be one of {', '.join(sorted(classes))}")
        if g.get("identity", DEFAULT_IDENTITY) not in IDENTITIES:
            err.append(f"{tag}: identity must be one of {', '.join(IDENTITIES)}")
        if not isinstance(g.get("n"), int) or g["n"] < 1:
            err.append(f"{tag}: n must be an integer >= 1")
        if g.get("around") not in {o.get("id") for o in sc.get("objects", []) if isinstance(o, dict)} | {"ship"}:
            err.append(f"{tag}: around must name an object of 'objects' or 'ship'")
        if "rcs_offset_db" in g and not _num(g["rcs_offset_db"]):
            err.append(f"{tag}: rcs_offset_db must be a number (dB)")
        _check_rcs_file(g, tag, err)
        for k in ("pos_sigma_m", "vel_sigma_mps"):
            if not _num(g.get(k, 0.0)) or float(g.get(k, 0.0)) < 0.0:
                err.append(f"{tag}: {k} must be >= 0")
        _check_manoeuvres(g.get("manoeuvres", []), tag, err, duration)
    # the guidance targets, once every id is known: the ship, an object, a group member or a launched RV (user,
    # 14 December 2026: as the launches, E1-4), not the row itself nor its own RVs; an RV of the same side allowed
    members = {f"{g['id']}#{k}" for g in sc.get("groups", []) if isinstance(g, dict) and isinstance(g.get("id"), str)
               and isinstance(g.get("n"), int) for k in range(g["n"])}
    targets = {"ship"} | {o.get("id") for o in sc.get("objects", []) if isinstance(o, dict)} | members
    rvs = {kid for kid, _o, _j, _la in launched_rvs(sc)}
    if isinstance(ship, dict):
        for mn in ship.get("manoeuvres", []):
            if isinstance(mn, dict) and mn.get("type") == "pn":
                tgt = mn.get("target", "ship")
                if not isinstance(tgt, str) or tgt not in (targets | rvs) - {"ship"} or launcher_of(tgt) == "ship":
                    err.append("ship: pn target must be an object, a group member '<group>#<k>' or a launched RV "
                               "'<launcher>/RV#<k>' (not the ship nor one of its own RVs)")
    for kind in ("objects", "groups"):
        for i, o in enumerate(sc.get(kind, [])):
            if not isinstance(o, dict):
                continue
            for mn in o.get("manoeuvres", []):
                if isinstance(mn, dict) and mn.get("type") == "pn" and "target" in mn:
                    tgt = mn["target"]
                    own = {o.get("id")} if kind == "objects" else {f"{o.get('id')}#{k}" for k in range(o.get("n", 0))
                                                                  if isinstance(o.get("n"), int)}
                    if not isinstance(tgt, str) or tgt not in targets | rvs or (launcher_of(tgt) or tgt) in own:
                        err.append(f"{kind}[{i}] ({o.get('id')}): pn target must be 'ship', an object, a group "
                                   f"member '<group>#<k>' or a launched RV '<launcher>/RV#<k>' other than itself and "
                                   f"its own RVs")
    # the launch targets: any row of the run (the ship, an object, a group member, a launched RV) except the
    # launcher itself and its own RVs (user, 6 December 2026: no other limit)
    launchers = [("ship", "ship", ship)] + [(f"objects[{i}] ({o.get('id')})", o.get("id"), o)
                                            for i, o in enumerate(sc.get("objects", []))
                                            if isinstance(o, dict) and o.get("class") in LAUNCH_CLASSES]
    for tag, owner, o in launchers:
        if not isinstance(o, dict) or not isinstance(o.get("launches"), list):
            continue
        for i, la in enumerate(o["launches"]):
            if not isinstance(la, dict):
                continue
            src, tgt = target_ref(la)
            if src != "truth" or not tgt:               # a malformed / reserved reference: _check_launches reports
                continue
            if tgt == owner or launcher_of(tgt) == owner:
                err.append(f"{tag}.launches[{i}]: target '{tgt}' is the launcher itself or one of its own RVs")
            elif tgt not in targets | rvs:
                err.append(f"{tag}.launches[{i}]: target '{tgt}' unknown ('ship', an object, a group member "
                           f"'<group>#<k>' or a launched RV '<launcher>/RV#<k>')")
    # waypoint attitudes, once every id is known (a target must exist at the waypoint's time)
    appear = {o["id"]: float(o.get("t_appear_s", 0.0)) for o in sc.get("objects", [])
              if isinstance(o, dict) and isinstance(o.get("id"), str) and _num(o.get("t_appear_s", 0.0))}
    # a launched RV too (user, 14 December 2026, as the pn targets): it appears at its launch time plus its salvo
    # delay (truth/propagate.py _rv_row); never one of the body's own RVs
    rv_appear = {kid: float(la["t_s"]) + kl.salvo_offset_s(j) for kid, _o, j, la in launched_rvs(sc)
                 if _num(la.get("t_s"))}

    def aimed(self_id) -> Dict[str, float]:
        return {k: t for k, t in rv_appear.items() if launcher_of(k) != self_id}
    if isinstance(ship, dict) and "attitude" in ship:
        att.validate(ship["attitude"], "ship.attitude", err, duration, dict(appear, **aimed("ship")), "ship")
    for i, o in enumerate(sc.get("objects", [])):
        if isinstance(o, dict) and "attitude" in o and o.get("class") in att.FLYING_CLASSES:
            att.validate(o["attitude"], f"objects[{i}] ({o.get('id')}).attitude", err, duration,
                         dict(appear, ship=0.0, **aimed(o.get("id"))), o.get("id"), o.get("class", ""))
    return err


def normalise(sc: dict) -> dict:
    """A copy with the defaults filled (step, seed, body, attitude, appearance times, frames, PN constant)."""
    s = copy.deepcopy(sc)
    s["format_version"] = FORMAT_VERSION
    m = s["meta"]
    m.setdefault("name", "scenario")
    m.setdefault("step_s", float(P.get("sim.step_s")))
    m.setdefault("seed", 1)
    m.setdefault("nav_errors", False)
    m.setdefault("log_nav", False)
    m.setdefault("sun_type", "sun")
    m.setdefault("earth_type", "earth")
    s.setdefault("central_body", "earth")
    s["ship"].setdefault("name", DEFAULT_SHIP_NAME)
    s["ship"].setdefault("attitude", copy.deepcopy(att.DEFAULT_SHIP))
    att.normalise(s["ship"]["attitude"])
    s["ship"].setdefault("manoeuvres", [])
    for la in s["ship"].setdefault("launches", []):
        la.setdefault("block", "auto")
    normalise_body(s["ship"], ship=True)
    for o in s.setdefault("objects", []):
        normalise_body(o)
    for g in s.setdefault("groups", []):
        normalise_body(g, group=True)
    return s


def normalise_body(o: dict, ship: bool = False, group: bool = False) -> dict:
    """The defaults of one body of a scenario, in place (normalise; DW-1: an object or a group added during the
    play, truth/live_events.py): appearance time, identity, overrides, manoeuvres' frames and PN constant, relative
    state's frame, a group's spreads."""
    if not ship:
        o.setdefault("t_appear_s", 0.0)
        o.setdefault("identity", DEFAULT_IDENTITY)
        o.setdefault("overrides", {})
        o.setdefault("manoeuvres", [])
        if o.get("class") in LAUNCH_CLASSES:
            o.setdefault("launches", [])
        if "attitude" in o:
            att.normalise(o["attitude"])
    for mn in o["manoeuvres"]:
        if mn["type"] in ("impulse", "burn"):
            mn.setdefault("frame", "rtn")
        if mn["type"] == "pn":
            mn.setdefault("n", float(P.get("sim.pn_n")))
    st = o.get("state")
    if isinstance(st, dict) and st.get("type") == "relative":
        st.setdefault("frame", "ship")
        st.setdefault("v_transverse_mps", [0.0, 0.0])
    if group:
        o.setdefault("pos_sigma_m", 0.0)
        o.setdefault("vel_sigma_mps", 0.0)
    return o


def ship_name(sc: dict) -> str:
    """The ship's name in the views (DEFAULT_SHIP_NAME when not given)."""
    return (sc.get("ship") or {}).get("name") or DEFAULT_SHIP_NAME


def identity_of(sc: dict, oid: str, group: Optional[str] = None) -> str:
    """The identity of an object of the run (a group's member: its group's; a launched RV: its launcher's, "friendly"
    for the ownship's), the default when not given."""
    owner = None if group else launcher_of(oid)
    if owner == "ship":
        return "friendly"
    if owner is not None:
        oid = owner
    for o in sc.get("groups", []) if group else sc.get("objects", []):
        if o.get("id") == (group or oid):
            return o.get("identity", DEFAULT_IDENTITY)
    return DEFAULT_IDENTITY


class ScenarioError(ValueError):
    pass


def load(path: str) -> dict:
    """Read, validate and normalise a scenario; ScenarioError lists every problem. The mission path is made absolute."""
    try:
        with open(path, encoding="utf-8") as fh:
            sc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ScenarioError(f"{path}: {exc}") from None
    if isinstance(sc, dict) and isinstance(sc.get("mission"), dict) and isinstance(sc.get("scenario"), dict):
        sc = sc["scenario"]                   # the work file (sim/document.py, user 11 November 2026): its scenario
    err = validate(sc)
    if err:
        raise ScenarioError(f"{path}:\n  " + "\n  ".join(err))
    s = normalise(sc)
    if s.get("mission"):
        s["mission"] = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(path)), s["mission"]))
    return s


def save(sc: dict, path: str) -> None:
    """Write a scenario (validated first)."""
    err = validate(sc)
    if err:
        raise ScenarioError("\n  ".join(err))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(sc, fh, indent=1, ensure_ascii=False)


def duration(sc: dict) -> float:
    """The scenario's end date (s); math.inf when it has none (DW-5, F1: meta.duration_s absent or null)."""
    d = sc["meta"].get("duration_s")
    return math.inf if d is None else float(d)


def endless(sc: dict) -> bool:
    """The scenario has no end date (DW-5, F1)."""
    return sc["meta"].get("duration_s") is None


def epoch(sc: dict) -> datetime:
    return datetime.fromisoformat(sc["meta"]["epoch_utc"].replace("Z", "+00:00"))


def rename_refs(sc: dict, old: str, new: str, group: bool = False) -> None:
    """An object (or a group, its members "<group>#<k>") renamed old -> new: the attitude targets, the guidance
    targets and the groups' "around" that named it follow (user, 8 November 2026); so do the launch targets, a
    renamed SHIP's launched RVs "<old>/RV#<k>" included (phase 6)."""
    def ren(x):
        if not isinstance(x, str):
            return x
        if not group:
            if launcher_of(x) == old:
                return new + x[len(old):]
            return new if x == old else x
        head, sep, k = x.partition("#")
        return f"{new}#{k}" if sep and head == old else x
    for o in [sc.get("ship") or {}] + list(sc.get("objects", [])) + list(sc.get("groups", [])):
        if not isinstance(o, dict):
            continue
        for w in o.get("attitude") or []:
            a = w.get("attitude") if isinstance(w, dict) else None
            if isinstance(a, dict) and a.get("type") == "target":
                a["id"] = ren(a.get("id"))
        for m in list(o.get("manoeuvres", [])) + list(o.get("launches", []) if isinstance(o.get("launches"), list) else []):
            if isinstance(m, dict) and "target" in m:
                if isinstance(m["target"], dict):       # RV-1: a target reference, the truth id follows a rename
                    tid = m["target"].get("id")
                    if m["target"].get("source") == "truth" and isinstance(tid, str):
                        m["target"]["id"] = ren(tid)
                else:
                    m["target"] = ren(m["target"])
        if not group and "around" in o:
            o["around"] = ren(o["around"])


def object_ids(sc: dict) -> Tuple[str, ...]:
    return tuple(o["id"] for o in sc.get("objects", [])) + tuple(g["id"] for g in sc.get("groups", []))
