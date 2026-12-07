#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ORACLE -- the world's answer to a look of the radar in the loop (step 6.4-1 d, decisions I3, I5 and O1-O4 of
Documentation/Radar_in_the_loop_specification.md, the user, 6 December 2026). Truth side: the radar (loop/) gets only
the echoes, as loop.interface.Echo; the association echo -> body goes to the scoring rows, kept here.

A look (loop.interface.Look) is commanded in the ship frame as the radar knows it; the array forms the beam in the TRUE
ship frame, so the beam axis is dir_ship in the true ship frame, and a navigation error is a real pointing error. For
each body at the look's instant:
  - its state interpolated between the Truth records (geometry.states_at, Hermite: I3), seen from the apertures
    (geometry.array_state: the true attitude of the ship, SLERP between the records, the apertures' speed from its
    rotation);
  - O4: no echo from a body that does not exist at that instant (not appeared yet, gone, impact);
  - O2: no echo from a body hidden by a celestial body (occultation of the nearest record of the run's geometry);
  - O1: an echo when the body lies within beam_cone_hpbw x hpbw of the beam axis (main lobe and first side lobes: the
    antenna gain of step 6.4-3 weighs it), none beyond;
  - O3: a body masked by the ship's structure keeps its echo (its loss enters the SNR in 6.4-3);
  - its RCS at the look's frequency and polarisation (transmitted field along the face's e_v for V, e_u for H): from
    its calculator table by its full attitude (sim/rcs_truth.py; the pointing jitter of a KKV included) when it has a
    file, else from its class's aspect table at that frequency by the angle off its nose, plus its RCS offset; the
    nose / attitude of a body without a recorded attitude is the one of the nearest record (slow: relative or
    inertial rules; a tumbling body is the coarsest case); the fluctuation is drawn in 6.4-3.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import List, Optional, Tuple

import numpy as np

from core import optimizer as opt
from core import radar_model as rm
from core.params import P
from loop.interface import Echo, Look

from . import geometry as geo
from . import rcs_truth as rt
from .propagate import Truth

CONE_HPBW = float(P.get("sim.oracle.beam_cone_hpbw"))
_FACES = [tuple(np.array(v, float) for v in opt.face_frame(p)) for p in opt.FACE_PHI]      # (n, e_u, e_v) per face


LN10_10 = math.log(10.0) / 10.0


@lru_cache(maxsize=256)
def _class_shape(cls: str, overrides_json: str, f_ghz: float) -> float:
    """Gamma shape of a class's power from one look to the next (its Swerling case: SW1/2 1, SW3/4 2, SW0 steady)."""
    import json
    tgt = rm.target_for_sector({"id": "oracle", "target_type": cls, **json.loads(overrides_json)})
    return float(rm.FLUCTUATIONS[tgt.fluctuation(float(f_ghz))])


@lru_cache(maxsize=256)
def _class_table(cls: str, overrides_json: str, f_ghz: float) -> np.ndarray:
    """A class's aspect table (181 values, dBsm, 0..180 deg off the nose) at f_ghz."""
    import json
    tgt = rm.target_for_sector({"id": "oracle", "target_type": cls, **json.loads(overrides_json)})
    return np.asarray(tgt.aspect_table_db(float(f_ghz)), float)


