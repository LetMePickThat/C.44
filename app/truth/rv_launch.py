#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RV_LAUNCH -- the values of the flight of the RVs launched by the ships (Truth only; roadmap phase 6, step A1 of
Documentation/truth/RV_flight_specification.md, values settled by the user on 6 December 2026).

Reads the section [sim.rv_launch] of radar_system.toml once, checks its consistency at load time (ParamError with
a clear message otherwise) and gives the derived values the flight needs:
  - burn time of the main motor = motor_dv_mps / motor_accel_mps2;
  - DACS allowance during the burn = dacs_dv_mps - dacs_reserve_mps (C6, option a); the reserve is kept for after
    the motor's burn-out;
  - largest resultant motor + DACS = sqrt(motor^2 + dacs^2) (C1);
  - NISO deck layout: gap between the sets across the deck, length used along it.
The radar's target classes ([targets.*]) are not read nor changed here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Optional, Tuple

import numpy as np

from infra.params import P, ParamError

SECTION = "sim.rv_launch"
_TOL_M = 1e-9   # rounding allowance on the deck layout checks


@dataclass(frozen=True)
class RvLaunch:
    eject_speed_mps: float
    ignition_dist_m: float
    motor_accel_mps2: float
    motor_dv_mps: float
    dacs_accel_mps2: float
    dacs_dv_mps: float
    dacs_reserve_mps: float
    slew_rate_dps: float
    slew_accel_dps2: float
    niso_deck_y_m: float
    niso_deck_x_min_m: float
    niso_deck_x_max_m: float
    niso_deck_z_min_m: float
    niso_deck_z_max_m: float
    niso_set_pitch_m: float
    niso_cell_pitch_m: float
    niso_sets_across: int
    niso_sets_along: int
    niso_cells_across: int
    niso_cells_along: int
    set_interval_s: float
    enemy_launch_radius_m: float
    turn_step_s: float
    thrust_min_mps2: float
    prep_delay_s: float                 # (user 16 Dec 2026, P1) an ownship launch leaves this long after its authorisation
    eject_speed_sigma_mps: float = 0.0
    eject_dir_sigma_deg: float = 0.0
    ignition_sigma_s: float = 0.0
    motor_accel_sigma_pct: float = 0.0
    dispersion: bool = False

    # ---- derived values ----
    @property
    def burn_time_s(self) -> float:
        """Duration of the main motor's single burn."""
        return self.motor_dv_mps / self.motor_accel_mps2

    @property
    def ignition_delay_s(self) -> float:
        """Ignition after the launch: the RV ejected at eject_speed_mps is ignition_dist_m from its cell (which moves
        with the ship; user, 6 December 2026)."""
        return self.ignition_dist_m / self.eject_speed_mps

    @property
    def dacs_in_burn_mps(self) -> float:
        """DACS delta-v the RV may spend while the main motor burns (C6, option a)."""
        return self.dacs_dv_mps - self.dacs_reserve_mps

    @property
    def max_resultant_mps2(self) -> float:
        """Largest acceleration motor + DACS (C1): the motor along the nose, the DACS normal to it."""
        return math.hypot(self.motor_accel_mps2, self.dacs_accel_mps2)

    @property
    def sets_per_block(self) -> int:
        return self.niso_sets_across * self.niso_sets_along

    @property
    def cells_per_set(self) -> int:
        return self.niso_cells_across * self.niso_cells_along

    @property
    def cells_per_block(self) -> int:
        return self.sets_per_block * self.cells_per_set

    @property
    def set_width_m(self) -> float:
        return self.niso_cells_across * self.niso_cell_pitch_m

    @property
    def set_length_m(self) -> float:
        return self.niso_cells_along * self.niso_cell_pitch_m

    @property
    def gap_across_m(self) -> float:
        """Gap between two neighbouring sets across the deck (0 with a single set across)."""
        if self.niso_sets_across < 2:
            return 0.0
        width = self.niso_deck_x_max_m - self.niso_deck_x_min_m
        return (width - self.niso_sets_across * self.set_width_m) / (self.niso_sets_across - 1)

    @property
    def length_used_m(self) -> float:
        """Length of the deck taken by the sets along z: (n - 1) pitches + one set."""
        return (self.niso_sets_along - 1) * self.niso_set_pitch_m + self.set_length_m


