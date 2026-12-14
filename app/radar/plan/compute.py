#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
COMPUTE AND DATA -- the digital chain of each face (roadmap step 4.4, validated by the user on 25 October 2026).

Architecture (A): hierarchical. Every TRSA brings its channels down to the signal bandwidth (digital down-conversion:
complex samples at adc_oversampling x the signal bandwidth, I and Q on compute.iq_bits). Per band, compute.transport_<b>
says what the TRSA sends to the face processor: 'raw' (its channels; S: 50 channels, fewer than the beams of a dwell)
or 'subarray_beams' (partial beams; Ku: 1250 channels for a few beams). The face processor forms the beams, compresses,
runs the velocity / acceleration banks and the CFAR, and nulls the sidelobe jammers on nulling_dof degrees of freedom;
the central computer keeps the tracks. The Ku data are processed during the Ku looks only (A5).

Load (B), per look of a face (S search dwell, Ku confirmation, Ku track update), counted from the look itself:
  fs = adc_oversampling x B (complex), listening time T = N x PRI, samples per pulse n_p = fs x PRI, range cells of the
  detection grid c_r = range_grid_oversampling x B x PRI, hypotheses h = velocity x acceleration hypotheses,
  Doppler bins M = doppler_zero_padding x pulses per coherent block (1 for a single pulse), beams b (RX beams of the dwell):
  beamforming    ops_per_cmac x channels x b x fs x T            (+ the TRSA partial beams summed: 2 N_TRSA x b x fs x T)
  compression    fft_ops_factor x 2 pol x b x N x n_p log2 n_p
  banks          ops_per_cmac x 2 pol x b x h x c_r x N           (+ Doppler FFT: fft_ops_factor x 2 b h c_r x blocks x M log2 M)
  CFAR           cfar_ops_per_cell x b x h x c_r x M
  nulling        ops_per_cmac x (d^2 x snapshots + d^3 / 3 + d x b x fs x T), d = degrees of freedom, on a face a
                 stand-off jammer lights (up to jamming.max_nulled)
  tracks         track_update_ops per update
  repointing     repointing.ops_per_pointing per pointing (step 4.5), and per frame of a volume not tied to the ship
                 the same per raster direction of its share of the face (its mask follows the attitude)
