#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HOLD -- whether the radar still holds each watched volume at an instant (Documentation/radar/Volume_hold_display.md, step H1;
recommendation and values validated by the user on 13 December 2026, provisionally). No GUI: the display (step H3, the
volume labels of ui/common/sim_view.py) reads the summaries.

Per volume, on a ship-frame direction raster of tool.display.hold.grid_res_deg (radar.plan.optimizer.Sphere: the faces
and the sector masks of the optimiser), the cells of the volume resolved at t (radar/rf/frames.resolve_sector with the
navigation at t) each get a code:

  NOFACE   no face scans the direction at t (scan-limit cones, rear dead cone, the mission's eps window); or the plan
           played has no pointing there (the direction, seen at the plan's attitude, lay outside every face), or the
           plan's face can no longer scan it (gap A3: a pointing turned beyond its face is not transmitted, no handover)
  MASKED   the face scans it but the ship's structure blocks it (blockage loss above ship.block_mask_db per pass,
           radar/rf/environment.blockage, as optimizer._environment)
  SHORT    scanned, but the range held is below tool.display.hold.short_frac x the asked range: the waveform reserved
           at the plan's scan angle theta_p is played at the true angle theta (gap A2, radar/loop/outcome.py: +40 log10
           (h(theta) / h(theta_i)) on the SNR, the range proportional to h), ratio = reach_i x h(theta) / h(theta_i) /
           range asked, reach_i = full-pulse range x pulse_scale^(1/4) of the plan's bin i of theta_p (as
           radar/loop/tables.sector_table), capped at 1
  HELD     otherwise.

