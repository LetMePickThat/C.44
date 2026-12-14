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
