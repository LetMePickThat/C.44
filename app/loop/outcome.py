#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OUTCOME OF A LOOK -- what the radar gets from a look: the SNR of each echo, the detection draws and the false
alarms (RMPv2 step R1 e, Documentation/RMPv2_specification.md, decisions C1-C7, E5 of the user, 7 December 2026).
Radar side: it reads the look tables (loop/tables.py), the echoes the oracle gave (measurable quantities only) and the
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
    2 x SNR) against the threshold of the bin's Pfa (core.montecarlo); the CFAR loss stays in the plan.
  Eclipse (B3): an echo whose return t + 2R / c falls in a common slot of its band is lost (the face is deaf).
  False alarms (C5): a Poisson count per look of the plan's mean per pointing (the tracking budget's false alarms per
    revisit of the face / the face's pointings of the volume), each with a range drawn uniform up to the volume's range,
    a range rate uniform over +/- its closing speed, an offset uniform in a disc of half the TX lattice step, a
    statistic drawn above
    the threshold.
  The measured values of a detection are the echo's (measurement errors: R3).
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from core import montecarlo as mc
from core import optimizer as mo
from core import radar_model as rm

from .interface import Echo, Look
from .schedule import parse_plan_ref
from .tables import LookTables

C_KMPS = 299792.458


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
        self._faces = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]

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
        n_f, e_u, e_v, d_c, a_h, a_v = self._local_axes(lk)
        dt = d_c + math.tan(math.radians(e.off_u_deg)) * a_h + math.tan(math.radians(e.off_v_deg)) * a_v
        dt /= np.linalg.norm(dt)
        du = np.array([(dt - d_c) @ e_u, (dt - d_c) @ e_v])
        return du / (rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M)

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
            snr -= float(rm._beam_loss_db(bm.tx_beam, np.array([math.hypot(*off)]))[0])
        if bm.rx_beam is not None and bm.rx_cell > 0.0:
            d_rx = mc.reduce_hex(off[None, :], bm.rx_cell)[0]
            snr -= float(rm._beam_loss_db(bm.rx_beam, np.array([math.hypot(*d_rx)]))[0])
        return snr

    def _drawn_losses_db(self, bm: "mc.BinModel") -> float:
        r = self.rng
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

    def look(self, lk: Look, echoes: Sequence[Echo],
             slots: Sequence[Tuple[float, float]] = ()) -> Tuple[List[Echo], List[Detection]]:
        sid, i = parse_plan_ref(lk.waveform)
        st = self.tables.sectors.get(sid)
        if st is None or not st.valid[i]:
            return list(echoes), []
        bm = st.models[i]
        n, thr = int(st.n_samples[i]), float(st.threshold[i])
        out, det = [], []
        for idx, e in enumerate(echoes):
            snr = self.mean_snr_db(lk, e) - self._drawn_losses_db(bm)
            out.append(replace(e, snr_db=snr))
            lam = 10.0 ** (snr / 10.0)
            z = 0.5 * float(self.rng.noncentral_chisquare(2 * n, max(2.0 * lam, 1e-300)))
            if z > thr and not self.eclipsed(lk.t_s + 2.0 * e.range_km / C_KMPS, slots):
                det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, e.range_km, e.range_rate_mps,
                                     e.off_u_deg, e.off_v_deg, snr, idx))
        mean_fa = self.fa.get((sid, int(lk.face)), 0.0)
        if mean_fa > 0.0:
            r_max, v_max = self.volume.get(sid, (float(st.r_bin_km[i]), 0.0))
            cell = bm.tx_cell * rm.lambda_m(lk.freq_ghz) / rm.ARRAY_ENVELOPE_M if bm.tx_cell > 0.0 else 0.0
            for _ in range(int(self.rng.poisson(mean_fa))):
                rho = 0.5 * math.degrees(cell) * math.sqrt(float(self.rng.random()))
                ang = 2.0 * math.pi * float(self.rng.random())
                z = thr + float(self.rng.exponential(1.0))   # the tail of the noise statistic above the threshold
                det.append(Detection(lk.look_id, lk.t_s, lk.face, lk.band, float(self.rng.uniform(0.0, r_max)),
                                     float(self.rng.uniform(-v_max, v_max)), rho * math.cos(ang), rho * math.sin(ang),
                                     10.0 * math.log10(max(z - n, 1e-3) / n), -1))
        return out, det


def false_alarms_per_pointing(res: dict, scans: dict) -> Dict[Tuple[str, int], float]:
    """(sector, face) -> the plan's mean false alarms per pointing: the tracking budget's false alarms per revisit of
    the face / the face's pointings of the volume (one frame, step 4.3 bis)."""
    out = {}
    for t in (res.get("tracking") or {}).get("sectors", []):
        sc = scans.get(t["id"])
        if not sc:
            continue
        first = sc[0] if isinstance(sc, list) else sc
        for k, v in first.items():
            n_p = int(v.get("pointings", 0))
            fa = float(t.get("false_alarms_per_rr_face", [0.0] * 4)[int(k)])
            if n_p > 0 and fa > 0.0:
                out[(t["id"], int(k))] = fa / n_p
    return out
