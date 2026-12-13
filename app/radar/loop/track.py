#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK -- the tracks of the play (radar skeleton gap F, framing F1-F12 accepted by the user on 12 December 2026,
Documentation/Tracking_domain_specification.md section 6; values [D]).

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
Not in this version (F12): multiple hypotheses, merge / split, characterisation, deception verification, adaptive
revisit; the volumes in a frame other than the ship's tested in the plan's frame (no rotation since the plan).
"""
from __future__ import annotations

import math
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

from cms import cms as cms_
from .interface import Look

C_KMPS = 299792.458
TWS_MAX_LEVEL = int(P.get("tool.loop.track_tws_max_level"))
MISSES_LOST = int(P.get("tool.loop.track_misses_lost"))
LOST_HPBW = float(P.get("tool.loop.track_lost_hpbw"))
GATE_SIGMA = float(P.get("tool.loop.track_gate_sigma"))
GATE_RANGE_CELLS = float(P.get("tool.loop.confirmed_gate_range_cells"))
MERGE_HPBW = float(P.get("tool.loop.merge_hpbw"))
INIT_DT_S = float(P.get("tool.loop.track_init_dt_s"))
CLUSTER_HPBW = float(P.get("tool.loop.track_cluster_hpbw"))
RCS_WINDOW = int(P.get("tool.loop.char_rcs_window"))
NIS_WINDOW = int(P.get("tool.loop.char_nis_window"))
NIS_P = float(P.get("tool.loop.char_nis_p"))
VR_OPEN_SIGMA_KMPS = 0.01          # radial velocity at the opening: the Ku confirmation's (10 m/s, [D] with F2)
K_ML_KU = float(rm.angle_k_tx("Ku"))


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
    job: int = -1                       # the confirmation that opened it (its S plots coloured as it)


class TrackManager:
    """The tracks of one session (both engines), owned by radar.loop.confirm.ConfirmManager (cm)."""

    def __init__(self, cm, mission: dict) -> None:
        self.cm = cm
        g = mission.get("global", {}) or {}
        self.secs = {s["id"]: trk._with_mission_settings(s, g) for s in mission.get("sectors", [])}
        self.di_km = th.di_radius_km(mission)
        self.tracks: Dict[int, Track] = {}
        self.due_ev: Dict[int, List[tuple]] = {}            # cycle -> [(kind, payload)]
        self.runs: Dict[int, Tuple[int, float, float, float, float, float]] = {}   # run -> (tid, dur, r0, vr, t0, gate)
        self.cms = cms_.ProvisionalCMS()
        self.cms_cycle: Optional[int] = None                 # the next evaluation's cycle
        self.events: List[dict] = []                         # opened / lost / dropped / level / mode (drained)
        self.hits: List[dict] = []                           # the Ku updates' measures, the display's Ku plots (drained)
        self.looks_n = 0
        self._tid = 0
        self._sec_cache: Dict[str, tuple] = {}
        self.n_face = np.array([np.array(mo.face_frame(p)[0], float) for p in mo.FACE_PHI])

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
        q2 = tr.sa_kmps2 ** 2
        adt = abs(dt)
        q = np.zeros((6, 6))
        q[0:3, 0:3] = q2 * adt ** 3 / 3.0 * np.eye(3)
        q[0:3, 3:6] = q[3:6, 0:3] = q2 * adt ** 2 / 2.0 * np.sign(dt) * np.eye(3)
        q[3:6, 3:6] = q2 * adt * np.eye(3)
        return f @ tr.x, f @ tr.p @ f.T + q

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
        st = r * math.radians(sig_deg)
        self._kalman(tr, innov, h, np.diag([sig_r_km ** 2, st ** 2, st ** 2]))

    def _update_vr(self, tr: Track, vr_kmps: float, sig_kmps: float) -> None:
        r = float(np.linalg.norm(tr.x[0:3]))
        d = tr.x[0:3] / max(r, 1e-9)
        v = tr.x[3:6]
        h = np.zeros((1, 6))
        h[0, 0:3] = (v - (d @ v) * d) / max(r, 1e-9)
        h[0, 3:6] = d
        self._kalman(tr, np.array([vr_kmps - float(d @ v)]), h, np.array([[sig_kmps ** 2]]))

    @staticmethod
    def _kalman(tr: Track, innov: np.ndarray, h: np.ndarray, r: np.ndarray) -> None:
        s = h @ tr.p @ h.T + r
        s_inv = np.linalg.inv(s)
        tr.nis.append((float(innov @ s_inv @ innov), len(innov)))            # (G1) the manoeuvre statistic
        k = tr.p @ h.T @ s_inv
        tr.x = tr.x + k @ innov
        ikh = np.eye(6) - k @ h
        tr.p = ikh @ tr.p @ ikh.T + k @ r @ k.T                       # (Joseph)
        tr.p = 0.5 * (tr.p + tr.p.T)

    def _face_of(self, d_ship: np.ndarray) -> Tuple[int, float]:
        c = self.n_face @ d_ship
        f = int(np.argmax(c))
        return f, float(c[f])

    def _in_volume(self, tr: Track, t: float) -> bool:
        """The predicted position inside its volume (angles in the plan's ship frame, range within the volume's)."""
        sec = self.secs.get(tr.sid)
        x, _ = self._predict(tr, t)
        r = float(np.linalg.norm(x[0:3]))
        if sec is None or r > float(sec.get("range_km", math.inf)):
            return False
        d = self.cm.rot(t).T @ (x[0:3] / max(r, 1e-9))
        phi = math.degrees(math.atan2(d[1], d[0])) % 360.0
        eps = math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))
        ns = types.SimpleNamespace(phi=np.array([phi]), eps=np.array([eps]))
        try:
            return bool(mo.Sphere._mask(ns, sec)[0])
        except Exception:
            return False

    def _schedule(self, k: int, kind: str, payload) -> int:
        self.due_ev.setdefault(int(k), []).append((kind, payload))
        return int(k)

    def _schedule_update(self, tr: Track, k: int) -> int:
        tr.gen += 1
        tr.k_next = int(k)
        return self._schedule(k, "update", (tr.tid, tr.gen))

    def _event(self, tr: Track, t: float, what: str, **kw) -> None:
        self.events.append({"t_s": float(t), "track": tr.tid, "event": what, "level": tr.level, "mode": tr.mode, **kw})

    def _period(self, tr: Track) -> float:
        return th.level_params(tr.level).period_s

    def _mode_for(self, tr: Track, t: float) -> str:
        """TWS when the level allows it, its volume revisits fast enough (B1) and it is inside its volume."""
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
        """A confirmed plot (radar.loop.confirm.Job) opens a track at its measure's instant; the cycle of its first event."""
        if j.sid not in self.secs:
            return None
        tgt, sa, vt, _rr = self._sec(j.sid)
        d = np.asarray(j.d_in, float)
        x = np.zeros(6)
        x[0:3] = j.r_km * d
        x[3:6] = 1e-3 * j.vr_mps * d
        st = j.r_km * math.radians(j.sig_deg)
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
        self.tracks[tr.tid] = tr
        tr.job = int(j.jid)
        tr.mode = self._mode_for(tr, t_dec)
        self._event(tr, t_dec, "opened", sector=j.sid)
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
        best = None
        t = float(job.t_r)
        for tr in self.tracks.values():
            x, p = self._predict(tr, t)
            r = float(np.linalg.norm(x[0:3]))
            d = x[0:3] / max(r, 1e-9)
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(job.d_in @ d)))))
            s_ang = math.hypot(self._ang_sigma_deg(x, p), job.sig_deg)
            if ang > max(GATE_SIGMA * s_ang, MERGE_HPBW * job.hp_s_deg):
                continue
            s_r = math.hypot(self._range_sigma_km(x, p), job.cell_km / math.sqrt(2.0 * max(job.snr_lin, 1e-12)))
            if abs(job.r_km - r) > max(GATE_SIGMA * s_r, GATE_RANGE_CELLS * job.cell_km):
                continue
            dist = (ang / max(s_ang, 1e-12)) ** 2 + ((job.r_km - r) / max(s_r, 1e-12)) ** 2
            if best is None or dist < best[0]:
                best = (dist, tr)
        if best is None:
            return False
        tr = best[1]
        self._advance(tr, t)
        sig_r = job.cell_km / math.sqrt(2.0 * max(job.snr_lin, 1e-12))
        r_m = float(job.r_km) + sig_r * float(self.cm.rng.standard_normal())
        self._update_pos(tr, np.asarray(job.d_in, float), r_m, float(job.sig_deg), sig_r)
        tr.t_assoc, tr.n_upd = t, tr.n_upd + 1
        if math.isfinite(getattr(job, "rcs_db", math.nan)):
            tr.rcs["S"].append(float(job.rcs_db))
        if tr.mode == "tws":
            tr.misses = 0
        return True

    def flush(self, k: int) -> List[tuple]:
        """The events of cycle k (CMS answers, CMS evaluation, checks, Ku updates): the tasks to inject now."""
        evs = self.due_ev.pop(int(k), [])
        if not evs:
            return []
        q = self.cm.q
        t0 = k * q
        out = []
        order = {"level": 0, "cms": 1, "update": 2}
        for kind, pl in sorted(evs, key=lambda e: (order[e[0]], e[1][0] if e[0] == "update" else -1)):
            if kind == "level":
                for tid, v in sorted(pl.items()):
                    tr = self.tracks.get(tid)
                    if tr is None:
                        continue
                    if v.drop:
                        self._end(tr, t0, "dropped", v.drop)
                        continue
                    if v.class_probs is not None:
                        tr.cms_probs = dict(v.class_probs)
                    if getattr(v, "identity", ""):
                        tr.cms_identity = str(v.identity)
                    if v.level != tr.level:
                        prev, tr.level = tr.level, v.level
                        self._event(tr, t0, "level", previous=prev, score=v.score)
                        if tr.mode == "ku" and _cycle(tr.t_assoc + self._period(tr), q) < tr.k_next:
                            self._schedule_update(tr, max(_cycle(tr.t_assoc + self._period(tr), q), k + 1))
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
        for tid in sorted(self.tracks):
            tr = self.tracks[tid]
            x, p = self._predict(tr, t0)
            r = float(np.linalg.norm(x[0:3]))
            if r > self.di_km:
                self._end(tr, t0, "dropped", th.OUT_OF_DOMAIN)
                continue
            if self._lost_by_uncertainty(tr, x, p, t0):
                continue
            if tr.mode == "tws":
                if t0 - tr.t_assoc > MISSES_LOST * self._sec(tr.sid)[3]:
                    self._end(tr, t0, "lost", "no associated detection")
                    continue
                self._set_mode(tr, t0, k, out)         # out of its volume -> Ku
            r_s = rot.T @ x[0:3]
            v_s = rot.T @ x[3:6]
            reports.append(cms_.TrackReport(tid, tuple(float(a) for a in r_s), tuple(float(a) for a in v_s),
                                            r * math.radians(self._ang_sigma_deg(x, p)), {}, tr.level,
                                            self.characterisation(tr, x, p), t0 - tr.t_born))
        if reports:
            verdicts = self.cms.evaluate(t0, reports)
            self._schedule(_cycle(t0 + cms_.CMS_LATENCY_S, q), "level", verdicts)
        if self.tracks:
            self.cms_cycle = k + max(1, int(round(cms_.CMS_PERIOD_S / q)))
            self._schedule(self.cms_cycle, "cms", None)
        else:
            self.cms_cycle = None

    @staticmethod
    def characterisation(tr: Track, x: np.ndarray, p: np.ndarray) -> dict:
        """(G1) What the radar measured of a track, for the CMS: RCS per band (mean, spread, count, dBsm), the
        manoeuvre statistic (summed normalised innovations over its window against the chi-square quantile:
        ratio > 1 = detected), speed and its 1 sigma (km/s); None where nothing is measured yet."""
        out = {}
        for b, q in tr.rcs.items():
            v = np.array(q, float)
            out[f"rcs_{b.lower()}"] = (float(v.mean()) if len(v) else None,
                                       float(v.std(ddof=1)) if len(v) > 1 else None, int(len(v)))
        if tr.nis:
            tot = sum(n for n, _ in tr.nis)
            dof = sum(d for _, d in tr.nis)
            out["manoeuvre_ratio"] = float(tot / _chi2_ppf(NIS_P, dof))
            out["manoeuvre_z"] = _chi2_z(tot, dof)                   # (the threat model's |a| / sigma scale)
        else:
            out["manoeuvre_ratio"] = out["manoeuvre_z"] = None
        v = x[3:6]
        sp = float(np.linalg.norm(v))
        u = v / max(sp, 1e-12)
        out["speed_kmps"] = sp
        out["sigma_speed_kmps"] = math.sqrt(max(float(u @ p[3:6, 3:6] @ u), 0.0))
        return out

    def _lost_by_uncertainty(self, tr: Track, x, p, t: float) -> bool:
        f_ghz = self.cm.secs[tr.sid].f_ku if tr.mode == "ku" else self.cm.secs[tr.sid].f_s
        if self._ang_sigma_deg(x, p) > LOST_HPBW * float(rm.hpbw_deg(f_ghz)):
            self._end(tr, t, "lost", "angular uncertainty")
            return True
        return False

    def _end(self, tr: Track, t: float, status: str, why: str) -> None:
        tr.status, tr.why = status, why
        self._event(tr, t, status, why=why)
        del self.tracks[tr.tid]

    def _task(self, tr: Track, t0: float) -> List[tuple]:
        """A Ku update look of the track as a task released at t0: (face, band, release, prio, deadline, duration,
        label, run)."""
        sc = self.cm.secs.get(tr.sid)
        if sc is None:
            return []
        x, p = self._predict(tr, t0)
        r = float(np.linalg.norm(x[0:3]))
        d_s = self.cm.rot(t0).T @ (x[0:3] / max(r, 1e-9))
        face, cos_t = self._face_of(d_s)
        run = self.cm._run
        self.cm._run += 1
        gate = max(GATE_SIGMA * self._range_sigma_km(x, p), GATE_RANGE_CELLS * self._ku_cell_km(sc))
        vr = float((x[0:3] / max(r, 1e-9)) @ x[3:6]) * 1e3
        hp = float(rm.hpbw_deg(sc.f_ku)) / max(cos_t, 1e-3)
        cluster = self._ang_sigma_deg(x, p) > CLUSTER_HPBW * hp     # (c) uncertain: the confirmation's cluster
        dur = sc.ku_look_s * (len(sc.cl.beams) if (cluster and sc.cl.name == "sequential") else 1)
        self.runs[run] = (tr.tid, dur, r, vr, t0, gate, cluster)
        if len(self.runs) > 200000:
            for old in [z for z in self.runs if z < run - 100000]:
                del self.runs[old]
        return [(face, "Ku", t0, track_prio(tr.level), t0 + self._period(tr), dur, f"track {tr.tid}", run)]

    def _ku_cell_km(self, sc) -> float:
        wf = self._ku_wf(sc.sid)
        return 0.15 / max(float(wf.get("sig_bw_mhz", 1.0)), 1e-6)

    def _ku_wf(self, sid: str) -> dict:
        for t in (self.cm.res_tracking or {}).get("sectors", []):
            if t["id"] == sid:
                return t.get("ku_confirm_wf") or {}
        return {}

    def decision_s(self, run: int, t_s: float) -> float:
        _tid, dur, r0, vr, t0, gate, _cl = self.runs[run]
        return t_s + dur + 2.0 * (r0 + vr * (t_s - t0) * 1e-3 + gate) / C_KMPS

    def judge(self, run: int, t_s: float, look_id, oracle) -> Optional[int]:
        """The Ku update executed at t_s: its look answered, the track updated or its miss counted; the cycle of the
        next event it schedules (None: nothing before its next periodic update already known)."""
        tid, dur, r0, vr0, t0, gate, cluster = self.runs[run]
        tr = self.tracks.get(tid)
        if tr is None:
            return None
        cm = self.cm
        sc = cm.secs[tr.sid]
        q = cm.q
        t_dec = self.decision_s(run, t_s)
        x, _p = self._predict(tr, t_s)
        r_pred = float(np.linalg.norm(x[0:3]))
        d_s = cm.rot(t_s).T @ (x[0:3] / max(r_pred, 1e-9))
        face, cos_t = self._face_of(d_s)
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
            lk = Look(look_id=look_id(), t_s=float(t_b), face=int(face), band="Ku",
                      dir_ship=tuple(float(a) for a in db), freq_ghz=sc.f_ku, pol="V", waveform=f"{tr.sid}:ku",
                      hpbw_deg=hp)
            cm.looks.append(lk)
            if len(cm.look_info) > 200000:
                cm.look_info.clear()
            cm.look_info[int(lk.look_id)] = (max(r_pred, 0.0), float(sc.ku_look_s))
            self.looks_n += 1
            for e in oracle(lk):
                if not e.range_km > 0.0 or abs(float(e.range_km) - (r0 + vr0 * (t_b - t0) * 1e-3)) > gate:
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
            self._advance(tr, t_b)
            sig = K_ML_KU * hp / math.sqrt(max(snr, 1e-12))
            ex = cm.bias_deg + sig * float(cm.rng.standard_normal())
            ey = cm.bias_deg + sig * float(cm.rng.standard_normal())
            d_true = offset_dir(db, n_f, e_u, e.off_u_deg, e.off_v_deg)
            d_meas = cm.rot(t_b) @ offset_dir(d_true, n_f, e_u, ex, ey)
            wf = self._ku_wf(tr.sid)
            cell = 0.15 / max(float(wf.get("sig_bw_mhz", 1.0)), 1e-6)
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
        for tid, tr in old.tracks.items():
            if tr.sid in self.secs and tr.sid in self.cm.secs:
                self.tracks[tid] = tr
        for kk, evs in old.due_ev.items():
            for kind, pl in evs:
                if kind in ("level", "cms") and kk > k:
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
            x, p = self._predict(tr, t)
            out.append({"track": tid, "t_s": float(t), "sector": tr.sid, "level": tr.level, "mode": tr.mode,
                        "r_km": [float(a) for a in rot.T @ x[0:3]], "v_kmps": [float(a) for a in rot.T @ x[3:6]],
                        "sigma_deg": self._ang_sigma_deg(x, p), "sigma_r_km": self._range_sigma_km(x, p),
                        "t_born_s": tr.t_born, "updates": tr.n_upd, "char": self.characterisation(tr, x, p),
                        "class_probs": tr.cms_probs, "identity": tr.cms_identity, "job": tr.job})
        return out

    def drain(self) -> List[dict]:
        out, self.events = self.events, []
        return out

    def drain_hits(self) -> List[dict]:
        out, self.hits = self.hits, []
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
