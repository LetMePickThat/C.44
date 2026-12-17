#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REAL-TIME POINTING MODEL, RT-1 -- the volume library (Documentation/radar/Realtime_pointing_model.md, architecture C built
as A; user 13 December 2026: "use the methods that keep a credible waveform choice ... we cannot stray too far from
the reference model").

A RULES LIGHT plan chooses a volume's waveform per 1-deg scan bin JOINTLY over the bins (optimizer._plan_waveforms: a
dynamic programme over the 5-deg bin groups, at most max_wf_per_sector waveforms, weighted by the positions of each
bin, an energy / time sweep against the face power): a table of fixed per-bin waveforms cannot reproduce it, so the
library keeps what that choice needs and does not depend on the attitude, and radar/rt/allocate.py redoes the choice
live from it and the live positions (radar/rt/geometry.py):

  - the volume's frequency (LIGHT's rule: the rule's quiet centre), its LIGHT catalogue of candidates
    (optimizer.candidate_waveforms) and their cost function of the pulse scale (PositionCosts);
  - per lattice spacing of LIGHT (rules.spacings_for): the cells per position of each candidate (its Pfa then follows
    from the volume's position count, quantised to 1/20 of a decade: detection.quantise_pfa), the candidates that fit
    (band, beamformer), and per (candidate, Pfa) the range against the noise and the burn-through range at broadside
    (optimizer.parts_at, the planner's own cache key) -- the scan-angle law h(theta) is the planner's
    (optimizer._scan_factor: R(theta) = R(0) h(theta), the same for every waveform);
  - the volume's requirement (range, revisit, max_wf_per_sector, short_tol).

The Pfa levels of the positions around the reference count (tool.display.rt.library_positions_span) are solved when
the library is built; a level met later is solved then (one solve per candidate, kept). The ranges given to the
allocator are then the planner's, bit for bit, for the same positions and the same sky factor.

Not in the library (RT-3, the live environment): the sky noise factor (T_sys cold / budget)^(1/4) and the blinded
cells, the surface clutter columns (requirement classes in front of a surface), a frequency search on an encumbered
spectrum (the preparation's frequency is kept, Realtime_pointing_model.md section 6 #10).
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import pickle
import threading
import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from infra.params import P
from infra.paths import cache_path
from radar.estimate import rules
from radar.plan import optimizer as mo
from radar.rf import environment as env
from radar.rf import frames
from radar.rf import radar_model as rm

LIB_FORMAT = 1
_T = "tool.display.rt."
_LOCK = threading.RLock()


def planner_sector(sec: dict) -> dict:
    """The volume as a LIGHT plan sees it (rules.mark), without the keys of its place (frame resolution, relief, its
    share of the faces' compute: PROC-B, given to the choice by radar/rt/allocate.volume_plan)."""
    out = {k: v for k, v in sec.items() if k not in frames.RESOLVED_FIELDS and k not in ("_relief", "_compute_share")}
    out.update({rules.SECTOR_KEY: True, rules.LIGHT_KEY: True})
    return out


def light_frequency(sec: dict, sky: Optional[dict], cands: List) -> Tuple[float, str]:
    """(f, how) the S centre a LIGHT plan of this volume uses: the rule's quiet centre (optimizer._best_plan, rules
    branch); a forced single centre; else (an encumbered spectrum, the frequency then chosen by geometry in LIGHT) the
    coarse centre nearest the core band's middle, said in `how` (section 6 #10: the preparation's frequency)."""
    excl = mo.exclusions_s(sec)
    bw_min = min(w.sig_bw_mhz for w in cands)
    forced = sec.get("freq_ghz_candidates")
    if forced is not None and len(forced) == 1:
        return float(forced[0]), "forced"
    if forced is None and mo.quiet_spectrum(sec, sky):
        qc = mo.quiet_centres(mo.valid_centres(bw_min, excl), mo.FREQ_QUIET_CENTRES or 3, rm.BAND_S)
        if qc:
            return float(qc[min(rules.FREQ_CENTRE_RANK, len(qc) - 1)]), "quiet centre (LIGHT rule)"
    fs = [float(f) for f in forced] if forced is not None else mo.coarse_centres(bw_min, excl)
    if not fs:
        raise ValueError(f"volume {sec.get('id')}: no valid S centre")
    core = (rm.BAND_S.core_lo_ghz + rm.BAND_S.core_hi_ghz) / 2.0
    return min(fs, key=lambda f: (abs(f - core), f)), "encumbered spectrum: centre nearest the core middle (approx.)"


_STAMP: Dict[int, str] = {}


def _stamp() -> str:
    """The parameter stamp, hashed once per loaded parameter set (RT-4: 1.7 ms per volume per update otherwise)."""
    from infra.params import values_stamp
    got = _STAMP.get(id(P))
    if got is None:
        got = _STAMP[id(P)] = values_stamp()
    return got


def library_key(sec: dict, sky: Optional[dict]) -> str:
    """Identity of a volume's library: its planner sector (requirement, without its place), the spectrum's quiet
    state, the parameter stamp, the format."""
    ps = planner_sector(sec)
    quiet = mo.quiet_spectrum(ps, sky)
    jams = sorted(str(j) for j in (env.jammers(sky) or [])) if not quiet else []
    txt = json.dumps({"sec": ps, "quiet": quiet, "jammers": jams, "stamp": _stamp(), "format": LIB_FORMAT},
                     sort_keys=True, default=str)
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()[:24]


class VolumeLibrary:
    """The geometry-free part of a volume's LIGHT plan (module docstring)."""

    def __init__(self, sec: dict, sky: Optional[dict] = None, ref_positions=None):
        """ref_positions: the volume's position count at the build's geometry (a number, {spacing: number}, or
        fn(f, spacings) -> {spacing: [4, nb] positions}, radar/rt/geometry.positions); the Pfa levels around it
        (tool.display.rt.library_positions_span) are solved at once, the others when met."""
        t0 = time.perf_counter()
        self.sec = planner_sector(sec)
        self.id = str(self.sec.get("id"))
        self.key = library_key(sec, sky)
        s = self.sec
        self.cands = mo.candidate_waveforms(s, sky)
        if not self.cands:
            raise ValueError(f"volume {self.id}: no waveform in the LIGHT catalogue (NO_WAVEFORM)")
        self.freq_ghz, self.freq_how = light_frequency(s, sky, self.cands)
        f = self.freq_ghz
        self.spacings = tuple(float(x) for x in rules.spacings_for(s))
        self.r_want, self.rr = float(s["range_km"]), float(s["rr_target_s"])
        self.max_wf = max(1, int(s.get("max_wf_per_sector", mo.MAX_WF_PER_SECTOR)))
        self.short_tol = float(s.get("short_tol", mo.SHORT_TOL))
        self.p_avg_max_w = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
        self.nb = int(np.ceil(rm.SECTOR_RADIUS_DEG / mo.THETA_BIN_DEG)) + 1
        self.h = mo._scan_factor(f, self.nb)
        self.hb = mo._bt_scan_factor(f, self.nb)
        self.th = mo._theta_centres(f, self.nb)
        self.spj = env.spj_density_w_hz(s, f)
        self.cum = mo.search_criterion(s)
        self.fa = mo.fa_per_rr(s)
        excl = mo.exclusions_s(s)
        from radar.plan import compute
        self.cells: Dict[float, np.ndarray] = {}
        self.fit: Dict[float, np.ndarray] = {}
        self.staggered = np.array([bool(w.staggered) for w in self.cands])
        for sp in self.spacings:
            ss = dict(s, _grid_spacing=sp)
            memo: Dict[tuple, float] = {}
            cells = []
            for w in self.cands:                     # (optimizer.candidate_pfas: once per pulse train)
                k = (w.tau_s, w.n, w.pri_s, w.sig_bw_mhz, w.integration, w.agility_mhz, w.staggered)
                if k not in memo:
                    memo[k] = mo.cells_per_position(ss, w, f)
                cells.append(memo[k])
            self.cells[sp] = np.array(cells)
            rx_full = rm.rx_beams_per_position(f, mo.rx_sll_db(ss), mo.grid_spacing(ss))
            self.fit[sp] = np.array([mo.signal_fits(f, w.occupied_mhz, excl)
                                     and rx_full * rm.cells_per_dwell(w) <= compute.BEAMS_MAX["S"]
                                     for w in self.cands])
        self.parts: Dict[float, Dict[Tuple[int, float], Optional[tuple]]] = {sp: {} for sp in self.spacings}
        self.solves = 0
        if callable(ref_positions):                   # (the live geometry at the build's instant)
            got = ref_positions(f, self.spacings)
            ref_positions = {sp: float(np.asarray(got[sp]).sum()) for sp in self.spacings}
        if ref_positions:
            span = P.get(_T + "library_positions_span")
            lo, hi = float(span[0]), float(span[1])
            steps = np.exp(np.linspace(np.log(lo), np.log(hi), int(np.ceil(np.log(hi / lo) / np.log(1.04))) + 1))
            for sp in self.spacings:
                ref = float(ref_positions[sp] if isinstance(ref_positions, dict) else ref_positions)
                if ref <= 0.0:
                    continue
                for pos in sorted(set((ref * steps).tolist()) | {ref}):
                    self._ensure(sp, self.pfas(sp, pos))
        self.build_s = time.perf_counter() - t0
        self._r_cache: Dict[tuple, tuple] = {}

    # -- Pfa and ranges
    def pfas(self, sp: float, positions: float) -> List[float]:
        """Pfa per candidate for a volume of `positions` positions (optimizer.candidate_pfas, same rounding)."""
        memo: Dict[float, float] = {}
        out = []
        for c in self.cells[sp]:
            c = float(c)
            if c not in memo:
                memo[c] = float(f"{rm.search_pfa(self.fa, positions, c):.6g}")
            out.append(memo[c])
        return out

    def _ensure(self, sp: float, pfas: List[float]) -> int:
        """Solve the (candidate, Pfa) pairs not yet in the library; returns how many were solved."""
        got = self.parts[sp]
        tgt = mo.sector_target(self.sec)
        n = 0
        for c, (w, pfa) in enumerate(zip(self.cands, pfas)):
            if not self.fit[sp][c] or (c, pfa) in got:
                continue
            if self.h is not None:
                p = mo.parts_at(w, self.freq_ghz, 0.0, tgt, mo.rx_sll_db(self.sec), mo.velocity_span_mps(self.sec),
                                pfa, self.cum, self.spj, sp)
                got[c, pfa] = None if p is None else (float(p[0]), float(p[1]))
            else:                                   # (h(theta) not waveform-free: every bin solved, as the planner)
                rn, rb = np.full(self.nb, np.nan), np.full(self.nb, np.inf)
                for i, t in enumerate(self.th):
                    p = mo.parts_at(w, self.freq_ghz, float(t), tgt, mo.rx_sll_db(self.sec),
                                    mo.velocity_span_mps(self.sec), pfa, self.cum, self.spj, sp)
                    if p is not None:
                        rn[i], rb[i] = p[0], p[1]
                got[c, pfa] = (rn, rb)
            n += 1
        self.solves += n
        return n

    def ranges(self, sp: float, positions: float, factor: float = 1.0,
               main_lobe_surface: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[float], int]:
        """(r [candidates, nb] as optimizer._freq_ranges gives it to the plan (NaN: not playable / not fitting),
        r_noise_only (the self-protection jammer left out, its R5 b alternative; None without one), fit mask, Pfas,
        pairs solved now) for a volume of `positions` positions with the sky factor `factor`."""
        pf = self.pfas(sp, positions)
        key = (sp, tuple(pf), float(factor), bool(main_lobe_surface))
        hit = self._r_cache.get(key)
        if hit is not None:
            return hit[0], hit[1], hit[2], pf, 0
        solved = self._ensure(sp, pf)
        fit = self.fit[sp] & ~(self.staggered & bool(main_lobe_surface))
        C, nb = len(self.cands), self.nb
        rn, rbt = np.full((C, nb), np.nan), np.full((C, nb), np.inf)
        for c in np.flatnonzero(fit):
            p = self.parts[sp][c, pf[c]]
            if p is None:
                continue
            if self.h is not None:
                rn[c], rbt[c] = p[0] * self.h, p[1] * self.hb
            else:
                rn[c], rbt[c] = p
        r = np.full((C, nb), np.nan)
        r_q = None
        if fit.any():
            r[fit] = rm.jammed_range_km(rn[fit] * factor, rbt[fit])
            if self.spj is not None:
                r_q = np.full((C, nb), np.nan)
                r_q[fit] = rm.jammed_range_km(rn[fit] * factor, np.full_like(rbt[fit], np.inf))
        self._r_cache[key] = (r, r_q, fit)
        if len(self._r_cache) > 64:
            self._r_cache.pop(next(iter(self._r_cache)))
        return r, r_q, fit, pf, solved

    def costs(self) -> "mo.PositionCosts":
        c = getattr(self, "_costs", None)
        if c is None:
            c = self._costs = mo.PositionCosts(self.cands)
        return c

    def __getstate__(self):
        d = dict(self.__dict__)
        d.pop("_costs", None)
        d.pop("_plan_cache", None)
        d.pop("_keep_cache", None)
        d.pop("_cplan_cache", None)
        d["_r_cache"] = {}
        return d


def _path(key: str) -> str:
    return cache_path("radar", "rt", f"lib_{key}.pkl")


# The libraries kept in memory per process, the least recently used dropped beyond MEM_MAX_LIBRARIES (audit 17 December
# 2026: never cleared while the Player runs, a new key at every parameter, spectrum or requirement change). A dropped
# library is read back from its cache file (or rebuilt) when asked again: the same ranges, its Pfa levels solved since
# the build and its per-object caches computed again (tool.display.rt.library_mem_max, [D]).
MEM_MAX_LIBRARIES = int(P.get(_T + "library_mem_max"))
_MEM: "collections.OrderedDict[str, VolumeLibrary]" = collections.OrderedDict()


def _keep(key: str, obj: VolumeLibrary) -> None:
    """Hold obj under key as the most recently used library; drop the least recently used beyond MEM_MAX_LIBRARIES."""
    _MEM[key] = obj
    _MEM.move_to_end(key)
    while len(_MEM) > MEM_MAX_LIBRARIES:
        _MEM.popitem(last=False)


def library(sec: dict, sky: Optional[dict] = None, ref_positions=None) -> VolumeLibrary:
    """The library of a volume (sec: the volume, resolved or not; sky: the mission sky, for the spectrum's state),
    kept per process and on disk (cache/radar/rt/), built when missing (ref_positions: VolumeLibrary)."""
    key = library_key(sec, sky)
    with _LOCK:
        got = _MEM.get(key)
        if got is not None:
            _MEM.move_to_end(key)
            return got
        f = _path(key)
        if os.path.exists(f):
            try:
                with open(f, "rb") as fh:
                    obj = pickle.load(fh)
                if getattr(obj, "key", None) == key:
                    obj._r_cache = {}
                    _keep(key, obj)
                    return obj
            except Exception:  # noqa: BLE001 -- a damaged cache file: rebuilt
                pass
        obj = VolumeLibrary(sec, sky, ref_positions)
        save(obj)
        _keep(key, obj)
        return obj


def save(lib: VolumeLibrary) -> None:
    """Write the library (with the Pfa levels solved since) to its cache file."""
    f = _path(lib.key)
    tmp = f"{f}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        pickle.dump(lib, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, f)


def clear_memory() -> None:
    with _LOCK:
        _MEM.clear()
