#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-4 -- the live allocator (Documentation/Realtime_pointing_model.md section 10).

LiveMission.update(mission at t) plans the whole mission at the present attitude and orbit with nothing from a
precomputed plan, the way a RULES LIGHT plan does it (optimizer._run with planner LIGHT: one global pass, no
re-planning of a degraded volume), with the planner's own mission-level functions:

  1. every volume's own plan (radar/rt/allocate.live_plan: library, mask, live sky, positions, surface columns, the
     joint waveform choice), its relief left out;
  2. the RELIEF between volumes (radar/plan/redundancy.relief, the planner's function on the live plans: the
     directions of a volume whose need a volume of the same or higher priority already meets, taken out of its
     budget), with what the allocation serves each volume as LIGHT judges it (its range and its revisit asked: a LIGHT
     plan re-plans no degraded volume, so its confirmation leaves none cut); a volume relieved planned again with its
     relief code ("_relief"), relieved in full: RELIEVED (no face of its own, its own plan kept);
  3. per volume its faces (optimise_sector's figures) and its FACE OVERLAP (optimizer.face_overlap: the load a
     neighbouring face could take over, plan unchanged);
  4. the final allocation rule (radar/plan/allocation.allocate_rule, served by solve_greedy as in a LIGHT plan: tiers,
     just need, P5 then P4 shed, never P1), then the MISSION-LEVEL FACE REBALANCING (allocation.moved_results: a search
     share the rule serves on a neighbouring face at a lower cost gets its face totals from the rule's split, marked
     "_moved", the planned faces under "_faces_planned") and the rule again on the moved totals (optimizer
     ._assemble_moved).

Inputs the play gives (never computed here): the confirmation / track loads and the always-on processing ("tracking",
"compute": the planner's result sections, e.g. from the live load or the track file; none: the search and the
always-on of the radar model only). The relief and the moves do not depend on them (the moves are per share at the
least cost; the relief judges each volume at its request); the levels, statuses and revisits held do.

