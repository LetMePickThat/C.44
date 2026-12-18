#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-4 -- the live allocator (Documentation/radar/Realtime_pointing_model.md section 10).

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

Kept across updates: the live sky (radar/rt/livesky.LiveSky, or a livesky.BackgroundSky that computes it in a background
thread, [D] #30: "sky_age_s" per volume and for the mission, the age of the sky used), the spacing in play ([D] #23, allocate.LiveChoice) when
asked, the relief per identical inputs (the volumes' places and plans), the face overlap per plan.

Not here (section 10, open): the margin reuse PRIO_SEARCH (bound by the compute budget's beams and memory bandwidth,
which need the full assembly), the peak of targets, the verdict.
"""
from __future__ import annotations

import copy as _copy
import hashlib
import threading
import time
from typing import Callable, Dict, Optional, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm


_T = "tool.display.rt."


def _req(sec: dict) -> str:
    """A volume's requirement and its place in its own frame (everything but the frame resolution)."""
    from radar.rf import frames
    return repr(sorted((k, repr(v)) for k, v in sec.items()
                       if k not in frames.RESOLVED_FIELDS and k not in ("_relief", "_compute_share")))


def _turn_deg(a, b) -> float:
    """Rotation (deg) between two frames ship -> volume (9-tuples, None = the ship frame)."""
    if a is None and b is None:
        return 0.0
    if a is None or b is None:
        return 180.0
    ma, mb = np.asarray(a, dtype=float).reshape(3, 3), np.asarray(b, dtype=float).reshape(3, 3)
    c = (float(np.trace(ma @ mb.T)) - 1.0) / 2.0
    return float(np.degrees(np.arccos(max(-1.0, min(1.0, c)))))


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

    def __init__(self, live=None, choice=None, relief_reuse_deg: Optional[float] = None,
                 relief_reuse_range_pct: Optional[float] = None, frame_relief: bool = False):
        from infra.params import P
        from radar.rt import livesky as ls
        self.live = live if live is not None else ls.LiveSky()
        self.choice = choice
        self.relief_deg = float(P.get(_T + "relief_reuse_deg") if relief_reuse_deg is None else relief_reuse_deg)
        self.relief_range = float(P.get(_T + "relief_reuse_range_pct") if relief_reuse_range_pct is None
                                  else relief_reuse_range_pct) / 100.0
        self._relief: Dict[str, dict] = {}
        self._rl_last: Optional[dict] = None
        self._ov_last: Dict[tuple, tuple] = {}
        self._overlap: Dict[tuple, dict] = {}
        self.progress = None                          # (RT-PERF) progress(stage, i, n, volume id) or None
        self.stats = {"relief_computed": 0, "relief_kept": 0, "relief_reused": 0, "overlap_computed": 0,
                      "overlap_reused": 0, "relief_turned": 0, "relief_background": 0}
        # (RT-5, [D] #46, user #37 option c) the relief in the volumes' own frames: off by default (RT-4's rule), on
        # for the hot updates (radar/rt/play.HotPlans)
        self.frame_relief = bool(frame_relief)
        self.bg_relief = BackgroundRelief() if self.frame_relief else None
        self._fr_last: Optional[dict] = None

    def _relief_close(self, secs, first) -> Optional[Dict[str, dict]]:
        """[D] (section 10): the last relief computed, kept while the same volumes with the same requirements are
        each turned less than relief_reuse_deg on the faces since then and plan the same waveforms (spacing, choice
        per bin, Pfa level) with ranges within relief_reuse_range_pct; None otherwise (0 / 0: never kept, exact)."""
        last = self._rl_last
        if last is None or (self.relief_deg <= 0.0 and self.relief_range <= 0.0):
            return None
        if [s["id"] for s in secs] != last["ids"]:
            return None
        for s in secs:
            sid = s["id"]
            if _req(s) != last["req"][sid]:
                return None
            if _turn_deg(s.get("frame_m"), last["frames"][sid]) >= self.relief_deg:
                return None
            if not self._same_plan(first[sid], last["plans"][sid]):
                return None
        return last["rl"]

    @staticmethod
    def _sig(vp: Optional[dict]):
        return None if vp is None else (vp["beam_spacing_hpbw"], vp["pfa_level"], np.array(vp["choice"]),
                                        np.asarray(vp["range_km"], dtype=float))

    def _same_plan(self, a: Optional[dict], b) -> bool:
        """Plan a (live) keeps the waveforms of the signature b (_sig): spacing, Pfa level, choice per bin, ranges
        within relief_reuse_range_pct."""
        if (a is None) != (b is None):
            return False
        if a is None:
            return True
        if (a["beam_spacing_hpbw"], a["pfa_level"]) != b[:2] or not np.array_equal(a["choice"], b[2]):
            return False
        r0, r1 = b[3], np.asarray(a["range_km"], dtype=float)
        ok = np.isfinite(r0) & np.isfinite(r1)
        return bool(np.array_equal(ok, np.isfinite(r0)) and (not ok.any() or float(
            np.max(np.abs(r1[ok] / r0[ok] - 1.0))) <= self.relief_range))

    def _plan(self, sec: dict, sky, t_s: float, em: float, eM: float, tm: dict) -> Optional[dict]:
        from radar.rt import allocate as al
        if self.choice is not None:
            return self.choice.plan(self.live, sec, sky, t_s, em, eM, times=tm)
        return al.live_plan(self.live, sec, sky, em, eM, times=tm, t_s=t_s)

    def _frame_relief(self, secs, first, marked, sph, em, eM, sky, g, t_s: float) -> Tuple[Dict[str, dict], float]:
        """RT-5 ([D] #46, user #37 option c, 13 December 2026): (the relief, its age s). Each relief raster is kept in
        its relieved volume's own frame (the frames at its computation) and brought to the present ship frame by that
        volume's rotation since (identity: the code itself, bit for bit). The relief is computed again when its inputs
        change (the volumes, their requirements and frames' names, their plans as _same_plan), never
        because of a turn: at once when every pair of the last relief is of one frame (a pair of the same frame turns
        rigidly), else in the background thread (BackgroundRelief: the last finished relief used, its age reported;
        the first waited for)."""
        from radar.plan import redundancy
        rkey = repr([(s["id"], _req(s), s.get("frame", "ship")) for s in secs] + [em, eM])   # (the sky through the
        # plans it changes)
        last = self._fr_last
        same = (last is not None and last["rkey"] == rkey
                and all(self._same_plan(first[s["id"]], last["plans"][s["id"]]) for s in secs))
        frame_of = {s["id"]: s.get("frame", "ship") for s in secs}
        served = {s["id"]: (1.0, float(s["rr_target_s"])) for s in secs}
        plans = {sid: (_plan_dict(vp) if vp is not None else None) for sid, vp in first.items()}
        frames_now = {s["id"]: s.get("frame_m") for s in secs}

        def compute():
            try:
                return redundancy.relief(list(marked["sectors"]), sph, em, eM, sky, g, served, plans)
            except Exception:  # noqa: BLE001 -- a relief the model refuses: none (as optimizer._run)
                return {}
        age = 0.0
        if not same:
            cross = last is not None and any(frame_of.get(b, "ship") != frame_of.get(sid, "ship")
                                             for sid, v in last["rl"].items() for b in v["by"])
            if last is None or not cross:
                rl = compute()
                self.stats["relief_computed"] += 1
                done = {"rl": rl, "frames": frames_now, "t_s": float(t_s), "rkey": rkey}
            else:
                done = self.bg_relief.get(rkey, compute, frames_now, float(t_s))
                self.stats["relief_background"] += 1
            # (stale: a background result of other inputs, its age reported until the result of these inputs)
            self._fr_last = last = {"rkey": rkey, "plans": {sid: self._sig(vp) for sid, vp in first.items()},
                                    "rl": done["rl"], "frames": done["frames"], "t_s": done["t_s"],
                                    "stale": done["t_s"] != float(t_s)}
        elif last.get("stale") and self.bg_relief is not None and self.bg_relief.newer(rkey, last["t_s"]):
            done = self.bg_relief.latest(rkey)       # (a background relief of these inputs finished since)
            last.update(rl=done["rl"], frames=done["frames"], t_s=done["t_s"], stale=False)
        elif last.get("stale") and self.bg_relief is not None and self.bg_relief.idle_for_other(rkey):
            self.bg_relief.get(rkey, compute, frames_now, float(t_s))   # (audit 2 M1: the job that ran when these
            self.stats["relief_background"] += 1                         #  inputs came in was another's: submit now)
        age = max(0.0, float(t_s) - float(last["t_s"])) if last.get("stale") else 0.0
        out = {}
        for sid, v in last["rl"].items():
            m0, m1 = last["frames"].get(sid), frames_now.get(sid)
            if _turn_deg(m0, m1) == 0.0 or m0 is None or m1 is None:
                out[sid] = v
            else:
                out[sid] = dict(v, code=turn_code(v["code"], m0, m1))
                self.stats["relief_turned"] += 1
        return out, age

    def update(self, mission: dict, t_s: float = 0.0, tracking: Optional[dict] = None,
               compute: Optional[dict] = None, copy: bool = True) -> dict:
        """The live plan of the mission at t_s (mission: the mission at that instant from the simulator, its volumes
        in their own frames, its navigation and sky). Returns {"sectors": per volume the planner's result keys
        (status, faces, face_overlap, _plan, frequency, beam_spacing_hpbw, rr_target_s, relieved_by, _moved /
        _faces_planned) and "_rt" (the live plan), "relief", "faces_total", "power_allocation", "moves", "times",
        "_mission" (the mission resolved: frames, spectrum; RT-5 hands it to the engine), "relief_age_s"}. copy False
        (RT-5, [D] #47, user #38): the mission taken without a deep copy (shallow copies of its global section and of
        each sector; nothing nested is changed)."""
        from infra import mission as _md
        from radar.estimate import rules
        from radar.plan import allocation, redundancy
        from radar.rf import frames
        from radar.rt import geometry as geo
        t0 = time.perf_counter()
        times: Dict[str, float] = {}
        if copy:
            mis = _copy.deepcopy(mission)
        else:
            mis = dict(mission)
            mis["global"] = dict(mission.get("global") or {})
            mis["sectors"] = [dict(s) for s in mission.get("sectors") or []]
        mis.setdefault("global", {})["planner"] = rules.LIGHT
        _md.normalise_tracking(mis, migrate=False)
        m_res, _alerts = frames.resolve(mis)
        g = m_res.get("global", {})
        sky = g.get("sky")
        em, eM = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
        sph = mo._sphere(em, eM)
        marked = rules.mark(mo.with_spectrum(m_res), True)        # (the sectors as a LIGHT plan sees them)
        secs = [{k: v for k, v in s.items() if k != "_relief"} for s in m_res["sectors"]]
        # PROC-B (decision 6): each volume's share of the faces' compute limits, in proportion to its positions on them
        # (optimizer.compute_shares on the volumes' live masks), given to its waveform choice (allocate.volume_plan)
        shares = mo.compute_shares(secs, sph, {s["id"]: geo.mask(s, sph) for s in secs})
        secs = [dict(s, _compute_share=shares[s["id"]]) for s in secs]
        msecs = {s["id"]: s for s in marked["sectors"]}
        p_avg = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
        times["resolve"] = time.perf_counter() - t0
        # 1. every volume's own plan
        t = time.perf_counter()
        tm1: Dict[str, float] = {}
        first = {}
        for i, s in enumerate(secs):
            if self.progress is not None:            # (RT-PERF A1-A2: the Player's bar while it waits; the volume
                self.progress("volumes", i, len(secs), str(s["id"]))      # being planned, i done)
            first[s["id"]] = self._plan(s, sky, t_s, em, eM, tm1)
        if self.progress is not None:
            self.progress("relief", 0, 0, "")
        pending = {sid for sid, vp in first.items() if vp is not None and vp.get("sky_pending")}
        for sid in pending:                                  # ([D] #30: no sky result yet, BackgroundSky)
            first[sid] = None
        times["plans"] = time.perf_counter() - t
        times.update({f"plans.{k}": v for k, v in tm1.items()})
        # 2. the relief, per identical inputs
        t = time.perf_counter()
        rl: Dict[str, dict] = {}
        relief_age = 0.0
        if redundancy.RELIEF_ON and self.frame_relief:
            rl, relief_age = self._frame_relief(secs, first, marked, sph, em, eM, sky, g, t_s)
        elif redundancy.RELIEF_ON:
            served = {s["id"]: (1.0, float(s["rr_target_s"])) for s in secs}     # (LIGHT: no volume re-planned)
            key = repr([(s["id"], mo.sector_geometry_key(s), mo._env_key(s), _digest(first[s["id"]])) for s in secs]
                       + [em, eM, repr(sky)])
            got = self._relief.get(key)
            if got is None:
                got = self._relief_close(secs, first)
                if got is not None:
                    self.stats["relief_reused"] += 1
            else:
                self.stats["relief_kept"] += 1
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
                self._rl_last = {"ids": [s["id"] for s in secs], "req": {s["id"]: _req(s) for s in secs},
                                 "frames": {s["id"]: s.get("frame_m") for s in secs}, "rl": got,
                                 "plans": {sid: self._sig(vp) for sid, vp in first.items()}}
            rl = got
        times["relief"] = time.perf_counter() - t
        # 3. the relieved volumes planned again; faces and face overlap
        t = time.perf_counter()
        tm2: Dict[str, float] = {}
        results = []

        def overlap(sid: str, sec_p: dict, vp: dict) -> dict:
            # (keyed by the plan's content: a surface volume's plan is a new object at every call, _plan_to_bins)
            okey = (sid, _digest(vp), mo.sector_geometry_key(sec_p), sec_p.get("_relief"))
            fov = self._overlap.get(okey)
            if fov is not None:
                return fov[1]
            # (the same reuse rule as the relief: the face overlap feeds the moves only)
            near = self._ov_last.get((sid, sec_p.get("_relief")))
            if near is not None and (self.relief_deg > 0.0 or self.relief_range > 0.0) \
                    and _turn_deg(sec_p.get("frame_m"), near[0]) < self.relief_deg and self._same_plan(vp, near[1]):
                self.stats["overlap_reused"] += 1
                return near[2]
            from radar.rt import library as rtl
            lib = rtl.library(sec_p, sky)
            msec = dict(msecs[sid], **({"_relief": sec_p["_relief"]} if "_relief" in sec_p else {}))
            msec = dict(msec, _grid_spacing=vp["beam_spacing_hpbw"])
            fo = mo.face_overlap(msec, sph, geo.mask(sec_p, sph), vp["freq_ghz"], vp["_plan_obj"], lib.cands,
                                 list(vp["pfa_level"]), mo.sector_target(msec), p_avg)
            fov = (vp["_plan_obj"], fo)
            self._overlap[okey] = fov
            self._ov_last[(sid, sec_p.get("_relief"))] = (sec_p.get("frame_m"), self._sig(vp), fo)
            if len(self._ov_last) > 64:
                self._ov_last.pop(next(iter(self._ov_last)))
            self.stats["overlap_computed"] += 1
            if len(self._overlap) > 256:
                self._overlap.pop(next(iter(self._overlap)))
            return fov[1]

        for s in secs:
            sid = s["id"]
            vp, sec_p = first[sid], s
            if sid in rl:
                sec_p = dict(s, _relief=rl[sid]["code"])
                vp = self._plan(sec_p, sky, t_s, em, eM, tm2)
                if vp is not None and vp.get("sky_pending"):
                    pending.add(sid)
                    vp = None
            rr = float(s["rr_target_s"])
            if vp is not None and vp.get("compute_limit"):       # (PROC-B: the revisit stretched for the compute)
                rr = float(vp["rr_s"])
            if vp is None:
                own = first[sid]
                if sid in rl and own is not None:            # (optimizer._run: relieved in full)
                    results.append({"id": sid, "status": "RELIEVED", "relieved_by": list(rl[sid]["by"]), "faces": {},
                                    "positions_total": 0.0, "rr_target_s": rr, "_plan": _plan_dict(own),
                                    "frequency": {"freq_ghz": own["freq_ghz"]},
                                    "beam_spacing_hpbw": own["beam_spacing_hpbw"],
                                    "face_overlap": overlap(sid, s, own), "_rt": own})   # (its own plan's, as LIGHT)
                else:
                    results.append({"id": sid, "status": "SKY_PENDING" if sid in pending else "NO_POSITION",
                                    "faces": {}, "rr_target_s": rr, "positions_total": 0.0, "_rt": None})
                continue
            fov = overlap(sid, sec_p, vp)
            faces = faces_of(vp, p_avg, rr)
            results.append({"id": sid, "status": "OK", "faces": faces, "rr_target_s": rr,
                            "positions_total": round(float(np.sum(vp["positions"])), 1),
                            "frequency": {"freq_ghz": vp["freq_ghz"]}, "beam_spacing_hpbw": vp["beam_spacing_hpbw"],
                            "_plan": _plan_dict(vp), "face_overlap": fov, "_rt": vp,
                            "sky_age_s": float(vp.get("sky_age_s", 0.0)),
                            "compute_excluded": int(vp.get("compute_excluded", 0)),
                            **({"compute_limit": dict(vp["compute_limit"])} if vp.get("compute_limit") else {}),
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
        # ([D] #30) the age of the sky used: the oldest of the volumes' (0 when every result is the present one's)
        out["sky_age_s"] = max([float(r.get("sky_age_s", 0.0)) for r in out["sectors"]] or [0.0])
        out["relief_age_s"] = float(relief_age)               # (RT-5, [D] #46)
        out["_mission"] = m_res
        times["total"] = time.perf_counter() - t0
        out["times"] = times
        out["t_s"] = float(t_s)
        return out


# ----------------------------------------------------------------------------------------------- RT-5 relief (#37 c)
def turn_code(code: str, m0, m1) -> str:
    """A relief raster (optimizer.relief_code, ship frame when its volume's frame was m0: ship -> volume) brought to
    the ship frame of its volume's frame m1: each cell takes the old raster's cell of the same direction in the
    volume's frame (nearest cell, optimizer.relief_cells). Cached per (code, m0, m1)."""
    key = (code, tuple(m0), tuple(m1))
    got = _TURNED.get(key)
    if got is not None:
        return got
    c = mo.relief_grid(code)
    n_phi, n_eps = c.shape
    ph = np.radians((np.arange(n_phi) + 0.5) * 360.0 / n_phi)
    ep = np.radians(-90.0 + (np.arange(n_eps) + 0.5) * 180.0 / n_eps)
    P_, E_ = np.meshgrid(ph, ep, indexing="ij")
    d = np.stack([np.cos(E_) * np.cos(P_), np.cos(E_) * np.sin(P_), np.sin(E_)], -1).reshape(-1, 3)
    a0, a1 = np.asarray(m0, float).reshape(3, 3), np.asarray(m1, float).reshape(3, 3)
    d0 = d @ (a0.T @ a1).T                         # d_ship(t0) = M0^T M1 d_ship(t1)
    phi0 = np.degrees(np.arctan2(d0[:, 1], d0[:, 0])) % 360.0
    eps0 = np.degrees(np.arcsin(np.clip(d0[:, 2], -1.0, 1.0)))
    out = mo.relief_code(mo.relief_cells(code, phi0, eps0).reshape(n_phi, n_eps))
    _TURNED[key] = out
    if len(_TURNED) > 256:
        _TURNED.pop(next(iter(_TURNED)))
    return out


_TURNED: Dict[tuple, str] = {}


class BackgroundRelief:
    """RT-5 ([D] #46, user #37 option c): the relief of a mission whose volumes of different frames overlap, computed
    in one background thread like the sky (livesky.BackgroundSky): get() starts the computation of the present inputs
    when none runs and returns the last finished relief (any inputs: a relief of other plans is still the nearest),
    the first one waited for. Each result keeps the frames and the instant of its inputs (its age)."""

    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rt-relief")
        self._lock = threading.Lock()
        self._done: Optional[dict] = None
        self._job = None
        self.stats = {"started": 0, "waited": 0, "finished": 0}      # (finished: RT-6, the "sky" trigger)

    def close(self) -> None:
        self._ex.shutdown(wait=False, cancel_futures=True)

    def _run(self, rkey, fn: Callable[[], dict], frames: dict, t_s: float) -> dict:
        rl = fn()
        res = {"rkey": rkey, "rl": rl, "frames": frames, "t_s": t_s}
        with self._lock:
            self._done = res
            self.stats["finished"] += 1
        return res

    def get(self, rkey, fn: Callable[[], dict], frames: dict, t_s: float) -> dict:
        with self._lock:
            done, job = self._done, self._job
            if job is None or job.done():
                self._job = job = self._ex.submit(self._run, rkey, fn, frames, t_s)
                self.stats["started"] += 1
        if done is None:
            self.stats["waited"] += 1
            return job.result()
        return done

    def idle_for_other(self, rkey) -> bool:
        """No job runs and the last result is of other inputs than rkey (nothing would ever refresh it)."""
        with self._lock:
            job = self._job
            return (job is None or job.done()) and self._done is not None and self._done["rkey"] != rkey

    def newer(self, rkey, t_s: float) -> bool:
        with self._lock:
            return self._done is not None and self._done["rkey"] == rkey and self._done["t_s"] > t_s

    def latest(self, rkey) -> dict:
        with self._lock:
            return self._done