_FLOATS = ("eject_speed_mps", "ignition_dist_m", "motor_accel_mps2", "motor_dv_mps", "dacs_accel_mps2",
           "dacs_dv_mps", "dacs_reserve_mps", "slew_rate_dps", "slew_accel_dps2", "niso_deck_y_m",
           "niso_deck_x_min_m", "niso_deck_x_max_m", "niso_deck_z_min_m", "niso_deck_z_max_m",
           "niso_set_pitch_m", "niso_cell_pitch_m", "set_interval_s", "enemy_launch_radius_m", "turn_step_s",
           "thrust_min_mps2", "prep_delay_s", "eject_speed_sigma_mps", "eject_dir_sigma_deg", "ignition_sigma_s",
           "motor_accel_sigma_pct")
_BOOLS = ("dispersion",)
_INTS = ("niso_sets_across", "niso_sets_along", "niso_cells_across", "niso_cells_along")
_POSITIVE = ("eject_speed_mps", "motor_accel_mps2", "motor_dv_mps", "dacs_accel_mps2", "slew_rate_dps",
             "slew_accel_dps2", "niso_deck_y_m", "niso_set_pitch_m", "niso_cell_pitch_m", "set_interval_s",
             "turn_step_s", "thrust_min_mps2") + _INTS
_NON_NEGATIVE = ("prep_delay_s", "ignition_dist_m", "dacs_dv_mps", "dacs_reserve_mps", "enemy_launch_radius_m",
                 "eject_speed_sigma_mps", "eject_dir_sigma_deg", "ignition_sigma_s", "motor_accel_sigma_pct")
N_DRAWS = 8     # standard normals drawn per launched RV at once (dispersion: [0] ejection speed, [1:3] ejection
                # direction, [3] ignition delay, [4] main motor acceleration, the others for the next steps), so that a step added later leaves the earlier draws as they were


def load(get: Optional[Callable[[str], Any]] = None) -> RvLaunch:
    """The checked values of [sim.rv_launch]; `get(key)` defaults to the parameter file (P.get), a test may pass
    another getter (full key 'sim.rv_launch.<name>')."""
    get = get or P.get
    raw = {}
    for name in _FLOATS:
        raw[name] = float(get(f"{SECTION}.{name}"))
    for name in _INTS:
        v = get(f"{SECTION}.{name}")
        if isinstance(v, bool) or float(v) != int(v):
            raise ParamError(f"{SECTION}.{name} = {v!r}: a whole number is expected")
        raw[name] = int(v)
    for name, v in raw.items():
        if not math.isfinite(v):
            raise ParamError(f"{SECTION}.{name} = {v!r}: not a finite number")
    for name in _POSITIVE:
        if raw[name] <= 0:
            raise ParamError(f"{SECTION}.{name} = {raw[name]!r}: must be > 0")
    for name in _NON_NEGATIVE:
        if raw[name] < 0:
            raise ParamError(f"{SECTION}.{name} = {raw[name]!r}: must be >= 0")
    for name in _BOOLS:
        v = get(f"{SECTION}.{name}")
        if not isinstance(v, bool):
            raise ParamError(f"{SECTION}.{name} = {v!r}: true or false is expected")
        raw[name] = v
    if raw["eject_speed_sigma_mps"] * 3.0 >= raw["eject_speed_mps"]:
        raise ParamError(f"{SECTION}.eject_speed_sigma_mps = {raw['eject_speed_sigma_mps']}: 3 sigma must stay below "
                         f"eject_speed_mps = {raw['eject_speed_mps']}")
    if raw["motor_accel_sigma_pct"] * 3.0 >= 100.0:
        raise ParamError(f"{SECTION}.motor_accel_sigma_pct = {raw['motor_accel_sigma_pct']}: 3 sigma must stay "
                         f"below 100 % (the drawn acceleration is not clipped)")
    k = RvLaunch(**raw)
    if k.dacs_reserve_mps > k.dacs_dv_mps:
        raise ParamError(f"{SECTION}.dacs_reserve_mps = {k.dacs_reserve_mps} exceeds the DACS budget "
                         f"dacs_dv_mps = {k.dacs_dv_mps} (the reserve is a part of the budget)")
    if k.niso_deck_x_max_m <= k.niso_deck_x_min_m:
        raise ParamError(f"{SECTION}: niso_deck_x_max_m ({k.niso_deck_x_max_m}) must exceed niso_deck_x_min_m "
                         f"({k.niso_deck_x_min_m})")
    if k.niso_deck_z_max_m <= k.niso_deck_z_min_m:
        raise ParamError(f"{SECTION}: niso_deck_z_max_m ({k.niso_deck_z_max_m}) must exceed niso_deck_z_min_m "
                         f"({k.niso_deck_z_min_m})")
    width = k.niso_deck_x_max_m - k.niso_deck_x_min_m
    if k.niso_sets_across * k.set_width_m > width + _TOL_M:
        raise ParamError(f"{SECTION}: {k.niso_sets_across} sets of {k.niso_cells_across} cells at "
                         f"{k.niso_cell_pitch_m} m ({k.niso_sets_across * k.set_width_m:.3f} m) do not fit the deck "
                         f"width {width:.3f} m")
    if k.set_length_m > k.niso_set_pitch_m + _TOL_M:
        raise ParamError(f"{SECTION}: a set is {k.set_length_m:.3f} m long ({k.niso_cells_along} cells at "
                         f"{k.niso_cell_pitch_m} m), more than the set pitch {k.niso_set_pitch_m} m")
    length = k.niso_deck_z_max_m - k.niso_deck_z_min_m
    if k.length_used_m > length + _TOL_M:
        raise ParamError(f"{SECTION}: {k.niso_sets_along} sets along take {k.length_used_m:.3f} m, more than the "
                         f"deck length {length:.3f} m")
    return k


