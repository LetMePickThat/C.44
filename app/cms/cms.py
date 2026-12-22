#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMS -- the combat management system as the radar sees it: the threat level of each track (radar skeleton gap F,
framing accepted by the user on 12 December 2026, Documentation/tracking/Tracking_domain_specification.md section 6).

The radar never decides a threat level: the CMS judges the threat from the radar's information (its estimates,
characterisation, probable class, kinematics, proximity) and gives each object a level; the radar only CONSUMES the
level of each track to choose its tracking mode (L0-L3 TWS, L4-L9 Ku, L10 close hostile RVs). This module is the
only channel through which a level enters the radar.

ProvisionalCMS (until the real CMS, gap G): the threat model of 9 December 2026 (cms/threat.py, CMS logic) on
the radar's estimates, plus the L10 rule: a track at L9 whose class [cms] l10_class is plausible (threat.p_min) and
that is closer than l10_range_km or reaches its closest approach within l10_tcpa_s; the low-threat cut-off
(threat.s_drop for threat.t_drop_s) is its judgement too. It evaluates every [cms] period_s; its answer reaches the
radar latency_s later (radar/loop/track.py). Deterministic (no draw): the same levels in both engines.

MANUAL-ID (user, 14 December 2026): the operator's classification of a track (set_manual, from the TAC DISP menu
through radar/loop/operator.py) overrides the CMS's own identity in the threat scoring (Verdict.manual); a merge keeps
the kept track's, else takes the merged one's; a dropped track loses it.

MANUAL-CHAR (user, 14 December 2026): the operator's characterisation of a track (set_manual_class, one of
manual_classes(): the classes the CMS can propose) replaces the CMS's class probabilities (that class at 1.0) in the
threat scoring (class weight), the L10 rule and the display (Verdict.class_manual; the CMS's own kept in
Verdict.system_probs); same merge and drop rules as the identity. The radar itself never reads it.

ORT (own RV track, user 16 December 2026, proposal O1-O9 accepted): the CMS knows the ownship's launches (its fire
control's log: instant, number of RVs, block; never Truth) and gives a track it sees for the first time to a launch
(option A, the launch correlation): born at most [cms] ort_window_s after it, closer than ort_range_km, opening,
on the block's side (ort_block_side; block auto: not checked), at most n tracks per launch, the earliest launch
with room first, the tracks in their birth order. An ORT's verdict is fixed: level ort_level (never the top level
nor L10), no score (its level is not computed), identity friendly and class ort_class imposed (the operator's
classification and characterisation refused), never dropped by the CMS. A merge keeps the ORT only between two
ORTs (an ORT merged with another track: the kept one evaluated as any track again, O7); a lost track kept (D10)
keeps it (O8).

