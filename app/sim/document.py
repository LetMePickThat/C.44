#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOCUMENT -- the single mission file (roadmap phase 6, merge of the mission preparation and the scenario, step A;
framing validated by the user on 29 October 2026): one JSON with two sections,

  {"format_version": 1,
   "mission":  {"global": {...}, "sectors": [...],           the mission preparation (infra/mission.py), as the
                "t_nav_s": instant of the scenario giving       optimiser reads it
                the navigation (default 0, step B)}
   "scenario": {"meta": ..., "central_body": ..., "ship": ..., "objects": [...], "groups": [...]}
                                                              the world (truth/scenario.py), optional: a mission alone
                                                              stays possible (static analysis)}

The scenario section has no "mission" key (the mission is the other section). The former files still open and are
converted (A2): a mission file alone (JSON or CSV: no scenario) and a scenario file (the mission file it names is read
and embedded; none named: an empty mission). Saving always writes the single format.

Step B (B1): with a scenario, the mission's navigation (attitude, orbit, central body) and sky are those of the
scenario's ship at t_nav_s (mission_for_calc); without one, the navigation typed in the mission stays.

THE WORK FILE (user, 11 November 2026: "one working file" for the Scenario Editor, the mission preparation and, once
merged, the real-time player): this document, with two optional sections the mission preparation computes,
  "results": every exact calculation kept, {"kept": [...]} oldest first (5.7 F1, gui/kept_results; each with the
             signature of the mission it was computed for),
  "profile": the mission along the flight plan (and its fingerprint).
