#!/usr/bin/env python3
"""
OPTIMIZER (radar/plan/optimizer.py, ex mission_optimizer.py) V1.0 -- pre-mission waveform / budget optimiser for the S-band surveillance (search) function.

Input  : mission file (JSON or CSV) = global parameters + any number of watch sectors.
Output : per sector -> suggested WF, achieved range, RR estimate, radar budget (time, energy, average power, per face);
         mission totals per face; infeasibility flags with the missing power.

Uses radar/rf/radar_model.py (radar equation, losses, lattice, face geometry). Ship frame: Z = nose axis (+Z radar faces),
phi = azimuth about Z from +X toward +Y, eps = elevation from XY plane toward +Z. Faces at phi = 0/90/180/270, tilt 25 deg.

Design rules (flagged [D] = decision, change on request) -- optimiser v2 (the former AUDIT/SPEC_optimiseur_v2.md, removed on 29 November 2026, in the git history;
with the audit corrections):
  - [D] One waveform per BIN_DEG scan-angle bin (at most max_wf_per_sector distinct waveforms per sector, neighbouring
        bins merged by dynamic programming), each reaching the requested range in every 1-deg bin it covers; the pulse
        is then shortened per 1-deg bin to just reach the range ("no excess energy", step 3.1 C: PAs saturated, PAE of
        the shortened pulse, floor tau B >= waveform.pulse_tb_min).
  - [D] Objective = min max(energy fraction, time-on-air fraction) over the faces, via an alpha-swept scalarisation.
        Ranking: extra unscanned fraction caused by the frequency, then positions short of range (1 % tolerance),
        then the objective.
  - Range vs scan angle: in the model R(theta) = R(0) h(f, theta) with h independent of the waveform (checked at
    run time), so each candidate costs one solve() per frequency.
  - [D] Unambiguous range imposed on PRI (PRI >= 2 R / c) unless sector says "allow_ambiguous": true.
  - [D] Migration evaluated at v_close_max_mps; Pd/Pfa/loss budget are the model's locked values.
  - Step 1.4: a candidate frequency outside the S band is skipped, and a waveform whose spectrum f +/- B/2 leaves the
    band is not playable there (at the band edges, e.g. 2.7 / 2.9 GHz today, no signal fits).
  - RX weighting per sector (key "rx_sll_db", an option of radar_model.RX_SLL_OPTIONS_DB, default -25 dB): sets
    eta_illum_rx, so the range of every candidate; the report gives the RX beams formed per position (step 4.4).
  - Step 1.2 alerts per sector (flags): active-mismatch loss above tool.alerts.mismatch_db_per_pass in a populated
    scan bin, and RX sidelobe option not held up to the sector's widest scan (far / gap lobes of the visible region).
  - [D] Sectors are independent; overlapping sectors are each budgeted in full there (flagged, not deduplicated --
        merging distinct RCS/range/RR needs into one search is generally costlier than paying for each separately,
        since it has to meet the hardest of both at once). A sector spanning several faces is budgeted per face
        (each face has its own 2 MW).
  - [D] RR is stretched proportionally when a face is over-subscribed:
        RR_est = RR_target x max(1, sum of energy fractions, sum of time fractions).
  - TX multibeam (step 3.1, C): one beam, phase-only superposition (B beams, P / B each, table loss) or aperture
    partition (halves / quadrants, P / B and G N_sub / N per beam, larger cell); the time multiplex is modelled but
    not searched (tool.optimizer.tx_modes).
  - Energy = ELECTRICAL (step 1.3): a position costs P_pk n tau x trains / positions per dwell / PAE, the face has
    radar_model.face_elec_avail_w(face_elec_mw); the face heat (electrical - RF) is reported for step 4.2.
  - Tracking margin per face: the only S/Ku coupling is the face's electrical power, so the power left after search,
    (1 - sum of energy fractions) x P_elec, is reported with the equivalent Ku duty cycle (x Ku pae_sat / Ku peak).
  - Confirmation + active tracking (AT): radar/track/tracking.py adds, per face, the cost of confirming every detection
    (true targets and false alarms, mode chosen per sector) and of the AT range brackets of each sector, and says
    whether search + confirmation + AT fit (report key "tracking").

Performance:
  - solve() range results are memoised per process (_parts_cached, _base_cached), so repeated runs (e.g. re-running from the GUI
    after editing one sector) and sectors sharing a threat (same RCS / Swerling / speed / range) reuse them.
  - Sectors are optimised in parallel worker PROCESSES (not threads: the search is pure-Python CPU work, and threads
    would serialise on the GIL) once the mission has PARALLEL_MIN_SECTORS sectors or more. The pool is persistent
    and lazily started, so its start-up cost (~1-2 s on Windows) is paid once per session, and each worker keeps
    its own solve() cache and sphere raster between runs.
"""
import collections
import csv
import dataclasses
import functools
import hashlib
import json
import math
import os
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from typing import Dict, List, Optional, Tuple

import numpy as np

from infra import checkpoint as ckp  # resume of an interrupted exact calculation (P7)
from infra import progress as pgr  # progress of the exact calculation (events only)
from radar.rf import detection
from radar.rf import environment as env
from radar.rf import frames
from radar.rf import radar_model as rm
from radar.rf import sky as skym
from infra.params import P
from radar.estimate import rules

# Values from radar_system.toml ([geometry], [tool.optimizer], [tool.mission_defaults]).
_T = "tool.optimizer."
FACE_PHI = tuple(P.get("geometry.face_phi_deg"))
D_RES_DEG = P.get(_T + "sphere_res_deg")             # raster step (deg) on the (phi, eps) sphere
FREQ_STEP_GHZ = P.get(_T + "freq_step_mhz") / 1e3      # S centre grid derived from the band (step 3.1, A1-A2)
FREQ_COARSE_GHZ = P.get(_T + "freq_coarse_mhz") / 1e3
FREQ_FINE_SPAN_GHZ = P.get(_T + "freq_fine_span_mhz") / 1e3
EXCLUDED_FLAG_FRAC = P.get(_T + "excluded_flag_frac")
TIE_REL_TOL = P.get(_T + "tie_rel_tol")
if FREQ_COARSE_GHZ < FREQ_STEP_GHZ or abs(FREQ_COARSE_GHZ / FREQ_STEP_GHZ - round(FREQ_COARSE_GHZ / FREQ_STEP_GHZ)) > 1e-9:
    raise ValueError(f"{P.path}: tool.optimizer.freq_coarse_mhz must be a multiple of freq_step_mhz")
# Pulse lengths of the file below the TRM buffer limit, plus the limit itself (derived: 2.0 ms since step 1.3, follows
# the buffer, the PAE and the TRM peak power)
TAU_CAND = tuple(sorted({t for t in P.get(_T + "tau_s") if t < rm.tau_max_s(rm.BAND_S)}
                        | ({rm.tau_max_s(rm.BAND_S)} if math.isfinite(rm.tau_max_s(rm.BAND_S)) else set())))
N_CAND = tuple(P.get(_T + "n_pulses"))
TX_MODES = tuple(P.get(_T + "tx_modes"))             # S TX multibeam modes searched (step 3.1, C)
if not set(TX_MODES) <= set(rm.TX_MODES):
    raise ValueError(f"{P.path}: tool.optimizer.tx_modes {TX_MODES}: modes are {rm.TX_MODES}")
SIGBW_CAND = tuple(P.get(_T + "sig_bw_mhz"))
PRI_MIN_S = P.get(_T + "pri_min_s")                  # PRI of single-pulse and range-ambiguous candidates
RES_MAX_M_DEFAULT = P.get("tool.mission_defaults.res_max_m")   # range resolution requested if the sector gives none
RANGE_MIN_FRAC = P.get("tool.mission_defaults.range_min_frac") # sector range_min_km when absent, x range_km (step 2.1)
FA_PER_RR_DEFAULT = P.get("tool.mission_defaults.sector.fa_per_rr")   # false alarms per sector and revisit (2.3)
THETA_BIN_DEG = P.get(_T + "theta_bin_deg")
C = rm.C_MPS
SOLVE_CACHE_SIZE = P.get(_T + "solve_cache_size")    # memoised solve() ranges per process (~50 MB when full)
SPACING_AFTER_FREQ = P.get(_T + "spacing_after_frequency")   # A5 (25 October 2026)
FREQ_QUIET_CENTRES = P.get(_T + "freq_quiet_centres")        # A6 (25 October 2026); 0 = full two-pass search
SOLVE_BASE_CACHE_SIZE = P.get(_T + "solve_base_cache_size")   # memoised solve_base() parts (~2 KB each)
PARALLEL_MIN_SECTORS = P.get(_T + "parallel_min_sectors")   # below this, a sequential run (~0.2 s/sector) beats start-up
# 0 = automatic: ~physical cores; each worker holds a ~65 MB sphere raster
MAX_WORKERS = P.get(_T + "max_workers") or max(1, (os.cpu_count() or 2) // 2)
if os.environ.get("RADAR_MAX_WORKERS"):     # (the N3 runs several cases at once, each with its share of the CPUs;
    MAX_WORKERS = max(1, int(os.environ["RADAR_MAX_WORKERS"]))   # results identical whatever the pool, step 3.1 X3)
BIN_DEG = P.get(_T + "bin_deg")                      # scan-angle bins (in 1-deg bins) sharing one waveform
MAX_WF_PER_SECTOR = P.get(_T + "max_wf_per_sector")  # default cap on distinct waveforms per sector (sector key "max_wf_per_sector")
SHORT_TOL = P.get(_T + "short_tol")                  # positions-short-of-range fractions within it rank equal (sector key "short_tol")
SHORT_STRUCT_MIN = P.get(_T + "short_struct_min")    # SINC-d P1: least short share above it = short by structure
SHORT_RANK_BAND = P.get(_T + "short_rank_band")      # SINC-d D8: a volume short of range by structure, its plans
#                                                   within this of its least short share rank equal, then cost
ALPHAS = np.linspace(0.0, 1.0, P.get(_T + "n_alphas"))   # energy weight of the scalarised energy/time cost
SHORT_PENALTY = P.get(_T + "short_penalty")          # DP penalty per fraction of positions short of range (ranks range before cost)
SKY_ABOVE_BUDGET_ALERT_DB = P.get("tool.alerts.sky_above_budget_db")   # flag positions this far above the sky budget
RR_T0_RATIO = P.get("tool.alerts.rr_t0_ratio")       # flag a revisit below this x the target T0 (step 2.4, B4)
SURFACE_GUARD_KM = P.get("tool.mission_defaults.sector.surface_guard_km")   # step 3.1, P4 Q9 (sector key)
SURFACE_CLASS_STEP = P.get("tool.environment.surface_class_step_frac")     # step 3.1, P4 R2 (c2)
B_REF_MHZ = 1.0      # bandwidth of the tabulated clutter ratio: sigma_c is linear in the range cell c / 2B (exact)


# ----------------------------------------------------------------------------- S frequency grid (step 3.1, A)
def snap(x):
    """Costs rounded to TIE_REL_TOL (relative): equal costs computed through different paths compare equal, and the
    first candidate (simplest, by the order of the search space) wins the tie (E6)."""
    m, e = np.frexp(np.asarray(x, dtype=float))
    q = 2.0 ** max(1, int(round(-math.log2(TIE_REL_TOL))))
    out = np.ldexp(np.round(m * q) / q, e)
    return float(out) if np.ndim(out) == 0 else out


def exclusions_s(sec: dict) -> Tuple[Tuple[float, float], ...]:
    """The S spectrum the sector must not touch (GHz): sector key spectrum_exclusions_ghz, a copy of the mission's
    global "spectrum_exclusions_ghz"["S"] made by with_spectrum()."""
    return tuple((float(a), float(b)) for a, b in sec.get("spectrum_exclusions_ghz", ()))


def with_spectrum(mission: dict) -> dict:
    """The mission with its global S and Ku exclusions copied into every sector (sector-level functions see them):
    spectrum_exclusions_ghz (S) and ku_spectrum_exclusions_ghz (Ku, step 3.2 A6)."""
    ex = mission.get("global", {}).get("spectrum_exclusions_ghz") or {}
    s_ex, ku_ex = ex.get("S"), ex.get("Ku")
    if not s_ex and not ku_ex:
        return mission
    out = dict(mission)
    add = {}
    if s_ex:
        add["spectrum_exclusions_ghz"] = [list(x) for x in s_ex]
    if ku_ex:
        add["ku_spectrum_exclusions_ghz"] = [list(x) for x in ku_ex]
    out["sectors"] = [dict(s, **add) for s in mission.get("sectors", [])]
    return out


def signal_fits(f: float, bw_mhz: float, excl: Tuple[Tuple[float, float], ...], band=None) -> bool:
    """[f - B/2, f + B/2] inside the usable band (step 1.4 hard rule) and touching no exclusion (step 3.1, A2)."""
    band = band or rm.BAND_S
    lo, hi = f - bw_mhz / 2e3, f + bw_mhz / 2e3
    if lo < band.usable_lo_ghz - 1e-12 or hi > band.usable_hi_ghz + 1e-12:
        return False
    return all(hi <= a + 1e-12 or lo >= b - 1e-12 for a, b in excl)


def centre_grid(band=None) -> List[float]:
    """Every centre of the derived grid: usable_lo + k x step, up to usable_hi."""
    band = band or rm.BAND_S
    n = int(math.floor((band.usable_hi_ghz - band.usable_lo_ghz) / FREQ_STEP_GHZ + 1e-9))
    return [round(band.usable_lo_ghz + k * FREQ_STEP_GHZ, 9) for k in range(n + 1)]


def free_fragments(excl: Tuple[Tuple[float, float], ...], band=None) -> List[Tuple[float, float]]:
    band = band or rm.BAND_S
    out, lo = [], band.usable_lo_ghz
    for a, b in sorted(excl):
        if a > lo:
            out.append((lo, min(a, band.usable_hi_ghz)))
        lo = max(lo, b)
    if lo < band.usable_hi_ghz:
        out.append((lo, band.usable_hi_ghz))
    return [(a, b) for a, b in out if b > a]


def valid_centres(bw_min_mhz: float, excl) -> List[float]:
    """Centres where at least the narrowest signal of the search space fits."""
    return [f for f in centre_grid() if signal_fits(f, bw_min_mhz, excl)]


def coarse_centres(bw_min_mhz: float, excl) -> List[float]:
    """First pass (A5-A6): the valid centres on the coarse step, plus the valid centre nearest the middle of every
    free fragment."""
    valid = valid_centres(bw_min_mhz, excl)
    lo, k = rm.BAND_S.usable_lo_ghz, int(round(FREQ_COARSE_GHZ / FREQ_STEP_GHZ))
    out = {f for f in valid if int(round((f - lo) / FREQ_STEP_GHZ)) % k == 0}
    for a, b in free_fragments(excl):
        inside = [f for f in valid if a <= f <= b]
        if inside:
            out.add(min(inside, key=lambda f: (abs(f - (a + b) / 2.0), f)))
    return sorted(out)


def quiet_spectrum(sec: dict, sky: Optional[dict]) -> bool:
    """No S spectrum exclusion, no stand-off jammer in the sky, no self-protection jammer on the sector (A6)."""
    return not exclusions_s(sec) and not env.jammers(sky) and sec.get("jammer_type") is None


def quiet_centres(valid: List[float], n: int, band) -> List[float]:
    """n of the valid centres spread over the core band of `band` (the one nearest the middle of each of n equal
    parts), for a quiet spectrum (A6 / A8, 25 October 2026)."""
    if not valid:
        return []
    w = (band.core_hi_ghz - band.core_lo_ghz) / n
    return sorted({min(valid, key=lambda f: (abs(f - (band.core_lo_ghz + (k + 0.5) * w)), f)) for k in range(n)})


def fine_centres(f_best: float, bw_min_mhz: float, excl, done) -> List[float]:
    """Second pass: the valid centres within +/- FREQ_FINE_SPAN_GHZ of the best coarse one, not yet evaluated."""
    return [f for f in valid_centres(bw_min_mhz, excl)
            if abs(f - f_best) <= FREQ_FINE_SPAN_GHZ + 1e-9 and f not in done]


def validate_frequencies(sec: dict, excl) -> List[str]:
    """Forced centres (sector key freq_ghz_candidates, A9): in the S band, and at least one where a signal of the
    search space fits outside the exclusions."""
    fs = sec.get("freq_ghz_candidates")
    if fs is None:
        return []
    if not isinstance(fs, (list, tuple)) or not fs or not all(isinstance(f, (int, float)) for f in fs):
        return ["freq_ghz_candidates must be a list of frequencies (GHz)"]
    out = [f"freq_ghz_candidates: {f:g} GHz is outside the S band" for f in fs if not rm.BAND_S.contains(f)]
    if not out and not any(signal_fits(f, min(SIGBW_CAND), excl) for f in fs):
        out.append("freq_ghz_candidates: no signal of the search space fits at these frequencies (band edges or "
                   "spectrum exclusions)")
    return out


# ----------------------------------------------------------------------------- geometry
SECTOR_GEOMETRY_FIELDS = ("shape", "phi_min_deg", "phi_max_deg", "eps_min_deg", "eps_max_deg",
                          "phi0_deg", "eps0_deg", "radius_deg", "half_width_deg", "half_height_deg", "rot_deg",
                          "frame_m", "frame_eps_offset_deg", "_relief")
MASK_CACHE_SIZE = P.get(_T + "mask_cache_size")   # sector masks kept per sphere raster (the same sector is masked several times per run)


def relief_code(cells: np.ndarray) -> str:
    """The directions of a volume whose need another volume already meets (radar/plan/redundancy.relief, user 11 November
    2026), as the sector key "_relief": its raster's shape and its cells packed, compressed (any raster reads it)."""
    import base64
    import zlib
    c = np.asarray(cells, bool)
    return f"{c.shape[0]}x{c.shape[1]}:" + base64.b64encode(zlib.compress(np.packbits(c).tobytes(), 9)).decode()


def relief_grid(code: str, grow: int = 0) -> np.ndarray:
    """The (n_phi, n_eps) cells of relief_code(), grown by `grow` cells (phi wraps): the 3D gauge's smooth outline
    lies in the volume's edge cells, which the relief (cells whose centre is inside) does not always hold."""
    import base64
    import zlib
    shape, data = code.split(":", 1)
    n_phi, n_eps = (int(x) for x in shape.split("x"))
    bits = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(data)), np.uint8))[:n_phi * n_eps]
    c = bits.astype(bool).reshape(n_phi, n_eps)
    for _ in range(grow):
        g = c.copy()
        g |= np.roll(c, 1, axis=0) | np.roll(c, -1, axis=0)
        g[:, 1:] |= c[:, :-1]
        g[:, :-1] |= c[:, 1:]
        c = g
    return c


def relief_cells(code: str, phi: np.ndarray, eps: np.ndarray, grow: int = 0) -> np.ndarray:
    """The cells of relief_code() at the directions (phi, eps) of another raster (the nearest cell of its own)."""
    c = relief_grid(code, grow)
    n_phi, n_eps = c.shape
    i = np.clip((np.asarray(phi) % 360.0 / 360.0 * n_phi).astype(int), 0, n_phi - 1)
    j = np.clip(((np.asarray(eps) + 90.0) / 180.0 * n_eps).astype(int), 0, n_eps - 1)
    return c[i, j]


def sector_geometry_key(sec: dict) -> tuple:
    """Everything a sector's mask depends on (cache key of masks and 3D meshes)."""
    return tuple(sec.get(f) for f in SECTOR_GEOMETRY_FIELDS)


def face_frame(phi_deg: float) -> Tuple[Tuple[float, float, float], ...]:
    """(n, e_u, e_v) of the face at azimuth phi_deg, tilted by SECTOR_TILT_DEG toward +Z:
    direction d = u e_u + v e_v + w n."""
    t = math.radians(rm.SECTOR_TILT_DEG)
    c, s = math.cos(math.radians(phi_deg)), math.sin(math.radians(phi_deg))
    return ((math.cos(t) * c, math.cos(t) * s, math.sin(t)), (-s, c, 0.0),
            (-math.sin(t) * c, -math.sin(t) * s, math.cos(t)))


def face_of(dx: np.ndarray, dy: np.ndarray, dz: np.ndarray):
    """Owner face of unit directions (dx, dy, dz) of the ship frame (zone of minimal scan: boundaries = the
    az = +/-45 deg meridian planes, cut by the scan-limit cone; the face with the largest w wins): (owner int8, -1 =
    no face; w = cos(theta) of the owner, 0 when none; u, v in the owner's frame, NaN when none). One rule for the
    sphere raster below and for the directions of the global simulator (step 6.3, G3)."""
    dx, dy, dz = np.broadcast_arrays(*(np.asarray(a, float) for a in (dx, dy, dz)))
    t = math.radians(rm.SECTOR_TILT_DEG)
    sin_lim = math.sin(math.radians(rm.SECTOR_RADIUS_DEG))
    owner = np.full(dx.shape, -1, dtype=np.int8)
    w_own = np.zeros(dx.shape)
    u_own = np.full(dx.shape, np.nan)
    v_own = np.full(dx.shape, np.nan)
    for k, pk in enumerate(FACE_PHI):
        n, eu, ev = face_frame(pk)
        w = dx * n[0] + dy * n[1] + dz * n[2]
        u = dx * eu[0] + dy * eu[1]
        v = dx * ev[0] + dy * ev[1] + dz * ev[2]
        ok = (w > 0) & (np.abs(u) <= w * math.cos(t) - v * math.sin(t) + 1e-12) & \
             (np.sqrt(u * u + v * v) <= sin_lim) & (w > w_own)
        owner[ok] = k
        w_own[ok] = w[ok]
        u_own[ok] = u[ok]
        v_own[ok] = v[ok]
    return owner, w_own, u_own, v_own


class Sphere:
    """Raster of the direction sphere (phi, eps), cell-centred, with for each direction its owner face (zone of
    minimal scan: boundaries = the az = +/-45 deg meridian planes, cut by the scan-limit cone), w = cos(theta) and
    theta. The optimiser uses it at D_RES_DEG; the 3D views and the fast estimate use a coarser one
    (radar.rf.geometry.SphereGrid), so every part of the tool sees the same faces and sectors."""

    def __init__(self, eps_min: float = -90.0, eps_max: float = 90.0, res_deg: float = D_RES_DEG):
        self.n_phi, self.n_eps = int(round(360.0 / res_deg)), int(round(180.0 / res_deg))
        phi = (np.arange(self.n_phi) + 0.5) * (360.0 / self.n_phi)
        eps = -90.0 + (np.arange(self.n_eps) + 0.5) * (180.0 / self.n_eps)
        self.phi, self.eps = np.meshgrid(phi, eps, indexing="ij")
        self.d_omega = math.radians(360.0 / self.n_phi) * math.radians(180.0 / self.n_eps) * np.cos(np.radians(self.eps))
        p, e = np.radians(self.phi), np.radians(self.eps)
        self.owner, self.w, _, _ = face_of(np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e))
        self.theta = np.degrees(np.arccos(np.clip(self.w, 0.0, 1.0)))
        self.scan_zone = self.scanned(eps_min, eps_max)
        self.window = (eps_min, eps_max, res_deg)
        self._masks: Dict[tuple, np.ndarray] = {}

    def scanned(self, eps_min: float = -90.0, eps_max: float = 90.0) -> np.ndarray:
        """Directions owned by a face AND inside the mission eps window."""
        return (self.owner >= 0) & (self.eps >= eps_min) & (self.eps <= eps_max)

    def mask(self, sec: dict) -> np.ndarray:
        """Directions inside a watch sector (box or cap). Cached per sector geometry: read-only array."""
        key = sector_geometry_key(sec)
        m = self._masks.get(key)
        if m is None:
            if len(self._masks) >= MASK_CACHE_SIZE:
                self._masks.clear()
            m = self._mask(sec)
            if sec.get("_relief"):                    # the part another volume already serves (radar/plan/redundancy)
                m = m & ~relief_cells(sec["_relief"], self.phi, self.eps)
            self._masks[key] = m
            m.setflags(write=False)
        return m

    def _mask(self, sec: dict) -> np.ndarray:
        """Box or cap tested in the sector's own frame (step 3.0: the raster turned by frame_m, radar/rf/frames.py)."""
        phi, eps, eps_off = frames.sector_angles(sec, self.phi, self.eps)
        shape = sec.get("shape", "box")
        if shape == "cap":
            p0, e0, rad = math.radians(sec["phi0_deg"]), math.radians(sec["eps0_deg"]), sec["radius_deg"]
            p, e = np.radians(phi), np.radians(eps)
            cosang = np.sin(e) * math.sin(e0) + np.cos(e) * math.cos(e0) * np.cos(p - p0)
            return np.degrees(np.arccos(np.clip(cosang, -1, 1))) <= rad
        if shape == "rect":
            return rect_mask(sec, phi, eps)
        p1, p2 = sec["phi_min_deg"] % 360.0, sec["phi_max_deg"] % 360.0
        if sec["phi_max_deg"] - sec["phi_min_deg"] >= 360.0:
            mphi = np.ones(phi.shape, bool)
        elif p1 <= p2:
            mphi = (phi >= p1) & (phi <= p2)
        else:
            mphi = (phi >= p1) | (phi <= p2)
        return mphi & (eps >= sec["eps_min_deg"] + eps_off) & (eps <= sec["eps_max_deg"] + eps_off)


def rect_mask(sec: dict, phi: np.ndarray, eps: np.ndarray) -> np.ndarray:
    """A watched volume of shape "rect" (user, 10 November 2026: a patch of sky in real space, the same shape
    wherever it lies, no pole): its centre (phi0_deg, eps0_deg) in the sector's frame, half_width_deg across and
    half_height_deg up / down measured on the sky in the frame of its centre (X the centre, Y east, Z north, turned
    by rot_deg about the centre): a direction is in it when its azimuth from the centre's meridian and its elevation
    over the centre's great circle are within the half-openings. phi, eps: the directions in the sector's frame."""
    p0, e0 = math.radians(sec["phi0_deg"]), math.radians(sec["eps0_deg"])
    c = np.array([math.cos(e0) * math.cos(p0), math.cos(e0) * math.sin(p0), math.sin(e0)])
    east = np.array([-math.sin(p0), math.cos(p0), 0.0])
    north = np.cross(c, east)
    r = math.radians(float(sec.get("rot_deg", 0.0)))
    e1, n1 = math.cos(r) * east + math.sin(r) * north, -math.sin(r) * east + math.cos(r) * north
    p, e = np.radians(phi), np.radians(eps)
    d = np.stack([np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)], axis=-1)
    x, y, z = d @ c, d @ e1, d @ n1
    az = np.degrees(np.arctan2(y, x))
    el = np.degrees(np.arcsin(np.clip(z, -1.0, 1.0)))
    return (np.abs(az) <= float(sec["half_width_deg"])) & (np.abs(el) <= float(sec["half_height_deg"]))


def split_by_face(sph: "Sphere", sec_ship: dict, eps_min: float = -90.0, eps_max: float = 90.0) -> dict:
    """E2 (user, 10 November 2026): a watched volume (sec_ship: the sector resolved in the ship frame at the
    navigation's instant, radar/rf/frames.resolve_sector) split into the volumes the faces execute: {"faces": {k: share
    of the volume's solid angle that face k scans}, "hole": share no face scans (scan limits, eps window), "sr": the
    volume's solid angle}. The executed volumes change with the attitude, the watched one does not."""
    m = sph.mask(sec_ship)
    tot = float((sph.d_omega * m).sum())
    if tot <= 0.0:
        return {"faces": {}, "hole": 0.0, "sr": 0.0}
    scanned = sph.scanned(eps_min, eps_max)
    faces = {}
    for k in range(len(FACE_PHI)):
        share = float((sph.d_omega * (m & scanned & (sph.owner == k))).sum()) / tot
        if share > 0.0:
            faces[k] = share
    return {"faces": faces, "hole": max(0.0, 1.0 - sum(faces.values())), "sr": tot}


def grid_spacing(sec: dict) -> float:
    """Spacing of the search TX lattice (TX beamwidths) a sector is evaluated with (step 3.1, P5 E7): the internal key
    set by the optimiser while it tries rm.BEAM_SPACING_OPTIONS, else search_grid.beam_spacing_hpbw."""
    return float(sec.get("_grid_spacing", rm.BEAM_SPACING_HPBW))


def lattice_step_uv(f_ghz: float, spacing_hpbw: Optional[float] = None) -> float:
    """Spacing d of the search TX lattice in (u, v): spacing x HPBW_TX x lambda / D_env (as scanorder.sector_scan)."""
    return rm._spacing(spacing_hpbw) * rm._pattern(f_ghz).tx.hpbw * rm.lambda_m(f_ghz) / rm.ARRAY_ENVELOPE_M


# B1 (V6.53.4, user 8 December 2026): the plan counts its search positions on the real scan lattice (scanorder.lattice,
# mean over the N_SHIFTS frame shifts), the pointings the scan order and the RMPv2 engine really serve, instead of the
# analytic w dOmega / cell (optimistic by +1 to +29 % of search time on the test missions, RMPv2 spec 7.1). Counts
# cached per face, swept zone and lattice step (exact key, LRU, lattice_cache_size entries per process).
LATTICE_CACHE_SIZE = int(P.get(_T + "lattice_cache_size"))
_LATTICE_CACHE: "collections.OrderedDict[tuple, np.ndarray]" = collections.OrderedDict()
_LATTICE_PTS: "collections.OrderedDict[tuple, list]" = collections.OrderedDict()   # (RT-PERF: the points, no class)
LATTICE_STATS = {"calls": 0, "hits": 0, "build_s": 0.0}   # this process (RADAR_LATTICE_STATS=1 prints them after run)


def _face_lattice_counts(sph: Sphere, s: np.ndarray, k: int, d: float, nb: int, r_max: float,
                         cls: Optional[np.ndarray] = None, n_cls: int = 1) -> np.ndarray:
    """Pointings of the scan lattice of face k on the swept cells s, per class and 1-deg scan bin ([n_cls, nb], mean
    over the shifts), those beyond the scan limit brought back onto it (r_max = sin(limit), B1-f). cls: the class of
    every raster cell (-1: none, the point not counted); None: one class."""
    flat = np.flatnonzero(s)
    key = (sph.n_phi, sph.n_eps, k, d, nb, r_max, n_cls, hashlib.blake2b(flat.tobytes(), digest_size=16).digest(),
           None if cls is None else hashlib.blake2b(np.ascontiguousarray(cls.ravel()[flat]).tobytes(),
                                                    digest_size=16).digest())
    with _CACHE_LOCK:
        LATTICE_STATS["calls"] += 1
        hit = _LATTICE_CACHE.get(key)
        if hit is not None:
            _LATTICE_CACHE.move_to_end(key)
            LATTICE_STATS["hits"] += 1
            return hit.copy()
    t0 = time.perf_counter()
    from radar.plan import scanorder as so  # (scanorder imports this module)
    # (RT-PERF, 15 December 2026: the lattice's points and their scan bins depend on the swept cells only, not on the
    # classes; kept apart, a new class map (the clutter-blinded cells of a live update) only counts them again)
    gkey = key[:6] + (key[7],)
    with _CACHE_LOCK:
        geo = _LATTICE_PTS.get(gkey)
        if geo is not None:
            _LATTICE_PTS.move_to_end(gkey)
    if geo is None:
        n, eu, ev = face_frame(FACE_PHI[k])
        p, e = np.radians(sph.phi.ravel()[flat]), np.radians(sph.eps.ravel()[flat])
        dx, dy, dz = np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)
        us, vs = dx * eu[0] + dy * eu[1], dx * ev[0] + dy * ev[1] + dz * ev[2]     # (so.face_uv on the swept cells)
        every = np.ones(len(flat), dtype=bool)
        geo = []
        for sh in range(so.N_SHIFTS):
            pts, idx = so.lattice(every, us, vs, d, sh, r_max, cells=True)
            if not len(pts):
                continue
            geo.append((so.pointing_bins(so.pointing_theta_deg(pts), math.degrees(math.asin(r_max)), THETA_BIN_DEG,
                                         nb), flat[idx]))
        with _CACHE_LOCK:
            _LATTICE_PTS[gkey] = geo
            if len(_LATTICE_PTS) > LATTICE_CACHE_SIZE:
                _LATTICE_PTS.popitem(last=False)
    out = np.zeros((n_cls, nb))
    for b, cell in geo:
        c = np.zeros(len(b), dtype=int) if cls is None else cls.ravel()[cell].astype(int)
        ok = c >= 0
        np.add.at(out, (c[ok], b[ok]), 1.0 / so.N_SHIFTS)
    with _CACHE_LOCK:
        LATTICE_STATS["build_s"] += time.perf_counter() - t0
        _LATTICE_CACHE[key] = out
        if len(_LATTICE_CACHE) > LATTICE_CACHE_SIZE:
            _LATTICE_CACHE.popitem(last=False)
    return out.copy()


def _swept(sph: Sphere, m: np.ndarray, f_ghz: float, keep: Optional[np.ndarray]):
    """(cells swept by the scan: m & scan zone & theta <= scan limit, the blinded ones (keep <= 0.5, as the scan
    order) left out; unscanned fraction of m by solid angle, geometry only)."""
    lim = rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)
    tot_om = float((sph.d_omega * m).sum())
    sel = m & sph.scan_zone & (sph.theta <= lim)
    scanned_om = float((sph.d_omega * sel).sum())
    if keep is not None:
        sel = sel & (np.asarray(keep) > 0.5)
    return sel, ((1.0 - scanned_om / tot_om) if tot_om > 0 else 1.0)


def positions_table(sph: Sphere, m: np.ndarray, f_ghz: float, spacing_hpbw: Optional[float] = None,
                    keep: Optional[np.ndarray] = None) -> Tuple[Dict[int, np.ndarray], float]:
    """Beam positions per face and per 1-deg scan bin inside mask m: the pointings of the real scan lattice (B1,
    V6.53.4; mean over the frame shifts), the cells blinded by the sky (keep <= 0.5, sector_sky; none if keep is None)
    left out as the scan order does. Also the unscanned sector fraction (solid angle, geometry only)."""
    nb = int(math.ceil(rm.SECTOR_RADIUS_DEG / THETA_BIN_DEG)) + 1
    d = lattice_step_uv(f_ghz, spacing_hpbw)
    sel, unscanned = _swept(sph, m, f_ghz, keep)
    r_max = math.sin(math.radians(rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)))
    out = {k: np.zeros(nb) for k in range(4)}
    for k in range(4):
        s = sel & (sph.owner == k)
        if s.any():
            out[k] = _face_lattice_counts(sph, s, k, d, nb, r_max)[0]
    return out, unscanned