def salvo_offset_s(j: int, k: Optional[RvLaunch] = None) -> float:
    """Launch delay of the j-th RV (0, 1, ...) of one launch after its t_s: the sets of a block fire in parallel, one
    shot per set every set_interval_s (16 RVs at t_s, the next 16 at t_s + 0.5 s, ...). Per launch: two launches of
    one ship closer than their salvos may share a set within the interval (game simplification, 6 December 2026)."""
    k = k or RV
    return (j // k.sets_per_block) * k.set_interval_s


def pick_block(wanted: int, used_plus: int, used_minus: int, k: Optional[RvLaunch] = None) -> Tuple[int, int]:
    """(block +1 / -1, cell index 0..cells_per_block-1) of the next NISO RV: the wanted block while it has cells, else
    the other one (user, 6 December 2026); both full: the cells are used again in the same order (no limit)."""
    k = k or RV
    n = k.cells_per_block
    used = {1: used_plus, -1: used_minus}
    b = wanted if used[wanted] < n or used[-wanted] >= n else -wanted
    return b, used[b] % n


def niso_cell(block: int, c: int, k: Optional[RvLaunch] = None) -> np.ndarray:
    """Centre of cell c (0..127) of block +1 (+Y, back) or -1 (-Y, belly) on the deck, ship frame, m. Order: the sets
    filled fore to aft (c % 16: the fore pair first, -x then +x across), c // 16 the shot of each set (its 8 cells:
    the fore row first, -x to +x)."""
    k = k or RV
    rank, shot = c % k.sets_per_block, (c // k.sets_per_block) % k.cells_per_set
    s_along, s_across = divmod(rank, k.niso_sets_across)
    c_along, c_across = divmod(shot, k.niso_cells_across)
    x = (k.niso_deck_x_min_m + s_across * (k.set_width_m + k.gap_across_m)
         + (c_across + 0.5) * k.niso_cell_pitch_m)
    z = k.niso_deck_z_max_m - s_along * k.niso_set_pitch_m - (c_along + 0.5) * k.niso_cell_pitch_m
    return np.array([x, block * k.niso_deck_y_m, z])


RV = load()   # the values of the parameter file, checked once at import
