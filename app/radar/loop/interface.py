#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INTERFACE -- what passes between the world (Truth, sim/) and the radar (radar/loop/) (step 6.4-1, decisions I1-I6 of
Documentation/radar/Radar_in_the_loop_specification.md, the user, 6 December 2026). Versioned: INTERFACE_VERSION goes up
whenever a field changes; the journals carry it.

  Look         a look asked by the radar: instant, face, band, commanded direction in the ship frame AS THE RADAR
               KNOWS IT (from its navigation: the world turns it into the real direction with the true attitude, so a
               navigation error is a real pointing error), frequency, polarisation, waveform, beam width;
  Echo         what comes back from one body in the beam: measurable quantities only (range, range rate, angle
               offsets in the beam, RCS seen at the look's frequency and polarisation, the two-way loss of the path
               through the ship's structure; SNR from step 6.4-3); never the
               body's identity, id or class (decision I5: the radar characterises from its measurements, the
               identity is the CMS's);
  RadarInputs  the radar's inputs for a run: the detailed plan (radar/loop/plan.py), the navigation stream (t -> message of
               radar/rf/frames.py) and the oracle (Look -> echoes), as functions: nothing else of the world; and the
               ownship's own launch log (ORT, for the CMS).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional, Tuple

INTERFACE_VERSION = 6           # the user, 6 December 2026: raised whenever a field of this module changes
#                                 6 (ORT, 16 December 2026): RadarInputs.own_launches
#                                 2 (RMPv2 R1 e, 7 December 2026): Echo.path_loss_db; Echo.rcs_dbsm drawn per look (R1 d)
#                                 3 (R1 g): RadarInputs.oracle_many (the looks of a step at once, the same answers)
#                                 4 (R1 g, fast engine): RadarInputs.oracle_candidates (the pre-filter on arrays)

BANDS = ("S", "Ku")
C_KMPS = 299792.458              # the speed of light, km/s (physical): the one definition of radar/loop/
POLARISATIONS = ("V", "H")      # the transmitted field along the face's e_v (V) or e_h (H)


@dataclass(frozen=True)
class Look:
    look_id: int                                # unique within a run, increasing with t_s
    t_s: float                                  # transmission instant, from the scenario's epoch
    face: int                                   # 0..3
    band: str                                   # "S" or "Ku"
    dir_ship: Tuple[float, float, float]        # commanded direction, unit, ship frame as the radar knows it
    freq_ghz: float
    pol: str                                    # "V" or "H"
    waveform: str                               # the plan's waveform name
    hpbw_deg: float                             # half-power beam width at freq_ghz on this axis

    def __post_init__(self) -> None:
        if self.band not in BANDS:
            raise ValueError(f"Look.band = {self.band!r}: one of {BANDS}")
        if self.pol not in POLARISATIONS:
            raise ValueError(f"Look.pol = {self.pol!r}: one of {POLARISATIONS}")
        if not 0 <= int(self.face) <= 3:
            raise ValueError(f"Look.face = {self.face!r}: 0 to 3")
        n2 = sum(c * c for c in self.dir_ship)
        if abs(n2 - 1.0) > 1e-9:
            raise ValueError(f"Look.dir_ship must be a unit vector (|d|^2 = {n2})")
        if not (self.freq_ghz > 0.0 and self.hpbw_deg > 0.0):
            raise ValueError("Look.freq_ghz and Look.hpbw_deg must be > 0")

    @classmethod
    def trusted(cls, *, look_id: int, t_s: float, face: int, band: str, dir_ship: Tuple[float, float, float],
                freq_ghz: float, pol: str, waveform: str, hpbw_deg: float) -> "Look":
        """(RT-PERF P9, 17 December 2026) A look the engine builds on its hot path from its own tables (the
        scheduler's pointings, the turned unit directions, the plan's frequencies): the same object, without
        __post_init__'s checks (thousands of looks per second of scenario)."""
        lk = object.__new__(cls)
        sa = object.__setattr__
        sa(lk, "look_id", look_id)
        sa(lk, "t_s", t_s)
        sa(lk, "face", face)
        sa(lk, "band", band)
        sa(lk, "dir_ship", dir_ship)
        sa(lk, "freq_ghz", freq_ghz)
        sa(lk, "pol", pol)
        sa(lk, "waveform", waveform)
        sa(lk, "hpbw_deg", hpbw_deg)
        return lk


@dataclass(frozen=True)
class Echo:
    look_id: int
    range_km: float                             # from the apertures
    range_rate_mps: float                       # > 0: opening
    off_u_deg: float                            # angle offsets from the commanded direction, in the face frame
    off_v_deg: float
    rcs_dbsm: float                             # seen at the look's frequency and polarisation, drawn per look (R1 d)
    snr_db: Optional[float] = None              # step 6.4-3 (RMPv2 R1 e: radar/loop/outcome.py)
    path_loss_db: float = 0.0                   # two-way propagation loss on the way (the ship's structure, O3)


@dataclass
class RadarInputs:
    plan: Any                                   # the detailed plan (radar/loop/plan.py)
    nav: Callable[[float], dict]                # t -> navigation message (radar/rf/frames.py format)
    oracle: Callable[[Look], List[Echo]]        # a look -> its echoes
    meta: dict = field(default_factory=dict)    # run information (mission, scenario, signatures, versions)
    oracle_many: Optional[Callable[[List[Look]], List[List[Echo]]]] = None   # R1 g: [oracle(lk) for lk], faster
    # R1 g (fast engine, spec section 9): (t_s, dir_ship (n, 3), hpbw_deg) arrays -> True where a look may have an
    # echo; the other looks get none without a Look object (None: every look asked to the oracle)
    oracle_candidates: Optional[Callable[[Any, Any, Any], Any]] = None
    # (RT-PERF V1, 16 December 2026) t_s (n,) -> None: the oracle prepares its per-instant values for the looks of those
    # instants in one batch (the candidates of a round); the echoes the same; None: each look computes its own
    oracle_prepare: Optional[Callable[[Any], None]] = None
    # radar skeleton gap A (10 December 2026, INTERFACE_VERSION 5): ts (n,) -> (m ship -> ICRF (n, 3, 3), r km (n, 3),
    # v km/s (n, 3)) of the navigation at those instants, all at once, or None (then nav(t) once per slice)
    nav_many: Optional[Callable[[Any], Any]] = None
    # (19 December 2026, performance) ts (n,) -> the ship -> ICRF matrices (n, 3, 3) alone, the same as nav_many's first
    # member without the positions and velocities nobody reads there (the Ku looks' rotation); None: nav_many's
    nav_matrix_many: Optional[Callable[[Any], Any]] = None
    # (22 December 2026, performance) ts (n,) -> (r km (n, 3), v km/s (n, 3)) alone, the same as nav_many's last two
    # members without the attitude nobody reads there (the tracker's ship state); None: nav_many's
    nav_states_many: Optional[Callable[[Any], Any]] = None
    # (user, 12 December 2026) t -> the bodies' surfaces in the ship frame at t (radar.rf.environment.surfaces of the
    # scenario's sky; the radar never computes where a body is): a look's range cells stop at the first surface
    # (radar/loop/ground.py); None: no surface known, nothing stopped
    surfaces_at: Optional[Callable[[float], Any]] = None
    # (ORT, user 16 December 2026) t -> the ownship's launches made up to t, [{t_s, n, block}]: its fire control's log
    # (the ship knows what it fired, never which body a track is); the CMS gives its RVs' tracks to them; None: none
    own_launches: Optional[Callable[[float], List[dict]]] = None
