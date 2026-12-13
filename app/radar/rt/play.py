#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-5 -- the live plan played by the running engine (Documentation/Realtime_pointing_model.md
section 11, 13 December 2026).

  engine_plan(out, carry, ...)   the live allocator's output (radar/rt/mission.LiveMission.update) in the detailed
                                 plan format the fast engine reads (radar/loop/replan.swap_engine's), for a hot update
                                 (radar/loop/fastengine.FastEngine.hot_update): per volume the planner's result keys
                                 built from its live plan (scan_tx_by_bin, wf / wf_set / wf_by_bin as optimise_sector
                                 builds them), the false alarms per pointing from the live plan ([D] #44), the scans
                                 (kept per volume while their inputs hold, [D] #39), the sections a live update does not
                                 compute carried from the plan in play ([D] #44: the tracking budget, the scheduler's
                                 harmonic faces, the compute budget), the margin reuse of #36;
  ReuseMeter                     [D] #45 (user #36): the margin reuse PRIO_SEARCH taken in play from the live load (the
                                 executed events of the last reuse_window_s: S / Ku time, processing, memory bandwidth,
                                 RX beams per face, the search part per volume) by the rule's spare step (one common
                                 factor raised until a face's resource reaches the load ceiling or a volume its revisit
                                 floor), quantised to reuse_grid_per_octave;
  HotPlans                       the minimal driver of RT-5: update(engine, t) = LiveMission.update(mission at t) ->
                                 engine_plan -> engine.hot_update (the triggers and rate cap are RT-6's).

Uses radar/ only; the mission at t comes from the caller (the simulator: the radar never computes where a body is).
"""
from __future__ import annotations

import hashlib
import math
import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple

import numpy as np

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm

_T = "tool.display.rt."
CARRIED = ("tracking", "scheduler", "compute")      # [D] #44: the sections a live update does not compute
PLANNER_KIND = "LIVE"


# ----------------------------------------------------------------------------------------------- the plan format
def wf_keys(sec: dict, vp: dict) -> dict:
    """The planner's result keys of a live volume plan that optimise_sector builds from its choice (the same
    formulas): "wf" (the waveform of the most positions), "wf_set", "wf_by_bin" (5-deg groups, the group's worst bin),
    "scan_tx_by_bin" (per 1-deg bin: TX time of a position with its pulse scale, positions per dwell)."""
    f = float(vp["freq_ghz"])
    plan, P = vp["_plan_obj"], vp["_P"]
    choice = np.asarray(vp["choice"])
    p_tot = P.sum(axis=0)
    populated = np.flatnonzero(p_tot > 0)
    s_bin = np.asarray(plan.s_bin, float)
    sec_s = dict(sec, _grid_spacing=vp["beam_spacing_hpbw"])
    wfs = vp["wf"]
    order: List[int] = []
    for i in populated:
        if int(choice[i]) not in order:
            order.append(int(choice[i]))
    first = {c: int(np.flatnonzero(choice == c)[0]) for c in order}
    wf_set = []
    for n, c in enumerate(order, 1):
        bins = populated[choice[populated] == c]
        d = mo._wf_dict(f"WF-{sec['id']}" + (f"-{n}" if len(order) > 1 else ""), wfs[first[c]], f, sec_s)
        d["pfa"] = vp["pfa"][first[c]]
        d.update({"theta_lo_deg": float(bins.min() * mo.THETA_BIN_DEG),
                  "theta_hi_deg": float((bins.max() + 1) * mo.THETA_BIN_DEG),
                  "positions": round(float(p_tot[bins].sum()), 1)})
        wf_set.append(d)
    by_c = dict(zip(order, wf_set))
    wf_by_bin = []
    for lo in range(0, len(p_tot), mo.BIN_DEG):
        bins = [i for i in range(lo, min(lo + mo.BIN_DEG, len(p_tot))) if p_tot[i] > 0]
        if not bins:
            continue
        worst = bins[-1]
        wf_by_bin.append({"theta_lo_deg": float(lo * mo.THETA_BIN_DEG),
                          "theta_hi_deg": float((lo + mo.BIN_DEG) * mo.THETA_BIN_DEG),
                          "positions": round(float(p_tot[bins].sum()), 1),
                          "wf": {k: v for k, v in by_c[int(choice[worst])].items()
                                 if k not in ("theta_lo_deg", "theta_hi_deg", "positions")},
                          "range_km_at_bin_max": round(float(plan.r_bin[worst])),
                          "pulse_scale": float(s_bin[worst]),
                          "elec_J_per_position": float(plan.e_bin[worst]),
                          "pae_at_scale": float(plan.pae_bin[worst])})
    main = max(wf_set, key=lambda d: d["positions"]) if wf_set else None
    return {"wf": ({k: v for k, v in main.items() if k not in ("theta_lo_deg", "theta_hi_deg", "positions")}
                   if main else None),
            "wf_set": wf_set, "wf_by_bin": wf_by_bin,
            "scan_tx_by_bin": [[float(w.n * w.tau_s * float(s_bin[i]) / rm.cells_per_dwell(w)),
                                float(rm.cells_per_dwell(w))] if w is not None and int(choice[i]) >= 0 else None
                               for i, w in enumerate(wfs)]}


def _bin_of(u: float, v: float, wf: list) -> int:
    """The plan's scan bin of a pointing (radar/loop/fastsched: the last planned bin at the scan limit)."""
    theta = math.degrees(math.asin(min(1.0, math.hypot(u, v))))
    ib = min(int(theta // mo.THETA_BIN_DEG), len(wf) - 1)
    while ib > 0 and wf[ib] is None:
        ib -= 1
    return ib


def fa_per_pointing(sec: dict, r: dict, scan: dict) -> Dict[int, float]:
    """[D] #44: per face, the mean false alarms per pointing of a live volume plan over its scan's pointings (the
    first lattice shift): per pointing its bin's independent cells x the bin's Pfa (radar/track/tracking.sector_budget's
    formula: range cells from the volume's shortest range of interest to its range, the waveform's Doppler and
    velocity / acceleration hypotheses, the RX beams per position). The relief's listening further is the engine's
    (outcome.listen_weights)."""
    pl = r["_plan"]
    f = float(pl["freq_ghz"])
    sp = pl.get("beam_spacing_hpbw")
    angle = rm.rx_beams_per_position(f, mo.rx_sll_db(sec), sp) * rm.RX_BEAM_SPACING_HPBW ** 2
    r_min, r_det = mo.range_min_km(sec), float(sec["range_km"])
    sec_s = dict(sec, _grid_spacing=sp)
    per_bin: Dict[int, float] = {}
    out = {}
    for k, v in scan.items():
        pts = [p_ for grp in v.get("dwell_uv", []) for p_ in grp]
        if not pts:
            continue
        tot = 0.0
        for u, w_ in pts:
            i = _bin_of(float(u), float(w_), pl["wf"])
            x = per_bin.get(i)
            if x is None:
                w = pl["wf"][i]
                if w is None:
                    x = 0.0
                else:
                    d = mo._wf_dict("fa", w, f, sec_s)
                    x = rm.independent_cells(r_min, r_det, d["sig_bw_mhz"], d["pulses_per_block"],
                                             d["velocity_hypotheses"] * d.get("acceleration_hypotheses", 1),
                                             angle) * float(pl["pfa"][i])
                per_bin[i] = x
            tot += x
        out[int(k)] = tot / len(pts)
    return out


def rows_of(r: dict) -> Optional[dict]:
    """The look-table rows kept in the volume's library (tables.build's rows_of; None: not a live plan)."""
    vp = r.get("_rt")
    lib = vp.get("_lib") if vp else None
    if lib is None:
        return None
    rows = getattr(lib, "_rows", None)
    if rows is None:
        rows = lib._rows = {}
    return rows


class ScanKeeper:
    """[D] #39: the scans (lattice, scan order, dwells; scanorder.sector_scan) of each volume, kept while their inputs
    hold: the volume's place (its mask's fields, its relief code, the blinded cells), its spacing, frequency, TX time
    per bin and faces; a volume not tied to the ship keeps the scan laid at an earlier attitude while it has turned
    less than relattice_deg on the faces since (its pointings turned look by look meanwhile, gap A1). Only the last
    scan of each volume is kept (the one the scheduler plays)."""

    def __init__(self, relattice_deg: Optional[float] = None):
        from infra.params import P
        self.relattice_deg = float(P.get(_T + "relattice_deg") if relattice_deg is None else relattice_deg)
        self._last: Dict[str, tuple] = {}
        self.stats = {"laid": 0, "kept": 0, "kept_turned": 0}

    @staticmethod
    def _key(sec: dict, r: dict, blind) -> tuple:
        from radar.rf import frames
        place = tuple((f, repr(sec.get(f))) for f in mo.SECTOR_GEOMETRY_FIELDS if f not in frames.RESOLVED_FIELDS)
        bd = "-" if blind is None else hashlib.blake2b(np.packbits(blind).tobytes(), digest_size=12).hexdigest()
        return (place, sec.get("frame", "ship"), sec.get("_relief"), bd, r.get("beam_spacing_hpbw"),
                float(r["frequency"]["freq_ghz"]), repr(r.get("scan_tx_by_bin")), tuple(sorted(r.get("faces", {}))))

    def scans(self, mission_res: dict, res: dict) -> dict:
        from radar.loop import schedule as ls
        from radar.rt import geometry as geo
        from radar.rt.mission import _turn_deg
        secs = {s["id"]: s for s in mission_res["sectors"]}
        g = res.get("global", {})
        sph = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0))
        out, todo, keeps = {}, [], {}
        for r in res.get("sectors", []):
            sid = r["id"]
            if r.get("status") != "OK" or sid not in secs:
                continue
            sec = secs[sid]
            vp = r.get("_rt") or {}
            m = vp.get("_mask")
            if m is None:
                m = geo.mask(sec, sph)
            keep = vp.get("_keep")
            blind = geo.blind_cells(keep, m) if keep is not None else None
            key = self._key(sec, r, blind)
            last = self._last.get(sid)
            if last is not None and last[0] == key:
                turned = _turn_deg(sec.get("frame_m"), last[1])
                if turned == 0.0 or (sec.get("frame", "ship") != "ship" and turned < self.relattice_deg):
                    out[sid] = last[2]
                    self.stats["kept" if turned == 0.0 else "kept_turned"] += 1
                    continue
            todo.append(sid)
            keeps[sid] = (keep, m)
        if todo:
            got = ls.scans_of(mission_res, res, keeps=keeps, only=todo)
            for sid, sc in got.items():
                self._last[sid] = (self._key(secs[sid], next(r for r in res["sectors"] if r["id"] == sid),
                                             geo.blind_cells(keeps[sid][0], keeps[sid][1])
                                             if keeps[sid][0] is not None else None),
                                   secs[sid].get("frame_m"), sc)
                out[sid] = sc
                self.stats["laid"] += 1
        return out


def engine_plan(out: dict, carry: dict, t_s: float, mission_t: dict, scans: Optional[ScanKeeper] = None,
                reuse_g: Optional[Dict[str, float]] = None) -> dict:
    """The detailed plan of a live update (format of radar/loop/replan.swap_engine) and the resolved mission:
    {"version", "t_s", "mission_sig", "result", "mission", "scans", "_mission_resolved"}. out: LiveMission.update's
    output (with its "_mission", the mission resolved once, [D] #47); carry: the result of the plan in play (its
    sections CARRIED, [D] #44); mission_t: the mission at t as the simulator gave it (unresolved: its navigation
    snapshot is the Pointer's); reuse_g: {volume: g} of the margin reuse (#36), none: no reuse."""
    from radar.loop.plan import PLAN_VERSION
    m_res = out["_mission"]
    secs = {s["id"]: s for s in m_res["sectors"]}
    sectors = []
    for r in out["sectors"]:
        r = dict(r)
        vp = r.get("_rt")
        if r.get("status") == "OK" and vp is not None:
            r.update(wf_keys(secs[r["id"]], vp))
        sectors.append(r)
    res = {"global": dict(out["global"]), "sectors": sectors, "relief": out.get("relief", {}),
           "power_allocation": out.get("power_allocation"), "moves": out.get("moves", []),
           "planner": {"kind": PLANNER_KIND}, "_live": True}
    for k in CARRIED:
        if carry.get(k) is not None:
            res[k] = carry[k]
    sc = (scans or ScanKeeper()).scans(m_res, res)
    fa = []
    for r in sectors:
        if r.get("status") == "OK" and r["id"] in sc and r["id"] in secs:
            for k, v in fa_per_pointing(secs[r["id"]], r, sc[r["id"]][0]).items():
                fa.append((r["id"], int(k), float(v)))
    res["_fa_per_pointing"] = fa
    if reuse_g:
        res["margin_reuse"] = {"realloc_mode": "PRIO_SEARCH", "sectors": {s: {"g": float(g)} for s, g in reuse_g.items()},
                               "live": True}
    return {"version": PLAN_VERSION, "t_s": float(t_s), "mission_sig": f"live@{float(t_s):.3f}", "result": res,
            "mission": mission_t, "scans": sc, "_mission_resolved": m_res}


# ----------------------------------------------------------------------------------------------- #36 margin reuse
class ReuseMeter:
    """[D] #45 (user, 13 December 2026, #36): the margin reuse PRIO_SEARCH from what the radar plays. take(engine,
    step) after each played step keeps its executed events (scenario instant, face, band, time on air, operations,
    bits, memory traffic, open listening window and RX beams of the dwell, the search volume) for reuse_window_s; g()
    at an update applies the rule's spare step on the measured loads of the window (module docstring). The events are
    kept by their own instants: the measure at t is the same whatever the steps that brought them (played =
    headless)."""

    RES = ("S time", "Ku time", "compute", "memory bandwidth", "S beams", "Ku beams", "energy")

    def __init__(self, window_s: Optional[float] = None, grid: Optional[int] = None):
        from infra.params import P
        self.window_s = float(P.get(_T + "reuse_window_s") if window_s is None else window_s)
        self.grid = int(P.get(_T + "reuse_grid_per_octave") if grid is None else grid)
        self._key = None
        self._cost = np.zeros((0, 5))                # per source: ops, bits, mem, listen s, beams
        self._sid: List[Optional[str]] = []
        self._ev: Deque[tuple] = deque()             # per step: arrays (t, face, band, dur, ops, bits, mem, w, b, sid)
        self.last: Dict[str, float] = {}             # the g played
        self.t_start: Optional[float] = None         # the first instant measured (the window shorter before)

    def _costs(self, eng) -> None:
        from radar.loop.live_load import LiveLoad
        from radar.loop.plan import played as played_plan
        from radar.plan import compute as cp
        ll = LiveLoad(self.window_s)
        ll._costs(eng)
        sch = eng.sched
        res = played_plan(eng.inputs.plan)["result"]
        streams = cp._streams(eng.mission, res, cp._nulled_faces(eng.mission))
        wb: Dict[tuple, Tuple[float, float]] = {}
        for k in range(4):
            for bi, b in enumerate(("S", "Ku")):
                for s in streams[k][b]:
                    looks = s["looks"]
                    w = sum(r_ for r_, _c, _b in looks)
                    lst = sum(r_ * c["listen_s"] for r_, c, _b in looks) / w if w > 0 else 0.0
                    bm = max((b_ for _r, _c, b_ in looks), default=0.0)
                    wb[(k, bi, s["kind"], s["sector"])] = (lst, bm)
        n = len(sch.src_kind)
        cost = np.zeros((n, 5))
        cost[:, :3] = ll._src_cost
        self._sid = []
        for si in range(n):
            lane = int(sch.src_i[si, 0])
            k, bi = int(sch.lane_face[lane]), int(sch.lane_band[lane])
            kind, sec = sch.src_kind[si], sch.src_sector[si]
            cost[si, 3:] = wb.get((k, bi, kind, sec), (0.0, 0.0))
            self._sid.append(str(sec) if kind == "search" else None)
        self._cost = cost
        self._inj = ll._inj
        self._key = (id(sch), getattr(eng, "plan_gen", 0))

    def take(self, eng, step) -> None:
        ev = getattr(step, "sched_ev", None) or getattr(step, "ev", None) or {}
        if self._key != (id(eng.sched), getattr(eng, "plan_gen", 0)):
            self._costs(eng)
        n = len(ev.get("t_s", ()))
        t1 = float(step.t1_s)
        if self.t_start is None:
            self.t_start = float(step.t0_s)
        if n:
            src = np.asarray(ev["src"], np.int64)
            job = np.asarray(ev.get("job", np.full(n, -1)), np.int64)
            own = (src >= 0) & (src < len(self._cost))
            c = np.zeros((n, 5))
            c[own] = self._cost[src[own]]
            face, band = np.asarray(ev["face"], np.int64), np.asarray(ev["band"], np.int64)
            jobs = getattr(eng.sched, "_jobs", {}) or {}
            for e in np.flatnonzero(~own):
                lab = str(jobs.get(int(job[e]), ("",))[0]) if job[e] >= 0 else ""
                kind = "job" if job[e] >= 0 and not lab.startswith("track") else "inj"
                c[e, :3] = self._inj.get((int(face[e]), int(band[e]), kind), (0.0, 0.0, 0.0))
            sid = np.array([self._sid[s] if o else None for s, o in zip(src.tolist(), own.tolist())], object)
            # (the g each search event was played with: its volume's load per unit of g)
            g_e = np.array([float(self.last.get(x, 1.0)) if x is not None else 1.0 for x in sid.tolist()])
            self._ev.append((np.asarray(ev["t_s"], float), face, band, np.asarray(ev["duration_s"], float), c, sid,
                             g_e, t1))
        while self._ev and self._ev[0][7] <= t1 - 2.0 * self.window_s:
            self._ev.popleft()

    def loads(self, t: float) -> Tuple[Dict[int, Dict[str, float]], Dict[str, Dict[int, Dict[str, float]]], float]:
        """(per face {resource: utilisation}, per search volume {face: {resource: its part per unit of g}}, span s)
        over the window (t - reuse_window_s, t]."""
        from radar.plan import compute as cp
        lo = float(t) - self.window_s
        parts = [(ts, f, b, d, c, s, ge) for ts, f, b, d, c, s, ge, _t1 in self._ev]
        tot = {k: dict.fromkeys(self.RES, 0.0) for k in range(4)}
        vol: Dict[str, Dict[int, Dict[str, float]]] = {}
        if not parts:
            return tot, vol, 0.0
        ts = np.concatenate([p_[0] for p_ in parts])
        sel = (ts > lo) & (ts <= float(t))
        if not sel.any():
            return tot, vol, 0.0
        f = np.concatenate([p_[1] for p_ in parts])[sel]
        b = np.concatenate([p_[2] for p_ in parts])[sel]
        d = np.concatenate([p_[3] for p_ in parts])[sel]
        c = np.concatenate([p_[4] for p_ in parts])[sel]
        sid = np.concatenate([p_[5] for p_ in parts])[sel]
        ge = np.concatenate([p_[6] for p_ in parts])[sel]
        span = min(self.window_s, float(t) - float(self.t_start if self.t_start is not None else lo))
        if span <= 1e-9:
            return tot, vol, 0.0
        bits = np.bincount(f, weights=c[:, 1], minlength=4)[:4] / span
        cap = np.maximum(0.0, (cp.CEILING_W - cp.STATIC_FRAC * cp.CEILING_W - cp.E_BIT_J * bits) / cp.E_OP_J)
        bmax = {bi: max(1.0, float(c[b == bi, 4].max(initial=0.0))) for bi in (0, 1)}

        def acc(m: np.ndarray, w: np.ndarray) -> Dict[int, Dict[str, float]]:
            out = {}
            for k in range(4):
                mk = m & (f == k)
                r = dict.fromkeys(self.RES, 0.0)
                for bi, name in ((0, "S"), (1, "Ku")):
                    mb = mk & (b == bi)
                    r[f"{name} time"] = float((d[mb] * w[mb]).sum()) / span
                    # (continuous beams: open listening windows x the beams of the largest look, margin "continuous")
                    r[f"{name} beams"] = float((c[mb, 3] * w[mb]).sum()) / span * bmax[bi] / cp.BEAMS_MAX[name]
                r["compute"] = float((c[mk, 0] * w[mk]).sum()) / span / cap[k] if cap[k] > 0 else math.inf
                r["memory bandwidth"] = float((c[mk, 2] * w[mk]).sum()) / span / cp.MEMORY_BW_BPS
                out[k] = r
            return out
        tot = acc(np.ones(len(f), bool), np.ones(len(f)))
        is_s = np.array([x is not None for x in sid.tolist()], bool)
        self._played = acc(is_s, np.ones(len(f)))          # (the search part as played: the other part = tot - it)
        for v in sorted({x for x in sid.tolist() if x is not None}):
            vol[v] = acc(sid == v, 1.0 / ge)
        return tot, vol, span

    def g(self, t: float, res: dict, mission: dict) -> Dict[str, float]:
        """The factor g per search volume at t: the spare step of the allocation rule on the measured loads (module
        docstring), quantised down to reuse_grid_per_octave per octave; {} when nothing was measured."""
        from radar.plan import margin
        tot, vol, span = self.loads(t)
        if span <= 0.0 or not vol:
            return {}
        x = margin.load_ceiling(mission)
        secs = {s["id"]: s for s in mission.get("sectors", [])}
        by = {r["id"]: r for r in res.get("sectors", [])}
        ids = [v for v in vol if v in secs and (by.get(v) or {}).get("status") == "OK"]
        if not ids:
            return {}
        h_max = {v: max(1.0, float(secs[v]["rr_target_s"]) / float(secs[v].get("rr_min_s") or margin.RR_MIN_SEARCH_S))
                 for v in ids}
        g_cur = {v: float(self.last.get(v, 1.0)) for v in ids}
        # the planned energy (the meter does not measure it): the live plan's energy fractions at the revisit asked
        for v in ids:
            for k, fc in (by[v].get("faces") or {}).items():
                vol[v].setdefault(int(k), dict.fromkeys(self.RES, 0.0))["energy"] = float(fc.get("energy_fraction", 0.0))
        for k in range(4):
            tot[k]["energy"] = sum(vol[v].get(k, {}).get("energy", 0.0) * g_cur[v] for v in ids)
        # per face and resource: the search part of each volume per unit of g (measured), the part that does not
        # scale (the measured total less the search parts at the g they were played with)
        per = {v: {k: {j: vol[v].get(k, {}).get(j, 0.0) for j in self.RES} for k in range(4)} for v in ids}
        other = {k: {j: max(0.0, tot[k][j] - (self._played[k][j] if j != "energy" else tot[k][j])) for j in self.RES}
                 for k in range(4)}
        uses = {v: {k for k in range(4) if any(per[v][k][j] > 0 for j in self.RES)} for v in ids}
        g = {v: 1.0 for v in ids}
        free = [v for v in ids if h_max[v] > 1.0]
        stopped = set(ids) - set(free)
        for k in range(4):                           # (a face already at the ceiling at the revisit asked: no reuse)
            for j in self.RES:
                if other[k][j] + sum(per[v][k][j] for v in ids) >= x - 1e-12:
                    stopped |= {v for v in ids if per[v][k][j] > 0}
        free = [v for v in free if v not in stopped]
        lam = 1.0
        while free:
            step, hit = math.inf, None
            for k in range(4):
                for j in self.RES:
                    rate = sum(per[v][k][j] for v in free)
                    if rate <= 0:
                        continue
                    used = other[k][j] + sum(per[v][k][j] * g[v] for v in ids)
                    s_ = max(0.0, (x - used) / rate)
                    if s_ < step:
                        step, hit = s_, k
            top = min(h_max[v] for v in free) - lam
            if top <= step:
                step, hit = top, None
            if not math.isfinite(step):
                break
            lam += step
            for v in free:
                g[v] = lam
            if hit is None:
                done = [v for v in free if h_max[v] <= lam + 1e-12]
            else:
                done = [v for v in free if hit in uses[v]]
            free = [v for v in free if v not in done] if done else []
        out = {}
        for v in ids:
            q = 2.0 ** (math.floor(math.log2(max(g[v], 1.0)) * self.grid + 1e-9) / self.grid)
            out[v] = float(min(q, h_max[v]))
        return out


# ----------------------------------------------------------------------------------------------- the driver
class HotPlans:
    """RT-5's driver (the triggers and the rate cap are RT-6's): update(engine, t) computes the live plan of the
    mission at t (LiveMission) and has the running engine take it in place (FastEngine.hot_update); take(engine,
    step) after each played step feeds the margin reuse's meter (#36). mission_at(t): the simulator's mission at t
    (deep=False, [D] #47)."""

    def __init__(self, mission_at: Callable[[float], dict], live_mission=None, reuse: bool = True,
                 handover: Optional[bool] = None):
        from infra.params import P
        from radar.rt import allocate as al, livesky as ls, mission as rtm
        self.mission_at = mission_at
        self.lm = live_mission if live_mission is not None else rtm.LiveMission(
            ls.BackgroundSky(ls.LiveSky(coarse=True)), al.LiveChoice(), frame_relief=True)
        self.scans = ScanKeeper()
        self.meter = ReuseMeter() if reuse else None
        self.handover = bool(P.get(_T + "handover")) if handover is None else bool(handover)
        self.log: List[dict] = []

    def take(self, eng, step) -> None:
        if self.meter is not None:
            self.meter.take(eng, step)

    def plan_at(self, eng, t: float) -> dict:
        """The live plan of t in the engine's format (the sections of the engine's plan carried)."""
        w0 = time.perf_counter()
        mt = self.mission_at(float(t))
        out = self.lm.update(mt, float(t), copy=False)
        w1 = time.perf_counter()
        carry = (eng.inputs.plan or {}).get("result") or {}
        g = None
        if self.meter is not None:
            g = self.meter.g(float(t), {"sectors": out["sectors"]}, out["_mission"])
        plan = engine_plan(out, carry, float(t), mt, self.scans, g)
        plan["_times"] = {"live": w1 - w0, "plan": time.perf_counter() - w1, "update": out.get("times", {})}
        plan["_out"] = out
        return plan

    def update(self, eng, t: Optional[float] = None) -> dict:
        """The engine updated in place with the live plan of its instant (t: the engine's, by default)."""
        t = float(eng.t if t is None else t)
        w0 = time.perf_counter()
        plan = self.plan_at(eng, t)
        w1 = time.perf_counter()
        rep = eng.hot_update(plan, plan.get("_mission_resolved"), rows_of, self.handover)
        if self.meter is not None:
            self.meter.last = dict(((plan["result"].get("margin_reuse") or {}).get("sectors") and
                                    {s: v["g"] for s, v in plan["result"]["margin_reuse"]["sectors"].items()}) or {})
        rec = {"t_s": t, "plan_s": w1 - w0, "hot_s": time.perf_counter() - w1, "hot": rep,
               "times": plan["_times"], "relief_age_s": plan["_out"].get("relief_age_s", 0.0),
               "sky_age_s": plan["_out"].get("sky_age_s", 0.0),
               "g": dict((plan["result"].get("margin_reuse") or {}).get("sectors") and
                         {s: v["g"] for s, v in plan["result"]["margin_reuse"]["sectors"].items()} or {})}
        self.log.append(rec)
        return rec

    def close(self) -> None:
        for o in (getattr(self.lm, "live", None), getattr(self.lm, "bg_relief", None)):
            if o is not None and hasattr(o, "close"):
                o.close()