def positions_by_class(sph: Sphere, m: np.ndarray, cls: np.ndarray, n_cls: int, f_ghz: float,
                       spacing_hpbw: Optional[float] = None, keep: Optional[np.ndarray] = None) -> np.ndarray:
    """positions_table per requirement class ([4, n_cls, nb]): ONE lattice on the whole swept mask (not one per class:
    the edges between classes would be counted twice), each point taking the class of a raster cell of its occupancy
    square (cls = -1: not counted, as the analytic count left those cells out)."""
    nb = int(math.ceil(rm.SECTOR_RADIUS_DEG / THETA_BIN_DEG)) + 1
    d = lattice_step_uv(f_ghz, spacing_hpbw)
    sel, _ = _swept(sph, m, f_ghz, keep)
    r_max = math.sin(math.radians(rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)))
    out = np.zeros((4, n_cls, nb))
    for k in range(4):
        s = sel & (sph.owner == k)
        if s.any():
            out[k] = _face_lattice_counts(sph, s, k, d, nb, r_max, cls, n_cls)
    return out


# ----------------------------------------------------------------------------- sky noise (step 1.5)
_SKY_CACHE: Dict[tuple, Tuple[dict, np.ndarray]] = {}
_CACHE_LOCK = threading.RLock()   # the process caches below, shared by the plans run side by side in threads (5 December 2026)


def _env_key(sec: dict) -> tuple:
    """Sector values the environment terms depend on (range, target, resolution, speeds, surface guard)."""
    keys = ("range_km", "res_max_m", "v_close_min_mps", "v_close_max_mps", "surface_guard_km") + rm.SECTOR_TARGET_KEYS
    return tuple(sec.get(k) for k in keys)


def _environment(sec: dict, band_name: str, f_ghz: float, sll: float, dirs: np.ndarray, owners: np.ndarray,
                 thetas: np.ndarray, sky: Optional[dict]) -> Tuple[Dict[str, np.ndarray], np.ndarray, np.ndarray, dict]:
    """Environment terms at the evaluation directions (step 2.5, radar/rf/environment.py): rises in K (structure noise,
    stand-off jammers), the noise factor of the blockage (two-way) and of the surface clutter, the structure mask, and
    a summary (masked, shadowed and clutter-limited directions, main-lobe surfaces, limbs, ADC margin)."""
    parts, masked, f_block = _environment_fixed(band_name, f_ghz, sll, dirs, owners, sky)
    info, x = _environment_surfaces(sec, band_name, f_ghz, sll, dirs, owners, thetas, sky)
    f_clutter = env.clutter_noise_factor(x)
    return parts, f_block * f_clutter, masked, {**info, "x": x, "f_block": f_block}


def _environment_fixed(band_name: str, f_ghz: float, sll: float, dirs: np.ndarray, owners: np.ndarray,
                       sky: Optional[dict]) -> Tuple[Dict[str, np.ndarray], np.ndarray, np.ndarray]:
    """The volume-free part of _environment (RT-3, radar/rt/livesky.py): rises in K of the structure and the stand-off
    jammers, the structure mask and the blockage noise factor (two-way) at the evaluation directions."""
    jams = env.jammers(sky)
    parts: Dict[str, np.ndarray] = {"structure": np.zeros(len(dirs))}
    parts.update({f"jammer {j.id}": np.zeros(len(dirs)) for j in jams})
    block = np.zeros(len(dirs))
    for k in np.unique(owners):
        s = owners == k
        parts["structure"][s] = env.structure_rise_k(int(k), dirs[s], band_name, f_ghz, sll)
        block[s] = env.blockage(int(k), dirs[s], band_name)[0]
        for j, v in env.jammer_rise_k(jams, int(k), dirs[s], band_name, f_ghz, sll).items():
            parts[f"jammer {j}"][s] = v
    loss_pass = env.block_loss_db(block)
    masked = loss_pass > env.BLOCK_MASK_DB
    f_block = rm.db_to_lin(2.0 * loss_pass)
    return parts, masked, f_block


def _environment_surfaces(sec: dict, band_name: str, f_ghz: float, sll: float, dirs: np.ndarray, owners: np.ndarray,
                          thetas: np.ndarray, sky: Optional[dict]) -> Tuple[dict, np.ndarray]:
    """The surface part of _environment (it depends on the volume: range, target, resolution, speeds, guard): (summary
    with the S surface data "s_env", clutter-as-noise ratio x per direction)."""
    tgt = sector_target(sec)
    surf = env.surfaces(sky)
    if band_name == "S" and surf:                  # (RT-PERF P1': per direction, then assembled; the same values)
        return surface_info(sec, f_ghz, len(dirs), surface_dirs(sec, f_ghz, sll, dirs, owners, thetas, surf, tgt),
                            surf)
    r_km = float(sec["range_km"])
    if band_name == "S":
        bw = admissible_bw_min(sec)
    else:
        bw = min(P.get("tool.confirmation.ku_sig_bw_mhz"))
    dr_m = C / (2.0 * bw * 1e6)
    snr = rm.db_to_lin(detection.snr_req_db(1, tgt.swerling_case(f_ghz), rm.DETECT_PFA,
                                            float(sec.get("pd", rm.DETECT_PD))))
    x = np.zeros(len(dirs))
    info = {"surfaces": {}, "limbs": [], "main_lobe_surface": False, "adc_margin_db_min": None}
    hp = math.radians(rm.hpbw_deg(f_ghz))
    v_min, v_max = float(sec.get("v_close_min_mps", 0.0)), float(sec["v_close_max_mps"])
    s_env = _surface_env_s(sec, f_ghz, sll, dirs, owners, surf, tgt) if band_name == "S" else None
    for si, s_ in enumerate(surf):
        d = env.surface_distance_km(s_, dirs)
        in_disk = np.isfinite(d)
        # S: clutter per waveform (step 3.1, P4), out of the T_sys budget; the summary ratio is the full face's at the
        # pointing's requirement range, narrowest admissible band, one look; Ku: the step-2.5 noise factor
        rej = None if band_name == "S" else env.doppler_rejected(s_, v_min, v_max)
        xs = np.zeros(len(dirs))
        if band_name == "S":
            x_out = s_env["y"][None][si] * (B_REF_MHZ / bw) * snr
        elif not rej:
            for k in np.unique(owners):
                sel = owners == k
                xs[sel] = env.clutter_over_signal(s_, int(k), dirs[sel], band_name, f_ghz, sll, r_km, dr_m,
                                                  tgt.rcs_at(f_ghz)) * snr
        if band_name != "S":
            x_out = xs                                 # Ku: per look in radar/track/tracking.py (step 3.2 E3), out of the budget
        delta = np.arccos(np.clip(dirs @ np.array(s_.c), -1.0, 1.0))
        a = math.asin(min(s_.radius_km / s_.dist_km, 1.0))
        if np.any(np.abs(delta - a) < 2.0 * hp):
            info["limbs"].append(s_.id)
        if in_disk.any():
            info["main_lobe_surface"] = True
            adc = env.main_lobe_adc_margin_db(s_, dirs, thetas, f_ghz)
            m_ = float(np.min(adc))
            info["adc_margin_db_min"] = m_ if info["adc_margin_db_min"] is None else min(info["adc_margin_db_min"], m_)
        relevant = bool(in_disk.any()) or s_.d_min_km < r_km < s_.d_horizon_km    # main lobe or iso-range ring
        info["surfaces"][s_.id] = {"in_disk": in_disk, "shadowed": in_disk & (d < r_km), "distance_km": d,
                                   "doppler_rejected": (rej and relevant) if rej is not None else None,
                                   "relevant": relevant, "x": x_out}
    return {**info, "s_env": s_env}, x


def admissible_bw_min(sec: dict) -> float:
    """Narrowest S signal bandwidth meeting the sector's resolution (the widest of the space if none does)."""
    bws = [b for b in SIGBW_CAND if resolution_m(sec, b) <= sec.get("res_max_m", RES_MAX_M_DEFAULT) + 1e-9]
    return min(bws) if bws else max(SIGBW_CAND)


def surface_guard_km(sec: dict) -> float:
    """Guard in front of a surface (step 3.1, P4 Q9): sector key surface_guard_km, at least the coarsest admissible
    range resolution."""
    return max(float(sec.get("surface_guard_km", SURFACE_GUARD_KM)), resolution_m(sec, admissible_bw_min(sec)) / 1e3)


def tx_patterns() -> Tuple[Optional[str], ...]:
    """TX beams of the search space: the full face (None) and the partition sub-apertures (step 3.1, C)."""
    out = [None]
    for mode, b, cut in tx_variants():
        if mode == "partition":
            k = "quarter" if b == 4 else f"half_{cut}"
            if k not in out:
                out.append(k)
    return tuple(out)


def _surface_env_s(sec: dict, f_ghz: float, sll: float, dirs: np.ndarray, owners: np.ndarray, surf, tgt) -> Optional[dict]:
    """Surfaces seen by an S sector, per evaluation direction (step 3.1, P4): the requirement brought back to the
    surface, d - guard (Q9), rounded UP on SURFACE_CLASS_STEP x range_km (R2 c2: requirement classes; <= 0 = no
    volume), and the clutter ratio sigma_c / sigma_target of each surface at the class range, per TX beam of the search
    space (full face, sub-apertures, Q3), for a B_REF_MHZ range cell (linear in c / 2B)."""
    if not surf:
        return None
    r_req = float(sec["range_km"])
    guard = surface_guard_km(sec)
    r_eff = np.full(len(dirs), r_req)
    for s_ in surf:
        r_eff = np.minimum(r_eff, env.surface_distance_km(s_, dirs) - guard)
    step = SURFACE_CLASS_STEP * r_req
    no_volume = r_eff <= 0.0
    val = np.where(r_eff >= r_req, r_req, np.minimum(r_req, np.ceil(r_eff / step - 1e-9) * step))
    classes = np.array(sorted({round(float(v), 9) for v in val[~no_volume]}, reverse=True) or [r_req])
    k_idx = np.full(len(dirs), -1)
    for i, v in enumerate(classes):
        k_idx[(~no_volume) & (np.abs(val - v) < 1e-6)] = i
    dr_ref = C / (2.0 * B_REF_MHZ * 1e6)
    pats = tx_patterns()
    y = {p: np.zeros((len(surf), len(dirs))) for p in pats}
    for ki, rk in enumerate(classes):
        sel_k = k_idx == ki
        for si, s_ in enumerate(surf):
            if not s_.d_min_km < rk < s_.d_horizon_km:
                continue                                   # no iso-range ring at this range
            for face in np.unique(owners[sel_k]):
                sel = sel_k & (owners == face)
                for pt in pats:
                    y[pt][si, sel] = env.clutter_over_signal(s_, int(face), dirs[sel], "S", f_ghz, sll, float(rk),
                                                             dr_ref, tgt.rcs_at(f_ghz), tx_sub=pt)
    return {"classes": classes, "k_idx": k_idx, "no_volume": no_volume, "y": y, "surfaces": tuple(surf)}


SURFACE_DIR_KEYS = ("val", "no_volume", "d", "adc", "limb")   # (with "y": {TX beam: [surfaces, directions]})


def surface_dirs(sec: dict, f_ghz: float, sll: float, dirs: np.ndarray, owners: np.ndarray, thetas: np.ndarray, surf,
                 tgt) -> dict:
    """The S surface data of a sector at each evaluation direction (RT-PERF P1', 15 December 2026), each direction's
    values independent of the others: its requirement class value val (the class range of _surface_env_s, NaN where
    no_volume), no_volume, the clutter ratios y [TX beam][surface, direction] at its class range, the distance d to
    each surface (inf outside its disk), the main-lobe ADC margin adc and the limb flag of each surface. The surfaces'
    closing speeds are not used: the radar/rt/livesky layer keeps these values per direction while the surfaces'
    geometry stays adopted. surface_info() assembles _environment_surfaces' result from them."""
    se = _surface_env_s(sec, f_ghz, sll, dirs, owners, surf, tgt)
    k = se["k_idx"]
    val = np.where(k >= 0, se["classes"][np.maximum(k, 0)], np.nan)
    hp = math.radians(rm.hpbw_deg(f_ghz))
    d = np.array([env.surface_distance_km(s_, dirs) for s_ in surf]).reshape(len(surf), len(dirs))
    adc = np.array([env.main_lobe_adc_margin_db(s_, dirs, thetas, f_ghz) if np.isfinite(d[si]).any()
                    else np.full(len(dirs), np.inf) for si, s_ in enumerate(surf)]).reshape(len(surf), len(dirs))
    limb = np.zeros((len(surf), len(dirs)), dtype=bool)
    for si, s_ in enumerate(surf):
        delta = np.arccos(np.clip(dirs @ np.array(s_.c), -1.0, 1.0))
        limb[si] = np.abs(delta - math.asin(min(s_.radius_km / s_.dist_km, 1.0))) < 2.0 * hp
    return {"val": val, "no_volume": se["no_volume"], "y": se["y"], "d": d, "adc": adc, "limb": limb}


def surface_info(sec: dict, f_ghz: float, n: int, per: dict, surf) -> Tuple[dict, np.ndarray]:
    """_environment_surfaces' S result (summary with "s_env", clutter-as-noise ratio x: 0 in S) from the per-direction
    values of surface_dirs (RT-PERF P1'): the requirement classes and their index as _surface_env_s, the surfaces (with
    their closing speeds, for the Doppler of the columns) from surf."""
    tgt = sector_target(sec)
    r_req = float(sec["range_km"])
    bw = admissible_bw_min(sec)
    snr = rm.db_to_lin(detection.snr_req_db(1, tgt.swerling_case(f_ghz), rm.DETECT_PFA,
                                            float(sec.get("pd", rm.DETECT_PD))))
    no_volume, val = per["no_volume"], per["val"]
    classes = np.array(sorted({round(float(v), 9) for v in val[~no_volume]}, reverse=True) or [r_req])
    k_idx = np.full(n, -1)
    for i, v in enumerate(classes):
        k_idx[(~no_volume) & (np.abs(val - v) < 1e-6)] = i
    s_env = {"classes": classes, "k_idx": k_idx, "no_volume": no_volume, "y": per["y"], "surfaces": tuple(surf)}
    info = {"surfaces": {}, "limbs": [], "main_lobe_surface": False, "adc_margin_db_min": None}
    for si, s_ in enumerate(surf):
        d = per["d"][si]
        in_disk = np.isfinite(d)
        if per["limb"][si].any():
            info["limbs"].append(s_.id)
        if in_disk.any():
            info["main_lobe_surface"] = True
            m_ = float(np.min(per["adc"][si]))
            info["adc_margin_db_min"] = m_ if info["adc_margin_db_min"] is None else min(info["adc_margin_db_min"], m_)
        relevant = bool(in_disk.any()) or s_.d_min_km < r_req < s_.d_horizon_km
        info["surfaces"][s_.id] = {"in_disk": in_disk, "shadowed": in_disk & (d < r_req), "distance_km": d,
                                   "doppler_rejected": None, "relevant": relevant,
                                   "x": per["y"][None][si] * (B_REF_MHZ / bw) * snr}
    return {**info, "s_env": s_env}, np.zeros(n)


def sector_sky(sec: dict, sph: Sphere, m: np.ndarray, f_ghz: float, band_name: str, sky: Optional[dict]) -> Tuple[dict, np.ndarray]:
    """_sky_and_env() without the S surface data (below)."""
    return _sky_and_env(sec, sph, m, f_ghz, band_name, sky)[0]


