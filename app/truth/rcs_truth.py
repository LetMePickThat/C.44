#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RCS_TRUTH -- the truth RCS of an object from the SER calculator's tables (step F of
Documentation/truth/RV_flight_specification.md, decisions F-1 to F-8 of the user, 6 December 2026).

A table assets/truth/rcs/<model>_truth.npz (SER_CALCULATOR/tools/export_truth.py) holds, per radar band (S, Ku), on a
0.5 deg grid of el (-90..90) and az (0..359.5) and at the calculator's frequencies that bracket the band, three
powers (m^2): PV, PH and the cross term C, so that a dual-polarised receiver gets for a linear transmission
e = cos(psi) V + sin(psi) H
    sigma = cos^2 psi PV + sin^2 psi PH + 2 sin psi cos psi C
with the calculator's aspect frame (SER_CALCULATOR/ser/frame.py): u, the direction TO THE RADAR in the body frame of
the object, = (cos el cos az, cos el sin az, sin el) in (nose, az 90, el 90) = (body +Z, +X, +Y);
H = e_az = (-sin az, cos az, 0), V = e_el = (-sin el cos az, -sin el sin az, cos el).
Read: linear in power between the frequencies (F-3), bilinear in power over el / az (az wraps), at any frequency
(the geometry uses the band centres today, F-4; the radar in the loop, step 6.4, its transmitted one).

