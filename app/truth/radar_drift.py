#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR_DRIFT -- how far the world has moved from the plan the radar plays (RMPv2 R5-min, decisions M15 and M18 of
Documentation/radar/RMPv2_specification.md, the user, 10 December 2026). World side: it reads Truth (the run of the flight
plan) and the sky; the radar never sees it. Shown by the Radar Mission Player, never fed back into the engine.

  attitude_deg(t)   the angle the ship has turned since t_nav, the instant its plan was computed at (the plan's
                    pointings are fixed in the ship frame of t_nav, E2);
  sky_db(t, looks)  per face, among the face's recent looks (direction in the ship frame, band, frequency), the
                    signed gap of largest size 10 log10(T_sys real / T_sys plan): T_sys with the sky of t_nav (the
                    plan's) and with the sky at t, at the same ship-frame directions (bodies, galaxy, stand-off
                    jammers, the ship's structure; radar/rf/sky.py, radar/rf/environment.py). > 0: noisier than planned.
"""
from __future__ import annotations

import math
from typing import Dict, Optional, Sequence, Tuple

import numpy as np

from radar.rf import environment as env
from radar.rf import radar_model as rm
from radar.rf import sky as skym
from radar.plan.optimizer import FACE_PHI, face_frame
from infra.params import P

from . import engine

ATT_ALERT_DEG = float(P.get("tool.loop.drift_att_alert_deg"))
SKY_ALERT_DB = float(P.get("tool.loop.drift_sky_alert_db"))
_FRAMES = [face_frame(p) for p in FACE_PHI]


class DriftMeter:
    """The drift of the world from the plan fixed at t_nav (M15, M18)."""

    def __init__(self, sc: dict, truth, t_nav_s: float, rx_sll_db: float):
        self.sc, self.truth, self.t_nav = sc, truth, float(t_nav_s)
        self.rx_sll_db = float(rx_sll_db)
        self.m_nav = np.asarray(truth.attitude("ship", self.t_nav), float)
        self._plan_sky = engine.sky_at(sc, truth, self.t_nav)

    def attitude_deg(self, t_s: float) -> float:
        """The rotation angle between the ship's attitude at t_s and at t_nav (deg)."""
        m = np.asarray(self.truth.attitude("ship", float(t_s)), float)
        r = self.m_nav.T @ m                         # (atan2 of the rotation's sine and cosine: exact near 0)
        sin = 0.5 * float(np.linalg.norm([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]))
        return math.degrees(math.atan2(sin, (float(np.trace(r)) - 1.0) / 2.0))

    def _t_sys(self, sky: dict, face: int, band: str, f_ghz: float, dirs: np.ndarray) -> np.ndarray:
        sll = self.rx_sll_db
        own = np.full(len(dirs), int(face))
        rise, _parts = skym.rise_k(skym.parse(sky), band, f_ghz, sll, _FRAMES, dirs, own)
        rise = rise + env.structure_rise_k(int(face), dirs, band, f_ghz, sll)
        for v in env.jammer_rise_k(env.jammers(sky), int(face), dirs, band, f_ghz, sll).values():
            rise = rise + v
        return np.array([rm.t_sys_with_rise(rm.BANDS[band], float(x)) for x in rise])

    def sky_db(self, t_s: float, looks: Dict[int, Sequence[Tuple[Tuple[float, float, float], str, float]]]
               ) -> Dict[int, Optional[float]]:
        """Per face (0-3): the signed gap of largest size over its looks, None without a look."""
        real = engine.sky_at(self.sc, self.truth, float(t_s))
        out: Dict[int, Optional[float]] = {}
        for face in range(4):
            lk = list(looks.get(face, ()))
            if not lk:
                out[face] = None
                continue
            worst = 0.0
            groups: Dict[Tuple[str, float], list] = {}
            for d, band, f in lk:
                groups.setdefault((band, round(float(f), 6)), []).append(d)
            for (band, f), ds in groups.items():
                dirs = np.asarray(ds, float).reshape(-1, 3)
                gap = 10.0 * np.log10(self._t_sys(real, face, band, f, dirs) / self._t_sys(self._plan_sky, face, band,
                                                                                            f, dirs))
                k = int(np.argmax(np.abs(gap)))
                if abs(gap[k]) > abs(worst):
                    worst = float(gap[k])
            out[face] = worst
        return out


def plan_rx_sll_db(plan_result: dict) -> float:
    """The receive side-lobe level of the plan's volumes (one setting for S and Ku per volume): the highest of them,
    the least side-lobe suppression; ValueError when the plan has none."""
    vals = [float(s["rx_sll_db"]) for s in plan_result.get("sectors", []) if s.get("rx_sll_db") is not None]
    if not vals:
        raise ValueError("the plan carries no rx_sll_db")
    return max(vals)