Each tool writes only its own sections (save_sections: the file read again, the other sections kept as they are on
disk): the Scenario Editor the scenario, the mission preparation the mission, its results and profile (and the
scenario only when it imported a new one). The interim format of 11 November 2026 (a mission file with a
"flight_plan" section) is read and converted.
"""
from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field
from typing import List, Optional

from infra import mission as cm

from truth import scenario as scn
from infra.paths import CACHE_DIR

FORMAT_VERSION = 1
EXTRA_SECTIONS = ("results", "profile", "mission_plans")   # computed by the mission preparation (optional)


class DocumentError(ValueError):
    """A file that is neither a mission file, nor a scenario, nor a valid document (the message says why)."""


@dataclass
class Document:
    """A mission (always) and its scenario (None: a mission alone); notes: what the reading converted."""
    mission: dict
    scenario: Optional[dict] = None
    notes: List[str] = field(default_factory=list)
    extras: dict = field(default_factory=dict)       # EXTRA_SECTIONS read from the file


def kind(data: object) -> str:
    """"document", "mission" or "scenario" for the JSON read from a file, "" when none of them."""
    if not isinstance(data, dict):
        return ""
    # a normalised scenario carries its own format_version (truth/scenario.py): a document is known by its mission
    # section, or a format_version without the scenario's "meta"
    if isinstance(data.get("mission"), dict) or ("format_version" in data and "meta" not in data):
        return "document"
    if "meta" in data:
        return "scenario"
    if "sectors" in data or "global" in data:
        return "mission"
    return ""


def load(path: str) -> Document:
    """Read a document, or a former mission file (JSON / CSV) or scenario file, converted (A2)."""
    if path.lower().endswith(".csv"):
        return Document(cm.load_mission(path), None, [f"{os.path.basename(path)}: mission (CSV), no scenario"])
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise DocumentError(f"{path}: {exc}") from None
    k = kind(data)
    name = os.path.basename(path)
    if k == "mission" and isinstance(data.get("flight_plan"), dict):     # the interim format of 11 November 2026
        mission = {kk: vv for kk, vv in data.items() if kk not in ("flight_plan", "scenario_link") + EXTRA_SECTIONS}
        mission.setdefault("global", dict(cm.GLOBAL_DEFAULTS))
        mission.setdefault("sectors", [])
        cm.normalise_tracking(mission)                           # 6.4-DI: former AT brackets -> peak of tracks
        mission["t_nav_s"] = float((data.get("scenario_link") or {}).get("t_s", 0.0))
        sc = data["flight_plan"].get("scenario")
        return Document(mission, None if sc is None else _scenario(sc, path),
                        [f"{name}: mission with its flight plan, converted to the work file"],
                        {kk: data[kk] for kk in EXTRA_SECTIONS if kk in data})
    if k == "mission":
        return Document(cm.load_mission(path), None, [f"{name}: mission file, no scenario"])
    if k == "scenario":
        sc = _scenario(data, path)
        ref = sc.pop("mission", None)
        if not ref:
            return Document(cm.empty_mission(), sc, [f"{name}: scenario naming no mission file: empty mission"])
        try:
            mission = cm.load_mission(ref)
        except (OSError, ValueError) as exc:
            raise DocumentError(f"{path}: its mission file {ref}: {exc}") from None
        return Document(mission, sc, [f"{name}: scenario, its mission file {os.path.basename(ref)} embedded"])
    if k == "document":
        version = data.get("format_version", FORMAT_VERSION)
        if version != FORMAT_VERSION:
            raise DocumentError(f"{path}: format_version {version} (this tool reads {FORMAT_VERSION})")
        if not isinstance(data.get("mission"), dict):
            raise DocumentError(f"{path}: no \"mission\" section")
        mission = copy.deepcopy(data["mission"])
        mission.setdefault("global", dict(cm.GLOBAL_DEFAULTS))
        mission.setdefault("sectors", [])
        cm.normalise_tracking(mission)                           # 6.4-DI: former AT brackets -> peak of tracks
        sc = data.get("scenario")
        return Document(mission, None if sc is None else _scenario(sc, path), [],
                        {kk: data[kk] for kk in EXTRA_SECTIONS if kk in data})
    raise DocumentError(f"{path}: neither a mission file, nor a scenario, nor a document")


def _scenario(data: dict, path: str) -> dict:
    """The scenario section validated and normalised (its mission path, if any, made absolute)."""
    err = scn.validate(data)
    if err:
        raise DocumentError(f"{path}: scenario:\n  " + "\n  ".join(err))
    s = scn.normalise(data)
    if s.get("mission"):
        s["mission"] = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(path)), s["mission"]))
    return s


# ----------------------------------------------------------------------------- B: the navigation drawn from the scenario
def t_nav(doc: Document) -> float:
    """B1 (user, 29 October 2026): the instant of the scenario (s from its epoch) whose ship gives the mission's
    navigation: the mission's "t_nav_s", 0 (the scenario's start) by default."""
    return float(doc.mission.get("t_nav_s", 0.0))


def mission_for_calc(doc: Document) -> tuple:
    """(mission, alerts) the optimiser computes: with a scenario, the mission with the navigation (attitude, orbit,
    central body) and the sky of the scenario's ship at t_nav_s (sim/engine.mission_at: the scenario propagated up to
    that instant); without one, the mission as it is (its navigation typed by hand)."""
    if doc.scenario is None:
        return {k: v for k, v in doc.mission.items() if k != "t_nav_s"}, []
    from truth import engine, propagate                       # late: the propagation only when a scenario is there
    t = t_nav(doc)
    dur = propagate.scn.duration(doc.scenario)     # (DW-5: math.inf without an end date)
    if not 0.0 <= t <= dur:
        raise DocumentError(f"t_nav_s = {t:g} s outside the scenario (0 to {dur:g} s)")
    short = copy.deepcopy(doc.scenario)
    short["meta"]["duration_s"] = max(t, float(short["meta"]["step_s"]))
    mission = {k: v for k, v in doc.mission.items() if k != "t_nav_s"}
    return engine.mission_at(doc.scenario, propagate.propagate(short), t, mission=mission)


def to_json(doc: Document, check: bool = True) -> dict:
    """The JSON of a document (the scenario section validated unless check is False, without a "mission" key)."""
    out = {"format_version": FORMAT_VERSION, "mission": cm.strip_derived(doc.mission)}   # (6.4-DI: no derived bracket)
    if doc.scenario is not None:
        sc = {k: v for k, v in doc.scenario.items() if k != "mission"}
        err = scn.validate(sc) if check else []
        if err:
            raise DocumentError("scenario:\n  " + "\n  ".join(err))
        out["scenario"] = sc
    for k in EXTRA_SECTIONS:
        if doc.extras.get(k) is not None:
            out[k] = doc.extras[k]
    return out


def save(path: str, doc: Document, check: bool = True) -> None:
    """Write a document in the single format (check False: a scenario with problems written as it is)."""
    data = to_json(doc, check)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)


def save_sections(path: str, sections: dict, check: bool = True, source: Optional[str] = None) -> None:
    """Write some sections of the work file, the others kept as they are on disk (each tool its own: the Scenario
    Editor {"scenario": ...}, the mission preparation {"mission": ..., "results": ..., "profile": ...}; a section set
    to None is removed). A file that is not yet a document (a former mission or scenario file, or none) is replaced
    by the document of what it holds plus these sections. source (a "save as", user 16 December 2026, E1-E2): the
    file the tool had open; written to another path, the mission of the source goes with the sections when they
    carry none (its computed sections, results / profile / mission plans, do not)."""
    if source and "mission" not in sections and os.path.exists(source) and \
            os.path.normcase(os.path.abspath(source)) != os.path.normcase(os.path.abspath(path)):
        try:
            sections = dict(sections, mission=load(source).mission)
        except (OSError, ValueError, DocumentError):
            pass                                                 # (an unreadable source: as without one)
    base = {"format_version": FORMAT_VERSION}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if kind(data) == "document":
                base = data
            else:
                base = to_json(load(path), check=False)
        except (OSError, ValueError, DocumentError):
            base = {"format_version": FORMAT_VERSION}
    for k, v in sections.items():
        if v is None:
            base.pop(k, None)
            continue
        if k == "mission":
            v = cm.strip_derived(v)                              # 6.4-DI: the derived peak bracket is never saved
        if k == "scenario":
            v = {kk: vv for kk, vv in v.items() if kk != "mission"}
            err = scn.validate(v) if check else []
            if err:
                raise DocumentError("scenario:\n  " + "\n  ".join(err))
        base[k] = v
    base.setdefault("mission", {"global": dict(cm.GLOBAL_DEFAULTS), "sectors": []})
    base["format_version"] = FORMAT_VERSION
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(base, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def read_section(path: str, name: str):
    """One section of the work file as it is on disk (None when absent or unreadable)."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if kind(data) == "document":
        return data.get(name)
    try:
        doc = load(path)
    except DocumentError:
        return None
    return {"mission": doc.mission, "scenario": doc.scenario}.get(name, doc.extras.get(name))