A not-held cell that was already not held geometrically at the reference attitude (the navigation of t_nav, the
mission preparation's) is STRUCTURAL: a baseline (a full sphere's rear dead cone), never an alert. The shares are
solid-angle weighted (cells' d_omega). The regime: "transient" when the attitude at t has turned by more than
tool.loop.replan_attitude_deg since the plan played (re-plan pending), "planned" otherwise.

LATE and SHED (engine figures, step H2) are not computed here yet.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Dict, Optional, Tuple

import numpy as np

from infra.params import P
from radar.plan import optimizer as mo
from radar.rf import environment as env
from radar.rf import frames
from radar.rf import radar_model as rm

_T = "tool.display.hold."
GRID_RES_DEG = float(P.get(_T + "grid_res_deg"))
REFRESH_S = float(P.get(_T + "refresh_s"))
SHORT_FRAC = float(P.get(_T + "short_frac"))
LATE_FACTOR = float(P.get(_T + "late_factor"))         # (step H2)
MINOR_SHARE = float(P.get(_T + "minor_share"))
LOST_SHARE = float(P.get(_T + "lost_share"))
ON_S = float(P.get(_T + "on_s"))
OFF_S = float(P.get(_T + "off_s"))
COLOR_TRANSIENT = str(P.get(_T + "color_transient"))
COLOR_PLANNED = str(P.get(_T + "color_planned"))
COLOR_STRUCTURAL = str(P.get(_T + "color_structural"))
REPLAN_ATTITUDE_DEG = float(P.get("tool.loop.replan_attitude_deg"))

HELD, NOFACE, MASKED, SHORT = 0, 1, 2, 3
CAUSES = ("NOFACE", "MASKED", "SHORT")                  # index + 1 = the code
CAUSE_TEXT = {"NOFACE": "NO FACE", "MASKED": "MASKED", "SHORT": "SHORT"}


def _scan_margin(k: int, d: np.ndarray) -> np.ndarray:
    """radar/rf/geometry.scan_margin (deg, > 0 inside face k's scan-limit cone), imported late (pyvista)."""
    from radar.rf import geometry as cgeo
    return cgeo.scan_margin(k, d)


@lru_cache(maxsize=16)
def _scan_h(f_ghz: float) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """(theta deg, h(theta) = R(theta) / R(0)) at f on the 1-deg bin centres up to the scan limit: optimizer.
    _scan_factor, the look tables' h (radar/loop/tables.py). None if the model refuses. (The first call in a process
    that has not used the radar model costs ~0.9 s: its pattern caches.)"""
    n_h = int(math.ceil(rm.SECTOR_RADIUS_DEG / mo.THETA_BIN_DEG)) + 1
    h = mo._scan_factor(f_ghz, n_h)
    return None if h is None else (mo._theta_centres(f_ghz, n_h), np.asarray(h, float))


def _turn_deg(q_a, q_b) -> float:
    """Angle (deg) of the rotation between two attitudes (unit quaternions ship -> ICRF)."""
    c = abs(float(np.dot(np.asarray(q_a, float), np.asarray(q_b, float))))
    return math.degrees(2.0 * math.acos(min(1.0, c)))


def _blocked(owner: np.ndarray, d: np.ndarray) -> np.ndarray:
    """Directions d (n, 3) of the ship frame blocked by the structure for their face (owner < 0: False)."""
    out = np.zeros(len(d), bool)
    for k in np.unique(owner):
        if k < 0:
            continue
        s = owner == k
        out[s] = env.block_loss_db(env.blockage(int(k), d[s], "S")[0]) > env.BLOCK_MASK_DB
    return out


class _Reach:
    """The plan's range held per scan bin of one sector: reach_i / range asked and h(theta_i), with h(theta)."""

    def __init__(self, rec: dict, range_km: float):
        self.ok = False
        r_req = float(range_km or 0.0)
        if r_req <= 0.0:
            return
        pl = rec.get("_plan")
        if pl and pl.get("range_km"):                   # (the detailed plan: 1-deg bins, as the look tables)
            f = float(pl["freq_ghz"])
            nb = len(pl["range_km"])
            reach = np.array([float(r) * float(s) ** 0.25 if (r is not None and s is not None) else np.nan
                              for r, s in zip(pl["range_km"], pl["pulse_scale"])], float)
            th_ref = mo._theta_centres(f, nb)
            step = float(mo.THETA_BIN_DEG)
        elif rec.get("wf_by_bin"):                      # (a kept result: its report bins, range at the bin's max)
            f = float((rec.get("frequency") or {}).get("freq_ghz") or 0.0)
            if f <= 0.0:
                return
            bins = rec["wf_by_bin"]
            reach = np.array([float(b.get("range_km_at_bin_max") or np.nan) * float(b.get("pulse_scale") or 1.0) ** 0.25
                              for b in bins], float)
            th_ref = np.array([float(b["theta_hi_deg"]) for b in bins], float)
            step = float(bins[0]["theta_hi_deg"]) - float(bins[0]["theta_lo_deg"]) or 1.0
        else:
            return
        ok = np.flatnonzero(np.isfinite(reach) & (reach > 0.0))
        if not len(ok):
            return
        # (a bin without a waveform takes the nearest one's: the plan points there with its neighbour's)
        reach = reach[ok[np.abs(np.arange(len(reach))[:, None] - ok[None, :]).argmin(axis=1)]]
        sh = _scan_h(round(f, 6))
        if sh is None:
            return
        self.th_h, self.h = sh
        self.ratio_i = reach / r_req
        self.h_i = np.interp(th_ref, self.th_h, self.h)
        self.step = step
        self.ok = True

    def ratio(self, theta_plan: np.ndarray, theta_t: np.ndarray) -> np.ndarray:
        i = np.clip((theta_plan / self.step).astype(int), 0, len(self.ratio_i) - 1)
        return np.minimum(1.0, self.ratio_i[i] * np.interp(theta_t, self.th_h, self.h) / self.h_i[i])


class HoldMap:
    """The hold of every watched volume of a mission. update(nav_t, plan_result, nav_plan, nav_ref) -> per volume id
    a summary (see update); the raster, its unit vectors and the structure's mask per cell are built once."""

    def __init__(self, mission: dict, res_deg: float = GRID_RES_DEG):
        self.mission = mission
        g = mission.get("global", {}) or {}
        self.e0, self.e1 = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
        self.sph = mo.Sphere(res_deg=res_deg)
        p, e = np.radians(self.sph.phi), np.radians(self.sph.eps)
        self.dirs = np.stack([np.cos(e) * np.cos(p), np.cos(e) * np.sin(p), np.sin(e)], axis=-1).reshape(-1, 3)
        self.d_omega = self.sph.d_omega.ravel()
        self.owner = self.sph.owner.ravel()
        self.covered = self.sph.scanned(self.e0, self.e1).ravel()
        self.blocked = _blocked(self.owner, self.dirs)
        self.normals = np.array([mo.face_frame(p_)[0] for p_ in mo.FACE_PHI], float)
        self._res, self._reach = None, {}

    # ---------------------------------------------------------------------------------------------------- plan
    def _plan_sectors(self, plan_result: Optional[dict]) -> Dict[str, dict]:
        if plan_result is not self._res:                  # (a new plan swapped in: its tables again)
            self._res, self._reach = plan_result, {}
        return {str(r.get("id")): r for r in (plan_result or {}).get("sectors", []) if r.get("id") is not None}

    def _reach_of(self, sid: str, rec: Optional[dict], range_km: float) -> Optional[_Reach]:
        if rec is None or rec.get("status") != "OK":     # (relieved, failed, no plan: no range test)
            return None
        if sid not in self._reach:
            self._reach[sid] = _Reach(rec, range_km)
        r = self._reach[sid]
        return r if r.ok else None

    # ---------------------------------------------------------------------------------------------------- update
    def _geo_ok(self, d: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """For ship-frame directions d not on the raster: (owner, w, held geometrically: a face scans, eps window,
        not blocked)."""
        owner, w, _u, _v = mo.face_of(d[:, 0], d[:, 1], d[:, 2])
        eps = np.degrees(np.arcsin(np.clip(d[:, 2], -1.0, 1.0)))
        ok = (owner >= 0) & (eps >= self.e0) & (eps <= self.e1)
        ok &= ~_blocked(np.where(ok, owner, -1), d)
        return owner, w, ok

    def update(self, nav_t: dict, plan_result: Optional[dict] = None, nav_plan: Optional[dict] = None,
               nav_ref: Optional[dict] = None, with_cells: bool = False) -> Dict[str, Optional[dict]]:
        """nav_t, nav_plan, nav_ref: navigation messages (radar/rf/frames format) at t, at the instant of the plan
        played (None: t) and at the mission's t_nav (None: nav_plan's). Per volume id (raw id or "_idx<i>", as the
        3D views name them) None (the volume refused at t) or {"share": {cause: share of the volume's solid angle not
        held for that cause, structural cells left out}, "unheld_share": their sum, "structural_share", "dominant":
        the cause with the largest share or None, "worst_ratio": the lowest range ratio over the cells scanned (None
        without a plan's range), "regime": "transient" / "planned", "turn_deg": the attitude turned since the plan,
        "level": None / "not held" / "lost" (minor_share, lost_share), "frame"; with_cells: "cells" (raster flat
        indices), "codes", "ratio", "structural" per cell}."""
        nav_plan = nav_t if nav_plan is None else nav_plan
        nav_ref = nav_plan if nav_ref is None else nav_ref
        n_t, n_p, n_r = frames.Nav(nav_t), frames.Nav(nav_plan), frames.Nav(nav_ref)
        turn = _turn_deg(n_t.q, n_p.q)
        g = dict(self.mission.get("global", {}) or {}, nav=[nav_t])
        plan_secs = self._plan_sectors(plan_result)
        out: Dict[str, Optional[dict]] = {}
        for i, raw in enumerate(self.mission.get("sectors", [])):
            sid = str(raw.get("id") or f"_idx{i}")
            try:
                if frames.validate_sector(raw, g, sid):
                    out[sid] = None
                    continue
                sec = frames.resolve_sector(raw, g)
                m_t, _o = frames.sector_matrix(raw, n_t)
                m_p, _o = frames.sector_matrix(raw, n_p)
                m_r, _o = frames.sector_matrix(raw, n_r)
            except (ValueError, KeyError, TypeError):
                out[sid] = None
                continue
            cells = np.flatnonzero(self.sph.mask(sec).ravel())
            out[sid] = self._volume(sid, raw, cells, m_t, m_p, m_r, plan_secs.get(sid), turn, with_cells)
        return out

    def _volume(self, sid, raw, cells, m_t, m_p, m_r, rec, turn, with_cells) -> dict:
        d = self.dirs[cells]
        dw = self.d_omega[cells]
        tot = float(dw.sum())
        codes = np.full(len(cells), HELD, np.int8)
        geo = self.covered[cells]
        codes[~geo] = NOFACE
        codes[geo & self.blocked[cells]] = MASKED
        ratio = np.where(codes == HELD, 1.0, 0.0)
        # the plan played: each direction seen at the plan's attitude (the same direction of the volume's frame)
        reach = self._reach_of(sid, rec, float(raw.get("range_km", 0.0) or 0.0))
        if m_t is not None:
            d_p = d @ (m_t.T @ m_p)                       # (row vectors: d_p = M_p^T M_t d)
            d_r = d @ (m_t.T @ m_r)
        else:
            d_p = d_r = d
        if reach is not None:
            own_p, w_p, _u, _v = mo.face_of(d_p[:, 0], d_p[:, 1], d_p[:, 2])
            run = codes == HELD
            gone = run & (own_p < 0)                      # (no pointing of the plan there)
            for k in np.unique(own_p[run & (own_p >= 0)]):
                s = run & (own_p == k)
                gone[s] |= _scan_margin(int(k), d[s]) < 0.0      # (turned beyond its face: not transmitted, A3)
            codes[gone] = NOFACE
            ratio[gone] = 0.0
            live = codes == HELD
            if live.any():
                n_k = self.normals[own_p[live]]
                th_t = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", d[live], n_k), -1.0, 1.0)))
                th_p = np.degrees(np.arccos(np.clip(w_p[live], 0.0, 1.0)))
                ratio[live] = reach.ratio(th_p, th_t)
                sh = np.flatnonzero(live)[ratio[live] < SHORT_FRAC]
                codes[sh] = SHORT
        # structural: not held geometrically at the reference attitude already (t_nav)
        structural = codes != HELD
        if structural.any():
            if d_r is d:                                  # (the reference's attitude: the raster's own test)
                ref_ok = (self.covered & ~self.blocked)[cells[structural]]
            else:
                ref_ok = self._geo_ok(d_r[structural])[2]
            st = np.zeros(len(cells), bool)
            st[np.flatnonzero(structural)[~ref_ok]] = True
            structural = st
        share = {}
        for c, name in enumerate(CAUSES, start=1):
            share[name] = float(dw[(codes == c) & ~structural].sum()) / tot if tot > 0.0 else 0.0
        unheld = sum(share.values())
        dominant = max(share, key=share.get) if unheld > 0.0 else None
        scanned = (codes == HELD) | (codes == SHORT)
        out = {"share": share, "unheld_share": unheld,
               "structural_share": float(dw[structural].sum()) / tot if tot > 0.0 else 0.0,
               "dominant": dominant,
               "worst_ratio": float(ratio[scanned].min()) if (reach is not None and scanned.any()) else None,
               "regime": "transient" if turn > REPLAN_ATTITUDE_DEG else "planned", "turn_deg": turn,
               "level": ("lost" if unheld >= LOST_SHARE else "not held" if unheld > MINOR_SHARE else None),
               "frame": raw.get("frame", "ship")}
        if with_cells:
            out.update(cells=cells, codes=codes, ratio=ratio, structural=structural)
        return out


def flagged(rec: Optional[dict]) -> bool:
    """The volume is not held (above minor_share of its solid angle, structural holes aside)."""
    return bool(rec) and rec.get("level") is not None


def label_line(rec: Optional[dict]) -> Optional[Tuple[str, str]]:
    """The volume label's hold line (step H3) and its colour, None when held: "NOT HELD 35 % - NO FACE",
    "SHORT 0.78 R - 12 %", "LOST 60 % - NO FACE", with " - re-plan pending" in the transient regime (orange; red
    once planned or lost)."""
    if not flagged(rec):
        return None
    pct = 100.0 * float(rec["unheld_share"])
    cause = rec.get("dominant") or "NOFACE"
    if cause == "SHORT" and rec.get("worst_ratio") is not None:
        text = f"SHORT {rec['worst_ratio']:.2f} R - {pct:.0f} %"
    else:
        text = f"{'LOST' if rec['level'] == 'lost' else 'NOT HELD'} {pct:.0f} % - {CAUSE_TEXT[cause]}"
    transient = rec.get("regime") == "transient" and rec.get("frame", "ship") != "ship"
    if transient:
        text += " - re-plan pending"
    return text, (COLOR_TRANSIENT if transient and rec["level"] != "lost" else COLOR_PLANNED)


class HoldFlags:
    """Anti-flicker per volume (Volume_hold_display.md 2.4): a volume's not-held state declared after on_s, cleared
    after off_s of scenario time; a jump back in time (a seek) takes the states as they are."""

    def __init__(self, on_s: float = ON_S, off_s: float = OFF_S):
        self.on_s, self.off_s = float(on_s), float(off_s)
        self.shown: Dict[str, bool] = {}
        self._since: Dict[str, float] = {}
        self._t: Optional[float] = None

    def step(self, t: float, raw: Dict[str, bool]) -> Dict[str, bool]:
        t = float(t)
        if self._t is not None and t < self._t - 1e-9:
            self.shown = {s: bool(v) for s, v in raw.items()}
            self._since.clear()
        self._t = t
        for s, v in raw.items():
            v = bool(v)
            cur = self.shown.get(s, False)
            if v == cur:
                self._since.pop(s, None)
                continue
            t0 = self._since.setdefault(s, t)
            if t - t0 >= (self.on_s if v else self.off_s) - 1e-9:
                self.shown[s] = v
                self._since.pop(s, None)
        for s in [s for s in self.shown if s not in raw]:
            self.shown.pop(s)
            self._since.pop(s, None)
        return {s: self.shown.get(s, False) for s in raw}