Means over the mission = sum of rate x cost. The looks of a face and band follow one another, their listening windows
overlap: open windows ~ sum of rate x T (Little), so the simultaneous beams are ceil(that) x the beams of the largest
dwell (an upper bound) and the mean beams sum rate x T x beams. RX beams of a dwell = RX beams per search position x
positions per dwell (a partition's sub-aperture beam already counts the positions it covers). Transport = the bits the
TRSAs send during T; buffers = beams x 2 pol x N x n_p complex words.
Memory: the coherent buffers of the open looks (S + Ku) against compute.memory_tb; the memory traffic against compute.memory_bw_tbps: writes of
the received samples and of the compressed samples, ONE read of the compressed samples per dwell (the banks work in the
processor's on-chip memory, user decision after step 4.4; their re-reads are in e_op), words of 2 x iq_bits.
Power (C): the processing power ceiling power.dbf_kw sets the capacity: (ceiling x (1 - static_frac) - transport power)
/ e_op; the consumption is static_frac x ceiling + e_op x ops + e_bit x bits. The power and heat budgets that size the
plan keep the ceiling (conservative); the consumption and the corrected draw / heat are reported beside them.
Latency (D): the data stream to the face processor during the listening; after the end of the dwell remains the backlog
of a link slower than the stream (bits / face input - T, if positive), then the processing at the capacity left by the
mean load (an overloaded face: at its full capacity, falling behind), bounded by the volume's revisit period
(rr_target_s, V6.58.0). It replaces the provisional scheduler.processing_s.
In flight (E1): re-selecting a precomputed waveform when the measured spectrum changes costs reselect_ops_per_entry per
(waveform, scan bin) entry of the sector (the full re-optimisation stays in mission prep or step 5.2). It is REPORTED
only, never added to the load nor judged (step 5.7, A4): at most ~45 entry groups x 1e4 op = 4.5e5 op per reselection,
even at 100 reselections per second >= 7 orders of magnitude below the face load (1e11-1e14 op/s) and 10 below the
capacity (4e18 op/s).
Waveform choice (step PROC-B, user 14 December 2026): the processing limits enter the choice of the three planners
(exact and LIGHT: radar/plan/optimizer.py, real time: radar/rt/allocate.py), through the helpers below. Per face, the
processing <= load_max_frac of the capacity (in power: E_op ops + load_max_frac x E_bit bits <= load_max_frac x
(ceiling - static), the same condition as ops <= load_max_frac x capacity), the memory traffic <= memory_bw_max_frac x
the bandwidth, the coherent buffers <= memory_max_frac x memory_tb. The volumes of a face share these limits in
proportion to their positions on it (face_shares); a waveform is admissible for a volume when a stream of its dwells
over all the volume's positions of each face, at the volume's revisit, stays within the volume's share of every face
(dwell_cost -> dwell_compute_rate -> face_compute_share). No admissible waveform holding the range: the revisit is
stretched (at most x rr_stretch_max, the volume DEGRADED "compute"), beyond it the least costly waveform (NOK
"compute"). budget() gives per face the use of these planning limits ("limits") and per search volume its own
("sectors"), which the exact planner reads for its one re-plan of the most costly volume of a face still over.
Every value is read from radar_system.toml [compute] and [power], so the code follows the architecture as it is refined.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np

from radar.rf import environment as env
from radar.rf import radar_model as rm
from radar.track import repoint
from infra.params import P

_C = "compute."
TRANSPORT = {b: P.get(_C + f"transport_{b}") for b in ("S", "Ku")}
IQ_BITS = int(P.get(_C + "iq_bits"))
BEAMS_MAX = {b: int(P.get(_C + f"beams_max_{b}")) for b in ("S", "Ku")}
NULLING_DOF = P.get(_C + "nulling_dof")
OPS_CMAC = float(P.get(_C + "ops_per_cmac"))
FFT_K = float(P.get(_C + "fft_ops_factor"))
CFAR_OPS = float(P.get(_C + "cfar_ops_per_cell"))
NULL_SNAP = float(P.get(_C + "nulling_snapshots_per_dof"))
TRACK_OPS = float(P.get(_C + "track_update_ops"))
E_OP_J = float(P.get(_C + "e_op_pj")) * 1e-12
E_BIT_J = float(P.get(_C + "e_bit_pj")) * 1e-12
STATIC_FRAC = float(P.get(_C + "static_frac"))
LINK_TRSA_BPS = float(P.get(_C + "link_trsa_tbps")) * 1e12
FACE_INPUT_BPS = float(P.get(_C + "face_input_tbps")) * 1e12
MEMORY_B = float(P.get(_C + "memory_tb")) * 1e12
MEMORY_BW_BPS = float(P.get(_C + "memory_bw_tbps")) * 1e12 * 8      # bit/s
RESELECT_OPS = float(P.get(_C + "reselect_ops_per_entry"))
FT_BYTES = float(P.get(_C + "flight_table_bytes_per_entry"))     # step 5.2 (P5)
CEILING_W = float(P.get("power.dbf_kw")) * 1e3
# step PROC-B (user 14 December 2026): the processing limits enter the waveform choice
LOAD_MAX_FRAC = float(P.get(_C + "load_max_frac"))
MEMORY_BW_MAX_FRAC = float(P.get(_C + "memory_bw_max_frac"))
MEMORY_MAX_FRAC = float(P.get(_C + "memory_max_frac"))
RR_STRETCH_MAX = float(P.get(_C + "rr_stretch_max"))
ADC_OVERSAMPLING = {b: float(P.get(f"band.{b}.rx.adc_oversampling")) for b in ("S", "Ku")}
RANGE_OSR = float(P.get("processing.range_grid_oversampling"))
DOPPLER_ZP = float(P.get("processing.doppler_zero_padding"))
for _b, _t in TRANSPORT.items():
    if _t not in ("raw", "subarray_beams"):
        raise ValueError(f"{P.path}: compute.transport_{_b} '{_t}' must be 'raw' or 'subarray_beams'")
if NULLING_DOF not in ("trsa", "element"):
    raise ValueError(f"{P.path}: compute.nulling_dof '{NULLING_DOF}' must be 'trsa' or 'element'")
FUNCTIONS = ("beamforming", "compression", "banks", "cfar", "nulling", "tracks", "repointing")


def _nlogn(n: float) -> float:
    n = max(2.0, float(n))
    return n * math.log2(n)


def channels(band: str) -> int:
    """Receive channels of a face (two polarisations per TRM)."""
    return 2 * rm.N_TRM[band]


def dof(band: str) -> int:
    return rm.N_TRSA if NULLING_DOF == "trsa" else channels(band)


def look_cost(band: str, wf: dict, beams: float, nulled: int = 0,
              listen_km: Optional[float] = None) -> Dict[str, float]:
    """Operations per function, transported bits, buffer bytes and listening time of ONE look (dwell) of a face.
    wf: n_pulses, pri_ms, sig_bw_mhz, velocity_hypotheses, acceleration_hypotheses, coherent_blocks, pulses_per_block.
    listen_km (V6.38.0, user 11 November 2026): the range the look listens to; the listening lasts until its echo is
    back (a single pulse's "PRI" is the 1 ms between two pointings, the receive windows staying open in parallel:
    its listening was counted 1 ms, ~150 km); None: N x PRI as before (the Ku looks, gated on a known range)."""
    n = max(1, int(wf["n_pulses"]))
    pri = float(wf["pri_ms"]) * 1e-3
    bw = float(wf["sig_bw_mhz"]) * 1e6
    fs = ADC_OVERSAMPLING[band] * bw
    t = n * pri
    pri_rx = pri                                  # (the receive window per pulse)
    if listen_km:
        t_echo = 2.0 * float(listen_km) * 1e3 / rm.C_MPS
        if n == 1:
            pri_rx = max(pri, t_echo)
            t = pri_rx
        else:                                     # (a range-ambiguous train: the last pulse's echo still to come)
            t = max(t, (n - 1) * pri + t_echo)
    n_p = fs * pri_rx
    c_r = RANGE_OSR * bw * pri_rx
    h = max(1, int(wf.get("velocity_hypotheses", 1))) * max(1, int(wf.get("acceleration_hypotheses", 1)))
    ppb = max(1, int(wf.get("pulses_per_block", n)))
    blocks = max(1, int(wf.get("coherent_blocks", 1)))
    m = DOPPLER_ZP * ppb if ppb > 1 else 1.0
    ch = channels(band)
    sub = TRANSPORT[band] == "subarray_beams"
    ops = {"beamforming": OPS_CMAC * (ch + (2 * rm.N_TRSA if sub else 0)) * beams * fs * t,
           "compression": FFT_K * 2 * beams * n * _nlogn(n_p),
           "banks": OPS_CMAC * 2 * beams * h * c_r * n + (FFT_K * 2 * beams * h * c_r * blocks * _nlogn(m) if m > 1 else 0.0),
           "cfar": CFAR_OPS * beams * h * c_r * m,
           "nulling": 0.0, "tracks": 0.0, "repointing": 0.0}
    if nulled > 0:
        d = dof(band)
        ops["nulling"] = OPS_CMAC * (d * d * NULL_SNAP * d + d ** 3 / 3.0 + d * beams * fs * t)
    words = (2 * rm.N_TRSA * beams) if sub else ch          # complex words per sample instant the TRSAs send
    word = 2 * IQ_BITS
    mem_bits = (words * fs * t + 2 * beams * 2 * n * n_p) * word      # writes + one read per dwell (banks on chip)
    return {"ops": ops, "bits": words * fs * t * word, "buffer_B": beams * 2 * n * n_p * word / 8, "mem_bits": mem_bits,
            "listen_s": t, "fs": fs, "words": words}


def dwell_cost(band: str, wf: dict, beams: float, nulled: int = 0, listen_km: Optional[float] = None) -> tuple:
    """(operations, transported bits, memory traffic bits, buffer bytes, listening time s) of ONE dwell (look_cost
    summed over the functions): the per-dwell cost the waveform choice weighs (step PROC-B)."""
    return dwell_cost_of(look_cost(band, wf, beams, nulled, listen_km))


def dwell_compute_rate(cost, dwells_per_s) -> Dict[str, np.ndarray]:
    """Per-second resources of a stream of dwells of one cost (dwell_cost; numbers or arrays, one per waveform) at
    dwells_per_s: ops/s, bits/s, memory traffic bit/s, coherent buffers (the open dwells by Little, rate x listening
    time, at least the one dwell being processed: max(1, rate T) x buffer), the open dwells and one dwell's buffer."""
    ops, bits, mem, buf, t = (np.asarray(x, dtype=float) for x in cost)
    rate = np.asarray(dwells_per_s, dtype=float)
    open_ = rate * t
    return {"ops_per_s": ops * rate, "bits_per_s": bits * rate, "mem_bits_per_s": mem * rate,
            "buffer_B": np.where(rate > 0.0, np.maximum(1.0, open_) * buf, 0.0), "open": open_, "buffer_one_B": buf}


def face_compute_share(use: Dict[str, np.ndarray], share) -> Dict[str, np.ndarray]:
    """The use (dwell_compute_rate, or sums of such) against `share` (0-1) of a face's planning limits (step PROC-B,
    decisions 1-3): fractions of the share's processing ('load', in power so that the volumes' transport adds up:
    (E_op ops + load_max_frac E_bit bits) / (load_max_frac share (ceiling - static))), memory traffic ('traffic') and
    buffers ('buffers'); 'ratio' the worst of the three (<= 1: admissible); 'stretch' the factor on the revisit that
    brings it to 1 (every rate / RR; the buffers floored at one dwell: inf when one dwell's buffer exceeds the share)."""
    sh = np.asarray(share, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p_budget = LOAD_MAX_FRAC * sh * CEILING_W * (1.0 - STATIC_FRAC)
        load = (E_OP_J * use["ops_per_s"] + LOAD_MAX_FRAC * E_BIT_J * use["bits_per_s"]) / p_budget
        traffic = use["mem_bits_per_s"] / (MEMORY_BW_MAX_FRAC * sh * MEMORY_BW_BPS)
        lim_b = MEMORY_MAX_FRAC * sh * MEMORY_B
        buffers = use["buffer_B"] / lim_b
        one = np.asarray(use.get("buffer_one_B", 0.0), dtype=float) / lim_b
        s_buf = np.where(one > 1.0, np.inf, np.asarray(use.get("open", 0.0), dtype=float) * one)
    load, traffic, buffers = (np.nan_to_num(x, nan=0.0, posinf=np.inf) for x in (load, traffic, buffers))
    s_buf = np.nan_to_num(s_buf, nan=0.0, posinf=np.inf)
    return {"load": load, "traffic": traffic, "buffers": buffers,
            "ratio": np.maximum(np.maximum(load, traffic), buffers),
            "stretch": np.maximum(np.maximum(load, traffic), s_buf)}


def face_shares(positions: Dict[str, List[float]]) -> Dict[str, List[float]]:
    """Decision 6 of PROC-B: per volume its share of each face's limits, in proportion to its positions on the face
    (positions: {volume: [positions on face 0..3]}). A volume with no position on a face (its plan may still spill
    there) gets an equal part 1 / (volumes on the face + 1) of it."""
    tot = [sum(float(p[k]) for p in positions.values()) for k in range(4)]
    n = [sum(1 for p in positions.values() if float(p[k]) > 0.0) for k in range(4)]
    return {sid: [float(p[k]) / tot[k] if float(p[k]) > 0.0 else 1.0 / (n[k] + 1) for k in range(4)]
            for sid, p in positions.items()}


def share_of(sec: dict) -> List[float]:
    """The volume's shares of the four faces (sec["_compute_share"], set by the planners; absent: alone, 1)."""
    s = sec.get("_compute_share")
    return [1.0] * 4 if s is None else [float(x) for x in s]


def nulled_from_sky(sky: Optional[dict]) -> List[int]:
    """Jammers each face nulls: the stand-off jammers in front of it, at most jamming.max_nulled (step 2.5)."""
    jams = env.jammers(sky)
    out = []
    for k in range(4):
        n_ = np.asarray(env.face_frame(k)[0])
        out.append(min(env.JAM_MAX_NULLED, sum(1 for j in jams if float(np.dot(j.c, n_)) > 0.0)))
    return out


def stretch_rule(plan_at, rr0: float):
    """Decisions 9-10 of PROC-B, the same rule in every planner: plan_at(rr, least) -> (result, stretch wanted or None:
    the factor on the revisit that brings the compute within the volume's share with the range held). Returns
    (result, rr planned, limit or None). The range is held and the revisit stretched by the factor wanted, then once
    more by the factor the stretched plan still wants (DEGRADED "compute", the revisit obtained); beyond rr_stretch_max
    x the revisit asked, the plan at rr_stretch_max x with only the least costly waveform (NOK "compute")."""
    res, s = plan_at(rr0, False)
    if s is None:
        return res, rr0, None
    tot = 1.0
    for _ in range(2):                                     # (the stretch found, then one correction)
        tot *= max(float(s), 1.0 + 1e-3) * (1.0 + 1e-6)
        if not math.isfinite(tot) or tot > RR_STRETCH_MAX * (1.0 + 1e-9):
            break
        res, s = plan_at(rr0 * tot, False)
        if s is None:
            return res, rr0 * tot, {"state": "DEGRADED", "reason": "compute", "rr_asked_s": rr0, "rr_s": rr0 * tot,
                                    "stretch": tot}
    rr = rr0 * RR_STRETCH_MAX
    res, _ = plan_at(rr, True)
    return res, rr, {"state": "NOK", "reason": "compute", "rr_asked_s": rr0, "rr_s": rr, "stretch": RR_STRETCH_MAX,
                     "least_costly": True}


def _cluster_beams(name: Optional[str]) -> int:
    """RX beams of a Ku confirmation cluster: 'superposition x7' / 'partition x3' -> 7 / 3, 'sequential' and the
    larger sequential clusters 'sequential x19' / 'x37' (return on 3.2 from step 5.4: one beam at a time) -> 1."""
    if not name or "x" not in name or str(name).startswith("sequential"):
        return 1
    try:
        return max(1, int(str(name).rsplit("x", 1)[1]))
    except ValueError:
        return 1


def _nulled_faces(mission: dict) -> List[int]:
    """Jammers each face nulls: the stand-off jammers in front of it, at most jamming.max_nulled (step 2.5)."""
    return nulled_from_sky(mission.get("global", {}).get("sky"))


def _streams(mission: dict, res: dict, nulled: List[int]) -> Dict[int, Dict[str, list]]:
    """Per face and band, the streams of looks: (label, sector, kind, [(rate Hz, look cost, beams)], track updates /s)."""
    out = {k: {"S": [], "Ku": []} for k in range(4)}
    from radar.plan import optimizer as mo  # here: core.optimizer imports this module
    g = mission.get("global", {})
    secs = {s_.get("id"): s_ for s_ in mission.get("sectors", [])}
    ext_all = g.get("_listen_ext") or {}           # (the relief: a volume listening further for another's need)
    n_dirs = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0)).phi.size
    for r in res.get("sectors", []):
        if r.get("status") != "OK":
            continue
        tot = float(r.get("positions_total") or 0.0)
        rr = float(r["rr_target_s"])
        r_own = float((secs.get(r["id"]) or {}).get("range_km") or 0.0) or None
        # the relief (user, 11 November 2026): the share of its positions in another volume's directions it relieves
        # listens to that volume's range (only in their common volume)
        ext = [(float(f_), max(float(rb), r_own or 0.0)) for f_, rb in ext_all.get(r["id"], []) if f_ > 0]
        f_ext = min(1.0, sum(f_ for f_, _r in ext))
        for kk, f in r.get("faces", {}).items():
            k = int(kk)
            share = float(f["positions"]) / tot if tot > 0 else 0.0
            looks, pointings = [], 0.0
            for b in r.get("wf_by_bin", []):
                w = b["wf"]
                ppd = max(1.0, float(w.get("positions_per_dwell", 1.0)))
                # RX beams of the dwell: the partition's field is per TX beam (sub-aperture), the others' per position
                beams = float(w.get("rx_beams_per_position", 1.0)) * (
                    float(w.get("b_tx", 1)) if w.get("tx_mode") == "partition" else ppd)
                rate = float(b["positions"]) * share / ppd / rr
                if rate > 0:
                    if f_ext < 1.0:
                        looks.append((rate * (1.0 - f_ext), look_cost("S", w, beams, nulled[k], r_own), beams))
                    norm = f_ext / max(sum(x for x, _y in ext), 1e-12)     # (shares summing over 1: scaled)
                    for f_, r_l in ext:
                        looks.append((rate * f_ * norm, look_cost("S", w, beams, nulled[k], r_l), beams))
                    pointings += rate * ppd
            mask = n_dirs * share / rr if r.get("frame", "ship") != "ship" else 0.0
            if looks:
                out[k]["S"].append({"label": f"search {r['id']}", "sector": r["id"], "kind": "search",
                                    "looks": looks, "updates": 0.0,
                                    "repoint_ops": repoint.OPS_PER_POINTING * (pointings + mask)})
    for t in res.get("tracking", {}).get("sectors", []):
        conf = t.get("confirmation") or {}
        cw = t.get("ku_confirm_wf")
        if cw:
            beams = _cluster_beams(conf.get("cluster_tx"))
            for kk, f in conf.get("faces", {}).items():
                k = int(kk)
                tx = cw["n_pulses"] * cw["tau_us"] * 1e-6
                rate = float(f.get("ku_time_fraction", 0.0)) / tx if tx > 0 else 0.0
                if rate > 0:
                    out[k]["Ku"].append({"label": f"confirmation {t['id']}", "sector": t["id"], "kind": "confirm",
                                         "looks": [(rate, look_cost("Ku", cw, beams, nulled[k]), beams)],
                                         "updates": 0.0, "repoint_ops": repoint.OPS_PER_POINTING * rate})
        for i, a in enumerate(t.get("at", [])):
            w = a.get("wf_params")
            if not w:
                continue
            tx = w["n_pulses"] * w["tau_us"] * 1e-6
            for kk, f in a.get("faces", {}).items():
                k = int(kk)
                rate = float(f.get("ku_time_fraction", 0.0)) / tx if tx > 0 else 0.0
                trk = float((a.get("tracks_face") or [0.0] * 4)[k])
                upd = trk / float(a["rr_s"]) if a.get("rr_s") else 0.0
                if rate > 0 or upd > 0:
                    out[k]["Ku"].append({"label": f"tracks {t['id']}/{i}", "sector": t["id"], "kind": "track",
                                         "looks": [(rate, look_cost("Ku", w, 1.0, nulled[k]), 1.0)] if rate > 0 else [],
                                         "updates": upd, "repoint_ops": repoint.OPS_PER_POINTING * rate})
    return out


_LIMIT_NAMES = {"load": "processing", "traffic": "memory traffic", "buffers": "coherent buffers"}


def dwell_cost_of(c: dict) -> tuple:
    """dwell_cost from a look_cost result."""
    return (float(sum(c["ops"].values())), float(c["bits"]), float(c["mem_bits"]), float(c["buffer_B"]),
            float(c["listen_s"]))


def budget(mission: dict, res: dict) -> dict:
    """Compute and data budget of every face (step 4.4): loads, resources against capacities, power, latency."""
    nulled = _nulled_faces(mission)
    streams = _streams(mission, res, nulled)
    trk_faces = res.get("tracking", {}).get("faces", {})
    faces, flags, lat_sector = {}, [], {}
    rr_sector = {r["id"]: float(r["rr_target_s"]) for r in res.get("sectors", [])     # (the latency bound, V6.58.0)
                 if r.get("status") == "OK" and float(r.get("rr_target_s") or 0.0) > 0.0}
    for k in range(4):
        fk = {"jammers_nulled": nulled[k]}
        ops_tot, bits_tot, buf_tot, mem_tot = 0.0, 0.0, 0.0, 0.0
        per_band = {}
        use_sec: Dict[str, Dict[str, float]] = {}      # (PROC-B) each search volume's own use of the face
        for b in ("S", "Ku"):
            ops = dict.fromkeys(FUNCTIONS, 0.0)
            looks = [lk for s in streams[k][b] for lk in s["looks"]]
            bits = 0.0
            conc = sum(rate * c["listen_s"] for rate, c, _ in looks)          # open listening windows (Little)
            n_open = math.ceil(conc - 1e-12) if looks else 0
            beams_mean = sum(rate * c["listen_s"] * bm for rate, c, bm in looks)
            beams_peak = n_open * max((bm for _, _, bm in looks), default=0.0)
            buf_peak = n_open * max((c["buffer_B"] for _, c, _ in looks), default=0.0)
            fs_max = max((c["fs"] for _, c, _ in looks), default=0.0)
            link_peak = ((channels(b) / rm.N_TRSA) if TRANSPORT[b] == "raw" else 2 * beams_peak) * fs_max * 2 * IQ_BITS
            for s in streams[k][b]:
                u = (use_sec.setdefault(s["sector"], dict.fromkeys(("ops_per_s", "bits_per_s", "mem_bits_per_s",
                                                                    "buffer_B"), 0.0))
                     if s["kind"] == "search" else {})
                for rate, c, _ in s["looks"]:
                    for fn, v in c["ops"].items():
                        ops[fn] += rate * v
                    bits += rate * c["bits"]
                    mem_tot += rate * c["mem_bits"]
                    if u:
                        r_ = dwell_compute_rate(dwell_cost_of(c), rate)
                        for key in u:
                            u[key] += float(r_[key])
                ops["tracks"] += s["updates"] * TRACK_OPS
                ops["repointing"] += s.get("repoint_ops", 0.0)
                if u:
                    u["ops_per_s"] += s["updates"] * TRACK_OPS + s.get("repoint_ops", 0.0)
            tot = sum(ops.values())
            per_band[b] = {"ops_per_s": ops, "ops_total_per_s": tot, "bits_per_s": bits,
                           "open_windows_mean": conc, "beams_mean": beams_mean, "beams_peak": beams_peak, "beams_max": BEAMS_MAX[b],
                           "buffer_peak_GB": buf_peak / 1e9, "link_trsa_peak_tbps": link_peak / 1e12,
                           "face_input_peak_tbps": link_peak * rm.N_TRSA / 1e12, "transport": TRANSPORT[b]}
            ops_tot += tot
            bits_tot += bits
            buf_tot += buf_peak
            if beams_peak > BEAMS_MAX[b]:
                flags.append(f"face F{k + 1} {b}: {beams_peak:.0f} simultaneous RX beams needed, the beamformer "
                             f"forms {BEAMS_MAX[b]}")
            if link_peak > LINK_TRSA_BPS:
                flags.append(f"face F{k + 1} {b}: TRSA link {link_peak / 1e12:.2f} Tbit/s needed, capacity "
                             f"{LINK_TRSA_BPS / 1e12:g}")
            if link_peak * rm.N_TRSA > FACE_INPUT_BPS:
                flags.append(f"face F{k + 1} {b}: face processor input {link_peak * rm.N_TRSA / 1e12:.1f} Tbit/s "
                             f"needed, capacity {FACE_INPUT_BPS / 1e12:g}")
        # step 5.2 (P5): the flight tables of the sectors the face serves stay in its memory
        ft_b = sum(FT_BYTES * float(r["flight_table"]["entry_groups"]) for r in res.get("sectors", [])
                   if r.get("status") == "OK" and r.get("flight_table")
                   and float(r.get("faces", {}).get(str(k), {}).get("positions", 0.0)) > 0)
        if buf_tot + ft_b > MEMORY_B:
            flags.append(f"face F{k + 1}: coherent buffers {buf_tot / 1e12:.2f} TB and flight tables "
                         f"{ft_b / 1e12:.2g} TB, memory {MEMORY_B / 1e12:g} TB")
        if mem_tot > MEMORY_BW_BPS:
            flags.append(f"face F{k + 1}: memory traffic {mem_tot / 8e12:.1f} TB/s, bandwidth {MEMORY_BW_BPS / 8e12:g} TB/s")
        p_static = STATIC_FRAC * CEILING_W
        p_link = E_BIT_J * bits_tot
        capacity = max(0.0, (CEILING_W - p_static - p_link) / E_OP_J)
        p_compute = p_static + E_OP_J * ops_tot + p_link
        load = ops_tot / capacity if capacity > 0 else math.inf
        if load > 1.0:
            flags.append(f"face F{k + 1}: processing load {100 * load:.0f} % of the capacity "
                         f"({ops_tot:.3g} op/s against {capacity:.3g}; ceiling power.dbf_kw)")
        # PROC-B: the planning limits of the waveform choice (load_max_frac, memory_bw_max_frac, memory_max_frac of
        # the capacities), the face's use and each search volume's (fractions: 1 = the limit)
        lim = {key: float(v) for key, v in face_compute_share(
            {"ops_per_s": ops_tot, "bits_per_s": bits_tot, "mem_bits_per_s": mem_tot, "buffer_B": buf_tot + ft_b},
            1.0).items() if key in ("load", "traffic", "buffers")}
        over = {key: v for key, v in lim.items() if v > 1.0 + 1e-9}
        if over:
            flags.append(f"face F{k + 1}: above the planning limits of the waveform choice: "
                         + ", ".join(f"{_LIMIT_NAMES[key]} {100 * v:.0f} %" for key, v in over.items())
                         + f" (compute.load_max_frac {LOAD_MAX_FRAC:g}, memory_bw_max_frac {MEMORY_BW_MAX_FRAC:g}, "
                           f"memory_max_frac {MEMORY_MAX_FRAC:g} of the capacities)")
        sec_lim = {sid: {key: float(v) for key, v in face_compute_share(u, 1.0).items()
                         if key in ("load", "traffic", "buffers")} for sid, u in use_sec.items()}
        # latency of a search dwell: its data reach the face processor, then are processed with the capacity left; an
        # overloaded face (load >= 1) processes it at its full rate, falling behind (flagged above). V6.58.0 (bound A,
        # user 14 December 2026): the latency never exceeds the volume's revisit period (rr_target_s: the period its
        # looks are planned at), was ~1e8 s on an overloaded face (the capacity left floored at 1e-9 x the capacity)
        rate_ops = capacity if ops_tot >= capacity else capacity - ops_tot
        rate_ops = max(rate_ops, 1e-9 * max(capacity, 1.0))
        for s in streams[k]["S"]:
            cap_s = rr_sector.get(s["sector"], math.inf)
            for rate, c, _ in s["looks"]:
                lat = max(0.0, c["bits"] / FACE_INPUT_BPS - c["listen_s"]) + sum(c["ops"].values()) / rate_ops
                lat_sector[s["sector"]] = max(lat_sector.get(s["sector"], 0.0), min(lat, cap_s))
        tf = trk_faces.get(str(k), {})
        delta = CEILING_W - p_compute
        fk.update({"memory": {"buffers_peak_TB": buf_tot / 1e12, "flight_tables_TB": ft_b / 1e12,
                              "capacity_TB": MEMORY_B / 1e12,
                              "traffic_TB_per_s": mem_tot / 8e12, "bandwidth_TB_per_s": MEMORY_BW_BPS / 8e12},
                   "bands": per_band, "ops_total_per_s": ops_tot, "capacity_ops_per_s": capacity,
                   "load": load, "bits_per_s": bits_tot, "limits": lim, "sectors": sec_lim,
                   "power_kW": {"ceiling": CEILING_W / 1e3, "static": p_static / 1e3, "ops": E_OP_J * ops_tot / 1e3,
                                "transport": p_link / 1e3, "total": p_compute / 1e3},
                   # the budgets that size the plan keep the ceiling; the consumption corrects them here
                   "non_tx_kW_actual": tf["non_tx_kW"] - delta / 1e3 if "non_tx_kW" in tf else None,
                   "bus_draw_MW_actual": tf["bus_draw_MW"] - delta / rm.CHAIN_EFF / 1e6 if "bus_draw_MW" in tf else None,
                   "backend_heat_kW_actual": tf["backend_heat_kW"] - delta / 1e3 if "backend_heat_kW" in tf else None})
        faces[str(k)] = fk
    # one re-evaluation per (plan, scan-bin group) entry of the sector's flight table (step 5.2, P5)
    reselect = {r["id"]: RESELECT_OPS * float((r.get("flight_table") or {}).get("entry_groups", len(r.get("wf_by_bin", []))))
                for r in res.get("sectors", []) if r.get("status") == "OK"}
    return {"faces": faces, "sectors": {sid: {"processing_s": v, "reselect_ops": reselect.get(sid)}
                                        for sid, v in lat_sector.items()},
            "reselect_ops": reselect, "flags": flags}


def processing_s(res: dict, sector_id: str) -> float:
    """Processing latency of a sector's detections (step 4.4), 0 when the budget has not run."""
    return float(((res.get("compute") or {}).get("sectors", {}).get(sector_id) or {}).get("processing_s", 0.0))