# ----------------------------------------------------------------------------- the mission as the preparation holds it
# (moved here from ui/gui/ on 6 December 2026, step 6.4-1 e: the radar run (sim/radar_run.py) must see the mission, its
# signature and its flight plan's run exactly as the mission preparation does, without the interface)
LINK_KEY = "scenario_link"                       # {"t_s": the mission's instant}
FLIGHT_PLAN_KEY = "flight_plan"                  # {"scenario": the scenario, "source": its file}
RESULTS_KEY, PROFILE_KEY, MISSION_PLANS_KEY = EXTRA_SECTIONS   # kept calculations, profile, mission plans
# (mission plans: every plan computed beforehand, sim/mission_plans.py, user 11 December 2026)
DERIVED_KEYS = (RESULTS_KEY, PROFILE_KEY, MISSION_PLANS_KEY)   # what a calculation never reads
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(CACHE_DIR, "sim", "flight_plans")   # the runs of the copied flight plans (recomputed if gone)


def working_mission(doc: Document, path: str) -> dict:
    """The mission as the mission preparation holds it once the work file at path is open: the mission section
    (t_nav_s turned into the link's instant), its flight plan (the scenario, its source the file's name) and the
    computed sections (results, profile)."""
    mission = dict(doc.mission)
    t = float(mission.pop("t_nav_s", 0.0) or 0.0)
    if doc.scenario is not None:
        mission[FLIGHT_PLAN_KEY] = {"scenario": doc.scenario, "source": os.path.basename(path)}
        mission[LINK_KEY] = {"t_s": t}
    for k, v in doc.extras.items():
        mission[k] = v
    return mission