def _sky_and_env(sec: dict, sph: Sphere, m: np.ndarray, f_ghz: float, band_name: str,
                 sky: Optional[dict]) -> Tuple[Tuple[dict, np.ndarray], Optional[dict]]:
    """T_sys over the sector's scanned positions at f in a band (radar/rf/sky.py): (summary, scanned share of each raster
    cell: 0 blinded, 1 scanned; step 3.1, P5: the refined cells are shared, point by point).
    T_sys is evaluated every sky.EVAL_STEP_HPBW TX beamwidths (blocks of raster cells share the value of their block
    centre), weighted by the position density w dOmega; the budget is the (1 - short_tol) position quantile of the
    positions not blinded. Step 2.5: the environment (radar/rf/environment.py) adds the structure noise and the stand-off
    jammers to the rise, and the blockage and surface clutter as noise factors (an effective T_sys: the range scales as
    its fourth root as for the sky); positions masked by the structure are removed with the blinded ones. Cached per
    process (sky, sector geometry and environment values, raster, frequency, band, RX option)."""
    pgr.check_cancel()                              # (a Cancel seen inside a volume's calculation, user 11 December 2026)
    sll, tol = rx_sll_db(sec), sec.get("short_tol", SHORT_TOL)
    key = _sky_cache_key(sec, sph, f_ghz, band_name, sky)
    with _CACHE_LOCK:                      # (the result and its surface data read together: a clearing by another
        hit = _SKY_CACHE.get(key)          # thread cannot separate them)
        if hit is not None:
            return hit, _S_ENV.get(key)
    band = rm.BANDS[band_name]
    s_env = None
    sky_obj = skym.parse(sky)
    sel = m & sph.scan_zone & (sph.theta <= band.scan_limit_deg(f_ghz))
    ii, jj = np.nonzero(sel)
    keep = np.ones(sph.phi.shape)
    if ii.size == 0:
        res = ({"band": band_name, "t_sys_cold_k": band.t_sys_k, "t_sys_budget_k": band.t_sys_k, "rise_db": 0.0,
                "blinded_pct": 0.0, "blinded_by": [], "above_budget_pct": 0.0, "worst_rise_db": 0.0,
                "galactic": sky_obj.galactic, "blind_rise_db": skym.BLIND_RISE_DB, **_EMPTY_ENV}, keep)
    else:
        stride = max(1, int(round(skym.EVAL_STEP_HPBW * rm.hpbw_deg(f_ghz) / (360.0 / sph.n_phi))))
        ri = np.minimum(ii // stride * stride + stride // 2, sph.n_phi - 1)
        rj = np.minimum(jj // stride * stride + stride // 2, sph.n_eps - 1)
        own = sph.owner[ii, jj].astype(np.int64)
        fine = _refine_cells(sky_obj, sky, band, band_name, f_ghz, sll, sph, ii, jj, ri, rj, own)
        ri, rj = np.where(fine, ii, ri), np.where(fine, jj, rj)            # step 3.1, P5: each cell near hot sources
        uk, inv = np.unique((ri * sph.n_eps + rj) * 4 + own, return_inverse=True)
        cell, r_own = uk // 4, uk % 4
        dirs = skym.unit(sph.phi.flat[cell], sph.eps.flat[cell])
        rise, parts = skym.rise_k(sky_obj, band_name, f_ghz, sll, [face_frame(p) for p in FACE_PHI], dirs, r_own)
        e_parts, factor, masked, info = _environment(sec, band_name, f_ghz, sll, dirs, r_own, sph.theta.flat[cell], sky)
        parts.update(e_parts)
        rise = rise + sum(e_parts.values())
        t_base = rm.t_sys_with_rise(band, rise)
        with np.errstate(invalid="ignore"):
            parts["blockage"] = t_base * (info["f_block"] - 1.0)
            parts["clutter"] = np.where(np.isfinite(factor), t_base * (factor - info["f_block"]), np.inf)
        cell_parts = {k: v[inv] for k, v in parts.items()}
        t_sys = (t_base * factor)[inv]
        weights = (sph.w * sph.d_omega)[ii, jj]
        mk = masked[inv]
        split = fine & ~mk if REFINE_SUB > 1 else np.zeros(len(ii), dtype=bool)
        n2, ne = REFINE_SUB * REFINE_SUB, int((~split).sum())
        x_t, x_w = np.where(mk, 0.0, t_sys)[~split], np.where(mk, 0.0, weights)[~split]
        x_parts = {k: v[~split] for k, v in cell_parts.items()}
        if split.any():
            # step 3.1, P5 (option 3): a refined cell is split into SUB x SUB points of equal weight, each blinded or
            # not on its own noise rise (sky, structure, stand-off jammers) and entering the budget quantile on its
            # own, the blockage and clutter factors staying those of its centre; the cell is scanned for the share left
            sub_rise, sub_parts = _subsampled_rise(sky_obj, sky, band_name, f_ghz, sll, sph, ii[split], jj[split],
                                                   own[split])
            f_c, fb_c = np.repeat(factor[inv][split], n2), np.repeat(info["f_block"][inv][split], n2)
            tb_c = rm.t_sys_with_rise(band, sub_rise)
            with np.errstate(invalid="ignore"):
                sub_parts["blockage"] = tb_c * (fb_c - 1.0)
                sub_parts["clutter"] = np.where(np.isfinite(f_c), tb_c * (f_c - fb_c), np.inf)
            x_t = np.concatenate([x_t, tb_c * f_c])
            x_w = np.concatenate([x_w, np.repeat(weights[split], n2) / n2])
            x_parts = {k: np.concatenate([v, sub_parts[k]]) for k, v in x_parts.items()}
        summary, xb = skym.summarise(band, x_t, x_w, x_parts, tol, sky_obj)
        frac = np.zeros(len(ii))                       # blinded share of each scanned cell
        frac[~split] = xb[:ne]
        if split.any():
            frac[split] = xb[ne:].reshape(-1, n2).mean(axis=1)
        w_all = float(weights.sum())
        summary.update(_env_summary(info, inv, mk, weights, w_all, cell_parts["structure"], band, sec))
        frac[mk] = 1.0
        se = info.get("s_env")
        if se is not None:                             # step 3.1, P4: no volume in front of a surface (Q9)
            nv = se["no_volume"][inv] & (frac < 1.0)
            summary["no_volume_pct"] = 100.0 * float((weights * (1.0 - frac))[nv].sum()) / w_all if w_all > 0 else 0.0
            frac[nv] = 1.0
            s_env = {**se, "ii": ii, "jj": jj, "inv": inv, "w": weights, "theta": sph.theta[ii, jj],
                     "keep": 1.0 - frac, "w_all": w_all}
        keep[ii, jj] = 1.0 - frac
        res = (summary, keep)
    keep.setflags(write=False)
    env_out = s_env if (band_name == "S" and ii.size and s_env is not None) else None
    with _CACHE_LOCK:
        if len(_SKY_CACHE) >= MASK_CACHE_SIZE:
            _SKY_CACHE.clear()
            _S_ENV.clear()
        _SKY_CACHE[key] = res
        if env_out is not None:
            _S_ENV[key] = env_out          # after the clearing, so the two caches always hold the same keys
    return res, env_out


_S_ENV: Dict[tuple, dict] = {}
REFINE_RISE_DB = P.get("tool.sky.refine_rise_db")            # step 3.1, P5 (D5)
REFINE_RADIUS_HPBW = P.get("tool.sky.refine_radius_hpbw")    # step 3.1, P5 (D6)
REFINE_SUB = P.get("tool.sky.refine_subsamples")             # step 3.1, P5 (option 3): points per side of a refined cell


# ----------------------------------------------------------------------------- keep mask without the sky rise
# Quick win 1 of Realtime_pointing_model.md (user, 13 December 2026): the scan order (radar/plan/scanorder.sector_scan)
# needs only the "keep" share of each raster cell (0 blinded / masked / no volume, 1 scanned), not the sky summary. On
# TEST_MOON_RV_ATTACK 95 % of the ~20 s of a scan-order rebuild was the full sky rise (the Moon, 42 deg in radius, refines a large
# area into 8 x 8 sub-points) for a mask that blinds nothing. sector_keep() gives the SAME keep array as
# sector_sky()[1] while computing the rise only where a cell could be blinded:
#   - a cell is blinded when its T_sys exceeds t0 x BLIND_RISE_DB (10 dB: a rise of ~1300 K at S). Each body's rise is
#     bounded from above by geometry alone: rise = tb x norm x sum_j g(rho_ij) wt_j over the body's disk samples j
#     (radar/rf/sky.body_rise_k), so rise <= tb x norm x (sum_j wt_j) x max{g(rho) : rho >= rho_min}, rho_min the
#     (u, v) distance of the beam to the body's disk (triangle inequality on the projected samples), widened by the
#     distance to the cell's evaluation block centre and to its 8 x 8 sub-points; a large body also adds its whole
#     near-zone integral. The Moon's bound is ~240 K anywhere, the Sun's falls below the threshold a few beamwidths
#     away: only cells near the Sun (or heavily blocked) are computed, the rest is "not blinded" exactly;
#   - the structure noise and the galaxy are bounded by their maxima (table maxima, the galactic centre);
#   - masked by the structure / no volume in front of a surface are table look-ups, computed exactly at the cell's
#     evaluation direction (its block centre, or the cell itself when refined; the refinement test is redone exactly
#     only for the cells where the two differ);
#   - every cell that the bounds cannot settle goes through the same formulas as _sky_and_env (same functions, same
#     order of the additions), so the result is identical, not approximate.
# Fallbacks to sector_sky (exact by definition): stand-off jammers in the sky (their rise is not bounded here) and the
# LIGHT body reuse (lever a) switched on (a reused rise belongs to a body up to 0.5 deg away from the one bounded).
_KEEP_CACHE: Dict[tuple, np.ndarray] = {}
_BOUND_SLACK = 1.0 + 1e-6          # relative slack on every bound (rounding of the sums it stands for)


def _g_envelope(prof) -> Tuple[np.ndarray, np.ndarray]:
    """Suffix maxima of the near profile (per near point) and of the far table (per far bin): max g over rho >= r."""
    near_s = np.maximum.accumulate(np.asarray(prof.near, dtype=float)[::-1])[::-1]
    far_s = np.maximum.accumulate(np.asarray(prof.far, dtype=float)[::-1])[::-1]
    return near_s, far_s


def _g_max_beyond(prof, env_: Tuple[np.ndarray, np.ndarray], r: np.ndarray, with_near: bool) -> np.ndarray:
    """Upper bound of g(rho) over rho >= r as _disk_sum evaluates it: the near profile (linear between its points, so
    bounded by the points from floor(r / R_STEP) on) up to R_MAX when with_near, the far table beyond R_MAX."""
    from radar.rf import antenna
    near_s, far_s = env_
    r = np.maximum(np.asarray(r, dtype=float), 0.0)
    i_far = np.minimum((np.maximum(r, antenna.R_MAX) / antenna.FAR_PROFILE_STEP).astype(int), len(far_s) - 1)
    out = far_s[i_far]
    if with_near:
        i_near = np.minimum((r / antenna.R_STEP).astype(int), len(near_s) - 1)
        out = np.where(r <= antenna.R_MAX, np.maximum(out, near_s[i_near]), out)
    return out


def _body_rise_bound(body, band_name: str, f_ghz: float, sll: float, k: int, dirs: np.ndarray,
                     widen_rad: float) -> np.ndarray:
    """Upper bound (K) of skym.body_rise_k(body, ...) for the RX beams of face k at every direction within widen_rad
    of dirs (module note above sector_keep)."""
    prof = skym._profile(band_name, float(sll))
    k_lam = rm.ARRAY_ENVELOPE_M / rm.lambda_m(f_ghz)
    tb = body.tb_k[skym.BAND_ORDER.index(band_name)]
    if tb <= 0.0:
        return np.zeros(len(dirs))
    n, eu, ev = (np.asarray(x, dtype=float) for x in face_frame(FACE_PHI[k]))
    small = body.radius_rad * k_lam <= skym.SMALL_BODY_LAM_D
    s, dom = skym._disk_samples(body, k_lam, 2.0 * skym.NEAR_R_STEP if small else skym.RING_LAM_D)
    ws = s @ n
    front = ws > 0.0
    base = 0.0 if small else prof.near_full        # a large body: its near zone, at most the whole of it
    if not front.any():
        return np.full(len(dirs), tb * prof.norm * base * _BOUND_SLACK)
    us, vs = s[front] @ eu, s[front] @ ev
    w_sum = float((ws[front] * dom[front]).sum()) * k_lam ** 2
    uc, vc = float(us.mean()), float(vs.mean())
    r_disk = float(np.hypot(us - uc, vs - vc).max())
    d_uv = np.hypot(dirs @ eu - uc, dirs @ ev - vc)
    rho_lo = (d_uv - r_disk - widen_rad) * k_lam
    g_hi = _g_max_beyond(prof, _g_envelope(prof), rho_lo, small)
    return tb * prof.norm * (base + w_sum * g_hi) * _BOUND_SLACK


def sector_keep(sec: dict, sph: Sphere, m: np.ndarray, f_ghz: float, band_name: str, sky: Optional[dict]) -> np.ndarray:
    """The keep share of each raster cell of sector_sky (0 blinded / masked / no volume, 1 scanned, a refined cell the
    share of its sub-points left), identical to sector_sky(...)[1], without the full sky rise (module note above).
    Cached per process with sector_sky's key; a sector_sky result already cached is taken as is."""
    pgr.check_cancel()
    key = _sky_cache_key(sec, sph, f_ghz, band_name, sky)
    with _CACHE_LOCK:
        hit = _SKY_CACHE.get(key)
        if hit is not None:
            return hit[1]
        got = _KEEP_CACHE.get(key)
        if got is not None:
            return got
    if env.jammers(sky) or skym._BODY_REUSE["t"] is not None:
        return sector_sky(sec, sph, m, f_ghz, band_name, sky)[1]
    keep = np.ones(sph.phi.shape)
    band = rm.BANDS[band_name]
    sel = m & sph.scan_zone & (sph.theta <= band.scan_limit_deg(f_ghz))
    ii, jj = np.nonzero(sel)
    if ii.size:
        keep[ii, jj] = 1.0 - _keep_frac(sec, sph, f_ghz, band_name, sky, ii, jj)
    keep.setflags(write=False)
    with _CACHE_LOCK:
        if len(_KEEP_CACHE) >= MASK_CACHE_SIZE:
            _KEEP_CACHE.clear()
        _KEEP_CACHE[key] = keep
    return keep


def _keep_frac(sec: dict, sph: Sphere, f_ghz: float, band_name: str, sky: Optional[dict], ii: np.ndarray,
               jj: np.ndarray) -> np.ndarray:
    """Blinded / masked share of each scanned cell (ii, jj), as _sky_and_env's frac (sector_keep)."""
    band = rm.BANDS[band_name]
    sky_obj = skym.parse(sky)
    sll = rx_sll_db(sec)
    t0 = band.t_sys_k
    thr = t0 * rm.db_to_lin(skym.BLIND_RISE_DB)
    n_eps = sph.n_eps
    stride = max(1, int(round(skym.EVAL_STEP_HPBW * rm.hpbw_deg(f_ghz) / (360.0 / sph.n_phi))))
    ri = np.minimum(ii // stride * stride + stride // 2, sph.n_phi - 1)
    rj = np.minimum(jj // stride * stride + stride // 2, sph.n_eps - 1)
    own = sph.owner[ii, jj].astype(np.int64)
    d_cell = skym.unit(sph.phi[ii, jj], sph.eps[ii, jj])
    d_blk = skym.unit(sph.phi.flat[ri * n_eps + rj], sph.eps.flat[ri * n_eps + rj])
    n = len(ii)

    # masked by the structure, blockage factor and no volume at a set of directions (per owner face, as _environment
    # and _surface_env_s: table look-ups and distances, exact)
    surf = env.surfaces(sky) if band_name == "S" else ()
    guard = surface_guard_km(sec) if surf else 0.0
    r_req = float(sec["range_km"])

    def env_at(d: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        block = np.zeros(len(d))
        for k in np.unique(own):
            s_ = own == k
            block[s_] = env.blockage(int(k), d[s_], band_name)[0]
        loss = env.block_loss_db(block)
        nv = np.zeros(len(d), dtype=bool)
        if surf:
            r_eff = np.full(len(d), r_req)
            for s_ in surf:
                r_eff = np.minimum(r_eff, env.surface_distance_km(s_, d) - guard)
            nv = r_eff <= 0.0
        return loss > env.BLOCK_MASK_DB, rm.db_to_lin(2.0 * loss), nv

    mk_c, fb_c, nv_c = env_at(d_cell)
    mk_b, fb_b, nv_b = env_at(d_blk)

    # upper bound of the noise rise at every direction the cell can be evaluated at (its block centre, itself, its
    # sub-points): the bodies by geometry, the structure and the galaxy by their maxima
    dphi, deps = math.radians(360.0 / sph.n_phi), math.radians(180.0 / sph.n_eps)
    widen = math.hypot((stride + 0.5) * dphi, (stride + 0.5) * deps)
    prof = skym._profile(band_name, float(sll))
    gal_hi = (skym.GAL_T_CENTRE_K - skym.GAL_T_HIGH_K) * (f_ghz / skym.GAL_REF_GHZ) ** -skym.GAL_INDEX
    rise_hi = np.full(n, gal_hi * _BOUND_SLACK)
    tabs = env.tables()
    for k in np.unique(own):
        s_ = own == k
        st_hi = (float((tabs[f"f_{k}"] * tabs[f"epst_{band_name}_{k}"]).max()) * prof.norm * prof.near_full
                 + float(env._far_structure_table(int(k), band_name, float(f_ghz), float(sll)).max()))
        rise_hi[s_] += st_hi * _BOUND_SLACK
        for b in sky_obj.bodies:
            rise_hi[s_] += _body_rise_bound(b, band_name, f_ghz, sll, int(k), d_cell[s_], widen)

    frac = np.full(n, -1.0)                         # -1 = not settled yet
    bad_c, bad_b = mk_c | nv_c, mk_b | nv_b
    t_hi_c = rm.t_sys_with_rise(band, rise_hi) * fb_c
    t_hi_b = rm.t_sys_with_rise(band, rise_hi) * fb_b
    frac[bad_c & bad_b] = 1.0                       # masked / no volume wherever it is evaluated
    frac[~bad_c & ~bad_b & (t_hi_c <= thr) & (t_hi_b <= thr)] = 0.0    # scanned wherever it is evaluated
    todo = np.flatnonzero(frac < 0.0)
    if todo.size == 0:
        return frac

    # the cells left: refined or not, exactly as _refine_cells (geometric part on the cell, hot part = the sky rise of
    # its block centre above REFINE_RISE_DB)
    rad = math.radians(REFINE_RADIUS_HPBW * rm.hpbw_deg(f_ghz))
    fine = np.zeros(todo.size, dtype=bool)
    if sky_obj.bodies:
        d = d_cell[todo]
        for b in sky_obj.bodies:
            delta = np.arccos(np.clip(d @ np.array(b.c), -1.0, 1.0))
            fine |= (delta < b.radius_rad + rad) if b.radius_rad <= rad else (np.abs(delta - b.radius_rad) < rad)
        frames_ = [face_frame(p) for p in FACE_PHI]
        rest = np.flatnonzero(~fine)
        if rest.size:
            t_ = todo[rest]
            uk, inv = np.unique((ri[t_] * n_eps + rj[t_]) * 4 + own[t_], return_inverse=True)
            cell = uk // 4
            rise_b, _ = skym.rise_k(sky_obj, band_name, f_ghz, sll, frames_,
                                    skym.unit(sph.phi.flat[cell], sph.eps.flat[cell]), uk % 4)
            hot = rm.t_sys_with_rise(band, rise_b) > t0 * rm.db_to_lin(REFINE_RISE_DB)
            fine[rest] = hot[np.ravel(inv)]
    mk = np.where(fine, mk_c[todo], mk_b[todo])
    nv = np.where(fine, nv_c[todo], nv_b[todo])
    fac = np.where(fine, fb_c[todo], fb_b[todo])
    f_todo = np.full(todo.size, -1.0)
    f_todo[mk | nv] = 1.0
    t_hi = rm.t_sys_with_rise(band, rise_hi[todo]) * fac
    f_todo[~(mk | nv) & (t_hi <= thr)] = 0.0
    split = fine & ~mk if REFINE_SUB > 1 else np.zeros(todo.size, dtype=bool)
    # exact T_sys at the evaluation direction (cells not refined, or refined without sub-points): the sky rise, then
    # the structure (no jammers here), the same additions as _sky_and_env
    one = np.flatnonzero((f_todo < 0.0) & ~split)
    if one.size:
        t_ = todo[one]
        e_ri = np.where(fine[one], ii[t_], ri[t_])
        e_rj = np.where(fine[one], jj[t_], rj[t_])
        uk, inv = np.unique((e_ri * n_eps + e_rj) * 4 + own[t_], return_inverse=True)
        cell, r_own = uk // 4, uk % 4
        dirs = skym.unit(sph.phi.flat[cell], sph.eps.flat[cell])
        rise, _ = skym.rise_k(sky_obj, band_name, f_ghz, sll, [face_frame(p) for p in FACE_PHI], dirs, r_own)
        st = np.zeros(len(dirs))
        for k in np.unique(r_own):
            s_ = r_own == k
            st[s_] = env.structure_rise_k(int(k), dirs[s_], band_name, f_ghz, sll)
        rise = rise + sum({"structure": st}.values())
        t_sys = _t_sys_cells(band, rise, np.ravel(inv), fac[one])
        f_todo[one] = (t_sys > thr).astype(float)
    # refined cells with sub-points: each point blinded or not on its own rise, the blockage factor of the cell
    two = np.flatnonzero((f_todo < 0.0) & split)
    if two.size:
        t_ = todo[two]
        n2 = REFINE_SUB * REFINE_SUB
        sub_rise, _ = _subsampled_rise(sky_obj, sky, band_name, f_ghz, sll, sph, ii[t_], jj[t_], own[t_])
        x = rm.t_sys_with_rise(band, sub_rise) * np.repeat(fac[two], n2)
        f_todo[two] = (x > thr).reshape(-1, n2).mean(axis=1)
    frac[todo] = f_todo
    return frac


def _t_sys_cells(band, rise: np.ndarray, inv: np.ndarray, fac_cells: np.ndarray) -> np.ndarray:
    """T_sys of each cell: the rise of its evaluation direction (inv) times the cell's own factor. In _sky_and_env the
    factor belongs to the evaluation direction (t_sys = (t_base x factor)[inv]); here every cell left carries the
    factor of that same direction (fac_cells), so t_base[inv] x fac_cells is the same product."""
    return rm.t_sys_with_rise(band, rise)[inv] * fac_cells



def _subsampled_rise(sky_obj, sky: Optional[dict], band_name: str, f_ghz: float, sll: float, sph: Sphere,
                     ii: np.ndarray, jj: np.ndarray, own: np.ndarray) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """Noise rise (K) at REFINE_SUB x REFINE_SUB points spread uniformly inside each raster cell, cell after cell: sky
    (bodies, galaxy), structure and stand-off jammers, with their parts (step 3.1, P5). Returns (rise, parts)."""
    n = REFINE_SUB
    off = (np.arange(n) + 0.5) / n - 0.5
    dphi, deps = 360.0 / sph.n_phi, 180.0 / sph.n_eps
    a, b = np.meshgrid(off, off, indexing="ij")
    ph = (sph.phi[ii, jj][:, None] + a.ravel()[None, :] * dphi).ravel()
    ep = (sph.eps[ii, jj][:, None] + b.ravel()[None, :] * deps).ravel()
    ow = np.repeat(own, n * n)
    dirs = skym.unit(ph, ep)
    rise, parts = skym.rise_k(sky_obj, band_name, f_ghz, sll, [face_frame(p_) for p_ in FACE_PHI], dirs, ow)
    jams = env.jammers(sky)
    st = np.zeros(len(dirs))
    jp = {f"jammer {j.id}": np.zeros(len(dirs)) for j in jams}
    for k in np.unique(ow):
        sel = ow == k
        st[sel] = env.structure_rise_k(int(k), dirs[sel], band_name, f_ghz, sll)
        for jid, v in env.jammer_rise_k(jams, int(k), dirs[sel], band_name, f_ghz, sll).items():
            jp[f"jammer {jid}"][sel] = v
    parts = dict(parts, structure=st, **jp)
    rise = rise + st + sum(jp.values())
    return rise, parts


def _refine_cells(sky_obj, sky: Optional[dict], band, band_name: str, f_ghz: float, sll: float, sph: Sphere,
                  ii: np.ndarray, jj: np.ndarray, ri: np.ndarray, rj: np.ndarray, own: np.ndarray) -> np.ndarray:
    """Raster cells of a sector evaluated one by one instead of at their block centre (step 3.1, P5, S1-S3): the cells
    of a block whose sky rise exceeds REFINE_RISE_DB, and the cells within REFINE_RADIUS_HPBW TX beamwidths of a
    stand-off jammer, of the centre of a small body (radius up to that distance) or of the limb of a large one (the
    rise varies there faster than the block step). Exact at the raster resolution."""
    fine = np.zeros(len(ii), dtype=bool)
    jams = env.jammers(sky)
    if not sky_obj.bodies and not jams:
        return fine
    rad = math.radians(REFINE_RADIUS_HPBW * rm.hpbw_deg(f_ghz))
    d = skym.unit(sph.phi[ii, jj], sph.eps[ii, jj])
    for b in sky_obj.bodies:
        delta = np.arccos(np.clip(d @ np.array(b.c), -1.0, 1.0))
        fine |= (delta < b.radius_rad + rad) if b.radius_rad <= rad else (np.abs(delta - b.radius_rad) < rad)
    for j in jams:
        fine |= np.arccos(np.clip(d @ np.array(j.c), -1.0, 1.0)) < rad
    if sky_obj.bodies:
        uk, inv = np.unique((ri * sph.n_eps + rj) * 4 + own, return_inverse=True)
        cell = uk // 4
        rise, _ = skym.rise_k(sky_obj, band_name, f_ghz, sll, [face_frame(p) for p in FACE_PHI],
                              skym.unit(sph.phi.flat[cell], sph.eps.flat[cell]), uk % 4)
        hot = rm.t_sys_with_rise(band, rise) > band.t_sys_k * rm.db_to_lin(REFINE_RISE_DB)
        fine |= hot[np.ravel(inv)]
    return fine


def _sky_cache_key(sec: dict, sph: Sphere, f_ghz: float, band_name: str, sky: Optional[dict]) -> tuple:
    sll, tol = rx_sll_db(sec), sec.get("short_tol", SHORT_TOL)
    return (skym.sky_key(sky), sector_geometry_key(sec), _env_key(sec), sph.window, f_ghz, band_name, sll, tol)


def sector_env_s(sec: dict, sph: Sphere, m: np.ndarray, f_ghz: float, sky: Optional[dict]) -> Optional[dict]:
    """The S surface data of a sector at f (step 3.1, P4), None without surfaces: per raster cell of the scanned
    sector (ii, jj, weights, theta, blinded by the sky / structure / no volume) and per evaluation direction (inv):
    requirement class, clutter ratios per TX beam and surface."""
    return _sky_and_env(sec, sph, m, f_ghz, "S", sky)[1]


_EMPTY_ENV = {"masked_by_structure_pct": 0.0, "structure_rise_k_max": 0.0, "surfaces": {}, "limbs": [],
              "main_lobe_surface": False, "adc_margin_db_min": None, "clutter_limited_pct": 0.0}


def _env_summary(info: dict, inv: np.ndarray, masked: np.ndarray, weights: np.ndarray, w_all: float,
                 structure_k: np.ndarray, band: "rm.BandConfig", sec: dict) -> dict:
    """Environment part of a sector sky summary (step 2.5)."""
    pct = lambda sel: 100.0 * float(weights[sel].sum()) / w_all if w_all > 0 else 0.0   # noqa: E731
    out = {"masked_by_structure_pct": pct(masked),
           "structure_rise_k_max": float(structure_k[~masked].max()) if (~masked).any() else 0.0,
           "clutter_limited_pct": pct(~masked & (info["x"][inv] >= 1.0)),
           "main_lobe_surface": info["main_lobe_surface"], "limbs": info["limbs"],
           "adc_margin_db_min": info["adc_margin_db_min"], "surfaces": {}}
    for sid, s in info["surfaces"].items():
        if not s["relevant"]:
            continue
        d = s["distance_km"][inv]
        sh = s["shadowed"][inv] & ~masked
        out["surfaces"][sid] = {"in_main_lobe_pct": pct(s["in_disk"][inv] & ~masked), "shadowed_pct": pct(sh),
                                "min_distance_km": float(d[sh].min()) if sh.any() else None,
                                "doppler_rejected": s["doppler_rejected"],
                                # (C/S) x SNR_req: 0 dB and above = clutter-limited (no power reaches the target)
                                "clutter_ratio_max_db": (rm.lin_to_db(float(s["x"].max()))
                                                         if float(s["x"].max()) > 0 else None)}
    return out


def search_positions(sec: dict, sph: Sphere, m: np.ndarray, f_ghz: float, sky: Optional[dict]):
    """Search positions per face and scan bin, the unscanned fraction (geometry: scan limit, eps window), the S sky
    summary and the range factor of the sky noise, (T_sys cold / T_sys budget)^(1/4). Blinded positions are not
    scanned (removed from the positions, reported in the summary)."""
    pos, unscanned = positions_table(sph, m, f_ghz, grid_spacing(sec))
    summary, keep = sector_sky(sec, sph, m, f_ghz, "S", sky)
    if (keep[m] < 1.0).any():
        pos, _ = positions_table(sph, m, f_ghz, grid_spacing(sec), keep)
    t_b = summary["t_sys_budget_k"]
    factor = (summary["t_sys_cold_k"] / t_b) ** 0.25 if t_b else 1.0
    return pos, unscanned, summary, factor


# ----------------------------------------------------------------------------- optimiser
def make_wf(name, tau, n, pri, bw, b, integ, staggered=False, agility=0.0, mode=None, cut=None, window=None):
    return rm.Waveform(name=name, role="SEARCH", band="S", tau_s=tau, n=n, pri_s=pri, sig_bw_mhz=bw,
                       b_tx=b, integration=integ, staggered=staggered, agility_mhz=agility, tx_mode=mode, tx_cut=cut,
                       doppler_window_db=window)


def doppler_windows(sec: dict, sky: Optional[dict]) -> Tuple[float, ...]:
    """Taylor Doppler weightings offered to the sector's coherent trains (step 3.1, P4 Q5): only where a surface whose
    scenario gives its closing speed and spread can clutter the sector (nearer than its range); elsewhere a weighting
    only costs its loss."""
    r = float(sec.get("range_km", 0.0))
    if any(s_.closing_mps is not None and s_.spread_mps is not None and s_.d_min_km < r for s_ in env.surfaces(sky)):
        return rm.DOPPLER_WINDOW_OPTIONS_DB
    return ()


def tx_label(w: dict) -> str:
    """Short label of the TX mode of a waveform dict: 1, SUPx4, PARTx2h, PARTx4, TDMx2."""
    m = w.get("tx_mode", "single")
    if m == "single":
        return "1"
    return {"superposition": "SUP", "partition": "PART", "tdm": "TDM"}[m] + f"x{w['b_tx']}" + (w.get("tx_cut") or "")


def tx_variants() -> List[Tuple[str, int, Optional[str]]]:
    """(mode, beams, cut) of the S TX multibeam space (step 3.1, C): one beam, the superposition's beams, the
    partition's (both cuts of the halves unless they are the same beam, radar_model.partition_cuts)."""
    out = []
    for mode in TX_MODES:
        if mode == "single":
            out.append(("single", 1, None))
        elif mode == "superposition":
            out.extend(("superposition", b, None) for b in rm.MB_SUP_LOSS_DB)
        elif mode == "partition":
            for b in rm.MB_PART_BEAMS:
                out.extend(("partition", b, c) for c in (rm.partition_cuts() if b == 2 else (None,)))
        else:
            out.extend(("tdm", b, None) for b in rm.MB_TDM_BEAMS)
    return out


def agility_for(sec: dict, n: int, bw_mhz: float) -> float:
    """Excursion of the agile variant of a noncoherent train (step 3.1, B7-B8): enough for n independent draws,
    (n - 1) c / 2L (L = Target.decorr_length_m), within the usable band minus the signal, on the grid step; 0 if not even 2 draws fit."""
    if n < 2 or ("rcs_m2" not in sec and "target_type" not in sec):
        return 0.0                                     # no target given (partial sector): no agile variant
    tgt = sector_target(sec)
    length = tgt.decorr_length_m()                     # frontal depth of a frontal class (step 5.7, B8)
    if length <= 0:
        return 0.0
    dfc = rm.C_MPS / (2.0 * length) / 1e6
    width = (rm.BAND_S.usable_hi_ghz - rm.BAND_S.usable_lo_ghz) * 1e3 - bw_mhz
    step = FREQ_STEP_GHZ * 1e3
    a = math.floor(min((n - 1) * dfc, width) / step + 1e-9) * step
    return a if a >= dfc - 1e-9 else 0.0


def range_min_km(sec: dict) -> float:
    """Shortest range of interest of a sector (step 2.1, C1): key "range_min_km", else RANGE_MIN_FRAC x range_km.
    A waveform whose blind range c (tau + limiter recovery) / 2 exceeds it is not playable for the sector."""
    return float(sec.get("range_min_km", RANGE_MIN_FRAC * sec["range_km"]))


def resolution_m(sec: dict, sig_bw_mhz: float) -> float:
    """Physical range resolution of a signal for this sector (its range sidelobe level, step 2.1, A7)."""
    return rm.range_resolution_m(sig_bw_mhz, rm.range_psl_db(rx_sll_db(sec)))


_LAWS: Dict[tuple, int] = {}                   # look laws of the process (interned: the parts cache holds their id)
_LAW_LIST: List[tuple] = []


def _law_id(law: tuple) -> int:
    with _CACHE_LOCK:
        i = _LAWS.get(law)
        if i is None:
            i = _LAWS[law] = len(_LAW_LIST)
            _LAW_LIST.append(law)
        return i


@functools.lru_cache(maxsize=SOLVE_CACHE_SIZE)
def _parts_cached(w, f: float, theta: float, tgt, rx_sll_db: float, v_span_mps: Optional[float] = None,
                  pfa: Optional[float] = None, cum: Optional[Tuple[float, float, float]] = None,
                  spj: Optional[float] = None, spacing: Optional[float] = None,
                  pointing: Optional[Tuple[str, float]] = None, pd: Optional[float] = None) -> Optional[tuple]:
    """(range against the noise, burn-through range of a self-protection jammer, required SNR of a look with the
    position losses (dB, the axis of its Pd curve), total loss, look-law id), keyed on everything the range depends on
    (Waveform and Target are frozen dataclasses; the target name is set to a constant by range_at). The model's
    module constants are assumed fixed for the life of the process."""
    b = _base_cached(w, f, theta, tgt, rx_sll_db, v_span_mps)
    if b is None:
        return None
    try:
        k = rm.solve_look(b, None, pfa, cum, spj, spacing, pointing, pd)
    except ValueError:
        return None
    return (k.r_noise_km, k.r_bt_km, k.snr_db + k.losses["positions"], k.l_tot,
            _law_id((b.n_blocks, b.fl, k.pfa, tuple(k.pos_l), tuple(k.pos_w))))


@functools.lru_cache(maxsize=SOLVE_BASE_CACHE_SIZE)
def _base_cached(w, f: float, theta: float, tgt, rx_sll_db: float, v_span_mps: Optional[float]):
    """rm.solve_base of a candidate (None: not playable), shared by the lattice spacings, Pfas and requirement
    classes of one frequency (step 3.2, Q6 E1): with solve_look, the same operations in the same order as solve()
    (bit-identical, tested), without its diagnostics."""
    try:
        return rm.solve_base(w, f, theta, tgt, rx_sll_db, v_span_mps)
    except ValueError:
        return None


def rx_sll_db(sec: dict) -> float:
    """RX peak sidelobe level of a sector (mission key "rx_sll_db", default option when absent)."""
    return float(sec.get("rx_sll_db", rm.RX_SLL_DEFAULT_DB))


def velocity_span_mps(sec: dict) -> float:
    """Velocity span the velocity bank of a sector covers (step 2.2, B4): v_close_max - v_close_min."""
    return float(sec["v_close_max_mps"] - sec.get("v_close_min_mps", 0.0))


def range_at(w, f, theta, tgt, rx_sll: Optional[float] = None, v_span: Optional[float] = None,
             pfa: Optional[float] = None, cum: Optional[Tuple[float, float, float]] = None,
             spacing: Optional[float] = None):
    """Range of a candidate (None: not playable). A phase-only superposition differs from its one-beam twin only by
    the power per beam (P / B) and its table loss, so its range is the twin's x (1 / (B L))^(1/4): the radar
    equation, exact, without a solve() of its own (step 3.1, C)."""
    p = parts_at(w, f, theta, tgt, rx_sll, v_span, pfa, cum, None, spacing)
    return None if p is None else p[0]


def parts_at(w, f, theta, tgt, rx_sll: Optional[float] = None, v_span: Optional[float] = None,
             pfa: Optional[float] = None, cum: Optional[Tuple[float, float, float]] = None, spj: Optional[float] = None,
             spacing: Optional[float] = None, pointing: Optional[Tuple[str, float]] = None, pd: Optional[float] = None):
    """_parts_cached of a candidate; a superposition from its one-beam twin, exactly: the noise range x (1 / (B L))^(1/4),
    the burn-through range x (1 / (B L))^(1/2) (it goes as the square root of the power per beam over the losses)."""
    if w.tx_mode == "superposition":
        p = parts_at(dataclasses.replace(w, b_tx=1, tx_mode="single"), f, theta, tgt, rx_sll, v_span, pfa, cum, spj,
                     spacing, pointing, pd)
        if p is None:
            return None
        k = 1.0 / (w.b_tx * rm.db_to_lin(rm.multibeam_tx_loss_db(w)))
        return (p[0] * k ** 0.25, p[1] * k ** 0.5, p[2], p[3] + rm.multibeam_tx_loss_db(w), p[4])
    return _parts_cached(w, f, theta, tgt if tgt.name == "cache" else dataclasses.replace(tgt, name="cache"),
                         rm.RX_SLL_DEFAULT_DB if rx_sll is None else float(rx_sll), v_span, pfa, cum, spj,
                         None if spacing is None else float(spacing), pointing, pd)


GOPT_MAX_ITER = int(P.get("tool.global_opt.max_iterations"))
CONFIRM_REPLANS = int(P.get("tool.global_opt.confirm_replans"))     # pass R3c: exact re-plannings at rho x R
CONFIRM_TOL = float(P.get("tool.display.utilisation_tol"))                                                 # pass R3c: level within this of 1 (margin.TOL)
if CONFIRM_REPLANS < 0:
    raise ValueError(f"{P.path}: tool.global_opt.confirm_replans must be >= 0")
GOPT_ALTERNATIVES = int(P.get("tool.global_opt.alternatives"))
FT_ENTRIES_MAX = int(P.get("compute.flight_table_entries_max"))      # step 5.2 (P5)
FT_BYTES = float(P.get("compute.flight_table_bytes_per_entry"))


def fa_per_rr(sec: dict) -> float:
    """False alarms tolerated per revisit for a sector (step 2.3, fa_mode 'fa_rate'): its fa_per_rr, or (step 5.1) its
    rate per second fa_rate_per_s x its revisit, else the file's default."""
    if sec.get("fa_rate_per_s") is not None:
        return float(sec["fa_rate_per_s"]) * float(sec["rr_target_s"])
    return float(sec.get("fa_per_rr", FA_PER_RR_DEFAULT))


def search_criterion(sec: dict) -> tuple:
    """(v_close_max, revisit, requirement range) of the cumulative search criterion of a sector (step 2.3), plus its
    own cumulative Pd when the sector sets "pd" (step 5.1) and the probability that an echo is eclipsed whole by the
    common transmit slots (coupling "_eclipse_rho", return on 3.2 / 5.2 from step 5.4); read by
    radar_model.solve_look."""
    c = (float(sec["v_close_max_mps"]), float(sec["rr_target_s"]), float(sec["range_km"]))
    pd = float(sec["pd"]) if sec.get("pd") is not None else None
    rho = float(sec.get("_eclipse_rho", 0.0))
    if sec.get("_popup_n"):                     # a target that appears (frames.popup_resolve, 13 November 2026):
        return c + (pd, round(rho, 6), int(sec["_popup_n"]))   # N looks at the same range (rm.solve_look)
    if rho > 0.0:
        return c + (pd, round(rho, 6))
    return c + (pd,) if pd is not None else c


def cells_per_position(sec: dict, w, f: float) -> float:
    """Independent cells a search position of this waveform tests (step 2.2, E1-E5)."""
    d = _processing_dict(w, sec, f)
    angle = rm.rx_beams_per_position(f, rx_sll_db(sec), grid_spacing(sec)) * rm.RX_BEAM_SPACING_HPBW ** 2
    return rm.independent_cells(range_min_km(sec), sec["range_km"], w.sig_bw_mhz, d["pulses_per_block"],
                                d["velocity_hypotheses"] * d["acceleration_hypotheses"], angle)


def candidate_pfas(sec: dict, cands: List, f: float, positions: float) -> List[float]:
    """Pfa per cell of each candidate (step 2.3): the sector's tolerated false alarms over its positions and the
    candidate's cells ('fa_rate'), or detection.pfa ('pfa_cell'); rounded to 6 digits for the range cache. The cells
    do not depend on the TX mode (positions x cells per position is the same for a partition's larger cell), so they
    are computed once per pulse train."""
    memo: Dict[tuple, float] = {}
    out = []
    for w in cands:
        k = (w.tau_s, w.n, w.pri_s, w.sig_bw_mhz, w.integration, w.agility_mhz, w.staggered)
        if k not in memo:
            memo[k] = float(f"{rm.search_pfa(fa_per_rr(sec), positions, cells_per_position(sec, w, f)):.6g}")
        out.append(memo[k])
    return out


def candidate_waveforms(sec: dict, sky: Optional[dict] = None) -> List:
    """Search-space enumeration. Step 2.1: signal bandwidths meeting the sector's PHYSICAL resolution (else the
    widest, flagged), pulses whose blind range fits under range_min_km, trains with an unambiguous PRI >= 2 R / c +
    tau + recovery (no self-eclipsing), or, if the sector allows it, range-ambiguous staggered trains (PRI_MIN_S,
    mean eclipsing loss in solve())."""
    r_want = sec["range_km"]
    res_max = sec.get("res_max_m", RES_MAX_M_DEFAULT)
    bws = [b for b in SIGBW_CAND if resolution_m(sec, b) <= res_max + 1e-9] or [max(SIGBW_CAND)]
    variants = tx_variants()
    if rules.sector_on(sec):                 # rule-based planner P2: the narrowest bandwidth, the TX modes of the rule
        if rules.NARROWEST_BW:
            bws = [min(bws)]
        variants = [v for v in variants if v[0] in rules.TX_MODES]
    r_min = range_min_km(sec)
    wins = doppler_windows(sec, sky)
    n_cand, tau_cand = N_CAND, TAU_CAND
    if rules.sector_light(sec):              # LIGHT planner lever 2 (spec 8.6): the constructed catalogue
        bws = bws[:rules.LIGHT_BANDWIDTHS]
        variants = [v for v in variants if v[0] == "single"
                    or (v[0] == "partition" and v[1] == rules.LIGHT_PARTITION_BEAMS)]
        wins = ()
        n_cand = rules.LIGHT_N
        fit = [t for t in TAU_CAND if rm.blind_range_km(rm.BAND_S, t) <= r_min + 1e-9]
        if fit:                              # per ratio, the longest pulse at or under ratio x the longest allowed
            tau_cand = tuple(sorted({max((t for t in fit if t <= r * fit[-1] * (1.0 + 1e-9)), default=fit[0])
                                     for r in rules.LIGHT_PULSE_RATIOS}))
    out = []
    for integ in ("COHERENT", "NONCOHERENT"):
        for mode, b, cut in variants:
            for bw in bws:
                for n in n_cand:
                    for tau in tau_cand:
                        blk = tau * (b if mode == "tdm" else 1)        # TRM pulse (time multiplex: B tau)
                        if rm.blind_range_km(rm.BAND_S, blk) > r_min + 1e-9:
                            continue
                        pri_unamb = rm.unambiguous_pri_s(rm.BAND_S, r_want, blk)
                        pri = max(blk, PRI_MIN_S) if (n == 1 or sec.get("allow_ambiguous")) else max(blk, pri_unamb)
                        stag = n > 1 and pri < pri_unamb
                        agile = agility_for(sec, n, bw) if integ == "NONCOHERENT" else 0.0
                        for ag in ((0.0, agile) if agile > 0 else (0.0,)):
                            for win in ((None,) + wins if integ == "COHERENT" and n > 1 else (None,)):
                                try:
                                    w = make_wf("c", tau, n, pri, bw, b, integ, staggered=stag, agility=ag,
                                                mode=mode, cut=cut, window=win)
                                except ValueError:
                                    continue
                                out.append(w)
    return out


class PositionCosts:
    """Cost of one position of the full-face lattice for every candidate, as a function of the pulse scale s ("no
    excess energy", step 3.1 C): the pulse is cut to s tau (floored at PULSE_TB_MIN / B), PAs saturated, PAE of the
    shortened pulse exact; vectorised form of radar_model.search_position_costs."""

    def __init__(self, cands: List):
        b = rm.BANDS[cands[0].band] if cands else rm.BAND_S      # S search, or the Ku looks (step 3.2)
        self.tau = np.array([w.tau_s for w in cands])
        self.n = np.array([w.n for w in cands], dtype=float)
        self.pri = np.array([w.pri_s for w in cands])
        self.trains = np.array([w.trains_per_dwell for w in cands], dtype=float)
        self.share = self.trains / np.array([rm.cells_per_dwell(w) for w in cands])
        self.floor = np.minimum(1.0, rm.PULSE_TB_MIN / (np.array([w.sig_bw_mhz for w in cands]) * 1e6) / self.tau)
        self.train = self.n > 1
        self._b = b
        self.extra_e = np.zeros(len(cands))         # step 5.2: J per position added (confirming its false alarms)
        # everything the cost function depends on: candidates with equal keys have the same cost at the same s
        self.keys = np.stack([self.tau, self.n, self.pri, self.trains, self.share, self.floor, self.extra_e], axis=1)

    def subset(self, idx: np.ndarray) -> "PositionCosts":
        """The costs of the candidates idx only, in that order."""
        out = object.__new__(PositionCosts)
        for k in ("tau", "n", "pri", "trains", "share", "floor", "train", "keys", "extra_e"):
            setattr(out, k, getattr(self, k)[idx])
        out._b = self._b
        return out

    def with_extra(self, extra_e: np.ndarray) -> "PositionCosts":
        """A copy with an extra electrical energy per position for each candidate (step 5.2, point 1)."""
        out = self.subset(np.arange(len(self.tau)))
        out.extra_e = np.asarray(extra_e, dtype=float)
        out.keys = np.concatenate([out.keys[:, :-1], out.extra_e[:, None]], axis=1)
        return out

    def __call__(self, s, idx=None):
        """(electrical J, s of TX time, effective scale, PAE) at scale s; s has the candidates on its first axis
        (all of them, or the rows idx)."""
        sl = slice(None) if idx is None else idx
        shp = (-1,) + (1,) * (np.ndim(s) - 1)
        tau, n, pri = self.tau[sl].reshape(shp), self.n[sl].reshape(shp), self.pri[sl].reshape(shp)
        trains, share = self.trains[sl].reshape(shp), self.share[sl].reshape(shp)
        s_eff = np.maximum(np.minimum(s, 1.0), self.floor[sl].reshape(shp))
        block = tau * s_eff * trains
        d = np.where(self.train[sl].reshape(shp), block / pri, rm.PAE_DUTY_REF)
        b = self._b
        eta = b.pae_sat * block / (block + b.pae_t_edge_s) * np.minimum(1.0, 1.0 - b.pae_duty_slope * (d - rm.PAE_DUTY_REF))
        t = n * tau * s_eff * share
        return b.p_pk_total_w * t / eta + self.extra_e[sl].reshape(shp), t, s_eff, eta


def prune_dominated(r: np.ndarray, keys: np.ndarray) -> np.ndarray:
    """Indices of the candidates kept (step 3.1, E9, exact): among candidates with the same cost function of the pulse
    scale (PositionCosts.keys), one whose range is lower or equal in every bin (unplayable = lowest) than another's is
    removed; of identical rows the first (simplest) is kept. The scale (r_want / r)^4 and so the energy and time
    (increasing with the scale), the admissibility and the short positions can only be better for the one kept, so
    the optimum is unchanged."""
    rr_ = np.where(np.isnan(r), -np.inf, r)
    keep = np.ones(len(r), dtype=bool)
    _, grp = np.unique(keys[:, :-1], axis=0, return_inverse=True)   # all but the floor of the scale (last column)
    grp = np.ravel(grp)
    for g in np.unique(grp):
        idx = np.flatnonzero(grp == g)
        if len(idx) < 2:
            continue
        x = rr_[idx]
        fl = keys[idx, -1]
        # j dominates i if its range is >= everywhere and its scale floor <= (cost max(s, floor), increasing in s)
        ge = (x[None, :, :] >= x[:, None, :]).all(axis=2) & (fl[None, :] <= fl[:, None])   # ge[i, j]
        gt = (x[None, :, :] > x[:, None, :]).any(axis=2) | (fl[None, :] < fl[:, None])
        earlier = np.arange(len(idx))[None, :] < np.arange(len(idx))[:, None]
        dom = ge & (gt | earlier)
        np.fill_diagonal(dom, False)
        keep[idx[dom.any(axis=1)]] = False
    return np.flatnonzero(keep)


def _theta_centres(f: float, nb: int) -> np.ndarray:
    """Evaluation angle of each 1-deg scan bin: its centre, clamped to the scan limit at f."""
    lim = rm.band_for_frequency(f).scan_limit_deg(f)
    return np.minimum((np.arange(nb) + 0.5) * THETA_BIN_DEG, min(lim, rm.SECTOR_RADIUS_DEG))


@functools.lru_cache(maxsize=64)
def _scan_factor(f: float, nb: int) -> Optional[np.ndarray]:
    """h(f, theta_i) = R(theta_i) / R(0) at the 1-deg bin centres. In the model the scan angle only enters the range
    through the array gain and the scan loss, so h does not depend on the waveform (nor on the RX weighting), and one solve() per candidate (at
    theta = 0) gives its range in every bin. Checked here on two dissimilar waveforms; None if a model change ever
    breaks the property (callers then solve() every bin)."""
    th = _theta_centres(f, nb)
    tgt = rm.Target("ref", 1.0, 1, 5000.0)
    hs = []
    for w in (make_wf("ref1", 50e-6, 1, 1e-3, 1.0, 1, "NONCOHERENT"), make_wf("ref2", 400e-6, 12, 4e-3, 0.5, 4, "COHERENT")):
        try:
            r0 = rm.solve(w, f, 0.0, tgt).range_km
            hs.append(np.array([rm.solve(w, f, float(t), tgt).range_km / r0 for t in th]))
        except ValueError:                             # e.g. a frequency at the band edge: no signal fits there
            return None
    return hs[0] if np.allclose(hs[0], hs[1], rtol=1e-9, atol=0.0) else None


def _range_matrix(cands: List, f: float, tgt, nb: int, rx_sll: float, v_span: Optional[float] = None,
                  pfas: Optional[List[float]] = None, cum: Optional[Tuple[float, float, float]] = None,
                  spj: Optional[float] = None, spacing: Optional[float] = None) -> np.ndarray:
    """ranges[c, i] (km, full peak power) of candidate c in 1-deg bin i; NaN where the waveform is not playable."""
    rn, rbt, _, _ = _range_parts(cands, f, tgt, nb, rx_sll, v_span, pfas, cum, spj, spacing)
    return rm.jammed_range_km(rn, rbt)


@functools.lru_cache(maxsize=64)
def _bt_scan_factor(f: float, nb: int) -> np.ndarray:
    """R_bt(theta_i) / R_bt(0) of a self-protection jammer: R_bt^2 goes as G_tx / L, and L changes with the scan only
    by the active mismatch (two passes), the same for every waveform (exact)."""
    th = _theta_centres(f, nb)
    g = np.array([rm.gain_lin(1.0, f, float(t)) for t in th]) / rm.gain_lin(1.0, f, 0.0)
    mm = np.array([2.0 * rm.active_mismatch(f, float(t))["loss_db_per_pass"] for t in th])
    return np.sqrt(g * 10.0 ** (-(mm - 2.0 * rm.active_mismatch(f, 0.0)["loss_db_per_pass"]) / 10.0))


def _range_parts(cands: List, f: float, tgt, nb: int, rx_sll: float, v_span: Optional[float] = None,
                 pfas: Optional[List[float]] = None, cum: Optional[Tuple[float, float, float]] = None,
                 spj: Optional[float] = None, spacing: Optional[float] = None):
    """Per candidate and 1-deg bin: range against the noise and burn-through range (km, NaN where not playable), and
    per candidate the required SNR of a look with its position losses (dB) and its look-law id (-1: not playable)."""
    rn = np.full((len(cands), nb), np.nan)
    rbt = np.full((len(cands), nb), np.inf)
    sdb = np.full(len(cands), np.nan)
    law = np.full(len(cands), -1)
    h = _scan_factor(f, nb)
    hb = _bt_scan_factor(f, nb)
    th = _theta_centres(f, nb)
    for j, w in enumerate(cands):
        pfa = None if pfas is None else pfas[j]
        if h is not None:
            p = parts_at(w, f, 0.0, tgt, rx_sll, v_span, pfa, cum, spj, spacing)
            if p is not None:
                rn[j], rbt[j], sdb[j], law[j] = p[0] * h, p[1] * hb, p[2], p[4]
        else:
            for i, t in enumerate(th):
                p = parts_at(w, f, float(t), tgt, rx_sll, v_span, pfa, cum, spj, spacing)
                if p is not None:
                    rn[j, i], rbt[j, i], sdb[j], law[j] = p[0], p[1], p[2], p[4]
    return rn, rbt, sdb, law


# ----------------------------------------------------------------------------- environment per waveform (step 3.1, P4)
def _curves(law_ids: np.ndarray) -> np.ndarray:
    """Pd of one look vs its SNR with the position losses (detection.SNR_GRID_DB) of each look law, one row per id."""
    ids = sorted({int(i) for i in np.ravel(law_ids) if i >= 0})
    out = np.zeros((max(ids, default=-1) + 1, len(detection.SNR_GRID_DB)))
    for i in ids:
        n, fl, pfa, pl, pw = _LAW_LIST[i]
        out[i] = detection.mean_curve(n, fl, pfa, pl, pw)
    return out


_G0, _GS = float(detection.SNR_GRID_DB[0]), float(detection.SNR_GRID_DB[1] - detection.SNR_GRID_DB[0])


def _pd_at(curves: np.ndarray, rows: np.ndarray, snr_db: np.ndarray) -> np.ndarray:
    """Pd of the curves rows at snr_db (same shapes broadcast), linear between grid points, flat beyond the ends."""
    n = curves.shape[1]
    x = np.clip((snr_db - _G0) / _GS, 0.0, n - 1.000001)
    i = x.astype(int)
    fr = x - i
    flat = curves.ravel()
    k = rows * n + i
    return flat.take(k) * (1.0 - fr) + flat.take(k + 1) * fr


def _mean_pd_clutter(curves, rows, sdb, a, lg):
    """Pd of a look averaged over the target velocities (axis -1 of a), at the SNR sdb + 10 lg (lg = log10 of the
    SNR increase G) against noise + clutter: S / (N + C) with C / N = a x S / N (P4 Q7 b, R1 b1)."""
    s_lin = 10.0 ** ((sdb + 10.0 * lg)[..., None] / 10.0)
    eff = 10.0 * np.log10(s_lin / (1.0 + a * s_lin))
    return _pd_at(curves, rows[..., None], eff).mean(axis=-1)


def _clutter_gain(curves, rows, sdb, pstar, a, iters: int = 36) -> np.ndarray:
    """SNR increase G (>= 1) restoring the look's Pd pstar against the clutter, per entry (bisection on log10 G in
    [0, 30], vectorised, 36 steps: 4e-10 on log10 G, 1e-10 relative on the range, below tie_rel_tol); inf where no
    power restores it (S / (N + C) -> 1 / a). Identical entries are solved once (exact)."""
    key = np.column_stack([rows, sdb, pstar, a])
    uk, inv = np.unique(key, axis=0, return_inverse=True)
    inv = np.ravel(inv)
    if len(uk) < len(key):
        return _clutter_gain(curves, uk[:, 0].astype(int), uk[:, 1], uk[:, 2], uk[:, 3:], iters)[inv]
    if _njit is not None:                      # (RT-PERF: compiled, the same steps; equal to rounding)
        return _clutter_gain_nb(np.ascontiguousarray(curves, dtype=np.float64), np.asarray(rows, dtype=np.int64),
                                np.asarray(sdb, dtype=np.float64), np.asarray(pstar, dtype=np.float64),
                                np.ascontiguousarray(a, dtype=np.float64), _G0, _GS, int(iters))
    return _clutter_gain_ref(curves, rows, sdb, pstar, a, iters)


def _clutter_gain_ref(curves, rows, sdb, pstar, a, iters: int = 36) -> np.ndarray:
    """_clutter_gain's bisection, vectorised (the reference; the compiled _clutter_gain_nb when numba is there)."""
    lo, hi = np.zeros(len(sdb)), np.full(len(sdb), 30.0)
    feasible = _mean_pd_clutter(curves, rows, sdb, a, hi) >= pstar
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = _mean_pd_clutter(curves, rows, sdb, a, mid) >= pstar
        hi, lo = np.where(ok, mid, hi), np.where(ok, lo, mid)
    return np.where(feasible, 10.0 ** hi, np.inf)


def _clutter_limit(curves, rows, pstar, rho, iters: int = 60) -> np.ndarray:
    """Largest clutter ratio y x beta for which some power still gives Pd pstar: mean_v Pd(1 / (rho_v t)) = pstar,
    solved for t (bisection on log10 t in [-30, 30]); inf when even the largest keeps it."""
    lo, hi = np.full(len(rows), -30.0), np.full(len(rows), 30.0)

    def pd(lt):
        return _pd_at(curves, rows[:, None], -10.0 * lt[:, None] - 10.0 * np.log10(np.maximum(rho, 1e-300))).mean(axis=1)
    always = pd(hi) >= pstar
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = pd(mid) >= pstar
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return np.where(always, np.inf, 10.0 ** lo)


_ORDER_CACHE: "collections.OrderedDict[tuple, np.ndarray]" = collections.OrderedDict()


def _cells_by_y(y_dirs: np.ndarray, inv_h: bytes, y_cells: np.ndarray) -> np.ndarray:
    """The cells' order by their clutter ratio (stable argsort of y_cells = y_dirs[inv]), kept per process on the
    content of y_dirs and inv (RT-PERF, 15 December 2026: the same surface data from one live update to the next)."""
    key = (hashlib.blake2b(np.ascontiguousarray(y_dirs).tobytes(), digest_size=16).digest(), inv_h)
    with _CACHE_LOCK:
        got = _ORDER_CACHE.get(key)
        if got is not None:
            _ORDER_CACHE.move_to_end(key)
            return got
    got = np.argsort(y_cells, kind="stable").astype(np.int64)
    with _CACHE_LOCK:
        _ORDER_CACHE[key] = got
        while len(_ORDER_CACHE) > 48:
            _ORDER_CACHE.popitem(last=False)
    return got


def _weighted_quantile_by_bin(y: np.ndarray, b: np.ndarray, w: np.ndarray, q: float, nb: int) -> np.ndarray:
    """Weighted q-quantile of y in each bin b (0 for an empty bin)."""
    if _njit is not None and len(y):         # (RT-PERF: compiled, the same steps)
        return _wq_by_bin_nb(np.ascontiguousarray(y, dtype=np.float64), np.ascontiguousarray(b, dtype=np.int64),
                             np.ascontiguousarray(w, dtype=np.float64), float(q), int(nb))
    return _weighted_quantile_by_bin_ref(y, b, w, q, nb)


def _weighted_quantile_by_bin_ref(y: np.ndarray, b: np.ndarray, w: np.ndarray, q: float, nb: int) -> np.ndarray:
    """_weighted_quantile_by_bin with numpy (the reference)."""
    out = np.zeros(nb)
    for i in np.unique(b):
        sel = b == i
        yy, ww = y[sel], w[sel]
        o = np.argsort(yy)
        cum = np.cumsum(ww[o])
        if cum[-1] <= 0:
            continue
        out[i] = yy[o][min(int(np.searchsorted(cum / cum[-1], q - 1e-12)), len(o) - 1)]
    return out


def _surface_columns(sec: dict, sph: Sphere, m: np.ndarray, f: float, tgt, cands: List, parts: List[tuple], se: dict,
                     sky_s: dict, factor: float, nb: int):
    """Positions and ranges of a sector that sees surfaces (step 3.1, P4), per column = 1-deg bin x requirement class
    (Q9-Q10, R2 c2). Per candidate: the clutter ratio of its TX beam at the class range (Q1, Q3), for its range cell
    c / 2B, over its coherent blocks M, through its Doppler filter (residual at each target velocity, Q4-Q8); a
    pointing where no candidate can beat the clutter is blinded (R3); per column the (1 - short_tol) quantile of the
    clutter ratio (Q2) sets the SNR increase G that restores the look's velocity-averaged Pd (R1 b1); the range is
    then the noise range x G^(-1/4) combined with the self-protection jammer's burn-through x G^(-1/2) (Q11).
    Returns (P per column, ranges [candidates, columns], column bin, requirement per column, updated sky summary)."""
    classes = se["classes"]
    K, ns = len(classes), len(se["surfaces"])
    tol = sec.get("short_tol", SHORT_TOL)
    inv, ii, jj = se["inv"], se["ii"], se["jj"]
    k_cell = se["k_idx"][inv]
    keep_c = se["keep"]
    base_ok = keep_c > 0.0
    w_k = se["w"] * keep_c                                 # scanned weight of each cell
    y_cell = {p: se["y"][p][:, inv] for p in se["y"]}
    pats = [rm.tx_subaperture(w) for w in cands]
    v_lo, v_hi = float(sec.get("v_close_min_mps", 0.0)), float(sec["v_close_max_mps"])
    nv = len(env.target_velocities(v_lo, v_hi))
    C_ = len(cands)
    rho = np.ones((C_, ns, nv))
    for j, w in enumerate(cands):
        if w.integration != "COHERENT" or w.n < 2:
            continue                                        # no Doppler rejection without coherent blocks (Q8)
        mb, t_b = rm.coherent_blocks(w.n, w.pri_s, w.tau_s, w.integration, tgt.swerling, tgt, f)
        ppb = w.n // mb
        if ppb < 2:
            continue
        pv = rm.oscillator_phase_var(f, t_b, C * w.pri_s / 2e3, w.sig_bw_mhz)
        for si, s_ in enumerate(se["surfaces"]):
            rho[j, si] = env.doppler_residual(s_.closing_mps, s_.spread_mps, v_lo, v_hi, f, w.pri_s, ppb,
                                              w.doppler_window_db, pv)
    laws = np.array([p[3] for p in parts])                  # [K, C]
    sdb = np.array([p[2] for p in parts])                   # [K, C]
    curves = _curves(laws)
    nblk = np.array([_LAW_LIST[int(i)][0] if i >= 0 else 1 for i in np.max(laws, axis=0)])
    beta = (B_REF_MHZ / np.array([w.sig_bw_mhz for w in cands])) / nblk
    valid = laws >= 0
    pstar = np.where(valid, _pd_at(curves, np.maximum(laws, 0), np.nan_to_num(sdb)), 1.0)
    # R3: pointings where no candidate can beat the clutter (additive criterion over the surfaces)
    alpha = np.zeros((K, C_, ns))                           # 1 / largest tolerable ratio, in y units
    for k in range(K):
        vk = np.flatnonzero(valid[k])
        for si in range(ns):
            t = _clutter_limit(curves, laws[k, vk], pstar[k, vk], rho[vk, si])
            alpha[k, vk, si] = beta[vk] / t                 # t inf -> 0 (never limited)
    clutter_blind = np.zeros(len(inv), dtype=bool)
    for k in range(K):
        cells = base_ok & (k_cell == k)
        if not cells.any():
            continue
        score = np.full(int(cells.sum()), np.inf)
        for pt in set(pats):
            rows = [j for j in range(C_) if pats[j] == pt and valid[k, j]]
            if not rows:
                continue
            a_rows = np.unique(alpha[k, rows], axis=0)
            yk = y_cell[pt][:, cells]                       # [ns, cells]
            if ns == 1:                                     # (RT-PERF: one surface, y >= 0: min_j a_j y = (min_j a_j) y,
                score = np.minimum(score, a_rows[:, 0].min() * yk[0])     # the rounding monotone: the same values)
            else:
                score = np.minimum(score, (a_rows @ yk).min(axis=0))
        clutter_blind[np.flatnonzero(cells)[score >= 1.0]] = True
    usable = base_ok & ~clutter_blind & (k_cell >= 0)
    # positions per requirement class
    raster_cls = np.full(sph.phi.shape, -1)
    raster_cls[ii[usable], jj[usable]] = k_cell[usable]
    keep_r = np.ones(sph.phi.shape)
    keep_r[ii, jj] = keep_c
    Pc = np.zeros((4, K * nb))
    pos_c = positions_by_class(sph, m, raster_cls, K, f, grid_spacing(sec), keep_r)   # (B1: one lattice, V6.53.4)
    for k in range(K):
        Pc[:, k * nb:(k + 1) * nb] = pos_c[:, k, :]
    # clutter quantile per column, TX beam and surface (Q2)
    bins = np.minimum((se["theta"] / THETA_BIN_DEG).astype(int), nb - 1)
    yq = {pt: np.zeros((K * nb, ns)) for pt in y_cell}
    if _njit is not None:
        # (RT-PERF: the cells sorted by y once per TX beam and surface, kept while y is the same, each class's
        # quantile then one pass over that order: _weighted_quantile_by_bin's values)
        bins64, wk64, cls64 = bins.astype(np.int64), np.ascontiguousarray(w_k, dtype=np.float64), \
            np.where(usable, k_cell, -1).astype(np.int64)
        inv_h = hashlib.blake2b(np.ascontiguousarray(inv).tobytes(), digest_size=16).digest()
        for pt in y_cell:
            for si in range(ns):
                yc = np.ascontiguousarray(y_cell[pt][si], dtype=np.float64)
                order = _cells_by_y(se["y"][pt][si], inv_h, yc)
                yq[pt][:, si] = _wq_sorted_by_class_nb(order, yc, bins64, wk64, cls64, 1.0 - tol, K, nb).ravel()
    else:
        for k in range(K):
            sel = usable & (k_cell == k)
            if not sel.any():
                continue
            for pt in y_cell:
                for si in range(ns):
                    yq[pt][k * nb:(k + 1) * nb, si] = _weighted_quantile_by_bin(y_cell[pt][si, sel], bins[sel],
                                                                                w_k[sel], 1.0 - tol, nb)
    # ranges per column
    rc = np.full((C_, K * nb), np.nan)
    col_k = np.repeat(np.arange(K), nb)
    col_b = np.tile(np.arange(nb), K)
    for k in range(K):
        rn, rbt, _, _ = parts[k]
        cols = np.arange(k * nb, (k + 1) * nb)
        g = np.ones((C_, nb))
        for pt in set(pats):
            rows = np.array([j for j in range(C_) if pats[j] == pt and valid[k, j]], dtype=int)
            if not len(rows):
                continue
            a = beta[rows, None, None] * np.einsum("jsv,cs->jcv", rho[rows], yq[pt][cols])   # [rows, nb, nv]
            need = (a.max(axis=2) > 0.0) & np.isfinite(rn[rows]) & (Pc[:, cols].sum(axis=0) > 0.0)[None, :]
            if not need.any():
                continue
            jr, cr = np.nonzero(need)
            g[rows[jr], cr] = _clutter_gain(curves, laws[k, rows[jr]], sdb[k, rows[jr]], pstar[k, rows[jr]],
                                            a[jr, cr])
        with np.errstate(divide="ignore", invalid="ignore"):
            r_k = rm.jammed_range_km(rn * factor * g ** -0.25, rbt * g ** -0.5)
        rc[:, cols] = np.where(np.isfinite(g), r_k, np.nan)
    # summary (copy: the sky summary is cached)
    w_all = se["w_all"]
    pct = (lambda sel: 100.0 * float(w_k[sel].sum()) / w_all if w_all > 0 else 0.0)  # noqa: E731
    sky_s = dict(sky_s)
    sky_s["clutter_limited_pct"] = pct(clutter_blind)
    sky_s["range_reduced_pct"] = pct(usable & (classes[np.maximum(k_cell, 0)] < float(sec["range_km"]) - 1e-9))
    if clutter_blind.any():
        sky_s["blinded_pct"] = sky_s.get("blinded_pct", 0.0) + pct(clutter_blind)
        sky_s["blinded_by"] = list(sky_s.get("blinded_by", [])) + ["clutter"]
    return Pc, rc, col_b, classes[col_k], sky_s


def _plan_to_bins(P: np.ndarray, plan: "_Plan", col_bin: np.ndarray, r_cols: np.ndarray) -> np.ndarray:
    """A plan over columns (1-deg bin x requirement class) as one over the bins (same waveform in a bin): positions
    summed, energy, time and PAE per position position-weighted, range and pulse scale of the most demanding
    populated column of the bin. Returns the positions per bin; the plan is converted in place."""
    nb = int(col_bin.max()) + 1
    pb = np.zeros((P.shape[0], nb))
    np.add.at(pb.T, col_bin, P.T)
    pt = P.sum(axis=0)
    choice, e, t, r, sc, pae = (np.full(nb, -1), np.zeros(nb), np.zeros(nb), np.full(nb, np.nan), np.ones(nb),
                                np.ones(nb))
    for b in range(nb):
        cols = np.flatnonzero((col_bin == b) & (pt > 0) & (plan.choice >= 0))
        if not len(cols):
            continue
        w = pt[cols]
        choice[b] = plan.choice[cols[0]]
        e[b] = float((w * plan.e_bin[cols]).sum() / w.sum())
        t[b] = float((w * plan.t_bin[cols]).sum() / w.sum())
        pae[b] = float((w * plan.e_bin[cols] * plan.pae_bin[cols]).sum() / max((w * plan.e_bin[cols]).sum(), 1e-300))
        c = cols[int(np.argmax(np.asarray(r_cols)[cols]))]
        r[b], sc[b] = plan.r_bin[c], plan.s_bin[c]
    plan.choice, plan.e_bin, plan.t_bin, plan.r_bin, plan.s_bin, plan.pae_bin = choice, e, t, r, sc, pae
    return pb


class _Plan:
    """Waveform assignment for one sector at one frequency: candidate index per 1-deg bin (-1 = no position)."""

    def __init__(self, choice, P, r, costs: PositionCosts, r_want, rr, p_avg_max_w):
        self.choice = choice
        idx = np.flatnonzero(choice >= 0)
        rc = r[choice[idx], idx]                                   # range of the chosen WF in each populated bin
        rw = np.broadcast_to(np.asarray(r_want, dtype=float), choice.shape)[idx]   # requirement per column (P4)
        s = np.minimum(1.0, (rw / rc) ** 4)                        # pulse scale: "no excess energy"
        e, t, s_eff, eta = costs(s, choice[idx])
        self.e_bin = np.zeros(len(choice))                         # electrical J per position
        self.t_bin = np.zeros(len(choice))                         # s of TX time per position
        self.r_bin = np.full(len(choice), np.nan)
        self.s_bin = np.ones(len(choice))                          # pulse scale applied (floored)
        self.pae_bin = np.ones(len(choice))                        # PAE of the shortened pulse
        self.e_bin[idx], self.t_bin[idx], self.s_bin[idx], self.pae_bin[idx] = e, t, s_eff, eta
        self.r_bin[idx] = rc
        self.fe = (P * self.e_bin).sum(axis=1) / (p_avg_max_w * rr)    # per face
        self.ft = (P * self.t_bin).sum(axis=1) / rr
        p_tot = P.sum(axis=0)
        self.short_pos = float(p_tot[idx][rc < rw].sum())
        self.short_frac = self.short_pos / float(p_tot.sum())
        self.objective = float(max(self.fe.max(), self.ft.max()))


def _plan_waveforms_ref(P, r, costs: PositionCosts, r_want, rr, p_avg_max_w, max_wf, short_tol,
                        col_bin: Optional[np.ndarray] = None) -> Optional[_Plan]:
    """Best waveform plan at one frequency (the reference implementation of _plan_waveforms below). Scan bins are grouped by BIN_DEG; each group gets one waveform, and
    neighbouring groups may share one so that at most max_wf distinct waveforms are used (dynamic programming over
    contiguous segments). Within a segment, a candidate is admissible if it reaches r_want in every populated bin;
    with none admissible, the candidate with the fewest positions short of range is used at full power. The
    energy/time trade-off is scalarised (alpha E + (1 - alpha) T) and alpha is swept to minimise max(E, T). With
    none admissible (step 3.1, P4 R4 b), the fewest positions short, then the longest reach, then the cost win."""
    p_tot = P.sum(axis=0)
    nb = len(p_tot)
    cb = np.arange(nb) if col_bin is None else np.asarray(col_bin)   # columns: 1-deg bins x requirement classes (P4)
    n_bins = int(cb.max()) + 1
    groups = [np.flatnonzero((cb >= lo) & (cb < lo + BIN_DEG) & (p_tot > 0)) for lo in range(0, n_bins, BIN_DEG)]
    groups = [g for g in groups if len(g)]
    if not groups:
        return None
    n_g = len(groups)
    playable = ~np.isnan(r)
    rw = np.broadcast_to(np.asarray(r_want, dtype=float), (nb,))[None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.where(playable, np.minimum(1.0, (rw / r) ** 4), 1.0)
        reach = playable & (r >= rw)
    e_s, t_s, _, _ = costs(s)                                              # shortened pulse (step 3.1, C)
    e_cost = e_s * p_tot[None, :] / (p_avg_max_w * rr)                     # energy fraction contributed per bin
    t_cost = t_s * p_tot[None, :] / rr                                     # time fraction contributed per bin
    short_p = np.where(reach, 0.0, p_tot[None, :])
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(playable, r / rw, -np.inf)                      # reach over the requirement (R4)
    # per-segment aggregates, segment = groups a..b
    seg = {}
    for a in range(n_g):
        bins = np.concatenate(groups[a:a + 1])
        e_s, t_s = e_cost[:, bins].sum(1), t_cost[:, bins].sum(1)
        adm, play, sh = reach[:, bins].all(1), playable[:, bins].all(1), short_p[:, bins].sum(1)
        worst = ratio[:, bins].min(1)
        seg[a, a] = (e_s, t_s, adm, play, sh, worst)
        for b in range(a + 1, n_g):
            bins = groups[b]
            e_s, t_s = e_s + e_cost[:, bins].sum(1), t_s + t_cost[:, bins].sum(1)
            adm, play = adm & reach[:, bins].all(1), play & playable[:, bins].all(1)
            sh = sh + short_p[:, bins].sum(1)
            worst = np.minimum(worst, ratio[:, bins].min(1))
            seg[a, b] = (e_s, t_s, adm, play, sh, worst)
    p_all = float(p_tot.sum())
    best = None
    for alpha in ALPHAS:
        pick = {}
        for (a, b), (e_s, t_s, adm, play, sh, worst) in seg.items():
            cost = snap(alpha * e_s + (1.0 - alpha) * t_s)
            if adm.any():
                c = int(np.argmin(np.where(adm, cost, np.inf)))
                pick[a, b] = (c, float(cost[c]))
            elif play.any():
                # step 3.1, P4 R4 (b): fewest positions short, then the longest reach (worst point of the segment
                # over its requirement), then the cost
                c = int(np.lexsort((cost, -snap(np.where(play, worst, -np.inf)), np.where(play, sh, np.inf)))[0])
                pick[a, b] = (c, float(cost[c]) + SHORT_PENALTY * float(sh[c]) / p_all)
        # dp[m][j]: best cost covering groups 0..j-1 with m segments
        inf = (math.inf, None)
        dp = [[inf] * (n_g + 1) for _ in range(max_wf + 1)]
        dp[0][0] = (0.0, None)
        for m in range(1, max_wf + 1):
            for j in range(1, n_g + 1):
                for a in range(j):
                    prev, p = dp[m - 1][a], pick.get((a, j - 1))
                    if p is None or prev[0] == math.inf:
                        continue
                    cost = snap(prev[0] + p[1])
                    if cost < dp[m][j][0]:
                        dp[m][j] = (cost, (a, p[0]))
        m_best = min(range(1, max_wf + 1), key=lambda m: dp[m][n_g][0])
        if dp[m_best][n_g][0] == math.inf:
            continue
        choice = -np.ones(nb, dtype=int)
        j, m = n_g, m_best
        while j > 0:
            a, c = dp[m][j][1]
            for g in groups[a:j]:
                choice[g] = c
            j, m = a, m - 1
        plan = _Plan(choice, P, r, costs, r_want, rr, p_avg_max_w)
        key = (round(plan.short_frac / short_tol), snap(plan.objective))
        if best is None or key < best[0]:
            best = (key, plan)
    return best[1] if best else None


def _plan_waveforms(P, r, costs: PositionCosts, r_want, rr, p_avg_max_w, max_wf, short_tol,
                    col_bin: Optional[np.ndarray] = None) -> Optional[_Plan]:
    """Best waveform plan at one frequency (_plan_waveforms_ref: the rule and its reference implementation). This is
    the same choice computed faster (real-time pointing model RT-1, 13 December 2026: the live allocator of
    radar/rt/allocate.py calls it at every geometry update): the per-segment aggregates from the per-group sums by
    running sums (the same additions in the same order), the alpha sweep and the dynamic programme compiled with
    numba (_pw_sweep), one _Plan per distinct choice. Bit-identical to the reference (checked on the captured inputs
    of LIGHT plans, Realtime_pointing_model.md RT-1); the reference runs when numba is missing."""
    if _pw_sweep is None:
        return _plan_waveforms_ref(P, r, costs, r_want, rr, p_avg_max_w, max_wf, short_tol, col_bin)
    p_tot = P.sum(axis=0)
    nb = len(p_tot)
    cb = np.arange(nb) if col_bin is None else np.asarray(col_bin)
    n_bins = int(cb.max()) + 1
    groups = [np.flatnonzero((cb >= lo) & (cb < lo + BIN_DEG) & (p_tot > 0)) for lo in range(0, n_bins, BIN_DEG)]
    groups = [g for g in groups if len(g)]
    if not groups:
        return None
    n_g = len(groups)
    playable = ~np.isnan(r)
    rw = np.broadcast_to(np.asarray(r_want, dtype=float), (nb,))[None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.where(playable, np.minimum(1.0, (rw / r) ** 4), 1.0)
        reach = playable & (r >= rw)
    e_s, t_s, _, _ = costs(s)
    e_cost = e_s * p_tot[None, :] / (p_avg_max_w * rr)
    t_cost = t_s * p_tot[None, :] / rr
    short_p = np.where(reach, 0.0, p_tot[None, :])
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(playable, r / rw, -np.inf)
    n_c = r.shape[0]
    # per group (the reference's seg[a, a]), then running sums over the following groups (its seg[a, b])
    ge = np.empty((n_c, n_g))
    gt, gsh, gw = np.empty((n_c, n_g)), np.empty((n_c, n_g)), np.empty((n_c, n_g))
    gadm, gplay = np.empty((n_c, n_g), dtype=bool), np.empty((n_c, n_g), dtype=bool)
    for g, bins in enumerate(groups):
        ge[:, g], gt[:, g] = e_cost[:, bins].sum(1), t_cost[:, bins].sum(1)
        gadm[:, g], gplay[:, g], gsh[:, g] = reach[:, bins].all(1), playable[:, bins].all(1), short_p[:, bins].sum(1)
        gw[:, g] = ratio[:, bins].min(1)
    sums = np.stack([ge, gt, gsh])                            # (each a running sum along the groups, as seg[a, b])
    flags = np.stack([gadm, gplay])
    ETS = np.zeros((3, n_g, n_g, n_c))
    W = np.full((n_g, n_g, n_c), -np.inf)
    AP = np.zeros((2, n_g, n_g, n_c), dtype=bool)
    for a in range(n_g):
        ETS[:, a, a:] = np.cumsum(sums[:, :, a:], axis=2).transpose(0, 2, 1)
        W[a, a:] = np.minimum.accumulate(gw[:, a:], axis=1).T
        AP[:, a, a:] = np.logical_and.accumulate(flags[:, :, a:], axis=2).transpose(0, 2, 1)
    E, T, SH = ETS
    ADM, PLAY = AP
    SW = snap(np.where(PLAY, W, -np.inf))                     # (the reference's second key, before its minus sign)
    p_all = float(p_tot.sum())
    q = 2.0 ** max(1, int(round(-math.log2(TIE_REL_TOL))))
    gch, ok = _pw_sweep(E, T, ADM, PLAY, SH, SW, np.asarray(ALPHAS, dtype=float), int(max_wf), p_all,
                        float(SHORT_PENALTY), q)
    best, plans = None, {}
    for ia in range(len(ALPHAS)):
        if not ok[ia]:
            continue
        k_ = gch[ia].tobytes()
        got = plans.get(k_)
        if got is None:
            choice = -np.ones(nb, dtype=int)
            for g, bins in enumerate(groups):
                choice[bins] = gch[ia, g]
            plan = _Plan(choice, P, r, costs, r_want, rr, p_avg_max_w)
            got = plans[k_] = (plan, (round(plan.short_frac / short_tol), snap(plan.objective)))
        plan, key = got
        if best is None or key < best[0]:
            best = (key, plan)
    return best[1] if best else None


try:
    from numba import njit as _njit
except ImportError:                                          # (the reference implementation then)
    _njit = None


if _njit is not None:
    @_njit(cache=True)
    def _pd_at_nb(curves, row, snr_db, g0, gs):
        n = curves.shape[1]
        x = (snr_db - g0) / gs
        hi = n - 1.000001
        if x < 0.0:
            x = 0.0
        elif x > hi:
            x = hi
        i = int(x)
        fr = x - i
        return curves[row, i] * (1.0 - fr) + curves[row, i + 1] * fr

    @_njit(cache=True)
    def _mean_pd_clutter_nb(curves, row, sdb, a_row, lg, g0, gs):
        s_lin = 10.0 ** ((sdb + 10.0 * lg) / 10.0)
        acc = 0.0
        for v in range(a_row.shape[0]):
            acc += _pd_at_nb(curves, row, 10.0 * math.log10(s_lin / (1.0 + a_row[v] * s_lin)), g0, gs)
        return acc / a_row.shape[0]

    @_njit(cache=True)
    def _clutter_gain_nb(curves, rows, sdb, pstar, a, g0, gs, iters):
        """_clutter_gain_ref entry by entry (RT-PERF, 15 December 2026)."""
        out = np.empty(len(sdb))
        for e in range(len(sdb)):
            if _mean_pd_clutter_nb(curves, rows[e], sdb[e], a[e], 30.0, g0, gs) < pstar[e]:
                out[e] = np.inf
                continue
            lo, hi = 0.0, 30.0
            for _ in range(iters):
                mid = 0.5 * (lo + hi)
                if _mean_pd_clutter_nb(curves, rows[e], sdb[e], a[e], mid, g0, gs) >= pstar[e]:
                    hi = mid
                else:
                    lo = mid
            out[e] = 10.0 ** hi
        return out

    @_njit(cache=True)
    def _wq_by_bin_nb(y, b, w, q, nb):
        """_weighted_quantile_by_bin_ref (RT-PERF, 15 December 2026): per bin, y sorted, cumulated weights, the
        first index whose share reaches q - 1e-12."""
        out = np.zeros(nb)
        order = np.argsort(b, kind="mergesort")
        n = len(b)
        s = 0
        while s < n:
            bi = b[order[s]]
            e = s
            while e < n and b[order[e]] == bi:
                e += 1
            idx = order[s:e]
            yy = y[idx]
            ww = w[idx]
            o = np.argsort(yy)
            cum = np.empty(e - s)
            acc = 0.0
            for j in range(e - s):
                acc += ww[o[j]]
                cum[j] = acc
            tot = cum[e - s - 1]
            if tot > 0:
                v = q - 1e-12
                k = 0
                while k < e - s and cum[k] / tot < v:
                    k += 1
                if k > e - s - 1:
                    k = e - s - 1
                out[bi] = yy[o[k]]
            s = e
        return out

    @_njit(cache=True)
    def _wq_sorted_by_class_nb(order, y, b, w, cls, q, n_cls, nb):
        """_weighted_quantile_by_bin of every class (cls >= 0) at once, from the cells' order by y: per (class, bin),
        the weights cumulated in that order, the first cell whose share reaches q - 1e-12 ([n_cls, nb], 0 where
        empty or of no weight)."""
        tot = np.zeros((n_cls, nb))
        for j in range(len(order)):
            c = order[j]
            k = cls[c]
            if k >= 0:
                tot[k, b[c]] += w[c]
        out = np.zeros((n_cls, nb))
        cum = np.zeros((n_cls, nb))
        done = np.zeros((n_cls, nb), dtype=np.bool_)
        last = -np.ones((n_cls, nb), dtype=np.int64)
        v = q - 1e-12
        for j in range(len(order)):
            c = order[j]
            k = cls[c]
            if k < 0:
                continue
            i = b[c]
            last[k, i] = c
            if done[k, i]:
                continue
            cum[k, i] += w[c]
            if tot[k, i] > 0 and cum[k, i] / tot[k, i] >= v:
                out[k, i] = y[c]
                done[k, i] = True
        for k in range(n_cls):
            for i in range(nb):
                if tot[k, i] > 0 and not done[k, i]:
                    out[k, i] = y[last[k, i]]
        return out

    @_njit(cache=True)
    def _snap_nb(x, q):
        m, e = math.frexp(x)
        return math.ldexp(np.rint(m * q) / q, e)

    @_njit(cache=True)
    def _pw_sweep(E, T, ADM, PLAY, SH, SW, alphas, max_wf, p_all, penalty, q):
        """The alpha sweep of _plan_waveforms_ref: per alpha, the pick of every segment (groups a..b) and the dynamic
        programme over at most max_wf segments; returns the candidate of every group per alpha and whether the alpha
        found a plan. snap() is monotone, so the admissible pick is the first candidate whose snapped cost equals the
        snap of the least raw cost (the reference's argmin over the snapped costs)."""
        n_a, n_g, n_c = len(alphas), E.shape[0], E.shape[2]
        gch = -np.ones((n_a, n_g), dtype=np.int64)
        ok = np.zeros(n_a, dtype=np.bool_)
        pc = np.empty((n_g, n_g))
        pi = np.empty((n_g, n_g), dtype=np.int64)
        dp = np.empty((max_wf + 1, n_g + 1))
        da = np.zeros((max_wf + 1, n_g + 1), dtype=np.int64)
        dc = np.zeros((max_wf + 1, n_g + 1), dtype=np.int64)
        for ia in range(n_a):
            al = alphas[ia]
            om = 1.0 - al
            for a in range(n_g):
                for b in range(n_g):
                    pi[a, b] = -1
                    pc[a, b] = np.inf
                    if b < a:
                        continue
                    any_adm, any_play = False, False
                    vmin = np.inf
                    for c in range(n_c):
                        if ADM[a, b, c]:
                            v = al * E[a, b, c] + om * T[a, b, c]
                            any_adm = True
                            if v < vmin:
                                vmin = v
                        elif PLAY[a, b, c]:
                            any_play = True
                    if any_adm:
                        target = _snap_nb(vmin, q)
                        bound = vmin * (1.0 + 8.0 / q)
                        for c in range(n_c):
                            if ADM[a, b, c]:
                                v = al * E[a, b, c] + om * T[a, b, c]
                                if v <= bound and _snap_nb(v, q) == target:
                                    pi[a, b] = c
                                    pc[a, b] = target
                                    break
                    elif any_play:
                        # fewest positions short, then the longest reach (snapped), then the snapped cost, then the
                        # first candidate (the reference's np.lexsort)
                        bc = -1
                        bsh, bsw, bcost = 0.0, 0.0, 0.0
                        for c in range(n_c):
                            if not PLAY[a, b, c]:
                                continue
                            cs = _snap_nb(al * E[a, b, c] + om * T[a, b, c], q)
                            sh, sw = SH[a, b, c], SW[a, b, c]
                            if bc < 0 or sh < bsh or (sh == bsh and (sw > bsw or (sw == bsw and cs < bcost))):
                                bc, bsh, bsw, bcost = c, sh, sw, cs
                        pi[a, b] = bc
                        pc[a, b] = bcost + penalty * bsh / p_all
            for m in range(max_wf + 1):
                for j in range(n_g + 1):
                    dp[m, j] = np.inf
            dp[0, 0] = 0.0
            for m in range(1, max_wf + 1):
                for j in range(1, n_g + 1):
                    for a in range(j):
                        if pi[a, j - 1] < 0 or dp[m - 1, a] == np.inf:
                            continue
                        cost = _snap_nb(dp[m - 1, a] + pc[a, j - 1], q)
                        if cost < dp[m, j]:
                            dp[m, j] = cost
                            da[m, j] = a
                            dc[m, j] = pi[a, j - 1]
            m_best = 1
            for m in range(2, max_wf + 1):
                if dp[m, n_g] < dp[m_best, n_g]:
                    m_best = m
            if dp[m_best, n_g] == np.inf:
                continue
            ok[ia] = True
            j, m = n_g, m_best
            while j > 0:
                a, c = da[m, j], dc[m, j]
                for g in range(a, j):
                    gch[ia, g] = c
                j, m = a, m - 1
        return gch, ok
else:
    _pw_sweep = None


def _wf_dict(name: str, w, f: float, sec: dict) -> dict:
    v_max, v_min = sec["v_close_max_mps"], sec.get("v_close_min_mps", 0.0)
    return {"name": name, "band": "S", "freq_ghz": f, "integration": w.integration,
            "tau_us": round(w.tau_s * 1e6, 1), "n_pulses": w.n, "pri_ms": round(w.pri_s * 1e3, 3),
            "sig_bw_mhz": w.sig_bw_mhz, "tx_mode": w.tx_mode, "b_tx": w.b_tx, "tx_cut": w.tx_cut,
            "positions_per_dwell": rm.cells_per_dwell(w),
            # digital RX beams formed per TX beam (compute load, 4.4): x the sub-aperture cell for a partition
            "rx_beams_per_position": rm.rx_beams_per_position(f, rx_sll_db(sec), grid_spacing(sec))
            * (rm.cells_per_dwell(w) / w.b_tx if w.tx_mode == "partition" else 1.0),
            "dwell_ms": round(w.dwell_s * 1e3, 1), "duty_pct": round(100 * w.duty, 3), "pae": rm.pae_wf(w),
            "rx_deaf_us": round(rm.rx_deaf_after_pulse_s(rm.BAND_S, w.tau_s) * 1e6, 3),
            "unamb_range_km": round(C * w.pri_s / 2e3), "doppler_max_kHz": round(2 * v_max / rm.lambda_m(f) / 1e3, 1),
            "modulation": w.modulation or rm.modulation_for(f, w.sig_bw_mhz, v_max),
            "range_resolution_m": resolution_m(sec, w.sig_bw_mhz),
            "blind_range_km": rm.blind_range_km(rm.BAND_S, w.tx_block_s), "staggered": w.staggered,
            "agility_mhz": w.agility_mhz, "frequency_draws": rm.frequency_draws(sector_target(sec), w.agility_mhz),
            "doppler_window_db": w.doppler_window_db,
            "junction_c": rm.junction_temp_c(w),             # step 4.2 (B): TRM PA junction at the end of the train
            "cells_in_pulse": rm.cells_in_pulse(v_max, w.tau_s, w.sig_bw_mhz),
            "velocity_hypotheses_1db": rm.velocity_hypotheses(v_max - v_min, w.tau_s, w.sig_bw_mhz),
            **_processing_dict(w, sec, f)}


@functools.lru_cache(maxsize=1 << 14)
def _sector_target(sec_key: Tuple) -> "rm.Target":
    return dataclasses.replace(rm.target_for_sector(dict(sec_key)), name="cache")


def sector_target(sec: dict) -> "rm.Target":
    """The sector's target (radar_model.target_for_sector, step 2.4), cached on its target keys; named "cache" so that
    sectors sharing a threat share the range cache."""
    keys = ("v_close_max_mps",) + rm.SECTOR_TARGET_KEYS
    return _sector_target(tuple((k, sec[k]) for k in keys if k in sec))


def _processing_dict(w, sec: dict, f: float) -> dict:
    """Step 2.2 processing of a search waveform for this sector at f: coherent blocks (with the target's T0 and
    fluctuation, step 2.4), velocity bank (hypotheses over the sector's span), acceleration hypotheses (step 2.4)."""
    return dict(_processing_wt(w, f, sector_target(sec), round(velocity_span_mps(sec), 6)))


@functools.lru_cache(maxsize=1 << 16)
def _processing_wt(w, f: float, tgt, v_span: float) -> dict:
    """_processing_dict on its inputs (kept per process: the compute check of the waveform choice reads it per
    candidate, step PROC-B). Read-only: callers copy it."""
    m, t_b = rm.coherent_blocks(w.n, w.pri_s, w.tau_s, w.integration, tgt.swerling, tgt, f)
    n_hyp = rm.velocity_bank(v_span, w.tau_s, w.sig_bw_mhz, w.dwell_s, w.n, m == 1)[0]         if rm.MIGRATION_MODE.upper() == "COMPENSATED" else 1
    n_acc = rm.acceleration_bank(tgt.accel_max_mps2, f, t_b if m < w.n else 0.0, w.dwell_s, w.sig_bw_mhz, m == 1)[0]
    return {"coherent_blocks": m, "pulses_per_block": w.n // m, "block_ms": round(t_b * 1e3, 3),
            "velocity_hypotheses": n_hyp, "acceleration_hypotheses": n_acc}


# ----------------------------------------------------------------------------- compute in the waveform choice (PROC-B)
@functools.lru_cache(maxsize=1 << 16)
def _dwell_cost(w, f: float, tgt, v_span: float, beams: float, nulled: int, listen_km: float) -> tuple:
    """compute.dwell_cost of a search candidate's dwell (its processing at f, its RX beams, the jammers nulled, the
    volume's range listened to), kept per (waveform, sector keys, face nulling) in the process."""
    from radar.plan import compute
    wf = {"n_pulses": w.n, "pri_ms": round(w.pri_s * 1e3, 3), "sig_bw_mhz": w.sig_bw_mhz,
          **_processing_wt(w, f, tgt, v_span)}
    return compute.dwell_cost("S", wf, beams, nulled, listen_km)


def compute_need(sec: dict, cands: List, f: float, positions_face, rr: float, nulled: List[int]):
    """need(idx) -> (ratio, stretch) per candidate idx (step PROC-B, decision 7): a stream of the candidate's dwells
    over all the volume's positions of each face (positions_face [4]) at the revisit rr against the volume's share of
    that face (compute.face_compute_share, sec["_compute_share"]); ratio <= 1: admissible on every face it covers;
    stretch: the factor on the revisit that makes it admissible. The same function in every planner (exact, LIGHT,
    real time: radar/rt/allocate.py). sec: the volume with its lattice spacing (_grid_spacing)."""
    from radar.plan import compute
    pos = np.asarray(positions_face, dtype=float)
    faces = [k for k in range(4) if pos[k] > 0.0]
    shares = compute.share_of(sec)
    tgt, vs = sector_target(sec), round(velocity_span_mps(sec), 6)
    rx_full = rm.rx_beams_per_position(f, rx_sll_db(sec), grid_spacing(sec))
    listen = float(sec["range_km"])
    memo: Dict[int, tuple] = {}

    def need(idx) -> Tuple[np.ndarray, np.ndarray]:
        idx = np.asarray(idx, dtype=int)
        ratio, stretch = np.zeros(len(idx)), np.zeros(len(idx))
        if not len(idx) or not faces:
            return ratio, stretch
        cpd = np.array([rm.cells_per_dwell(cands[c]) for c in idx])
        for k in faces:
            cost = np.array([memo[c, k] if (c, k) in memo else memo.setdefault(
                (c, k), _dwell_cost(cands[c], f, tgt, vs, rx_full * cpd[j], int(nulled[k]), listen))
                for j, c in enumerate(idx)]).T
            sh = compute.face_compute_share(compute.dwell_compute_rate(cost, pos[k] / cpd / rr), shares[k])
            ratio = np.maximum(ratio, sh["ratio"])
            stretch = np.maximum(stretch, sh["stretch"])
        return ratio, stretch
    return need


def plan_all(P, r, costs: "PositionCosts", r_cols, rr, p_avg_max_w, max_wf, short_tol, col_bin,
             keep: Optional[np.ndarray] = None) -> Optional["_Plan"]:
    """The plan of every candidate of r (step 3.1: the exact pruning E9, then _plan_waveforms), its choice in the
    indices of r; keep: the pruning when already known."""
    kp = prune_dominated(r, costs.keys) if keep is None else keep
    plan = _plan_waveforms(P, r[kp], costs.subset(kp), r_cols, rr, p_avg_max_w, max_wf, short_tol, col_bin)
    if plan is not None:
        plan.choice = np.where(plan.choice >= 0, kp[np.maximum(plan.choice, 0)], -1)
    return plan


_UNSOLVED = object()


def plan_in_compute(P, r, costs: "PositionCosts", r_cols, rr, p_avg_max_w, max_wf, short_tol, col_bin, need,
                    least: bool = False, keep: Optional[np.ndarray] = None,
                    plan0=_UNSOLVED) -> Tuple[Optional["_Plan"], dict]:
    """The waveform plan of one frequency and spacing with the compute limits (step PROC-B): the plan of every
    candidate (prune_dominated + _plan_waveforms, keep: the pruning when already known); when a waveform it uses is
    not admissible (need: compute_need), every inadmissible candidate is left out (before the pruning: an admissible
    one may be dominated by an inadmissible one) and the plan solved once more. Returns (plan, info): info
    "excluded" (candidates left out), "all_excluded", "stretch" (not None when the range is not held within the
    compute: no admissible candidate, or a plan with more positions short of range than without the limits; the
    factor on the revisit the waveforms of the plan without limits need). least: only the least costly candidate
    (decision 10). plan0: the plan of every candidate when already solved (plan_all; the real-time allocator keeps it
    across updates). The same function in every planner."""
    info = {"excluded": 0, "all_excluded": False, "stretch": None, "least": bool(least)}

    def solve(r_, kp=None):
        return plan_all(P, r_, costs, r_cols, rr, p_avg_max_w, max_wf, short_tol, col_bin, kp)
    finite = np.flatnonzero(~np.isnan(r).all(axis=1))
    if least and len(finite):
        ratio, _ = need(finite)
        bad = finite[ratio > float(ratio.min()) * (1.0 + 1e-9) + 1e-12]
        r2 = r.copy()
        r2[bad] = np.nan
        info["excluded"] = int(len(bad))
        return solve(r2), info
    plan = solve(r, keep) if plan0 is _UNSOLVED else plan0
    if plan is None:
        return None, info
    used = np.unique(plan.choice[plan.choice >= 0])
    ratio_u, stretch_u = need(used)
    if (ratio_u <= 1.0 + 1e-9).all():
        return plan, info
    ratio, _ = need(finite)
    bad = finite[ratio > 1.0 + 1e-9]
    info["excluded"] = int(len(bad))
    want = float(stretch_u.max())
    if len(bad) == len(finite):
        info.update(all_excluded=True, stretch=want)
        return None, info
    r2 = r.copy()
    r2[bad] = np.nan
    plan2 = solve(r2)
    if plan2 is None or round(plan2.short_frac / short_tol) > round(plan.short_frac / short_tol):
        info["stretch"] = want
    return plan2, info


def compute_stretch(best, cinfo: Optional[dict] = None) -> Optional[float]:
    """The stretch of the revisit a volume's best plan wants (plan_in_compute info of its frequency and spacing), or,
    with no plan at all because every candidate was left out, the least of the stretches wanted (cinfo: the infos of
    the evaluations); None: the compute holds."""
    if isinstance(best, tuple):
        info = getattr(best[3], "compute", None) or {}
        return info.get("stretch")
    if isinstance(best, dict):
        return best.get("_compute_stretch")
    got = [i["stretch"] for i in (cinfo or {}).values() if i.get("all_excluded") and i.get("stretch") is not None]
    return min(got) if got else None


def compute_shares(sectors: List[dict], sph: "Sphere", masks: Optional[Dict[str, np.ndarray]] = None
                   ) -> Dict[str, List[float]]:
    """Decision 6 of PROC-B: each volume's share of the four faces' compute limits, in proportion to its positions on
    each face, counted at a common lattice before any plan (the positions of a lattice in (u, v) follow the projected
    area cos(theta) dOmega of the swept cells: the scan zone, under the S scan limit at the core band's middle)."""
    from radar.plan import compute
    f0 = (rm.BAND_S.core_lo_ghz + rm.BAND_S.core_hi_ghz) / 2.0
    base = sph.scan_zone & (sph.theta <= rm.BAND_S.scan_limit_deg(f0))
    wgt = sph.d_omega * sph.w
    pos = {}
    for sec in sectors:
        m = (masks or {}).get(sec["id"])
        sel = (sph.mask(sec) if m is None else m) & base
        pos[sec["id"]] = np.bincount(sph.owner[sel].ravel(), weights=wgt[sel].ravel(), minlength=4)[:4].tolist()
    return compute.face_shares(pos)


def _freq_ranges(sec: dict, sph: Sphere, m: np.ndarray, f: float, sky: Optional[dict], cands: List, tgt,
                 excl) -> Optional[tuple]:
    """(P, unscanned, ranges, sky summary, Pfas, T_sys factor) of a sector at one centre, None if nothing to scan.
    Step 3.1, X1: only the candidates whose occupied band fits at f are solved (the others are unplayable there)."""
    pgr.check_cancel()                              # (a Cancel seen inside a volume's calculation, user 11 December 2026)
    if rm.band_for_frequency(f) is not rm.BAND_S:
        return None                                    # outside the (possibly redefined) S band
    pos, unscanned, sky_s, factor = search_positions(sec, sph, m, f, sky)
    # (the echoes eclipsed by the common transmit slots are lost whole in the cumulative criterion: search_criterion)
    P = np.array([pos[k] for k in range(4)])
    if P.sum() <= 0:
        return None
    pfas = candidate_pfas(sec, cands, f, float(P.sum()))
    from radar.plan import compute  # step 5.2 (5): beams a dwell forms <= the beamformer's
    rx_full = rm.rx_beams_per_position(f, rx_sll_db(sec), grid_spacing(sec))
    fit = [c for c, w in enumerate(cands) if signal_fits(f, w.occupied_mhz, excl)
           and not (w.staggered and sky_s.get("main_lobe_surface"))           # A2, B8; step 2.5 C2 (folded clutter)
           and rx_full * rm.cells_per_dwell(w) <= compute.BEAMS_MAX["S"]]
    nb = P.shape[1]
    spj = env.spj_density_w_hz(sec, f)                                  # step 3.1, P4 Q11-Q13
    se = sector_env_s(sec, sph, m, f, sky)
    crit = search_criterion(sec)
    v, rr, r_req = crit[:3]
    classes = se["classes"] if se is not None else np.array([r_req])
    fc = [cands[c] for c in fit]
    parts = [_range_parts(fc, f, tgt, nb, rx_sll_db(sec), velocity_span_mps(sec), [pfas[c] for c in fit],
                          (v, rr, float(rk)) + crit[3:], spj, grid_spacing(sec))
             for rk in classes]                                         # the cumulative criterion at each class range
    surfaces = not (se is None or (len(classes) == 1
                                   and not any(float(y.max(initial=0.0)) > 0.0 for y in se["y"].values())))

    def columns(pp, s_in):
        if not surfaces:
            rn, rbt, _, _ = pp[0]
            return P, rm.jammed_range_km(rn * factor, rbt), np.arange(nb), r_req, s_in
        return _surface_columns(sec, sph, m, f, tgt, fc, pp, se, s_in, factor, nb)
    Pc, rc, col_bin, r_want, sky_out = columns(parts, sky_s)
    if spj is not None and fit:
        # step 3.1, P4 R5 (b): where the self-protection jammer puts the requirement out of the search's reach, the
        # sector is planned against the noise alone; the scheduler points a Ku burn-through search in the jamming
        # axis (concept of the user, step 4.3)
        quiet = [(rn, np.full_like(rbt, np.inf), sd, lw) for rn, rbt, sd, lw in parts]
        Pq, rq, cbq, rwq, sky_q = columns(quiet, sky_s)
        if _short_columns(Pq, rq, rwq) < _short_columns(Pc, rc, r_want):
            Pc, rc, col_bin, r_want, sky_out = Pq, rq, cbq, rwq, dict(sky_q, spj_out_of_reach=True)
    r = np.full((len(cands), rc.shape[1]), np.nan)
    if fit:
        r[fit] = rc
    return Pc, unscanned, r, sky_out, pfas, factor, col_bin, r_want


def _short_columns(P: np.ndarray, r: np.ndarray, r_want) -> int:
    """Populated columns that no candidate reaches."""
    with np.errstate(invalid="ignore"):
        best = np.nanmax(np.where(np.isnan(r), -np.inf, r), axis=0) if len(r) else np.full(P.shape[1], -np.inf)
    return int(((P.sum(axis=0) > 0) & (best < np.broadcast_to(np.asarray(r_want, dtype=float), best.shape))).sum())


def _freq_task(sec: dict, eps_min: float, eps_max: float, f: float, sky: Optional[dict],
               spacings: Tuple[float, ...]) -> List[Optional[tuple]]:
    """Worker entry point of the parallel frequency evaluation (X3): one centre at every lattice spacing, in the same
    process so that the spacings share its sky, environment and law caches (step 3.1 A5)."""
    sph = _sphere(eps_min, eps_max)
    m = sph.mask(sec)
    cands, tgt, excl = candidate_waveforms(sec, sky), sector_target(sec), exclusions_s(sec)
    return [_freq_ranges(dict(sec, _grid_spacing=sp), sph, m, f, sky, cands, tgt, excl) for sp in spacings]


_IN_POOL_WORKER = False


def _mark_pool_worker() -> None:
    """Initializer of a worker process (the optimiser's pool, the cost profiles'): marked as such (no nested
    parallelism), and stopped by itself as soon as the process that started it is gone (user, 10 November 2026: 25
    workers of closed tools and of crashed runs were left behind, idle but holding their memory)."""
    global _IN_POOL_WORKER
    _IN_POOL_WORKER = True
    import multiprocessing
    import threading
    parent = multiprocessing.parent_process()
    if parent is None:
        return

    def watch() -> None:
        parent.join()                                  # (returns when the parent process has ended)
        os._exit(0)
    threading.Thread(target=watch, name="parent-watch", daemon=True).start()


def _freq_parallel_ok(n_freqs: int) -> bool:
    """Frequencies of one sector in parallel: in the main process only (not inside a sector worker, nor under the
    parallel test runner, whose workers already fill the machine), with several frequencies and workers."""
    return (not _IN_POOL_WORKER and MAX_WORKERS > 1 and n_freqs > 2 and not os.environ.get("PYTEST_XDIST_WORKER")
            and os.environ.get("RADAR_FREQ_PARALLEL", "1") != "0")


def _completed_or_cancel(futs):
    """The futures as they complete, Cancel polled every 0.2 s while waiting (user, 11 December 2026: the window stayed
    on "Cancelling" while the pool's tasks ran to their end): on a Cancel the queued ones are dropped and Cancelled
    raised at once (the tasks already running end in their worker, their results unused)."""
    pending = set(futs)
    while pending:
        try:
            pgr.check_cancel()
        except pgr.Cancelled:
            for f_ in pending:
                f_.cancel()
            raise
        done, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
        yield from done


def _map_or_cancel(ex, fn, *iterables) -> list:
    """ex.map(fn, *iterables) as a list in order, Cancel polled while waiting (_completed_or_cancel)."""
    futs = [ex.submit(fn, *a) for a in zip(*iterables)]
    for _ in _completed_or_cancel(futs):
        pass
    return [f_.result() for f_ in futs]


PLANS_SIDE_BY_SIDE = True       # (5 December 2026) plans of several volumes run in threads sharing the worker pool


def _side_by_side_ok() -> bool:
    return PLANS_SIDE_BY_SIDE and _freq_parallel_ok(3)


def side_by_side(fn, jobs: List[tuple]) -> list:
    """[fn(*job) for job in jobs], the jobs run side by side in threads of this process when the frequencies of a
    plan may go to the worker pool (_freq_parallel_ok): each plan sends its frequencies to the pool, which then holds
    the frequencies of all of them instead of the few of one (phase 0 of the migration, user 6 December 2026). The
    results are the same, in the order of the jobs; the first exception is raised as in the loop."""
    if len(jobs) < 2 or not _side_by_side_ok():
        return [fn(*j) for j in jobs]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(len(jobs), MAX_WORKERS), thread_name_prefix="plan") as ex:
        return list(ex.map(lambda j: fn(*j), jobs))


def rank_plans(done, short_tol: float) -> Optional[tuple]:
    """The best of a volume's evaluated plans (the entries of optimizer._best_plan: (f, P, unscanned, plan, sky
    summary, Pfas, factor, col_bin, r_cols, spacing), None for an evaluation without positions; short_tol: the volume's);
    None when no plan.
    Module level so that the real-time allocator (radar/rt/allocate.py) ranks with the planner's own key."""
    done = [x for x in done if x is not None]
    if not done:
        return None
    min_uns = min(x[2] for x in done)
    ranked = [x for x in done if x[3] is not None]
    # [D] a frequency that leaves more of the sector unscanned (e.g. > 2.85 GHz, 70 deg scan limit) never wins;
    # then range, cost, and the secondary criterion of E6 (energy, time, distinct waveforms, the frequency
    # nearest the centre of the core band)
    return min(ranked, key=lambda x: _rank_key(x, min_uns, done, short_tol), default=None)


def _short_rank(x: tuple, min_uns: float, evaluated, short_tol: float) -> int:
    """The range criterion of a plan: its share of positions short of range on short_tol steps; SINC-d D8 (user,
    10 December 2026): a volume short of range by structure (its least short plan above SHORT_STRUCT_MIN: the
    ground, a body; P1, below it a share is lattice aliasing on a body's edge) ranks its acceptable plans equal,
    the cost then choosing: a plan is acceptable when within SHORT_RANK_BAND of the least share of ITS frequency,
    that frequency's least share within SHORT_RANK_BAND of the overall least (P2: the band local to a frequency,
    so that the instant profile, which sees one frequency, keeps the exact's spacing at the exact's frequency).
    evaluated: every evaluated entry of the volume (None allowed); short_tol: the volume's."""
    sf = float(x[3].short_frac)
    same = [(y[0], float(y[3].short_frac)) for y in evaluated
            if y is not None and y[3] is not None and round(y[2] - min_uns, 3) == 0]
    sf_min = min((v for _, v in same), default=sf)
    sf_min_f = min((v for f_, v in same if f_ == x[0]), default=sf)
    if (sf_min > SHORT_STRUCT_MIN and sf_min_f <= sf_min + SHORT_RANK_BAND + 1e-12
            and sf <= sf_min_f + SHORT_RANK_BAND + 1e-12):
        return round(sf_min / short_tol)
    return round(sf / short_tol)


def _rank_key(x: tuple, min_uns: float, evaluated, short_tol: float) -> tuple:
    core = (rm.BAND_S.core_lo_ghz + rm.BAND_S.core_hi_ghz) / 2.0
    return (round(x[2] - min_uns, 3), _short_rank(x, min_uns, evaluated, short_tol), snap(x[3].objective),
            snap(float(x[3].fe.sum())), snap(float(x[3].ft.sum())), len(set(x[3].choice[x[3].choice >= 0])),
            round(abs(x[9] - rm.BEAM_SPACING_HPBW), 9), round(abs(x[0] - core), 9), x[0], x[9])


def _best_plan(sec: dict, sph: Sphere, m: np.ndarray, p_avg_max_w: float, sky: Optional[dict] = None):
    """Frequency and waveform plan chosen for a sector: (f, P, unscanned, plan, cands, sky summary), or a status dict
    (NO_POSITIONS / NO_WAVEFORM) when there is none. sky: the mission sky (radar/rf/sky.py; None = cold sky with the
    worst-case galactic rise): blinded positions are left out, ranges scale with the sector's budget T_sys."""
    tgt = sector_target(sec)
    rr = sec["rr_target_s"]
    max_wf = max(1, int(sec.get("max_wf_per_sector", MAX_WF_PER_SECTOR)))
    short_tol = sec.get("short_tol", SHORT_TOL)
    cands = candidate_waveforms(sec, sky)
    if not cands:
        return {"id": sec["id"], "status": "NO_WAVEFORM",
                "note": f"no pulse of the search space is short enough: the shortest leaves "
                        f"{rm.blind_range_km(rm.BAND_S, min(TAU_CAND)):.1f} km blind, above the sector's range_min_km "
                        f"{range_min_km(sec):g} km (shorter pulses: search space, step 3.1)"}
    costs = PositionCosts(cands)                    # J and s of TX time per position vs the pulse scale (step 3.1, C)
    excl = exclusions_s(sec)
    bw_min = min(w.sig_bw_mhz for w in cands)
    evaluated: Dict[float, Optional[tuple]] = {}
    from radar.plan import compute                  # PROC-B: the compute limits in the choice
    nulled = compute.nulled_from_sky(sky)
    cinfo: Dict[tuple, dict] = {}

    def evaluate_all(fs, spacings, phase_name: str = "frequencies") -> None:
        """Positions, ranges and plan at each new centre and each lattice spacing given (step 3.1, P5 E7; None: no
        position or no plan there); the ranges are computed in parallel processes when allowed (step 3.1, X3:
        identical results)."""
        jobs = [(f, sp) for f in fs for sp in spacings if (f, sp) not in evaluated]
        if not jobs:
            return
        by_f: Dict[float, List[float]] = {}
        for f, sp in jobs:
            by_f.setdefault(f, []).append(sp)
        pgr.phase_now(phase_name, 0, len(by_f))       # (progress of the exact calculation, P2: one event per batch)
        if _freq_parallel_ok(len(by_f)):
            futs = [submit_sticky((sec["id"], float(f_)), _freq_task, sec, sph.window[0], sph.window[1], f_, sky,
                                  tuple(v)) for f_, v in by_f.items()]
            for k_done, _ in enumerate(_completed_or_cancel(futs), 1):   # (Cancel polled while waiting)
                pgr.phase_now(phase_name, k_done, len(by_f))
            out = [f_.result() for f_ in futs]
            got = {(f, sp): x for (f, sps), xs in zip(by_f.items(), out) for sp, x in zip(sps, xs)}
            res = [got[j] for j in jobs]
        else:
            res = []
            for k_, (f, sp) in enumerate(jobs, 1):
                res.append(_freq_ranges(dict(sec, _grid_spacing=sp), sph, m, f, sky, cands, tgt, excl))
                pgr.phase_now(phase_name, k_, len(jobs))
        for (f, sp), x in zip(jobs, res):
            evaluated[f, sp] = None if x is None else _freq_plan(f, sp, x)

    def _freq_plan(f: float, sp: float, x: tuple) -> tuple:
        P, unscanned, r, sky_s, pfas, factor, col_bin, r_cols = x
        c_f = costs
        e_fa = float(sec.get("_fa_energy_J", 0.0))     # step 5.2 (1): Ku energy to confirm one false alarm
        if e_fa > 0.0:
            sec_sp = dict(sec, _grid_spacing=sp)
            c_f = costs.with_extra(np.array([cells_per_position(sec_sp, w, f) * pfas[j] * e_fa
                                             for j, w in enumerate(cands)]))
        # step 3.1, E9 (exact pruning) inside; PROC-B: the waveforms within the volume's share of the compute
        need = compute_need(dict(sec, _grid_spacing=sp), cands, f, P.sum(axis=1), rr, nulled)
        plan, info = plan_in_compute(P, r, c_f, r_cols, rr, p_avg_max_w, max_wf, short_tol, col_bin, need,
                                     least=bool(sec.get("_compute_least")))
        if plan is not None:
            plan.compute = info
        cinfo[f, sp] = info
        return (f, P, unscanned, plan, sky_s, pfas, factor, col_bin, r_cols, sp)

    def best_of() -> Optional[tuple]:
        return rank_plans(evaluated.values(), short_tol)

    def short_rank(x: tuple, min_uns: float) -> int:
        return _short_rank(x, min_uns, evaluated.values(), short_tol)

    def rank_key(x: tuple, min_uns: float) -> tuple:
        return _rank_key(x, min_uns, evaluated.values(), short_tol)

    # 25 October 2026 (A5): the frequency is searched at the default lattice spacing, then every spacing is tried at
    # the frequency kept (SPACING_AFTER_FREQ; else every spacing at every centre). A6: a sector in a quiet spectrum
    # (no exclusion, no jammer) evaluates FREQ_QUIET_CENTRES centres spread over the core band, the optimum being flat
    # in frequency there; an encumbered one keeps the two-pass search.
    sp0 = (rm.BEAM_SPACING_HPBW,) if SPACING_AFTER_FREQ else tuple(rm.BEAM_SPACING_OPTIONS)
    forced = sec.get("freq_ghz_candidates")
    use_rules = rules.sector_on(sec)
    if sec.get("_force_plan") is not None:             # step 5.2: the plan the mission-level choice kept
        evaluate_all([float(sec["_force_plan"][0])], (float(sec["_force_plan"][1]),))
    elif use_rules:                                    # rule-based planner P2: one centre at the first spacing of
        sps = rules.spacings_for(sec)                  # the rule, then its other spacings there (below)
        sp_d = sps[:1]
        if forced is not None:
            evaluate_all([float(f) for f in forced], sp_d, "rule frequency")
        elif quiet_spectrum(sec, sky):
            qc = quiet_centres(valid_centres(bw_min, excl), FREQ_QUIET_CENTRES or 3, rm.BAND_S)
            if qc:
                evaluate_all([qc[min(rules.FREQ_CENTRE_RANK, len(qc) - 1)]], sp_d, "rule frequency")
                b = best_of()
                # a volume short of range by structure (a body, the ground: SINC-d P1, ranked across the frequencies
                # by D8) or with a hot sky (a body blinding or a rise above tool.rules.hot_sky_rise_db): the
                # frequency matters there, the exact's quiet centres evaluated (P5: sky_demo SUN x1.21)
                sky_b = (b[4] or {}) if b is not None else {}
                # or a target that decorrelates with frequency (an agile train possible: near a band edge the
                # excursion does not fit, P5 synthetic_mix KV x1.50 at the lowest centre)
                agile = agility_for(sec, max(N_CAND), bw_min) > 0.0
                if not rules.sector_light(sec) and b is not None and (float(b[3].short_frac) > SHORT_STRUCT_MIN or sky_b.get("blinded_by") or agile
                                      or float(sky_b.get("rise_db") or 0.0) > rules.HOT_SKY_RISE_DB):
                    evaluate_all(qc, sp_d, "rule frequency (short by structure)")
        else:
            evaluate_all(coarse_centres(bw_min, excl), sp_d, "rule frequency")
        b = best_of()
        if b is not None and len(sps) > 1:
            evaluate_all([b[0]], sps[1:], "rule spacings")
    elif forced is not None:
        evaluate_all([float(f) for f in forced], sp0)
    elif FREQ_QUIET_CENTRES > 0 and quiet_spectrum(sec, sky):
        evaluate_all(quiet_centres(valid_centres(bw_min, excl), FREQ_QUIET_CENTRES, rm.BAND_S), sp0)
    else:
        evaluate_all(coarse_centres(bw_min, excl), sp0)
        b = best_of()
        if b is not None:
            evaluate_all(fine_centres(b[0], bw_min, excl, {fc for fc, _ in evaluated}), sp0, "fine frequencies")
    if SPACING_AFTER_FREQ and sec.get("_force_plan") is None and not use_rules:
        b = best_of()
        if b is not None:
            evaluate_all([b[0]], rm.BEAM_SPACING_OPTIONS, "beam spacings")
    if not evaluated:
        return {"id": sec["id"], "status": "NO_WAVEFORM",
                "note": f"no S centre where a signal of the search space ({bw_min:g} MHz at least) fits inside the band "
                        f"and outside the spectrum exclusions"}
    if not any(x is not None for x in evaluated.values()):
        return {"id": sec["id"], "status": "NO_POSITIONS", "note": "empty sector, fully unscanned or blinded by the sky"}
    best = best_of()
    if best is None:
        out = {"id": sec["id"], "status": "NO_WAVEFORM", "note": "no playable waveform in the search space"}
        s_c = compute_stretch(None, cinfo)
        if s_c is not None:                          # (PROC-B: every candidate beyond the volume's share of the compute)
            out.update(_compute_stretch=s_c, note="no waveform within the volume's share of the face compute")
        return out
    # step 5.2: the next best plans of the same coverage and range class, for the mission-level choice
    alts = sorted((x for x in evaluated.values() if x is not None and x[3] is not None and x is not best
                   and round(x[2] - best[2], 3) == 0 and short_rank(x, best[2])
                   == short_rank(best, best[2])), key=lambda x: (snap(x[3].objective), x[0], x[9]))
    alternatives = [{"freq_ghz": float(x[0]), "spacing": float(x[9]), "fe": [float(v) for v in x[3].fe],
                     "ft": [float(v) for v in x[3].ft], "objective": float(x[3].objective)}
                    for x in alts[:GOPT_ALTERNATIVES]]
    f, P, unscanned, plan, sky_s, pfas, _, col_bin, r_cols, sp = best
    plan.alternatives = alternatives
    plan.flight_table = _flight_table(evaluated, best, cands, short_tol, rank_key)
    if len(col_bin) != int(col_bin.max()) + 1:
        P = _plan_to_bins(P, plan, col_bin, r_cols)          # step 3.1, P4: requirement classes back to 1-deg bins
    plan.freq_info = {"evaluated": len({fc for fc, _ in evaluated}), "valid_centres": len(valid_centres(bw_min, excl)),
                      "valid_centres_unexcluded": len(valid_centres(bw_min, ())),
                      "occupied_ghz": [round(f - max(cands[c].occupied_mhz for c in set(plan.choice[plan.choice >= 0]))
                                             / 2e3, 6),
                                       round(f + max(cands[c].occupied_mhz for c in set(plan.choice[plan.choice >= 0]))
                                             / 2e3, 6)]}
    return f, P, unscanned, plan, cands, sky_s, pfas, sp


def sector_plan(sec: dict, eps_min: float, eps_max: float, p_avg_max_w: float,
                sky: Optional[dict] = None) -> Optional[dict]:
    """The waveform plan run() would choose for this sector (same code path), per 1-deg scan bin: "wf" (Waveform or
    None where the sector has no position), "pulse_scale" (fraction of the pulse actually sent, "no excess energy":
    the energy fraction, losses of the full pulse kept, step 3.1 C),
    "short" (the sector's own range is not reached there, even at full power), and "freq_ghz". None if the sector
    has no plan. Used to test whether this sector also meets another one's need."""
    sph = _sphere(eps_min, eps_max)
    best = _best_plan(sec, sph, sph.mask(sec), p_avg_max_w, sky)
    if isinstance(best, dict):
        return None
    f, _, _, plan, cands, _, pfas, sp = best
    return {"freq_ghz": f, "beam_spacing_hpbw": sp, "wf": [cands[c] if c >= 0 else None for c in plan.choice],
            "pfa": [pfas[c] if c >= 0 else None for c in plan.choice],
            "pulse_scale": [float(s) for s in plan.s_bin],
            "short": [bool(r < sec["range_km"]) for r in plan.r_bin]}   # NaN (no position) compares False


def _flight_table(evaluated: dict, best: tuple, cands: List, short_tol: float, rank_key) -> dict:
    """Step 5.2 (P5): the precomputed search plans the radar computer keeps for the flight, to re-select a plan when the
    measured spectrum changes. One plan per S centre frequency evaluated (its best lattice spacing), the plan chosen
    first, then at most compute.flight_table_entries_max entries spread over the band (farthest from the frequencies
    already kept, ties by the ranking of the search); a plan with less coverage or more positions short of range than
    the chosen one is kept and flagged degraded. Size and re-selection cost count one entry per scan-bin group."""
    done = [x for x in evaluated.values() if x is not None and x[3] is not None]
    min_uns = min(x[2] for x in done)
    per_f: Dict[float, tuple] = {}
    for x in done:
        if x[0] not in per_f or rank_key(x, min_uns) < rank_key(per_f[x[0]], min_uns):
            per_f[x[0]] = x
    per_f[best[0]] = best
    kept = [best]
    left = sorted((x for fc, x in per_f.items() if fc != best[0]), key=lambda x: rank_key(x, min_uns))
    while left and len(kept) < FT_ENTRIES_MAX:
        nxt = max(left, key=lambda x: (min(abs(x[0] - k[0]) for k in kept), -left.index(x)))
        kept.append(nxt)
        left.remove(nxt)

    def entry(x: tuple) -> dict:
        plan, col_bin = x[3], np.asarray(x[7])
        used = plan.choice >= 0
        half = max(cands[c].occupied_mhz for c in set(int(c) for c in plan.choice[used])) / 2e3
        groups = len({int(b) // BIN_DEG for b in col_bin[used]})
        r_pop = plan.r_bin[used]
        degraded = (round(x[2] - best[2], 3) > 0
                    or round(plan.short_frac / short_tol) > round(best[3].short_frac / short_tol))
        return {"freq_ghz": float(x[0]), "spacing": float(x[9]), "chosen": x is best,
                "occupied_ghz": [round(float(x[0]) - half, 6), round(float(x[0]) + half, 6)],
                "degraded": bool(degraded), "unscanned_pct": round(100 * float(x[2]), 1),
                "short_pct": round(100 * float(plan.short_frac), 1),
                "range_worst_km": round(float(np.nanmin(r_pop))) if np.isfinite(r_pop).any() else None,
                "energy_max": float(plan.fe.max()), "time_max": float(plan.ft.max()), "groups": groups}
    return _table_summary([entry(x) for x in kept], len(per_f))


def _merge_flight_table(old: dict, forced: dict) -> dict:
    """Step 5.2 (P5): the table of a sector re-planned on one forced centre by the global loop: the search's table, the
    forced plan's entry in place of the entry nearest in frequency (degraded flags kept from the search)."""
    new = next(e for e in forced["entries"] if e["chosen"])
    rest = [dict(e, chosen=False) for e in old["entries"]]
    rest.remove(min(rest, key=lambda e: (abs(e["freq_ghz"] - new["freq_ghz"]), e["freq_ghz"])))
    return _table_summary(rest + [dict(new, degraded=False)], old["centres_evaluated"])


def _table_summary(entries: List[dict], centres: int) -> dict:
    n_groups = sum(e["groups"] for e in entries)
    return {"entries": sorted(entries, key=lambda e: e["freq_ghz"]), "entry_groups": n_groups,
            "bytes": FT_BYTES * n_groups, "degraded": sum(e["degraded"] for e in entries),
            "centres_evaluated": centres,
            "worst_fallback_short_pct": max(e["short_pct"] for e in entries),
            "worst_fallback_unscanned_pct": max(e["unscanned_pct"] for e in entries)}


def _best_plan_compute(sec: dict, sph: Sphere, m: np.ndarray, p_avg_max_w: float, sky: Optional[dict] = None):
    """_best_plan with the revisit rule of PROC-B (compute.stretch_rule, decisions 9-10): (best, the sector as planned
    (its rr_target_s the revisit planned), limit or None)."""
    from radar.plan import compute
    plans: Dict[float, tuple] = {}

    def plan_at(rr: float, least: bool):
        s_ = dict(sec, rr_target_s=rr, **({"_compute_least": True} if least else {}))
        b = _best_plan(s_, sph, m, p_avg_max_w, sky)
        plans[rr] = s_
        return b, (None if least else compute_stretch(b))
    best, rr, limit = compute.stretch_rule(plan_at, float(sec["rr_target_s"]))
    sec_p = plans.get(rr, sec)
    if limit is None:
        sec_p = sec
    return best, sec_p, limit


def optimise_sector(sec: dict, sph: Sphere, m: np.ndarray, p_avg_max_w: float, sky: Optional[dict] = None) -> dict:
    best, sec, c_limit = _best_plan_compute(sec, sph, m, p_avg_max_w, sky)
    pgr.phase_now("plan", 0, 1)
    if isinstance(best, dict):
        if c_limit is not None:
            best = dict(best, compute_limit=c_limit)
        return best
    f, P, unscanned, plan, cands, sky_s, pfas, sp = best
    sec = dict(sec, _grid_spacing=sp)                       # the lattice spacing chosen (step 3.1, P5 E7)
    r_want, rr = sec["range_km"], sec["rr_target_s"]
    v_max = sec["v_close_max_mps"]
    tgt = sector_target(sec)
    p_tot = P.sum(axis=0)
    populated = np.flatnonzero(p_tot > 0)

    # distinct waveforms, in increasing scan angle, and their scan-angle span
    order = []
    for i in populated:
        if plan.choice[i] not in order:
            order.append(int(plan.choice[i]))
    wf_set = []
    for n, c in enumerate(order, 1):
        bins = populated[plan.choice[populated] == c]
        d = _wf_dict(f"WF-{sec['id']}" + (f"-{n}" if len(order) > 1 else ""), cands[c], f, sec)
        d["pfa"] = pfas[c]
        d.update({"theta_lo_deg": float(bins.min() * THETA_BIN_DEG), "theta_hi_deg": float((bins.max() + 1) * THETA_BIN_DEG),
                  "positions": round(float(p_tot[bins].sum()), 1)})
        wf_set.append(d)
    by_name = {c: d for c, d in zip(order, wf_set)}
    wf_by_bin = []
    for lo in range(0, len(p_tot), BIN_DEG):
        bins = [i for i in range(lo, min(lo + BIN_DEG, len(p_tot))) if p_tot[i] > 0]
        if not bins:
            continue
        worst = bins[-1]
        wf_by_bin.append({"theta_lo_deg": float(lo * THETA_BIN_DEG), "theta_hi_deg": float((lo + BIN_DEG) * THETA_BIN_DEG),
                          "positions": round(float(p_tot[bins].sum()), 1), "wf": {k: v for k, v in by_name[int(plan.choice[worst])].items()
                                 if k not in ("theta_lo_deg", "theta_hi_deg", "positions")},
                          "range_km_at_bin_max": round(float(plan.r_bin[worst])),
                          "pulse_scale": float(plan.s_bin[worst]),          # full precision (step 5.7, B11)
                          # cost of one position at the scale of the group's worst bin (step 3.1, C)
                          "elec_J_per_position": float(plan.e_bin[worst]),
                          "pae_at_scale": float(plan.pae_bin[worst])})

    faces = {}
    for k in range(4):
        if P[k].sum() <= 0:
            continue
        e_tot = float(plan.fe[k]) * p_avg_max_w * rr
        heat = float((P[k] * plan.e_bin * (1.0 - plan.pae_bin)).sum()) / rr
        faces[k] = {"positions": round(float(P[k].sum()), 1), "energy_J_per_refresh": e_tot,
                    "dissipation_kW": heat / 1e3, "dissipation_kW_m2": heat / 1e3 / rm.TOTAL_AREA_M2,
                    "energy_fraction": float(plan.fe[k]), "time_fraction": float(plan.ft[k]),
                    "avg_power_kW": e_tot / rr / 1e3,
                    "theta_max_deg": float(np.flatnonzero(P[k] > 0).max() + 1) * THETA_BIN_DEG}
    load = max(max(fc["energy_fraction"], fc["time_fraction"]) for fc in faces.values())
    f_e_max = max(fc["energy_fraction"] for fc in faces.values())
    f_t_max = max(fc["time_fraction"] for fc in faces.values())
    r_worst, r_best = float(plan.r_bin[populated[-1]]), float(plan.r_bin[populated[0]])
    th_max = min(float(populated[-1] + 1) * THETA_BIN_DEG, rm.band_for_frequency(f).scan_limit_deg(f))
    sll = rx_sll_db(sec)
    sll_held = rm.rx_sll_held_up_to_deg(f, sll, th_max)
    mismatch_max = max(rm.active_mismatch(f, float(t))["loss_db_per_pass"]
                       for t in _theta_centres(f, len(p_tot))[populated])
    main = max(wf_set, key=lambda d: d["positions"])
    w_main = cands[order[wf_set.index(main)]]
    out = {
        "id": sec["id"], "status": "OK",
        "wf": {k: v for k, v in main.items() if k not in ("theta_lo_deg", "theta_hi_deg", "positions")},
        "wf_set": wf_set,
        "wf_by_bin": wf_by_bin,
        "frequency": {"freq_ghz": f, "occupied_ghz": plan.freq_info["occupied_ghz"],
                      "centres_evaluated": plan.freq_info["evaluated"],
                      "centres_valid": plan.freq_info["valid_centres"],
                      "centres_excluded": plan.freq_info["valid_centres_unexcluded"] - plan.freq_info["valid_centres"]},
        "range_km": {"requested": r_want, "at_best_scan": round(r_best), "at_worst_scan": round(r_worst),
                     "positions_short_of_range_pct": round(100 * plan.short_frac, 1)},
        "unscanned_pct": round(100 * unscanned, 1),
        "positions_total": round(float(p_tot.sum()), 1),
        "rx_sll_db": sll,
        "range_min_km": range_min_km(sec),
        "range_resolution_m": {"requested": sec.get("res_max_m", RES_MAX_M_DEFAULT),
                               "achieved": max(d["range_resolution_m"] for d in wf_set)},
        "beam_spacing_hpbw": grid_spacing(sec),              # search lattice of the sector (step 3.1, P5 E7)
        "rx_beams_per_position": max(d["rx_beams_per_position"] for d in wf_set),
        "rx_sll_held_up_to_deg": sll_held,
        "mismatch_db_per_pass_max": mismatch_max,
        "sky": sky_s,
        "s_min_unsaturated_range_km": rm.min_unsaturated_range_km(f, 0.0, tgt.physical().rcs_at(f)),
        "target": target_summary(tgt, f),
        "environment": environment_summary(sec, tgt, f, w_main, pfas[order[wf_set.index(main)]],
                                           max(cands, key=lambda w: rm.tx_beam_power_w(w) * rm.tx_gain_ratio(w)
                                               * w.tau_s * w.n)),
        "faces": {str(k): v for k, v in faces.items()},
        "rr_target_s": rr,
        "pd_cumulative": float(sec.get("pd", rm.DETECT_PD)), "fa_per_rr": fa_per_rr(sec),     # step 5.1
        "rr_alone_s": rr * load,                               # RR if this sector had the face to itself (energy and time)
        "time_to_impact_at_detection_s": (r_want * 1e3 / v_max - rr) if v_max > 0 else None,
    }
    # PROC-B: the waveforms left out by the compute limits, and a revisit stretched for the compute (DEGRADED / NOK)
    out["compute_excluded"] = int((getattr(plan, "compute", None) or {}).get("excluded", 0))
    if c_limit is not None:
        out["compute_limit"] = dict(c_limit)
    out["_alternatives"] = getattr(plan, "alternatives", [])        # step 5.2
    out["flight_table"] = getattr(plan, "flight_table", None)       # step 5.2 (P5): plans kept for the flight
    out["_choice"] = [int(c) for c in plan.choice]                   # step 5.2 (P4): ranges at the real revisit
    # RMPv2 R1 (user, 7 December 2026): the transmit time of a position and the positions per dwell in every 1-deg
    # scan bin, with the bin's own shortened pulse, as the plan's time fraction counts them (the scan order of step
    # 4.3 bis read the 5-deg report bins, whose pulse is sized at the bin's widest angle: +12 % on TEST_MOON_RV_ATTACK)
    out["scan_tx_by_bin"] = [[float(cands[c].n * cands[c].tau_s * float(plan.s_bin[i]) / rm.cells_per_dwell(cands[c])),
                              float(rm.cells_per_dwell(cands[c]))] if c >= 0 else None
                             for i, c in enumerate(plan.choice)]
    out["_plan"] = {"freq_ghz": f, "beam_spacing_hpbw": sp,          # step 5.3 (P3): the redundancy test, plan kept
                    "wf": [cands[c] if c >= 0 else None for c in plan.choice],
                    "pfa": [pfas[c] if c >= 0 else None for c in plan.choice],
                    "pulse_scale": [float(s) for s in plan.s_bin],
                    "short": [bool(r < r_want) for r in plan.r_bin],
                    "range_km": [float(r) for r in plan.r_bin],      # step 5.4: full-pulse range per bin (NaN: none)
                    "positions": [float(x) for x in p_tot]}         # step 5.4: positions per bin (test target draws)
    out["face_overlap"] = face_overlap(sec, sph, m, f, plan, cands, pfas, tgt, p_avg_max_w)
    out["flags"] = []
    if c_limit is not None:
        out["flags"].append(
            f"compute ({c_limit['state']}): no waveform within the volume's share of the face compute at the revisit "
            f"asked {c_limit['rr_asked_s']:g} s, range held, revisit stretched to {c_limit['rr_s']:.4g} s"
            + (" (the most compute.rr_stretch_max allows), the least costly waveform kept" if c_limit["state"] == "NOK"
               else ""))
    res = out["range_resolution_m"]
    if res["achieved"] > res["requested"] + 1e-9:
        out["flags"].append(f"range resolution {res['requested']:g} m not met: {res['achieved']:.2f} m at best with the "
                            f"search space up to {max(SIGBW_CAND):g} MHz (wider signals at step 3.1)")
    if plan.short_pos > 0:
        out["flags"].append(f"range {r_want:.0f} km not reached on {100 * plan.short_frac:.1f} % of positions at full power "
                            f"(worst scan {r_worst:.0f} km)")
    if f_e_max > 1.0:
        out["flags"].append(f"RR target {rr:.0f} s needs {100 * f_e_max:.0f} % of a face's average power "
                            f"(missing {1e-3 * p_avg_max_w * (f_e_max - 1):.0f} kW); best RR alone = {rr * load:.0f} s")
    if f_t_max > 1.0:
        out["flags"].append(f"RR target {rr:.0f} s needs {100 * f_t_max:.0f} % time on air; best RR alone = {rr * load:.0f} s")
    if unscanned > 0.005:
        out["flags"].append(f"{100 * unscanned:.1f} % of the sector is outside the scanned zone (scan limit / eps window)")
    if mismatch_max > rm.MISMATCH_ALERT_DB:
        out["flags"].append(f"active-mismatch loss up to {mismatch_max:.2f} dB per pass at {f} GHz "
                            f"(alert above {rm.MISMATCH_ALERT_DB:g} dB)")
    if sll_held < th_max:
        out["flags"].append(f"S RX sidelobes {sll:g} dB held only up to {sll_held:g} deg scan at {f} GHz (worst visible "
                            f"sidelobe {rm.sidelobe_visible_db(f, th_max, 'rx', sll):.1f} dB at {th_max:g} deg: TRSA "
                            f"gap lobes)")
    ev = out["environment"]
    if sky_s.get("spj_out_of_reach"):
        out["flags"].append(f"self-protection jammer {ev['jammer_type']}: the required {r_want:.0f} km is out of the "
                            f"search's reach, planned against the noise alone; the search gives the jamming axis and "
                            f"the scheduler points a Ku burn-through search there (step 4.3)")
    if ev.get("burn_through_km") is not None and ev["burn_through_km"] < r_want:
        out["flags"].append(f"self-protection jammer {ev['jammer_type']}: burn-through {ev['burn_through_km']:.0f} km "
                            f"with the main waveform, {ev['burn_through_best_km']:.0f} km at best with the most energetic "
                            f"of the search space (full power, broadside), below the required {r_want:.0f} km")
    if sky_s.get("main_lobe_surface") and sec.get("allow_ambiguous"):
        out["flags"].append("a surface is in the main lobe: range-ambiguous trains would fold its clutter onto the "
                            "targets, so they are left out for this sector")
    if rr < RR_T0_RATIO * tgt.t0_s(f):
        out["flags"].append(f"revisit {rr:g} s below {RR_T0_RATIO:g} x the target coherence time T0 {tgt.t0_s(f):.2f} s "
                            f"at {f} GHz: successive looks are correlated (the cumulative criterion assumes them "
                            f"independent)")
    out["flags"].extend(sky_flags(sky_s, "S"))
    fi = plan.freq_info
    if fi["valid_centres_unexcluded"] and (fi["valid_centres_unexcluded"] - fi["valid_centres"]) >             EXCLUDED_FLAG_FRAC * fi["valid_centres_unexcluded"]:
        out["flags"].append(f"spectrum exclusions remove {fi['valid_centres_unexcluded'] - fi['valid_centres']} of the "
                            f"{fi['valid_centres_unexcluded']} valid S centres (step 3.1, A10)")
    return out


_OVERLAP_GEOM: Dict[tuple, tuple] = {}


def _overlap_geometry(sph: Sphere, sel: np.ndarray, lim: float) -> tuple:
    """(owner, solid angle, own scan angle, own w, per face j (w_j, scan angle from j)) of the raster cells sel: the
    geometry of face_overlap, kept per (raster, selection) in the process (LIGHT lever 7, spec 8.9: bit-identical,
    every planner)."""
    import hashlib
    key = (sph.n_phi, sph.n_eps, sel.shape, hashlib.blake2b(np.packbits(sel).tobytes(), digest_size=16).digest())
    got = _OVERLAP_GEOM.get(key)
    if got is None:
        p, e = np.radians(sph.phi[sel]), np.radians(sph.eps[sel])
        dx, dy, dz = np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)
        seen = []
        for j in range(4):
            n = face_frame(FACE_PHI[j])[0]
            wj = dx * n[0] + dy * n[1] + dz * n[2]
            seen.append((wj, np.degrees(np.arccos(np.clip(wj, 0.0, 1.0)))))
        if len(_OVERLAP_GEOM) >= 64:
            _OVERLAP_GEOM.clear()
        got = _OVERLAP_GEOM[key] = (sph.owner[sel], sph.d_omega[sel], sph.theta[sel], sph.w[sel], seen)
    return got


def face_overlap(sec: dict, sph: Sphere, m: np.ndarray, f: float, plan: "_Plan", cands: List, pfas: List,
                 tgt: "rm.Target", p_avg_max_w: float) -> Dict[str, dict]:
    """Step 5.3 (P3): the search load of the sector that a neighbouring face could take over, plan unchanged
    (information). A direction is served by the face of least scan (Sphere.owner); face j also sees it while its own
    scan angle stays under the scan limit at f. Per pair "k>j": the solid angle of that zone (sr), the load of face k
    there (fe_own, ft_own: fractions of the face reference power and of the time, as faces[k]), the part j can reach
    (sr_reach, fe_own_reach, ft_own_reach) and what j would pay for it (fe_other, ft_other). The cost of a position at
    the scan angle seen from j is the plan's own where the plan has that scan bin (range, pulse scale, cost: exact);
    beyond, the waveform of the nearest bin of the plan, its range scaled by range_at() between the two angles (the
    sector's T_sys, jamming and eclipse terms carried over), the pulse scale (R / r)^4 and PositionCosts (unreachable
    above full pulse). The positions are the analytic w dOmega / cell (positions_table counts on the scan lattice
    since B1, V6.53.4; this information keeps the analytic count), the sky blinding left aside."""
    lim = rm.band_for_frequency(f).scan_limit_deg(f)
    sel = m & sph.scan_zone & (sph.theta <= lim)
    pop = np.flatnonzero(plan.choice >= 0)
    if not sel.any() or not len(pop):
        return {}
    sp = grid_spacing(sec)
    cell = rm.beam_cell_area_uv(f, sp)
    rr, r_want = float(sec["rr_target_s"]), float(sec["range_km"])
    nb = len(plan.choice)
    theta_c = _theta_centres(f, nb)
    costs = PositionCosts(cands)
    e_fa = float(sec.get("_fa_energy_J", 0.0))
    if e_fa > 0.0:
        costs = costs.with_extra(np.array([cells_per_position(sec, w, f) * pfas[j] * e_fa for j, w in enumerate(cands)]))
    cum = (float(sec["v_close_max_mps"]), rr, r_want)
    e_at, t_at = np.zeros(nb), np.zeros(nb)
    ok_at = np.zeros(nb, dtype=bool)
    for b in range(nb):                                  # cost of one position at each scan bin seen from j
        if theta_c[b] > lim:
            continue
        if plan.choice[b] >= 0:
            e_at[b], t_at[b], ok_at[b] = plan.e_bin[b], plan.t_bin[b], bool(plan.r_bin[b] >= r_want)
            continue
        ref = int(pop[np.argmin(np.abs(pop - b))])
        c = int(plan.choice[ref])
        args = (tgt, rx_sll_db(sec), velocity_span_mps(sec), pfas[c], cum)
        r_ref, r_b = range_at(cands[c], f, float(theta_c[ref]), *args, spacing=sp), \
            range_at(cands[c], f, float(theta_c[b]), *args, spacing=sp)
        if not r_ref or not r_b or not np.isfinite(plan.r_bin[ref]):
            continue
        s = (r_want / (plan.r_bin[ref] * r_b / r_ref)) ** 4
        if s > 1.0 + 1e-9:
            continue
        e, t, _s, _eta = costs(np.array([s]), np.array([c]))
        e_at[b], t_at[b], ok_at[b] = float(e[0]), float(t[0]), True
    own, dom, theta_sel, w_sel, seen = _overlap_geometry(sph, sel, lim)
    b_own = np.minimum((theta_sel / THETA_BIN_DEG).astype(int), nb - 1)
    pos_own = w_sel * dom / cell
    e_own, t_own = pos_own * plan.e_bin[b_own], pos_own * plan.t_bin[b_own]
    out = {}
    for k in range(4):
        mine = own == k
        if not mine.any():
            continue
        for j in range(4):
            if j == k:
                continue
            wj, th = seen[j]
            zone = mine & (wj > 0) & (th <= lim)
            if not zone.any():
                continue
            bj = np.minimum((th / THETA_BIN_DEG).astype(int), nb - 1)
            reach = zone & ok_at[bj]
            pos_j = wj * dom / cell
            out[f"{k}>{j}"] = {
                "sr": float(dom[zone].sum()), "sr_reach": float(dom[reach].sum()),
                "fe_own": float(e_own[zone].sum()) / (p_avg_max_w * rr), "ft_own": float(t_own[zone].sum()) / rr,
                "fe_own_reach": float(e_own[reach].sum()) / (p_avg_max_w * rr),
                "ft_own_reach": float(t_own[reach].sum()) / rr,
                "fe_other": float((pos_j * e_at[bj])[reach].sum()) / (p_avg_max_w * rr),
                "ft_other": float((pos_j * t_at[bj])[reach].sum()) / rr}
    return out


def environment_summary(sec: dict, tgt: "rm.Target", f: float, w, pfa: float, w_best=None) -> dict:
    """Sector environment outputs not tied to a direction (step 2.5): burn-through range of a self-protection jammer
    (sector key jammer_type, at full power, broadside: with the main waveform, and with the most energetic waveform of
    the search space, w_best), Faraday rotation (sector keys tec_tecu and b_parallel_nt, round trip, S and Ku),
    non-threatening objects to confirm (objects_per_rr)."""
    out = {"jammer_type": sec.get("jammer_type"), "burn_through_km": None, "burn_through_best_km": None,
           "faraday_deg": None, "objects_per_rr": float(sec.get("objects_per_rr", 0.0))}
    jt = sec.get("jammer_type")
    if jt is not None:
        cls = env.JAMMER_CLASSES[jt]
        erp = env._erp(jt, sec.get("jammer_erp_dbw_mhz"))[0]
        for key, wf in (("burn_through_km", w), ("burn_through_best_km", w_best or w)):
            if not cls["S"]["lo"] <= f <= cls["S"]["hi"]:
                out[key] = math.inf
                continue
            try:
                r = rm.solve(wf, f, 0.0, tgt, rm.FACE_ELEC_POWER_MW, rx_sll_db(sec), v_span_mps=velocity_span_mps(sec),
                             pfa=pfa, cum=search_criterion(sec))
            except ValueError:
                continue
            out[key] = env.burn_through_km(rm.tx_beam_power_w(wf),
                                           rm.gain_lin(rm.BAND_S.eta_illum_tx, f, 0.0) * rm.tx_gain_ratio(wf), tgt.rcs_at(f),
                                           wf.tau_s * wf.n, r.snr_req_db, r.l_tot_db, erp)
    if sec.get("tec_tecu") is not None and sec.get("b_parallel_nt") is not None:
        ku = (rm.BAND_KU.core_lo_ghz + rm.BAND_KU.core_hi_ghz) / 2.0   # Ku core-band centre (step 3.2: the Ku
                                                                         # frequency is chosen per sector after the plan)
        out["faraday_deg"] = {"S": env.faraday_round_trip_deg(sec["tec_tecu"], sec["b_parallel_nt"], f),
                              "Ku": env.faraday_round_trip_deg(sec["tec_tecu"], sec["b_parallel_nt"], ku)}
    return out


def target_summary(tgt: "rm.Target", f: float) -> dict:
    """Target model of a sector at f (step 2.4): class, RCS (body + optics), fluctuation, T0, depolarisation,
    acceleration."""
    return {"type": tgt.target_type, "rcs_m2": tgt.rcs_at(f), "optics_rcs_m2": tgt.optics_rcs_m2(f),
            "rcs_mean_m2": tgt.physical().rcs_at(f), "rcs_sizing_sigmas": tgt.rcs_sizing_sigmas,
            "swerling": tgt.swerling, "fluctuation": tgt.fluctuation(f) if tgt.swerling is None else f"SW{tgt.swerling}",
            "t0_s": tgt.t0_s(f), "depol_db": rm.lin_to_db(tgt.depol_lin(f)),
            "accel_max_mps2": tgt.accel_max_mps2}


def sky_flags(s: dict, label: str) -> List[str]:
    """Operator flags of a sector sky summary (sector_sky)."""
    out = []
    if s["blinded_pct"] > 0:
        out.append(f"{s['blinded_pct']:.2f} % of the {label} positions blinded by the sky ("
                   f"{', '.join(s['blinded_by'])}: T_sys rise above {s['blind_rise_db']:g} dB), not scanned")
    if (s["above_budget_pct"] > 0 and s["worst_rise_db"] is not None
            and s["worst_rise_db"] - s["rise_db"] > SKY_ABOVE_BUDGET_ALERT_DB):
        out.append(f"{s['above_budget_pct']:.2f} % of the {label} positions above the budget T_sys "
                   f"({s['t_sys_budget_k']:.1f} K): sky noise up to +{s['worst_rise_db']:.1f} dB, range reduced there")
    # environment (step 2.5)
    if s.get("masked_by_structure_pct", 0.0) > 0.0:
        out.append(f"{s['masked_by_structure_pct']:.2f} % of the {label} positions masked by the ship structure "
                   f"(blockage above {env.BLOCK_MASK_DB:g} dB per pass), not scanned")
    if s.get("range_reduced_pct", 0.0) > 0.0:
        out.append(f"{s['range_reduced_pct']:.2f} % of the {label} positions meet a surface before the required range: "
                   f"requirement brought back to the surface distance minus the guard (step 3.1, P4)")
    if s.get("no_volume_pct", 0.0) > 0.0:
        out.append(f"{s['no_volume_pct']:.2f} % of the {label} positions meet a surface within the guard: no volume to "
                   f"search there, not scanned")
    if s.get("clutter_limited_pct", 0.0) > 0.0:
        out.append(f"{s['clutter_limited_pct']:.2f} % of the {label} positions clutter-limited (surface echo in the "
                   f"target's range cell above what any power can beat): blinded")
    for sid, v in s.get("surfaces", {}).items():
        if v["shadowed_pct"] > 0.0:
            out.append(f"{v['shadowed_pct']:.2f} % of the {label} positions look at {sid} closer than the required "
                       f"range (down to {v['min_distance_km']:.0f} km): nothing can come from behind its surface")
        if v.get("doppler_rejected"):
            out.append(f"{sid} clutter rejected in Doppler (its closing-speed band misses the target span): needs "
                       f"coherent processing")
    if s.get("limbs"):
        out.append(f"clutter edge in the {label} sector (limb of {', '.join(s['limbs'])}): GO-CFAR advised there "
                   f"(choice per position at 4.3 / 5.2)")
    if s.get("adc_margin_db_min") is not None and s["adc_margin_db_min"] < 0.0:
        out.append(f"main-lobe surface echo clips the per-element {label} ADCs by {-s['adc_margin_db_min']:.1f} dB "
                   f"(fixed gain; attenuator option at 3.3)")
    return out


# ----------------------------------------------------------------------------- parallel execution
_SPHERES: Dict[Tuple[float, float], Sphere] = {}
_EXECUTOR: Optional[ProcessPoolExecutor] = None


def _sphere(eps_min: float, eps_max: float) -> Sphere:
    """One sphere raster per process, rebuilt only when the eps window changes."""
    key = (eps_min, eps_max)
    with _CACHE_LOCK:
        s = _SPHERES.get(key)
        if s is None:
            _SPHERES.clear()
            s = _SPHERES[key] = Sphere(eps_min, eps_max)
        return s


def _optimise_task(sec: dict, eps_min: float, eps_max: float, p_avg_max: float, sky: Optional[dict] = None,
                   prog: Optional[tuple] = None) -> dict:
    """Worker-process entry point (module level so it can be pickled). prog: (progress file, part key, label) of
    the progress of the exact calculation (infra/progress.py), None: no events."""
    sph = _sphere(eps_min, eps_max)
    if prog is None:
        return optimise_sector(sec, sph, sph.mask(sec), p_avg_max, sky)
    if pgr.path() != prog[0]:
        pgr.set(prog[0])
    pgr.current(prog[1])
    pgr.begin(prog[1], prog[2])
    try:
        out = optimise_sector(sec, sph, sph.mask(sec), p_avg_max, sky)
    finally:
        pgr.current(None)
    pgr.end(prog[1])
    return out


def _executor() -> ProcessPoolExecutor:
    global _EXECUTOR
    with _CACHE_LOCK:
        if _EXECUTOR is None:
            _EXECUTOR = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_mark_pool_worker)   # on demand
        return _EXECUTOR


# (performance, 22 December 2026) the tasks of one (volume, frequency) always sent to the same worker process: a pool
# hands each task to whichever worker is free, whose caches (the Ku look spaces of tracking._SPACES, the laws) were
# built for other volumes, so that a budget asked again at each assembly was computed cold again (mission_synthetic_
# mix: 8 to 12 s cold, 0.5 to 1 s warm). Same function, same arguments: the same results.
STICKY_WORKERS = int(P.get(_T + "sticky_workers"))
_STICKY: List[Optional[ProcessPoolExecutor]] = []
_STICKY_OF: Dict[tuple, int] = {}


def submit_sticky(key, fn, *args):
    """fn(*args) submitted to the worker process of key (a new key takes the process holding the fewest keys); the
    shared pool when tool.optimizer.sticky_workers is 0."""
    n = min(STICKY_WORKERS, MAX_WORKERS)
    if n <= 0:
        return _executor().submit(fn, *args)
    for attempt in (0, 1):
        with _CACHE_LOCK:
            while len(_STICKY) < n:
                _STICKY.append(None)
            k = _STICKY_OF.get(key)
            if k is None or k >= n:
                held = [0] * n
                for v in _STICKY_OF.values():
                    if v < n:
                        held[v] += 1
                k = _STICKY_OF[key] = held.index(min(held))
            ex = _STICKY[k]
            if ex is None:
                ex = _STICKY[k] = ProcessPoolExecutor(max_workers=1, initializer=_mark_pool_worker)
        try:
            return ex.submit(fn, *args)
        except BrokenProcessPool:                     # (its worker died: a fresh one, once)
            with _CACHE_LOCK:
                if _STICKY[k] is ex:
                    _STICKY[k] = None
            if attempt:
                raise


def _sticky_release() -> None:
    with _CACHE_LOCK:
        pools, _STICKY[:] = [x for x in _STICKY if x is not None], []
        _STICKY_OF.clear()
    for x in pools:
        x.shutdown(wait=True)


def release_memory() -> None:
    """Stop the worker processes and empty this process's calculation caches (T3, 25 October 2026): a long process
    running mission after mission (the test bench) otherwise keeps every worker's caches alive; the next run starts
    cold. Results are unchanged."""
    global _EXECUTOR
    if _EXECUTOR is not None:
        _EXECUTOR.shutdown(wait=True)
        _EXECUTOR = None
    _sticky_release()
    from radar.track import tracking
    for fn in (_parts_cached, _base_cached, detection._required_snr_db, detection._mean_curve_cached,
               rm.position_losses, rm._pol_glrt_loss_db, _processing_wt, _dwell_cost):
        fn.cache_clear()
    tracking._SPACES.clear()


def _sector_key(sec: dict, eps_min: float, eps_max: float, p_avg_max: float, sky) -> str:
    """The checkpoint key of a sector's plan (P7): everything the plan depends on (the parameters and the model are
    in the validity of the checkpoints)."""
    return "sector:" + ckp.content_key([sec, eps_min, eps_max, p_avg_max, sky])


def _run_sequential(sectors, eps_min, eps_max, p_avg_max, progress_cb, cancel_cb, sky=None,
                    progs=None) -> Tuple[List[dict], bool]:
    results = []
    for i, sec in enumerate(sectors):
        if cancel_cb is not None and cancel_cb():
            return results, True
        prog = None if progs is None else progs[i]
        ck = _sector_key(sec, eps_min, eps_max, p_avg_max, sky)        # P7: a sector done by a former run
        hit, r = ckp.cached(ck)
        if not hit:
            r = _optimise_task(sec, eps_min, eps_max, p_avg_max, sky, prog)
            ckp.save_cached(ck, r)
        elif prog is not None:
            pgr.begin(prog[1], prog[2] + " (resumed)")
            pgr.end(prog[1])
        results.append(r)
        if progress_cb is not None:
            progress_cb(i + 1, len(sectors), sec["id"])
        if progs is None:                            # (P9: a pass re-planning volumes)
            pgr.phase_now("volumes re-planned", i + 1, len(sectors))
    return results, False


def _run_parallel(sectors, eps_min, eps_max, p_avg_max, progress_cb, cancel_cb, idle=None,
                  sky=None, progs=None) -> Tuple[List[dict], bool]:
    """Sectors spread over the worker pool. Cancel is polled every 0.2 s: queued sectors are dropped at once,
    sectors already running finish in the background and their results are discarded. idle() is a short
    main-process job run while waiting (returns False when it has nothing left to do)."""
    global _EXECUTOR
    out: List[Optional[dict]] = [None] * len(sectors)
    try:
        ex = _executor()
        keys = [_sector_key(sec, eps_min, eps_max, p_avg_max, sky) for sec in sectors]
        index, n_done = {}, 0
        for i, sec in enumerate(sectors):
            hit, r = ckp.cached(keys[i])                  # P7: a sector done by a former run
            if hit:
                out[i] = r
                n_done += 1
                if progs is not None:
                    pgr.begin(progs[i][1], progs[i][2] + " (resumed)")
                    pgr.end(progs[i][1])
                if progress_cb is not None:
                    progress_cb(n_done, len(sectors), sec["id"])
                continue
            index[ex.submit(_optimise_task, sec, eps_min, eps_max, p_avg_max, sky,
                            None if progs is None else progs[i])] = i
        pending = set(index)
        while pending:
            if cancel_cb is not None and cancel_cb():
                for fut in pending:
                    fut.cancel()
                return [r for r in out if r is not None], True
            busy = idle is not None and idle()
            done, pending = wait(pending, timeout=0.0 if busy else 0.2, return_when=FIRST_COMPLETED)
            for fut in done:
                i = index[fut]
                out[i] = fut.result()
                ckp.save_cached(keys[i], out[i])
                n_done += 1
                if progs is None:                    # (P9: a pass re-planning volumes)
                    pgr.phase_now("volumes re-planned", n_done, len(sectors))
                if progress_cb is not None:
                    progress_cb(n_done, len(sectors), sectors[i]["id"])
    except BrokenProcessPool:
        _EXECUTOR = None   # a worker died (e.g. out of memory): start a fresh pool on the next run
        raise
    return out, False


def _mask_box(m: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
    """(phi_lo, phi_hi, eps_lo, eps_hi) index bounding box of a mask, None if empty."""
    rows = np.flatnonzero(m.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(m.any(axis=0))
    return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1


def overlaps(d_omega: np.ndarray, masks: Dict[str, np.ndarray], min_sr: float = 1e-4) -> List[Tuple[str, str, float]]:
    """Pairwise sector overlaps (a, b, solid angle in sr) above min_sr. Each pair is evaluated only on the
    intersection of the two bounding boxes, so disjoint sectors cost nothing and the n^2 pair loop stays cheap as
    the sector count grows."""
    boxes = {sid: _mask_box(m) for sid, m in masks.items()}
    ids, out = list(masks), []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ba, bb = boxes[a], boxes[b]
            if ba is None or bb is None:
                continue
            r0, r1, c0, c1 = max(ba[0], bb[0]), min(ba[1], bb[1]), max(ba[2], bb[2]), min(ba[3], bb[3])
            if r0 >= r1 or c0 >= c1:
                continue
            sl = (slice(r0, r1), slice(c0, c1))
            ov = float((d_omega[sl] * (masks[a][sl] & masks[b][sl])).sum())
            if ov > min_sr:
                out.append((a, b, ov))
    return out


def _assemble(mission: dict, sectors: List[dict], results: List[dict], cancelled: bool, *args) -> dict:
    """_assemble_once, then, when the final allocation rule moves search shares to a neighbouring face (pass R3c, plan
    kept: allocation.moved_results), once more on the moved face totals, so that the tracking, compute, scheduler and
    heat budgets see the split the rule serves; the moves under power_allocation["moves"]."""
    pgr.check_cancel()                              # (P5: a stop asked is seen within one assembly)
    if cancelled:                                   # (P7: a part of a cancelled run is never written)
        return _assemble_moved(mission, sectors, results, cancelled, *args)
    return ckp.part("assemble", lambda: _assemble_moved(mission, sectors, results, cancelled, *args))


def _assemble_moved(mission: dict, sectors: List[dict], results: List[dict], cancelled: bool, *args) -> dict:
    pgr.new_assembly()                              # (P9: the assemblies of the pass numbered)
    out = _assemble_once(mission, sectors, results, cancelled, *args)
    from radar.plan import allocation
    moved, moves = allocation.moved_results(out)
    if not moves:
        return out
    out = _assemble_once(mission, sectors, moved, cancelled, *args)
    out["power_allocation"]["moves"] = moves
    return out


def _assemble_once(mission: dict, sectors: List[dict], results: List[dict], cancelled: bool,
                   masks: Dict[str, np.ndarray], eps_min: float, eps_max: float, elec: float, cap, p_avg_max: float,
                   sky: Optional[dict], framed: bool, frame_alerts: List[str]) -> dict:
    """Mission totals, warnings and every budget (Ku, compute, power allocation, re-pointing, scheduler) of the search
    results (step 5.2: called again after each pass of the global optimiser)."""
    g = mission.get("global", {})
    sph = _sphere(eps_min, eps_max)
    done_ids = {r["id"] for r in results}
    for sec in sectors:   # masks not built yet (sequential run, or workers faster than the main process)
        if sec["id"] in done_ids and sec["id"] not in masks:
            masks[sec["id"]] = sph.mask(sec)
    masks = {sec["id"]: masks[sec["id"]] for sec in sectors if sec["id"] in done_ids}   # mission order
    # mission totals per face
    tot = {k: {"energy_fraction": 0.0, "time_fraction": 0.0, "avg_power_kW": 0.0, "positions": 0.0,
               "dissipation_kW": 0.0} for k in range(4)}
    for r in results:
        for k, fc in r.get("faces", {}).items():
            for key in tot[int(k)]:
                tot[int(k)][key] += fc["positions" if key == "positions" else key]
    dil = {k: max(1.0, v["energy_fraction"], v["time_fraction"]) for k, v in tot.items()}
    for r in results:
        if r["status"] != "OK":
            continue
        r["rr_est_mission_s"] = r["rr_target_s"] * max((dil[int(k)] for k in r["faces"]), default=1.0)
    # a volume relieved in full (V6.53.8, user 9 December 2026, option b): no face of its own, its directions revisited
    # by the volumes that relieve it: the slowest of their revisits in the mission (its own target when none is
    # found). Set here every time, never inherited from its first plan (a resumed calculation reads that plan back
    # from its checkpoint, written before these totals: the key was missing there, stale in a fresh run)
    est = {r["id"]: r["rr_est_mission_s"] for r in results if r["status"] == "OK"}
    for r in results:
        if r["status"] == "RELIEVED":
            by = [est[b] for b in r.get("relieved_by", []) if b in est]
            r["rr_est_mission_s"] = max(by) if by else r["rr_target_s"]
    # overlaps (only among sectors actually computed, in case of an early cancellation)
    warn = [f"sectors {a} / {b} share {ov:.3f} sr: each is budgeted independently there -- fine for intentional "
            f"layered coverage (different RCS/range/RR on the same sky), check for a duplicated requirement if not"
            for a, b, ov in overlaps(sph.d_omega, masks)] + frame_alerts
    # tracking margin: power left after search (the S and Ku arrays only share the face's electrical power)
    for k, v in tot.items():
        p_avail_w = max(0.0, 1.0 - v["energy_fraction"]) * p_avg_max
        v["power_margin"] = 1.0 - v["energy_fraction"]
        v["p_available_kW"] = p_avail_w / 1e3
        v["ku_duty_pct"] = 100.0 * p_avail_w * rm.BAND_KU.pae_sat / rm.BAND_KU.p_pk_total_w
        v["time_margin_s"] = 1.0 - v["time_fraction"]      # S-band TX time only; Ku is a separate array
        if v["positions"] <= 0:
            continue
        if v["time_fraction"] > 1.0:       # energy: the ship total is shared (step 4.1), judged in the budget
            warn.append(f"face F{k + 1} over-subscribed: time on air {100 * v['time_fraction']:.0f} % "
                        f"(RR stretched x{dil[k]:.2f})")
        # step 5.3: the tracking margin alert (track_margin_warn) is the load ceiling of the verdict (radar/plan/validation.py)
    out = {"global": {"eps_min_deg": eps_min, "eps_max_deg": eps_max, "face_elec_mw": elec, "face_elec_cap_mw": cap,
                      "face_elec_avail_kW": p_avg_max / 1e3, "objective": "max(energy,time)",
                      "bin_deg": BIN_DEG, "max_wf_per_sector": MAX_WF_PER_SECTOR,
                      "sky_bodies": [b["id"] for b in (sky or {}).get("bodies", [])],
                      "sky_galactic": skym.parse(sky).galactic},
           "cancelled": cancelled,
           "sectors": results,
           "faces_total": {str(k): {kk: round(vv, 4) for kk, vv in v.items()} for k, v in tot.items()},
           "warnings": warn}
    if framed:   # step 3.0: the navigation used and each sector's frame (absent for a ship-frame mission)
        out["global"]["nav"] = frames.parse_nav(g.get("nav")).summary()
        fr = {sec["id"]: sec.get("frame", "ship") for sec in sectors}
        for r in results:
            r["frame"] = fr[r["id"]]
    from radar.track import tracking  # imported here: core.tracking imports this module
    out["tracking"] = tracking.budget(mission, out)
    warn.extend(out["tracking"].pop("warnings"))
    pgr.phase_now(f"assembly {pgr.assembly()} - other budgets" if pgr.assembly() else "other budgets", 0, 1)
    from radar.plan import compute  # step 4.4: data, beams, processing load, power, latency
    out["compute"] = compute.budget(mission, out)
    warn.extend(out["compute"]["flags"])
    from radar.plan import allocation  # step 5.2: the ship's resources shared by the faces (final rule, R3a)
    out["power_allocation"] = allocation.allocate_rule(mission, out)
    warn.extend(out["power_allocation"]["flags"])
    _energy_verdict(out)
    from radar.track import repoint  # step 4.5: navigation pointing error, migration between faces
    out["repointing"] = repoint.budget(mission, out)
    warn.extend(out["repointing"]["flags"])
    from radar.plan import scheduler  # step 4.3: the tasks of each face in time
    out["scheduler"] = scheduler.schedule(mission, out)
    warn.extend(out["scheduler"]["flags"])
    return out

def ranges_at_rr(sec: dict, r: dict, eps_min: float, eps_max: float, sky: Optional[dict] = None) -> Optional[list]:
    """Step 5.2 (P4, a): per wf_by_bin group of a sector result, the range at the worst bin of the group with the plan
    kept (frequency, lattice, waveform per bin) and the sector's own revisit and false-alarm settings (the margin reuse
    passes the real revisit, false alarms frozen per second); full pulse, as range_km_at_bin_max."""
    choice = r.get("_choice")
    if choice is None:
        return None
    sph = _sphere(eps_min, eps_max)
    x = _freq_ranges(dict(sec, _grid_spacing=r["beam_spacing_hpbw"]), sph, sph.mask(sec), r["frequency"]["freq_ghz"],
                     sky, candidate_waveforms(sec, sky), sector_target(sec), exclusions_s(sec))
    if x is None:
        return None
    Pc, _, rmat, _, _, _, col_bin, r_cols = x
    pt = Pc.sum(axis=0)
    rw = np.broadcast_to(np.asarray(r_cols, dtype=float), pt.shape)
    col_bin = np.asarray(col_bin)
    choice = np.asarray(choice)
    rb = np.full(len(choice), np.nan)
    for b in np.flatnonzero(choice >= 0):
        cols = np.flatnonzero((col_bin == b) & (pt > 0))
        if len(cols):
            rb[b] = rmat[choice[b], cols[int(np.argmax(rw[cols]))]]   # the most demanding column, as _plan_to_bins
    out = []
    for lo in range(0, len(choice), BIN_DEG):
        bins = [i for i in range(lo, min(lo + BIN_DEG, len(choice))) if choice[i] >= 0]
        if bins:
            v = rb[bins[-1]]
            out.append(round(float(v)) if np.isfinite(v) else None)
    return out


def _energy_verdict(out: dict) -> None:
    """Step 5.2 (P6, user, 26 October 2026; pass R3a, user, 10 November 2026): the energy load of a face in the verdict
    is the draw its plan asks at full service over its own limit (feeder, or the operator's cap), the final rule
    deciding what is served (power_allocation "partial"); the ship's pool is the ship row. The other resources of the
    verdict (time, heat) are unchanged."""
    from radar.track import tracking
    pa = out.get("power_allocation", {}).get("faces", {})
    trk = out.get("tracking", {})
    for k, f in trk.get("faces", {}).items():
        a = pa.get(k)
        if a is None:
            continue
        loads = {"e": float(a["load"]), "ts": float(f["total_s_time"]), "tk": float(f["total_ku_time"]),
                 "heat": float(f["heat_load"])}
        worst = max(loads, key=loads.get)
        f.update({"total_energy": loads["e"], "load": loads[worst], "binding": tracking._RES_NAME[worst],
                  "status": "OK" if loads[worst] <= 1.0 else "OVER-SUBSCRIBED", "alloc_MW": float(a["alloc_MW"]),
                  "p_left_kW": max(0.0, float(a["cap_MW"]) - float(a["need_MW"])) * 1e3})
        if worst == "e" and loads["e"] > 1.0:
            trk.setdefault("advice", []).append(
                f"face F{int(k) + 1}: needs {float(a['need_MW']):.2f} MW, its limit is {float(a['cap_MW']):.2f} MW "
                f"(feeder or operator cap; the final rule serves {float(a['alloc_MW']):.2f} MW): lower its load or "
                f"its revisits, or raise its cap")


def _couplings(mission: dict, out: dict) -> Dict[str, dict]:
    """Per sector, the coupling keys of the next pass (step 5.2): the eclipse of the common S slots when above
    scheduler.eclipse_flag_db (below, reported only, as before), and the Ku energy of confirming one false alarm when
    the false alarms depend on the waveform (fa_mode 'pfa_cell'; with 'fa_rate' their number per revisit is fixed).
    Return on 3.2 / 5.2 from step 5.4 (user, 28 October 2026): the eclipse is the probability that an echo is lost
    whole, the share of the common S slots ("_eclipse_rho"), whatever its mean loss; scheduler.eclipse_flag_db only
    flags it."""
    rho = float((out.get("scheduler") or {}).get("slots", {}).get("S", 0.0))
    keys: Dict[str, dict] = {}
    trk = {t["id"]: t for t in out.get("tracking", {}).get("sectors", [])}
    p_ref = float(out["global"]["face_elec_avail_kW"]) * 1e3
    for r in out["sectors"]:
        if r.get("status") != "OK":
            continue
        k: Dict[str, float] = {}
        if rho > 0.0:
            k["_eclipse_rho"] = round(rho, 6)
        t = trk.get(r["id"])
        if rm.FA_MODE != "fa_rate" and t is not None:
            e_rr = sum(float(f.get("energy_fraction", 0.0)) for f in (t.get("confirmation") or {}).get("faces", {}).values())
            n = float(t.get("false_alarms_per_rr", 0.0)) + 1.0
            if e_rr > 0:
                k["_fa_energy_J"] = round(e_rr * p_ref * float(r["rr_target_s"]) / n, 3)
        keys[r["id"]] = k
    return keys


def _mission_choice(out: dict) -> Dict[str, Tuple[float, float]]:
    """Step 5.2 (B): per sector, the plan (frequency, spacing) among its own and its alternatives that lowers the most
    loaded face of the mission (energy and S time, the confirmation and tracking loads of the faces included), then
    the sum of the face loads, then its own cost; one sector at a time, the most loaded first. Returns the sectors
    whose choice changes."""
    e = np.zeros(4)
    t = np.zeros(4)
    for f, v in out.get("tracking", {}).get("faces", {}).items():
        e[int(f)] += v.get("confirm_energy", 0.0) + v.get("at_energy", 0.0) + v.get("burn_through_energy", 0.0)
        t[int(f)] += v.get("confirm_s_time", 0.0)
    plans = {}
    for r in out["sectors"]:
        if r.get("status") != "OK":
            continue
        fe = np.array([r["faces"].get(str(k), {}).get("energy_fraction", 0.0) for k in range(4)])
        ft = np.array([r["faces"].get(str(k), {}).get("time_fraction", 0.0) for k in range(4)])
        plans[r["id"]] = (fe, ft, r)
        e += fe
        t += ft

    def score(ee, tt):
        return (round(float(max(ee.max(), tt.max())), 9), round(float(ee.sum() + tt.sum()), 9))

    changes = {}
    for sid in sorted(plans, key=lambda x: -float(max(plans[x][0].max(), plans[x][1].max()))):
        fe, ft, r = plans[sid]
        base_e, base_t = e - fe, t - ft
        best = (score(e, t), float(max(fe.max(), ft.max())), None)
        for a in r.get("_alternatives", []):
            ae, at = np.array(a["fe"]), np.array(a["ft"])
            cand = (score(base_e + ae, base_t + at), float(a["objective"]), (a["freq_ghz"], a["spacing"]))
            if cand[:2] < best[:2]:
                best = cand
        if best[2] is not None:
            a = next(x for x in r["_alternatives"] if (x["freq_ghz"], x["spacing"]) == best[2])
            e, t = base_e + np.array(a["fe"]), base_t + np.array(a["ft"])
            plans[sid] = (np.array(a["fe"]), np.array(a["ft"]), r)
            changes[sid] = best[2]
    return changes


PEAK_BUDGETS = ("tracking", "compute", "power_allocation", "scheduler")    # kept from the peak assembly (Monte-Carlo)


def peak_absorption(mission: dict, out: dict, pk: dict) -> dict:
    """Just need (user, 12 November 2026): the test of the peak of targets. pk = the same plan assembled in the peak
    view (radar/track/tracking.py: every true detection of new_targets_per_rr + objects_per_rr confirmed, every track of
    n_targets updated, no margin reuse); the final rule serves the tiers in order, so the peak takes the margin back
    first (none is reused there), then sheds the P4 search (range, then revisit), never P1 (served before the targets).
    Absorbed when every confirmation, initiation and track of the peak is served (P2, P3) and the confirmation latency
    at the peak holds; the P4 volumes shed at the peak are reported (an alert, not a failure). "budgets": the peak's
    tracking, compute, allocation and scheduler (the Monte-Carlo verification draws the peak's arrivals on them)."""
    from radar.plan import allocation
    rule = (pk.get("power_allocation") or {}).get("rule") or {}
    secs = {s["id"]: s for s in mission.get("sectors", [])}
    sm = allocation.peak_summary(rule)
    shed, short, flags, late = sm["shed"], sm["short"], list(sm["flags"]), {}
    for sid, v in shed.items():
        rr0 = float(secs.get(sid, {}).get("rr_target_s", 0.0) or 0.0)
        v.update(rho=float(v.get("rho") or 1.0), rr_tenable_s=float(v.get("rr_tenable_s") or rr0), rr_asked_s=rr0)
    for s in (pk.get("scheduler") or {}).get("sectors", []):
        q, req = s.get("latency_q95_s"), s.get("latency_required_s")
        if q is None or req is None:
            continue
        late[s["id"]] = {"latency_q95_s": float(q), "latency_required_s": float(req)}
        if float(q) > float(req) * (1.0 + 1e-9):
            flags.append(f"peak of targets not absorbed: {s['id']} confirmation latency {float(q):.3g} s at the peak "
                         f"(95 %), above the {float(req):.3g} s required")
    new = sorted(set(pk.get("warnings", [])) - set(out.get("warnings", [])))
    absorbed = not short and all(v["latency_q95_s"] <= v["latency_required_s"] * (1.0 + 1e-9) for v in late.values())
    targets = {}
    for sid, sec in secs.items():
        n_new = float(sec.get("new_targets_per_rr", 1.0)) + float(sec.get("objects_per_rr", 0.0))
        n_tr = float(sum(float(b.get("n_targets", 0.0)) for b in sec.get("tracking", []) or []))
        targets[sid] = {"new_per_rr": n_new, "n_targets": n_tr}
    return {"status": "ABSORBED" if absorbed else "NOT_ABSORBED", "allocation_status": rule.get("status"),
            "targets": targets, "shed": shed, "short": short, "latency": late, "flags": flags,
            "warnings_at_peak": [f"at the peak: {w}" for w in new],
            "budgets": {k: pk.get(k) for k in PEAK_BUDGETS}}


def peak_out(out: dict) -> Optional[dict]:
    """The result with the peak's budgets in place of the nominal ones (for the Monte-Carlo verification), or None."""
    pk = (out.get("peak") or {}).get("budgets")
    if not pk:
        return None
    return dict(out, **{k: v for k, v in pk.items() if v is not None})


def _confirm(mission: dict, sectors: List[dict], results: List[dict], out: dict, keep: Dict[str, dict], args: tuple,
             parallel: bool, cancel_cb, eps_min: float, eps_max: float, p_avg_max: float, sky: Optional[dict],
             stage_cb=None):
    """Pass R3c (user, 10 November 2026): confirmation of the rule by the exact computation. The rule assumes a cost
    proportional to the level m (range m^(1/4), then the revisit); a volume it does not serve in full is re-planned at
    rho x R and its revisit tenable (allocation.search_effect), the mission assembled again, and the rule's level on
    that plan read back: below 1, the plan is still too dear; for a volume already re-planned, a probe lets it rise
    above 1 (h_max: up to the plan asked) to find whether it was cut too much. rho and the revisit are corrected from
    the level (cost ~ R^n, n = 4 then the secant of the volume's last two plans; ~ 1 / RR once the range is at
    rho_min; aimed CONFIRM_TOL / 2 low), at most CONFIRM_REPLANS re-plannings, until the plan fits
    under the load ceiling with at most CONFIRM_TOL of room (probe level in [1, 1 + CONFIRM_TOL]); a
    volume that can hold its request again gets its first plan back. The result of a re-planned volume keeps what was
    asked ("_range_asked_km", "_rr_asked_s") and what it was planned for ("_rho", "_rr_tenable_s")."""
    from radar.plan import allocation
    secs = {sec["id"]: sec for sec in sectors}
    first = {r["id"]: r for r in results}
    state: Dict[str, Tuple[float, float]] = {}
    seen: Dict[str, Tuple[float, float]] = {}        # per volume, the last (rho planned, level read) at the revisit asked
    history, converged, cancelled = [], True, False
    n_rep = rules.confirm_replans() if rules.active() else CONFIRM_REPLANS     # rule-based planner P3: one shot
    for it in range(n_rep + 1):
        demands, b, _its = allocation.exact_demands(mission, out)
        for d in demands:
            if d.kind == "search" and d.label == f"search {d.sector}" and d.sector in state:
                rho_a, rr_a = state[d.sector]
                d.h_max = rr_a / (rho_a ** 4 * float(secs[d.sector]["rr_target_s"]))   # the plan asked / this one
        rule = allocation.solve(demands, b) if state else out["power_allocation"]["rule"]
        want = {}
        for rec in rule.get("demands", []):
            sid = rec.get("sector")
            if rec.get("kind") != "search" or rec.get("label") != f"search {sid}" or sid not in secs:
                continue
            m = float(rec["level"])
            # held: a volume never cut is served in full; a re-planned one fits under the ceiling with at most
            # CONFIRM_TOL of room left (the probe); the target is aimed CONFIRM_TOL / 2 low, so that the plans
            # converge from below the ceiling
            if (sid not in state and m >= 1.0 - 1e-6) or (sid in state and 1.0 - 1e-6 <= m <= 1.0 + CONFIRM_TOL):
                continue
            rr0 = float(secs[sid]["rr_target_s"])
            rho_a, rr_a = state.get(sid, (1.0, rr0))
            n = 4.0                       # cost ~ R^n: n = 4 at first, then the secant of the last two plans (the
            prev = seen.get(sid)          # fixed costs per position and the false alarms make it lower)
            if prev is not None and rr_a == rr0 and abs(rho_a - prev[0]) > 1e-9 and m > 0 and prev[1] > 0:
                n = min(8.0, max(1.0, math.log(prev[1] / m) / math.log(rho_a / prev[0])))
            if rr_a == rr0:
                seen[sid] = (rho_a, m)
            target = rho_a * (m * (1.0 - CONFIRM_TOL / 2)) ** (1.0 / n) if m > 0 else 0.0
            if rr_a == rr0 and target >= allocation.RHO_MIN:
                rho, rr = min(1.0, target), rr0
            else:                         # range at its floor: the revisit gives way (cost ~ 1 / RR)
                rho, rr = allocation.search_effect(min(1.0, m * rho_a ** 4 * rr0 / rr_a * (1.0 - CONFIRM_TOL / 2)), rr0)
            if abs(rho - rho_a) <= 1e-6 and abs(rr - rr_a) <= 1e-6 * rr0:
                continue
            want[sid] = (rho, rr)
        if not want:
            break
        if it == n_rep:
            converged = False
            break
        todo = []
        for sid, (rho, rr) in want.items():
            if rho >= 1.0 - 1e-9 and rr <= float(secs[sid]["rr_target_s"]) * (1.0 + 1e-9):
                state.pop(sid, None)                       # the request holds again: its first plan
                continue
            state[sid] = (rho, rr)
            todo.append(dict(secs[sid], **keep.get(sid, {}), range_km=float(secs[sid]["range_km"]) * rho,
                             rr_target_s=rr))
        history.append({"pass": it + 1, "re-planned": {sid: {"rho": v[0], "rr_tenable_s": v[1]}
                                                       for sid, v in want.items()}})
        if stage_cb is not None:
            stage_cb(f"Allocation confirmation, re-planning {it + 1} of at most {CONFIRM_REPLANS}: "
                     + ", ".join(f"{sid} at {100 * v[0]:.0f} % of its range" for sid, v in sorted(want.items())))
        new = {}
        if todo:
            if parallel and len(todo) > 1:
                again, cancelled = _run_parallel(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky=sky)
            else:
                again, cancelled = _run_sequential(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky)
            for r in again:
                rho, rr = state[r["id"]]
                new[r["id"]] = dict(r, _rho=rho, _rr_tenable_s=rr, _range_asked_km=float(secs[r["id"]]["range_km"]),
                                    _rr_asked_s=float(secs[r["id"]]["rr_target_s"]))
        results = [new.get(r["id"], first[r["id"]] if r["id"] in want and r["id"] not in state else r)
                   for r in results]
        out = _assemble(mission, sectors, results, cancelled, *args)
        if cancelled:
            break
    out["confirmation"] = {"replans": len(history), "max_replans": n_rep, "converged": converged,
                           "history": history,
                           "volumes": {sid: {"rho": v[0], "rr_tenable_s": v[1]} for sid, v in state.items()}}
    if not converged and not rules.active():     # (rules: one re-planning by design, P3)
        out["warnings"].append(f"allocation confirmation not converged after {n_rep} exact re-plannings "
                               f"({'tool.rules' if rules.active() else 'tool.global_opt'}.confirm_replans): the last "
                               f"plans are kept")
    return results, out, cancelled


def _compute_replan(mission: dict, sectors: List[dict], results: List[dict], out: dict, args: tuple, parallel: bool,
                    cancel_cb, eps_min: float, eps_max: float, p_avg_max: float, sky: Optional[dict], stage_cb=None):
    """PROC-B, decision 8 (user 14 December 2026): after the plans, a face whose compute is still above its planning
    limits (compute.budget "limits" > 1: rounding, a volume spilling onto a neighbour face, the Ku looks) gets ONE
    re-plan of its most costly search volume in the resource(s) over, the volume's share of that face reduced by the
    excess (its use of the face minus the excess, in fractions of the face's limit); the face stays flagged by the
    budget when still over. Returns (sectors with the reduced shares, results, assembly, cancelled, the re-plans)."""
    from radar.plan import compute
    secs = {s["id"]: s for s in sectors}
    ok = {r["id"] for r in results if r.get("status") == "OK"}
    new_share: Dict[str, List[float]] = {}
    done: List[dict] = []
    for kk, fc in sorted(((out.get("compute") or {}).get("faces") or {}).items()):
        over = {q: float(v) - 1.0 for q, v in (fc.get("limits") or {}).items() if float(v) > 1.0 + 1e-9}
        uses = {sid: u for sid, u in (fc.get("sectors") or {}).items() if sid in secs and sid in ok}
        if not over or not uses:
            continue
        sid = max(sorted(uses), key=lambda s_: max(float(uses[s_].get(q, 0.0)) for q in over))
        k = int(kk)
        cur = new_share.get(sid) or list(compute.share_of(secs[sid]))
        cur[k] = max(1e-6, min(cur[k], min(float(uses[sid].get(q, 0.0)) - ex for q, ex in over.items())))
        new_share[sid] = cur
        done.append({"face": k, "sector": sid, "over": over, "share": cur[k]})
    if not new_share:
        return sectors, results, out, False, done
    sectors = [dict(s, _compute_share=new_share[s["id"]]) if s["id"] in new_share else s for s in sectors]
    todo = [s for s in sectors if s["id"] in new_share]
    if stage_cb is not None:
        stage_cb("Compute: a face above its limits, re-planning " + ", ".join(sorted(new_share))
                 + " with a reduced share of it")
    if parallel and len(todo) > 1:
        again, cancelled = _run_parallel(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky=sky)
    else:
        again, cancelled = _run_sequential(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky)
    new = {r["id"]: r for r in again}
    results = [new.get(r["id"], r) for r in results]
    out = _assemble(mission, sectors, results, cancelled, *args)
    return sectors, results, out, cancelled, done


def run(mission: dict, progress_cb=None, cancel_cb=None, workers: Optional[int] = None, keep_plans: bool = False,
        stage_cb=None, _reuse: Optional[Dict[str, dict]] = None,
        _relieved: Optional[Dict[str, dict]] = None, progress_file: Optional[str] = None,
        diagnostics: bool = True, checkpoint_dir: Optional[str] = None, _stop_after: Optional[int] = None) -> dict:
    """The exact calculation (_run_top). checkpoint_dir (P7, user 7 December 2026, infra/checkpoint.py): every part
    of the work written there as soon as it is done (each sector's plan, each assembly, the relief, the
    redundancies); a new run of the same calculation (same mission, parameters, model and options) resumes after
    the last part done, with the same result; the folder removed once the calculation has ended (not cancelled);
    None: no checkpoints. _stop_after (tests): an interruption after that many parts written.
    cancel_cb is also polled inside the mission-level passes (P5, user
    7 December 2026: infra/progress.check_cancel in every assembly and every long loop): a stop asked there ends the
    calculation within one assembly, with {"cancelled": True, "sectors": []} (the sectors' own cancel, between
    sectors, still gives the partial result)."""
    prev = pgr.get_cancel()
    if cancel_cb is not None:
        pgr.set_cancel(cancel_cb)
    own_ck = checkpoint_dir is not None and ckp.active() is None     # (a nested run uses the outer one's)
    resumed = 0
    if own_ck:
        validity = ckp.fingerprint(mission, {"diagnostics": diagnostics, "keep_plans": keep_plans,
                                             "reuse": sorted(_reuse or {}), "relieved": sorted(_relieved or {})})
        resumed = ckp.saved_parts(checkpoint_dir, validity)
        ckp.start(checkpoint_dir, validity, _stop_after)
    try:
        use_rules = rules.is_rules(mission)
        if rules.is_light(mission):
            from radar.track import tracking as _trk     # LIGHT lever 4: the Ku budgets of a previous plan forgotten
            _trk.light_reset()
        with rules.running(use_rules, rules.is_light(mission)):   # rule-based planner: the allocation reads it (P3)
            out = _run_top(mission, progress_cb, cancel_cb, workers, keep_plans, stage_cb, _reuse, _relieved,
                           progress_file, diagnostics, resumed)
        if use_rules:                                  # (the result says which planner made it; an exact's says
            out["planner"] = {"kind": rules.kind_of(mission)}     # nothing: its format unchanged)
        if own_ck and not out.get("cancelled"):
            ckp.stop()
            ckp.clear(checkpoint_dir)               # (P7: the calculation ended, its parts no longer needed)
        if os.environ.get("RADAR_LATTICE_STATS"):  # (B1 development: reuse of the lattice counts, this process)
            st = LATTICE_STATS
            print(f"[lattice] calls {st['calls']}, reused {st['hits']} "
                  f"({100.0 * st['hits'] / max(st['calls'], 1):.1f} %), lattice build {st['build_s']:.1f} s "
                  f"(this process; RADAR_MAX_WORKERS=1 for the whole run)", flush=True)
        return out
    except pgr.Cancelled:
        if prev is not None:                      # (a nested run: the outer one answers)
            raise
        return {"cancelled": True, "sectors": [], "warnings": ["cancelled during a mission-level pass"]}
    finally:
        pgr.set_cancel(prev)
        if own_ck:
            ckp.stop()


def _run_top(mission: dict, progress_cb=None, cancel_cb=None, workers: Optional[int] = None, keep_plans: bool = False,
             stage_cb=None, _reuse: Optional[Dict[str, dict]] = None,
             _relieved: Optional[Dict[str, dict]] = None, progress_file: Optional[str] = None,
             diagnostics: bool = True, resumed: int = 0) -> dict:
    """The exact calculation (_run). progress_file (Documentation/radar/Exact_calculation_progress_specification.md):
    the progress events written there (infra/progress.py: the sectors and their frequency batches and plan, each
    mission-level pass), the measured durations kept at the end for the next calculation; None: no events, the
    calculation as before (the results never depend on it). diagnostics False (decision I6 b of the radar in the
    loop, user 6 December 2026): neither the saturation table (with its critique) nor the redundancies, the
    operator's diagnostics the plan never depends on (the verdict then lacks their summary and advice)."""
    if not progress_file:
        return _run(mission, progress_cb, cancel_cb, workers, keep_plans, stage_cb, _reuse, _relieved,
                    diagnostics=diagnostics)
    open(progress_file, "w", encoding="utf-8").close()
    tracker = pgr.Tracker(progress_file, {})
    pgr.set(progress_file)
    mkey = pgr.part_key("mission", mission.get("sectors"))
    g0 = mission.get("global", {}) or {}                # P8: the options that change the duration, first
    pgr.options(f"Options: saturation table {'ON (long)' if g0.get('compute_saturation') and diagnostics else 'OFF'}"
                + (f"  ·  resumed: {resumed} parts done by the interrupted run" if resumed else ""))
    want_sat = bool(g0.get("compute_saturation")) and diagnostics
    exp = [(k, lab) for k, lab in pgr.stages(mkey)   # the passes of the last calculation of this mission (else of
           if want_sat or "Saturation table" not in k]   # the last calculation: P9); the table only when asked
    if want_sat and not any("Saturation table" in k for k, _ in exp):
        exp.append(("stage|Saturation table", "Saturation table"))
    for key, label in exp:
        pgr.expect(key, label)
    state = {"key": None, "relief": False, "rerun": False}

    def staged(text: str) -> None:
        name = str(text).split(":")[0].strip()
        if name == "Relief":
            state["relief"] = True
        elif name == "Assembly" and state["relief"]:   # the relief pass computes the mission again (its own
            state["rerun"] = True                      # assembly): its passes apart
        if state["rerun"] and name != "Relief":
            name = "Relief re-run - " + name
        key = "stage|" + name
        if key != state["key"]:
            if state["key"]:
                pgr.end(state["key"])
            pgr.begin(key, name)
            pgr.current(key)                         # (P9: its counters, this thread)
            state["key"] = key
        if stage_cb is not None:
            stage_cb(text)
    try:
        out = _run(mission, progress_cb, cancel_cb, workers, keep_plans, staged, _reuse, _relieved, _prog=True,
                   diagnostics=diagnostics)
        if state["key"]:
            pgr.end(state["key"])
        pgr.current(None)
        if not out.get("cancelled") and not resumed:      # (a resumed run's durations are not the work's)
            tracker.finish(mission_key=mkey)
    finally:
        pgr.set(None)
    return out


def _run(mission: dict, progress_cb=None, cancel_cb=None, workers: Optional[int] = None, keep_plans: bool = False,
         stage_cb=None, _reuse: Optional[Dict[str, dict]] = None,
         _relieved: Optional[Dict[str, dict]] = None, _prog: bool = False, diagnostics: bool = True) -> dict:
    """progress_cb(done, total, sector_id) is called after each sector (optional, e.g. for a UI
    progress bar). cancel_cb() is polled between sectors (every 0.2 s in parallel mode); if it returns True,
    run() stops early and returns the partial result with "cancelled": True (sectors not computed are absent).
    workers: None = automatic (parallel from PARALLEL_MIN_SECTORS sectors), 1 = sequential, > 1 = parallel.
    Step 3.0: the volumes and the sky are first turned into the ship frame with the mission navigation (radar/rf/frames.py).
    keep_plans (step 5.4): the waveform plan of each sector stays under "_plan" (Python objects, not JSON) for the
    Monte-Carlo verification (radar/plan/montecarlo.py)."""
    framed = frames.uses_frames(mission)
    from infra import mission as _md  # 6.4-DI: the peak bracket of the volumes with n_targets_peak
    _md.normalise_tracking(mission, migrate=False)   # (in place: the consumers after the run read the same)
    mission, frame_alerts = frames.resolve(mission)
    mission = with_spectrum(mission)                 # step 3.1: the S exclusions seen by every sector
    use_rules = rules.is_rules(mission)              # rule-based planner: every sector marked (P2)
    if use_rules:
        mission = rules.mark(mission, rules.is_light(mission))
    g = mission.get("global", {})
    eps_min, eps_max = g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0)
    # step 4.1 (A): the faces share the ship total; the optimiser weighs energy against time with the REFERENCE
    # allocation (ship total / 4 = rm.FACE_ELEC_POWER_MW, derived since V6.58.0); the mission's face_elec_mw is an optional cap per face
    cap = g.get("face_elec_mw") or None                # 0 / absent = no cap
    elec = rm.FACE_ELEC_POWER_MW
    p_avg_max = rm.face_elec_avail_w(elec)
    sky = g.get("sky")
    skym.parse(sky)                  # refuses an invalid sky before any work
    sectors = mission["sectors"]
    # PROC-B (decision 6, user 14 December 2026): each volume's share of the faces' compute limits, in proportion to its
    # positions on them, before any plan (read by the waveform choice: compute_need)
    shares = compute_shares(sectors, _sphere(eps_min, eps_max))
    sectors = [dict(s, _compute_share=shares[s["id"]]) for s in sectors]
    parallel = (len(sectors) >= PARALLEL_MIN_SECTORS) if workers is None else workers > 1
    masks: Dict[str, np.ndarray] = {}
    to_mask = iter(sectors)

    def build_next_mask() -> bool:   # overlap-check masks, built while the workers run
        sec = next(to_mask, None)
        if sec is None:
            return False
        masks[sec["id"]] = _sphere(eps_min, eps_max).mask(sec)
        return True

    reuse = _reuse or {}                             # (the relief pass: the volumes it leaves alone not planned again)
    todo0 = [sec for sec in sectors if sec["id"] not in reuse]
    progs = None
    if _prog:                                       # the sectors to come, with a size for a first estimate
        progs = []
        for i_, sec in enumerate(todo0):
            key = pgr.part_key("sector", sec)
            label = f"Sector {sec['id']} ({i_ + 1}/{len(todo0)})"
            m_ = masks.setdefault(sec["id"], _sphere(eps_min, eps_max).mask(sec))
            pgr.expect(key, label, float(np.count_nonzero(m_)) * float(sec.get("range_km", 1000.0)) / 1000.0)
            progs.append((pgr.path(), key, label))
    if parallel and len(todo0) > 1:
        results, cancelled = _run_parallel(todo0, eps_min, eps_max, p_avg_max, progress_cb, cancel_cb,
                                           idle=build_next_mask, sky=sky, progs=progs)
    else:
        results, cancelled = _run_sequential(todo0, eps_min, eps_max, p_avg_max, progress_cb, cancel_cb, sky, progs)
    if reuse:
        got = {r["id"]: r for r in results}
        results = [reuse[sec["id"]] if sec["id"] in reuse else got[sec["id"]] for sec in sectors
                   if sec["id"] in reuse or sec["id"] in got]
    # a volume relieved in full (user, 11 November 2026): no search of its own, but its targets still appear and must
    # be confirmed and tracked (P2, P3): "RELIEVED", with its own plan's frequency and lattice for the Ku budget
    for i_, r_ in enumerate(results):
        rel = (_relieved or {}).get(r_["id"])
        if rel is not None and r_.get("status") != "OK":
            first = rel.get("first") or {}
            if first.get("status") != "OK":            # (no plan of its own either: nothing to confirm with)
                continue
            # its own plan kept for the Ku budget (frequencies, scan groups); its search costs nothing (faces empty)
            results[i_] = dict(first, status="RELIEVED", relieved_by=list(rel.get("by", [])), faces={},
                               positions_total=0.0,
                               note="need met by " + ", ".join(rel.get("by", [])) + " (relief): no search of its own")
    first_plans = {r["id"]: r for r in results}       # (the sectors' own plans, before the global passes)
    sph = _sphere(eps_min, eps_max)
    done_ids = {r["id"] for r in results}
    for sec in sectors:   # masks not built yet (sequential run, or workers faster than the main process)
        if sec["id"] in done_ids and sec["id"] not in masks:
            masks[sec["id"]] = sph.mask(sec)
    masks = {sec["id"]: masks[sec["id"]] for sec in sectors if sec["id"] in done_ids}   # mission order
    args = (masks, eps_min, eps_max, elec, cap, p_avg_max, sky, framed, frame_alerts)
    if stage_cb is not None and not cancelled:       # (user, 6 December 2026: 6 min said nothing on a mission)
        stage_cb("Assembly: the volumes' plans put together on the faces, couplings between the volumes and the "
                 "mission's choice")
    out = _assemble(mission, sectors, results, cancelled, *args)
    compute_replan: List[dict] = []
    if not cancelled:                                # PROC-B (decision 8): a face still above its compute limits
        sectors, results, out, cancelled, compute_replan = _compute_replan(
            mission, sectors, results, out, args, parallel, cancel_cb, eps_min, eps_max, p_avg_max, sky, stage_cb)
        if compute_replan:
            first_plans.update({r["id"]: r for r in results if r["id"] in {x["sector"] for x in compute_replan}})
    # step 5.2: global optimiser, a fixed point over the search plans and the budgets (at most GOPT_MAX_ITER passes):
    # the couplings (eclipse, false-alarm confirmation) and the mission-level choice re-plan only the sectors they move
    history, applied = [], {sec["id"]: {} for sec in sectors}
    n_passes = rules.global_passes() if use_rules else GOPT_MAX_ITER
    for it in range(1, n_passes):
        if cancelled:
            break
        keys = _couplings(mission, out)
        choice = {} if use_rules else _mission_choice(out)   # (rules: no mission-level choice of plans, a search)
        redo = {}
        for sec in sectors:
            sid = sec["id"]
            k = dict(keys.get(sid, {}))
            if sid in choice:
                k["_force_plan"] = choice[sid]
            if k != applied.get(sid, {}) and (k or applied.get(sid)):
                redo[sid] = k
        if not redo:
            break
        history.append({"pass": it + 1, "re-planned": sorted(redo), "mission_choice": sorted(choice),
                        "couplings": {sid: {x: v for x, v in k.items() if x != "_force_plan"} for sid, k in redo.items()}})
        todo = [dict(sec, **redo[sec["id"]]) for sec in sectors if sec["id"] in redo]
        if stage_cb is not None:                     # (user, 11 November 2026: the dialog said nothing meanwhile)
            stage_cb(f"Global optimisation, pass {it + 1} of at most {GOPT_MAX_ITER}: re-planning "
                     f"{', '.join(sorted(redo))} (couplings between the volumes)")
        if parallel and len(todo) > 1:
            again, cancelled = _run_parallel(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky=sky)
        else:
            again, cancelled = _run_sequential(todo, eps_min, eps_max, p_avg_max, None, cancel_cb, sky)
        new = {r["id"]: r for r in again}
        for r in results:              # step 5.2 (P5): a forced plan evaluates one centre; its table stays the search's
            n = new.get(r["id"])
            if (n is not None and "_force_plan" in redo[r["id"]] and r.get("flight_table") and n.get("status") == "OK"
                    and n.get("flight_table")):
                n["flight_table"] = _merge_flight_table(r["flight_table"], n["flight_table"])
        results = [new.get(r["id"], r) for r in results]
        applied.update(redo)
        out = _assemble(mission, sectors, results, cancelled, *args)
    out["global_opt"] = {"passes": 1 + len(history), "max_passes": n_passes, "history": history,
                         "converged": len(history) < n_passes - 1}
    if not cancelled:                        # final allocation rule, pass R3c: the degraded volumes re-planned
        keep = {sid: {x: v for x, v in k.items() if x != "_force_plan"} for sid, k in applied.items()}
        if stage_cb is not None:
            stage_cb("Allocation: checking that the resources hold every volume")
        results, out, cancelled = _confirm(mission, sectors, results, out, keep, args, parallel, cancel_cb,
                                           eps_min, eps_max, p_avg_max, sky, stage_cb)
    # step 5.2 (P4, P7): the margin the mission leaves is reused to shorten the revisits (realloc_mode PRIO_SEARCH),
    # up to the load ceiling; a face above the ceiling eats its safety reserve (alert)
    # just need (user, 12 November 2026): this run is in the mission's targets view, nominal by default (no target
    # present, radar/track/tracking.py): the spare the search reuses is what the radar has while no target comes
    from radar.plan import margin
    if not cancelled:
        out["warnings"].extend(margin.ceiling_flags(mission, out))
    if not cancelled and margin.realloc_mode(mission) == "PRIO_SEARCH":
        if stage_cb is not None:
            stage_cb("Reallocation: the spare shortens the search revisits (PRIO_SEARCH)")
        keep = {sid: {x: v for x, v in k.items() if x != "_force_plan"} for sid, k in applied.items()}
        mr = margin.reuse(mission, out,
                          lambda mis, res: _assemble(mis, mis["sectors"], res, cancelled, *args),
                          lambda sec, r: ranges_at_rr(dict(sec, **keep.get(sec["id"], {})), r, eps_min, eps_max, sky))
        out["margin_reuse"] = mr
        out["warnings"].extend(mr["flags"])
    from radar.plan import redundancy as _red
    if not cancelled and _red.RELIEF_ON and not any(s.get("_relief") for s in sectors):
        # A and B (user, 11 November 2026): the directions of a volume whose need a volume of the same or higher
        # priority meets, with what this run serves it, taken out of its budget; the volumes relieved planned again
        # (the others' own plans kept), the global passes and the allocation on the new set
        from radar.plan import redundancy
        if stage_cb is not None:                     # (user, 11 November 2026: the steps after the saturation table
            stage_cb("Relief: does a volume already meet another's need, with what it is served")   # said nothing)
        plans = {r["id"]: r["_plan"] for r in out["sectors"] if r.get("_plan")}
        vols = (out.get("confirmation") or {}).get("volumes") or {}
        served = {s["id"]: (float(vols.get(s["id"], {}).get("rho", 1.0)),
                            float(vols.get(s["id"], {}).get("rr_tenable_s", s["rr_target_s"]))) for s in sectors}
        try:
            rl = ckp.part("relief", lambda: redundancy.relief(sectors, sph, eps_min, eps_max, sky, g, served, plans))
        except pgr.Cancelled:                        # (a Cancel during the relief stops the run: user 11 December 2026)
            raise
        except Exception:  # noqa: BLE001 -- a relief the model refuses: the run as it is
            rl = {}
        if rl:
            if stage_cb is not None:
                stage_cb("Relief: " + ", ".join(f"{sid} without its {100 * v['share']:.0f} % served by "
                                                f"{', '.join(v['by'])}" for sid, v in sorted(rl.items()))
                         + ": planned again")
            ext: Dict[str, list] = {}                # coverer -> [(share of its positions, range it listens to)]
            for v in rl.values():
                for a_id, f_ in (v.get("listen") or {}).items():
                    ext.setdefault(a_id, []).append((f_, v.get("range_km", 0.0)))
            mis2 = dict(mission, sectors=[dict(s, _relief=rl[s["id"]]["code"]) if s["id"] in rl else s
                                          for s in sectors],
                        **{"global": dict(mission.get("global", {}), _listen_ext=ext)})
            out2 = run(mis2, None, cancel_cb, workers, keep_plans, stage_cb,
                       _reuse={sid: r for sid, r in first_plans.items() if sid not in rl},
                       _relieved={sid: {"by": v["by"], "first": first_plans.get(sid)} for sid, v in rl.items()},
                       diagnostics=diagnostics)
            # (the code: the calibration measures the estimate of the same relieved volume, b1, 12 November 2026)
            out2["relief"] = {sid: {"share": v["share"], "by": list(v["by"]), "code": v["code"]} for sid, v in rl.items()}
            out2.setdefault("warnings", []).extend(
                f"{sid}: {100 * v['share']:.0f} % of its volume served by {', '.join(v['by'])} (need met there): "
                f"taken out of its budget" for sid, v in sorted(rl.items()))
            return out2
    if not cancelled:                        # just need (user, 12 November 2026): the peak of targets, a test apart
        from radar.track import tracking as _trk
        if stage_cb is not None:
            stage_cb("Peak of targets: every target of new_targets_per_rr and n_targets present, same plan")
        keep = {sid: {x: v for x, v in k.items() if x != "_force_plan"} for sid, k in applied.items()}
        mis_pk = _trk.with_view(mission, _trk.PEAK)
        asm_pk = lambda mis, res: _assemble(mis, mis["sectors"], res, cancelled, *args)   # noqa: E731
        pk = asm_pk(mis_pk, out["sectors"])
        out["peak"] = peak_absorption(mission, out, pk)
        out["warnings"].extend(out["peak"]["flags"])
        # the saturation table (step 5.2 P7) only when the mission asks for it (user, 6 December 2026: never by
        # default, more than an hour on a two-volume mission; the plan never depends on it)
        want_sat = diagnostics and bool(g.get("compute_saturation", False))
        if stage_cb is not None and want_sat:
            stage_cb("Saturation table: how many more tracks than the peak each bracket could take")
        sat = None if not want_sat else margin.saturation(                              # step 5.2 (P7), at the peak
            mis_pk, pk, asm_pk,
            lambda sec, r: ranges_at_rr(dict(sec, **keep.get(sec["id"], {})), r, eps_min, eps_max, sky))
        if sat is not None:
            out["saturation"] = sat
            out["warnings"].extend(sat["flags"])
        if margin.realloc_mode(mission) == "PRIO_TRACK":       # step 5.2 (P7): the spare to the tracks present (the
            mr = margin.reuse_tracks(mis_pk, pk, asm_pk)     # peak's; with no track present it stays free)
            out["margin_reuse"] = mr
            out["warnings"].extend(mr["flags"])
    if not cancelled and diagnostics:        # step 5.3 (P3): "the plan of A holds the need of B", plans kept
        from radar.plan import redundancy
        if stage_cb is not None:
            stage_cb("Redundancy: which volumes already meet the need of others (with the plans kept)")
        plans = {r["id"]: r["_plan"] for r in out["sectors"] if r.get("_plan")}
        out["redundancy"] = ckp.part("redundancy", lambda: redundancy.in_plan(mission, plans, _sphere(eps_min, eps_max),
                                                                            out, _relieved))
        if stage_cb is not None:
            stage_cb("Verdict: the constraints table")
    if compute_replan:
        out["compute_replan"] = compute_replan
    from radar.plan import validation  # step 5.3 (P1): the verdict, one table of constraints
    real = (out.get("margin_reuse") or {}).pop("_real", None)     # (the state played with the reuse: its figures)
    out["verdict"] = validation.verdict(mission, out, real=real)
    for r in out["sectors"]:
        r.pop("_alternatives", None)
        r.pop("_choice", None)
        if not keep_plans:
            r.pop("_plan", None)
    return out


# ----------------------------------------------------------------------------- I/O
def load_mission(path: str) -> dict:
    if path.lower().endswith(".csv"):
        secs = []
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(r for r in fh if not r.lstrip().startswith("#")):
                s = {}
                for k, v in row.items():
                    if v is None or v == "":
                        continue
                    if k in ("id", "shape", "confirm_mode", "target_type", "fluctuation", "jammer_type", "frame",
                             "discriminate_against"):
                        s[k] = v
                    elif k in ("allow_ambiguous", "jammer_deceptive", "self_protection"):
                        s[k] = v.lower() == "true"
                    elif k == "search_priority":
                        s[k] = int(float(v))
                    elif k == "tracking":
                        s[k] = json.loads(v)      # AT range brackets, a JSON list in one column
                    else:
                        s[k] = float(v)
                secs.append(s)
        return {"global": {}, "sectors": secs}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def print_report(res: dict) -> None:
    g = res["global"]
    print("=" * 100)
    print(f" MISSION PRE-OPTIMISATION | eps window [{g['eps_min_deg']:.0f}, {g['eps_max_deg']:.0f}] deg | "
          f"per face: {g['face_elec_mw']} MW elec -> {g['face_elec_avail_kW']:.0f} kW for transmission (electrical)")
    print("=" * 100)
    for r in res["sectors"]:
        if r["status"] != "OK":
            print(f"[{r['id']}] {r['status']}: {r.get('note','')}")
            continue
        print(f"[{r['id']}] {len(r['wf_set'])} waveform(s)")
        for w in r["wf_set"]:
            print(f"     {w['name']}  theta {w['theta_lo_deg']:.0f}-{w['theta_hi_deg']:.0f} deg ({w['positions']:.0f} pos)  "
                  f"{w['freq_ghz']} GHz {w['integration']}  tau {w['tau_us']} us x N {w['n_pulses']} "
                  f"@ PRI {w['pri_ms']} ms  B {w['sig_bw_mhz']:.0f} MHz  TX {tx_label(w)}  dwell {w['dwell_ms']} ms  "
                  f"(Dopp. max {w['doppler_max_kHz']} kHz)")
        rg = r["range_km"]
        print(f"     Range: wanted {rg['requested']:.0f} km | worst scan {rg['at_worst_scan']} km | best scan {rg['at_best_scan']} km"
              f" | positions: {r['positions_total']:.0f} (lattice {r.get('beam_spacing_hpbw', rm.BEAM_SPACING_HPBW):g} "
              f"HPBW) | RX sidelobes {r['rx_sll_db']:g} dB, {r['rx_beams_per_position']:.1f} RX beams / position")
        tg = r["target"]
        print(f"     Target: {tg['type']} | RCS {tg['rcs_m2']:.4g} m2 (optics {tg['optics_rcs_m2']:.3g}) | {tg['fluctuation']} | "
              f"T0 {tg['t0_s']:.2f} s | depol {tg['depol_db']:g} dB | accel max {tg['accel_max_mps2']:g} m/s2")
        ev = r["environment"]
        env_txt = []
        if ev["burn_through_km"] is not None:
            env_txt.append(f"burn-through {ev['jammer_type']} {ev['burn_through_km']:.0f} km "
                           f"(best {ev['burn_through_best_km']:.0f} km)")
        if ev["faraday_deg"] is not None:
            env_txt.append(f"Faraday {ev['faraday_deg']['S']:.0f} deg S / {ev['faraday_deg']['Ku']:.1f} deg Ku (no "
                           f"detection loss, dual-pol)")
        if ev["objects_per_rr"]:
            env_txt.append(f"{ev['objects_per_rr']:g} objects to confirm per RR")
        if env_txt:
            print("     Environment: " + " | ".join(env_txt))
        sk = r["sky"]
        if sk["t_sys_budget_k"] is not None:
            print(f"     Sky (S): budget T_sys {sk['t_sys_budget_k']:.1f} K (cold sky {sk['t_sys_cold_k']:.1f} K, "
                  f"+{sk['rise_db']:.2f} dB) | blinded {sk['blinded_pct']:.2f} % | galactic {sk['galactic']} | "
                  f"ADC unsaturated beyond {r['s_min_unsaturated_range_km']:.1f} km")
        for k, fc in r["faces"].items():
            print(f"     face {k}: {fc['positions']:.0f} pos, theta<={fc['theta_max_deg']:.0f} deg | energy {100*fc['energy_fraction']:.1f} % "
                  f"| avg {fc['avg_power_kW']:.0f} kW elec | heat {fc['dissipation_kW']:.0f} kW | time on air "
                  f"{100*fc['time_fraction']:.2f} %")
        tti = r["time_to_impact_at_detection_s"]
        print(f"     RR: target {r['rr_target_s']:.0f} s | alone {r['rr_alone_s']:.0f} s | in mission {r['rr_est_mission_s']:.0f} s"
              f" | time to impact after detection (vmax) {'n/a' if tti is None else f'{tti:.0f} s'}")
        ft = r.get("flight_table")
        if ft:                                                # step 5.2 (P5)
            print(f"     Flight table: {len(ft['entries'])} plans of {ft['centres_evaluated']} centres "
                  f"({ft['degraded']} degraded, worst fallback {ft['worst_fallback_short_pct']:g} % short), "
                  f"{ft['bytes'] / 1e3:.1f} kB")
        mr = (res.get("margin_reuse") or {}).get("sectors", {}).get(r["id"])
        if mr and mr["g"] > 1.0:                             # step 5.2 (P4): the margin reused
            rr_txt = (f"     RR real {mr['rr_real_s']:.3g} s (x{mr['g']:.3g}, limited by {mr['limited_by']})")
            if mr.get("range_km_at_rr_real"):
                rr_txt += (f" | range at the real RR {min(v for v in mr['range_km_at_rr_real'] if v is not None):.0f}"
                           f" km at worst (asked {r['range_km']['requested']:.0f} km)")
            print(rr_txt)
        for fl in r["flags"]:
            print("     !!", fl)
    print("-" * 100)
    for k, v in res["faces_total"].items():
        if v["positions"] > 0:
            load = max(v["energy_fraction"], v["time_fraction"])
            st = "OK" if load <= 1 else f"OVER-SUBSCRIBED x{load:.2f}"
            print(f" face {k}: {v['positions']:.0f} pos | energy {100*v['energy_fraction']:.1f} % | avg {v['avg_power_kW']:.0f} kW "
                  f"| time on air {100*v['time_fraction']:.1f} % -> {st} | tracking margin {v['p_available_kW']:.0f} kW "
                  f"(Ku duty {v['ku_duty_pct']:.1f} %)")
    trk = res.get("tracking")
    if trk:
        print("-" * 100)
        print(f" CONFIRMATION + ACTIVE TRACKING (Ku per sector, Pfa {trk['pfa']:g}, "
              f"P confirm >= {trk['confirm_p_min']})")
        for s in trk["sectors"]:
            c = s["confirmation"]
            m = c.get("margin_db")
            m_txt = "-" if m is None else (f"S {m[0]:g} dB / Ku {m[1]:g} dB" if isinstance(m, list) else f"{m:g} dB")
            print(f"[{s['id']}] Ku {s['ku_freq_ghz']:g} GHz | confirm {s['confirm_mode']} "
                  f"({c.get('cluster_tx', '-')}) ({s['reason']}) | {s['false_alarms_per_rr']:.0f} false alarms / RR"
                  f" | P confirm {c.get('success', 0):.3f} | margin {m_txt} | Ku looks {c.get('ku_looks_true', 0):.2f} "
                  f"per target, {c.get('ku_looks_fa', 0):.0f} per false alarm")
            for b in s["at"]:
                print(f"     AT {b['r_min_km']:.0f}-{b['r_max_km']:.0f} km: {b['n_targets']:g} targets / {b['rr_s']:g} s, "
                      f"zone {b['angle_zone_deg']:g} deg, {b['range_acc_m']:g} m, {b['vr_acc_mps']:g} m/s -> "
                      f"{b['energy_per_update_J']:.0f} J/update, {b['avg_power_kW']:.1f} kW, driver {b['driver']} | {b['wf']}")
                if "rr_tenable" in b:                     # step 3.3: track model
                    rr_txt = ("period held" if b["rr_tenable"] else
                              f"period NOT held (longest {b['rr_alert_s']:.3g} s)" if b["rr_alert_s"] else
                              "period NOT held (none)")
                    print(f"        {rr_txt} | predicted angle {b['predicted_angle_sigma_mrad']:.3g} mrad, pointing "
                          f"{b['pointing_sigma_hpbw']:.2f} HPBW, cluster {100 * b['cluster_update_share']:.0f} % | "
                          f"loss {b['p_loss_per_update']:.2g}/update | init {b['init_looks']} looks, "
                          f"{b['initiations_per_s']:.3g}/s")
            if s.get("discrimination"):
                d = s["discrimination"]
                print(f"     discrimination vs {d['against']}: {d['looks']} looks"
                      + (f", {d['range_km']:.0f} km" if d.get("range_km") is not None else "")
                      + f", index {d['dominant_index']}" + (", TX pol switching" if d["polarisation_switching"] else ""))
        for k, v in trk["faces"].items():
            if res["faces_total"][k]["positions"] > 0:
                print(f" face {k}: energy {100 * v['total_energy']:.1f} % (search {100 * v['search_energy']:.1f} + confirm "
                      f"{100 * v['confirm_energy']:.1f} + AT {100 * v['at_energy']:.1f}) | S time {100 * v['total_s_time']:.1f} % "
                      f"| Ku time {100 * v['total_ku_time']:.1f} % -> {v['status']} (load {v['load']:.2f}, {v['binding']})")
                if "bus_draw_MW" in v:                      # step 4.1
                    print(f"        bus {v['bus_draw_MW']:.3f} MW of {v['cap_MW']:g} (always-on {v['non_tx_kW']:.0f} kW) | "
                          f"storage obs {v['store_obs_deficit_MJ']:.3f} / burst {v['store_burst_deficit_MJ']:.3f} of "
                          f"{v['store_usable_MJ']:g} MJ")
        sch = res.get("scheduler")
        if sch:                                                # step 4.3
            print(f" SCHEDULER: common slots S {100 * sch['slots']['S']:.2f} % / Ku {100 * sch['slots']['Ku']:.3f} %, "
                  f"eclipse S {sch['eclipse_db']['S']:.2f} dB")
            for s_ in sch["sectors"]:
                print(f"   {s_['id']} ({s_['priority']}): confirmation latency {s_['latency_q95_s']:.3g} s (95 %) "
                      f"for {s_['latency_required_s']:.3g} s required -> {'OK' if s_['latency_ok'] else 'LATE'}")
        if trk.get("ship_power"):
            sp = trk["ship_power"]
            print(f" SHIP POWER: {sp['draw_MW']:.2f} of {sp['budget_MW']:g} MW ({sp['status']}), suggested split "
                  f"{sp['suggested_allocation_MW']} MW")
        for rule in trk.get("scheduler_rules", []):
            print(" SCHEDULER RULE (step 4.3):", rule)
    mrt = (res.get("margin_reuse") or {}).get("brackets")
    if mrt:                                                    # step 5.2 (P7): PRIO_TRACK
        print(" MARGIN REUSE (PRIO_TRACK): " + " | ".join(
            f"{s} period {b['rr_real_s']:.3g} s for {b['rr_s']:g} (x{b['h']:.3g}, {b['limited_by']})"
            for s, b in mrt.items()))
    sat = res.get("saturation")
    if sat:                                                    # step 5.2 (P7)
        cr = sat.get("critique") or {}
        print("-" * 100)
        print(f" TRACK SATURATION (load ceiling {100 * sat['load_ceiling']:.0f} %, mode {cr.get('mode', '-')}; "
              f"manageable alone = linear estimate)")
        for s, b in sat["brackets"].items():
            c = (cr.get("brackets") or {}).get(s, {})
            fl = (cr.get("track_floors") or {}).get(s, {})
            print(f"   {s}: n {b['n_targets']:g} | manageable +{b['extra_alone']} ({b['binding_alone']}), cumulative "
                  f"+{(sat.get('cumulative') or {}).get('extra', {}).get(s, 0)} | critical beyond +"
                  f"{c.get('extra_critique', '-')} ({c.get('binding_critique', '-')}), cumulative "
                  f"+{(cr.get('cumulative') or {}).get('extra', {}).get(s, '-')} | t_max "
                  f"{fl.get('t_max_s', float('nan')):.3g} s ({fl.get('limited_by', '-')})")
        if cr.get("first_shed"):
            print(f"   critical: first shed = {cr['first_shed']}" + (" (Ku levers counted)" if cr.get("ku_levers") else ""))
    cmp_ = res.get("compute")
    if cmp_:                                                   # step 4.4
        print("-" * 100)
        print(" COMPUTE AND DATA (per face)")
        for k, v in cmp_["faces"].items():
            bd = v["bands"]
            print(f" face {k}: {v['ops_total_per_s']:.3g} op/s of {v['capacity_ops_per_s']:.3g} ({100 * v['load']:.3g} %) | "
                  f"power {v['power_kW']['total']:.2f} of {v['power_kW']['ceiling']:g} kW | beams S "
                  f"{bd['S']['beams_peak']:.0f}/{bd['S']['beams_max']} Ku {bd['Ku']['beams_peak']:.0f}/{bd['Ku']['beams_max']}"
                  f" | TRSA link S {bd['S']['link_trsa_peak_tbps']:.3g} Ku {bd['Ku']['link_trsa_peak_tbps']:.3g} Tbit/s | "
                  f"buffers {v['memory']['buffers_peak_TB']:.3g} of {v['memory']['capacity_TB']:g} TB, memory "
                  f"{v['memory']['traffic_TB_per_s']:.3g} of {v['memory']['bandwidth_TB_per_s']:g} TB/s | jammers nulled "
                  f"{v['jammers_nulled']}")
        for sid, s_ in cmp_["sectors"].items():
            print(f"   {sid}: processing latency {1e3 * s_['processing_s']:.3g} ms | in-flight reselection "
                  f"{s_['reselect_ops']:.3g} op")
    pa = res.get("power_allocation")
    if pa:                                                     # step 5.2 (P1)
        print("-" * 100)
        print(f" SHIP POWER ALLOCATION: need {pa['need_MW']:.3f} of {pa['ship_MW']:g} MW -> {pa['status']}")
        for k, v in pa["faces"].items():
            print(f"   face {k}: need {v['need_MW']:.3f} MW (always-on {v['always_on_MW']:.3f}) | allocated "
                  f"{v['alloc_MW']:.3f} MW | energy load {v['load']:.3f}")
        for p_ in pa["partial"]:
            print(f"   short: {p_['label']} ({p_['tier']}) served {100 * p_['served_fraction']:.0f} %")
    rp = res.get("repointing")
    if rp:                                                     # step 4.5
        print("-" * 100)
        print(f" RE-POINTING IN FLIGHT: up to {rp['rate_max_dps']:g} deg/s, {rp['accel_max_dps2']:g} deg/s2, navigation "
              f"at most {1e3 * rp['nav_age_s']:.1f} ms old | track error {3600 * rp['track_axis_sigma_deg']:.2f} arcsec per axis")
        print(f"   apertures {rp['lever_m']:.1f} m from the centre of gravity: up to {rp['lever_speed_mps']:.1f} m/s, "
              f"{rp['lever_accel_mps2']:.1f} m/s2, {1e3 * rp['lever_error_m']:.2f} mm rms left after compensation")
        for b, v in rp["bands"].items():
            print(f"   {b}: pointing error {v['error_hpbw']:.4f} HPBW, loss {v['loss_db']:.4f} dB, acceleration tenable "
                  f"{v['accel_tenable_dps2']:.3g} deg/s2, lever arm loss {v['lever_loss_db']:.3f} dB")
        for sid, s_ in rp["sectors"].items():
            tr = [f"F{int(k) + 1} {v['transit_s']:.2f} s" for k, v in s_["faces"].items()]
            print(f"   {sid} ({s_['frame']}): face transit at the maximum rate {', '.join(tr)}")
    if res.get("verdict"):                                     # step 5.3 (P1)
        from radar.plan import validation
        print("=" * 100)
        for line in validation.summary_lines(res["verdict"]):
            print("", line)
    for wmsg in res["warnings"]:
        print(" WARNING:", wmsg)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python -m radar.plan.optimizer mission.json|mission.csv [report.json]")
        sys.exit(1)
    result = run(load_mission(sys.argv[1]))
    print_report(result)
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2)
        print("report ->", sys.argv[2])
