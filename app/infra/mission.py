#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MISSION -- mission preparation data model: sector templates, mission-prep validation ("Validate mission prep"),
and JSON/CSV load/save, kept strictly compatible with the optimiser's input format (same field names, same box/cap
shapes) so a saved mission file runs unchanged through radar.plan.optimizer.run().

Active tracking (AT) and confirmation inputs, per sector (radar/track/tracking.py):
  "tracking": list of range brackets {r_min_km, r_max_km, n_targets, rr_s, angle_zone_deg (opening = full width at
              +/-2 sigma), range_acc_m and vr_acc_mps (1 sigma)};
  "confirm_mode": "auto" (default) or a forced mode of tracking.CONFIRM_MODES;
  "new_targets_per_rr": true targets newly detected per refresh (confirmed like the false alarms).
Target, per sector (step 2.4): "target_type" = a class of the library ([targets.*] of radar_system.toml: class means),
completed or overridden by the sector's own values: rcs_m2 (both bands), swerling (a declared case; absent with a
class = derived from its fluctuation and T0), fluctuation, depol_db, length_m, rotation_dps, accel_max_mps2,
optics_diameter_m, optics_f_ratio, optics_retro_eff. Without a class, the sector's rcs_m2 / swerling (default 1) are
used with the other values of tool.targets.default_type (GENERIC).
Environment, per sector (step 2.5): "jammer_type" (a self-protection class of [jammers.*], "jammer_erp_dbw_mhz"
optional override), "objects_per_rr" (non-threatening objects seen per revisit, confirmed like targets), "tec_tecu"
and "b_parallel_nt" (line-of-sight electron content and field, Faraday rotation output). Stand-off jammers and body
closing speeds ("closing_mps", "closing_spread_mps") are in the mission sky.
RX weighting, per sector: "rx_sll_db" = RX peak sidelobe level, one of RX_SLL_CHOICES (S and Ku; default -25 dB).
Shortest range of interest, per sector: "range_min_km" (step 2.1; default tool.mission_defaults.range_min_frac x
range_km): the blind range c (tau + limiter recovery) / 2 of the sector's waveforms must stay under it.
Sky, global key "sky" (step 1.5, radar/rf/sky.py): the bodies in front of the faces and the galactic frame, in the ship
frame or, sky key "frame" = "inertial" (step 3.0), in ICRF axes (no sky = cold sky + worst-case galactic rise).
Frames (step 3.0, radar/rf/frames.py): global key "nav" (navigation message: attitude, optional orbit) and sector key
"frame" (ship, inertial, equatorial, rtn, velocity, limb with limb_alt_km; radar/rf/frames.FRAMES); absent = ship frame.
Track model (step 3.3, radar/track/trackmodel.py), per sector: "maneuver_tau_s" and "aspect_offset_deg" override the class,
"discriminate_against" (a class the target must be told from; default DECOY for an RV), "jammer_deceptive" (true: the
self-protection jammer is deceptive, verification looks counted).
Scheduler (step 4.3, radar/plan/scheduler.py), per sector: "self_protection" (true: the volume is searched at priority P1),
"search_priority" (P4 sub-priority of a search volume, 1 = most important, default 1), "latency_max_s" (confirmation
latency required; default scheduler.latency_frac x the time to impact).
Mission settings (step 5.1), each defaulting to radar_system.toml: global "confirm_p_min" (probability of confirming a
true target), "ship_rate_max_dps" / "ship_accel_max_dps2" (re-pointing in flight; the band loss stays sized by the
file); per sector "confirm_p_min", "pd" (cumulative Pd of the search at range_km), "fa_rate_per_s" (false alarms
tolerated per second, instead of fa_per_rr); per AT bracket "pd_update" and "p_discrimination"; global
"burn_through_allowed" (default false: the Ku burn-through look in a self-protection jammer's axis is only reported;
true: budgeted, one look per revisit, and scheduled at P3').
Margin reuse (step 5.2, P4, radar/plan/margin.py), per sector "rr_min_s" (shortest revisit wanted, optional; default
tool.global_opt.rr_min_search_s 1 s, AT brackets rr_min_track_s 0.1 s, step 5.2 P7). Step 5.2 P7:
global "realloc_mode" (PRIO_SEARCH, the default since 11 November 2026: the margin shortens the search revisits; NONE: it stays free;
PRIO_TRACK: it speeds up the track cadence, down to the optional "rr_min_s" of each AT bracket) and "load_ceiling"
(utilisation in ]0, 1] of the binding resource, default 0.80; above it a safety reserve, never used); they replace
"auto_alloc_max", refused with a message.

