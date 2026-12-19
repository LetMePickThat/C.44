#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OUTCOME OF A LOOK -- what the radar gets from a look: the SNR of each echo, the detection draws and the false
alarms (RMPv2 step R1 e, Documentation/radar/RMPv2_specification.md, decisions C1-C7, E5 of the user, 7 December 2026).
Radar side: it reads the look tables (radar/loop/tables.py), the echoes the oracle gave (measurable quantities only) and the
common slots of the scheduler; never the world.

  SNR of an echo (C1, E5), the look's scan bin i (Look.waveform = "<sector>:<bin>"):
      x_avail_db[i] + 40 log10(r_bin_km[i] / R) + 40 log10(h(theta) / h(theta_i)) + (rcs_dbsm - rcs_ref_dbsm)
      - path_loss_db (the ship's structure, two passes, O3)
      - TX gain loss at the echo's real offset from the beam axis, in (u, v) of the face, / (lambda / D_env)
        (radar_model._beam_loss_db of the plan's TX beam; a partition beam: its TX lattice loss drawn per look)
      - RX gain loss at that offset reduced to the nearest RX beam of the cluster (lattice rx_cell)
      - range, Doppler and velocity-filter straddles drawn per look (the samples of step 2.3, as the Monte-Carlo 5.4)
    The Truth RCS is already drawn per look by the world (R1 d): the target is steady within the look (C3).
  Decision (C4): Z = sum of the n noncoherent samples (noncentral chi-square, 2n degrees of freedom, noncentrality
    2 x SNR) against the threshold of the bin's Pfa (radar.plan.montecarlo); the CFAR loss stays in the plan.
  Eclipse (B3): an echo whose return t + 2R / c falls in a common slot of its band is lost (the face is deaf).
  False alarms (C5): a Poisson count per look of the plan's mean per pointing (the tracking budget's false alarms per
    revisit of the face / the face's pointings of the volume), each with a range drawn uniform up to the volume's range,
    a range rate uniform over +/- its closing speed, an offset uniform in a disc of half the TX lattice step, a
    statistic drawn above
    the threshold.
  The measured values of a detection are the echo's (measurement errors: R3).
  Range ambiguity (user, 13 December 2026, Documentation/radar/Range_ambiguity_model.md; tool.loop.range_ambiguity): an echo
    within the range the look processes (its volume's, or the farthest its relief listens to) is judged as above, bit
    for bit; beyond it,
      - a train of n pulses at PRI: the echo of pulse k returns in the receive window of pulse k + m, m = floor(2R / (c
        PRI)); when n - m >= tool.loop.ambiguity_min_pulses it gives a plot at the folded range R - m c PRI / 2 in the
        same beam, the train's integration law over the n - m pulses that return (coherent blocks: (c_b / ppb)^2 per
        block), lost if the folded delay falls in a pulse (the per-pulse eclipse of radar/loop/confirm.py) or beyond the
        processed range; a staggered train rejects it (the stagger resolves the range, beyond the processed cells);
      - an echo returning after its train (a single pulse beyond its listening range) is a stray echo: offered to the
        looks of the same face and band listening when it returns (Outcome.offer: their RX beam toward it, their waveform
        and threshold, apparent range c (t_rx - t_look) / 2), eclipsed when the band transmits then, lost when nothing
        listens. Its draws come from a generator of their own (seed, 6408): the draws of the echoes inside the window
        are unchanged.
    The plots carry the folded or apparent range; the radar does not know it (Detection.amb and .src: the truth
    side's diagnostics, never read by the radar).
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from numba import njit

from radar.plan import montecarlo as mc
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from infra.params import P

from .interface import C_KMPS, Echo, Look
from .schedule import parse_plan_ref
from .tables import LookTables

AMB_ON = bool(P.get("tool.loop.range_ambiguity"))              # (user, 13 December 2026) the range ambiguity model
AMB_MIN_PULSES = int(P.get("tool.loop.ambiguity_min_pulses"))
STRAY_MAX_LOOKS = int(P.get("tool.loop.stray_max_looks"))
STRAY_RX_CLUSTER = float(P.get("tool.loop.stray_rx_cluster"))
AMB_CLEAN, AMB_FOLDED, AMB_STRAY = 0, 1, 2                      # Detection.amb


@njit(cache=True)
def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


@njit(cache=True)
def _off_kernel(d_c, e_u, e_v, off_u_deg, off_v_deg, scale):
    """Offset of an echo from the beam axis in (u, v) of the face, in lambda / D_env: OutcomeEngine._local_axes and
    offset_lam_d in one compiled pass (19 December 2026, performance: a dozen numpy calls on three numbers per echo)."""
    a_h = e_u - _dot3(e_u, d_c) * d_c
    a_h = a_h / np.sqrt(_dot3(a_h, a_h))
    a_v = np.array([d_c[1] * a_h[2] - d_c[2] * a_h[1], d_c[2] * a_h[0] - d_c[0] * a_h[2], d_c[0] * a_h[1] - d_c[1] * a_h[0]])
    dt = d_c + math.tan(math.radians(off_u_deg)) * a_h + math.tan(math.radians(off_v_deg)) * a_v
    dt = dt / np.sqrt(_dot3(dt, dt))
    df = dt - d_c
    return _dot3(df, e_u) / scale, _dot3(df, e_v) / scale


@njit(cache=True)
def _loss_scalar(r, x, near):
    """rm._beam_loss_db at one distance: the azimuthal mean of the pattern read at r, as a loss (dB)."""
    g = np.interp(r, x, near)
    return -10.0 * math.log10(max(g, 1e-12))


@dataclass(frozen=True)
class Wave:
    """What the range ambiguity model needs of a look's waveform: pulses, PRI (s), TX pulse (s), staggered, the
    coherent blocks (noncoherent samples) and the range the look processes (km; its window 2 r / c)."""
    n: int
    pri_s: float
    tau_s: float
    staggered: bool
    n_blocks: int
    r_listen_km: float

    @property
    def w_s(self) -> float:
        return 2.0 * self.r_listen_km / C_KMPS

    @property
    def ppb(self) -> int:
        return max(1, self.n // max(1, self.n_blocks))


@dataclass(frozen=True)
class Detection:
    """A detection of a look: an echo above the threshold (echo_index >= 0) or a false alarm (echo_index -1)."""
    look_id: int
    t_s: float
    face: int
    band: str
    range_km: float
    range_rate_mps: float
    off_u_deg: float
    off_v_deg: float
    snr_db: float                     # the signal SNR (true echo) or the statistic's excess (false alarm)
    echo_index: int
    job: int = -1                     # gap E: its confirmation (radar/loop/confirm.py; -2: a known plot, not confirmed again)
    dir_meas: Optional[Tuple[float, float, float]] = None   # the direction the radar measured (ship frame, unit;
                                      # radar/loop/confirm.py, with its noise and bias): what the plot shows (user 13 Dec)
    amb: int = AMB_CLEAN              # (range ambiguity, truth side) 1: folded in its own train, 2: a stray echo of another
    src: Optional[Tuple[int, int]] = None   # look (src: its look id and echo index; echo_index -1); never read by the radar
    track: int = -1                   # the radar track an S detection updated (radar/loop/confirm.py, tracker's
                                      # association; -1: none): the display colours the plot as its track (user 15 Dec)


class Outcome:
    """The outcome of the looks of one session: look(lk, echoes, slots) -> (echoes with their SNR, detections)."""

    def __init__(self, tables: LookTables, seed: int, fa_per_pointing: Optional[Dict[Tuple[str, int], float]] = None,
                 volume: Optional[Dict[str, Tuple[float, float]]] = None):
        """fa_per_pointing[(sector, face)]: mean false alarms per pointing; volume[sector] = (range_km,
        v_close_max_mps) for the false alarms' draws."""
        self.tables = tables
        self.rng = np.random.default_rng([int(seed), 6403])
        self.fa = fa_per_pointing or {}
        self.volume = volume or {}
        # (the relief, user 10 December 2026) direction -> (weight of its false alarms, range it listens to), set by
        # the engine when the plan has a relief (listen_weights); None: every pointing alike, out to its volume's range
        self.listen: Optional[Dict[tuple, Tuple[float, float]]] = None
        # (user, 12 December 2026) (t, beam axis, sector id) -> the range the look processes, stopped at a body's
        # surface (radar/loop/ground.py; inf: none); None: nothing stopped
        self.gate: Optional[Callable[[float, tuple, str], float]] = None
        self._faces = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]
        # (range ambiguity, user 13 December 2026) the plans' waveforms (set by the engine: sector -> plan with "wf"),
        # the stray echoes per (face, band) sorted by return instant, their generator, the counts per kind
        self.plans: Optional[Dict[str, dict]] = None
        self.rng_amb = np.random.default_rng([int(seed), 6408])
        self.strays: Dict[Tuple[int, str], list] = {}
        self.new_strays: List[Tuple[float, int, str]] = []    # (t_rx, face, band) created since the engine last read
        self.collect_new = False                              # (the fast engine reads them: it visits those looks)
        self.stray_keep_s = 0.25                              # kept this long before the earliest look still to judge
        self._stray_seq = 0
        self._waves: Dict[tuple, Optional[Wave]] = {}
        self.amb_counts: Dict[str, int] = {}

    # -------------------------------------------------------------------------------------------- geometry
    def _local_axes(self, lk: Look):
        n_f, e_u, e_v = self._faces[int(lk.face)]
        d_c = np.asarray(lk.dir_ship, float)
        a_h = e_u - (e_u @ d_c) * d_c                       # the oracle's axes at the beam axis
        a_h /= np.linalg.norm(a_h)
        a_v = np.cross(d_c, a_h)
        return n_f, e_u, e_v, d_c, a_h, a_v

    def offset_lam_d(self, lk: Look, e: Echo) -> np.ndarray:
        """The echo's offset from the beam axis in (u, v) of the face, in lambda / D_env."""
        n_f, e_u, e_v = self._faces[int(lk.face)]
        du, dv = _off_kernel(np.asarray(lk.dir_ship, float), e_u, e_v, float(e.off_u_deg), float(e.off_v_deg),
                             rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M)
        return np.array([du, dv])

    # -------------------------------------------------------------------------------------------- SNR
    def mean_snr_db(self, lk: Look, e: Echo) -> float:
        """The echo's SNR before the drawn losses (straddles, partition beam): table, range, scan, RCS, path, the
        TX and RX gain at its real offset (NaN when the look has no planned waveform)."""
        sid, i = parse_plan_ref(lk.waveform)
        st = self.tables.sectors.get(sid)
        if st is None or not st.valid[i] or not e.range_km > 0.0:
            return math.nan
        n_f = self._faces[int(lk.face)][0]
        theta = math.degrees(math.acos(max(-1.0, min(1.0, float(np.asarray(lk.dir_ship) @ n_f)))))
        h_t = float(np.interp(theta, st.theta_deg, st.h))
        snr = (float(st.x_avail_db[i]) + 40.0 * math.log10(float(st.r_bin_km[i]) / e.range_km)
               + 40.0 * math.log10(h_t / float(st.h[i])) + (e.rcs_dbsm - st.rcs_ref_dbsm) - e.path_loss_db)
        bm = st.models[i]
        off = self.offset_lam_d(lk, e)
        if bm.tx_beam is not None:
            snr -= _loss_scalar(math.hypot(*off), *rm._beam_near(bm.tx_beam))
        if bm.rx_beam is not None and bm.rx_cell > 0.0:
            snr -= self._rx_loss_db(bm, off)
        return snr

    @staticmethod
    def _rx_loss_db(bm: "mc.BinModel", off: np.ndarray) -> float:
        """RX gain loss at the offset off (lambda / D) reduced to the nearest RX beam of the cluster."""
        d_rx = mc.reduce_hex(off[None, :], bm.rx_cell)[0]
        return _loss_scalar(math.hypot(*d_rx), *rm._beam_near(bm.rx_beam))

    def _drawn_losses_db(self, bm: "mc.BinModel", rng: Optional[np.random.Generator] = None) -> float:
        r = self.rng if rng is None else rng
        loss = float(bm.range_samples[r.integers(0, len(bm.range_samples))])
        loss += float(bm.doppler_samples[r.integers(0, len(bm.doppler_samples))])
        loss += float(bm.velocity_samples[r.integers(0, len(bm.velocity_samples))])
        if bm.tx_samples is not None:
            loss += float(bm.tx_samples[r.integers(0, len(bm.tx_samples))])
        return loss

    # -------------------------------------------------------------------------------------------- one look
    @staticmethod
    def eclipsed(t_rx: float, slots: Sequence[Tuple[float, float]]) -> bool:
        k = bisect.bisect_right(slots, (t_rx, math.inf)) - 1
        return k >= 0 and slots[k][0] <= t_rx < slots[k][1]

    def look(self, lk: Look, echoes: Sequence[Echo], slots: Sequence[Tuple[float, float]] = (),
             plan_dir: Optional[Sequence[float]] = None, r_listen_km: Optional[float] = None) -> Tuple[List[Echo], List[Detection]]:
        """plan_dir: the look's planned direction when the play turned it (gap A, radar/loop/pointing.py): the key of its
        false-alarm weight (the relief); None: its own direction. r_listen_km: the range the look processes (the range
        ambiguity model; None: off, every echo at its true range)."""
        sid, i = parse_plan_ref(lk.waveform)
        st = self.tables.sectors.get(sid)
        if st is None or not st.valid[i]:
            return list(echoes), []
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        wave = self.wave(sid, i, r_listen_km)
        ecl = (lambda t: self.eclipsed(t, slots))
        out, det = self.judge(lk, echoes, bm, n, thr, ecl, wave)
        mean_fa = self.fa.get((sid, int(lk.face)), 0.0)
        lw = self.listen.get(dir_key(lk.dir_ship if plan_dir is None else plan_dir)) if self.listen else None
        if lw is not None:
            mean_fa *= lw[0]
        if mean_fa > 0.0:
            r_max, v_max = self.volume.get(sid, (float(st.r_bin_km[i]), 0.0))
            if lw is not None and math.isfinite(lw[1]):
                r_max = max(r_max, lw[1])
            if self.gate is not None:                   # (no range cell beyond a body's surface)
                from .ground import gated_fa
                mean_fa, r_max = gated_fa(mean_fa, r_max, self.gate(lk.t_s, lk.dir_ship, sid))
        if mean_fa > 0.0 and r_max > 0.0:
            cell = bm.tx_cell * rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M if bm.tx_cell > 0.0 else 0.0
            for _ in range(int(self.rng.poisson(mean_fa))):
                rho = 0.5 * math.degrees(cell) * math.sqrt(float(self.rng.random()))
                ang = 2.0 * math.pi * float(self.rng.random())
                z = thr + float(self.rng.exponential(1.0))   # the tail of the noise statistic above the threshold
                det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, float(self.rng.uniform(0.0, r_max)),
                                     float(self.rng.uniform(-v_max, v_max)), rho * math.cos(ang), rho * math.sin(ang),
                                     10.0 * math.log10(max(z - n, 1e-3) / n), -1))
        if wave is not None:
            det.extend(self.offer(lk, wave, bm, n, thr, ecl))
        return out, det

    # -------------------------------------------------------------------------------------------- range ambiguity
    def _count(self, k: str, v: int = 1) -> None:
        self.amb_counts[k] = self.amb_counts.get(k, 0) + v

    def wave(self, sid: str, i: int, r_listen_km: Optional[float]) -> Optional[Wave]:
        """The look's Wave (None: the model is off, no plan known, or no listening range given)."""
        if (not AMB_ON or self.plans is None or r_listen_km is None or not math.isfinite(float(r_listen_km))
                or not float(r_listen_km) > 0.0):
            return None
        key = (sid, int(i), float(r_listen_km))
        w = self._waves.get(key, False)
        if w is False:
            w = None
            pl = self.plans.get(sid)
            wf = pl["wf"][int(i)] if pl is not None and int(i) < len(pl["wf"]) else None
            st = self.tables.sectors.get(sid)
            if wf is not None and st is not None:
                w = Wave(int(wf.n), float(wf.pri_s), float(wf.tx_block_s), bool(wf.staggered) and int(wf.n) > 1,
                         max(1, int(st.n_samples[int(i)])), float(r_listen_km))
            self._waves[key] = w
        return w

    def judge(self, lk: Look, echoes: Sequence[Echo], bm: "mc.BinModel", n: int, thr: float,
              eclipsed_at: Callable[[float], bool], wave: Optional[Wave] = None) -> Tuple[List[Echo], List[Detection]]:
        """The echoes of a look (both engines): their SNR and detections. Inside the range the look processes (or with
        no wave): the rule of R1 e, unchanged; beyond it: folded in the train or a stray echo (_beyond), the draws of
        the generator of the outcome kept in the same order."""
        out, det = [], []
        for idx, e in enumerate(echoes):
            snr = self.mean_snr_db(lk, e) - self._drawn_losses_db(bm)
            out.append(replace(e, snr_db=snr))
            lam = 10.0 ** (snr / 10.0)
            z = 0.5 * float(self.rng.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
            if wave is None or not e.range_km > wave.r_listen_km:
                if z > thr and not eclipsed_at(lk.t_s + 2.0 * e.range_km / C_KMPS):
                    det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, e.range_km, e.range_rate_mps,
                                         e.off_u_deg, e.off_v_deg, snr, idx))
                    if wave is not None:
                        self._count("plots_clean")
                continue
            self._beyond(lk, e, idx, snr, bm, n, thr, wave, det)
        return out, det

    def _beyond(self, lk: Look, e: Echo, idx: int, snr: float, bm: "mc.BinModel", n: int, thr: float, wave: Wave,
                det: List[Detection]) -> None:
        """An echo beyond the range the look processes (its SNR with the look's drawn losses: snr)."""
        self._count("echoes_beyond")
        delay = 2.0 * float(e.range_km) / C_KMPS
        if wave.n >= 2:
            if wave.staggered:                          # (the stagger resolves its range: beyond the processed cells)
                self._count("lost_stagger")
                return
            m = int(delay // wave.pri_s)
            d_f = delay - m * wave.pri_s
            n_c = wave.n - m
            if n_c >= AMB_MIN_PULSES:
                if d_f > wave.w_s:                      # (in the train's windows, beyond the processed cells)
                    self._count("lost_unprocessed")
                    return
                if d_f < wave.tau_s:                    # (it returns while a pulse of the train is transmitted)
                    self._count("eclipsed_in_train")
                    return
                ppb = wave.ppb
                c_b = np.zeros(max(1, wave.n_blocks))
                for j in range(m, wave.n):              # (the windows the echoes return in: pulses m .. n - 1)
                    c_b[min(j // ppb, len(c_b) - 1)] += 1.0
                fac = float(np.sum((c_b / ppb) ** 2)) / len(c_b)
                snr_f = snr + 10.0 * math.log10(max(fac, 1e-30))
                lam = 10.0 ** (snr_f / 10.0)
                z = 0.5 * float(self.rng_amb.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
                if z > thr:
                    det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, 0.5 * C_KMPS * d_f, e.range_rate_mps,
                                         e.off_u_deg, e.off_v_deg, snr_f, idx, amb=AMB_FOLDED))
                    self._count("plots_folded")
                else:
                    self._count("missed_folded")
                return
        # returns after the train: a stray echo per pulse, offered to the looks listening then (offer)
        n_f, e_u, e_v, d_c, a_h, a_v = self._local_axes(lk)
        d_t = d_c + math.tan(math.radians(e.off_u_deg)) * a_h + math.tan(math.radians(e.off_v_deg)) * a_v
        d_t = d_t / np.linalg.norm(d_t)
        mean = self.mean_snr_db(lk, e)
        if bm.rx_beam is not None and bm.rx_cell > 0.0:     # (the look's own RX gain taken back: another look receives)
            mean += self._rx_loss_db(bm, self.offset_lam_d(lk, e))
        base = mean - 10.0 * math.log10(max(wave.n, 1))     # (one pulse of the train)
        end = (wave.n - 1) * wave.pri_s + wave.w_s
        key = (int(lk.face), lk.band)
        lst = self.strays.setdefault(key, [])
        for j in range(wave.n):
            dt = j * wave.pri_s + delay
            if dt <= end:
                continue
            t_rx = lk.t_s + dt
            self._stray_seq += 1
            item = [t_rx, d_t, base, float(e.range_rate_mps), (int(lk.look_id), int(idx)), 0, 0]   # state, offers
            bisect.insort(lst, (t_rx, self._stray_seq, item))
            if self.collect_new:
                self.new_strays.append((t_rx, int(lk.face), lk.band))
            self._count("strays")

    def _rx_far_loss_db(self, bm: "mc.BinModel", off: np.ndarray, f_ghz: float) -> Tuple[float, np.ndarray]:
        """(RX gain loss, offset of the RX beam that receives, lambda / D) of an echo at off (lambda / D) from a look's
        axis: inside the cluster's disc (tool.loop.stray_rx_cluster TX lattice steps) as mean_snr_db; outside, the
        nearest RX beam of its edge, the pattern's near lobes then its far sidelobe annulus means."""
        if bm.rx_beam is None:
            return 0.0, off
        band = rm.band_for_frequency(f_ghz).name
        step = bm.tx_cell if bm.tx_cell > 0.0 else rm.BEAM_SPACING_HPBW * rm.PATTERNS[band].tx.hpbw
        r_cl = STRAY_RX_CLUSTER * step
        r = math.hypot(float(off[0]), float(off[1]))
        if r <= r_cl:
            return (self._rx_loss_db(bm, off) if bm.rx_cell > 0.0 else 0.0), off
        d = r - r_cl
        beam = bm.rx_beam
        from radar.rf import antenna
        if d <= antenna.R_MAX or not beam.mean_far:
            g = float(np.interp(d, np.arange(len(beam.mean_near)) * antenna.R_STEP, np.array(beam.mean_near)))
        else:
            far = beam.mean_far
            g = float(far[min(int(d / antenna.FAR_PROFILE_STEP), len(far) - 1)])
        return -10.0 * math.log10(max(g, 1e-12)), off * (r_cl / r)

    def offer(self, lk: Look, wave: Wave, bm: "mc.BinModel", n: int, thr: float,
              eclipsed_at: Callable[[float], bool]) -> List[Detection]:
        """The stray echoes returning while the look listens (its window [t, t + 2 r_listen / c]; the engines' timeline
        of a look), offered to it: its RX beam toward the echo's direction (_rx_far_loss_db), its waveform's drawn
        losses, one pulse in one coherent block (1 / ppb), its threshold; apparent range c (t_rx - t) / 2. A stray
        returning while the band transmits is eclipsed (counted once). The strays too old for any look still to judge
        are dropped (counted: eclipsed, or lost when nothing listened)."""
        key = (int(lk.face), lk.band)
        lst = self.strays.get(key)
        if not lst:
            return []
        t0 = float(lk.t_s)
        k_old = bisect.bisect_left(lst, (t0 - self.stray_keep_s,))
        for _t, _s, it in lst[:k_old]:
            if it[5] == 0:
                self._count("strays_eclipsed" if eclipsed_at(it[0]) else "strays_lost")
        if k_old:
            del lst[:k_old]
        lo = bisect.bisect_left(lst, (t0 + wave.tau_s,))
        hi = bisect.bisect_right(lst, (t0 + wave.w_s, math.inf))
        if lo >= hi:
            return []
        out = []
        n_f, e_u, e_v, d_c, a_h, a_v = self._local_axes(lk)
        lam_d = rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M
        for t_rx, _s, it in lst[lo:hi]:
            if it[4][0] == int(lk.look_id) or it[6] >= STRAY_MAX_LOOKS or it[5] == 2:
                continue
            if eclipsed_at(t_rx):
                if it[5] == 0:
                    self._count("strays_eclipsed")
                it[5] = 2
                continue
            d_t = it[1]
            off = np.array([(d_t - d_c) @ e_u, (d_t - d_c) @ e_v]) / lam_d
            loss, off_rx = self._rx_far_loss_db(bm, off, lk.freq_ghz)
            snr = it[2] - loss - self._drawn_losses_db(bm, self.rng_amb) - 10.0 * math.log10(wave.ppb)
            lam = 10.0 ** (snr / 10.0)
            z = 0.5 * float(self.rng_amb.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
            if it[5] == 0:
                self._count("strays_offered")
            it[5] = 1
            it[6] += 1
            self._count("offers")
            if z > thr:
                d = d_c + off_rx[0] * lam_d * e_u + off_rx[1] * lam_d * e_v     # (the RX beam it came out of)
                d = d / np.linalg.norm(d)
                c = float(d @ d_c)
                out.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, 0.5 * C_KMPS * (t_rx - t0), it[3],
                                     math.degrees(math.atan2(float(d @ a_h), c)),
                                     math.degrees(math.atan2(float(d @ a_v), c)), snr, -1, amb=AMB_STRAY, src=it[4]))
                self._count("plots_stray")
        return out

    def has_strays_in(self, face: np.ndarray, band: np.ndarray, t: np.ndarray, w: np.ndarray, bands=("S", "Ku")) -> np.ndarray:
        """Per look (arrays: face, band index, instant, window s), whether a stray echo returns in its window (the fast
        engine visits it then)."""
        out = np.zeros(len(t), bool)
        for (f, b), lst in self.strays.items():
            if not lst:
                continue
            ts = np.array([x[0] for x in lst])
            sel = np.flatnonzero((face == f) & (band == bands.index(b)))
            if not len(sel):
                continue
            k = np.searchsorted(ts, t[sel] + w[sel], side="right") - np.searchsorted(ts, t[sel], side="left")
            out[sel[k > 0]] = True
        return out


def false_alarms_per_pointing(res: dict, scans: dict) -> Dict[Tuple[str, int], float]:
    """(sector, face) -> the plan's mean false alarms per pointing: the tracking budget's false alarms per revisit of
    the face / the face's pointings of the volume (one frame, step 4.3 bis). A live plan (RT-5, [D] #44,
    Realtime_pointing_model.md section 11) carries its own per (volume, face), computed from its waveforms
    (radar/rt/play.fa_per_pointing): taken for its volumes, the tracking budget's for the others."""
    out = {}
    live = {(sid, int(k)): float(v) for sid, k, v in res.get("_fa_per_pointing") or ()}
    own = {sid for sid, _k in live}
    for t in (res.get("tracking") or {}).get("sectors", []):
        if t["id"] in own:
            continue
        sc = scans.get(t["id"])
        if not sc:
            continue
        first = sc[0] if isinstance(sc, list) else sc
        for k, v in first.items():
            n_p = int(v.get("pointings", 0))
            fa = float(t.get("false_alarms_per_rr_face", [0.0] * 4)[int(k)])
            if n_p > 0 and fa > 0.0:
                out[(t["id"], int(k))] = fa / n_p
    out.update({key: v for key, v in live.items() if v > 0.0})
    return out


def listen_ranges(res: dict, sched, ranges: Dict[str, float]) -> np.ndarray:
    """Per pointing of the scheduler, the range its look listens to (km; NaN: no volume): its own volume's, or the
    farthest of the volumes its volume relieves where the pointing falls in their relief cells (radar/plan/redundancy:
    the relief's code in the ship frame, res["relief"]) -- user, 10 December 2026: the false alarms of a relieved
    volume come from the relieving looks, out to its range."""
    from radar.plan import optimizer as opt
    n_p = len(sched.p_sector)
    out = np.full(n_p, np.nan)
    own = np.array([sched.sector_ids[int(i)] if int(i) >= 0 else None for i in sched.p_sector], object)
    for sid, r in ranges.items():
        out[own == sid] = float(r)
    relief = [(str(vid), [str(b) for b in (v.get("by") or [])], v["code"])
              for vid, v in (res.get("relief") or {}).items() if v.get("code") and str(vid) in ranges]
    if relief and n_p:
        d = np.asarray(sched.p_dir_t, float).reshape(-1, 3)
        phi = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
        eps = np.degrees(np.arcsin(np.clip(d[:, 2] / np.linalg.norm(d, axis=1), -1.0, 1.0)))
        for vid, by, code in relief:
            serves = np.isin(own, by)
            if not serves.any():
                continue
            inside = serves & opt.relief_cells(code, phi, eps)
            out[inside] = np.fmax(out[inside], float(ranges[vid]))
    return out


def dir_key(d) -> tuple:
    return tuple(round(float(x), 9) for x in d)


def listen_weights(res: dict, sched, ranges: Dict[str, float], range_min: Dict[str, float],
                   valid: Optional[np.ndarray] = None, faces: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray]:
    """(weight of each pointing's false alarms, range it listens to): the weight its range extent over its volume's
    (cells linear in R - R_min), normalised to a mean of 1 over the pointings of each (volume, face), so that the
    plan's false alarms per (volume, face) are kept; weight 1 everywhere without a relief."""
    r_l = listen_ranges(res, sched, ranges)
    n_p = len(sched.p_sector)
    w = np.ones(n_p)
    if not res.get("relief") or not n_p:
        return w, r_l
    ids = np.array([sched.sector_ids[int(i)] if int(i) >= 0 else "" for i in sched.p_sector], object)
    ok = np.ones(n_p, bool) if valid is None else np.asarray(valid, bool)
    fc = np.zeros(n_p, np.int64) if faces is None else np.asarray(faces, np.int64)
    for sid, r_own in ranges.items():
        rmn = float(range_min.get(sid, 0.0))
        if r_own <= rmn:
            continue
        for k in np.unique(fc):
            g = np.nonzero((ids == sid) & (fc == k) & ok)[0]
            if not len(g):
                continue
            x = np.maximum(np.nan_to_num(r_l[g], nan=r_own) - rmn, 0.0) / (r_own - rmn)
            if x.sum() > 0:
                w[g] = x * len(g) / x.sum()
    return w, r_l
