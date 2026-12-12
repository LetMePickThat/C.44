#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
THREAT -- threat score and threat level of a track (row 6.4-DI, step DI-4a; Tracking_domain_specification.md
section 3 bis; decisions of the user, 9 December 2026, Decision_journal.md 8-12).

A search volume says where tracks FORM, not where they live: the track parameters no longer come from a volume but
from the threat level of the track. The score is read on the track's ESTIMATE (what the radar believes, never Truth),
a deterministic function, so the same in the real-time model, the exact slice and the fast estimate.

    S = max(C, c_min)^a_c x max(I, i_min)^a_i x max(O, o_min)^a_o          (weighted geometric mean, user DI-2c)

  - capability C: the supposed characterisation (radar characterisation, class probabilities):
        C = (1 - lam) x sum_c p_c w_c + lam x max(w_c for p_c >= p_min)
  - intent I: the identity (operator or CMS classification, never the radar's), raised by the behaviour cues in a
    noisy OR:  I = 1 - (1 - w_id) x prod_k (1 - b_k f_k)  (manoeuvre, jamming emitted, separation, hostile origin)
  - opportunity O, ship frame: t_cpa = -(r.v) / |v|^2, d_cpa = |r + v t_cpa|, prudent d* = max(0, d_cpa - k sigma);
        closing (t_cpa > 0): O = 1 / (1 + (d*/d0)^2) x 1 / (1 + t_cpa/t0);
        opening:             O = rho_open / (1 + (|r|/d0)^2)
  - overrides, in this order: friendly / neutral capped at s_friend_cap unless on a collision course (closing with
    d* < d_collision_km); a kill assessment in progress lifts S to s_kill_assessment at least; designated for an
    engagement: S = 1.
  - levels L0 to L(n-1): level k for S in [k/n, (k+1)/n); a track changes level only when S passes a threshold by
    the hysteresis h.

Every value comes from [threat] of radar_system.toml (status D: first values, refined after the MVP).
"""
from __future__ import annotations

import dataclasses
import math
from typing import Mapping, Optional, Sequence

import numpy as np

from core.infra.params import P

FRIENDLY = ("friendly", "neutral")      # identities capped (unless on a collision course)


def _p(name: str) -> float:
    return float(P.get(f"threat.{name}"))


def class_weights() -> dict:
    return dict(P.section("threat.class_weight"))


def identity_weights() -> dict:
    return dict(P.section("threat.identity_weight"))


@dataclasses.dataclass(frozen=True)
class TrackView:
    """What the threat model reads of one track estimate, in the ship frame (km, km/s)."""
    r_km: Sequence[float]                       # estimated position of the object relative to the ship
    v_kmps: Sequence[float]                     # estimated relative velocity
    class_probs: Mapping[str, float]            # supposed characterisation: probability per class of the library
    identity: str = "pending"                   # operator / CMS classification (threat.identity_weight)
    sigma_dcpa_km: float = 0.0                  # 1-sigma uncertainty of the passing distance
    accel_z: float = 0.0                        # |estimated acceleration| / its sigma (manoeuvre test statistic)
    jamming: bool = False                       # jamming received from the track's direction
    t_since_separation_s: Optional[float] = None   # time since a separation event of this track (None: none)
    hostile_origin: bool = False                # launched from a known hostile ship or body (CMS)
    designated: bool = False                    # designated for an engagement (fire-control quality)
    kill_assessment: bool = False               # a kill assessment of this track in progress


@dataclasses.dataclass(frozen=True)
class Threat:
    capability: float
    intent: float
    opportunity: float
    score: float
    closing: bool
    t_cpa_s: float
    d_cpa_km: float
    d_star_km: float
    override: str = ""                          # "", "friendly cap", "kill assessment", "designated"


def capability(class_probs: Mapping[str, float]) -> float:
    w = class_weights()
    unknown = [c for c in class_probs if c not in w]
    if unknown:
        raise ValueError(f"classes {unknown} have no threat.class_weight (one of {', '.join(w)})")
    tot = float(sum(max(0.0, float(p)) for p in class_probs.values()))
    if tot <= 0.0:
        raise ValueError("a characterisation needs at least one class of positive probability")
    probs = {c: max(0.0, float(p)) / tot for c, p in class_probs.items()}
    expected = sum(p * w[c] for c, p in probs.items())
    plausible = [w[c] for c, p in probs.items() if p >= _p("p_min")]
    worst = max(plausible) if plausible else expected
    lam = _p("lam")
    return (1.0 - lam) * expected + lam * worst


def cue_manoeuvre(z: float) -> float:
    z0, z1 = _p("manoeuvre_z0"), _p("manoeuvre_z1")
    return float(min(1.0, max(0.0, (float(z) - z0) / (z1 - z0))))


def cue_separation(t_since_s: Optional[float]) -> float:
    if t_since_s is None:
        return 0.0
    return float(math.exp(-max(0.0, float(t_since_s)) / _p("tau_separation_s")))


def intent(tv: TrackView) -> float:
    wid = identity_weights()
    if tv.identity not in wid:
        raise ValueError(f"identity {tv.identity!r} has no threat.identity_weight (one of {', '.join(wid)})")
    cues = ((_p("b_manoeuvre"), cue_manoeuvre(tv.accel_z)),
            (_p("b_jamming"), 1.0 if tv.jamming else 0.0),
            (_p("b_separation"), cue_separation(tv.t_since_separation_s)),
            (_p("b_hostile_origin"), 1.0 if tv.hostile_origin else 0.0))
    keep = 1.0 - float(wid[tv.identity])
    for b, f in cues:
        keep *= 1.0 - b * f
    return 1.0 - keep


def closest_approach(r_km, v_kmps) -> tuple:
    """(closing, t_cpa_s, d_cpa_km) of the straight-line relative motion; a still object is not closing."""
    r, v = np.asarray(r_km, float), np.asarray(v_kmps, float)
    vv = float(v @ v)
    if vv <= 0.0:
        return False, 0.0, float(np.linalg.norm(r))
    t = -float(r @ v) / vv
    if t <= 0.0:
        return False, 0.0, float(np.linalg.norm(r))
    return True, t, float(np.linalg.norm(r + v * t))


def opportunity(tv: TrackView) -> tuple:
    """(O, closing, t_cpa_s, d_cpa_km, d_star_km)."""
    d0, t0 = _p("d0_km"), _p("t0_s")
    closing, t, d = closest_approach(tv.r_km, tv.v_kmps)
    d_star = max(0.0, d - _p("k_sigma") * max(0.0, float(tv.sigma_dcpa_km)))
    if closing:
        o = 1.0 / (1.0 + (d_star / d0) ** 2) / (1.0 + t / t0)
    else:
        o = _p("rho_open") / (1.0 + (float(np.linalg.norm(np.asarray(tv.r_km, float))) / d0) ** 2)
    return o, closing, t, d, d_star


def score(tv: TrackView) -> Threat:
    c = capability(tv.class_probs)
    i = intent(tv)
    o, closing, t, d, d_star = opportunity(tv)
    s = (max(c, _p("floor_capability")) ** _p("a_capability") * max(i, _p("floor_intent")) ** _p("a_intent")
         * max(o, _p("floor_opportunity")) ** _p("a_opportunity"))
    s = min(1.0, max(0.0, s))
    why = ""
    if tv.identity in FRIENDLY and not (closing and d_star < _p("d_collision_km")) and s > _p("s_friend_cap"):
        s, why = _p("s_friend_cap"), "friendly cap"
    if tv.kill_assessment and s < _p("s_kill_assessment"):
        s, why = _p("s_kill_assessment"), "kill assessment"
    if tv.designated:
        s, why = 1.0, "designated"
    return Threat(c, i, o, s, closing, t, d, d_star, why)


def n_levels() -> int:
    return int(P.get("threat.n_levels"))


def max_level() -> int:
    """The highest level a track may hold: the score's top level L(n-1), or above when the file defines levels beyond
    it (SK-F, user 12 December 2026: L10, close hostile KKVs, given by the CMS only, never by the score)."""
    k = n_levels() - 1
    while _level_section(k + 1):
        k += 1
    return k


def level_of(s: float, previous: Optional[int] = None) -> int:
    """Threat level of score s: L_k for s in [k/n, (k+1)/n) (s = 1 in the top level); from a previous level, the
    track moves only when s passes a threshold by the hysteresis (up to floor((s - h) n), down to floor((s + h) n))."""
    n = n_levels()
    s = min(1.0, max(0.0, float(s)))
    base = min(int(math.floor(s * n)), n - 1)
    if previous is None:
        return base
    h = _p("hysteresis")
    prev = int(previous)
    up = min(int(math.floor((s - h) * n)), n - 1)
    if up > prev:
        return up
    down = int(math.floor((s + h) * n))
    if down < prev:
        return max(down, 0)
    return prev


# --- track parameter set of each level (DI-4b) ----------------------------------------------------------------------
LEVEL_KEYS = ("period_s", "angle_zone_deg", "range_acc_m", "vr_acc_mps", "pd_update")
_GEOMETRIC = ("period_s", "angle_zone_deg", "range_acc_m", "vr_acc_mps")      # (the Pd: linear)


@dataclasses.dataclass(frozen=True)
class LevelParams:
    """The track parameters of one threat level (they replace the range brackets of the volumes, user DI-3f)."""
    level: int
    period_s: float                 # update period
    angle_zone_deg: float           # angular uncertainty zone, full width at +/-2 sigma
    range_acc_m: float              # range accuracy, 1 sigma
    vr_acc_mps: float               # radial-velocity accuracy, 1 sigma
    pd_update: float                # Pd of one update look
    rank: int                       # rank inside P3 (the higher served first): the level


def _level_section(k: int) -> dict:
    try:
        return dict(P.section(f"threat.level_L{k}"))
    except KeyError:
        return {}


def level_params(k: int) -> LevelParams:
    """Parameters of level k: L0 and the top level from [threat.level_L0] / [threat.level_L(n-1)], the levels between
    interpolated (geometric for the period, zone and accuracies, linear for the Pd), each key of a level overridden by
    its own section [threat.level_Lk] when it exists."""
    n = n_levels()
    k = int(k)
    if not 0 <= k <= max_level():
        raise ValueError(f"threat level {k} outside L0-L{max_level()}")
    lo, hi = _level_section(0), _level_section(n - 1)
    missing = [f"L{i}.{key}" for i, sec in ((0, lo), (n - 1, hi)) for key in LEVEL_KEYS if key not in sec]
    if missing:
        raise KeyError(f"threat level parameters missing from radar_system.toml: {', '.join(missing)}")
    own = _level_section(k)
    if k >= n:                      # a level above the score's (L10, given by the CMS only): L9's values, its own keys
        return LevelParams(level=k, rank=k, **{key: float(own.get(key, hi[key])) for key in LEVEL_KEYS})
    x = k / (n - 1) if n > 1 else 1.0
    vals = {}
    for key in LEVEL_KEYS:
        if key in own:
            vals[key] = float(own[key])
        elif key in _GEOMETRIC:
            vals[key] = float(lo[key]) * (float(hi[key]) / float(lo[key])) ** x
        else:
            vals[key] = float(lo[key]) + (float(hi[key]) - float(lo[key])) * x
    return LevelParams(level=k, rank=k, **vals)


# --- domain of interest (DI-4b: its radius, a mission parameter) ------------------------------------------------------
def di_radius_km(mission: Optional[dict] = None) -> float:
    """Radius of the domain of interest (a sphere on the ship): the mission option global.di_radius_km, else the
    default of [tool.mission_defaults] (user DI-3a)."""
    g = (mission or {}).get("global") or {}
    v = g.get("di_radius_km")
    return float(v) if v is not None else float(P.get("tool.mission_defaults.di_radius_km"))


def validate_di(g: dict) -> list:
    v = (g or {}).get("di_radius_km")
    if v is None:
        return []
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not v > 0:
        return [f"mission: di_radius_km ({v}) must be a radius > 0 km"]
    return []


# --- domain of interest and cut-offs (DI-4c, user DI-3b / DI-3c) ------------------------------------------------------
OUT_OF_DOMAIN = "out of the domain of interest"
TOO_COSTLY = "too costly for its threat"
LOW_THREAT = "low threat"


def in_domain(r_km, mission: Optional[dict] = None) -> bool:
    """The estimated position (ship frame, km) inside the domain of interest: a sphere on the ship."""
    return float(np.linalg.norm(np.asarray(r_km, float))) <= di_radius_km(mission)


def protected(level: int, designated: bool = False) -> bool:
    """Never cut but by leaving the domain of interest: designated, or level >= protected_from_level."""
    return bool(designated) or int(level) >= int(P.get("threat.protected_from_level"))


def low_since(previous_since_s: Optional[float], t_s: float, s: float) -> Optional[float]:
    """Start of the present low-threat run (S < s_drop), carried from one update to the next; None when S is not low."""
    if float(s) >= _p("s_drop"):
        return None
    return float(t_s) if previous_since_s is None else float(previous_since_s)


def cost_per_threat(cost: float, s: float) -> float:
    """The cut order when the resources lack (DI-3c): the unprotected track with the largest cost / S first."""
    return float(cost) / max(float(s), 1e-12)


def cut_reason(r_km, s: float, level: int, cost: float, t_s: float, low_since_s: Optional[float] = None,
               designated: bool = False, mission: Optional[dict] = None) -> Optional[str]:
    """Why a track is dropped now, None if it is kept. cost: the larger of the Ku time and energy fractions of its face
    the track takes at its level's quality. Out of the domain of interest: always dropped; a protected track: never
    else; too costly: cost > kappa x S; low threat: S < s_drop for t_drop_s (low_since_s from low_since)."""
    if not in_domain(r_km, mission):
        return OUT_OF_DOMAIN
    if protected(level, designated):
        return None
    if float(cost) > _p("kappa") * float(s):
        return TOO_COSTLY
    if low_since_s is not None and float(s) < _p("s_drop") and float(t_s) - float(low_since_s) >= _p("t_drop_s"):
        return LOW_THREAT
    return None