ORT-H (hybrid ORT, user 16 December 2026, E1-E4 / P1-P5 / A1-A4 / D1-D4 accepted wholesale): the launch correlation
above gives a PROVISIONAL ORT at first sight (the most recent launch with room first, P2; a launch's place given back
when its ORT ends, is merged or is withdrawn, P3); the ownship's RVs send their own state on the uplink ("own": True),
and a track the tracker associates with an own RV's link object is a CONFIRMED ORT, whenever it happens (A1: a re-born
or late track caught; no quota). A provisional ORT associated with another link object (A2), or never associated after
ORT_CONFIRM_S (an own RV's motor burn, then ort_confirm_cycles CMS cycles: P5 option b), is withdrawn (a normal track again). A confirmed ORT whose link stops sending
stays one (A3, the RV is gone: the track dies by itself); one that no longer matches its link is provisional again
(P5's count restarts). The tracker gives link_own {tid: (link number, own, live)} each cycle; nothing from the truth.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional

import numpy as np

from cms import threat as th
from infra.params import P

CMS_PERIOD_S = float(P.get("cms.period_s"))
CMS_LATENCY_S = float(P.get("cms.latency_s"))
START_LEVEL = int(P.get("cms.start_level"))
L10_RANGE_KM = float(P.get("cms.l10_range_km"))
L10_TCPA_S = float(P.get("cms.l10_tcpa_s"))
L10_CLASS = str(P.get("cms.l10_class"))
P_MIN = float(P.get("threat.p_min"))
CLASS_FLOOR = float(P.get("cms.class_floor"))
MEAS_SD_DB = float(P.get("cms.class_meas_sd_db"))
CLASS_EPS = float(P.get("cms.class_eps"))
RV_CLASS = {"S": float(P.get("cms.class_rv_s_dbsm")), "Ku": float(P.get("cms.class_rv_ku_dbsm")),
            "sd": float(P.get("cms.class_rv_sd_db")),
            "fluct": {"S": float(P.get("cms.class_rv_fluct_s_db")), "Ku": float(P.get("cms.class_rv_fluct_ku_db"))}}
SEP_KM = float(P.get("cms.sep_km"))
CLASS_EXCLUDED = frozenset(str(c) for c in P.get("cms.class_excluded"))   # (ST: a test object, user 13 Dec)
SEP_WINDOW_S = float(P.get("cms.sep_window_s"))
DEFAULT_IDENTITY = str(P.get("cms.default_identity"))
ORT_LEVEL = int(P.get("cms.ort_level"))           # (ORT, user 16 December 2026)
ORT_WINDOW_S = float(P.get("cms.ort_window_s"))
ORT_RANGE_KM = float(P.get("cms.ort_range_km"))
ORT_BLOCK_SIDE = bool(P.get("cms.ort_block_side"))
ORT_CLASS = str(P.get("cms.ort_class"))
ORT_CONFIRM_CYCLES = int(P.get("cms.ort_confirm_cycles"))    # (ORT-H P5)
# (ORT-H P5 option b, user 16 December 2026) the delay before a provisional ORT is withdrawn: an own RV's motor burn (the
# fire control knows its own RVs' motor; the radar track lags a 25 g boost, the link test fails until burn-out: 11-15 s
# association delays in TEST_MOON_MASS_RAID) then ort_confirm_cycles CMS cycles
ORT_BURN_S = float(P.get("sim.rv_launch.motor_dv_mps")) / float(P.get("sim.rv_launch.motor_accel_mps2"))
ORT_CONFIRM_S = ORT_BURN_S + ORT_CONFIRM_CYCLES * CMS_PERIOD_S
ORT_IDENTITY = "friendly"                          # (O4: "AMI", one of MANUAL_IDENTITIES)
if not int(P.get("tool.loop.track_tws_max_level")) < ORT_LEVEL < th.n_levels() - 1:
    raise ValueError(f"{P.path}: cms.ort_level {ORT_LEVEL} must be a Ku level below the top one (O1: never at the max)")
FLUCT_SD_DB = {"SW0": 0.0, "SW1/2": 5.57, "SW3/4": 3.49}     # spread in dB of the steady / chi2(2) / chi2(4) laws
# MANUAL-ID (user, 14 December 2026): the identities the operator may give a track by hand (names, in the order of the
# TAC DISP menu); each must be a threat.identity_weight key (the scoring reads it)
MANUAL_IDENTITIES = ("friendly", "hostile", "suspect", "neutral", "unknown")
_missing = [i for i in MANUAL_IDENTITIES if i not in th.identity_weights()]
if _missing:
    raise ValueError(f"{P.path}: threat.identity_weight lacks {', '.join(_missing)} (cms.MANUAL_IDENTITIES)")
_MANUAL_CLASSES: Optional[tuple] = None


def manual_classes() -> tuple:
    """MANUAL-CHAR (user, 14 December 2026): the classes the operator may give a track by hand, in the order of the TAC
    DISP menu: the classes the CMS can propose (the target library [targets.*] minus cms.class_excluded, class_library),
    each checked to have a threat.class_weight (the scoring reads it). Read once (the radar model loaded on demand)."""
    global _MANUAL_CLASSES
    if _MANUAL_CLASSES is None:
        names = tuple(c.name for c in class_library())
        lack = [c for c in names if c not in th.class_weights()]
        if lack:
            raise ValueError(f"{P.path}: threat.class_weight lacks {', '.join(lack)} (cms.manual_classes)")
        _MANUAL_CLASSES = names
    return _MANUAL_CLASSES


@dataclass(frozen=True)
class ClassModel:
    """What the CMS knows of a class of the library ([targets.*]): its expected RCS per band and spread (dB), its
    fluctuation's spread, whether it can manoeuvre, its largest closing speed (km/s)."""
    name: str
    rcs_db: Dict[str, float]
    sd_db: float
    fluct_sd_db: Dict[str, float]
    powered: bool
    v_max_kmps: float


def class_library() -> List[ClassModel]:
    from radar.rf import radar_model as rm
    out = []
    for name, t in rm.TARGETS.items():
        if name in CLASS_EXCLUDED:                  # (never a class the radar meets: user, 13 December 2026)
            continue
        asp = np.asarray(t.aspect_rcs_db, float)
        a_mean, a_sd = (float(asp.mean()), float(asp.std())) if asp.size else (0.0, 0.0)
        rk = t.rcs_ku_m2 if t.rcs_ku_m2 is not None else t.rcs_m2
        if name == "RV":                            # (user, 20 December 2026: a guided RV shows its nose, FR_truth; the
            out.append(ClassModel(name, {"S": RV_CLASS["S"], "Ku": RV_CLASS["Ku"]}, RV_CLASS["sd"],   # radar model's
                                  dict(RV_CLASS["fluct"]), float(t.accel_max_mps2) > 0.0, 1e-3 * float(t.v_close_mps)))
            continue                                # RV, aspect-averaged, is kept for the radar's own use)
        out.append(ClassModel(name, {"S": 10.0 * math.log10(t.rcs_m2) + a_mean, "Ku": 10.0 * math.log10(rk) + a_mean},
                              math.hypot(float(t.rcs_spread_db), a_sd),
                              {"S": FLUCT_SD_DB.get(str(t.fluct_s), 5.57), "Ku": FLUCT_SD_DB.get(str(t.fluct_ku), 5.57)},
                              float(t.accel_max_mps2) > 0.0, 1e-3 * float(t.v_close_mps)))
    return out


def classify(char: Mapping[str, object], library: List[ClassModel], manoeuvred: bool) -> Dict[str, float]:
    """(G2) The CMS's class probabilities from the radar's measures (Bayes, equal priors, floor CLASS_FLOOR):
    RCS mean per band against the class's (its spread and the mean's error), the RCS spread against the class's
    fluctuation, a manoeuvre seen rules out the unpowered classes, a speed above a class's v_close rules it out."""
    logl = {}
    for c in library:
        ll = 0.0
        for b, key in (("S", "rcs_s"), ("Ku", "rcs_ku")):
            m, sd, n = char.get(key) or (None, None, 0)
            if m is None or n < 1:
                continue
            fl = math.hypot(c.fluct_sd_db[b], MEAS_SD_DB)
            var = c.sd_db ** 2 + fl ** 2 / n
            ll += -0.5 * (float(m) - c.rcs_db[b]) ** 2 / var - 0.5 * math.log(var)
            if sd is not None and n >= 3:
                s_sd = max(fl / math.sqrt(2.0 * (n - 1)), 0.3)
                ll += -0.5 * ((float(sd) - fl) / s_sd) ** 2 - math.log(s_sd)
        if manoeuvred and not c.powered:
            ll += math.log(CLASS_EPS)
        sp, ssp = char.get("speed_kmps"), char.get("sigma_speed_kmps")
        if sp is not None and ssp is not None and float(sp) - 3.0 * float(ssp) > c.v_max_kmps:
            ll += math.log(CLASS_EPS)
        logl[c.name] = ll
    mx = max(logl.values())
    p = {k: math.exp(v - mx) for k, v in logl.items()}
    tot = sum(p.values())
    p = {k: v / tot for k, v in p.items()}
    low = {k for k, v in p.items() if v < CLASS_FLOOR}             # the floor, the rest shared in proportion
    for _ in range(len(p)):
        rest = 1.0 - CLASS_FLOOR * len(low)
        hi = sum(v for k, v in p.items() if k not in low)
        q = {k: (CLASS_FLOOR if k in low else v * rest / max(hi, 1e-300)) for k, v in p.items()}
        more = {k for k, v in q.items() if v < CLASS_FLOOR} - low
        if not more:
            break
        low |= more
    return {k: q[k] for k in sorted(q)}


@dataclass(frozen=True)
class TrackReport:
    """What the radar sends the CMS of one track: its own estimate, never Truth (ship frame, km, km/s)."""
    tid: int
    r_km: tuple
    v_kmps: tuple
    sigma_pos_km: float                 # 1-sigma position uncertainty (transverse)
    class_probs: Mapping[str, float]    # the radar's characterisation (until gap G: the volume's sizing class)
    level: int                          # the level it holds now
    char: Mapping[str, object] = None   # (G1) the radar characterisation: measures only (radar/loop/track.py)
    age_s: float = math.inf             # (G3) time since the track's birth


@dataclass(frozen=True)
class Verdict:
    """The CMS's answer for one track."""
    level: int
    drop: str = ""                      # "" or the reason the CMS gives up the track (threat.LOW_THREAT)
    score: float = math.nan
    class_probs: Optional[Mapping[str, float]] = None     # (G2) the CMS's probable classes, for the display
    identity: str = ""                  # the CMS's classification (pending until its rules or the operator's)
    manual: bool = False                # (MANUAL-ID) identity is the operator's, not the CMS's own
    system_identity: str = ""           # (MANUAL-ID) the CMS's own identity (what a removal of the manual one shows)
    class_manual: bool = False          # (MANUAL-CHAR) class_probs is the operator's class at 1.0, not the CMS's own
    system_probs: Optional[Mapping[str, float]] = None    # (MANUAL-CHAR) the CMS's own probable classes
    ort: bool = False                   # (ORT) an own RV track: level, identity and class the system's, fixed
    link_level: bool = False            # (UL-LEVEL) level the one its live link carries, not computed
    ort_info: str = ""                  # (ORT-H D1) "provisional (launch t = x s)" / "confirmed (LNK nn)"


class ProvisionalCMS:
    """The threat levels of the play until the real CMS: evaluate(t, reports) -> {tid: Verdict}."""

    def __init__(self) -> None:
        self.low_since: Dict[int, Optional[float]] = {}
        self.down_since: Dict[int, float] = {}          # (hold_down_s) track -> the instant its level first asked to go down
        self.manoeuvred: Dict[int, bool] = {}            # (G2) a manoeuvre once seen stays seen
        self.t_sep: Dict[int, float] = {}                # (G3) the instant of a track's separation event
        self.seen: set = set()
        self.library = class_library()
        self.sep_mates: Dict[int, set] = {}              # (TM-1) the tracks a separation cue was raised with
        self.held: set = set()                           # (TM-1, D10) lost tracks the radar keeps: memory kept
        self.manual: Dict[int, str] = {}                 # (MANUAL-ID) the operator's identity per track
        self.own: Dict[int, str] = {}                    # (MANUAL-ID) the CMS's own identity, last evaluated
        self.linked: Dict[int, str] = {}                 # (UL-CORR C5) the identity a track's associated uplink object sends
        self.link_level: Dict[int, int] = {}             # (UL-LEVEL) the level a track's live link carries: imposed
        self.manual_class: Dict[int, str] = {}           # (MANUAL-CHAR) the operator's class per track
        self.own_probs: Dict[int, Dict[str, float]] = {}   # (MANUAL-CHAR) the CMS's own probable classes, last evaluated
        self.ort: Dict[int, tuple] = {}                 # (ORT) own RV tracks: tid -> the launch's key
        self.ort_taken: Dict[tuple, int] = {}           # (ORT) tracks given to each launch so far
        self.ort_since: Dict[int, float] = {}           # (ORT-H P5) the instant a provisional ORT became one
        self.ort_ended: Dict[int, str] = {}             # (ORT-H D2) why an ORT was withdrawn (read once by the tracker)
        self.link_own: Dict[int, tuple] = {}            # (ORT-H A1) the tracker's: tid -> (link number, own, live)

    def is_ort(self, tid: int) -> bool:
        """(ORT) Track tid is an own RV track."""
        return int(tid) in getattr(self, "ort", {})

    def ort_state(self, tid: int) -> str:
        """(ORT-H) "confirmed" (associated with an own RV's link object), "provisional" (the launch window), "" (none)."""
        key = getattr(self, "ort", {}).get(int(tid))
        return "" if key is None else "confirmed" if key[0] == "lnk" else "provisional"

    def ort_info(self, tid: int) -> str:
        """(ORT-H D1) The Info text of an ORT's state."""
        key = getattr(self, "ort", {}).get(int(tid))
        if key is None:
            return ""
        if key[0] == "lnk":
            return f"confirmed (LNK {int(key[1]):02d})"
        if key[0] == "re":
            return f"provisional (LNK {int(key[1]):02d} no longer matches)"
        return f"provisional (launch t = {float(key[0]):.1f} s)"

    def _ort_release(self, tid: int, why: str = "") -> None:
        """(ORT-H P3) Track tid no longer an ORT: its launch's place given back; why kept for the tracker's event."""
        key = self.ort.pop(int(tid), None)
        self.ort_since.pop(int(tid), None)
        if key is not None and key[0] not in ("lnk", "re") and self.ort_taken.get(key, 0) > 0:
            self.ort_taken[key] -= 1
        if key is not None and why:
            self.ort_ended[int(tid)] = why

    def set_manual(self, tid: int, identity: Optional[str]) -> None:
        """(MANUAL-ID, user 14 December 2026) The operator's classification of track tid (one of MANUAL_IDENTITIES):
        it overrides the CMS's own identity in the threat scoring from the next evaluation on; None or "": removed
        (the CMS's own identity back). (ORT) Refused for an own RV track (its identity is the system's)."""
        if self.is_ort(tid):
            return
        if identity:
            if identity not in MANUAL_IDENTITIES:
                raise ValueError(f"manual identity {identity!r}: one of {', '.join(MANUAL_IDENTITIES)}")
            self.manual[int(tid)] = str(identity)
        else:
            self.manual.pop(int(tid), None)

    def system_identity(self, tid: int) -> str:
        """(MANUAL-ID) The CMS's own identity of track tid at its last evaluation ("pending" before any)."""
        return self.own.get(int(tid), "pending")

    def set_manual_class(self, tid: int, cls: Optional[str]) -> None:
        """(MANUAL-CHAR, user 14 December 2026) The operator's characterisation of track tid (one of manual_classes()):
        that class at 1.0 replaces the CMS's class probabilities from the next evaluation on; None or "": removed (the
        CMS's own probabilities back). (ORT) Refused for an own RV track."""
        if self.is_ort(tid):
            return
        if cls:
            if cls not in manual_classes():
                raise ValueError(f"manual class {cls!r}: one of {', '.join(manual_classes())}")
            self.manual_class[int(tid)] = str(cls)
        else:
            self.manual_class.pop(int(tid), None)

    def system_probs(self, tid: int) -> Optional[Dict[str, float]]:
        """(MANUAL-CHAR) The CMS's own class probabilities of track tid at its last evaluation (None before any)."""
        p = getattr(self, "own_probs", {}).get(int(tid))
        return None if p is None else dict(p)

    def merged(self, keep: int, gone: int) -> None:
        """(TM-1, M4) The radar merged track gone into track keep (one object): keep's memory kept (a manoeuvre seen by
        either stays seen), gone's forgotten; the separation cue the pair raised is withdrawn (no cue for a merged
        pair). (MANUAL-ID) keep keeps its manual identity, else takes gone's; gone's is forgotten. (MANUAL-CHAR) the
        same for the manual class. (ORT, O7) keep stays an ORT only when gone was one too."""
        ort = getattr(self, "ort", None)
        if ort is not None:
            if keep in ort and gone not in ort:
                self._ort_release(keep)
            self._ort_release(gone)                     # (ORT-H P3: the merged one's place given back)
        for man in (getattr(self, "manual", None), getattr(self, "manual_class", None)):
            if man is not None and gone in man:
                man.setdefault(keep, man[gone])
        self.manoeuvred[keep] = self.manoeuvred.get(keep, False) or self.manoeuvred.get(gone, False)
        mates = self.sep_mates.get(keep, set())
        mates.discard(gone)
        if not mates:
            self.t_sep.pop(keep, None)
            self.sep_mates.pop(keep, None)
        for d in (self.low_since, self.manoeuvred, self.t_sep, self.sep_mates, getattr(self, "manual", {}),
                  getattr(self, "own", {}), getattr(self, "manual_class", {}), getattr(self, "own_probs", {})):
            d.pop(gone, None)
        for m in self.sep_mates.values():
            m.discard(gone)
        self.seen.discard(gone)

    def evaluate(self, t_s: float, reports: List[TrackReport], launches: Optional[List[Mapping]] = None
                 ) -> Dict[int, Verdict]:
        """launches (ORT): the ownship's launches made so far ({t_s, n, block}, the fire control's log)."""
        out: Dict[int, Verdict] = {}
        live = set()
        self._own_rvs(t_s, reports, launches or [])
        self._separations(t_s, reports)
        for rp in reports:
            live.add(rp.tid)
            if self.is_ort(rp.tid):                     # (ORT) the system's verdict, not computed
                fixed = {ORT_CLASS: 1.0}
                self.own[rp.tid], self.own_probs[rp.tid] = ORT_IDENTITY, dict(fixed)
                self.low_since.pop(rp.tid, None)
                out[rp.tid] = Verdict(ORT_LEVEL, "", math.nan, dict(fixed), ORT_IDENTITY, False, ORT_IDENTITY,
                                      False, dict(fixed), True, ort_info=self.ort_info(rp.tid))
                continue
            probs = rp.class_probs
            if rp.char:                                  # (G2) the CMS's own classification of the radar's measures
                mr = rp.char.get("manoeuvre_ratio")
                self.manoeuvred[rp.tid] = self.manoeuvred.get(rp.tid, False) or (mr is not None and mr > 1.0)
                probs = classify(rp.char, self.library, self.manoeuvred[rp.tid])
            own_p = dict(probs)                                # (MANUAL-CHAR: the operator's class replaces the CMS's)
            if hasattr(self, "own_probs"):
                self.own_probs[rp.tid] = own_p
            mcls = getattr(self, "manual_class", {}).get(rp.tid)
            if mcls:
                probs = {mcls: 1.0}
            ch = rp.char or {}
            ts = self.t_sep.get(rp.tid)
            own = DEFAULT_IDENTITY if rp.char else "pending"
            own = getattr(self, "linked", {}).get(rp.tid) or own   # (UL-CORR C5: the link's identity, the system's own;
            #                                                        the operator's manual identity still overrides)
            man = getattr(self, "manual", {}).get(rp.tid)      # (MANUAL-ID: the operator's overrides the CMS's)
            if hasattr(self, "own"):
                self.own[rp.tid] = own
            ident = man or own
            tv = th.TrackView(r_km=rp.r_km, v_kmps=rp.v_kmps, class_probs=probs,
                              sigma_dcpa_km=rp.sigma_pos_km, identity=ident,
                              accel_z=float(ch.get("manoeuvre_z") or 0.0),
                              t_since_separation_s=None if ts is None else t_s - ts)
            thr = th.score(tv)
            prev = min(int(rp.level), th.n_levels() - 1)
            lev = th.level_of(thr.score, prev)
            hd = float(P.get("threat.hold_down_s"))
            if lev < prev and hd > 0.0:                  # (hold_down_s) down only once the lower level has held this long
                since = self.down_since.setdefault(rp.tid, t_s)
                if t_s - since < hd:
                    lev = prev
                else:
                    self.down_since.pop(rp.tid, None)
            else:
                self.down_since.pop(rp.tid, None)
            if lev == th.n_levels() - 1 and th.max_level() > lev and self._l10(rp, thr, probs):
                lev = th.max_level()
            ls = th.low_since(self.low_since.get(rp.tid), t_s, thr.score)
            self.low_since[rp.tid] = ls
            drop = th.LOW_THREAT if (ls is not None and t_s - ls >= float(P.get("threat.t_drop_s"))
                                     and not th.protected(lev)) else ""
            ll = getattr(self, "link_level", {}).get(rp.tid)
            if ll is not None:                           # (UL-LEVEL N3-N5) the link's level: no hysteresis, no low-threat
                lev, drop = min(max(int(ll), 0), th.n_levels() - 2), ""     # cut, never the top level nor L10
                self.low_since.pop(rp.tid, None)
            out[rp.tid] = Verdict(lev, drop, float(thr.score), dict(probs), ident, bool(man), own, bool(mcls), own_p,
                                  link_level=ll is not None)
        live |= set(getattr(self, "held", ()))          # (TM-1, D10) a lost track kept by the radar: its memory kept
        for tid in [k for k in self.low_since if k not in live]:
            del self.low_since[tid]
        for tid in [k for k in self.down_since if k not in live]:
            del self.down_since[tid]
        # (MANUAL-ID / MANUAL-CHAR: a dropped track, neither reported nor held, loses its manual identity and class)
        for d in (self.manoeuvred, self.t_sep, self.sep_mates, getattr(self, "manual", {}), getattr(self, "own", {}),
                  getattr(self, "manual_class", {}), getattr(self, "own_probs", {})):
            for tid in [k for k in d if k not in live]:
                del d[tid]
        for tid in [k for k in getattr(self, "ort", {}) if k not in live]:
            self._ort_release(tid)                       # (ORT-H P3: an ended ORT's place given back)
        for tid in [k for k in getattr(self, "ort_ended", {}) if k not in live]:
            del self.ort_ended[tid]
        self.seen &= live
        return out

    def _own_rvs(self, t_s: float, reports: List[TrackReport], launches: List[Mapping]) -> None:
        """(ORT, option A; ORT-H) The link first: a track associated with an own RV's link object a confirmed ORT (A1),
        a provisional one associated with another link object withdrawn (A2), a confirmed one no longer matching its
        link provisional again (A3; one whose link stopped sending kept). Then the tracks the CMS sees for the first
        time given, provisional, to the ownship's launches: born at most ORT_WINDOW_S after a launch, closer than
        ORT_RANGE_KM, opening, on its block's side (ORT_BLOCK_SIDE), at most n per launch; the most recent launch with
        room first (P2), the tracks in their birth order (deterministic). A launch's key: (its instant, its rank among
        the launches of that instant). Last, a provisional ORT never confirmed after ORT_CONFIRM_S (an own RV's burn
        then ORT_CONFIRM_CYCLES CMS cycles) withdrawn (P5)."""
        lo = getattr(self, "link_own", {})
        here = {rp.tid for rp in reports}
        for tid in sorted(here):
            ln = lo.get(tid)
            st = self.ort_state(tid)
            if ln is not None and ln[1]:                 # (A1) associated (or kept, its link gone) with an own RV's
                if st != "confirmed":
                    self._ort_release(tid)
                    self.ort_ended.pop(tid, None)
                    self.ort[tid] = ("lnk", int(ln[0]))
                    self.manual.pop(tid, None)           # (O4, O5)
                    self.manual_class.pop(tid, None)
                elif self.ort[tid][1] != ln[0]:          # (A1) a confirmed ORT follows its new own-RV link
                    self.ort[tid] = ("lnk", int(ln[0]))
            elif ln is not None and ln[2] and st:         # (A2) associated with another link object
                self._ort_release(tid, f"associated with LNK {int(ln[0]):02d}, not an own RV")
            elif ln is None and st == "confirmed":        # (A3) no longer matches its own RV's link: provisional
                self.ort[tid] = ("re", self.ort[tid][1])
                self.ort_since[tid] = float(t_s)
        self.seen |= {tid for tid in here if self.ort_state(tid)}    # (no first-sight call for a confirmed one)
        if launches:
            self._first_sight(t_s, reports, launches)
        lim = ORT_CONFIRM_S - 1e-6
        for tid in sorted(here):
            if self.ort_state(tid) == "provisional" and t_s - self.ort_since.get(tid, t_s) >= lim:
                self._ort_release(tid, f"never associated with an own RV's link in {ORT_CONFIRM_S:.1f} s")

    def _first_sight(self, t_s: float, reports: List[TrackReport], launches: List[Mapping]) -> None:
        """(ORT P1, P2) The provisional ORTs given at first sight by the launch window."""
        keyed, rank = [], {}
        for la in sorted(launches, key=lambda a: float(a["t_s"])):
            t = float(la["t_s"])
            rank[t] = rank.get(t, -1) + 1
            keyed.append(((t, rank[t]), int(la.get("n", 1)), str(la.get("block", "auto"))))
        keyed.reverse()                                  # (ORT-H P2: the most recent launch first)
        new = sorted((rp for rp in reports if rp.tid not in self.seen), key=lambda rp: (t_s - rp.age_s, rp.tid))
        for rp in new:
            r, v = np.asarray(rp.r_km, float), np.asarray(rp.v_kmps, float)
            if float(np.linalg.norm(r)) > ORT_RANGE_KM or float(r @ v) <= 0.0:
                continue
            born = t_s - rp.age_s
            for key, n, block in keyed:
                if not 0.0 <= born - key[0] <= ORT_WINDOW_S or self.ort_taken.get(key, 0) >= n:
                    continue
                if ORT_BLOCK_SIDE and block in ("+Y", "-Y") and (r[1] > 0.0) != (block == "+Y"):
                    continue
                self.ort[rp.tid] = key
                self.ort_since[rp.tid] = float(t_s)
                self.ort_taken[key] = self.ort_taken.get(key, 0) + 1
                self.manual.pop(rp.tid, None)            # (O4, O5: the operator's choices refused from now on)
                self.manual_class.pop(rp.tid, None)
                break

    def _separations(self, t_s: float, reports: List[TrackReport]) -> None:
        """(G3) A track the CMS sees for the first time, born less than SEP_WINDOW_S ago within SEP_KM of a track it
        already knew: a separation (the cue on the daughter and on the mother)."""
        old = [rp for rp in reports if rp.tid in self.seen]
        for rp in reports:
            if rp.tid in self.seen:
                continue
            self.seen.add(rp.tid)
            if rp.age_s > SEP_WINDOW_S:
                continue
            r = np.asarray(rp.r_km, float)
            for m in old:
                if float(np.linalg.norm(np.asarray(m.r_km, float) - r)) <= SEP_KM:
                    self.t_sep[rp.tid] = self.t_sep[m.tid] = float(t_s)
                    self.sep_mates.setdefault(rp.tid, set()).add(m.tid)
                    self.sep_mates.setdefault(m.tid, set()).add(rp.tid)

    @staticmethod
    def _l10(rp: TrackReport, thr, probs: Optional[Mapping[str, float]] = None) -> bool:
        if float((probs if probs is not None else rp.class_probs).get(L10_CLASS, 0.0)) < P_MIN:
            return False
        r = float(np.linalg.norm(np.asarray(rp.r_km, float)))
        return r < L10_RANGE_KM or (thr.closing and 0.0 < thr.t_cpa_s < L10_TCPA_S)