The file of an object (F-6): its "rcs_file" in the scenario ("none": the class's approximate model), else the default
of its class ([sim.rcs_files]), else none.
"""
from __future__ import annotations

import glob
import math
import os
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np

from infra.params import P
from .fast import _jit

RCS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "truth", "rcs")
NONE = "none"                                       # an object's rcs_file: the class's approximate model


def class_files() -> Dict[str, str]:
    """[sim.rcs_files]: class -> default model."""
    try:
        return {k: str(v) for k, v in P.section("sim.rcs_files").items()}
    except KeyError:
        return {}


def models() -> List[str]:
    """The models that have a truth table in RCS_DIR."""
    return sorted(os.path.basename(f)[:-len("_truth.npz")] for f in glob.glob(os.path.join(RCS_DIR, "*_truth.npz")))


def path_of(model: str) -> str:
    return os.path.join(RCS_DIR, f"{model}_truth.npz")


def file_of(spec: dict, cls: str, defaults: Optional[Dict[str, str]] = None) -> Optional[str]:
    """The model whose table gives the RCS of an object (its scenario entry spec, its class), None: the class model.
    defaults: class_files() read once by a caller that asks for many objects (RTT-1, 15 December 2026: read per
    object it took 85 % of a geometry block of 155 objects)."""
    m = spec.get("rcs_file") if isinstance(spec, dict) else None
    if m == NONE:
        return None
    if isinstance(m, str) and m:
        return m
    return (class_files() if defaults is None else defaults).get(cls)


@_jit
def interp_unit(tab, a):
    """np.interp(a, arange(len(tab)), tab) at one point, without building the grid (the class models' angle table)."""
    n = len(tab)
    if a <= 0.0:
        return tab[0]
    if a >= n - 1:
        return tab[n - 1]
    j = int(math.floor(a))
    return (tab[j + 1] - tab[j]) / 1.0 * (a - j) + tab[j]


@_jit
def _bil1(t, e0, a0, a1, we, wa):
    return ((1 - we) * ((1 - wa) * t[e0, a0] + wa * t[e0, a1])
            + we * ((1 - wa) * t[e0 + 1, a0] + wa * t[e0 + 1, a1]))


@_jit
def _scalar_kernel(mb, to_radar, e_tx, pv, ph, c, sdv, sdh, el0, az0, step):
    """(mean dBsm, spread dB) of ONE (aspect, polarisation): rcs_truth.aspect, Table.dbsm and Table.spread_db in one
    pass, the same operations in the same order on the same tables (19 December 2026, performance: each of them was a
    dozen numpy calls on arrays of one element, 23 % of the engine's thread on TEST_MOON_MASS_RAID)."""
    d0 = mb[0, 0] * to_radar[0] + mb[1, 0] * to_radar[1] + mb[2, 0] * to_radar[2]
    d1 = mb[0, 1] * to_radar[0] + mb[1, 1] * to_radar[1] + mb[2, 1] * to_radar[2]
    d2 = mb[0, 2] * to_radar[0] + mb[1, 2] * to_radar[1] + mb[2, 2] * to_radar[2]
    e0_ = mb[0, 0] * e_tx[0] + mb[1, 0] * e_tx[1] + mb[2, 0] * e_tx[2]
    e1_ = mb[0, 1] * e_tx[0] + mb[1, 1] * e_tx[1] + mb[2, 1] * e_tx[2]
    e2_ = mb[0, 2] * e_tx[0] + mb[1, 2] * e_tx[1] + mb[2, 2] * e_tx[2]
    zs = min(1.0, max(-1.0, d1))
    el = math.asin(zs)
    az = math.atan2(d0, d2)
    ca, sa, ce, se = math.cos(az), math.sin(az), math.cos(el), math.sin(el)
    h = -sa * e2_ + ca * e0_
    v = -se * ca * e2_ - se * sa * e0_ + ce * e1_
    psi = math.atan2(h, v)
    el_deg = math.degrees(el)
    az_deg = math.degrees(az) % 360.0
    ne, na = pv.shape
    fe = min(max((el_deg - el0) / step, 0.0), ne - 1.0)
    ie = min(int(math.floor(fe)), ne - 2)
    we = fe - ie
    fa = ((az_deg - az0) % 360.0) / step
    a0 = int(math.floor(fa)) % na
    wa = fa - math.floor(fa)
    a1 = (a0 + 1) % na
    cp, sp = math.cos(psi), math.sin(psi)
    bv, bh, bc = _bil1(pv, ie, a0, a1, we, wa), _bil1(ph, ie, a0, a1, we, wa), _bil1(c, ie, a0, a1, we, wa)
    sigma = max(cp * cp * bv + sp * sp * bh + 2.0 * sp * cp * bc, 0.0)
    dbsm = 10.0 * math.log10(max(sigma, 1e-30))
    cp2, sp2 = cp ** 2, sp ** 2
    wv, wh = cp2 * max(bv, 0.0), sp2 * max(bh, 0.0)
    tot = wv + wh
    spread = 0.0
    if tot > 0.0:
        spread = (wv * _bil1(sdv, ie, a0, a1, we, wa) + wh * _bil1(sdh, ie, a0, a1, we, wa)) / tot
    return dbsm, spread


class Table:
    """A model's truth table (see the module)."""

    def __init__(self, model: str):
        self.model = model
        z = np.load(path_of(model), allow_pickle=False)
        self.el = z["el_deg"].astype(float)
        self.az = z["az_deg"].astype(float)
        self.step = float(z["step_deg"])
        self.tool_version = str(z["tool_version"])
        self.bands = {}
        self.spreads = {}
        for b in ("S", "Ku"):
            if f"PV_{b}" in z.files:
                self.bands[b] = (z[f"f_{b}_hz"].astype(float), z[f"PV_{b}"], z[f"PH_{b}"], z[f"C_{b}"])
                # RMPv2 R1 d (C2): the spread of the calculator's points in each cell (dB), none in an older file
                zero = np.zeros_like(z[f"PV_{b}"])
                self.spreads[b] = (z[f"sdV_{b}"] if f"sdV_{b}" in z.files else zero,
                                   z[f"sdH_{b}"] if f"sdH_{b}" in z.files else zero)
        self._at: Dict[Tuple[str, float], Tuple[np.ndarray, ...]] = {}
        self._sd_at: Dict[Tuple[str, float], Tuple[np.ndarray, ...]] = {}
        self._k: Dict[Tuple[str, float], Tuple[np.ndarray, ...]] = {}

    def at_frequency(self, band: str, f_ghz: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(PV, PH, C) (n_el, n_az) at f_ghz: linear in power between the table's frequencies (held beyond them)."""
        key = (band, round(float(f_ghz), 9))
        out = self._at.get(key)
        if out is None:
            f, pv, ph, c = self.bands[band]
            x = float(f_ghz) * 1e9
            k = int(np.clip(np.searchsorted(f, x) - 1, 0, len(f) - 2)) if len(f) > 1 else 0
            w = float(np.clip((x - f[k]) / (f[k + 1] - f[k]), 0.0, 1.0)) if len(f) > 1 else 0.0
            k1 = min(k + 1, len(f) - 1)
            out = tuple(((1.0 - w) * a[..., k].astype(float) + w * a[..., k1].astype(float)) for a in (pv, ph, c))
            self._at[key] = out
        return out

    def sigma_m2(self, band: str, f_ghz: float, el_deg: np.ndarray, az_deg: np.ndarray,
                 psi_rad: np.ndarray) -> np.ndarray:
        """RCS (m^2) seen at (el, az) of the aspect frame, transmission at psi from V toward H (arrays, one shape)."""
        pv, ph, c = self.at_frequency(band, f_ghz)
        ne, na = pv.shape
        fe = np.clip((np.asarray(el_deg, float) - self.el[0]) / self.step, 0.0, ne - 1.0)
        e0 = np.minimum(np.floor(fe).astype(int), ne - 2)
        we = fe - e0
        fa = np.mod(np.asarray(az_deg, float) - self.az[0], 360.0) / self.step
        a0 = np.floor(fa).astype(int) % na
        wa = fa - np.floor(fa)
        a1 = (a0 + 1) % na

        def bil(t):
            return ((1 - we) * ((1 - wa) * t[e0, a0] + wa * t[e0, a1])
                    + we * ((1 - wa) * t[e0 + 1, a0] + wa * t[e0 + 1, a1]))
        cp, sp = np.cos(psi_rad), np.sin(psi_rad)
        return np.maximum(cp * cp * bil(pv) + sp * sp * bil(ph) + 2.0 * sp * cp * bil(c), 0.0)

    def _interp_f(self, arrays, f_hz: np.ndarray, f_ghz: float) -> Tuple[np.ndarray, ...]:
        x = float(f_ghz) * 1e9
        k = int(np.clip(np.searchsorted(f_hz, x) - 1, 0, len(f_hz) - 2)) if len(f_hz) > 1 else 0
        w = float(np.clip((x - f_hz[k]) / (f_hz[k + 1] - f_hz[k]), 0.0, 1.0)) if len(f_hz) > 1 else 0.0
        k1 = min(k + 1, len(f_hz) - 1)
        return tuple(((1.0 - w) * a[..., k].astype(float) + w * a[..., k1].astype(float)) for a in arrays)

    def spread_db(self, band: str, f_ghz: float, el_deg: np.ndarray, az_deg: np.ndarray,
                  psi_rad: np.ndarray) -> np.ndarray:
        """Standard deviation (dB) of the RCS inside the cell seen at (el, az), transmission at psi (RMPv2 R1 d, C2):
        the cell spreads sdV / sdH (linear between the frequencies, bilinear over el / az) weighed by the power each
        polarisation brings, cos^2 psi PV and sin^2 psi PH."""
        key = (band, round(float(f_ghz), 9))
        sd = self._sd_at.get(key)
        if sd is None:
            sd = self._interp_f(self.spreads[band], self.bands[band][0], f_ghz)
            self._sd_at[key] = sd
        pv, ph, _c = self.at_frequency(band, f_ghz)
        ne, na = pv.shape
        fe = np.clip((np.asarray(el_deg, float) - self.el[0]) / self.step, 0.0, ne - 1.0)
        e0 = np.minimum(np.floor(fe).astype(int), ne - 2)
        we = fe - e0
        fa = np.mod(np.asarray(az_deg, float) - self.az[0], 360.0) / self.step
        a0 = np.floor(fa).astype(int) % na
        wa = fa - np.floor(fa)
        a1 = (a0 + 1) % na

        def bil(t):
            return ((1 - we) * ((1 - wa) * t[e0, a0] + wa * t[e0, a1])
                    + we * ((1 - wa) * t[e0 + 1, a0] + wa * t[e0 + 1, a1]))
        cp2, sp2 = np.cos(psi_rad) ** 2, np.sin(psi_rad) ** 2
        wv, wh = cp2 * np.maximum(bil(pv), 0.0), sp2 * np.maximum(bil(ph), 0.0)
        tot = wv + wh
        return np.where(tot > 0.0, (wv * bil(sd[0]) + wh * bil(sd[1])) / np.where(tot > 0.0, tot, 1.0), 0.0)

    def scalar(self, band: str, f_ghz: float, m_body: np.ndarray, to_radar: np.ndarray, e_tx: np.ndarray):
        """(mean dBsm, spread dB) of one aspect: aspect() then dbsm() and spread_db() in one compiled pass (the same
        values as those three on arrays of one element). m_body (3, 3), to_radar (3,), e_tx (3,)."""
        key = (band, round(float(f_ghz), 9))
        k = self._k.get(key)
        if k is None:
            pv, ph, c = self.at_frequency(band, f_ghz)
            sd = self._sd_at.get(key)
            if sd is None:
                sd = self._interp_f(self.spreads[band], self.bands[band][0], f_ghz)
                self._sd_at[key] = sd
            k = self._k[key] = tuple(np.ascontiguousarray(a, dtype=np.float64) for a in (pv, ph, c, sd[0], sd[1]))
        return _scalar_kernel(np.ascontiguousarray(m_body, dtype=np.float64), np.ascontiguousarray(to_radar, dtype=np.float64),
                              np.ascontiguousarray(e_tx, dtype=np.float64), *k, float(self.el[0]), float(self.az[0]),
                              self.step)

    def dbsm(self, band: str, f_ghz: float, el_deg, az_deg, psi_rad) -> np.ndarray:
        return 10.0 * np.log10(np.maximum(self.sigma_m2(band, f_ghz, el_deg, az_deg, psi_rad), 1e-30))


@lru_cache(maxsize=16)
def table(model: str) -> Table:
    return Table(model)


def aspect(m_body: np.ndarray, to_radar: np.ndarray, e_tx: np.ndarray):
    """(el deg, az deg, psi rad) of the directions to_radar (..., 3, ICRF, unit) seen from bodies of attitudes m_body
    (..., 3, 3: body -> ICRF, columns X, Y, Z) for the transmitted field e_tx (..., 3, ICRF, normal to to_radar)."""
    d = np.einsum("...ji,...j->...i", m_body, to_radar)          # body frame
    e = np.einsum("...ji,...j->...i", m_body, e_tx)
    xs, ys, zs = d[..., 2], d[..., 0], d[..., 1]                  # aspect frame: nose +Z, az 90 +X, el 90 +Y
    el = np.arcsin(np.clip(zs, -1.0, 1.0))
    az = np.arctan2(ys, xs)
    ca, sa, ce, se = np.cos(az), np.sin(az), np.cos(el), np.sin(el)
    ex, ey, ez = e[..., 2], e[..., 0], e[..., 1]
    h = -sa * ex + ca * ey
    v = -se * ca * ex - se * sa * ey + ce * ez
    return np.degrees(el), np.mod(np.degrees(az), 360.0), np.arctan2(h, v)
