#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KKV_LAUNCH -- the values of the flight of the KKVs launched by the ships (Truth only; roadmap phase 6, step A1 of
Documentation/KKV_flight_specification.md, values settled by the user on 6 December 2026).

Reads the section [sim.kkv_launch] of radar_system.toml once, checks its consistency at load time (ParamError with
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
from typing import Any, Callable, Optional

from core.params import P, ParamError

SECTION = "sim.kkv_launch"
_TOL_M = 1e-9   # rounding allowance on the deck layout checks


@dataclass(frozen=True)
class KkvLaunch:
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

    # ---- derived values ----
    @property
    def burn_time_s(self) -> float:
        """Duration of the main motor's single burn."""
        return self.motor_dv_mps / self.motor_accel_mps2

    @property
    def dacs_in_burn_mps(self) -> float:
        """DACS delta-v the KKV may spend while the main motor burns (C6, option a)."""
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
           "niso_set_pitch_m", "niso_cell_pitch_m", "set_interval_s", "enemy_launch_radius_m")
_INTS = ("niso_sets_across", "niso_sets_along", "niso_cells_across", "niso_cells_along")
_POSITIVE = ("eject_speed_mps", "motor_accel_mps2", "motor_dv_mps", "dacs_accel_mps2", "slew_rate_dps",
             "slew_accel_dps2", "niso_deck_y_m", "niso_set_pitch_m", "niso_cell_pitch_m", "set_interval_s") + _INTS
_NON_NEGATIVE = ("ignition_dist_m", "dacs_dv_mps", "dacs_reserve_mps", "enemy_launch_radius_m")


def load(get: Optional[Callable[[str], Any]] = None) -> KkvLaunch:
    """The checked values of [sim.kkv_launch]; `get(key)` defaults to the parameter file (P.get), a test may pass
    another getter (full key 'sim.kkv_launch.<name>')."""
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
    k = KkvLaunch(**raw)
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


KKV = load()   # the values of the parameter file, checked once at import
