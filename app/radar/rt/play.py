#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-5 -- the live plan played by the running engine (Documentation/radar/Realtime_pointing_model.md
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
  LiveComputer, HotPlans         the driver: update(engine, t) = LiveMission.update(mission at t) -> engine_plan ->
                                 engine.hot_update; RT-6 (section 12): WHEN is radar/loop/replan.RealTimePlans's
                                 (triggers, rate cap); RT-6b (section 13): computed by LiveComputer in a worker of its
                                 own (request), taken by the engine later (commit); the engine left as it is when the
                                 live plan did not change
                                 (plan_signature); the sky and the cross-frame relief in the background or in the
                                 update (sky_background), an update whose sky is older than sky_age_slow_s waiting
                                 for it (user #30); the tracking entry of a volume the live plan adds ([D] #54);
  fa_by_bin                      RT-6 (user, 13 December 2026): the false alarms per pointing per scan bin of a live
                                 plan, what the engine draws (FastEngine._derive).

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


def fa_by_bin(sec: dict, r: dict) -> List[float]:
    """RT-6 (user, 13 December 2026: the engine draws the false alarms per bin of the live plan): per 1-deg scan bin
    of a live volume plan, the false alarms per pointing (fa_per_pointing's formula: the bin's independent cells x
    its Pfa); a bin without a waveform takes the last planned bin below it (the bin radar/loop/fastsched gives a
    pointing beyond the planned ones)."""
    pl = r["_plan"]
    f = float(pl["freq_ghz"])
    sp = pl.get("beam_spacing_hpbw")
    angle = rm.rx_beams_per_position(f, mo.rx_sll_db(sec), sp) * rm.RX_BEAM_SPACING_HPBW ** 2
    r_min, r_det = mo.range_min_km(sec), float(sec["range_km"])
    sec_s = dict(sec, _grid_spacing=sp)
    out: List[float] = []
    last = 0.0
    for i, w in enumerate(pl["wf"]):
        if w is not None:
            d = mo._wf_dict("fa", w, f, sec_s)
            last = rm.independent_cells(r_min, r_det, d["sig_bw_mhz"], d["pulses_per_block"],
                                        d["velocity_hypotheses"] * d.get("acceleration_hypotheses", 1),
                                        angle) * float(pl["pfa"][i])
        out.append(float(last))
    return out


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
        self.relaid: List[str] = []                  # (RT-6) the volumes laid at the last call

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
        self.relaid = []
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
                self.relaid.append(sid)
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
    keeper = scans or ScanKeeper()
    sc = keeper.scans(m_res, res)
    fa, by_bin = [], {}
    for r in sectors:
        if r.get("status") == "OK" and r["id"] in sc and r["id"] in secs:
            for k, v in fa_per_pointing(secs[r["id"]], r, sc[r["id"]][0]).items():
                fa.append((r["id"], int(k), float(v)))
            by_bin[r["id"]] = fa_by_bin(secs[r["id"]], r)        # (RT-6: what the engine draws)
    res["_fa_per_pointing"] = fa
    res["_fa_by_bin"] = by_bin
    if reuse_g:
        res["margin_reuse"] = {"realloc_mode": "PRIO_SEARCH", "sectors": {s: {"g": float(g)} for s, g in reuse_g.items()},
                               "live": True}
    return {"version": PLAN_VERSION, "t_s": float(t_s), "mission_sig": f"live@{float(t_s):.3f}", "result": res,
            "mission": mission_t, "scans": sc, "_mission_resolved": m_res, "_relaid": list(keeper.relaid)}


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
        self._inj_arr = ll._inj_arr
        # (V6.69.0, 17 December 2026: keyed on the scheduler itself and its generation, bumped by every hot update's
        # adopt, which renumbers the sources in place; before, on an engine attribute plan_gen nothing set, so the
        # costs per source of the first plan were kept after every update)
        self._key = (sch, getattr(sch, "generation", 0))

    STATE = ("window_s", "grid", "last", "t_start")

    def state(self) -> dict:
        """What g() reads, copied (RT-6b: the computer of an update works on it while the play goes on)."""
        return dict({k: getattr(self, k) for k in self.STATE}, last=dict(self.last), ev=list(self._ev))

    @classmethod
    def from_state(cls, state: dict) -> "ReuseMeter":
        m = cls(state["window_s"], state["grid"])
        m.last, m.t_start, m._ev = dict(state["last"]), state["t_start"], deque(state["ev"])
        return m

    def take(self, eng, step) -> None:
        ev = getattr(step, "sched_ev", None) or getattr(step, "ev", None) or {}
        key = self._key
        if key is None or key[0] is not eng.sched or key[1] != getattr(eng.sched, "generation", 0):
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
            nx = np.flatnonzero(~own)
            if len(nx):                              # (RT-PERF P9: radar/loop/live_load.inj_kind, the same costs)
                from radar.loop.live_load import inj_kind
                c[nx, :3] = self._inj_arr[face[nx], band[nx], inj_kind(eng.sched, job[nx])]
            sid = np.array([self._sid[s] if o else None for s, o in zip(src.tolist(), own.tolist())], object)
            # (the g each search event was played with: its volume's load per unit of g)
            g_e = np.array([float(self.last.get(x, 1.0)) if x is not None else 1.0 for x in sid.tolist()])
            self._ev.append((np.asarray(ev["t_s"], float), face, band, np.asarray(ev["duration_s"], float), c, sid,
                             g_e, t1))
        while self._ev and self._ev[0][7] <= t1 - 2.0 * self.window_s:
            self._ev.popleft()

    def loads(self, t: float, volumes: bool = True
              ) -> Tuple[Dict[int, Dict[str, float]], Dict[str, Dict[int, Dict[str, float]]], float]:
        """(per face {resource: utilisation}, per search volume {face: {resource: its part per unit of g}}, span s)
        over the window (t - reuse_window_s, t]. volumes False (performance, 22 December 2026): the per-volume part
        left empty, the rest the same (the re-plan check of every tick reads the faces' totals only)."""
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
        if volumes:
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
def _strip_live(res: Optional[dict]) -> Optional[dict]:
    """A plan's result without its sectors' live plans ("_rt": the library, the mask, the keep share; used by the
    update itself only, never by the engine)."""
    if not res or "sectors" not in res:
        return res
    return dict(res, sectors=[{k: v for k, v in r.items() if k != "_rt"} for r in res["sectors"]])


class _InlineRelief:
    """RT-6 ([D] #53, sky_background false): the cross-frame relief computed in the update itself (the interface of
    radar/rt/mission.BackgroundRelief; always the present one's, age 0)."""

    def __init__(self):
        self.stats = {"started": 0, "waited": 0}
        self._done: Optional[dict] = None

    def get(self, rkey, fn: Callable[[], dict], frames: dict, t_s: float) -> dict:
        self.stats["started"] += 1
        self._done = {"rkey": rkey, "rl": fn(), "frames": frames, "t_s": t_s}
        return self._done

    def newer(self, rkey, t_s: float) -> bool:
        return False

    def latest(self, rkey) -> Optional[dict]:
        return self._done

    def close(self) -> None:
        pass


def plan_signature(plan: dict) -> str:
    """RT-6 (11.6 point 3): what makes two live plans play the same in the engine: per volume its status, its live
    plan's digest (frequency, spacing, Pfa level, choice, pulse scales, ranges), its faces' figures, the scan object the
    ScanKeeper kept (the same object while its inputs hold), the relief codes, the moves, the margin reuse, the
    tracking entries carried."""
    from radar.rt.mission import _digest
    res = plan.get("result") or {}
    sc = plan.get("scans") or {}
    h = hashlib.blake2b(digest_size=16)
    for r in res.get("sectors", []):
        h.update(repr((r.get("id"), r.get("status"), _digest(r.get("_rt")), repr(r.get("faces")),
                       id(sc.get(r.get("id"))) if r.get("id") in sc else None, r.get("relieved_by"))).encode())
    h.update(repr(sorted((k, v.get("code"), tuple(v.get("by", ()))) for k, v in (res.get("relief") or {}).items()))
             .encode())
    h.update(repr(res.get("moves")).encode())
    h.update(repr(res.get("margin_reuse")).encode())
    h.update(repr(sorted(t.get("id") for t in (res.get("tracking") or {}).get("sectors", []))).encode())
    return h.hexdigest()


def _budget_job(mission: dict, res: dict) -> dict:
    """Worker entry point (RT-6, [D] #54): the tracking budget of one volume (radar/track/tracking.budget on a
    mission and a result of that volume alone); its sector entries."""
    from radar.estimate import rules
    from radar.plan import optimizer as mo_
    from radar.track import tracking
    mo_._mark_pool_worker()
    t0 = time.perf_counter()
    with rules.running(True, True):
        tb = tracking.budget(mission, res)
    return {"sectors": list(tb.get("sectors", [])), "wall_s": time.perf_counter() - t0}


class LiveComputer:
    """RT-6b (section 13): the computing half of a live update, everything that does not touch the running engine:
    LiveMission.update, the margin reuse's g on a copy of the meter, engine_plan (the scans), the plan's signature
    and, when the plan changed, FastEngine's prepare_update (the new scheduler, the look tables). It runs in a
    process of its own, a thread or the caller (HotPlans, [D] #55) and keeps the live state across the updates (the
    libraries, the sky layers, the scans, the tracking budgets of added volumes); one job at a time."""

    def __init__(self, live_mission=None, background: bool = True, max_age_s: Optional[float] = None,
                 added_budget: bool = True, turn_reuse_deg: float = 0.0):
        from radar.rt import allocate as al, livesky as ls, mission as rtm
        if live_mission is not None:
            self.lm = live_mission
        else:
            sky = (ls.BackgroundSky(ls.LiveSky(coarse=True)) if background else ls.LiveSky(coarse=True))
            self.lm = rtm.LiveMission(sky, al.LiveChoice(), frame_relief=True)
            if not background:
                if self.lm.bg_relief is not None:
                    self.lm.bg_relief.close()
                self.lm.bg_relief = _InlineRelief()
        sky = getattr(self.lm, "live", None)
        if isinstance(sky, ls.BackgroundSky):
            if max_age_s is not None:
                sky.max_age_s = float(max_age_s)
            sky.turn_reuse_deg = float(turn_reuse_deg)
        self.scans = ScanKeeper()
        self.added_budget = bool(added_budget)
        self._ex = None
        self._jobs: Dict[str, object] = {}            # [D] #54: volume -> future of its tracking budget
        self.extra: Dict[str, dict] = {}              # [D] #54: volume -> its tracking entry, carried

    def _carry(self, carry: dict) -> dict:
        """[D] #44 + #54: the sections carried, with the tracking entries the background budgets found."""
        for sid, fut in list(self._jobs.items()):
            if fut.done():
                del self._jobs[sid]
                try:
                    got = fut.result()
                except Exception:  # noqa: BLE001 -- a budget that fails: the volume stays without confirmation
                    self.extra[sid] = {}
                    continue
                ent = next((x for x in got["sectors"] if x.get("id") == sid), None)
                self.extra[sid] = ent or {}
        add = [e for e in self.extra.values() if e]
        trk = carry.get("tracking")
        if not add or trk is None:
            return carry
        have = {t.get("id") for t in trk.get("sectors", [])}
        add = [e for e in add if e.get("id") not in have]
        if not add:
            return carry
        return dict(carry, tracking=dict(trk, sectors=list(trk.get("sectors", [])) + add))

    def _ask_budgets(self, plan: dict) -> None:
        """[D] #54: a volume planned OK with no entry in the carried tracking section: its budget started."""
        res = plan["result"]
        trk = res.get("tracking")
        if not self.added_budget or trk is None:
            return
        have = {t.get("id") for t in trk.get("sectors", [])}
        m_res = plan.get("_mission_resolved") or {}
        for r in res.get("sectors", []):
            sid = r.get("id")
            if r.get("status") != "OK" or sid in have or sid in self.extra or sid in self._jobs:
                continue
            sec = next((s for s in m_res.get("sectors", []) if s.get("id") == sid), None)
            if sec is None or not r.get("wf"):
                continue
            if self._ex is None:
                from concurrent.futures import ProcessPoolExecutor
                self._ex = ProcessPoolExecutor(max_workers=1)
            mis = dict(m_res, sectors=[sec])
            r1 = {k: v for k, v in r.items() if k != "_rt"}
            g = dict(res.get("global") or {})
            ft = {str(k): {"energy_fraction": float(fc.get("energy_fraction", 0.0)),
                           "time_fraction": float(fc.get("time_fraction", 0.0))} for k, fc in r.get("faces", {}).items()}
            ft = {str(k): ft.get(str(k), {"energy_fraction": 0.0, "time_fraction": 0.0}) for k in range(4)}
            try:
                self._jobs[sid] = self._ex.submit(_budget_job, mis, {"global": g, "sectors": [r1], "faces_total": ft})
            except Exception:  # noqa: BLE001 -- no process: the volume stays without confirmation
                self.extra[sid] = {}

    def compute(self, job: dict) -> dict:
        """One update: job = {"t", "mission" (the simulator's mission at t), "carry" (the carried sections of the plan
        in play), "meter" (ReuseMeter.state() or None), "sig" (of the live plan in play), "seed", "reset" (the scans
        forgotten first: a seek or a failed update)}."""
        from radar.loop.fastengine import prepare_update
        w0 = time.perf_counter()
        prog = _PROGRESS if job.get("report") else None
        if prog is not None:
            self.lm.progress = prog.stage
            prog.stage("volumes", 0, 1, "")
        try:
            return self._compute(job, prog, w0, prepare_update)
        finally:
            self.lm.progress = None

    def _compute(self, job: dict, prog, w0: float, prepare_update) -> dict:
        if job.get("reset"):
            self.scans = ScanKeeper()
        t = float(job["t"])
        sky = getattr(self.lm, "live", None)
        slow0 = float(getattr(sky, "stats", {}).get("slow_s", 0.0))
        out = self.lm.update(job["mission"], t, copy=False)
        w1 = time.perf_counter()
        carry = self._carry(job["carry"])
        g = None
        if job["meter"] is not None:
            g = ReuseMeter.from_state(job["meter"]).g(t, {"sectors": out["sectors"]}, out["_mission"])
        if prog is not None:
            prog.stage("engine plan", 0, 0, "")
        plan = engine_plan(out, carry, t, job["mission"], self.scans, g)
        w2 = time.perf_counter()
        sig = plan_signature(plan)
        changed = sig != job["sig"]
        self._ask_budgets(plan)
        sent = prepared = None
        if changed:
            if prog is not None:
                prog.stage("look tables", 0, 0, "")
            prepared = prepare_update(plan, plan["_mission_resolved"], rows_of, job["seed"])
            prepared["res"] = _strip_live(prepared["res"])
            prepared["pp"] = dict(prepared["pp"], result=prepared["res"])
            sent = {k: v for k, v in plan.items() if k != "_mission_resolved"}
            sent["result"] = _strip_live(plan["result"])
        reuse = (plan["result"].get("margin_reuse") or {}).get("sectors") or {}
        return {"changed": changed, "sig": sig, "plan": sent, "prepared": prepared,
                "g": {s: v["g"] for s, v in reuse.items()},
                "statuses": {r["id"]: r.get("status") for r in out.get("sectors", [])},
                "relief_age_s": out.get("relief_age_s", 0.0), "sky_age_s": out.get("sky_age_s", 0.0),
                "slow_s": float(getattr(sky, "stats", {}).get("slow_s", 0.0)) - slow0,
                "sky_stats": dict(getattr(sky, "stats", {})),
                "times": {"live": w1 - w0, "plan": w2 - w1, "update": out.get("times", {}),
                          "prepare": dict(prepared["times"]) if prepared is not None else {}},
                "worker_s": time.perf_counter() - w0}

    def close(self) -> None:
        for o in (getattr(self.lm, "live", None), getattr(self.lm, "bg_relief", None)):
            if o is not None and hasattr(o, "close"):
                o.close()
        if self._ex is not None:
            self._ex.shutdown(wait=False, cancel_futures=True)
            self._ex = None


class UpdateProgress:
    """(RT-PERF A1-A4, user 15 December 2026) the progress of a live update the play waits for, in shared memory: the
    worker writes it (stage, i of n, volume id), the engine process reads it while it waits (HotPlans.update) and
    sends it to the Player's progress bar. Fractions: tool.display.rt.start_progress_split."""

    STAGES = ("process", "volumes", "relief", "engine plan", "look tables")

    def __init__(self, ctx=None):
        import multiprocessing as mp
        from infra.params import P
        ctx = ctx or mp.get_context("spawn")
        self.split = [float(x) for x in P.get(_T + "start_progress_split")]
        self.num = ctx.Array("d", 3, lock=False)           # [stage index, i, n]
        self.sid = ctx.Array("c", 64, lock=False)

    def stage(self, name: str, i: int, n: int, sid: str) -> None:
        self.num[0], self.num[1], self.num[2] = float(self.STAGES.index(name)), float(i), float(n)
        self.sid.value = str(sid).encode("utf-8", "replace")[:63]

    def clear(self) -> None:
        self.stage("process", 0, 0, "")

    def read(self) -> Tuple[str, float]:
        """(text, fraction) for the bar."""
        k, i, n = int(self.num[0]), int(self.num[1]), int(self.num[2])
        bounds = [0.0, 0.0] + self.split + [1.0]            # (process and volumes start at 0)
        name = self.STAGES[min(max(k, 0), len(self.STAGES) - 1)]
        if name == "process":
            f, text = 0.0, "Start live plan: the update process starting"
        elif name == "volumes":
            f = bounds[2] * (i / n if n > 0 else 0.0)
            sid = self.sid.value.decode("utf-8", "replace")
            text = f"Start live plan: volume {sid} ({i + 1}/{n})" if sid else "Start live plan: volumes"
        else:
            f = bounds[k]
            text = f"Start live plan: {name}"
        return text, f


_PROGRESS: Optional[UpdateProgress] = None    # the progress written by this process's live updates (when asked)
_COMPUTER: Optional[LiveComputer] = None      # the worker process's own (update_worker "process")
_FAULT_LOG = None                             # the worker's native crash log when it has no stderr (pythonw)


def _init_worker(cfg: dict, progress: Optional[UpdateProgress] = None) -> None:
    """Initializer of the live update's worker process: marked as one (no nested parallelism; it stops by itself when
    the process that started it is gone); its LiveComputer is built at its first job."""
    global _COMPUTER, _FAULT_LOG, _PROGRESS
    _PROGRESS = progress
    import faulthandler
    import sys
    if sys.stderr is not None:
        faulthandler.enable()                  # (a crash of a native part: its stack on stderr)
    else:                                      # started by pythonw (the launchers): no stderr, enable() would raise
        import os                              # and the pool break at once (14 December 2026); the stack to a file
        from infra.paths import CACHE_DIR
        d = os.path.join(CACHE_DIR, "radar", "rt")
        os.makedirs(d, exist_ok=True)
        _FAULT_LOG = open(os.path.join(d, "update_worker_faults.log"), "a", encoding="utf-8")   # (kept open)
        faulthandler.enable(_FAULT_LOG)
    mo._mark_pool_worker()
    _COMPUTER = None
    _WORKER_CFG.update(cfg)


_WORKER_CFG: dict = {}


def _worker_compute(job: dict) -> dict:
    global _COMPUTER
    if _COMPUTER is None:
        _COMPUTER = LiveComputer(**_WORKER_CFG)
    return _COMPUTER.compute(job)


class LiveJob:
    """An update asked: its scenario instant, its future, the wall time it may take."""

    def __init__(self, t_s: float, future, deadline: float):
        self.t_s, self.future, self.deadline = float(t_s), future, float(deadline)


WORKERS = ("process", "thread", "sync")


class HotPlans:
    """RT-5's driver, RT-6's update (radar/loop/replan.RealTimePlans decides WHEN), RT-6b's split (section 13):
    request(engine, t) takes what the update needs from the play at t and hands it to the worker (LiveComputer:
    LiveMission, engine_plan, prepare_update); commit(engine, job) waits for it if it is not done and has the running
    engine take it in place (FastEngine.hot_update), or leaves the engine as it is when the live plan did not change
    (plan_signature); update(engine, t) = both at once. take(engine, step) after each played step feeds the margin
    reuse's meter (#36). mission_at(t): the simulator's mission at t (deep=False, [D] #47). worker ([D] #55,
    tool.display.rt.update_worker): "process" (a process of its own), "thread" or "sync" (in the caller); a custom
    live_mission is not sent to a process. background ([D] #53), max_age_s (#30), added_budget ([D] #54),
    turn_reuse_deg ([D] #60): the computer's. timeout_s ([D] #59): an update older than this (wall time) is given up,
    its worker process killed. apply(plan, mission resolved, rows_of, handover, prepared) -> the engine's report: the
    hot update to use (the Player's RadarPlayer.hot_update; default the engine's own). An update that fails is
    reported in its record ("error"), the plan in play kept, the next one asked from a fresh state."""

    def __init__(self, mission_at: Callable[[float], dict], live_mission=None, reuse: bool = True,
                 handover: Optional[bool] = None, background: Optional[bool] = None,
                 max_age_s: Optional[float] = None, added_budget: Optional[bool] = None,
                 worker: Optional[str] = None, timeout_s: Optional[float] = None,
                 turn_reuse_deg: Optional[float] = None):
        from infra.params import P
        self.mission_at = mission_at
        self.worker = str(P.get(_T + "update_worker")) if worker is None else str(worker)
        if self.worker not in WORKERS:
            raise ValueError(f"tool.display.rt.update_worker: one of {', '.join(WORKERS)}")
        self.timeout_s = float(P.get(_T + "update_timeout_s")) if timeout_s is None else float(timeout_s)
        self.cfg = {
            "background": bool(P.get(_T + "sky_background")) if background is None else bool(background),
            "max_age_s": float(P.get(_T + "sky_age_slow_s")) if max_age_s is None else float(max_age_s),
            "added_budget": bool(P.get(_T + "added_volume_budget")) if added_budget is None else bool(added_budget),
            "turn_reuse_deg": float(P.get(_T + "sky_turn_reuse_deg")) if turn_reuse_deg is None
                              else float(turn_reuse_deg)}
        if live_mission is not None and self.worker == "process":
            self.worker = "sync"
        self._live_mission = live_mission
        self.computer: Optional[LiveComputer] = None      # (thread / sync; a process has its own)
        self._exec = None
        self.reuse = bool(reuse)
        self.meter = ReuseMeter() if reuse else None
        self.handover = bool(P.get(_T + "handover")) if handover is None else bool(handover)
        self.sig: Optional[str] = None                # the signature of the live plan in play (None: not a live one)
        self._fresh = False                           # the next job forgets the computer's scans
        self.log: List[dict] = []
        self.on_progress: Optional[Callable[[str, float], None]] = None   # (RT-PERF A5: start / seek waited for)
        self.progress_refresh_s = float(P.get(_T + "start_progress_refresh_s"))
        self._progress: Optional[UpdateProgress] = None

    # ------------------------------------------------------------------------------------------------ the worker
    def _submit(self, job: dict):
        from concurrent.futures import Future
        if self.worker == "process":
            if self._exec is None:
                import multiprocessing as mp
                from concurrent.futures import ProcessPoolExecutor
                ctx = mp.get_context("spawn")
                self._progress = UpdateProgress(ctx)
                self._exec = ProcessPoolExecutor(max_workers=1, mp_context=ctx,
                                                 initializer=_init_worker, initargs=(self.cfg, self._progress))
            return self._exec.submit(_worker_compute, job)
        if self.computer is None:
            self.computer = LiveComputer(self._live_mission, **self.cfg)
        global _PROGRESS
        if self._progress is None:
            self._progress = _PROGRESS = UpdateProgress()
        if self.worker == "thread":
            if self._exec is None:
                from concurrent.futures import ThreadPoolExecutor
                self._exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rt-update")
            return self._exec.submit(self.computer.compute, job)
        fut: Future = Future()
        try:
            fut.set_result(self.computer.compute(job))
        except Exception as exc:  # noqa: BLE001 -- reported at the commit, as a worker's
            fut.set_exception(exc)
        return fut

    def _drop_worker(self) -> None:
        """The worker given up (a process killed, never waited for); a new one at the next request."""
        ex, self._exec = self._exec, None
        if ex is None:
            return
        for p in list((getattr(ex, "_processes", None) or {}).values()):
            try:
                p.terminate()
            except Exception:  # noqa: BLE001 -- already gone
                pass
        ex.shutdown(wait=False, cancel_futures=True)
        if self.worker == "thread":                   # (a thread cannot be killed: its computer left to it)
            self.computer = None

    # ------------------------------------------------------------------------------------------------ the update
    def reset(self) -> None:
        """A seek (RT-6): the engine rebuilt from the start plan; the margin reuse's meter and the scans start again
        (they are of the run before), the plan in play is no longer a live one."""
        self.meter = ReuseMeter() if self.reuse else None
        self.sig = None
        self._fresh = True

    def take(self, eng, step) -> None:
        if self.meter is not None:
            self.meter.take(eng, step)

    def request(self, eng, t: Optional[float] = None, report: bool = False) -> LiveJob:
        """The update of the plan asked at the engine's instant (t): what it needs of the play, taken now."""
        t = float(eng.t if t is None else t)
        res = (eng.inputs.plan or {}).get("result") or {}
        job = {"t": t, "mission": self.mission_at(t), "carry": {k: res.get(k) for k in CARRIED},
               "meter": self.meter.state() if self.meter is not None else None, "sig": self.sig,
               "seed": int(eng.seed), "reset": self._fresh, "report": bool(report)}
        self._fresh = False
        if report and self._progress is not None:
            self._progress.clear()
        deadline = time.perf_counter() + self.timeout_s
        try:
            fut = self._submit(job)
        except Exception as exc:  # noqa: BLE001 -- a broken pool: reported at the commit
            from concurrent.futures import Future
            fut = Future()
            fut.set_exception(exc)
        return LiveJob(t, fut, deadline)

    def ready(self, job: LiveJob, timeout: Optional[float] = None) -> bool:
        """True when commit(job) will not wait: the job done (waited for at most timeout s; None: as long as it may
        take) or past its time."""
        from concurrent.futures import wait
        left = max(0.0, job.deadline - time.perf_counter())
        wait([job.future], timeout=left if timeout is None else min(float(timeout), left))
        return job.future.done() or time.perf_counter() >= job.deadline

    def commit(self, eng, job: LiveJob, apply=None) -> dict:
        """The engine takes the update of job at its present instant (waited for when not done)."""
        w0 = time.perf_counter()
        try:
            got = job.future.result(timeout=max(0.0, job.deadline - w0))
        except Exception as exc:  # noqa: BLE001 -- surfaced, never raised nor hung: the plan in play kept
            timeout = not job.future.done()
            msg = (f"no result after {self.timeout_s:g} s" if timeout else f"{type(exc).__name__}: {exc}")
            if timeout or type(exc).__name__ == "BrokenProcessPool":
                self._drop_worker()
            self._fresh = True
            self.sig = None
            rec = {"t_s": job.t_s, "plan_s": 0.0, "hot_s": 0.0, "wait_s": time.perf_counter() - w0, "commit_s": 0.0,
                   "hot": None, "changed": False, "error": msg, "statuses": {}, "g": {}, "times": {},
                   "sky_age_s": 0.0, "relief_age_s": 0.0, "slow_s": 0.0}
            self.log.append(rec)
            return rec
        w1 = time.perf_counter()
        rep = None
        if got["changed"]:
            plan, prepared = got["plan"], got["prepared"]
            if apply is None:
                rep = eng.hot_update(plan, prepared["mission"], None, self.handover, prepared)
            else:
                rep = apply(plan, prepared["mission"], None, self.handover, prepared)
            self.sig = got["sig"]
            if self.meter is not None:
                self.meter.last = dict(got["g"])
        w2 = time.perf_counter()
        rec = {"t_s": job.t_s, "plan_s": got["worker_s"], "hot_s": w2 - w1, "wait_s": w1 - w0, "commit_s": w2 - w1,
               "hot": rep, "changed": got["changed"], "times": got["times"], "relief_age_s": got["relief_age_s"],
               "sky_age_s": got["sky_age_s"], "slow_s": got["slow_s"], "statuses": got["statuses"], "g": got["g"],
               "sky_stats": got["sky_stats"]}
        self.log.append(rec)
        if len(self.log) > 4096:
            del self.log[:-2048]
        return rec

    def update(self, eng, t: Optional[float] = None, apply=None) -> dict:
        """The engine updated at once with the live plan of its instant (request, then commit). With on_progress
        (RT-PERF A5: the start, a seek), the update's progress sent to it every start_progress_refresh_s while waited
        for."""
        if self.on_progress is None:
            return self.commit(eng, self.request(eng, t), apply)
        job = self.request(eng, t, report=True)
        while not self.ready(job, timeout=self.progress_refresh_s):
            if self._progress is not None:
                self.on_progress(*self._progress.read())
        self.on_progress("Start live plan: adopted", 1.0)
        return self.commit(eng, job, apply)

    def close(self) -> None:
        if self.worker != "process" and self.computer is not None:
            self.computer.close()
        self._drop_worker()
