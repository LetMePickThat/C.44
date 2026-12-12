#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GROUND -- the range a look processes, stopped at the first body's surface along its axis (user, 12 December 2026).

A look's range cells beyond the surface of a body it points at are not processed: its false alarms are drawn out to
the surface minus the volume's surface guard (sector "surface_guard_km", core.plan.optimizer.surface_guard_km), their
mean count reduced in proportion (fewer range cells), and its beam is drawn out to there. The bodies' surfaces in the
ship frame come from the world (RadarInputs.surfaces_at, the scenario's sky at t: the radar never computes where a
body is), sampled every tool.loop.ground_sky_step_s of scenario time [D] 1 s.
"""
from __future__ import annotations

import math
from typing import Callable, Dict, Optional

import numpy as np

from core.infra.params import P

SKY_STEP_S = float(P.get("tool.loop.ground_sky_step_s"))
_CACHE_MAX = 64


class GroundGate:
    """ranges(ts, dirs, guard) -> the distance (km) to the first surface along each direction minus its guard; inf
    where the direction meets no surface (or without a world's sky)."""

    def __init__(self, surfaces_at: Optional[Callable[[float], tuple]], step_s: float = SKY_STEP_S):
        self.surfaces_at = surfaces_at
        self.step_s = max(float(step_s), 1e-3)
        self._cache: Dict[int, tuple] = {}

    @property
    def active(self) -> bool:
        return self.surfaces_at is not None

    def _surfaces(self, k: int) -> tuple:
        s = self._cache.get(k)
        if s is None:
            if len(self._cache) >= _CACHE_MAX:
                self._cache.clear()
            try:
                s = tuple(self.surfaces_at(k * self.step_s) or ())
            except Exception:  # noqa: BLE001 -- a sky the world cannot give: no surface, nothing stopped
                s = ()
            self._cache[k] = s
        return s

    def ranges(self, ts, dirs, guard) -> np.ndarray:
        from core.rf import environment as env
        ts = np.atleast_1d(np.asarray(ts, float))
        n = len(ts)
        out = np.full(n, np.inf)
        if not self.active or n == 0:
            return out
        dirs = np.asarray(dirs, float).reshape(n, 3)
        guard = np.broadcast_to(np.asarray(guard, float), (n,))
        ks = np.floor(ts / self.step_s + 0.5).astype(np.int64)     # (the nearest sample)
        for k in np.unique(ks).tolist():
            sel = ks == k
            for s_ in self._surfaces(int(k)):
                out[sel] = np.minimum(out[sel], env.surface_distance_km(s_, dirs[sel]) - guard[sel])
        return np.maximum(out, 0.0)

    def one(self, t: float, d, guard: float) -> float:
        return float(self.ranges([t], np.asarray(d, float).reshape(1, 3), [guard])[0])


def sector_guards(mission: dict) -> Dict[str, float]:
    """Each volume's surface guard (km)."""
    from core.plan import optimizer as mo
    out = {}
    for s in mission.get("sectors", []):
        try:
            out[str(s["id"])] = float(mo.surface_guard_km(s))
        except (KeyError, TypeError, ValueError):
            out[str(s.get("id"))] = 0.0
    return out


def gated_fa(mean_fa: float, r_max: float, gate_km: float):
    """(mean false alarms, range they are drawn to) with the look's range stopped at gate_km."""
    if not math.isfinite(gate_km) or gate_km >= r_max or r_max <= 0.0:
        return mean_fa, r_max
    return mean_fa * max(gate_km, 0.0) / r_max, max(gate_km, 0.0)