def mission_signature(mission: dict) -> str:
    """The mission as a calculation reads it (the stored results and profile left out), the type of plan asked
    (global "planner": REFERENCE / RULES STANDARD / RULES LIGHT) left out too (user, 11 December 2026: a calculation just
    made stayed "stale" against the mission edited, which has no planner; the type is in the result, planner.kind)."""
    import hashlib
    core = {k: v for k, v in mission.items() if k not in DERIVED_KEYS}
    if isinstance(core.get("global"), dict) and "planner" in core["global"]:
        core = dict(core, **{"global": {k: v for k, v in core["global"].items() if k != "planner"}})
    # (user, 11 December 2026: a plan computed in the mission preparation refused by the Player, "the mission changed":
    # the link held the path of the scenario file in memory, not in the work file read back; a path is where a file
    # is, not what a calculation reads: left out, only the instant kept)
    if isinstance(core.get(LINK_KEY), dict) and "path" in core[LINK_KEY]:
        core = dict(core, **{LINK_KEY: {k: v for k, v in core[LINK_KEY].items() if k != "path"}})
    return hashlib.sha1(json.dumps(core, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def kept_entries(section) -> List[dict]:
    """The exact calculations kept in a "results" section, oldest first (the former single-calculation format
    included): the rule of gui/kept_results.entries."""
    def valid(e) -> bool:
        return isinstance(e, dict) and isinstance(e.get("exact"), dict)
    if not isinstance(section, dict):
        return []
    if "kept" in section:
        return [e for e in (section.get("kept") or []) if valid(e)]
    return [section] if valid(section) else []


def flight_plan_path(sc: dict) -> str:
    """One file per mission (user, 11 November 2026): the mission keeps a COPY of its flight plan (the scenario); its
    run is a cache, recomputed when missing: the copy is written once into CACHE_DIR under a fingerprint of the
    scenario and of the parameter file, and its run computed next to it (the Scenario Editor's sim.run, unchanged)."""
    import hashlib
    from truth import engine
    key = hashlib.sha1((json.dumps(sc, sort_keys=True, default=str) + "|" + engine.params_hash())
                       .encode("utf-8")).hexdigest()[:16]
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"flight_plan_{key}.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(sc, fh, indent=1, ensure_ascii=False)
    return path


class NotPlayable(ValueError):
    """A work file the radar cannot play, with the reason."""


def playable(path: str):
    """(scenario, mission, verdict state) of a work file the radar can play (moved from the Player, user 10 December
    2026): a scenario and its mission; NotPlayable with the reason else. The state: the worst verdict of its current
    mission plans ("OK" or not: the caller's question), NO_PLANS when it has none (it is then played with RULES LIGHT
    re-planning online and the Player says so: user, 11 December 2026, Mission_plans_specification.md decision 6)."""
    try:
        doc = load(path)
    except DocumentError as exc:
        raise NotPlayable(str(exc)) from None
    if doc.scenario is None:
        raise NotPlayable("no scenario in this file: prepare its scenario first")
    try:
        mission = working_mission(doc, path)
    except (KeyError, TypeError, ValueError) as exc:
        raise NotPlayable(f"the mission of this file cannot be read with its scenario ({exc})") from None
    from . import mission_plans as mps
    s = mps.current(mission, path)
    return doc.scenario, mission, (NO_PLANS if s is None else mps.worst_verdict(s))


NO_PLANS = "NO PLANS"                            # playable: no current mission plans (played with RULES LIGHT online)