class Oracle:
    """The answers of one run's world to the looks: look(lk) -> [Echo]; scoring: rows (look_id, echo index, body id)
    of the echoes given (Truth side, for 6.6)."""

    def __init__(self, sc: dict, truth: Truth, g: "geo.Geometry", seed: Optional[int] = None):
        """seed (RMPv2 R1 d, C2 C3 C7 E3 E4): the RCS of every echo is drawn per look (log-normal with the spread of
        the calculator's cell, mean power kept; a body without a file: a Gamma power of its class's Swerling shape,
        mean 1), with this session seed; None: the mean RCS (no draw, as step 6.4-1)."""
        import json
        self.sc, self.truth, self.g = sc, truth, g
        self.rng = np.random.default_rng([int(seed), 6401]) if seed is not None else None
        specs = geo._specs(sc, truth)
        self.rows = list(range(1, len(truth.ids)))                 # geometry column j = truth row j + 1
        self.ids = [truth.ids[i] for i in self.rows]
        self.cls = [truth.classes[i] for i in self.rows]
        self.ov = [json.dumps(specs[i].get("overrides", {}), sort_keys=True) for i in self.rows]
        self.files = list(g.rcs_file) if len(g.rcs_file) == len(self.rows) else [""] * len(self.rows)
        self.offs = np.asarray(g.rcs_offset_db, float)
        self.att = {oid: k for k, oid in enumerate(truth.att_ids)}
        self.scoring: List[Tuple[int, int, str]] = []

    # ---------------------------------------------------------------------------------------------------------------
    def _record(self, t: float) -> int:
        ts = self.g.t_s
        return int(np.clip(np.rint(np.interp(t, ts, np.arange(len(ts)))), 0, len(ts) - 1))

    def look(self, lk: Look) -> List[Echo]:
        tr, t = self.truth, float(lk.t_s)
        m = geo._ship_m(tr, t)                                      # true ship body -> ICRF
        r, v = geo.states_at(tr, t)
        ra, va = geo.array_state(tr, t, r[0], v[0])                 # the apertures (with the ship's rotation)
        d_c = np.asarray(lk.dir_ship, float)                        # the beam axis, true ship frame
        los = r[self.rows] - ra                                     # (n_o, 3) ICRF
        rng = np.linalg.norm(los, axis=1)
        ok = np.isfinite(rng) & (rng > 0.0)                         # O4
        k = self._record(t)
        occ = np.asarray(self.g.occulted_by[k], int)
        ok &= occ < 0                                               # O2
        with np.errstate(invalid="ignore", divide="ignore"):
            u = los / rng[:, None]
            d_t = u @ m                                             # ship frame
            ang = np.degrees(np.arccos(np.clip(d_t @ d_c, -1.0, 1.0)))
        ok &= ang <= CONE_HPBW * float(lk.hpbw_deg)                 # O1
        js = np.flatnonzero(ok)
        if not len(js):
            return []
        n_f, e_u, e_v = _FACES[int(lk.face)]
        a_h = e_u - (e_u @ d_c) * d_c                               # local axes at the beam axis (face's u, v)
        a_h /= np.linalg.norm(a_h)
        a_v = np.cross(d_c, a_h)
        e_tx = m @ (e_v if lk.pol == "V" else e_u)                  # transmitted field, ICRF
        out = []
        for j in js.tolist():
            i = self.rows[j]
            dt = d_t[j]
            rr = 1e3 * float(u[j] @ (v[i] - va))                    # > 0: opening
            off_u = math.degrees(math.atan2(float(dt @ a_h), float(dt @ d_c)))
            off_v = math.degrees(math.atan2(float(dt @ a_v), float(dt @ d_c)))
            rcs = self._rcs(j, t, k, -u[j], e_tx, lk)
            bl = float(self.g.block_loss_db[k, j]) if self.g.block_loss_db is not None else 0.0
            out.append(Echo(look_id=int(lk.look_id), range_km=float(rng[j]), range_rate_mps=rr, off_u_deg=off_u,
                            off_v_deg=off_v, rcs_dbsm=rcs,
                            path_loss_db=2.0 * bl if math.isfinite(bl) else 0.0))   # O3: two passes
            self.scoring.append((int(lk.look_id), len(out) - 1, self.ids[j]))
        return out

    def _body_matrix(self, j: int, t: float, k: int) -> np.ndarray:
        """Body -> ICRF of the body of column j at t: its recorded attitude (with a KKV's jitter), else the frame of its
        nose at the nearest record."""
        oid = self.ids[j]
        if oid in self.att:
            mo = self.truth.attitude(oid, t)
            if mo is not None:
                return mo
        nose = self.g.ship_m[k] @ np.asarray(self.g.nose_ship[k, j], float)
        return geo._frame_of_nose(nose[None])[0]

    def _rcs(self, j: int, t: float, k: int, to_radar: np.ndarray, e_tx: np.ndarray, lk: Look) -> float:
        mb = self._body_matrix(j, t, k)
        e = e_tx - (e_tx @ to_radar) * to_radar                     # the field normal to the line of sight
        e /= np.linalg.norm(e)
        if self.files[j]:
            el, az, psi = rt.aspect(mb[None], to_radar[None], e[None])
            tab = rt.table(self.files[j])
            mean = float(tab.dbsm(lk.band, float(lk.freq_ghz), el, az, psi)[0]) + float(self.offs[j])
            if self.rng is None:
                return mean
            s = float(tab.spread_db(lk.band, float(lk.freq_ghz), el, az, psi)[0]) * LN10_10
            return mean + (s * float(self.rng.standard_normal()) - 0.5 * s * s) / LN10_10 if s > 0.0 else mean
        a = math.degrees(math.acos(max(-1.0, min(1.0, float(mb[:, 2] @ to_radar)))))
        tab = _class_table(self.cls[j], self.ov[j], round(float(lk.freq_ghz), 4))
        mean = float(np.interp(a, np.arange(len(tab), dtype=float), tab)) + float(self.offs[j])
        if self.rng is None:
            return mean
        k = _class_shape(self.cls[j], self.ov[j], round(float(lk.freq_ghz), 4))
        if not math.isfinite(k):
            return mean
        return mean + 10.0 * math.log10(max(float(self.rng.gamma(k, 1.0 / k)), 1e-30))
