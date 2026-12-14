#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STREAM -- the truth propagated while the scenario plays (phase RTT, Documentation/truth/Realtime_truth_specification.md,
user 14-15 December 2026).

TruthStream wraps truth.propagate.LiveSim: the scenario's world is advanced on demand, its record read at any moment up
to t_avail (the last recorded instant), a seek back restores the last checkpoint before the instant (sim.checkpoint_s)
and goes on from there with the same results as in one stretch. Run to the end, the stream gives propagate()'s truth
to the bit.

  t_avail       the last instant the record covers (a read at t <= t_avail is valid; interpolation reads the record
                at or before t and the next one)
  epoch         bumped by each seek back (the record after the checkpoint is rewritten: what a reader cached from
                it is stale)
  advance_to(t) advance until the record covers t (or the run is over)
  ensure(t)     the same, named for the readers: the record covers t when it returns, unless the run ended before
  seek(t)       back to the last checkpoint at or before t (a seek forward is advance_to)
  truth()       the record so far (truth.propagate.Truth, views that grow)

Task 1 of RTT-1: in the caller's thread, no worker yet (task 3), no shared memory yet (task 7).
"""
from __future__ import annotations

from typing import Optional

from truth.propagate import LiveSim, Truth


class TruthStream:
    """The scenario's truth advanced on demand (RTT-1 task 1)."""

    def __init__(self, sc: dict):
        self.sc = sc
        self.sim = LiveSim(sc)
        self.duration = self.sim.duration
        self.epoch = 0

    # ------------------------------------------------------------------ state
    @property
    def t_avail(self) -> float:
        """The last instant the record covers (s)."""
        return float(self.sim.t_log[self.sim.j_log - 1])

    @property
    def done(self) -> bool:
        """The run is over (end date reached or the ship lost): the record will not grow any more."""
        return bool(self.sim.done)

    @property
    def t_sim(self) -> float:
        """The time of the propagated states (at or after t_avail, by less than one record interval)."""
        return float(self.sim.t)

    # ------------------------------------------------------------------ advance
    def advance_to(self, t: float) -> float:
        """Advance until the record covers t (t_avail >= t) or the run is over; returns t_avail."""
        sim = self.sim
        t = min(float(t), self.duration)
        while not sim.done and self.t_avail < t - 1e-9:
            sim.advance_to(max(t, sim.t + sim.dt))       # (the record lags the states by up to one log step)
        return self.t_avail

    def ensure(self, t: float) -> bool:
        """The record covers t when this returns True; False when the run ended before t (ship lost)."""
        return self.advance_to(t) >= min(float(t), self.duration) - 1e-9

    # ------------------------------------------------------------------ seek
    def seek(self, t: float) -> float:
        """Back to the last checkpoint at or before t when t is behind the propagated time (the record after it
        dropped, epoch bumped); forward: advance_to(t). Returns t_avail."""
        t = max(0.0, min(float(t), self.duration))
        sim = self.sim
        if t < sim.t - 1e-9:
            ck = sim.checkpoint_before(t)
            sim.restore(ck)
            self.epoch += 1
        return self.advance_to(t)

    # ------------------------------------------------------------------ read
    def truth(self) -> Truth:
        """The record so far (views of the record arrays, valid up to t_avail)."""
        return self.sim.truth()

    def checkpoint_t(self, t: float) -> Optional[float]:
        """The instant of the checkpoint a seek to t would restore (None when t is ahead of the propagated time)."""
        if t >= self.sim.t - 1e-9:
            return None
        return float(self.sim.checkpoint_before(t)["t"])


# ---------------------------------------------------------------------- kernels warmed up at load (RTT-1 task 2)
def _warm_scenario(n_rv: int) -> dict:
    """A short scenario that goes through the compiled kernels of the propagation (truth/fast.py): a ship launching
    n_rv RVs at a target that burns in a turning frame then inertially, a group of n_rv standalone guided RVs;
    n_rv >= sim.parallel_min_rows takes the parallel kernels, fewer the serial ones."""
    from truth import scenario as scn
    sc = {"meta": {"name": "warm-up", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 20.0},
          "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 0.0,
                             "argp_deg": 0.0, "nu_deg": 0.0},
                   "launches": [{"t_s": 1.0, "n": n_rv, "target": "K1", "block": "auto"}]},
          "objects": [{"id": "K1", "class": "SHIP",
                       "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0},
                       "manoeuvres": [{"type": "burn", "t_s": 0.0, "duration_s": 5.0, "accel_mps2": [0.0, 0.0, 1.0],
                                       "frame": "rtn"},
                                      {"type": "burn", "t_s": 5.0, "duration_s": 5.0, "accel_mps2": [0.0, 1.0, 0.0],
                                       "frame": "inertial"}]}],
          "groups": [{"id": "G1", "class": "RV", "n": n_rv, "around": "K1", "pos_sigma_m": 500.0,
                      "vel_sigma_mps": 5.0, "manoeuvres": [{"type": "pn", "t_s": 0.0}]}]}
    return scn.normalise(sc)


_WARM = {"done": False, "s": 0.0}


def warm_up(force: bool = False) -> float:
    """Run the warm-up scenarios once per process (serial and parallel kernels), so that no compilation (a new code
    version or install: several seconds) and no cache load falls in the play; returns the seconds it took (0 when
    already done)."""
    import time
    from truth import fast
    if (_WARM["done"] and not force) or not fast.USE_NUMBA:
        return 0.0
    from truth import propagate as prop
    t0 = time.perf_counter()
    for n in (2, max(2, prop.PARALLEL_MIN_ROWS)):
        LiveSim(_warm_scenario(n)).run()
    _WARM["done"], _WARM["s"] = True, time.perf_counter() - t0
    return _WARM["s"]