Validation messages are operator-facing.
"""
from __future__ import annotations

import copy
import csv
import json
import math
import re
from typing import Dict, List, Optional

# Re-use the optimiser's loader so JSON/CSV parsing never diverges from what run() expects.
from radar.rf import frames
from radar.plan import optimizer as mo
from radar.rf import sky
from radar.rf import radar_model as rm
from infra.params import P

# Defaults of a new mission / sector / AT bracket: radar_system.toml [tool.mission_defaults] and [power].
_MD = "tool.mission_defaults"
GLOBAL_DEFAULTS: Dict[str, float] = {"eps_min_deg": P.get(_MD + ".eps_min_deg"), "eps_max_deg": P.get(_MD + ".eps_max_deg"),
                                     "face_elec_mw": 0.0}   # step 4.1: optional cap per face, 0 = none (shared)
SHIP_ELEC_TOTAL_MW: float = rm.SHIP_ELEC_TOTAL_MW   # shared by the faces (step 4.1; derived since V6.58.0)
FACE_FEEDER_MAX_MW: float = rm.FACE_FEEDER_MAX_MW   # largest mean power of one face (derived, V6.56.1)

_SECTOR_DEFAULTS_NEED: Dict[str, object] = {**P.section(_MD + ".sector"), "tracking": []}
SECTOR_DEFAULTS_BOX: Dict[str, object] = {"shape": "box", **P.section(_MD + ".box"), **_SECTOR_DEFAULTS_NEED}
SECTOR_DEFAULTS_CAP: Dict[str, object] = {"shape": "cap", **P.section(_MD + ".cap"), **_SECTOR_DEFAULTS_NEED}
SECTOR_DEFAULTS_RECT: Dict[str, object] = {"shape": "rect", **P.section(_MD + ".rect"), **_SECTOR_DEFAULTS_NEED}
SHAPES = ("rect", "cap", "box")       # rect: a watched volume in real space; box: phi / eps limits (the ship frame)
BRACKET_DEFAULTS: Dict[str, float] = dict(P.section(_MD + ".bracket"))
BRACKET_FIELDS = tuple(BRACKET_DEFAULTS)
CONFIRM_MODE_CHOICES = ("auto", "KU1+7", "KU7", "S2")   # = tracking.CONFIRM_MODES, plus automatic selection
RX_SLL_CHOICES = mo.rm.RX_SLL_OPTIONS_DB                # aperture.rx_sll_options_db

_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


def empty_mission() -> dict:
    return {"global": dict(GLOBAL_DEFAULTS), "sectors": []}


def new_sector_id(existing: List[str]) -> str:
    n = 1
    existing_set = set(existing)
    while f"S{n:02d}" in existing_set:
        n += 1
    return f"S{n:02d}"


def new_sector(existing_ids: List[str], shape: str = "box") -> dict:
    template = {"box": SECTOR_DEFAULTS_BOX, "cap": SECTOR_DEFAULTS_CAP, "rect": SECTOR_DEFAULTS_RECT}[shape]
    sec = copy.deepcopy(template)
    sec["id"] = new_sector_id(existing_ids)
    return sec


def duplicate_sector(sec: dict, existing_ids: List[str]) -> dict:
    dup = copy.deepcopy(sec)
    dup["id"] = new_sector_id(existing_ids)
    return dup


def new_bracket(sec: dict) -> dict:
    """An AT range bracket that fills the first gap of the sector's brackets: above the farthest one up to the
    required range, else below the nearest one; with no gap, the farthest bracket is split in two (the new one is
    its near half). Other values are copied from the farthest bracket (defaults if none)."""
    brackets = sec.get("tracking", [])
    r_req = float(sec.get("range_km", BRACKET_DEFAULTS["r_max_km"]))
    if not brackets:
        return {**BRACKET_DEFAULTS, "r_min_km": 0.0, "r_max_km": r_req}
    far = max(brackets, key=lambda b: b["r_max_km"])
    near = min(brackets, key=lambda b: b["r_min_km"])
    b = dict(far)
    if far["r_max_km"] < r_req:
        b["r_min_km"], b["r_max_km"] = far["r_max_km"], r_req
    elif near["r_min_km"] > 0:
        b["r_min_km"], b["r_max_km"] = 0.0, near["r_min_km"]
    else:
        mid = round((far["r_min_km"] + far["r_max_km"]) / 2.0)
        b["r_min_km"], b["r_max_km"] = far["r_min_km"], mid
        far["r_min_km"] = mid
    return b


# ----------------------------------------------------------------------------- validation
def validate_global(g: dict) -> List[str]:
    errs = []
    eps_min = g.get("eps_min_deg", -90.0)
    eps_max = g.get("eps_max_deg", 90.0)
    if not (-90.0 <= eps_min <= 90.0):
        errs.append(f"rear limit eps_min ({eps_min}) outside [-90, 90] deg")
    if not (-90.0 <= eps_max <= 90.0):
        errs.append(f"front limit eps_max ({eps_max}) outside [-90, 90] deg")
    if eps_min > eps_max:
        errs.append(f"eps_min ({eps_min}) > eps_max ({eps_max}): empty scan window")
    # step 4.1 (A): the faces share the ship total; face_elec_mw is an optional cap per face (a number for all, a list of
    # 4, or 0 / absent = no cap), each at most the face feeder; the sum of the caps is not limited, the draw is
    elec = g.get("face_elec_mw", GLOBAL_DEFAULTS["face_elec_mw"])
    caps = elec if isinstance(elec, list) else [elec]
    if isinstance(elec, list) and len(elec) != 4:
        errs.append(f"face_elec_mw as a list needs 4 values (one cap per face), got {len(elec)}")
    elif not all(isinstance(c, (int, float)) and c >= 0 for c in caps) or (isinstance(elec, list) and min(caps) <= 0):
        errs.append(f"face_elec_mw ({elec}) must be >= 0 (0 = no cap; caps in a list > 0)")
    elif max(caps) > FACE_FEEDER_MAX_MW:
        errs.append(f"face_elec_mw cap ({max(caps)} MW) exceeds the face feeder ({FACE_FEEDER_MAX_MW:g} MW)")
    errs.extend(_probabilities(g, ("confirm_p_min",), "mission"))                               # step 5.1
    from radar.plan.margin import MODES                                                                   # step 5.2 (P7)
    if "auto_alloc_max" in g:
        errs.append("mission: auto_alloc_max was replaced by realloc_mode (NONE, PRIO_SEARCH, PRIO_TRACK) and "
                    "load_ceiling (step 5.2 P7): margin reuse on the search = realloc_mode PRIO_SEARCH with "
                    "load_ceiling = the old value")
    if g.get("realloc_mode") is not None and g["realloc_mode"] not in MODES:
        errs.append(f"mission: realloc_mode ({g['realloc_mode']}) must be one of {', '.join(MODES)}")
    lc = g.get("load_ceiling")
    if lc is not None and (not isinstance(lc, (int, float)) or isinstance(lc, bool) or not 0.0 < lc <= 1.0):
        errs.append(f"mission: load_ceiling ({lc}) must lie in ]0, 1]")
    if g.get("burn_through_allowed") is not None and not isinstance(g["burn_through_allowed"], bool):
        errs.append("mission: burn_through_allowed must be true or false")
    if g.get("compute_saturation") is not None and not isinstance(g["compute_saturation"], bool):
        errs.append("mission: compute_saturation must be true or false")      # (user, 6 December 2026)
    for k in ("ship_rate_max_dps", "ship_accel_max_dps2"):
        if g.get(k) is not None and (not isinstance(g[k], (int, float)) or isinstance(g[k], bool) or g[k] <= 0):
            errs.append(f"mission: {k} must be > 0")
    errs.extend(sky.validate(g.get("sky")))
    errs.extend(frames.validate_nav(g.get("nav")) + frames.validate_sky_frame(g.get("sky")))   # step 3.0
    errs.extend(validate_spectrum(g.get("spectrum_exclusions_ghz")))                           # step 3.1
    from cms.threat import validate_di                                                             # 6.4-DI (DI-3a)
    errs.extend(validate_di(g))
    return errs


def _probabilities(d: dict, keys, tag: str) -> List[str]:
    """Step 5.1: probabilities set by the operator must lie in ]0, 1[."""
    return [f"{tag}: {k} ({d[k]}) must be a probability in ]0, 1[" for k in keys
            if d.get(k) is not None and (not isinstance(d[k], (int, float)) or isinstance(d[k], bool)
                                         or not 0.0 < d[k] < 1.0)]


def validate_spectrum(ex) -> List[str]:
    """Global key spectrum_exclusions_ghz (step 3.1, A3): {"S": [[lo, hi], ...], "Ku": [...]}, intervals in GHz."""
    if ex is None:
        return []
    if not isinstance(ex, dict) or not set(ex) <= {"S", "Ku"}:
        return ["spectrum_exclusions_ghz must be {\"S\": [[lo, hi], ...], \"Ku\": [...]}"]
    errs = []
    for band, ivs in ex.items():
        if not isinstance(ivs, list):
            errs.append(f"spectrum_exclusions_ghz.{band} must be a list of [lo, hi] intervals")
            continue
        for iv in ivs:
            if not (isinstance(iv, (list, tuple)) and len(iv) == 2 and all(isinstance(x, (int, float)) for x in iv)
                    and iv[0] < iv[1]):
                errs.append(f"spectrum_exclusions_ghz.{band}: {iv} is not an interval [lo, hi] with lo < hi (GHz)")
    return errs


def validate_sector(sec: dict, index: int) -> List[str]:
    errs = []
    tag = f"sector #{index + 1}"
    sid = sec.get("id")
    if not sid:
        errs.append(f"{tag}: missing id")
    elif not _ID_RE.match(str(sid)):
        errs.append(f"{tag} ({sid}): invalid id (letters/digits/_/- only)")
    else:
        tag = f"sector {sid}"

    shape = sec.get("shape")
    if shape not in SHAPES:
        errs.append(f"{tag}: unknown shape '{shape}' (expected {', '.join(SHAPES)})")
    elif shape == "rect":
        for f in ("phi0_deg", "eps0_deg", "half_width_deg", "half_height_deg"):
            if f not in sec:
                errs.append(f"{tag}: missing field '{f}' for a rect shape")
        if "eps0_deg" in sec and not (-90.0 <= sec["eps0_deg"] <= 90.0):
            errs.append(f"{tag}: eps0_deg ({sec['eps0_deg']}) outside [-90, 90] deg")
        if "half_width_deg" in sec and not (0.0 < sec["half_width_deg"] <= 180.0):
            errs.append(f"{tag}: half_width_deg ({sec['half_width_deg']}) must be in ]0, 180] deg")
        if "half_height_deg" in sec and not (0.0 < sec["half_height_deg"] <= 90.0):
            errs.append(f"{tag}: half_height_deg ({sec['half_height_deg']}) must be in ]0, 90] deg")
    elif shape == "box":
        for f in ("phi_min_deg", "phi_max_deg", "eps_min_deg", "eps_max_deg"):
            if f not in sec:
                errs.append(f"{tag}: missing field '{f}' for a box shape")
        if "eps_min_deg" in sec and "eps_max_deg" in sec:
            if not (-90.0 <= sec["eps_min_deg"] <= 90.0):
                errs.append(f"{tag}: eps_min_deg ({sec['eps_min_deg']}) outside [-90, 90] deg")
            if not (-90.0 <= sec["eps_max_deg"] <= 90.0):
                errs.append(f"{tag}: eps_max_deg ({sec['eps_max_deg']}) outside [-90, 90] deg")
            if sec["eps_min_deg"] >= sec["eps_max_deg"]:
                errs.append(f"{tag}: eps_min_deg >= eps_max_deg (empty sector)")
        if "phi_min_deg" in sec and "phi_max_deg" in sec:
            span = sec["phi_max_deg"] - sec["phi_min_deg"]
            # phi_min > phi_max is a legitimate wrap through 0 (e.g. 315 -> 45); only a zero-width span is empty
            if span < 360.0 and math.isclose(sec["phi_min_deg"] % 360.0, sec["phi_max_deg"] % 360.0, abs_tol=1e-9):
                errs.append(f"{tag}: phi_min_deg = phi_max_deg (zero-width azimuth span, empty sector; "
                            f"use 0 -> 360 for a full turn)")
    elif shape == "cap":
        for f in ("phi0_deg", "eps0_deg", "radius_deg"):
            if f not in sec:
                errs.append(f"{tag}: missing field '{f}' for a cap shape")
        if "eps0_deg" in sec and not (-90.0 <= sec["eps0_deg"] <= 90.0):
            errs.append(f"{tag}: eps0_deg ({sec['eps0_deg']}) outside [-90, 90] deg")
        if "radius_deg" in sec and not (0.0 < sec["radius_deg"] <= 180.0):
            errs.append(f"{tag}: radius_deg ({sec['radius_deg']}) must be in ]0, 180] deg")

    errs.extend(validate_target(sec, tag))
    if sec.get("range_km", 0) is None or sec.get("range_km", 0) <= 0:
        errs.append(f"{tag}: range_km must be > 0")
    if sec.get("rr_target_s", 0) is None or sec.get("rr_target_s", 0) <= 0:
        errs.append(f"{tag}: rr_target_s must be > 0")
    vmin, vmax = sec.get("v_close_min_mps"), sec.get("v_close_max_mps")
    if vmin is None or vmax is None:
        errs.append(f"{tag}: missing v_close_min_mps / v_close_max_mps")
    else:
        if vmin < 0 or vmax < 0:
            errs.append(f"{tag}: negative closing speeds")
        if vmax <= 0:
            errs.append(f"{tag}: v_close_max_mps must be > 0 (sizes migration, Doppler and time to impact)")
        if vmin > vmax:
            errs.append(f"{tag}: v_close_min_mps ({vmin}) > v_close_max_mps ({vmax})")
    res_max = sec.get("res_max_m")
    if res_max is not None and res_max <= 0:
        errs.append(f"{tag}: res_max_m must be > 0")
    fa = sec.get("fa_per_rr")
    if fa is not None and fa <= 0:
        errs.append(f"{tag}: fa_per_rr ({fa}) must be > 0 (false alarms tolerated per revisit)")
    r_min = sec.get("range_min_km")
    if r_min is not None and (r_min < 0 or (sec.get("range_km") is not None and r_min >= sec["range_km"])):
        errs.append(f"{tag}: range_min_km ({r_min}) must be >= 0 and below range_km (shortest range of interest: "
                    f"the blind range of the waveforms must stay under it)")
    sll = sec.get("rx_sll_db", SECTOR_DEFAULTS_BOX["rx_sll_db"])
    if sll not in RX_SLL_CHOICES:
        errs.append(f"{tag}: RX sidelobe level rx_sll_db ({sll}) must be one of "
                    f"{', '.join(f'{s:g}' for s in RX_SLL_CHOICES)} dB")
    errs.extend(validate_tracking(sec, tag))
    return errs


def validate_target(sec: dict, tag: str) -> List[str]:
    """Target of one sector (step 2.4): a class of the library ("target_type", optional) and the values the sector
    overrides; without a class, rcs_m2 is required (and swerling defaults to 1)."""
    errs = []
    t_type = sec.get("target_type")
    if t_type is not None and t_type not in mo.rm.TARGETS:
        errs.append(f"{tag}: unknown target_type '{t_type}' (classes: {', '.join(mo.rm.TARGETS)})")
    rcs = sec.get("rcs_m2")
    if (t_type is None and (rcs is None or rcs <= 0)) or (rcs is not None and rcs <= 0):
        errs.append(f"{tag}: rcs_m2 must be > 0" + ("" if t_type is not None else " (or name a target_type)"))
    sw = sec.get("swerling", 1 if t_type is None else None)
    if sw is not None and sw not in (0, 1, 2, 3, 4):
        errs.append(f"{tag}: swerling ({sw}) must be 0..4")
    fl = sec.get("fluctuation")
    if fl is not None and fl not in mo.rm.FLUCTUATIONS:
        errs.append(f"{tag}: fluctuation '{fl}' must be one of {', '.join(mo.rm.FLUCTUATIONS)}")
    for k in ("length_m", "optics_f_ratio"):
        if sec.get(k) is not None and sec[k] <= 0:
            errs.append(f"{tag}: {k} must be > 0")
    for k in ("rotation_dps", "accel_max_mps2", "optics_diameter_m"):
        if sec.get(k) is not None and sec[k] < 0:
            errs.append(f"{tag}: {k} must be >= 0")
    if sec.get("optics_retro_eff") is not None and not 0.0 <= sec["optics_retro_eff"] <= 1.0:
        errs.append(f"{tag}: optics_retro_eff must be in [0, 1]")
    errs.extend(validate_environment(sec, tag))
    return errs


def validate_environment(sec: dict, tag: str) -> List[str]:
    """Environment keys of one sector (step 2.5): self-protection jammer, non-threatening objects, Faraday inputs."""
    errs = []
    jt = sec.get("jammer_type")
    if jt is not None:
        if jt not in mo.env.JAMMER_CLASSES:
            errs.append(f"{tag}: unknown jammer_type '{jt}' ({', '.join(mo.env.JAMMER_CLASSES)})")
        elif mo.env.JAMMER_CLASSES[jt]["nature"] != "SPJ":
            errs.append(f"{tag}: jammer_type '{jt}' is a stand-off jammer: give it in the mission sky (jammers)")
    if sec.get("jammer_deceptive") is not None and not isinstance(sec["jammer_deceptive"], bool):
        errs.append(f"{tag}: jammer_deceptive must be true or false")
    da = sec.get("discriminate_against")
    if da is not None and da not in mo.rm.TARGETS:
        errs.append(f"{tag}: unknown discriminate_against '{da}' (classes: {', '.join(mo.rm.TARGETS)})")
    if sec.get("self_protection") is not None and not isinstance(sec["self_protection"], bool):
        errs.append(f"{tag}: self_protection must be true or false")
    sp = sec.get("search_priority")
    if sp is not None and (not isinstance(sp, int) or isinstance(sp, bool) or sp < 1):
        errs.append(f"{tag}: search_priority must be an integer >= 1 (1 = the most important search volume)")
    lm = sec.get("latency_max_s")
    if lm is not None and (not isinstance(lm, (int, float)) or lm <= 0):
        errs.append(f"{tag}: latency_max_s must be > 0")
    for k in ("maneuver_tau_s", "aspect_offset_deg", "init_vt_sigma_mps"):
        if sec.get(k) is not None and (not isinstance(sec[k], (int, float)) or sec[k] < 0):
            errs.append(f"{tag}: {k} must be a number >= 0")
    errs.extend(_probabilities(sec, ("confirm_p_min", "pd"), tag))                              # step 5.1
    rmax = sec.get("rr_max_s")                                                                  # step 5.2 (P7)
    if rmax is not None and (not isinstance(rmax, (int, float)) or isinstance(rmax, bool) or rmax <= 0):
        errs.append(f"{tag}: rr_max_s must be > 0 (longest revisit before the saturation becomes critical)")
    elif rmax is not None and rmax < sec["rr_target_s"]:
        errs.append(f"{tag}: rr_max_s ({rmax:g} s) below rr_target_s ({sec['rr_target_s']:g} s)")
    rmin = sec.get("rr_min_s")                                                                  # step 5.2 (P4)
    if rmin is not None:
        if not isinstance(rmin, (int, float)) or isinstance(rmin, bool) or rmin <= 0:
            errs.append(f"{tag}: rr_min_s must be > 0")
        elif isinstance(sec.get("rr_target_s"), (int, float)) and rmin > sec["rr_target_s"]:
            errs.append(f"{tag}: rr_min_s ({rmin:g} s) above rr_target_s ({sec['rr_target_s']:g} s)")
    if sec.get("fa_rate_per_s") is not None:
        if sec.get("fa_per_rr") is not None:
            errs.append(f"{tag}: give fa_per_rr or fa_rate_per_s, not both")
        elif not isinstance(sec["fa_rate_per_s"], (int, float)) or sec["fa_rate_per_s"] <= 0:
            errs.append(f"{tag}: fa_rate_per_s must be > 0")
    if sec.get("objects_per_rr") is not None and sec["objects_per_rr"] < 0:
        errs.append(f"{tag}: objects_per_rr must be >= 0")
    if (sec.get("tec_tecu") is None) != (sec.get("b_parallel_nt") is None):
        errs.append(f"{tag}: tec_tecu and b_parallel_nt go together (Faraday rotation)")
    elif sec.get("tec_tecu") is not None and sec["tec_tecu"] < 0:
        errs.append(f"{tag}: tec_tecu must be >= 0")
    return errs


def _validate_peak(sec: dict, tag: str) -> List[str]:
    errs = []
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)          # noqa: E731
    n = sec.get("n_targets_peak")
    if n is not None and (not num(n) or n < 0):
        errs.append(f"{tag}: n_targets_peak ({n}) must be a number >= 0")
    lv = sec.get("peak_level")
    if lv is not None:
        from cms.threat import n_levels
        if not isinstance(lv, int) or isinstance(lv, bool) or not 0 <= lv < n_levels():
            errs.append(f"{tag}: peak_level ({lv}) must be an integer in 0-{n_levels() - 1}")
    errs.extend(_probabilities(sec, ("p_discrimination",), tag))
    rmin = sec.get("track_rr_min_s")
    if rmin is not None and (not num(rmin) or rmin <= 0):
        errs.append(f"{tag}: track_rr_min_s must be > 0 (shortest update period of the margin reuse, PRIO_TRACK)")
    return errs


def validate_tracking(sec: dict, tag: str) -> List[str]:
    """Confirmation mode, new targets per refresh and the AT range brackets of one sector."""
    errs = []
    mode = sec.get("confirm_mode", "auto")
    if mode not in CONFIRM_MODE_CHOICES:
        errs.append(f"{tag}: unknown confirmation mode '{mode}' (expected {', '.join(CONFIRM_MODE_CHOICES)})")
    n_new = sec.get("new_targets_per_rr", 1.0)
    if n_new is None or n_new < 0:
        errs.append(f"{tag}: new_targets_per_rr must be >= 0")
    brackets = sec.get("tracking", [])
    if not isinstance(brackets, list):
        return errs + [f"{tag}: tracking must be a list of range brackets"]
    errs.extend(_validate_peak(sec, tag))                                                       # 6.4-DI (DI-3f)
    if "n_targets_peak" in sec and _legacy_brackets(sec):
        errs.append(f"{tag}: n_targets_peak and AT range brackets together: the brackets are replaced by the peak "
                    f"of tracks (6.4-DI)")
    r_req = sec.get("range_km")
    spans = []
    for i, b in enumerate(brackets):
        bt = f"{tag}, AT bracket #{i + 1}"
        missing = [f for f in BRACKET_FIELDS if b.get(f) is None]
        if missing:
            errs.append(f"{bt}: missing {', '.join(missing)}")
            continue
        if b["r_min_km"] < 0 or b["r_max_km"] <= b["r_min_km"]:
            errs.append(f"{bt}: needs 0 <= r_min_km < r_max_km ({b['r_min_km']:g} -> {b['r_max_km']:g} km)")
        elif r_req is not None and b["r_max_km"] > r_req:
            errs.append(f"{bt}: r_max_km ({b['r_max_km']:g}) beyond the required detection range ({r_req:g} km): "
                        f"targets are tracked only once detected")
        else:
            spans.append((b["r_min_km"], b["r_max_km"], i + 1))
        if b["n_targets"] < 0:
            errs.append(f"{bt}: number of targets must be >= 0")
        for f, label in (("rr_s", "update period"), ("angle_zone_deg", "angular zone opening"),
                         ("range_acc_m", "range accuracy"), ("vr_acc_mps", "velocity accuracy")):
            if b[f] <= 0:
                errs.append(f"{bt}: {label} ({f}) must be > 0")
        errs.extend(_probabilities(b, ("pd_update", "p_discrimination"), bt))                  # step 5.1
        rmin = b.get("rr_min_s")                                                                # step 5.2 (P7)
        if rmin is not None and (not isinstance(rmin, (int, float)) or isinstance(rmin, bool) or rmin <= 0):
            errs.append(f"{bt}: rr_min_s must be > 0 (shortest update period of the margin reuse, PRIO_TRACK)")
        elif rmin is not None and rmin > b["rr_s"]:
            errs.append(f"{bt}: rr_min_s ({rmin:g} s) above the update period rr_s ({b['rr_s']:g} s)")
    spans.sort()
    for (a0, a1, ia), (b0, b1, ib) in zip(spans, spans[1:]):
        if b0 < a1:
            errs.append(f"{tag}: AT brackets #{ia} and #{ib} overlap ({a0:g}-{a1:g} / {b0:g}-{b1:g} km)")
    return errs


def validate_mission(mission: dict) -> List[str]:
    """Full mission-prep consistency check ('Validate mission prep'): unique ids, bounds, phi/eps, v_min<=v_max,
    rr/range > 0, etc. Returns a list of error messages (empty = mission prep valid)."""
    errs = list(validate_global(mission.get("global", {})))
    sectors = mission.get("sectors", [])
    if not sectors:
        errs.append("no sector defined")
    ids = [s.get("id") for s in sectors]
    dupes = {i for i in ids if i and ids.count(i) > 1}
    if dupes:
        errs.append(f"duplicate sector ids: {', '.join(sorted(dupes))}")
    for i, sec in enumerate(sectors):
        errs.extend(validate_sector(sec, i))
        errs.extend(frames.validate_sector(sec, mission.get("global", {}), f"sector #{i + 1} ({sec.get('id')})"))
    if not validate_spectrum(mission.get("global", {}).get("spectrum_exclusions_ghz")):
        for i, sec in enumerate(mo.with_spectrum(mission).get("sectors", [])):
            errs.extend(f"sector #{i + 1} ({sec.get('id')}): {e}" for e in mo.validate_frequencies(sec, mo.exclusions_s(sec)))
            from radar.track import tracking as trk  # step 3.2 A7 (late import: tracking imports the optimiser)
            errs.extend(f"sector #{i + 1} ({sec.get('id')}): {e}" for e in trk.validate_ku_frequencies(sec))
    return errs


# ----------------------------------------------------------------------------- I/O
# ----------------------------------------------------------------------------- 6.4-DI: the peak of tracks (DI-3f)
PEAK_KEY = "_peak"                   # mark of the bracket derived from n_targets_peak (never saved)


def peak_level_of(sec: dict) -> int:
    v = sec.get("peak_level")
    return int(P.get("threat.peak_level")) if v is None else int(v)


def peak_bracket(sec: dict, n_live: float = 0.0) -> dict:
    """The one AT bracket of a volume's peak sizing check (DI-4d framing 4): n_targets_peak tracks at the parameters
    of its peak_level, from its shortest range of interest to its range; p_discrimination and track_rr_min_s (the
    shortest update period of the margin reuse, at most the level's period) carried when the volume sets them.
    n_live (DI-4j, user 9 December 2026, option b): the live tracks of a track file born in this volume; the bracket
    then holds only the remaining reserve max(0, n_targets_peak - n_live), the live tracks being priced one by one."""
    from cms.threat import level_params
    lp = level_params(peak_level_of(sec))
    peak = float(sec.get("n_targets_peak") or 0.0)
    b = {"r_min_km": min(mo.range_min_km(sec), float(sec["range_km"]) * 0.5), "r_max_km": float(sec["range_km"]),
         "n_targets": max(0.0, peak - float(n_live)), "rr_s": lp.period_s,
         "angle_zone_deg": lp.angle_zone_deg, "range_acc_m": lp.range_acc_m, "vr_acc_mps": lp.vr_acc_mps,
         "pd_update": lp.pd_update, "level": lp.level, PEAK_KEY: True}
    if sec.get("p_discrimination") is not None:
        b["p_discrimination"] = float(sec["p_discrimination"])
    if sec.get("track_rr_min_s") is not None:
        b["rr_min_s"] = min(float(sec["track_rr_min_s"]), lp.period_s)
    return b


def _legacy_brackets(sec: dict) -> list:
    return [b for b in (sec.get("tracking") or []) if isinstance(b, dict) and not b.get(PEAK_KEY)]


def migrate_tracking(sec: dict) -> bool:
    """A volume of the former format (AT range brackets, before 6.4-DI) turned into its peak (decision DI-3f): the
    tracks of every bracket summed in n_targets_peak, the default peak_level, the largest p_discrimination and the
    shortest rr_min_s kept; the brackets dropped. True when the volume changed."""
    old = _legacy_brackets(sec)
    if "n_targets_peak" in sec or not old:
        return False
    sec["n_targets_peak"] = float(sum(float(b.get("n_targets") or 0.0) for b in old))
    pdisc = [float(b["p_discrimination"]) for b in old if b.get("p_discrimination") is not None]
    if pdisc and "p_discrimination" not in sec:
        sec["p_discrimination"] = max(pdisc)
    rmin = [float(b["rr_min_s"]) for b in old if b.get("rr_min_s") is not None]
    if rmin and "track_rr_min_s" not in sec:
        sec["track_rr_min_s"] = min(rmin)
    sec["tracking"] = []
    return True


def live_tracks_by_origin(track_doc: Optional[dict]) -> Dict[str, float]:
    """DI-4j: the live tracks of a track file per origin volume (those not cut by the exact slice's admission, no
    "_cut" key) -- what the peak reserve of each volume gives back."""
    out: Dict[str, float] = {}
    for t in ((track_doc or {}).get("tracks") or []):
        if isinstance(t, dict) and not t.get("_cut") and t.get("origin_volume") is not None:
            out[str(t["origin_volume"])] = out.get(str(t["origin_volume"]), 0.0) + 1.0
    return out


def normalise_tracking(mission: dict, migrate: bool = True) -> List[str]:
    """In place: every volume with n_targets_peak gets its derived peak bracket as "tracking" (none when 0); with
    migrate, the volumes of the former format first converted (migrate_tracking). A volume with explicit brackets
    and no n_targets_peak (built in code, not read from a file) is left as it is. With a track file (mission key
    _track_file, the exact slice), each peak holds only its remaining reserve (DI-4j). Notes of the conversions."""
    notes = []
    live = live_tracks_by_origin(mission.get("_track_file"))
    for sec in mission.get("sectors") or []:
        if not isinstance(sec, dict):
            continue
        if migrate and migrate_tracking(sec):
            notes.append(f"sector {sec.get('id')}: AT range brackets converted to n_targets_peak "
                         f"{sec['n_targets_peak']:g} at level L{peak_level_of(sec)} (6.4-DI)")
        if "n_targets_peak" in sec and not _legacy_brackets(sec) and sec.get("range_km") is not None:
            try:
                b = peak_bracket(sec, live.get(str(sec.get("id")), 0.0))
                sec["tracking"] = [b] if b["n_targets"] > 0.0 else []
            except (TypeError, ValueError, KeyError):
                pass                                    # left to the validation
    return notes


def strip_derived(mission: dict) -> dict:
    """A copy of the mission without the derived peak brackets (what is saved)."""
    out = copy.deepcopy(mission)
    for sec in out.get("sectors") or []:
        if isinstance(sec, dict) and isinstance(sec.get("tracking"), list):
            sec["tracking"] = [b for b in sec["tracking"] if not (isinstance(b, dict) and b.get(PEAK_KEY))]
    return out


def load_mission(path: str) -> dict:
    """Mission file (JSON or CSV) with its global parameters completed by the defaults (a CSV has none), its volumes
    of the former format converted to their peak of tracks (6.4-DI)."""
    mission = mo.load_mission(path)
    mission.setdefault("global", dict(GLOBAL_DEFAULTS))
    normalise_tracking(mission)
    return mission


def save_mission_json(path: str, mission: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(strip_derived(mission), fh, indent=2, ensure_ascii=False)


_CSV_FIELDS = [
    "id", "shape", "phi_min_deg", "phi_max_deg", "eps_min_deg", "eps_max_deg",
    "phi0_deg", "eps0_deg", "radius_deg", "half_width_deg", "half_height_deg", "rot_deg", "target_type", "rcs_m2", "swerling", "fluctuation", "depol_db", "length_m",
    "rotation_dps", "accel_max_mps2", "optics_diameter_m", "optics_f_ratio", "optics_retro_eff", "jammer_type",
    "jammer_erp_dbw_mhz", "objects_per_rr", "tec_tecu", "b_parallel_nt", "range_km", "rr_target_s",
    "v_close_min_mps", "v_close_max_mps", "res_max_m", "range_min_km", "fa_per_rr", "allow_ambiguous", "rx_sll_db",
    "confirm_mode", "new_targets_per_rr", "tracking", "frame", "limb_alt_km", "popup", "popup_delay_s", "limb_watch",
    "limb_h_min_km", "limb_h_max_km", "maneuver_tau_s", "aspect_offset_deg", "init_vt_sigma_mps", "discriminate_against",
    "jammer_deceptive",
    "self_protection", "search_priority", "latency_max_s", "confirm_p_min", "pd", "fa_rate_per_s", "rr_min_s",
    "rr_max_s",
]


def save_mission_csv(path: str, mission: dict) -> None:
    """Sector table only (global parameters have no column in mission_example.csv's format;
    they stay at the optimiser's defaults when a CSV is reloaded -- same as the provided example).
    The AT brackets go in one column as a JSON list."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=_CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for sec in mission.get("sectors", []):
            row = dict(sec)
            row["tracking"] = json.dumps(sec["tracking"]) if sec.get("tracking") else ""
            w.writerow(row)
