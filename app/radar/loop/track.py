#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK -- the tracks of the play (radar skeleton gap F, framing F1-F12 accepted by the user on 12 December 2026,
Documentation/tracking/Tracking_domain_specification.md section 6; values [D]).

One manager shared by both engines, owned by the confirmation manager (radar/loop/confirm.py) and wired like it: its Ku
update looks are tasks injected in the faces' queues at manager cycles; everything it decides is decided in the
engine's judging order, with the confirmation manager's generator: the two engines give the same tracks.
  - Opening (F2): a confirmation that succeeds opens a track: position from its measured direction and range, the
    radial velocity measured, the transverse velocity uncertain (the volume's sizing class, trackmodel.init_vt_sigma:
    never an identity).
  - Filter (F3): constant velocity, 6 states (km, km/s) in inertial axes centred on the ship, white acceleration noise
    of the sizing class (trackmodel.manoeuvre sigma); measures: direction + range as a position, radial velocity as a
    linearised row (Ku only).
  - Level (F4): the CMS's (cms/cms.py), never the radar's; a new track starts at [cms] start_level until the CMS's
    first answer; the CMS evaluates every [cms] period_s, its answer applies latency_s later.
  - Modes (F5): level <= tool.loop.track_tws_max_level: TWS, held by the S detections of the search associated with it
    (rule B1: only if its volume's revisit is at most the level's period, and while it is inside its volume); else
    active Ku: a P3 Ku look at the level's period from the face that sees the predicted position (natural hand-over),
    the origin volume's Ku confirmation look (the plan's Ku waveform, its margin), the Ku confirmation's outcome law.
  - Misses (F6): a missed Ku update retried once at the next cycle; lost after tool.loop.track_misses_lost consecutive
    misses (TWS: that many revisits of its volume without an associated detection) or when the predicted angular
    uncertainty passes tool.loop.track_lost_hpbw beamwidths.
  - Association (F7): an S detection in a track's gate (the larger of track_gate_sigma sigmas of the innovation and one
    S beamwidth, range: the same sigmas or confirmed_gate_range_cells cells) updates the nearest track and is not
    confirmed again.
  - Drop (F8): out of the domain of interest (the radar's own), or the CMS's low-threat cut-off.
  - Manoeuvres (TM-1, Documentation/tracking/Track_manoeuvre_study.md, decisions D1-D10 accepted by the user on 13 December
    2026): M1 every gate (S association, Ku update's range gate, re-offer) adds the manoeuvre envelope
    0.5 a_g dt^2 (dt since the last update, capped at track_gate_dt_max_s), the Ku update sent as the cluster when
    the envelope across passes track_cluster_env_hpbw; M2 a position update whose normalised innovation passes the
    track_manoeuvre_p quantile inflates the covariance by the envelope first and raises the process noise to
    a_g / sqrt(3) for track_manoeuvre_hold_s (the "manoeuvre" event); M4 two live tracks within the track_merge_p
    chi-square (6 dof) for track_merge_cycles CMS cycles are one object: the older kept with its number, level,
    identity and classes, the younger "merged into Tn" (never two tracks updated by two plots of one look); M3 a
    confirmed plot inside a live track's gate updates it instead of opening a track (not a track updated by another
    plot within track_split_window_s: two objects resolved); D10 a lost track's prediction kept
    track_gate_dt_max_s (not drawn, no Ku time): a confirmed plot in its gate takes its number back.
    Radar data only: the gates, the tests and the merge use the tracks' own measures and filters, never Truth.
  - ORT (own RV track, user 16 December 2026, O1-O9): the CMS gives a new track to one of the ownship's launches
    (inputs.own_launches: the fire control's log, never Truth); an ORT is always in active Ku tracking at
    cms.ort_level, its identity friendly and its class the system's; the operator's classification,
    characterisation and AT choice refused; a merge with a track that is not an ORT ends it (O7).
  - Data link (user, 16 December 2026, D1-D10, radar/loop/datalink.py): every opening and update of a track publishes
    its state extrapolated to the decision instant, a merge the kept track's state, a change of the identity or
    the most probable class sent (CMS verdict or operator) or an ORT's end its state at once (I1-I5), its end (or its becoming an ORT)
    a "drop" (merged_into: the kept track, else -1) (TrackManager.link, drained with drain_link); an ORT is never
    sent. Reads the navigation only (the ship's own orbit), draws nothing.
Not in this version (F12): multiple hypotheses, split handling (parent / child: TM-3), the ownship's own motion in
the prediction (TM-2), deception verification, adaptive revisit; the volumes in a frame other than the ship's tested
in the plan's frame (no rotation since the plan).
"""
from __future__ import annotations

import itertools
import math
import os
import types
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from cms import threat as th
from radar.track import tracking as trk
from radar.track import trackmodel as tm_
from infra.params import P

RANGE_CELL_KM_MHZ = float(P.get("tool.display.range_cell_km_mhz"))   # (audit 2 L4: a rounded c / 2 in km x MHz)

from .datalink import RV_PERIOD_S

from cms import cms as cms_
from .interface import C_KMPS, Look

TWS_MAX_LEVEL = int(P.get("tool.loop.track_tws_max_level"))
MISSES_LOST = int(P.get("tool.loop.track_misses_lost"))
RV_HIST_LEN = int(math.ceil(float(P.get("sim.stream.lead_s")) / RV_PERIOD_S)) + 2   # (RV-3: covers the truth's lead)
LOST_HPBW = float(P.get("tool.loop.track_lost_hpbw"))
LOST_FRESH_PERIODS = float(P.get("tool.loop.track_lost_fresh_periods"))
KU_FALLBACK = bool(P.get("tool.loop.track_ku_fallback"))
KU_FALLBACK_RETURN = bool(P.get("tool.loop.track_ku_fallback_return"))
GATE_SIGMA = float(P.get("tool.loop.track_gate_sigma"))
GATE_RANGE_CELLS = float(P.get("tool.loop.confirmed_gate_range_cells"))
MERGE_HPBW = float(P.get("tool.loop.merge_hpbw"))
INIT_DT_S = float(P.get("tool.loop.track_init_dt_s"))
CLUSTER_HPBW = float(P.get("tool.loop.track_cluster_hpbw"))
RCS_WINDOW = int(P.get("tool.loop.char_rcs_window"))
NIS_WINDOW = int(P.get("tool.loop.char_nis_window"))
NIS_P = float(P.get("tool.loop.char_nis_p"))
# (TM-1, Track_manoeuvre_study.md D2-D9, user 13 December 2026)
GATE_ACCEL_KMPS2 = 1e-3 * float(P.get("tool.loop.track_gate_accel_mps2"))
GATE_DT_MAX_S = float(P.get("tool.loop.track_gate_dt_max_s"))
CLUSTER_ENV_HPBW = float(P.get("tool.loop.track_cluster_env_hpbw"))
MANOEUVRE_P = float(P.get("tool.loop.track_manoeuvre_p"))
MANOEUVRE_HOLD_S = float(P.get("tool.loop.track_manoeuvre_hold_s"))
MANOEUVRE_SA_KMPS2 = GATE_ACCEL_KMPS2 / math.sqrt(3.0)
MERGE_P = float(P.get("tool.loop.track_merge_p"))
MERGE_CYCLES = int(P.get("tool.loop.track_merge_cycles"))
BIAS_MRAD = float(P.get("confirmation.bias_mrad"))                # (UL-CORR: the radar's residual pointing bias per axis)
from radar.rf.environment import ARRAY_FROM_CG_M as _ARRAY_M          # (F1: the apertures' place on the ship, ship frame)
# (RT-PERF P9) the stamps of the characterisation windows' changes (Track.win): one counter per process, started at
# a random value so that the tracks of a manager built in another process never share one
_WIN = itertools.count((int.from_bytes(os.urandom(6), "little") << 16) | 1)
ARRAY_KM = 1e-3 * np.asarray(_ARRAY_M, float)                     # centre of gravity -> apertures, km
LINK_CORR_P = float(P.get("tool.loop.link_corr_p"))              # (UL-CORR C1-C3, user 16 December 2026)
LINK_VEL_FLOOR_KMS = 1e-3 * float(P.get("tool.loop.link_corr_vel_floor_mps"))
LINK_CORR_CYCLES = int(P.get("tool.loop.link_corr_cycles"))
LINK_BREAK_CYCLES = int(P.get("tool.loop.link_break_cycles"))
SPLIT_WINDOW_S = float(P.get("tool.loop.track_split_window_s"))
VR_OPEN_SIGMA_KMPS = float(P.get("tool.display.loop.track_vr_open_sigma_kmps"))   # radial velocity at the opening (F2)
K_ML_KU = float(rm.angle_k_tx("Ku"))
# (performance, 22 December 2026) TrackManager._gate_far, the sure-miss test before a gate: numerical slacks of its
# bounds (not model values: any value above the rounding of a few float sums gives the same gates; a larger one only
# sends more tracks to the full test); GATE_PREFILTER False: every track by the full test (the check of the test)
GATE_PREFILTER = True
GATE_PRE_REL = 1e-6
GATE_PRE_KM = 1e-6
GATE_PRE_DEG = 1e-4


_FACE_FR = [tuple(tuple(float(c) for c in v) for v in mo.face_frame(p_)) for p_ in mo.FACE_PHI]
_COS_TILT = math.cos(math.radians(rm.SECTOR_TILT_DEG))
_SIN_TILT = math.sin(math.radians(rm.SECTOR_TILT_DEG))
_SIN_LIM = math.sin(math.radians(rm.SECTOR_RADIUS_DEG))


def _face_of_scalar(dx: float, dy: float, dz: float) -> Tuple[int, float]:
    """radar.plan.optimizer.face_of for one direction (the same rule, in floats: the owner face and its cos(theta))."""
    own, w_own = -1, 0.0
    for k, (n, eu, ev) in enumerate(_FACE_FR):
        w = dx * n[0] + dy * n[1] + dz * n[2]
        u = dx * eu[0] + dy * eu[1]
        v = dx * ev[0] + dy * ev[1] + dz * ev[2]
        if (w > 0 and abs(u) <= w * _COS_TILT - v * _SIN_TILT + 1e-12 and math.sqrt(u * u + v * v) <= _SIN_LIM
                and w > w_own):
            own, w_own = k, w
    return own, w_own


def observable_face(d_ship: np.ndarray, band: str, f_ghz: float, eps_win: Tuple[float, float]) -> Tuple[int, float]:
    """(Observability, user 13 December 2026) The face that can point at a ship-frame direction by the planner's own rule,
    and its cos(theta); (-1, 0.0) when none: the owner face (radar.plan.optimizer.face_of: the zone of minimal scan cut
    by the scan-limit cone), the band's scan limit at f_ghz (the Ku limit below the faces' S limit), the mission's eps
    window, and not masked by the structure (the blockage above ship.block_mask_db per pass, the planner's mask)."""
    d = np.asarray(d_ship, float)
    d = d / max(float(np.linalg.norm(d)), 1e-12)
    k, w = _face_of_scalar(float(d[0]), float(d[1]), float(d[2]))
    if k < 0:
        return -1, 0.0
    band_m = rm.BANDS[band]
    if math.degrees(math.acos(max(-1.0, min(1.0, w)))) > float(band_m.scan_limit_deg(f_ghz)) + 1e-9:
        return -1, 0.0
    eps = math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))
    if eps < eps_win[0] - 1e-9 or eps > eps_win[1] + 1e-9:
        return -1, 0.0
    from radar.rf import environment as env
    if float(env.block_loss_db(env.blockage(k, d[None, :], band)[0])[0]) > env.BLOCK_MASK_DB:
        return -1, 0.0
    return k, w


def track_prio(level: int) -> Tuple[int, int]:
    """P3, the higher level first (the Ku timeline holds no search: the confirmations P2 before)."""
    return 3, 100 - int(level)


@dataclass
class Track:
    tid: int
    sid: str                            # the volume that formed it (its Ku look, its revisit, its sizing class)
    t: float                            # instant of the state
    x: np.ndarray                       # (6,) km, km/s, inertial axes centred on the ship
    p: np.ndarray                       # (6, 6)
    sa_kmps2: float                     # white acceleration noise, 1 sigma per axis
    cls: str                            # the sizing class of its volume (its noise and initial uncertainty; never sent as a class)
    level: int
    mode: str = "ku"                    # "tws" | "ku"
    misses: int = 0
    retried: bool = False
    t_assoc: float = math.nan           # last update (S or Ku)
    ku_seen: bool = False               # (user, 20 December 2026) it has had at least one Ku update
    ku_hold: bool = False               # (user, 20 December 2026) fell back to Ku after S stopped associating it
    t_born: float = math.nan
    n_upd: int = 0
    gen: int = 0                        # the generation of its scheduled update (an older one is stale)
    k_next: int = -1                    # the cycle of its scheduled update
    status: str = "live"                # live | lost | dropped
    why: str = ""
    # (G1) the radar characterisation: measures only (never a class)
    rcs: Dict[str, deque] = field(default_factory=lambda: {"S": deque(maxlen=RCS_WINDOW),
                                                           "Ku": deque(maxlen=RCS_WINDOW)})
    nis: deque = field(default_factory=lambda: deque(maxlen=NIS_WINDOW))     # (normalised innovation, dof)
    cms_probs: Optional[Dict[str, float]] = None     # (G2) the CMS's probable classes (display only)
    cms_identity: str = "pending"       # the CMS's (or the operator's) classification (display, user 13 Dec 2026)
    manual: bool = False                # (MANUAL-ID) cms_identity is the operator's (the label's "M")
    class_manual: bool = False          # (MANUAL-CHAR) cms_probs is the operator's class at 1.0 (the class tag's "M")
    at_op: str = ""                     # (user, 15 December 2026) the operator's "force" / "prohibit" of the active
                                        # tracking (AT, Ku updates) whatever its level, class and identity; "" none
    job: int = -1                       # the confirmation that opened it (its S plots coloured as it)
    # (TM-1) manoeuvres, merges, re-acquisition
    t_man: float = -math.inf            # (M2) the last manoeuvre detection (raised noise until + MANOEUVRE_HOLD_S)
    merged: List[Tuple[int, float]] = field(default_factory=list)    # (M4) the tracks merged into it (number, t)
    t_lost: float = math.nan            # (D10) the instant it was lost (its prediction kept for re-acquisition)
    unobs: bool = False                 # (observability) its predicted direction no face can point at: coasting
    parent: Optional[int] = None        # (TM-3, D11, not set yet) the track it separated from
    ort: bool = False                   # (ORT) an own RV track (the CMS's verdict)
    ort_info: str = ""                  # (ORT-H D1) its state: "provisional (...)" / "confirmed (LNK nn)"
    win: int = field(default=0, compare=False)   # (RT-PERF P9) the stamp of the last change of rcs / nis (_WIN; 0:
                                        # none since built): the characterisation memo's key


class TrackManager:
    """The tracks of one session (both engines), owned by radar.loop.confirm.ConfirmManager (cm)."""

    def __init__(self, cm, mission: dict) -> None:
        self.cm = cm
        g = mission.get("global", {}) or {}
        self.secs = {s["id"]: trk._with_mission_settings(s, g) for s in mission.get("sectors", [])}
        self.di_km = th.di_radius_km(mission)
        self.eps_win = (float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0)))
        self.tracks: Dict[int, Track] = {}
        self.due_ev: Dict[int, List[tuple]] = {}            # cycle -> [(kind, payload)]
        self.runs: Dict[int, Tuple[int, float, float, float, float, float]] = {}   # run -> (tid, dur, r0, vr, t0, gate)
        self.cms = cms_.ProvisionalCMS()
        self.cms_cycle: Optional[int] = None                 # the next evaluation's cycle
        self.events: List[dict] = []                         # opened / lost / dropped / level / mode (drained)
        self.hits: List[dict] = []                           # the Ku updates' measures, the display's Ku plots (drained)
        self.link: List[dict] = []                           # the data link's messages (radar/loop/datalink.py, drained)
        self.rv_link: List[dict] = []                        # (RV-0.1/RV-3) the radar -> RV guidance feed, drained
        self.rv_engaged: set = set()                         # the track numbers engaged: targets of the ownship's
        self._rv_next = RV_PERIOD_S                          # RVs in flight (pushed by the sim); next emission multiple
        self._rv_hist: Dict[int, deque] = {}                 # (RV-3) tid -> recent states, flushed when engaged
        # (RT-PERF V3) tid -> (the measures' windows, characterisation()'s window statistics computed from them);
        # kept here, not on the Track (the snapshots carry the tracks), forgotten with the track (_end)
        self._char_memo: Dict[int, tuple] = {}
        self.looks_n = 0
        self._tid = 0
        self._sec_cache: Dict[str, tuple] = {}
        self._reset_tm1()
        self.n_face = np.array([np.array(mo.face_frame(p)[0], float) for p in mo.FACE_PHI])

    def _reset_tm1(self) -> None:
        """(TM-1) M4: consecutive CMS cycles under the merge threshold per pair (older, younger); D8: pairs never merged
        (updated by two plots of one look); the tracks updated per look (look id -> (t, tids)); D10: lost tracks kept;
        the counts of manoeuvre detections, re-offers, merges and re-acquisitions."""
        self.merge_streak: Dict[Tuple[int, int], int] = {}
        self.no_merge: Dict[Tuple[int, int], float] = {}     # pair -> the last look that updated both
        self._look_upd: Dict[int, Tuple[float, set]] = {}
        self.coast: Dict[int, Track] = {}
        self.link_up = True                               # (DATALINK UP) the ship transmits its tracks; off: nothing sent
        from .datalink import UplinkPicture
        self.ul = UplinkPicture()                         # (UL-CORR) the friendly objects' messages, as the ship holds them
        self.corr: Dict[int, int] = {}                    # (UL-CORR) track -> the link number associated with it
        self.corr_streak: Dict[Tuple[int, int], int] = {}  # (track, link) -> consecutive cycles passed, not yet associated
        self.corr_miss: Dict[int, int] = {}               # track -> consecutive cycles an associated pair failed
        self.corr_why = ""                                # (UL-CORR) why no pair could be tested at the last cycle, else ""
        self.corr_test: Dict[int, tuple] = {}             # track -> (link, chi-square or None, threshold, d pos km, d vel km/s, streak, cycles)
        self.link_state: Dict[int, tuple] = {}            # track -> (t, x, P) of its associated link, the state kept
        self.link_level: Dict[int, Tuple[int, int]] = {}  # (UL-LEVEL) track -> (level, link number) its live link's message
        self.own_links: set = set()                     # (ORT-H E2) the link numbers whose messages said "own" (own RVs)
        #                                                   carries: imposed by the CMS while associated, never kept after
        self.link_ident: Dict[int, tuple] = {}            # (UL-KEEP) track -> (identity, link number, t of its last message):
        #                                                   the identity a link gave it, kept after the link stops sending
        self.n_merged = self.n_reoffered = self.n_reacquired = self.n_manoeuvre = 0
        self.n_unobs = self.n_unobs_skips = 0             # (observability) entries in the state, looks not sent

    # ------------------------------------------------------------------------------------------- helpers
    def _sec(self, sid: str):
        """(sizing target, sigma_a km/s2, transverse velocity sigma km/s, revisit s) of a volume."""
        c = self._sec_cache.get(sid)
        if c is None:
            tgt = mo.sector_target(self.secs[sid])
            c = (tgt, tm_.manoeuvre(tgt)[0] * 1e-3, tm_.init_vt_sigma(tgt) * 1e-3,
                 float(self.secs[sid].get("rr_target_s", 1e9)))
            self._sec_cache[sid] = c
        return c

    @staticmethod
    def _predict(tr: Track, t: float) -> Tuple[np.ndarray, np.ndarray]:
        dt = float(t) - tr.t
        if dt == 0.0:
            return tr.x.copy(), tr.p.copy()
        f = np.eye(6)
        f[0:3, 3:6] = dt * np.eye(3)
        sa = tr.sa_kmps2 if tr.t > tr.t_man + MANOEUVRE_HOLD_S else max(tr.sa_kmps2, MANOEUVRE_SA_KMPS2)   # (M2)
        q2 = sa ** 2
        adt = abs(dt)
        q = np.zeros((6, 6))
        q[0:3, 0:3] = q2 * adt ** 3 / 3.0 * np.eye(3)
        q[0:3, 3:6] = q[3:6, 0:3] = q2 * adt ** 2 / 2.0 * np.sign(dt) * np.eye(3)
        q[3:6, 3:6] = q2 * adt * np.eye(3)
        return f @ tr.x, f @ tr.p @ f.T + q

    def _view(self, tr: Track, t: float) -> Tuple[np.ndarray, np.ndarray]:
        """(UL-CORR, user 16 December 2026) The state the ship keeps of a track at t: the associated link's (the friend
        knows better where it is: its last state at a CMS cycle, its sigmas, carried at constant velocity), else the
        radar's own estimate (_predict). The radar's filter goes on beside it, for the association's test."""
        ls = self.link_state.get(tr.tid)
        if ls is None:
            return self._predict(tr, t)
        t_l, x, p = ls
        dt = float(t) - t_l
        if dt == 0.0:
            return x.copy(), p.copy()
        f = np.eye(6)
        f[0:3, 3:6] = dt * np.eye(3)
        return f @ x, f @ p @ f.T

    def _advance(self, tr: Track, t: float) -> None:
        tr.x, tr.p = self._predict(tr, t)
        tr.t = float(t)

    @staticmethod
    def _ang_sigma_deg(x: np.ndarray, p: np.ndarray) -> float:
        r = float(np.linalg.norm(x[0:3]))
        d = x[0:3] / max(r, 1e-9)
        pp = p[0:3, 0:3]
        trans = max(float(np.trace(pp) - d @ pp @ d), 0.0) / 2.0
        return math.degrees(math.sqrt(trans) / max(r, 1e-9))

    @staticmethod
    def _vel_sigma_kms(p: np.ndarray) -> float:
        """(DL-SIGV, user 16 December 2026, V1) The velocity's 1-sigma per axis: sqrt(trace(P_vv) / 3), frame-free."""
        return math.sqrt(max(float(np.trace(p[3:6, 3:6])), 0.0) / 3.0)

    @staticmethod
    def _range_sigma_km(x: np.ndarray, p: np.ndarray) -> float:
        d = x[0:3] / max(float(np.linalg.norm(x[0:3])), 1e-9)
        return math.sqrt(max(float(d @ p[0:3, 0:3] @ d), 0.0))

    def _update_pos(self, tr: Track, d_in: np.ndarray, r_km: float, sig_deg: float, sig_r_km: float) -> None:
        """A measured direction (inertial, unit) and range at tr.t, linearised at the predicted position (range along
        the predicted direction, the two transverse offsets across it): a Cartesian point measure would carry the
        angle's error (hundreds of metres across) into the range (metres along) through the measure's own axes."""
        r = float(np.linalg.norm(tr.x[0:3]))
        d = tr.x[0:3] / max(r, 1e-9)
        a = np.cross(d, [0.0, 0.0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0.0, 0.0])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        c = max(float(d_in @ d), 1e-6)
        innov = np.array([r_km - r, r * float(d_in @ a) / c, r * float(d_in @ b) / c])
        h = np.zeros((3, 6))
        h[0, 0:3], h[1, 0:3], h[2, 0:3] = d, a, b
        st = r * math.hypot(math.radians(sig_deg), 1e-3 * BIAS_MRAD)   # (F2a: the residual bias, unknown to the
        #                                                                  tracker, counted as the measure's error)
        # (F3, user 16 December 2026) the range is taken along the PREDICTED direction: the range sphere is curved, a
        # transverse error of variance s2 per axis moves the range by e^2 / 2r (std ~ s2 / r): counted in the range
        # variance, else a 0.1 m range re-linearised about a turned direction collapsed a 2.6 km transverse sigma to
        # 50 m (TEST_MOON_MASS_RAID, FRIEND-1 at 1000 km); gone once the track is tight (s 100 m at 1000 km: 1 cm)
        c_t = h[1:3, 0:3] @ tr.p[0:3, 0:3] @ h[1:3, 0:3].T
        s2 = 0.5 * float(c_t[0, 0] + c_t[1, 1])
        rr = np.diag([sig_r_km ** 2 + (s2 / max(r, 1e-9)) ** 2, st ** 2, st ** 2])
        # (M2) manoeuvre detection on this update's normalised innovation: the covariance inflated by the envelope of
        # the time since the last update, then the update (the measure pulls the state onto the new trajectory); the
        # statistic kept for the CMS is the one before the inflation (what was measured)
        s_inv = np.linalg.inv(h @ tr.p @ h.T + rr)
        nis = float(innov @ s_inv @ innov)
        if nis > _chi2_ppf(MANOEUVRE_P, 3):
            dt = self._dt_env(tr, tr.t)
            tr.p[0:3, 0:3] += (0.5 * GATE_ACCEL_KMPS2 * dt * dt) ** 2 * np.eye(3)
            tr.p[3:6, 3:6] += (GATE_ACCEL_KMPS2 * dt) ** 2 * np.eye(3)
            if not self.manoeuvring(tr, tr.t) and tr.tid in self.tracks:
                self._event(tr, tr.t, "manoeuvre", why=f"NIS {nis:.0f}")
            self.n_manoeuvre += 1
            tr.t_man = tr.t
            s_inv = None
        self._kalman(tr, innov, h, rr, nis, s_inv=s_inv)

    def _update_vr(self, tr: Track, vr_kmps: float, sig_kmps: float) -> None:
        r = float(np.linalg.norm(tr.x[0:3]))
        d = tr.x[0:3] / max(r, 1e-9)
        v = tr.x[3:6]
        h = np.zeros((1, 6))
        h[0, 0:3] = (v - (d @ v) * d) / max(r, 1e-9)
        h[0, 3:6] = d
        self._kalman(tr, np.array([vr_kmps - float(d @ v)]), h, np.array([[sig_kmps ** 2]]))

    @staticmethod
    def _kalman(tr: Track, innov: np.ndarray, h: np.ndarray, r: np.ndarray, nis: Optional[float] = None,
                record: bool = True, s_inv: Optional[np.ndarray] = None) -> None:
        if s_inv is None:
            s_inv = np.linalg.inv(h @ tr.p @ h.T + r)
        if record:                                                     # (G1) the manoeuvre statistic
            tr.nis.append((float(innov @ s_inv @ innov) if nis is None else float(nis), len(innov)))
            tr.win = next(_WIN)
        k = tr.p @ h.T @ s_inv
        tr.x = tr.x + k @ innov
        ikh = np.eye(6) - k @ h
        tr.p = ikh @ tr.p @ ikh.T + k @ r @ k.T                       # (Joseph)
        tr.p = 0.5 * (tr.p + tr.p.T)

    # ------------------------------------------------------------------------------------------- manoeuvres (TM-1)
    @staticmethod
    def _dt_env(tr: Track, t: float) -> float:
        """(M1) The time the manoeuvre envelope covers at t: since the track's last update, capped (D3)."""
        t_ref = tr.t_assoc if math.isfinite(tr.t_assoc) else tr.t
        return min(max(float(t) - t_ref, 0.0), GATE_DT_MAX_S)

    @classmethod
    def env_km(cls, tr: Track, t: float) -> float:
        """(M1) The manoeuvre envelope at t: how far a target of acceleration a_g (D2) can have left the straight line
        since the track's last update, km."""
        dt = cls._dt_env(tr, t)
        return 0.5 * GATE_ACCEL_KMPS2 * dt * dt

    @staticmethod
    def manoeuvring(tr: Track, t: float) -> bool:
        """(M2) A manoeuvre detected less than MANOEUVRE_HOLD_S ago (a radar measure: the display, the CMS)."""
        return float(t) - tr.t_man <= MANOEUVRE_HOLD_S

    def _gate_far(self, tr: Track, t: float, d_in: np.ndarray, r_km: float, sig_deg: float, hp_deg: float,
                  cell_km: float, snr_lin: float) -> bool:
        """(Performance, 22 December 2026) True when the plot is outside the track's gate for sure, by bounds in plain
        floats, without the 6 x 6 prediction (every S detection, false alarms too, tests every track: 15.7 % of the
        engine's thread on TEST_MOON_MASS_RAID): _gate then answers None as it would have; False: _gate decides as
        before, so its answers are unchanged. The bounds: the predicted position x + dt v (the same state as _view:
        the link's when the track is associated); the angle and range sigmas of _gate at most
        sqrt(trace(P_pos) / 2) / r and sqrt(trace(P_pos)) for a positive covariance, trace(P_pos) at t in closed
        form (the process noise of _predict added, none for a link's state); slacks far above the rounding of these
        sums (GATE_PRE_*): a track near its gate's edge is left to _gate."""
        ls = self.link_state.get(tr.tid)
        if ls is None:
            x, p, dt = tr.x, tr.p, float(t) - tr.t
            sa = tr.sa_kmps2 if tr.t > tr.t_man + MANOEUVRE_HOLD_S else max(tr.sa_kmps2, MANOEUVRE_SA_KMPS2)
            q_tr = sa * sa * abs(dt) ** 3                       # (trace of _predict's position noise)
        else:
            x, p, dt = ls[1], ls[2], float(t) - ls[0]
            q_tr = 0.0
        xi, pi = x.item, p.item
        px, py, pz = xi(0) + dt * xi(3), xi(1) + dt * xi(4), xi(2) + dt * xi(5)
        r = math.sqrt(px * px + py * py + pz * pz)
        if not r > 1e-6:                                         # (also a NaN: left to _gate)
            return False
        t_pp = pi(0, 0) + pi(1, 1) + pi(2, 2)
        t_pv = pi(0, 3) + pi(1, 4) + pi(2, 5) + pi(3, 0) + pi(4, 1) + pi(5, 2)
        t_vv = pi(3, 3) + pi(4, 4) + pi(5, 5)
        tr_p = (abs(t_pp) + abs(dt * t_pv) + dt * dt * abs(t_vv) + q_tr) * (1.0 + GATE_PRE_REL)   # >= trace(P_pos) at t
        e = self.env_km(tr, t)
        e_deg = math.degrees(e / r) * (1.0 + GATE_PRE_REL)
        s_r = math.sqrt(tr_p)
        gate_r = max(GATE_SIGMA * math.hypot(s_r, cell_km / math.sqrt(2.0 * max(snr_lin, 1e-12))),
                     GATE_RANGE_CELLS * cell_km) + e
        if abs(r_km - r) > gate_r * (1.0 + GATE_PRE_REL) + GATE_PRE_KM:
            return True
        c = (float(d_in[0]) * px + float(d_in[1]) * py + float(d_in[2]) * pz) / r
        ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
        s_ang = math.hypot(math.degrees(math.sqrt(0.5 * tr_p) / r), sig_deg, math.degrees(1e-3 * BIAS_MRAD))
        return ang > (max(GATE_SIGMA * s_ang, MERGE_HPBW * hp_deg) + e_deg) * (1.0 + GATE_PRE_REL) + GATE_PRE_DEG

    def _gate(self, tr: Track, t: float, d_in: np.ndarray, r_km: float, sig_deg: float, hp_deg: float,
              cell_km: float, snr_lin: float) -> Optional[float]:
        """(F7 + M1) A plot (inertial direction, range, its angle sigma, the S beamwidth, its range cell and SNR) at t in
        the track's gate: the larger of GATE_SIGMA sigmas and one beamwidth (angle) or GATE_RANGE_CELLS cells (range),
        plus the manoeuvre envelope; its normalised distance, None when outside."""
        if GATE_PREFILTER and self._gate_far(tr, t, d_in, r_km, sig_deg, hp_deg, cell_km, snr_lin):
            return None
        x, p = self._view(tr, t)
        r = float(np.linalg.norm(x[0:3]))
        d = x[0:3] / max(r, 1e-9)
        e = self.env_km(tr, t)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(d_in @ d)))))
        s_ang = math.hypot(self._ang_sigma_deg(x, p), sig_deg, math.degrees(1e-3 * BIAS_MRAD))   # (F2a)
        if ang > max(GATE_SIGMA * s_ang, MERGE_HPBW * hp_deg) + math.degrees(e / max(r, 1e-9)):
            return None
        s_r = math.hypot(self._range_sigma_km(x, p), cell_km / math.sqrt(2.0 * max(snr_lin, 1e-12)))
        if abs(r_km - r) > max(GATE_SIGMA * s_r, GATE_RANGE_CELLS * cell_km) + e:
            return None
        return (ang / max(s_ang, 1e-12)) ** 2 + ((r_km - r) / max(s_r + e, 1e-12)) ** 2

    def _plot_update(self, tr: Track, job, t_pub: Optional[float] = None) -> None:
        """An S plot (a radar.loop.confirm.Job) updates the track at its instant (its range drawn with its SNR's noise);
        the data link's message sent at t_pub (default: the plot's decision instant)."""
        t = float(job.t_r)
        self._advance(tr, t)
        sig_r = job.cell_km / math.sqrt(2.0 * max(job.snr_lin, 1e-12))
        r_m = float(job.r_km) + sig_r * float(self.cm.rng.standard_normal())
        self._update_pos(tr, np.asarray(job.d_in, float), r_m, float(job.sig_deg), sig_r)
        tr.t_assoc, tr.n_upd = max(t, tr.t_assoc) if math.isfinite(tr.t_assoc) else t, tr.n_upd + 1
        if math.isfinite(getattr(job, "rcs_db", math.nan)):
            tr.rcs["S"].append(float(job.rcs_db))
            tr.win = next(_WIN)
        self._by_look(job, tr.tid)
        self._publish(tr, float(job.t_det) if t_pub is None else float(t_pub))

    def _by_look(self, job, tid: int) -> None:
        """(D8) The tracks updated by the plots of one look: two tracks updated by two plots of one look are two objects
        the radar resolved, never merged."""
        lid = getattr(getattr(job, "det", None), "look_id", None)
        if lid is None:
            return
        t = float(job.t_r)
        got = self._look_upd.get(int(lid))
        if got is None:
            if len(self._look_upd) > 4096:
                for k in [k for k, v in self._look_upd.items() if v[0] < t - 1.0]:
                    del self._look_upd[k]
            self._look_upd[int(lid)] = (t, {int(tid)})
            return
        for o in got[1]:
            if o != tid:
                self.no_merge[(min(o, tid), max(o, tid))] = t
        got[1].add(int(tid))

    def _face_of(self, d_ship: np.ndarray) -> Tuple[int, float]:
        c = self.n_face @ d_ship
        f = int(np.argmax(c))
        return f, float(c[f])

    def _in_volume(self, tr: Track, t: float) -> bool:
        """The predicted position inside its volume (angles in the plan's ship frame, range within the volume's)."""
        sec = self.secs.get(tr.sid)
        x, _ = self._view(tr, t)
        r = float(np.linalg.norm(x[0:3]))
        if sec is None or r > float(sec.get("range_km", math.inf)):
            return False
        d = self.cm.rot(t).T @ (x[0:3] / max(r, 1e-9))
        phi = math.degrees(math.atan2(d[1], d[0])) % 360.0
        eps = math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))
        ns = types.SimpleNamespace(phi=np.array([phi]), eps=np.array([eps]))
        try:
            return bool(mo.Sphere._mask(ns, sec)[0])
        except (KeyError, ValueError, TypeError, IndexError):   # (audit 2 L8: a malformed volume only;
            return False                                              #  any other error is a bug, not a silent Ku)

    def _schedule(self, k: int, kind: str, payload) -> int:
        self.due_ev.setdefault(int(k), []).append((kind, payload))
        return int(k)

    def _schedule_update(self, tr: Track, k: int) -> int:
        tr.gen += 1
        tr.k_next = int(k)
        return self._schedule(k, "update", (tr.tid, tr.gen))

    def _event(self, tr: Track, t: float, what: str, **kw) -> None:
        self.events.append({"t_s": float(t), "track": tr.tid, "event": what, "level": tr.level, "mode": tr.mode, **kw})

    def _lever(self, t: float) -> np.ndarray:
        """(F1, user 16 December 2026) The apertures' place from the ship's centre of gravity at t, inertial axes, by the
        radar's own attitude knowledge: the tracks are estimated from the apertures (where the measures are taken: their
        pointing and range gates stay so); what leaves the tracker (state sent, link test, CMS reports, display) is from
        the centre of gravity, as the navigation and the friends' states (TEST_MOON_MASS_RAID: every range 59.3 m short
        of FRIEND-1's, sigma 0.1 m). The rotation's velocity term (rate x lever, ~1 m/s at 1 deg/s) is left out."""
        rot = getattr(self.cm, "rot", None)
        return np.zeros(3) if rot is None else rot(float(t)) @ ARRAY_KM

    def _ship_state(self, t: float) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """(Data link) The ship's position and velocity at t from the radar's navigation (ICRF, from the central
        body's centre), None when it gives no orbit."""
        inp = getattr(self.cm, "inputs", None)
        if inp is None:
            return None
        states = getattr(inp, "nav_states_many", None)      # (performance: the position and velocity alone, the
        if states is not None:                              # same values as nav_many's)
            got = states(np.array([float(t)]))
            if got is not None:
                return np.asarray(got[0][0], float), np.asarray(got[1][0], float)
        many = getattr(inp, "nav_many", None)
        got = many(np.array([float(t)])) if many is not None else None
        if got is not None:
            return np.asarray(got[1][0], float), np.asarray(got[2][0], float)
        msg = inp.nav(float(t)) or {}
        if msg.get("r_km") is None or msg.get("v_kms") is None:
            return None
        return np.asarray(msg["r_km"], float), np.asarray(msg["v_kms"], float)

    def _state_raw(self, tr: Track, t_pub: float, ctx: Optional[tuple] = None) -> tuple:
        """(D4) What a "state" message at t_pub is made of (_msg_of): the track's state extrapolated to t_pub by the
        tracker's own model (its prediction, the manoeuvre noise included); from the centre of gravity; inertial (ICRF
        from the central body's centre) when the navigation gives the ship's orbit, else ship. ctx: (lever, ship state)
        at t_pub when the caller has them (RT-PERF P5: the same instant for every track of an emission: computed once,
        the same floats), else computed here."""
        x, p = self._view(tr, float(t_pub))
        lev, own = ctx if ctx is not None else (self._lever(float(t_pub)), self._ship_state(float(t_pub)))
        r, v = x[0:3] + lev, x[3:6].copy()                              # (F1: from the centre of gravity)
        frame = "ship"
        if own is not None:
            r, v, frame = r + own[0], v + own[1], "inertial"
        return (float(t_pub), int(tr.tid), frame, r, v, x, p, str(tr.cms_identity), self._sent_view(tr)[1])

    @classmethod
    def _msg_of(cls, raw) -> dict:
        """The "state" message of a _state_raw record (a message already built is returned as it is)."""
        if isinstance(raw, dict):
            return raw
        t_pub, tid, frame, r, v, x, p, ident, cls_ = raw
        return {"t_s": t_pub, "track": tid, "kind": "state", "t_est_s": t_pub,
                "frame": frame, "r_km": [float(a) for a in r], "v_kms": [float(a) for a in v],
                "sigma_r_km": cls._range_sigma_km(x, p), "sigma_deg": cls._ang_sigma_deg(x, p),
                "sigma_v_kms": cls._vel_sigma_kms(p),                   # (DL-SIGV)
                "identity": ident, "cls": cls_}

    def _state_msg(self, tr: Track, t_pub: float, ctx: Optional[tuple] = None) -> dict:
        """(D4) The track's "state" message at t_pub (its state extrapolated to t_pub, t_est_s = t_pub: _state_raw)."""
        return self._msg_of(self._state_raw(tr, t_pub, ctx))

    def _publish(self, tr: Track, t_pub: float) -> None:
        """(Data link D2, D4, D5) The track's state sent at t_pub (a "state" message, _state_msg); an ORT never
        sent; nothing while DATALINK UP is off. The track itself is unchanged."""
        if tr.ort or tr.tid not in self.tracks or not self.link_up:
            return
        self.link.append(self._state_msg(tr, t_pub))

    def set_rv_engaged(self, tids) -> None:
        """(RV-3) The engaged track numbers, replaced: the targets of the ownship's RVs in flight (the world's
        computation, pushed by the sim before each engine stretch, as the uplink's messages). A newly engaged
        track first sends its recent buffer: the truth runs sim.stream.lead_s ahead of the radar and recomputes
        the launch from before it, so it needs the track's states from before the RV left the cell."""
        new = {int(t) for t in tids}
        for tid in sorted(new - self.rv_engaged):
            hist = self._rv_hist.pop(tid, None)
            if hist:
                self.rv_link.extend(self._msg_of(raw) for raw in hist)
        self.rv_engaged = new

    def rv_history(self, tid: int) -> List[dict]:
        """(RV-3) The buffered recent states of a track, oldest first (to prime the feed before a truth rebuild)."""
        return [self._msg_of(raw) for raw in self._rv_hist.get(int(tid), ())]

    def _publish_rv_due(self, t0: float) -> None:
        """(RV-0.1/RV-3) The radar -> RV guidance feed, emitted from the CMS cycle at t0 (an absolute multiple of
        the 1 s period, the same instant in both engines): a "state" message (_state_msg, the D4 extrapolation) per
        engaged track, for each multiple of datalink.rv_period_s since the last emission (with the 1 s periods: t0
        itself, the tracker predicted to it). Unengaged non-ORT tracks keep the last RV_HIST_LEN states in a ring
        buffer (set_rv_engaged flushes it). Independent of DATALINK UP (the ship's own RVs are fed). A track's
        end is sent once as a "drop" (_rv_drop, RV-4): a merge redirects the RV to the kept number, a loss starts
        the self-destruction clock (RV-0.3); an ORT is never published (an ORT is never a target)."""
        m = self._rv_next
        if not self.rv_engaged:
            m = max(m, math.floor(t0 / RV_PERIOD_S) * RV_PERIOD_S - (RV_HIST_LEN - 2) * RV_PERIOD_S)
        # (RT-PERF P5, 17 December 2026: the lever and the ship's state of the instant m computed once for all the
        # tracks, at the first one that needs them -- the same floats; the ring buffer keeps the raw state, its
        # message built only when read: rv_history, set_rv_engaged -- the same message)
        while m <= t0 + 1e-9:
            ctx = None
            for tid in sorted(self.tracks):
                tr = self.tracks[tid]
                if tr.ort:
                    continue
                if ctx is None:
                    ctx = (self._lever(float(m)), self._ship_state(float(m)))
                if tid in self.rv_engaged:
                    self.rv_link.append(self._state_msg(tr, m, ctx))
                else:
                    hist = self._rv_hist.get(tid)
                    if hist is None:
                        hist = self._rv_hist[tid] = deque(maxlen=RV_HIST_LEN)
                    hist.append(self._state_raw(tr, m, ctx))
            m += RV_PERIOD_S
        self._rv_next = m

    @staticmethod
    def _sent_view(tr: Track) -> Tuple[str, str]:
        """(Data link I1, I2) The identity and the most probable class a "state" message carries."""
        pr = tr.cms_probs or {}
        return str(tr.cms_identity), (str(max(pr, key=pr.get)) if pr else "")

    def _drop(self, tid: int, t: float, merged_into: Optional[int] = None) -> None:
        """(Data link) The track no longer sent: ended, or an ORT; merged_into the kept track when it was merged
        (user, 16 December 2026), else -1. Nothing while DATALINK UP is off."""
        if not self.link_up:
            return
        self.link.append({"t_s": float(t), "track": int(tid), "kind": "drop",
                          "merged_into": -1 if merged_into is None else int(merged_into)})

    def _rv_drop(self, tid: int, t: float, merged_into: Optional[int] = None) -> None:
        """(RV-4) The radar -> RV feed's drop: an engaged track ended (merged: merged_into the kept number, M4;
        lost / dropped / out of the DI / an ORT: -1). Independent of DATALINK UP, like the feed's states: the
        truth starts the RV's self-destruction on it (RV-0.3), cancels it on a reacquisition (a state newer
        than the drop, D10)."""
        if int(tid) not in self.rv_engaged:
            return
        self.rv_link.append({"t_s": float(t), "track": int(tid), "kind": "drop",
                             "merged_into": -1 if merged_into is None else int(merged_into)})

    def _period(self, tr: Track) -> float:
        return th.level_params(tr.level).period_s

    def _mode_for(self, tr: Track, t: float) -> str:
        """TWS when the level allows it, its volume revisits fast enough (B1) and it is inside its volume. The
        operator's choice first (user, 15 December 2026): Force Active Tracking -> Ku, Prohibit -> TWS. (ORT) An own
        RV track always in Ku."""
        if tr.ort:
            return "ku"
        if tr.at_op == "force":
            return "ku"
        if tr.at_op == "prohibit":
            return "tws"
        if tr.ku_hold:                                 # (user, 20 December 2026: seen in Ku, no longer in S: held in Ku)
            return "ku"
        if tr.level <= TWS_MAX_LEVEL and self._sec(tr.sid)[3] <= self._period(tr) + 1e-9 and self._in_volume(tr, t):
            return "tws"
        return "ku"

    # ------------------------------------------------------------------------------------------- the engine's side
    def due(self, k: int) -> bool:
        return int(k) in self.due_ev

    def next_due(self, k0: int) -> Optional[int]:
        ks = [k for k in self.due_ev if k > k0]
        return min(ks) if ks else None

    def open(self, j, t_dec: float) -> Optional[int]:
        """A confirmed plot (radar.loop.confirm.Job) opens a track at its measure's instant; the cycle of its first event.
        (TM-1) Before: M3 the plot re-offered to the live tracks (it updates the nearest whose gate holds it, not one
        updated by another plot within SPLIT_WINDOW_S of it: two objects resolved), then D10 to the lost tracks still
        kept (the nearest takes its number back)."""
        if j.sid not in self.secs:
            return None
        t_r = float(j.t_r)
        tr = self._nearest(self.tracks.values(), j, skip=lambda o: self._resolved(o, j))
        if tr is not None:                                 # (M3) re-offer before opening
            self._plot_update(tr, j, t_dec)
            tr.misses, tr.retried = 0, False
            self.n_reoffered += 1
            self._event(tr, t_dec, "plot re-offered", why=f"confirmation {int(j.jid)}")
            return None
        self._prune_coast(t_dec)
        tr = self._nearest(self.coast.values(), j)
        if tr is not None:                                 # (D10) a lost track re-acquired: its number back
            del self.coast[tr.tid]
            tr.status, tr.why, tr.t_lost = "live", "", math.nan
            tr.misses, tr.retried = 0, False
            self.tracks[tr.tid] = tr
            self._plot_update(tr, j, t_dec)
            self.n_reacquired += 1
            tr.mode = self._mode_for(tr, t_dec)
            self._event(tr, t_dec, "re-acquired", why=f"confirmation {int(j.jid)}")
            return self._first_events(tr, t_dec)
        tgt, sa, vt, _rr = self._sec(j.sid)
        d = np.asarray(j.d_in, float)
        x = np.zeros(6)
        x[0:3] = j.r_km * d
        x[3:6] = 1e-3 * j.vr_mps * d
        st = j.r_km * math.hypot(math.radians(j.sig_deg), 1e-3 * BIAS_MRAD)   # (F2a)
        sr = j.cell_km / math.sqrt(2.0)
        dd = np.outer(d, d)
        p = np.zeros((6, 6))
        p[0:3, 0:3] = sr ** 2 * dd + st ** 2 * (np.eye(3) - dd)
        p[3:6, 3:6] = VR_OPEN_SIGMA_KMPS ** 2 * dd + vt ** 2 * (np.eye(3) - dd)
        tr = Track(self._tid, j.sid, float(j.t_r), x, p, sa, str(getattr(tgt, "target_type", tgt.name)),
                   cms_.START_LEVEL, t_born=float(t_dec), t_assoc=float(j.t_r))
        self._tid += 1
        if math.isfinite(getattr(j, "rcs_db", math.nan)):
            tr.rcs["S"].append(float(j.rcs_db))
            tr.win = next(_WIN)
        self.tracks[tr.tid] = tr
        tr.job = int(j.jid)
        tr.mode = self._mode_for(tr, t_dec)
        self._event(tr, t_dec, "opened", sector=j.sid)
        self._by_look(j, tr.tid)
        self._publish(tr, t_dec)
        return self._first_events(tr, t_dec)

    def _resolved(self, tr: Track, j) -> bool:
        """(M3, D9) The track was updated by another plot within SPLIT_WINDOW_S of this plot (or by a plot of its look):
        the radar sees two objects, the plot is not re-offered to it."""
        lid = getattr(getattr(j, "det", None), "look_id", None)
        got = self._look_upd.get(int(lid)) if lid is not None else None
        if got is not None and tr.tid in got[1]:
            return True
        return math.isfinite(tr.t_assoc) and abs(tr.t_assoc - float(j.t_r)) <= SPLIT_WINDOW_S

    def _prune_coast(self, t: float) -> None:
        """(D10) A lost track's prediction kept GATE_DT_MAX_S after its loss, then forgotten."""
        for tid in [k for k, v in self.coast.items() if float(t) - v.t_lost > GATE_DT_MAX_S]:
            del self.coast[tid]

    def _first_events(self, tr: Track, t_dec: float) -> Optional[int]:
        """A track opened (or re-acquired): its first Ku update soon, the CMS's cycle started if none runs."""
        q = self.cm.q
        out = []
        if tr.mode == "ku":                            # (b) the first update soon: its transverse velocity
            out.append(self._schedule_update(tr, _cycle(t_dec + min(INIT_DT_S, self._period(tr)), q)))
        if self.cms_cycle is None:
            self.cms_cycle = _cycle(math.ceil(t_dec / cms_.CMS_PERIOD_S - 1e-9) * cms_.CMS_PERIOD_S, q)
            if self.cms_cycle <= _cycle(t_dec, q):
                self.cms_cycle += max(1, int(round(cms_.CMS_PERIOD_S / q)))
            out.append(self._schedule(self.cms_cycle, "cms", None))
        return min(out) if out else None

    def associate(self, job) -> bool:
        """An S detection (radar.loop.confirm.Job, before its confirmation): it updates the nearest track whose gate holds it
        (F7), True; False when no track's gate holds it."""
        tr = self._nearest(self.tracks.values(), job)
        self.assoc_tid = -1 if tr is None else int(tr.tid)   # (the plot's track, for the display: confirm.py)
        if tr is None:
            return False
        if tr.ku_hold and KU_FALLBACK_RETURN:          # (user, 20 December 2026) S sees it again: back to its level's mode
            tr.ku_hold = False
        self._plot_update(tr, job)
        if tr.mode == "tws":
            tr.misses = 0
        return True

    def _nearest(self, tracks, job, skip=None) -> Optional[Track]:
        """The track whose gate (M1) holds the plot nearest in normalised distance (ties: the smaller number)."""
        best = None
        t = float(job.t_r)
        d_in = np.asarray(job.d_in, float)
        for tr in tracks:
            if skip is not None and skip(tr):
                continue
            dist = self._gate(tr, t, d_in, float(job.r_km), float(job.sig_deg), float(job.hp_s_deg),
                              float(job.cell_km), float(job.snr_lin))
            if dist is not None and (best is None or (dist, tr.tid) < (best[0], best[1].tid)):
                best = (dist, tr)
        return None if best is None else best[1]

    def flush(self, k: int) -> List[tuple]:
        """The events of cycle k (CMS answers, CMS evaluation, checks, Ku updates): the tasks to inject now."""
        evs = self.due_ev.pop(int(k), [])
        if not evs:
            return []
        q = self.cm.q
        t0 = k * q
        out = []
        order = {"level": 0, "mode": 0, "cms": 1, "update": 2}
        for kind, pl in sorted(evs, key=lambda e: (order[e[0]], e[1][0] if e[0] == "update" else -1)):
            if kind == "level":
                for tid, v in sorted(pl.items()):
                    tr = self.tracks.get(tid)
                    if tr is None:
                        continue
                    if v.drop:
                        self._end(tr, t0, "dropped", v.drop)
                        continue
                    sent0, ort0 = self._sent_view(tr), tr.ort         # (data link I1, I3: what the receivers hold)
                    ort = bool(getattr(v, "ort", False)) and self.cms.is_ort(tid)   # (a merge may have ended it)
                    info = str(getattr(v, "ort_info", "")) if ort else ""
                    if ort != tr.ort:
                        tr.ort = ort
                        why = info if ort else getattr(self.cms, "ort_ended", {}).pop(tid, "")   # (ORT-H D2)
                        self._event(tr, t0, "own RV track" if ort else "own RV track ended", why=why)
                        if ort:
                            self._drop(tr.tid, t0)             # (data link D5: an ORT is never sent)
                            self._rv_drop(tr.tid, t0)          # (RV-4: an ORT is never a target)
                            self._rv_hist.pop(tr.tid, None)    # (RV-3)
                    elif ort and info != tr.ort_info:       # (ORT-H D2: confirmed / provisional / link number)
                        self._event(tr, t0, "ORT " + info.split(" ")[0], why=info)
                    tr.ort_info = info
                    if ort:                                    # (ORT: the system's identity and class, no operator's)
                        tr.manual = tr.class_manual = False
                        tr.at_op = ""
                    mcls = getattr(self.cms, "manual_class", {}).get(tid)    # (MANUAL-CHAR: as the identity)
                    if mcls:
                        tr.cms_probs, tr.class_manual = {mcls: 1.0}, True
                    elif v.class_probs is not None:            # (a manual verdict after a removal: the CMS's own)
                        own_p = getattr(v, "system_probs", None) if getattr(v, "class_manual", False) else None
                        tr.cms_probs, tr.class_manual = dict(own_p or v.class_probs), False
                    man = getattr(self.cms, "manual", {}).get(tid)    # (MANUAL-ID: the operator's map is current,
                    if man:                                           # a verdict in flight may predate a change)
                        tr.cms_identity, tr.manual = man, True
                    elif getattr(v, "identity", ""):          # (a manual verdict after a removal: the CMS's own)
                        own = getattr(v, "system_identity", "") if getattr(v, "manual", False) else v.identity
                        tr.cms_identity, tr.manual = str(own or v.identity), False
                    if not tr.ort and (ort0 or self._sent_view(tr) != sent0):
                        self._publish(tr, t0)                  # (data link I1: identity / class changed; I3: ORT ended)
                    if v.level != tr.level:
                        prev, tr.level = tr.level, v.level
                        self._event(tr, t0, "level", previous=prev, score=v.score)
                        if tr.mode == "ku" and _cycle(tr.t_assoc + self._period(tr), q) < tr.k_next:
                            self._schedule_update(tr, max(_cycle(tr.t_assoc + self._period(tr), q), k + 1))
                    self._set_mode(tr, t0, k, out)
            elif kind == "mode":                       # (the operator's AT choice: the mode at this cycle)
                tr = self.tracks.get(int(pl))
                if tr is not None:
                    self._set_mode(tr, t0, k, out)
            elif kind == "cms":
                self._cms(t0, k, out)
            else:
                tr = self.tracks.get(pl[0])
                if tr is not None and tr.mode == "ku" and pl[1] == tr.gen:
                    out.extend(self._task(tr, t0))
        return out

    def _set_mode(self, tr: Track, t0: float, k: int, out: list) -> None:
        m = self._mode_for(tr, t0)
        if m == tr.mode:
            return
        prev, tr.mode = tr.mode, m
        self._event(tr, t0, "mode", previous=prev)
        tr.misses, tr.retried = 0, False
        tr.gen += 1                                    # (an update scheduled before is stale)
        if m == "ku":
            out.extend(self._task(tr, t0))             # its first Ku update now
        else:
            tr.t_assoc = t0

    def _cms(self, t0: float, k: int, out: list) -> None:
        """The radar's checks (domain of interest, uncertainty, TWS misses, volume) and the CMS's evaluation."""
        q = self.cm.q
        reports = []
        rot = self.cm.rot(t0)
        self._prune_coast(t0)
        pred = self._merge_duplicates(t0)
        self._correlate(t0, pred)
        for tid in sorted(self.tracks):
            tr = self.tracks[tid]
            x, p = self._view(tr, t0) if tid in self.link_state else (pred[tid] if tid in pred else self._predict(tr, t0))
            r = float(np.linalg.norm(x[0:3]))
            if r > self.di_km:
                self._end(tr, t0, "dropped", th.OUT_OF_DOMAIN)
                continue
            if self._lost_by_uncertainty(tr, x, p, t0):
                continue
            if tr.mode == "tws":
                if t0 - tr.t_assoc > MISSES_LOST * self._sec(tr.sid)[3]:
                    if KU_FALLBACK and tr.ku_seen:      # (user, 20 December 2026) lost in S but seen in Ku: kept in Ku
                        tr.ku_hold = True
                    else:
                        self._end(tr, t0, "lost", "no associated detection")
                        continue
                self._set_mode(tr, t0, k, out)         # out of its volume -> Ku
            r_s = rot.T @ x[0:3] + ARRAY_KM                 # (F1: from the centre of gravity)
            v_s = rot.T @ x[3:6]
            reports.append(cms_.TrackReport(tid, tuple(float(a) for a in r_s), tuple(float(a) for a in v_s),
                                            r * math.radians(self._ang_sigma_deg(x, p)), {}, tr.level,
                                            self.characterisation(tr, x, p), t0 - tr.t_born))
        if reports:
            self.cms.held = set(self.coast)                # (D10) the CMS keeps a lost track's memory while it is kept
            verdicts = self.cms.evaluate(t0, reports, self._own_launches(t0))
            self._schedule(_cycle(t0 + cms_.CMS_LATENCY_S, q), "level", verdicts)
        self._publish_rv_due(t0)                           # (RV-3: the radar -> RV feed, at the 1 s cycle)
        if self.tracks:
            self.cms_cycle = k + max(1, int(round(cms_.CMS_PERIOD_S / q)))
            self._schedule(self.cms_cycle, "cms", None)
        else:
            self.cms_cycle = None

    def _own_launches(self, t: float) -> list:
        """(ORT) The ownship's launches made up to t (inputs.own_launches; none without it)."""
        fn = getattr(getattr(self.cm, "inputs", None), "own_launches", None)
        return list(fn(t)) if fn is not None else []

    def _merge_duplicates(self, t0: float) -> None:
        """(M4) Two live tracks whose state difference passes the MERGE_P chi-square (6 dof) for MERGE_CYCLES consecutive
        CMS cycles are one object: the older (smaller number) kept, the younger merged into it (D7), never a pair
        updated by two plots of one look (D8) within the last MERGE_CYCLES CMS periods (TEST_MOON_RV_ATTACK, 13 December 2026:
        a permanent block held two tracks that had converged onto one RV for 60 s; the block now lapses once the
        radar no longer resolves them). Prefilter (exact): m >= |dx|^2 / (s_a + s_b)^2 with s an upper bound of
        the largest position sigma of each track (its trace), so pairs farther apart than K (s_a + s_b) (K^2 the
        threshold) are not tested; a sweep over the tracks sorted by range. Returns the predicted states at t0 (the
        CMS's reports reuse them)."""
        if len(self.tracks) < 2:
            self.merge_streak.clear()
            return {}
        thr = _chi2_ppf(MERGE_P, 6)
        k_thr = math.sqrt(thr)
        st = {}
        for tid in sorted(self.tracks):
            x, p = self._predict(self.tracks[tid], t0)
            s_max = math.sqrt(max(float(p[0, 0] + p[1, 1] + p[2, 2]), 0.0))     # (>= the largest sigma)
            st[tid] = (float(np.linalg.norm(x[0:3])), s_max, x, p)
        order = sorted(st, key=lambda z: (st[z][0], z))
        s_top = max(v[1] for v in st.values())
        under = set()
        for i, a in enumerate(order):
            ra, sa_, xa, pa = st[a]
            for b in order[i + 1:]:
                rb, sb, xb, pb = st[b]
                if rb - ra > k_thr * (sa_ + s_top):
                    break
                key = (min(a, b), max(a, b))
                if t0 - self.no_merge.get(key, -math.inf) <= MERGE_CYCLES * cms_.CMS_PERIOD_S:
                    continue                           # (D8: resolved by one look lately: two objects)
                dx = xa - xb
                if float(np.linalg.norm(dx[0:3])) > k_thr * (sa_ + sb):
                    continue
                try:
                    m = float(dx @ np.linalg.solve(pa + pb, dx))
                except np.linalg.LinAlgError:
                    continue
                if m < thr:
                    under.add(key)
        for key in [k for k in self.merge_streak if k not in under]:
            del self.merge_streak[key]
        for key in sorted(under):
            self.merge_streak[key] = self.merge_streak.get(key, 0) + 1
        for key in sorted(under):
            a, b = key
            if (self.merge_streak.get(key, 0) >= MERGE_CYCLES and a in self.tracks and b in self.tracks
                    and not self._family(self.tracks[a], self.tracks[b], t0)):
                self._merge(self.tracks[a], self.tracks[b], t0)
                st.pop(a, None)                        # (the kept one updated: predicted again)
        return {tid: (v[2], v[3]) for tid, v in st.items()}

    def set_link_up(self, on: bool, t: float) -> None:
        """(DATALINK UP, user 16 December 2026) The ship's transmission on or off. Off: no state, no drop sent. On again:
        the state of every live track (an ORT never) sent at t, the receivers having started again from nothing."""
        on = bool(on)
        if on and not self.link_up:
            self.link_up = True
            for tid in sorted(self.tracks):
                self._publish(self.tracks[tid], float(t))
        self.link_up = on

    def push_uplink(self, msgs) -> None:
        """(UL-CORR) The friendly objects' messages sent up to the step's end (sim/datalink.UplinkSource), in order: what
        the ship holds of them (radar/loop/datalink.UplinkPicture, latency included). Link numbers only."""
        self.ul.push(msgs)

    def _correlate(self, t0: float, pred: dict) -> None:
        """(UL-CORR, user 16 December 2026, C1-C6) At each CMS cycle each live track (an ORT never) is tested against each
        friendly object's last uplink state, carried to t0 along its velocity, in the ship's inertial axes: chi-square of
        the 6-dof state difference with the track's covariance plus the link's (position sigma grown by sigma_v x age),
        quantile LINK_CORR_P. One-to-one, best chi-square first (ties: lowest track, lowest link). An associated pair
        is kept while it passes (LINK_BREAK_CYCLES consecutive failures break it); a new pair is associated after
        LINK_CORR_CYCLES consecutive cycles as the best choice. An associated track's identity is the link's (the CMS's
        own identity: the operator's overrides it). The radar's pointing bias (BIAS_MRAD per axis) is added to the track's
        covariance for the test (user 16 December 2026: without it a settled track, sigma 0.24 km, never matched a link the
        bias put 1 km off). The friend's state is the one kept (_view: shown, sent, pointed at,
        reported to the CMS); the radar's own filter goes on beside it. Nothing from the truth. (UL-KEEP, user 16 December
        2026) The identity a link gave is kept (link_ident) after the link stops sending; lost when the track no longer
        matches a link still sending. (UL-LEVEL, user 16 December 2026) The level the associated link's message carries
        (any sender, any message kind: read as sent) is imposed by the CMS while the association lives (link_level)."""
        got = self.ul.at(t0) if self.tracks or self.corr else {}
        links = {n: m for n, m in got.items() if m.get("kind") == "state" and m.get("frame") == "inertial"}
        own = self._ship_state(t0) if links else None
        self.corr_test = {}
        self.corr_why = ("" if links and own is not None else "no friendly message received" if not got else
                         "no uplink state in inertial axes" if not links else "no navigation orbit of the ship")
        if own is None:
            links = {}
        thr = _chi2_ppf(LINK_CORR_P, 6)
        k_thr = math.sqrt(thr)
        st_l = {}
        lev = self._lever(t0) if links else np.zeros(3)   # (F1: the link's state from the apertures, as the tracks)
        for n, m in links.items():
            dt = max(0.0, t0 - float(m["t_s"]))
            sr, sv = float(m.get("sigma_r_km", 0.01)), float(m.get("sigma_v_kms", 1e-4))
            x = np.concatenate([np.asarray(m["r_km"], float) + dt * np.asarray(m["v_kms"], float) - own[0] - lev,
                                np.asarray(m["v_kms"], float) - own[1]])
            st_l[n] = (x, np.diag([sr * sr + (sv * dt) ** 2] * 3 + [sv * sv] * 3), sr + sv * dt)
        passed: Dict[Tuple[int, int], float] = {}
        self.own_links |= {n for n, m in links.items() if m.get("own")}    # (ORT-H E2: as sent)
        for tid in sorted(self.tracks):
            tr = self.tracks[tid]
            if not st_l:                                 # (ORT-H A1: an ORT tested too)
                continue
            x, p = pred[tid] if tid in pred else self._predict(tr, t0)
            rr_ = float(np.linalg.norm(x[0:3]))              # (the radar's residual pointing bias, bias_mrad per axis, is a
            d_ = x[0:3] / max(rr_, 1e-9)                      # systematic error the filter's sigma does not hold: added across
            perp = np.eye(3) - np.outer(d_, d_)               # the line of sight to the track's covariance, and its rate
            b_ = 1e-3 * BIAS_MRAD                             # (the bias times the closing speed) to the velocity's)
            p = p.copy()
            p[0:3, 0:3] += (rr_ * b_) ** 2 * perp
            p[3:6, 3:6] += (b_ * float(d_ @ x[3:6])) ** 2 * perp
            p[3:6, 3:6] += LINK_VEL_FLOOR_KMS ** 2 * np.eye(3)       # (the velocity the radar knows poorly: a floor)
            s_t = math.sqrt(max(float(p[0, 0] + p[1, 1] + p[2, 2]), 0.0))
            for n in sorted(st_l):
                xl, pl, sl = st_l[n]
                dx = x - xl
                d_pos = float(np.linalg.norm(dx[0:3]))
                best = self.corr_test.get(tid)
                if d_pos > k_thr * (s_t + math.sqrt(3.0) * sl):    # (prefilter, exact: farther than K times the sigmas' bound)
                    if best is None or (best[1] is None and d_pos < best[3]):
                        self.corr_test[tid] = (n, None, thr, d_pos, float(np.linalg.norm(dx[3:6])), 0, LINK_CORR_CYCLES,
                                               None, None)
                    continue
                try:
                    m = float(dx @ np.linalg.solve(p + pl, dx))
                except np.linalg.LinAlgError:
                    continue
                if best is None or best[1] is None or m < best[1]:
                    s_ = p + pl
                    self.corr_test[tid] = (n, m, thr, d_pos, float(np.linalg.norm(dx[3:6])), 0, LINK_CORR_CYCLES,
                                           float(dx[0:3] @ np.linalg.solve(s_[0:3, 0:3], dx[0:3])),
                                           float(dx[3:6] @ np.linalg.solve(s_[3:6, 3:6], dx[3:6])))   # (position, velocity parts)
                if m < thr:
                    passed[(tid, n)] = m
        for tid, n in list(self.corr.items()):             # the associated pairs: kept, or broken (C3)
            if tid not in self.tracks or n not in links:
                self._unlink(tid, t0, "link gone" if tid in self.tracks else "")
            elif (tid, n) in passed:
                self.corr_miss[tid] = 0
            else:
                self.corr_miss[tid] = self.corr_miss.get(tid, 0) + 1
                if self.corr_miss[tid] >= LINK_BREAK_CYCLES:
                    self._unlink(tid, t0, "no longer matches")
        taken_l = set(self.corr.values())
        chosen = {}
        for (tid, n), m in sorted(passed.items(), key=lambda kv: (kv[1], kv[0])):    # (C4: one-to-one, best first)
            if tid in self.corr or n in taken_l or tid in {c[0] for c in chosen} or n in {c[1] for c in chosen}:
                continue
            chosen[(tid, n)] = m
        self.corr_streak = {k: self.corr_streak.get(k, 0) + 1 for k in chosen}
        for (tid, n), c in self.corr_streak.items():       # (the diagnosis shows the streak of the best pair)
            t_ = self.corr_test.get(tid)
            if t_ is not None and t_[0] == n:
                self.corr_test[tid] = t_[:5] + (c, t_[6]) + t_[7:]
        for (tid, n), c in sorted(self.corr_streak.items()):
            if c >= LINK_CORR_CYCLES:
                self.corr[tid], self.corr_miss[tid] = n, 0
                self._event(self.tracks[tid], t0, "linked", why=f"LNK {n:02d}", link=int(n))
                self.corr_streak.pop((tid, n))
        for tid, n in self.corr.items():                   # (the friend knows better: its state is the one kept)
            if n in st_l:
                self.link_state[tid] = (float(t0), st_l[n][0].copy(), st_l[n][1].copy())
            if n in links and links[n].get("identity"):     # (C5, UL-KEEP K4) the identity the link sends, the latest kept
                self.link_ident[tid] = (str(links[n]["identity"]), int(n), float(links[n]["t_s"]))
        if hasattr(self.cms, "linked"):                    # (C5, UL-KEEP K1-K3) the CMS's own: kept after the link is gone
            self.cms.linked = {tid: v[0] for tid, v in self.link_ident.items() if tid in self.tracks}
        self.link_level = {tid: (int(links[n]["level"]), int(n)) for tid, n in self.corr.items()      # (UL-LEVEL N3, N7,
                           if n in links and links[n].get("level") is not None}                     # N8: live only)
        if hasattr(self.cms, "link_level"):
            self.cms.link_level = {tid: v[0] for tid, v in self.link_level.items()}
        if hasattr(self.cms, "link_own"):                  # (ORT-H A1-A3) live associations, then the kept ones (link gone)
            lo = {tid: (int(v[1]), int(v[1]) in self.own_links, False) for tid, v in self.link_ident.items()
                  if tid in self.tracks}
            lo.update({tid: (int(n), int(n) in self.own_links, True) for tid, n in self.corr.items()})
            self.cms.link_own = lo

    def _unlink(self, tid: int, t: float, why: str) -> None:
        """(UL-CORR) The association of track tid broken (why: the event's reason; none when the track is gone)."""
        n = self.corr.pop(tid, None)
        self.corr_miss.pop(tid, None)
        self.link_state.pop(tid, None)
        if why != "link gone":                         # (UL-KEEP K1-K2: kept when the link stops sending, lost when the
            self.link_ident.pop(tid, None)             # track no longer matches a link still sending, or is gone)
        if n is not None and why and tid in self.tracks:
            self._event(self.tracks[tid], t, "link ended", why=f"LNK {n:02d} {why}", link=int(n))

    @staticmethod
    def _family(a: Track, b: Track, t0: float) -> bool:
        """(D8, TM-3) A parent and its child within 20 x SPLIT_WINDOW_S of the split: never merged (no child yet)."""
        for p_, c in ((a, b), (b, a)):
            if c.parent == p_.tid and t0 - c.t_born < 20.0 * SPLIT_WINDOW_S:
                return True
        return False

    def _merge(self, keep: Track, gone: Track, t0: float) -> None:
        """(M4, D7) The younger track merged into the older: the older keeps its number, level, identity, classes and
        the operator's work (the younger's identity only if the older's is pending); when the younger was updated more
        recently, its position estimate updates the older (one measure); the younger dropped "merged into Tn"; the CMS
        forgets the younger and the separation cue it raised with the older."""
        if math.isfinite(gone.t_assoc) and (not math.isfinite(keep.t_assoc) or gone.t_assoc > keep.t_assoc):
            xg, pg = self._predict(gone, t0)
            self._advance(keep, t0)
            h = np.zeros((3, 6))
            h[:, 0:3] = np.eye(3)
            self._kalman(keep, xg[0:3] - keep.x[0:3], h, pg[0:3, 0:3], record=False)
            keep.t_assoc = gone.t_assoc
            keep.misses, keep.retried = 0, False
        if keep.manual:                                # (MANUAL-ID: the kept one's manual identity kept, else the
            pass                                       # merged one's taken)
        elif gone.manual:
            keep.cms_identity, keep.manual = gone.cms_identity, True
        elif keep.cms_identity == "pending" and gone.cms_identity != "pending" and not gone.ort:
            keep.cms_identity = gone.cms_identity   # (ORT: an own RV's identity is never handed over)
        if not keep.at_op and gone.at_op:              # (the operator's AT choice: the kept one's, else the merged one's)
            keep.at_op = gone.at_op
        if keep.class_manual:                          # (MANUAL-CHAR: the same rule for the manual class)
            pass
        elif gone.class_manual:
            keep.cms_probs, keep.class_manual = dict(gone.cms_probs or {}), True
        elif keep.cms_probs is None and gone.cms_probs is not None and not gone.ort:
            keep.cms_probs = dict(gone.cms_probs)
        if keep.ort and not gone.ort:                  # (ORT, O7: merged with another track, evaluated as any again)
            keep.ort = False
            self._event(keep, t0, "own RV track ended", why=f"T{gone.tid} merged into it")
        keep.t_man = max(keep.t_man, gone.t_man)
        keep.merged.append((gone.tid, float(t0)))
        self.n_merged += 1
        if gone.tid in self.corr and keep.tid not in self.corr:     # (UL-CORR: the merged track's link goes to the kept one)
            self.corr[keep.tid], self.corr_miss[keep.tid] = self.corr[gone.tid], 0
            if gone.tid in self.link_state:
                self.link_state[keep.tid] = self.link_state[gone.tid]
        if gone.tid in self.link_ident and keep.tid not in self.link_ident:   # (UL-KEEP K6: the kept track's own first)
            self.link_ident[keep.tid] = self.link_ident[gone.tid]
        self._end(gone, t0, "dropped", f"merged into T{keep.tid}", merged_into=keep.tid)
        self._event(keep, t0, "merged", why=f"T{gone.tid} merged into it", absorbed=gone.tid)
        self._publish(keep, t0)                        # (data link: the kept track's state after the merge)
        merged = getattr(self.cms, "merged", None)
        if merged is not None:
            merged(keep.tid, gone.tid)

    def set_manual(self, tid: int, identity: Optional[str], t: Optional[float] = None) -> bool:
        """(MANUAL-ID, user 14 December 2026) The operator classifies track tid (live, or lost and kept) by hand: one of
        cms.MANUAL_IDENTITIES, or None / "" to remove it (the CMS's own identity back). The CMS scores with it from its
        next evaluation; the track shows it at once. False when no such track (nothing done)."""
        tr = self.tracks.get(int(tid)) or self.coast.get(int(tid))
        if tr is None or tr.ort:                       # (ORT: the system's identity, O4)
            return False
        sent0 = self._sent_view(tr)
        self.cms.set_manual(int(tid), identity or None)
        if identity:
            tr.cms_identity, tr.manual = str(identity), True
        else:
            tr.cms_identity, tr.manual = self.cms.system_identity(int(tid)), False
        if t is not None and self._sent_view(tr) != sent0:
            self._publish(tr, float(t))                 # (data link I2: a live track only, at the action's instant)
        return True

    def set_active_tracking(self, tid: int, value: Optional[str], t: float) -> bool:
        """(User, 15 December 2026) The operator forces ("force": Ku updates, active tracking) or prohibits
        ("prohibit": TWS) the active tracking of track tid whatever its level, class and identity; None / "": the
        rule back. The mode is set again at the next manager cycle after t. False when no such track."""
        if value not in (None, "", "force", "prohibit"):
            raise ValueError(f"active tracking {value!r}: 'force', 'prohibit' or none")
        tr = self.tracks.get(int(tid)) or self.coast.get(int(tid))
        if tr is None or tr.ort:                       # (ORT: always in Ku, O6)
            return False
        tr.at_op = str(value or "")
        if int(tid) in self.tracks:
            self._schedule(int(math.floor(float(t) / self.cm.q + 1e-9)) + 1, "mode", int(tid))
        return True

    def set_manual_class(self, tid: int, cls: Optional[str], t: Optional[float] = None) -> bool:
        """(MANUAL-CHAR, user 14 December 2026) The operator characterises track tid (live, or lost and kept) by hand:
        one of cms.manual_classes() (that class at 1.0 replaces the CMS's probabilities), or None / "" to remove it
        (the CMS's own probabilities back). CMS, threat and display only: nothing of the radar's own (revisit,
        allocation, filter) reads it. The CMS scores with it from its next evaluation; the track shows it at once.
        False when no such track (nothing done)."""
        tr = self.tracks.get(int(tid)) or self.coast.get(int(tid))
        if tr is None or tr.ort:                       # (ORT: the system's class, O5)
            return False
        sent0 = self._sent_view(tr)
        self.cms.set_manual_class(int(tid), cls or None)
        if cls:
            tr.cms_probs, tr.class_manual = {str(cls): 1.0}, True
        else:
            tr.cms_probs, tr.class_manual = self.cms.system_probs(int(tid)), False
        if t is not None and self._sent_view(tr) != sent0:
            self._publish(tr, float(t))                 # (data link I2: a live track only, at the action's instant)
        return True

    def characterisation(self, tr: Track, x: np.ndarray, p: np.ndarray) -> dict:
        """(G1) What the radar measured of a track, for the CMS: RCS per band (mean, spread, count, dBsm), the
        manoeuvre statistic (summed normalised innovations over its window against the chi-square quantile:
        ratio > 1 = detected), speed and its 1 sigma (km/s); None where nothing is measured yet."""
        # (RT-PERF V3, 16 December 2026: the RCS and manoeuvre statistics depend only on the measures' windows, read
        # at every engine step's snapshot -- the chi-square z alone 0.12 ms a track -- so computed again only when a
        # window changed: the same values; speed and its sigma, from the state at t, every time)
        # (RT-PERF P9, 17 December 2026: the key is the stamp of the windows' last change -- unique in the process, set
        # at each append, the only changes --, not the windows' whole content rebuilt; a track never stamped: content)
        key = tr.win or (tuple((b, tuple(q)) for b, q in tr.rcs.items()), tuple(tr.nis))
        memo = self._char_memo.get(tr.tid)
        if memo is not None and memo[0] == key:
            out = dict(memo[1])
        else:
            out = {}
            for b, q in tr.rcs.items():
                v = np.array(q, float)
                out[f"rcs_{b.lower()}"] = (float(v.mean()) if len(v) else None,
                                           float(v.std(ddof=1)) if len(v) > 1 else None, int(len(v)))
            if tr.nis:
                tot = sum(n for n, _ in tr.nis)
                dof = sum(d for _, d in tr.nis)
                out["manoeuvre_ratio"] = float(tot / _chi2_ppf(NIS_P, dof))
                out["manoeuvre_z"] = _chi2_z(tot, dof)               # (the threat model's |a| / sigma scale)
            else:
                out["manoeuvre_ratio"] = out["manoeuvre_z"] = None
            self._char_memo[tr.tid] = (key, dict(out))
        v = x[3:6]
        sp = float(np.linalg.norm(v))
        u = v / max(sp, 1e-12)
        out["speed_kmps"] = sp
        out["sigma_speed_kmps"] = math.sqrt(max(float(u @ p[3:6, 3:6] @ u), 0.0))
        out["manoeuvre"] = TrackManager.manoeuvring(tr, tr.t)          # (M2) a manoeuvre detected, held
        return out

    def _lost_by_uncertainty(self, tr: Track, x, p, t: float) -> bool:
        if (LOST_FRESH_PERIODS > 0.0 and math.isfinite(tr.t_assoc)       # (user, 20 December 2026) updated lately: found
                and t - tr.t_assoc < LOST_FRESH_PERIODS * self._period(tr)):   # again, not lost on its covariance alone
            return False
        f_ghz = self.cm.secs[tr.sid].f_ku if tr.mode == "ku" else self.cm.secs[tr.sid].f_s
        if self._ang_sigma_deg(x, p) > LOST_HPBW * float(rm.hpbw_deg(f_ghz)):
            self._end(tr, t, "lost", "angular uncertainty")
            return True
        return False

    def _end(self, tr: Track, t: float, status: str, why: str, **kw) -> None:
        tr.status, tr.why = status, why
        self._event(tr, t, status, why=why, **kw)
        if not tr.ort:
            self._drop(tr.tid, t, kw.get("merged_into"))   # (data link: the receivers drop it)
            self._rv_drop(tr.tid, t, kw.get("merged_into"))   # (RV-4: the RV feed, a merge redirects)
        del self.tracks[tr.tid]
        self._rv_hist.pop(tr.tid, None)                # (RV-3)
        self.corr.pop(tr.tid, None)                    # (UL-CORR: its association gone with it)
        self.link_state.pop(tr.tid, None)
        self.link_ident.pop(tr.tid, None)
        self._char_memo.pop(tr.tid, None)              # (RT-PERF V3)
        self.link_level.pop(tr.tid, None)
        self.corr_miss.pop(tr.tid, None)
        for key in [k for k in self.corr_streak if k[0] == tr.tid]:
            del self.corr_streak[key]
        for key in [k for k in self.merge_streak if tr.tid in k]:
            del self.merge_streak[key]
        if status == "lost":                           # (D10) its prediction kept for its re-acquisition
            tr.t_lost = float(t)
            self.coast[tr.tid] = tr
        else:
            for k in [k for k in self.no_merge if tr.tid in k]:
                del self.no_merge[k]

    def _task(self, tr: Track, t0: float) -> List[tuple]:
        """A Ku update look of the track as a task released at t0: (face, band, release, prio, deadline, duration,
        label, run)."""
        sc = self.cm.secs.get(tr.sid)
        if sc is None:
            return []
        x, p = self._view(tr, t0)
        r = float(np.linalg.norm(x[0:3]))
        d_s = self.cm.rot(t0).T @ (x[0:3] / max(r, 1e-9))
        face, cos_t = self._observable(tr, d_s, sc, t0)
        if face < 0:                                   # (no face can point there: no look, no miss, coasting)
            self._schedule_update(tr, max(_cycle(t0 + self._period(tr), self.cm.q), _cycle(t0, self.cm.q) + 1))
            return []
        run = self.cm._run
        self.cm._run += 1
        gate = max(GATE_SIGMA * self._range_sigma_km(x, p), GATE_RANGE_CELLS * self._ku_cell_km(sc))
        vr = float((x[0:3] / max(r, 1e-9)) @ x[3:6]) * 1e3
        hp = float(rm.hpbw_deg(sc.f_ku)) / max(cos_t, 1e-3)
        # (c) uncertain: the confirmation's cluster; (M1, D4) or a manoeuvre envelope across beyond a share of the beam
        cluster = (self._ang_sigma_deg(x, p) > CLUSTER_HPBW * hp
                   or math.degrees(self.env_km(tr, t0) / max(r, 1e-9)) > CLUSTER_ENV_HPBW * hp)
        dur = sc.ku_look_s * (len(sc.cl.beams) if (cluster and sc.cl.name == "sequential") else 1)
        t_ref = tr.t_assoc if math.isfinite(tr.t_assoc) else tr.t
        self.runs[run] = (tr.tid, dur, r, vr, t0, gate, cluster, t_ref)
        if len(self.runs) > 200000:
            for old in [z for z in self.runs if z < run - 100000]:
                del self.runs[old]
        return [(face, "Ku", t0, track_prio(tr.level), t0 + self._period(tr), dur, f"track {tr.tid}", run)]

    def _observable(self, tr: Track, d_s: np.ndarray, sc, t: float) -> Tuple[int, float]:
        """(Observability) The Ku face that can point at the track's predicted direction (observable_face), the track's
        "not observable" state entered or left (an event each way: the display, the journal); no miss is counted while
        not observable (option A, user 13 December 2026): lost only by its uncertainty or out of the domain."""
        face, cos_t = observable_face(d_s, "Ku", float(sc.f_ku), self.eps_win)
        if face < 0:
            self.n_unobs_skips += 1
            if not tr.unobs:
                tr.unobs = True
                self.n_unobs += 1
                self._event(tr, t, "not observable", why="no face can point at it")
        elif tr.unobs:
            tr.unobs = False
            self._event(tr, t, "observable", why=f"face {face}")
        return face, cos_t

    def _ku_cell_km(self, sc) -> float:
        wf = self._ku_wf(sc.sid)
        return RANGE_CELL_KM_MHZ / max(float(wf.get("sig_bw_mhz", 1.0)), 1e-6)

    def _ku_wf(self, sid: str) -> dict:
        # (performance, 22 December 2026: asked at every Ku update; kept per volume while the plan's tracking
        # result is the same object -- a hot update sets another)
        res = self.cm.res_tracking
        memo = getattr(self, "_ku_wf_memo", None)
        if memo is None or memo[0] is not res:
            memo = self._ku_wf_memo = (res, {})
        wf = memo[1].get(sid)
        if wf is None:
            wf = {}
            for t in (res or {}).get("sectors", []):
                if t["id"] == sid:
                    wf = t.get("ku_confirm_wf") or {}
                    break
            memo[1][sid] = wf
        return wf

    @staticmethod
    def run_gate(rn: tuple, t: float) -> float:
        """(M1) A Ku update's range gate at t: its sigma / cells gate plus the manoeuvre envelope since the track's last
        update known when the look was released."""
        dt = min(max(float(t) - rn[7], 0.0), GATE_DT_MAX_S)
        return rn[5] + 0.5 * GATE_ACCEL_KMPS2 * dt * dt

    def decision_s(self, run: int, t_s: float) -> float:
        rn = self.runs[run]
        _tid, dur, r0, vr, t0 = rn[:5]
        return t_s + dur + 2.0 * (r0 + vr * (t_s - t0) * 1e-3 + self.run_gate(rn, t_s)) / C_KMPS

    def judge(self, run: int, t_s: float, look_id, oracle) -> Optional[int]:
        """The Ku update executed at t_s: its look answered, the track updated or its miss counted; the cycle of the
        next event it schedules (None: nothing before its next periodic update already known)."""
        rn = self.runs[run]
        tid, dur, r0, vr0, t0, _gate0, cluster = rn[:7]
        tr = self.tracks.get(tid)
        if tr is None:
            return None
        cm = self.cm
        sc = cm.secs[tr.sid]
        q = cm.q
        t_dec = self.decision_s(run, t_s)
        x, _p = self._view(tr, t_s)
        r_pred = float(np.linalg.norm(x[0:3]))
        d_s = cm.rot(t_s).T @ (x[0:3] / max(r_pred, 1e-9))
        face, cos_t = self._observable(tr, d_s, sc, t_s)
        if face < 0:                                   # (not observable at execution: no look, no miss)
            tr.retried = False
            return self._schedule_update(tr, max(_cycle(t0 + self._period(tr), q), _cycle(t_dec, q)))
        hp = float(rm.hpbw_deg(sc.f_ku)) / max(cos_t, 1e-3)
        n_f, e_u, _ = cm._face(face)
        gain0 = sc.snr_ku_ref * 10.0 ** (sc.m_ku_db / 10.0)
        if cluster:
            beams, eirp, seq = sc.cl.beams, float(sc.cl.eirp), sc.cl.name == "sequential"
        else:
            beams, eirp, seq = ((0.0, 0.0, 1.0, 1.0),), 1.0, True
        from .confirm import offset_dir
        best = None
        fa = False
        for qb, (cx, cy, ku, kv) in enumerate(beams):
            t_b = t_s + (qb * sc.ku_look_s if seq else 0.0)
            db = offset_dir(d_s, n_f, e_u, cx * hp, cy * hp) if (cx or cy) else d_s
            lk = Look.trusted(look_id=look_id(), t_s=float(t_b), face=int(face), band="Ku",
                              dir_ship=tuple(float(a) for a in db), freq_ghz=sc.f_ku, pol="V",
                              waveform=f"{tr.sid}:ku", hpbw_deg=hp)
            cm.looks.append(lk)
            cm.info_room()
            cm.look_info[int(lk.look_id)] = (max(r_pred, 0.0), float(sc.ku_look_s))
            self.looks_n += 1
            for e in oracle(lk):
                if not e.range_km > 0.0 or abs(float(e.range_km) - (r0 + vr0 * (t_b - t0) * 1e-3)) > self.run_gate(rn, t_b):
                    continue
                cm.echoes.append(e)
                if cm._lost(lk, e, sc.ku_train):
                    continue
                snr = (gain0 * (sc.r_det_km / float(e.range_km)) ** 4
                       * 10.0 ** ((float(e.rcs_dbsm) - sc.rcs_cls_ku_db - float(e.path_loss_db)) / 10.0)
                       * eirp * float(trk._tx_gain(e.off_u_deg / hp, e.off_v_deg / hp, ku, kv)))
                z = 0.5 * float(cm.rng.noncentral_chisquare(2, max(2.0 * snr, 1e-300)))
                if z > cm.thr1 and (best is None or snr > best[0]):
                    best = (snr, e, t_b, db, z)
            if int(cm.rng.poisson(rm.DETECT_PFA * cm.n_cells)) > 0:
                fa = True
        nxt = []
        if best is not None:
            snr, e, t_b, db, z = best
            # (G1) the Ku RCS measured: the echo's apparent RCS scaled by the measured over the mean SNR
            tr.rcs["Ku"].append(float(e.rcs_dbsm) - float(e.path_loss_db)
                                + 10.0 * math.log10(max(z - 1.0, 1e-3) / max(snr, 1e-12)))
            tr.win = next(_WIN)
            self._advance(tr, t_b)
            sig = K_ML_KU * hp / math.sqrt(max(snr, 1e-12))
            ex = cm.bias_deg + sig * float(cm.rng.standard_normal())
            ey = cm.bias_deg + sig * float(cm.rng.standard_normal())
            d_true = offset_dir(db, n_f, e_u, e.off_u_deg, e.off_v_deg)
            d_meas = cm.rot(t_b) @ offset_dir(d_true, n_f, e_u, ex, ey)
            wf = self._ku_wf(tr.sid)
            cell = RANGE_CELL_KM_MHZ / max(float(wf.get("sig_bw_mhz", 1.0)), 1e-6)
            sig_r = cell / math.sqrt(2.0 * max(snr, 1e-12))
            r_meas = float(e.range_km) + sig_r * float(cm.rng.standard_normal())
            self._update_pos(tr, d_meas, r_meas, sig, sig_r)
            # the measure as a Ku plot of the display (user, 13 December 2026): ship frame, what the radar measured
            u_s = cm.rot(t_b).T @ d_meas
            self.hits.append({"t_s": float(t_b), "face": int(face), "track": tr.tid, "range_km": r_meas,
                              "range_rate_mps": float(e.range_rate_mps),
                              "dir_ship": tuple(float(a) for a in u_s / max(float(np.linalg.norm(u_s)), 1e-12)),
                              "snr_db": 10.0 * math.log10(max(snr, 1e-12))})
            if len(self.hits) > 100000:
                del self.hits[:50000]
            t_coh = float(wf.get("n_pulses", 1)) * float(wf.get("pri_ms", 0.0)) * 1e-3
            if t_coh > 0.0:
                lam_km = C_KMPS / (sc.f_ku * 1e9)
                sig_v = lam_km / (2.0 * t_coh) / math.sqrt(2.0 * max(snr, 1e-12))
                self._update_vr(tr, 1e-3 * float(e.range_rate_mps) + sig_v * float(cm.rng.standard_normal()), sig_v)
            tr.misses, tr.retried, tr.t_assoc, tr.n_upd = 0, False, float(t_b), tr.n_upd + 1
            tr.ku_seen = True
            self._publish(tr, t_dec)
            nxt.append(self._schedule_update(tr, max(_cycle(t0 + self._period(tr), q), _cycle(t_dec, q))))
        else:
            if fa:
                self._event(tr, t_dec, "false alarm in the gate")
            tr.misses += 1
            if tr.misses >= MISSES_LOST:
                self._end(tr, t_dec, "lost", "missed updates")
                return None
            if not tr.retried:
                tr.retried = True
                nxt.append(self._schedule_update(tr, _cycle(t_dec, q)))
            else:
                tr.retried = False
                nxt.append(self._schedule_update(tr, max(_cycle(t0 + self._period(tr), q), _cycle(t_dec, q))))
        return min(nxt) if nxt else None

    def adopt(self, old: "TrackManager", k: int) -> None:
        """A plan swapped or a seek (the engine's start_at): the tracks, the CMS's memory and its pending answers are
        the radar's, kept; the Ku updates queued in the old engine are gone: each Ku track gets one at the next cycle."""
        self._tid = max(self._tid, old._tid)
        self.cms = old.cms
        self.merge_streak, self.no_merge = dict(old.merge_streak), dict(old.no_merge)     # (TM-1)
        self.link_up = old.link_up                                                        # (DATALINK UP)
        self.ul, self.corr = old.ul, dict(old.corr)                                       # (UL-CORR)
        self.corr_streak, self.corr_miss = dict(old.corr_streak), dict(old.corr_miss)
        self.link_state = dict(old.link_state)
        self.link_ident = dict(old.link_ident)                                            # (UL-KEEP)
        self.link_level = dict(old.link_level)                                            # (UL-LEVEL)
        self.own_links = set(old.own_links)                                               # (ORT-H)
        self._look_upd, self.coast = dict(old._look_upd), dict(old.coast)
        self.n_merged, self.n_reoffered = old.n_merged, old.n_reoffered
        self.n_reacquired, self.n_manoeuvre = old.n_reacquired, old.n_manoeuvre
        self.n_unobs, self.n_unobs_skips = old.n_unobs, old.n_unobs_skips
        for tid, tr in old.tracks.items():
            if tr.sid in self.secs and tr.sid in self.cm.secs:
                self.tracks[tid] = tr
        for kk, evs in old.due_ev.items():
            for kind, pl in evs:
                if kind in ("level", "cms", "mode") and kk > k:
                    self._schedule(kk, kind, pl)
        self.cms_cycle = old.cms_cycle if self.tracks else None
        if self.tracks and not any(kind == "cms" for evs in self.due_ev.values() for kind, _ in evs):
            self.cms_cycle = k + 1
            self._schedule(k + 1, "cms", None)
        for tr in self.tracks.values():
            if tr.mode == "ku":
                self._schedule_update(tr, k + 1)

    # ------------------------------------------------------------------------------------------- output
    def snapshot(self, t: float) -> List[dict]:
        """The live tracks at t, in the ship frame (the player, the journal)."""
        rot = self.cm.rot(t)
        out = []
        for tid in sorted(self.tracks):
            tr = self.tracks[tid]
            x, p = self._view(tr, t)
            out.append({"track": tid, "t_s": float(t), "sector": tr.sid, "level": tr.level, "mode": tr.mode,
                        "r_km": [float(a) for a in rot.T @ x[0:3] + ARRAY_KM],        # (F1: from the centre of gravity)
                        "v_kmps": [float(a) for a in rot.T @ x[3:6]],
                        "sigma_deg": self._ang_sigma_deg(x, p), "sigma_r_km": self._range_sigma_km(x, p),
                        "t_born_s": tr.t_born, "updates": tr.n_upd, "char": self.characterisation(tr, x, p),
                        "class_probs": tr.cms_probs, "identity": tr.cms_identity, "job": tr.job,
                        "manual": bool(tr.manual),                                  # (MANUAL-ID) the label's "M"
                        "class_manual": bool(tr.class_manual),                      # (MANUAL-CHAR) the class tag's "M"
                        "at_op": tr.at_op,                                          # (the operator's AT choice)
                        "ort": bool(tr.ort),                                        # (ORT) an own RV track
                        "ort_info": tr.ort_info,                                    # (ORT-H D1) its state
                        "manoeuvre": self.manoeuvring(tr, t),                       # (TM-1, D13) the display
                        "observable": not tr.unobs,                                 # (observability) the display
                        "merged": [[int(a), float(b)] for a, b in tr.merged],
                        "link": self.corr.get(tid),
                        "link_test": None if tid in self.corr else self.corr_test.get(tid),   # (UL-CORR) the diagnosis
                        "link_why": self.corr_why,
                        "link_level": (list(self.link_level[tid]) if tid in self.link_level else None),  # (UL-LEVEL N10)
                        "link_kept": (None if tid in self.corr or tid not in self.link_ident    # (UL-KEEP K8) the
                                      else list(self.link_ident[tid]))})              # identity kept, its LNK, last t                                # (UL-CORR) its LNK number, or None
        return out

    def drain(self) -> List[dict]:
        out, self.events = self.events, []
        return out

    def drain_hits(self) -> List[dict]:
        out, self.hits = self.hits, []
        return out

    def drain_link(self) -> List[dict]:
        """(Data link) The messages published since the last drain, in their publication order."""
        out, self.link = self.link, []
        return out

    def drain_rv(self) -> List[dict]:
        """(RV-3) The radar -> RV guidance feed's messages since the last drain, in their emission order."""
        out, self.rv_link = self.rv_link, []
        return out


_CHI2: Dict[Tuple[float, int], float] = {}


def _chi2_ppf(p: float, dof: int) -> float:
    v = _CHI2.get((p, dof))
    if v is None:
        from scipy.stats import chi2
        v = _CHI2[(p, dof)] = float(chi2.ppf(p, dof))
    return v


def _chi2_z(x: float, dof: int) -> float:
    """The Gaussian-equivalent z of a chi-square statistic (0 at or below its median side, capped at 8)."""
    from scipy.stats import chi2, norm
    return float(min(8.0, max(0.0, norm.isf(max(float(chi2.sf(x, dof)), 1e-300)))))


def _cycle(t: float, q: float) -> int:
    return int(math.ceil(t / q - 1e-9))