Kept across updates: the live sky (radar/rt/livesky.LiveSky), the spacing in play ([D] #23, allocate.LiveChoice) when
asked, the relief per identical inputs (the volumes' places and plans), the face overlap per plan.

Not here (section 10, open): the margin reuse PRIO_SEARCH (bound by the compute budget's beams and memory bandwidth,
which need the full assembly), the peak of targets, the verdict.
"""
from __future__ import annotations

import copy
import hashlib
import time
from typing import Dict, Optional

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm


def _plan_dict(vp: dict) -> dict:
    """The planner's "_plan" of a live volume plan (the keys the redundancy test reads)."""
    return {"freq_ghz": vp["freq_ghz"], "beam_spacing_hpbw": vp["beam_spacing_hpbw"], "wf": list(vp["wf"]),
            "pfa": list(vp["pfa"]), "pulse_scale": list(vp["pulse_scale"]), "short": list(vp["short"]),
            "range_km": list(vp["range_km"]), "positions": list(vp["positions"])}


def _digest(vp: Optional[dict]) -> str:
    if vp is None:
        return "-"
    h = hashlib.blake2b(digest_size=16)
    h.update(repr((vp["freq_ghz"], vp["beam_spacing_hpbw"], vp["pfa_level"])).encode())
    h.update(np.asarray(vp["choice"]).tobytes())
    h.update(np.asarray(vp["pulse_scale"], dtype=float).tobytes())
    h.update(np.asarray(vp["range_km"], dtype=float).tobytes())
    return h.hexdigest()


def faces_of(vp: dict, p_avg_max_w: float, rr: float) -> Dict[str, dict]:
    """The volume's faces as optimizer.optimise_sector reports them (positions, energy per refresh, dissipation,
    energy / time fractions, mean power, largest scan angle)."""
    plan, P = vp["_plan_obj"], vp["_P"]
    faces = {}
    for k in range(4):
        if P[k].sum() <= 0:
            continue
        e_tot = float(plan.fe[k]) * p_avg_max_w * rr
        heat = float((P[k] * plan.e_bin * (1.0 - plan.pae_bin)).sum()) / rr
        faces[str(k)] = {"positions": round(float(P[k].sum()), 1), "energy_J_per_refresh": e_tot,
                         "dissipation_kW": heat / 1e3, "dissipation_kW_m2": heat / 1e3 / rm.TOTAL_AREA_M2,
                         "energy_fraction": float(plan.fe[k]), "time_fraction": float(plan.ft[k]),
                         "avg_power_kW": e_tot / rr / 1e3,
                         "theta_max_deg": float(np.flatnonzero(P[k] > 0).max() + 1) * mo.THETA_BIN_DEG}
    return faces


class LiveMission:
    """The live allocator of one mission (module docstring). choice: None = every spacing at every update (the
    planner's choice, for the comparisons), else an allocate.LiveChoice ([D] #23)."""

    def __init__(self, live=None, choice=None):
        from radar.rt import livesky as ls
        self.live = live if live is not None else ls.LiveSky()
        self.choice = choice
        self._relief: Dict[str, dict] = {}
        self._overlap: Dict[tuple, dict] = {}
        self.stats = {"relief_computed": 0, "relief_kept": 0}

    def _plan(self, sec: dict, sky, t_s: float, em: float, eM: float, tm: dict) -> Optional[dict]:
        from radar.rt import allocate as al
        if self.choice is not None:
            return self.choice.plan(self.live, sec, sky, t_s, em, eM, times=tm)
        return al.live_plan(self.live, sec, sky, em, eM, times=tm)

    def update(self, mission: dict, t_s: float = 0.0, tracking: Optional[dict] = None,
               compute: Optional[dict] = None) -> dict:
        """The live plan of the mission at t_s (mission: the mission at that instant from the simulator, its volumes
        in their own frames, its navigation and sky). Returns {"sectors": per volume the planner's result keys
        (status, faces, face_overlap, _plan, frequency, beam_spacing_hpbw, rr_target_s, relieved_by, _moved /
        _faces_planned) and "_rt" (the live plan), "relief", "faces_total", "power_allocation", "moves", "times"}."""
        from infra import mission as _md
        from radar.estimate import rules
        from radar.plan import allocation, redundancy
        from radar.rf import frames
        from radar.rt import geometry as geo
        t0 = time.perf_counter()
        times: Dict[str, float] = {}
        mis = copy.deepcopy(mission)
        mis.setdefault("global", {})["planner"] = rules.LIGHT
        _md.normalise_tracking(mis, migrate=False)
        m_res, _alerts = frames.resolve(mis)
        g = m_res.get("global", {})
        sky = g.get("sky")
        em, eM = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
        sph = mo._sphere(em, eM)
        marked = rules.mark(mo.with_spectrum(m_res), True)        # (the sectors as a LIGHT plan sees them)
        secs = [{k: v for k, v in s.items() if k != "_relief"} for s in m_res["sectors"]]
        msecs = {s["id"]: s for s in marked["sectors"]}
        p_avg = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
        times["resolve"] = time.perf_counter() - t0
        # 1. every volume's own plan
        t = time.perf_counter()
        tm1: Dict[str, float] = {}
        first = {s["id"]: self._plan(s, sky, t_s, em, eM, tm1) for s in secs}
        times["plans"] = time.perf_counter() - t
        times.update({f"plans.{k}": v for k, v in tm1.items()})
        # 2. the relief, per identical inputs
        t = time.perf_counter()
        rl: Dict[str, dict] = {}
        if redundancy.RELIEF_ON:
            served = {s["id"]: (1.0, float(s["rr_target_s"])) for s in secs}     # (LIGHT: no volume re-planned)
            key = repr([(s["id"], mo.sector_geometry_key(s), mo._env_key(s), _digest(first[s["id"]])) for s in secs]
                       + [em, eM, repr(sky)])
            got = self._relief.get(key)
            if got is None:
                plans = {sid: (_plan_dict(vp) if vp is not None else None) for sid, vp in first.items()}
                try:
                    got = redundancy.relief(list(marked["sectors"]), sph, em, eM, sky, g, served, plans)
                except Exception:  # noqa: BLE001 -- a relief the model refuses: none (as optimizer._run)
                    got = {}
                self._relief[key] = got
                if len(self._relief) > 32:
                    self._relief.pop(next(iter(self._relief)))
                self.stats["relief_computed"] += 1
            else:
                self.stats["relief_kept"] += 1
            rl = got
        times["relief"] = time.perf_counter() - t
        # 3. the relieved volumes planned again; faces and face overlap
        t = time.perf_counter()
        tm2: Dict[str, float] = {}
        results = []

        def overlap(sid: str, sec_p: dict, vp: dict) -> dict:
            okey = (sid, id(vp["_plan_obj"]), mo.sector_geometry_key(sec_p), sec_p.get("_relief"))
            fov = self._overlap.get(okey)
            if fov is None or fov[0] is not vp["_plan_obj"]:
                from radar.rt import library as rtl
                lib = rtl.library(sec_p, sky)
                msec = dict(msecs[sid], **({"_relief": sec_p["_relief"]} if "_relief" in sec_p else {}))
                msec = dict(msec, _grid_spacing=vp["beam_spacing_hpbw"])
                fo = mo.face_overlap(msec, sph, geo.mask(sec_p, sph), vp["freq_ghz"], vp["_plan_obj"], lib.cands,
                                     list(vp["pfa_level"]), mo.sector_target(msec), p_avg)
                fov = (vp["_plan_obj"], fo)
                self._overlap[okey] = fov
                if len(self._overlap) > 256:
                    self._overlap.pop(next(iter(self._overlap)))
            return fov[1]

        for s in secs:
            sid = s["id"]
            vp, sec_p = first[sid], s
            if sid in rl:
                sec_p = dict(s, _relief=rl[sid]["code"])
                vp = self._plan(sec_p, sky, t_s, em, eM, tm2)
            rr = float(s["rr_target_s"])
            if vp is None:
                own = first[sid]
                if sid in rl and own is not None:            # (optimizer._run: relieved in full)
                    results.append({"id": sid, "status": "RELIEVED", "relieved_by": list(rl[sid]["by"]), "faces": {},
                                    "positions_total": 0.0, "rr_target_s": rr, "_plan": _plan_dict(own),
                                    "frequency": {"freq_ghz": own["freq_ghz"]},
                                    "beam_spacing_hpbw": own["beam_spacing_hpbw"],
                                    "face_overlap": overlap(sid, s, own), "_rt": own})   # (its own plan's, as LIGHT)
                else:
                    results.append({"id": sid, "status": "NO_POSITION", "faces": {}, "rr_target_s": rr,
                                    "positions_total": 0.0, "_rt": None})
                continue
            fov = overlap(sid, sec_p, vp)
            faces = faces_of(vp, p_avg, rr)
            results.append({"id": sid, "status": "OK", "faces": faces, "rr_target_s": rr,
                            "positions_total": round(float(np.sum(vp["positions"])), 1),
                            "frequency": {"freq_ghz": vp["freq_ghz"]}, "beam_spacing_hpbw": vp["beam_spacing_hpbw"],
                            "_plan": _plan_dict(vp), "face_overlap": fov, "_rt": vp,
                            **({"relieved_share": rl[sid]["share"], "relieved_by": list(rl[sid]["by"])}
                               if sid in rl else {})})
        times["relieved"] = time.perf_counter() - t
        times.update({f"relieved.{k}": v for k, v in tm2.items()})
        # 4. the allocation rule, the moves between faces, the rule again on the moved totals
        t = time.perf_counter()
        cap = g.get("face_elec_mw") or None
        out = {"global": {"face_elec_avail_kW": p_avg / 1e3, "face_elec_cap_mw": cap, "eps_min_deg": em,
                          "eps_max_deg": eM},
               "sectors": results, "tracking": tracking or {}, "compute": compute or {}}
        with rules.running(True, True):
            out["power_allocation"] = allocation.allocate_rule(marked, out)
            moved, moves = allocation.moved_results(out)
            if moves:
                out["sectors"] = moved
                out["power_allocation"] = allocation.allocate_rule(marked, out)
        out["moves"] = moves
        tot = {k: {"energy_fraction": 0.0, "time_fraction": 0.0, "positions": 0.0} for k in range(4)}
        for r in out["sectors"]:
            for k, fc in r.get("faces", {}).items():
                for kk in tot[int(k)]:
                    tot[int(k)][kk] += float(fc.get(kk, 0.0))
        out["faces_total"] = {str(k): v for k, v in tot.items()}
        out["relief"] = {sid: {"share": v["share"], "by": list(v["by"]), "code": v["code"]} for sid, v in rl.items()}
        times["allocation"] = time.perf_counter() - t
        times["total"] = time.perf_counter() - t0
        out["times"] = times
        out["t_s"] = float(t_s)
        return out
