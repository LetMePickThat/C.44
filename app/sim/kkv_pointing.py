#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KKV_POINTING -- pointing jitter of every KKV (Truth only; section 9 of Documentation/KKV_flight_specification.md,
user, 6 December 2026).

The attitude of a KKV as it is read (the geometry: RCS, el / az; the 3D view) is its flown attitude times a small
rotation, in the body frame, about the perfect aim: two independent sources, the seeker (AD) and the attitude control,
seeker_sigma_deg and attitude_sigma_deg (1 sigma) on every axis (X, Y, Z = roll), the whole flight. Per source and per
axis a sum of n_sines sines of equal amplitude sigma x sqrt(2 / n) (so the RMS is sigma), frequencies uniform in
f_min_hz-f_max_hz, phases uniform, drawn once per KKV from the scenario seed and its id: a function of time, the same
at any instant whatever the record step. The trajectory, the guidance and the thrust are not changed.

terms(seed, kid): (3 axes, m, 3) [amplitude rad, angular frequency rad/s, phase rad], m = 2 x n_sines (zero
amplitudes with jitter = false); rotvec(terms, t): the rotation vectors (..., 3) at the instants t; quats(terms, t):
their unit Hamilton quaternions [w, x, y, z]; apply(q, dq): q x dq (the jitter in the body frame).
"""
from __future__ import annotations

import math
import zlib
from dataclasses import dataclass
from typing import Any, Callable, Optional

import numpy as np

from core.infra.params import P, ParamError

SECTION = "sim.kkv_pointing"
SEED_KKV_POINTING = 3          # generator stream [seed, this, crc32(id)] (propagation streams 0, 1, 2)


@dataclass(frozen=True)
class KkvPointing:
    jitter: bool
    seeker_sigma_deg: float
    attitude_sigma_deg: float
    f_min_hz: float
    f_max_hz: float
    n_sines: int

    @property
    def n_terms(self) -> int:
        """Sines per axis, both sources."""
        return 2 * self.n_sines


def load(get: Optional[Callable[[str], Any]] = None) -> KkvPointing:
    """The checked values of [sim.kkv_pointing]; `get(key)` defaults to the parameter file (P.get)."""
    get = get or P.get
    jit = get(f"{SECTION}.jitter")
    if not isinstance(jit, bool):
        raise ParamError(f"{SECTION}.jitter = {jit!r}: true or false is expected")
    raw = {}
    for name in ("seeker_sigma_deg", "attitude_sigma_deg", "f_min_hz", "f_max_hz"):
        v = float(get(f"{SECTION}.{name}"))
        if not math.isfinite(v) or v < 0.0:
            raise ParamError(f"{SECTION}.{name} = {v!r}: a finite number >= 0 is expected")
        raw[name] = v
    n = get(f"{SECTION}.n_sines")
    if isinstance(n, bool) or float(n) != int(n) or int(n) < 1:
        raise ParamError(f"{SECTION}.n_sines = {n!r}: a whole number >= 1 is expected")
    if not 0.0 < raw["f_min_hz"] <= raw["f_max_hz"]:
        raise ParamError(f"{SECTION}: 0 < f_min_hz ({raw['f_min_hz']}) <= f_max_hz ({raw['f_max_hz']}) is expected")
    if max(raw["seeker_sigma_deg"], raw["attitude_sigma_deg"]) > 10.0:
        raise ParamError(f"{SECTION}: a jitter sigma above 10 deg is not a small rotation about the aim")
    return KkvPointing(jitter=jit, n_sines=int(n), **raw)


KP = load()


def terms(seed: int, kid: str, kp: Optional[KkvPointing] = None) -> np.ndarray:
    """(3, m, 3) jitter terms of the KKV kid: per axis, the seeker's n_sines then the attitude control's, each
    [amplitude rad, angular frequency rad/s, phase rad]; amplitudes zero without jitter."""
    kp = kp or KP
    n = kp.n_sines
    out = np.zeros((3, 2 * n, 3))
    g = np.random.default_rng([int(seed), SEED_KKV_POINTING, zlib.crc32(kid.encode("utf-8"))])
    f = g.uniform(kp.f_min_hz, kp.f_max_hz, (3, 2 * n))
    ph = g.uniform(0.0, 2.0 * math.pi, (3, 2 * n))
    out[..., 1] = 2.0 * math.pi * f
    out[..., 2] = ph
    if kp.jitter:
        k = math.sqrt(2.0 / n)
        out[:, :n, 0] = math.radians(kp.seeker_sigma_deg) * k
        out[:, n:, 0] = math.radians(kp.attitude_sigma_deg) * k
    return out


def rotvec(tm: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Rotation vectors (body frame, rad) of terms tm (..., 3, m, 3) at the instants t (broadcast against tm's
    leading dimensions): (..., 3)."""
    t = np.asarray(t, float)[..., None, None]
    return np.sum(tm[..., 0] * np.sin(tm[..., 1] * t + tm[..., 2]), axis=-1)


def quats(tm: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Unit quaternions [w, x, y, z] (..., 4) of rotvec(tm, t)."""
    w = rotvec(tm, t)
    a = np.linalg.norm(w, axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.where(a > 1e-15, np.sin(0.5 * a) / a, 0.5)
    return np.concatenate([np.cos(0.5 * a)[..., None], s[..., None] * w], axis=-1)


def apply(q: np.ndarray, dq: np.ndarray) -> np.ndarray:
    """Hamilton product q x dq (..., 4): the body -> ICRF attitude q turned by dq in its own frame (NaN kept)."""
    w0, x0, y0, z0 = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    w1, x1, y1, z1 = dq[..., 0], dq[..., 1], dq[..., 2], dq[..., 3]
    return np.stack([w0 * w1 - x0 * x1 - y0 * y1 - z0 * z1,
                     w0 * x1 + x0 * w1 + y0 * z1 - z0 * y1,
                     w0 * y1 - x0 * z1 + y0 * w1 + z0 * x1,
                     w0 * z1 + x0 * y1 - y0 * x1 + z0 * w1], axis=-1)
