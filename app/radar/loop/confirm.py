#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONFIRM -- the Ku confirmation of the S detections played in the loop (radar skeleton gap E, framing accepted by the
user 10 December 2026, Documentation/radar/Radar_skeleton_gap_analysis.md; values E1-E17 [D]).

Every S detection, true target or false alarm (the radar cannot tell them apart), is confirmed or rejected by real
looks answered by the oracle, as the plan chose its confirmation (radar/track/tracking.py, sector "confirm_mode"):
  - S2: a pointed S touch (the sector's search waveform at the detection's scan bin, lengthened by the touch margin),
    then per attempt a Ku look on the improved estimate and, when it fails, the 7-beam cluster; KU1+7: the same without
    the touch; KU7: the cluster per attempt. The attempts after the first shift the cluster (tracking.attempt_shift).
  - Time (E7-E11): the manager works by cycles of tool.loop.rm_cycle_s; an S look's detection is decided at the end of
    its listening window (+ the plan's processing time), a confirmation stage at the end of its looks' windows; what
    is decided within a cycle enters the queue at the start of the next one, as a real task of priority P2 (the plan's)
    whose deadline is the volume's required latency after the detection; it competes with the search in the face's
    scheduler (radar/loop/schedule.py inject).
  - Measures (E3, E12): the S detection's direction = the echo's true direction + the S/Ku bias + a Gaussian error of
    sigma K x HPBW_S / sqrt(SNR) per axis (the plan's law); the touch: the S tables' SNR + its margin, the decision of
    the search; Ku: the plan's reference SNR (a look designed for Pd at the detection range, the class RCS) x its margin
    x (R_det / R)^4 x the true RCS / the class's x the beam's gain at the real offset, one sample, exact decision.
  - Gates (E13-E15): echoes within +/- confirm_gate_cells S range cells of the prediction; false alarms Pfa per cell
    over the gate; the detections of one face and cycle closer than merge_range_cells cells and merge_hpbw beamwidths
    merged (the strongest kept); a detection in the gate of a confirmed plot or of a confirmation in progress is not
    confirmed again (until the tracking, gap F).
The manager draws from its own generator (seed, 6406) in the order the engine judges (the decision instants): the two
engines give the same confirmations.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
from numba import njit

from radar.rf import detection
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from radar.plan import scheduler as sch
from radar.track import tracking as trk
from infra.params import P

RANGE_CELL_KM_MHZ = float(P.get("tool.display.range_cell_km_mhz"))   # (audit 2 L4: a rounded c / 2 in km x MHz)

from .interface import C_KMPS, Look
from .outcome import AMB_ON
from .schedule import plan_ref

K_ML_KU = float(rm.angle_k_tx("Ku"))     # (gap F, a: the Ku confirmation's angle measure)
RM_CYCLE_S = float(P.get("tool.loop.rm_cycle_s"))
GATE_CELLS = int(P.get("tool.loop.confirm_gate_cells"))
MERGE_RANGE_CELLS = float(P.get("tool.loop.merge_range_cells"))
MERGE_HPBW = float(P.get("tool.loop.merge_hpbw"))
KNOWN_SIGMA = float(P.get("tool.loop.confirmed_gate_sigma"))
KNOWN_RANGE_CELLS = float(P.get("tool.loop.confirmed_gate_range_cells"))
KNOWN_MEMORY_RR = float(P.get("tool.loop.confirmed_memory_rr"))
PRIO = sch.PRIO_CONFIRM                         # P2 (radar/plan/scheduler.py: confirmation and track initiation)
CONF_LOOK_ID0 = 10 ** 12                         # the confirmation looks' ids (the search looks' count from 0)


def _set_job(det, job: int) -> None:
    """The detection's confirmation (Detection is frozen: its job is set once, here)."""
    object.__setattr__(det, "job", int(job))


def cycle_of(t: float, q: float = RM_CYCLE_S) -> int:
    """The manager cycle at whose start something decided at t enters the queue (t on a boundary: that one)."""
    return int(math.ceil(t / q - 1e-9))


@njit(cache=True)
def _offset_dir_kernel(d, e_u, du_deg, dv_deg):
    """offset_dir in one compiled pass (19 December 2026, performance: a dozen numpy calls on three numbers, 9 % of the
    engine's thread on TEST_MOON_MASS_RAID; the same operations in the same order)."""
    k = e_u[0] * d[0] + e_u[1] * d[1] + e_u[2] * d[2]
    a_h = e_u - k * d
    a_h = a_h / np.sqrt(a_h[0] * a_h[0] + a_h[1] * a_h[1] + a_h[2] * a_h[2])
    a_v = np.array([d[1] * a_h[2] - d[2] * a_h[1], d[2] * a_h[0] - d[0] * a_h[2], d[0] * a_h[1] - d[1] * a_h[0]])
    x = d + math.tan(math.radians(du_deg)) * a_h + math.tan(math.radians(dv_deg)) * a_v
    return x / np.sqrt(x[0] * x[0] + x[1] * x[1] + x[2] * x[2])


def offset_dir(d: np.ndarray, n_face: np.ndarray, e_u: np.ndarray, du_deg: float, dv_deg: float) -> np.ndarray:
    """The direction at (du, dv) degrees from d in the oracle's local axes (radar.loop.outcome.Outcome._local_axes)."""
    return _offset_dir_kernel(np.ascontiguousarray(d, dtype=np.float64), np.ascontiguousarray(e_u, dtype=np.float64),
                              float(du_deg), float(dv_deg))


@dataclass
class SectorConfirm:
    sid: str
    mode: str
    m_touch_db: float
    m_ku_db: float
    attempts: int
    cl: "trk.ClusterTx"
    f_s: float
    f_ku: float
    ku_look_s: float                    # one Ku look at its margin
    snr_ku_ref: float                   # linear, at r_det, class RCS, 0 dB margin
    rcs_cls_ku_db: float
    r_det_km: float
    rr_s: float
    latency_s: float
    stages: Tuple[str, ...]
    ku_train: Tuple[float, float, float] = (0.0, 0.0, 0.0)   # (pulse s, PRI s, train length s) of a Ku look


@dataclass
class Job:
    jid: int
    sid: str
    face: int
    bin: int
    t_det: float                        # decision instant of the S detection
    d_in: np.ndarray                    # estimated direction, inertial
    r_km: float
    vr_mps: float
    t_r: float                          # instant of r_km
    snr_lin: float
    sig_deg: float
    cell_km: float
    hp_s_deg: float
    search_dur_s: float
    det: object
    k: int = 0                          # stage index
    n_cluster: int = 0                  # clusters already sent (the attempt's shift)
    status: str = "pending"
    t_end: float = math.nan
    merged: List[object] = field(default_factory=list)
    rcs_db: float = math.nan            # (G1) the RCS the radar measures from this S detection (dBsm)


class ConfirmManager:
    """The confirmations of one session (both engines). detect() at each S detection, flush(cycle) the tasks to inject
    at a cycle, stage_item() / judge_stage() for the executed confirmation tasks; results: the finished ones."""

    def __init__(self, res: dict, mission: dict, tables, outcome, plans: Dict[str, dict], inputs, seed: int):
        self.tables, self.outcome, self.plans, self.inputs = tables, outcome, plans, inputs
        self.rng = np.random.default_rng([int(seed), 6406])
        self.rng_char = np.random.default_rng([int(seed), 6407])    # (G1) the characterisation's measures
        self.q = RM_CYCLE_S
        self.thr1 = float(detection.threshold(1, rm.DETECT_PFA))
        self.bias_deg = math.degrees(trk.BIAS_MRAD * 1e-3)
        self.n_cells = (2 * GATE_CELLS + 1) ** 2
        self.secs: Dict[str, SectorConfirm] = {}
        self.proc_s: Dict[str, float] = {}
        self._specs(res, mission, plans)
        self.jobs: Dict[int, Job] = {}
        # scheduler job -> (job, stage, duration, range km, range rate, its instant, gate km) as the stage was queued
        # (kept after it ran: the fast engine may see its event again when it comes back to a cycle)
        self.runs: Dict[int, Tuple[int, int, float, float, float, float, float]] = {}
        self.batch: Dict[int, List[Job]] = {}                 # cycle -> new detections to merge and start
        self.next_stage: Dict[int, List[int]] = {}            # cycle -> jobs whose next stage starts
        self.known: List[Tuple[float, np.ndarray, float, float, float, float, float, float]] = []   # confirmed plots
        self.results: List[dict] = []
        # (the engine's eclipse test: band, instant of the echo's return -> the face is deaf, a common slot of the band)
        self.eclipsed: Optional[Callable[[str, float], bool]] = None
        self.n_eclipsed = np.zeros(4, np.int64)               # echoes of confirmation looks lost in a slot, per face
        # (observability, user 13 December 2026) S plots from a direction no face covers (dropped before the tracker),
        # Ku confirmation looks not sent (the direction no face can point at in Ku)
        self.n_s_unobs = self.n_ku_conf_unobs = 0
        self.looks: List[Look] = []                           # the confirmation looks transmitted (drained)
        # per confirmation look id: (range km of the plot it confirms, at the look; its duration s), for the display
        # of its beam up to that plot (user, 11 December 2026); read and dropped by radar/loop/player
        self.look_info: Dict[int, Tuple[float, float]] = {}
        self.echoes: list = []
        self._jid = 0
        self._run = 0
        self._rot_cache: Dict[float, np.ndarray] = {}
        # (performance, 22 December 2026) _rcs_s: the mean of a beam model's drawn losses, by the model object (kept
        # with it: the same model, the same arrays, the same mean to the bit)
        self._mean_loss: Dict[int, tuple] = {}
        from .track import TrackManager                   # (gap F, user 12 December 2026: the tracks of the play)
        self.tm = TrackManager(self, mission)

    def _specs(self, res: dict, mission: dict, plans: Dict[str, dict]) -> None:
        """Per volume with a confirmation in the plan's tracking budget: its confirmation specification (mode, margins,
        attempts, cluster, Ku frequency and look, latency asked) and its processing latency."""
        g = mission.get("global", {})
        secs = {s["id"]: s for s in mission.get("sectors", [])}
        self.secs: Dict[str, SectorConfirm] = {}
        self.proc_s: Dict[str, float] = {}
        from radar.plan import compute
        for t in (res.get("tracking") or {}).get("sectors", []):
            sid = t["id"]
            c = t.get("confirmation") or {}
            mode = t.get("confirm_mode")
            if sid not in secs or sid not in plans or not mode or c.get("margin_db") is None \
                    or not c.get("admissible", True):
                continue
            cl = next((x for x in trk.cluster_variants() if x.name == c.get("cluster_tx")), None)
            if cl is None:
                continue
            s = trk._with_mission_settings(secs[sid], g)
            tgt = mo.sector_target(s)
            f_ku = float(t["ku_freq_ghz"])
            fl_ku = rm.look_fluctuation(tgt, f_ku, tgt.swerling, 1, 0.0)
            m = c["margin_db"]
            mt, mk = (float(m[0]), float(m[1])) if isinstance(m, (list, tuple)) else (0.0, float(m))
            wf = t.get("ku_confirm_wf") or {}
            # its time on air (the scheduler's durations, the plan's Ku TX time): pulses x pulse length x margin
            look_s = float(wf.get("n_pulses", 1)) * float(wf.get("tau_us", 1.0)) * 1e-6 * 10.0 ** (mk / 10.0)
            # a Ku look as a train of its waveform's pulses (user, 12 December 2026: deaf to its own echo only during
            # its pulses, not during its whole time on air)
            k_tau, k_pri = float(wf.get("tau_us", 0.0)) * 1e-6, float(wf.get("pri_ms", 0.0)) * 1e-3
            k_n = max(1, math.ceil(float(wf.get("n_pulses", 1)) * 10.0 ** (mk / 10.0)))
            ku_train = (k_tau, k_pri, k_n * k_pri) if k_pri > k_tau > 0.0 else (0.0, 0.0, 0.0)
            att = max(1, int(c.get("attempts", 1)))
            per = ("ku7",) if mode == "KU7" else ("ku1", "ku7")
            stages = (("touch",) if mode == "S2" else ()) + per * att
            self.secs[sid] = SectorConfirm(sid, mode, mt, mk, att, cl, float(plans[sid]["freq_ghz"]), f_ku, look_s,
                                           float(trk._snr_ref(fl_ku)), 10.0 * math.log10(max(tgt.rcs_at(f_ku), 1e-30)),
                                           float(s["range_km"]), float(s["rr_target_s"]),
                                           float(sch.latency_requirement_s(s)), stages, ku_train)
            self.proc_s[sid] = float(compute.processing_s(res, sid))
        self.res_tracking = res.get("tracking") or {}

    def set_plan(self, res: dict, mission: dict, tables, plans: Dict[str, dict]) -> None:
        """RT-5 (Realtime_pointing_model.md section 11): a hot update of the plan -- the specifications, tables and
        plans of the new plan; the confirmations, tracks and known plots in progress kept (the radar's own)."""
        self.tables, self.plans = tables, plans
        old, old_p = dict(self.secs), dict(self.proc_s)
        self._specs(res, mission, plans)
        for sid, v in old.items():                   # (a volume no longer planned: its confirmations in progress end)
            self.secs.setdefault(sid, v)
            self.proc_s.setdefault(sid, old_p.get(sid, 0.0))
        tm = self.tm
        g = mission.get("global", {}) or {}
        for s_ in mission.get("sectors", []):
            new = trk._with_mission_settings(s_, g)
            if tm.secs.get(s_["id"]) != new:
                tm.secs[s_["id"]] = new
                tm._sec_cache.pop(s_["id"], None)

    @property
    def active(self) -> bool:
        return bool(self.secs)

    # ------------------------------------------------------------------------------------------- frames
    def rot(self, t: float) -> np.ndarray:
        """Ship -> inertial at t, from the radar's navigation (identity without one)."""
        m = self._rot_cache.get(t)
        if m is not None:
            return m
        m = None
        if getattr(self.inputs, "nav_matrix_many", None) is not None:
            got = self.inputs.nav_matrix_many(np.array([float(t)]))
            if got is not None:
                m = np.asarray(got[0], float)
        elif self.inputs.nav_many is not None:
            got = self.inputs.nav_many(np.array([float(t)]))
            if got is not None:
                m = np.asarray(got[0][0], float)
        if m is None:
            from radar.rf import frames
            msg = self.inputs.nav(float(t)) or {}
            m = (frames.parse_nav([msg]).r_si if msg.get("q_ship_to_icrf") is not None else np.eye(3))
        if len(self._rot_cache) > 4096:
            self._rot_cache.clear()
        self._rot_cache[t] = m
        return m

    def _face(self, face: int):
        return self.outcome._faces[int(face)]

    # ------------------------------------------------------------------------------------------- detections
    def decision_s(self, sid: str, t_look: float, r_listen_km: float) -> float:
        return t_look + (2.0 * r_listen_km / C_KMPS + self.proc_s.get(sid, 0.0))     # (the same float in both engines)

    def detect(self, det, look: Look, sid: str, i_bin: int, t_dec: float, search_dur_s: float) -> Optional[int]:
        """An S detection decided at t_dec: its measured direction drawn; None when it needs no confirmation (its volume
        has none, or it falls in the gate of a confirmed plot / a confirmation in progress: _set_job(det, -2)), else the
        cycle at which it enters the queue (det.job = its confirmation)."""
        sc = self.secs.get(sid)
        n_f, e_u, _e_v = self._face(look.face)
        d0 = np.asarray(look.dir_ship, float)
        d_true = offset_dir(d0, n_f, e_u, det.off_u_deg, det.off_v_deg)
        snr = 10.0 ** (det.snr_db / 10.0)
        hp = float(look.hpbw_deg)
        sig = trk.K_ML_S * hp / math.sqrt(max(snr, 1e-12))
        rng = self.rng if sc is not None else self.rng_char       # (no confirmation: its draws left as they were)
        ex = self.bias_deg + sig * float(rng.standard_normal())
        ey = self.bias_deg + sig * float(rng.standard_normal())
        d_meas = offset_dir(d_true, n_f, e_u, ex, ey)
        object.__setattr__(det, "dir_meas", tuple(float(x) for x in d_meas))    # (the plot shows what was measured)
        if sc is None:
            return None
        from .track import observable_face
        if observable_face(d_meas, "S", float(look.freq_ghz), self.tm.eps_win)[0] < 0:
            self.n_s_unobs += 1                            # (no face covers that direction: not a plot of the tracker)
            return None
        d_in = self.rot(look.t_s) @ d_meas
        wf = self.plans[sid]["wf"][i_bin]
        cell = RANGE_CELL_KM_MHZ / max(float(getattr(wf, "sig_bw_mhz", 1.0)), 1e-6)
        job = Job(-1, sid, int(look.face), int(i_bin), float(t_dec), d_in, float(det.range_km),
                  float(det.range_rate_mps), float(look.t_s), snr, sig, cell, hp, float(search_dur_s), det)
        job.rcs_db = self._rcs_s(look, det, i_bin)          # (a false alarm too: the radar cannot tell)
        if self.tm.associate(job):                         # (gap F: a tracked object updates its track)
            _set_job(det, -2)
            object.__setattr__(det, "track", int(self.tm.assoc_tid))   # (its track: the plot in its colour, user
            return None                                                 #  15 December 2026)
        if self._is_known(job):
            _set_job(det, -2)
            return None
        job.jid = self._jid
        self._jid += 1
        _set_job(det, job.jid)
        k = cycle_of(t_dec, self.q)
        self.batch.setdefault(k, []).append(job)
        return k

    def _rcs_s(self, look: Look, det, i_bin: int) -> float:
        """(G1) The RCS the radar measures from an S detection: its SNR less the radar's own constant at that range,
        scan and offset (the SNR of a 0 dBsm echo), the mean of the drawn losses added back, the estimate's noise of
        n samples at that SNR (a separate generator: the confirmations' draws unchanged)."""
        from .outcome import Echo
        e0 = Echo(look_id=look.look_id, range_km=float(det.range_km), range_rate_mps=0.0,
                  off_u_deg=float(det.off_u_deg), off_v_deg=float(det.off_v_deg), rcs_dbsm=0.0)
        k0 = self.outcome.mean_snr_db(look, e0)
        st = self.tables.sectors.get(str(look.waveform).rpartition(":")[0])
        if not math.isfinite(k0) or st is None:
            return math.nan
        bm = st.models[i_bin]
        # (the partition beam's TX loss, drawn per look, is NOT added back: a detection keeps the small draws, its
        # mean would bias the measure up by about 5 dB; without it, a bias of about -2 dB at high SNR, known limit)
        got = self._mean_loss.get(id(bm))
        if got is None or got[0] is not bm:
            if len(self._mean_loss) > 4096:
                self._mean_loss.clear()
            got = self._mean_loss[id(bm)] = (bm, float(np.mean(bm.range_samples) + np.mean(bm.doppler_samples)
                                                       + np.mean(bm.velocity_samples)))
        mean_loss = got[1]
        lam = 10.0 ** (float(det.snr_db) / 10.0)
        n = max(int(st.n_samples[i_bin]), 1)
        sig_db = min(10.0 / math.log(10.0) * math.sqrt((1.0 + 2.0 * lam) / n) / max(lam, 1e-12), 6.0)
        return float(det.snr_db) - k0 + mean_loss + sig_db * float(self.rng_char.standard_normal())

    def _is_known(self, job: Job) -> bool:
        t = job.t_r
        self.known = [x for x in self.known if x[0] >= t]
        for until, d, r, vr, tr, sig, cell, hp in self.known:
            if self._same(job, d, r + vr * (t - tr) * 1e-3, sig, cell, hp):
                return True
        for j in self.jobs.values():
            if j.status == "pending" and self._same(job, j.d_in, j.r_km + j.vr_mps * (t - j.t_r) * 1e-3, j.sig_deg,
                                                    j.cell_km, j.hp_s_deg):
                return True
        return False

    @staticmethod
    def _same(job: Job, d: np.ndarray, r_pred: float, sig: float, cell: float, hp: float) -> bool:
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(job.d_in @ d)))))
        # (user, 12 December 2026) a floor of one S beamwidth, the merge rule E14: a radial 3-sigma gate on two axes
        # leaked about 1 % per comparison, and within a beam the radar cannot tell two objects apart
        return (ang <= max(KNOWN_SIGMA * math.hypot(job.sig_deg, sig), MERGE_HPBW * max(job.hp_s_deg, hp))
                and abs(job.r_km - r_pred) <= KNOWN_RANGE_CELLS * max(job.cell_km, cell))

    # ------------------------------------------------------------------------------------------- the cycle
    def flush(self, k: int) -> List[tuple]:
        """The tasks entering the queue at cycle k: (face, band, release, prio, deadline, duration, label, run)."""
        t0 = k * self.q
        jobs = []
        new = self.batch.pop(k, [])
        by_face: Dict[int, List[Job]] = {}
        for j in new:
            by_face.setdefault(j.face, []).append(j)
        for face in sorted(by_face):
            kept: List[Job] = []
            for j in sorted(by_face[face], key=lambda x: (-x.snr_lin, x.jid)):        # E14
                m = next((x for x in kept if abs(x.r_km - j.r_km) < MERGE_RANGE_CELLS * max(x.cell_km, j.cell_km)
                          and math.degrees(math.acos(max(-1.0, min(1.0, float(x.d_in @ j.d_in)))))
                          < MERGE_HPBW * max(x.hp_s_deg, j.hp_s_deg)), None)
                if m is not None:
                    _set_job(j.det, m.jid)
                    m.merged.append(j.det)
                    continue
                kept.append(j)
                self.jobs[j.jid] = j
            jobs.extend(kept)
        jobs.extend(self.jobs[i] for i in self.next_stage.pop(k, []))
        out = self.tm.flush(k)                           # (gap F: the CMS's levels, the tracks' Ku updates)
        for j in sorted(jobs, key=lambda x: x.jid):
            sc = self.secs[j.sid]
            st = sc.stages[j.k]
            face = j.face
            if st == "touch":
                band, dur = "S", j.search_dur_s * 10.0 ** (sc.m_touch_db / 10.0)
            else:
                band = "Ku"
                dur = sc.ku_look_s * (len(sc.cl.beams) if (st == "ku7" and sc.cl.name == "sequential") else 1)
                from .track import observable_face        # (observability: the face of the planner's rule)
                f_ok = observable_face(self.rot(t0).T @ j.d_in, "Ku", float(sc.f_ku), self.tm.eps_win)[0]
                face = f_ok if f_ok >= 0 else j.face
            run = self._run
            self._run += 1
            self.runs[run] = (j.jid, j.k, dur, j.r_km, j.vr_mps, j.t_r, self._gate_km(j))
            if len(self.runs) > 200000:
                for old in [x for x in self.runs if x < run - 100000]:
                    del self.runs[old]
            out.append((face, band, t0, PRIO, j.t_det + sc.latency_s, dur, f"confirmation {j.sid}", run))
        return out

    def due(self, k: int) -> bool:
        """Something of the tracks is due at cycle k (the engine flushes then even with no new detection)."""
        return self.tm.due(k)

    def next_due(self, k0: int) -> Optional[int]:
        return self.tm.next_due(k0)

    # ------------------------------------------------------------------------------------------- a stage
    def _gate_km(self, j: Job) -> float:
        return GATE_CELLS * j.cell_km

    def stage_decision_s(self, run: int, t_s: float) -> float:
        """The decision instant of a stage executed at t_s (the end of its looks' listening, pure)."""
        if run in self.tm.runs:
            return self.tm.decision_s(run, t_s)
        _jid, _k, dur, r0, vr, tr, gate = self.runs[run]
        return t_s + dur + 2.0 * (r0 + vr * (t_s - tr) * 1e-3 + gate) / C_KMPS

    def judge_stage(self, run: int, t_s: float, look_id: Callable[[], int], oracle) -> Optional[int]:
        """The stage executed at t_s: its looks answered and decided; the cycle at which the next stage enters the
        queue, None when the confirmation ends (results)."""
        if run in self.tm.runs:                          # (gap F) a track's Ku update
            return self.tm.judge(run, t_s, look_id, oracle)
        jid, k = self.runs[run][:2]
        j = self.jobs[jid]
        sc = self.secs[j.sid]
        st = sc.stages[k]
        t_dec = self.stage_decision_s(run, t_s)
        ok = self._touch(j, sc, t_s, look_id, oracle) if st == "touch" else \
            self._ku(j, sc, st, t_s, look_id, oracle)
        if st == "ku7":
            j.n_cluster += 1
        # a Ku look that sees it confirms; a touch that does not, or the last stage failed, rejects; else the next
        # stage (after the touch: the Ku look; after a Ku look: the cluster; after a cluster: the next attempt)
        final = None
        if ok and st != "touch":
            final = "confirmed"
        elif (not ok and st == "touch") or k + 1 >= len(sc.stages):
            final = "rejected"
        if final is not None:
            j.status, j.t_end = final, t_dec
            opened = None
            if final == "confirmed":
                self.known.append((t_dec + KNOWN_MEMORY_RR * sc.rr_s, j.d_in, j.r_km, j.vr_mps, j.t_r, j.sig_deg,
                                   j.cell_km, j.hp_s_deg))
                opened = self.tm.open(j, t_dec)          # (gap F) the confirmed plot opens a track
            self.results.append({"job": jid, "sector": j.sid, "face": j.face, "t_det_s": j.t_det, "t_end_s": t_dec,
                                 "status": final, "latency_s": t_dec - j.t_det, "required_s": sc.latency_s,
                                 "look_id": j.det.look_id, "false_alarm": j.det.echo_index < 0,
                                 "range_km": j.r_km, "stages": k + 1})
            del self.jobs[jid]
            return opened
        j.k = k + 1
        c = cycle_of(t_dec, self.q)
        self.next_stage.setdefault(c, []).append(jid)
        return c

    def _in_gate(self, j: Job, e, t: float) -> bool:
        r = j.r_km + j.vr_mps * (t - j.t_r) * 1e-3
        return abs(float(e.range_km) - r) <= self._gate_km(j)

    def _touch(self, j: Job, sc: SectorConfirm, t_s: float, look_id, oracle) -> bool:
        n_f, e_u, _ = self._face(j.face)
        d = self.rot(t_s).T @ j.d_in
        hp = j.hp_s_deg                                  # (the detection's beam: the same scan to first order)
        lk = Look.trusted(look_id=look_id(), t_s=float(t_s), face=j.face, band="S",
                          dir_ship=tuple(float(x) for x in d), freq_ghz=sc.f_s, pol="V",
                          waveform=plan_ref(j.sid, j.bin), hpbw_deg=hp)
        self.looks.append(lk)
        self._info(lk, j, j.search_dur_s * 10.0 ** (sc.m_touch_db / 10.0))
        st = self.tables.sectors.get(j.sid)
        if st is None or not st.valid[j.bin]:
            return False
        bm = st.models[j.bin]
        n, thr = int(st.n_samples[j.bin]), float(st.threshold[j.bin])
        best = None
        for e in oracle(lk):
            if not self._in_gate(j, e, t_s):
                continue
            self.echoes.append(e)
            if self._lost(lk, e, self._train(j, sc)):
                continue
            snr = self.outcome.mean_snr_db(lk, e) + sc.m_touch_db - self._losses_db(bm)
            if not math.isfinite(snr):
                continue
            lam = 10.0 ** (snr / 10.0)
            z = 0.5 * float(self.rng.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
            if z > thr and (best is None or lam > best[0]):
                best = (lam, offset_dir(d, n_f, e_u, e.off_u_deg, e.off_v_deg), e)
        n_fa = int(self.rng.poisson(float(st.pfa[j.bin]) * self.n_cells))
        if best is None and n_fa > 0:
            best = (1.0, d, None)                        # a false alarm in the gate: the estimate stays
        if best is None:
            return False
        lam, d_true, e = best
        sig = trk.K_ML_S * hp / math.sqrt(max(j.snr_lin + lam, 1e-12))
        ex = self.bias_deg + sig * float(self.rng.standard_normal())
        ey = self.bias_deg + sig * float(self.rng.standard_normal())
        j.d_in = self.rot(t_s) @ offset_dir(d_true, n_f, e_u, ex, ey)
        j.sig_deg = sig
        if e is not None:
            j.r_km, j.vr_mps, j.t_r = float(e.range_km), float(e.range_rate_mps), float(t_s)
        return True

    def _train(self, j: "Job", sc) -> Tuple[float, float, float]:
        """The S touch as a train of the search's pulses (user, 12 December 2026: its margin was one continuous
        transmission of 0.3 ms on TEST_MOON_RV_ATTACK, deaf to its own echoes out to about 45 km, the close objects never
        confirmed): (pulse s, PRI s, train length s) of the detection's search waveform, as many pulses as the margin
        asks (the face's occupation unchanged: the slot of the task)."""
        wf = self.plans[j.sid]["wf"][j.bin]
        tau = float(getattr(wf, "tau_s", 0.0) or 0.0)
        pri = float(getattr(wf, "pri_s", 0.0) or 0.0)
        if tau <= 0.0 or pri <= tau:
            return 0.0, 0.0, 0.0
        n = max(1, math.ceil(10.0 ** (sc.m_touch_db / 10.0) * max(1, int(getattr(wf, "n", 1)))))
        return tau, pri, n * pri

    def _lost(self, lk: Look, e, train: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> bool:
        """The echo returns while the face is deaf (a common slot of its band, the search's rule B3): lost, counted.
        train (pulse, PRI, length), a look made of a pulse train: deaf to its own echo only during its pulses (the
        echo's delay modulo the PRI shorter than a pulse), the slots of the other tasks as before (after the train)."""
        delay = 2.0 * float(e.range_km) / C_KMPS
        tau, pri, length = train
        if pri > 0.0:
            if delay < length:
                lost = (delay % pri) < tau
            elif AMB_ON:
                # (range ambiguity, user 13 December 2026: Documentation/radar/Range_ambiguity_model.md section 4) a look
                # placed on a predicted range listens for its echo where it returns, at t + 2R / c for its first pulse
                # (the radar unfolds the range with the prediction): eclipsed if the band transmits then (the rule
                # before tested t + train + delay mod PRI, not an instant the echo returns at beyond the train)
                lost = self.eclipsed is not None and bool(self.eclipsed(lk.band, lk.t_s + delay))
            else:
                lost = self.eclipsed is not None and bool(self.eclipsed(lk.band, lk.t_s + length + delay % pri))
        else:
            lost = self.eclipsed is not None and bool(self.eclipsed(lk.band, lk.t_s + delay))
        if lost:
            self.n_eclipsed[int(lk.face)] += 1
        return lost

    def _losses_db(self, bm) -> float:
        r = self.rng
        loss = float(bm.range_samples[r.integers(0, len(bm.range_samples))])
        loss += float(bm.doppler_samples[r.integers(0, len(bm.doppler_samples))])
        loss += float(bm.velocity_samples[r.integers(0, len(bm.velocity_samples))])
        if bm.tx_samples is not None:
            loss += float(bm.tx_samples[r.integers(0, len(bm.tx_samples))])
        return loss

    def _ku(self, j: Job, sc: SectorConfirm, st: str, t_s: float, look_id, oracle) -> bool:
        from .track import observable_face
        face, _w = observable_face(self.rot(t_s).T @ j.d_in, "Ku", float(sc.f_ku), self.tm.eps_win)
        if face < 0:                                     # (observability: no face can point there in Ku, no look)
            self.n_ku_conf_unobs += 1
            return False
        n_f, e_u, _ = self._face(face)
        cl = sc.cl
        if st == "ku1":
            beams = ((0.0, 0.0, 1.0, 1.0),)
            sx = sy = 0.0
            eirp, seq = 1.0, True
        else:
            beams = cl.beams
            sx, sy = (float(x) for x in trk.attempt_shift(j.n_cluster, rm.BEAM_SPACING_HPBW))
            eirp, seq = float(cl.eirp), cl.name == "sequential"
        gain0 = sc.snr_ku_ref * 10.0 ** (sc.m_ku_db / 10.0)
        hit = False
        best = None
        for q, (cx, cy, ku, kv) in enumerate(beams):
            t = t_s + (q * sc.ku_look_s if seq else 0.0)
            d = self.rot(t).T @ j.d_in
            hp = rm.hpbw_deg(sc.f_ku) / max(float(d @ n_f), 1e-3)
            db = offset_dir(d, n_f, e_u, (sx + cx) * hp, (sy + cy) * hp) if (cx or cy or sx or sy) else d
            lk = Look.trusted(look_id=look_id(), t_s=float(t), face=face, band="Ku",
                              dir_ship=tuple(float(x) for x in db), freq_ghz=sc.f_ku, pol="V",
                              waveform=f"{j.sid}:ku", hpbw_deg=float(hp))
            self.looks.append(lk)
            self._info(lk, j, sc.ku_look_s)
            for e in oracle(lk):
                if not self._in_gate(j, e, t) or not e.range_km > 0.0:
                    continue
                self.echoes.append(e)
                if self._lost(lk, e, sc.ku_train):
                    continue
                snr = (gain0 * (sc.r_det_km / float(e.range_km)) ** 4
                       * 10.0 ** ((float(e.rcs_dbsm) - sc.rcs_cls_ku_db - float(e.path_loss_db)) / 10.0)
                       * eirp * float(trk._tx_gain(e.off_u_deg / hp, e.off_v_deg / hp, ku, kv)))
                if 0.5 * float(self.rng.noncentral_chisquare(2, max(2.0 * snr, 1e-300))) > self.thr1:
                    hit = True
                    if best is None or snr > best[0]:
                        best = (snr, t, db, hp, e)
            if int(self.rng.poisson(rm.DETECT_PFA * self.n_cells)) > 0:
                hit = True
        if best is not None:                             # (gap F, a) the Ku measure: the track opens at Ku accuracy
            snr, t, db, hp, e = best
            sig = K_ML_KU * hp / math.sqrt(max(snr, 1e-12))
            ex = self.bias_deg + sig * float(self.rng.standard_normal())
            ey = self.bias_deg + sig * float(self.rng.standard_normal())
            d_true = offset_dir(db, n_f, e_u, e.off_u_deg, e.off_v_deg)
            j.d_in = self.rot(t) @ offset_dir(d_true, n_f, e_u, ex, ey)
            j.sig_deg = sig
            j.r_km, j.vr_mps, j.t_r = float(e.range_km), float(e.range_rate_mps), float(t)
        return hit

    # ------------------------------------------------------------------------------------------- output
    INFO_MAX = 200000                   # (look_info entries kept: a headless run never pops them)

    def info_room(self) -> None:
        """(M5, 17 December 2026) Room in look_info: beyond INFO_MAX entries the oldest half (insertion order: the
        judging order) dropped, never the looks just judged whose beams the Player has not drawn yet (before: all
        cleared at once, their beams then drawn to their volume's range). Display only."""
        n = len(self.look_info)
        if n > self.INFO_MAX:
            for k in list(itertools.islice(self.look_info, n - self.INFO_MAX // 2)):
                del self.look_info[k]

    def _info(self, lk: Look, j: "Job", dur_s: float) -> None:
        self.info_room()
        r = float(j.r_km) + 1e-3 * float(j.vr_mps) * (float(lk.t_s) - float(j.t_r))   # (the plot's range at the look)
        self.look_info[int(lk.look_id)] = (max(r, 0.0), float(dur_s))

    def drain(self) -> Tuple[List[Look], list, List[dict], np.ndarray]:
        out = (self.looks, self.echoes, self.results, self.n_eclipsed)
        self.looks, self.echoes, self.results, self.n_eclipsed = [], [], [], np.zeros(4, np.int64)
        return out
