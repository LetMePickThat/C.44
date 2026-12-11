#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RULE-BASED PLANNER -- the switch and the rules that replace the exact optimiser's combinatorial searches
(Documentation/Rule_planner_specification.md, user 10 December 2026).

The planner is the exact chain itself (core/optimizer.run: the physics, layer A, and the management rules, layer B,
unchanged; the result in the exact's format) with its searches (layer C) replaced by the rules below when the mission
asks for it (global "planner" = "RULES"; plan() sets it):
  P2  frequency: one centre (a rank among the exact's quiet centres; an encumbered spectrum: the coarse centres at the
      first spacing of the rule), the same rank for Ku; beam spacing: the few spacings of tool.rules.spacings_hpbw
      (3 instead of the exact's 8 per centre), the best kept by the exact's ranking; catalogue: the narrowest bandwidth meeting the resolution, the TX modes of
      tool.rules.tx_modes (the per-bin choice of pulse and pulses stays the exact's inversion of the criterion over
      that catalogue: a lookup, not a search); the global loop without the mission-level choice of plans;
  P3  allocation: progressive filling in closed form (core/allocation.solve_greedy) in place of the linear
      programmes; one re-planning of a degraded volume at most.
Every rule's parameter is in [tool.rules] (status D: Claude's MVP proposal, to confirm by the user after P5).

LIGHT (section 8 of the specification, user 11 December 2026): the same chain with NO search at all (global "planner"
= "LIGHT"; every sector also marked "_light"): one frequency (the rule's centre, its fall-backs to the other quiet
centres dropped), one beam spacing per range class (fixed_modes), a constructed catalogue ([tool.light]: a few N, two
pulses, two bandwidths, single beam and one partition, no extra Doppler weighting), one global pass, no re-planning.
The play stays exact at the RF level: only the plan is lightened.
"""
from __future__ import annotations

import contextvars
import copy
import json
import os
import time
from contextlib import contextmanager
from typing import Optional

from core.infra.params import P

_T = "tool.rules."
# (P5 ablation: RADAR_RULES_SET = '{"name": value, ...}' overrides [tool.rules] for this process and the workers it
# spawns, which inherit the environment; never set in normal use)
_SET = json.loads(os.environ.get("RADAR_RULES_SET") or "{}")


def _get(name: str):
    return _SET[name] if name in _SET else P.get(_T + name)


FREQ_CENTRE_RANK = int(_get("freq_centre_rank"))
SPACINGS = tuple(float(x) for x in _get("spacings_hpbw"))
TX_MODES = tuple(_get("tx_modes"))
NARROWEST_BW = bool(_get("narrowest_bandwidth"))
GLOBAL_PASSES = int(_get("global_passes"))
CONFIRM_REPLANS = int(_get("confirm_replans"))
GREEDY = bool(_get("greedy_allocation"))
HOT_SKY_RISE_DB = float(_get("hot_sky_rise_db"))
FIXED_MODES = bool(_get("fixed_modes"))
FIXED_CLASSES_KM = tuple(float(x) for x in _get("fixed_modes_classes_km"))
FIXED_SPACINGS = tuple(float(x) for x in _get("fixed_modes_spacings_hpbw"))

_L = "tool.light."
LIGHT_N = tuple(int(x) for x in P.get(_L + "n_pulses"))
LIGHT_BANDWIDTHS = int(P.get(_L + "bandwidths"))
LIGHT_PARTITION_BEAMS = int(P.get(_L + "partition_beams"))
LIGHT_SHORT_RATIO = float(P.get(_L + "pulse_short_ratio"))
LIGHT_GLOBAL_PASSES = int(P.get(_L + "global_passes"))
LIGHT_CONFIRM_REPLANS = int(P.get(_L + "confirm_replans"))
LIGHT_REUSE_CORRECTIONS = int(P.get(_L + "reuse_corrections"))
if LIGHT_REUSE_CORRECTIONS < 0 or LIGHT_BANDWIDTHS < 1 or not LIGHT_N or LIGHT_GLOBAL_PASSES < 1 or LIGHT_CONFIRM_REPLANS < 0 \
        or not 0.0 < LIGHT_SHORT_RATIO <= 1.0 or LIGHT_PARTITION_BEAMS not in (0, 2, 4):
    raise ValueError(f"{P.path}: [tool.light] out of range")

RULES, EXACT, LIGHT = "RULES", "EXACT", "LIGHT"
SECTOR_KEY = "_rules"            # set on every sector of a RULES run (the sector plans may run in other processes)
LIGHT_KEY = "_light"             # set besides it on every sector of a LIGHT run

_ACTIVE = contextvars.ContextVar("rules_active", default=False)
_LIGHT = contextvars.ContextVar("light_active", default=False)


def kind_of(mission: dict) -> str:
    """The planner the mission asks for: EXACT, RULES or LIGHT."""
    k = str((mission.get("global") or {}).get("planner", EXACT)).upper()
    return k if k in (RULES, LIGHT) else EXACT


def is_rules(mission: dict) -> bool:
    """The mission asks for the rule-based chain (RULES, or LIGHT which is RULES without any search)."""
    return kind_of(mission) in (RULES, LIGHT)


def is_light(mission: dict) -> bool:
    return kind_of(mission) == LIGHT


def active() -> bool:
    """A RULES (or LIGHT) run is going on in this thread (the allocation reads it)."""
    return _ACTIVE.get()


def light_active() -> bool:
    """A LIGHT run is going on in this thread."""
    return _LIGHT.get()


@contextmanager
def running(on: bool, light: bool = False):
    tok, tok_l = _ACTIVE.set(bool(on)), _LIGHT.set(bool(on and light))
    try:
        yield
    finally:
        _LIGHT.reset(tok_l)
        _ACTIVE.reset(tok)


def global_passes() -> int:
    return LIGHT_GLOBAL_PASSES if light_active() else GLOBAL_PASSES


def confirm_replans() -> int:
    return LIGHT_CONFIRM_REPLANS if light_active() else CONFIRM_REPLANS


def mark(mission: dict, light: bool = False) -> dict:
    """The mission with every sector marked for the rules (a copy; the mission itself untouched)."""
    extra = {SECTOR_KEY: True, **({LIGHT_KEY: True} if light else {})}
    return dict(mission, sectors=[dict(s, **extra) for s in mission.get("sectors", [])])


def sector_on(sec: dict) -> bool:
    return bool(sec.get(SECTOR_KEY))


def sector_light(sec: dict) -> bool:
    return bool(sec.get(LIGHT_KEY))


def spacings_for(sec: dict) -> tuple:
    """P2: the beam spacings a volume's plan evaluates (the first one at the frequency's choice): the sweep of
    tool.rules.spacings_hpbw, or the variant fixed_modes: the one spacing of its range class (P5)."""
    if not (FIXED_MODES or sector_light(sec)):
        return SPACINGS
    r = float(sec.get("range_km", 0.0))
    k = sum(1 for b in FIXED_CLASSES_KM if r >= b)
    return (FIXED_SPACINGS[min(k, len(FIXED_SPACINGS) - 1)],)


def plan(mission: dict, kind: str = RULES, **kw) -> dict:
    """The rule-based plan of a mission (core/optimizer.run with planner RULES, or LIGHT), in the exact's result
    format ("planner": {"kind": kind}), its computing time under "_planner_wall_s"."""
    from core.plan import optimizer as mo
    if kind not in (RULES, LIGHT):
        raise ValueError(f"rule-based planner kind {kind!r}: RULES or LIGHT")
    mis = copy.deepcopy(mission)
    mis.setdefault("global", {})["planner"] = kind
    t0 = time.perf_counter()
    out = mo.run(mis, **kw)
    out["_planner_wall_s"] = time.perf_counter() - t0      # ("_": the run's own, left out of the plan identity)
    return out


def strip(out: dict) -> dict:
    """(kept for symmetry with the exact's results: the sector marks never reach a result)"""
    for r in out.get("sectors", []):
        r.pop(SECTOR_KEY, None)
        r.pop(LIGHT_KEY, None)
    return out


def gui_kind(out: Optional[dict]) -> str:
    """The GUI's word for the planner of a result: "rules", "light" or "exact"."""
    return {RULES: "rules", LIGHT: "light"}.get(planner_of(out), "exact")


def planner_of(out: Optional[dict]) -> str:
    return ((out or {}).get("planner") or {}).get("kind", EXACT)
