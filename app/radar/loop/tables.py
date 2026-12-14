#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOOK TABLES -- what a look of the plan needs to know its outcome, read in tables instead of solving the radar model
again (RMPv2 step R1 b, Documentation/radar/RMPv2_specification.md, decisions C1 and E5 of the user, 7 December 2026).

Built once at the session's start from the detailed plan (radar/loop/plan.py: the exact calculation rebuilt with its
"_plan" per sector), cached on disk next to the plan cache. Per search sector and per 1-deg scan bin of its plan, the
look model of the Monte-Carlo of step 5.4 (radar.plan.montecarlo.bin_model: the same solve as the optimiser): the mean SNR
the plan gives at the bin's range before the position losses (x_avail_db, the eclipse the plan holds inside it), the
noncoherent samples, the threshold of the bin's Pfa, the target's look shape, the range / Doppler / velocity straddle
samples. The faces share it (the bin is a scan angle). The SNR of a body at range R and scan angle theta:

    snr_db = x_avail_db[i] + 40 log10(r_bin_km[i] / R) + 40 log10(h(theta) / h(theta_i)) + (rcs_dbsm - rcs_ref_dbsm)

with i the bin of theta, h the scan factor of the model (R(theta) / R(0), independent of the waveform: optimizer.
_scan_factor) interpolated between the bin centres, rcs_ref_dbsm the RCS the plan is sized on (the sector's target at
the plan's frequency, sizing margin included: Target.rcs_at), rcs_dbsm the RCS the oracle gives (Truth, drawn). The
position losses (angle offsets, straddles), the structure masking and the decision are the outcome's (R1 e). Error
against the full model within radar.loop.tables.SNR_TOL_DB (C1, test test_look_tables_snr_within_tolerance).
"""
from __future__ import annotations

import math
import os
import pickle
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from radar.plan import montecarlo as mc
from radar.plan import optimizer as mo
from infra.params import P

TABLES_VERSION = 1              # raised whenever the content of a table changes
ROWS_MAX = 4096                 # (RT-5) rows kept per volume (the oldest dropped)
SNR_TOL_DB = float(P.get("tool.loop.snr_table_tol_db"))


@dataclass
class SectorTable:
    """The look tables of one search sector (arrays over its scan bins; bins without a waveform: valid False)."""
    sid: str
    freq_ghz: float
    band: str
    rcs_ref_dbsm: float                     # the RCS the plan is sized on (Target.rcs_at at freq_ghz)
    theta_bin_deg: float                    # width of a scan bin
    theta_deg: np.ndarray                   # bin centres (evaluation angles of the plan)
    h: np.ndarray                           # scan factor R(theta) / R(0) at the centres
    valid: np.ndarray                       # a waveform is planned in the bin
    x_avail_db: np.ndarray                  # mean SNR at r_bin_km before the position losses (NaN: no waveform)
    r_bin_km: np.ndarray
    n_samples: np.ndarray                   # noncoherent samples of a look
    threshold: np.ndarray                   # of the statistic, from the bin's Pfa
    pfa: np.ndarray
    shape: np.ndarray                       # Gamma shape of the sizing target over a look (inf: steady)
    short: np.ndarray                       # the plan does not reach the sector's range in the bin
    waveform: List[Optional[str]] = field(default_factory=list)
    models: Dict[int, "mc.BinModel"] = field(default_factory=dict)   # straddle samples, beams (outcome, R1 e)

    def bin_of(self, theta_deg: float) -> int:
        return int(min(max(int(theta_deg // self.theta_bin_deg), 0), len(self.theta_deg) - 1))

    def snr_db(self, theta_deg: float, range_km: float, rcs_dbsm: float) -> float:
        """Mean SNR of a body before the position losses (NaN where no waveform is planned)."""
        i = self.bin_of(theta_deg)
        if not self.valid[i] or not range_km > 0.0:
            return math.nan
        h_t = float(np.interp(theta_deg, self.theta_deg, self.h))
        return (float(self.x_avail_db[i]) + 40.0 * math.log10(float(self.r_bin_km[i]) / range_km)
                + 40.0 * math.log10(h_t / float(self.h[i])) + (rcs_dbsm - self.rcs_ref_dbsm))


@dataclass
class LookTables:
    version: int
    mission_sig: Optional[str]
    t_s: Optional[float]
    sectors: Dict[str, SectorTable]


def _scan_h(f: float, nb: int) -> np.ndarray:
    h = mo._scan_factor(f, nb)
    if h is not None:
        return np.asarray(h, float)
    # the property of the scan factor broke (a model change): solve every centre on a reference waveform
    from radar.rf import radar_model as rm
    th = mo._theta_centres(f, nb)
    w = mo.make_wf("ref1", 50e-6, 1, 1e-3, 1.0, 1, "NONCOHERENT")
    tgt = rm.Target("ref", 1.0, 1, 5000.0)
    r0 = rm.solve(w, f, 0.0, tgt).range_km
    return np.array([rm.solve(w, f, float(t), tgt).range_km / r0 for t in th])


def sector_table(sec: dict, plan: dict, eclipse_rho: float = 0.0, rows: Optional[dict] = None) -> SectorTable:
    """The tables of one sector from its kept plan (the arguments of montecarlo.sector_mc). rows (RT-5,
    Realtime_pointing_model.md section 11): a dict kept per volume (its library's) of the rows already solved, keyed
    by (bin, waveform, Pfa, spacing, reach, short flag, eclipse share): the same inputs give the same row, so a new
    table of a hot update solves only its new rows."""
    from radar.rf import radar_model as rm
    f = float(plan["freq_ghz"])
    nb = len(plan["wf"])
    theta = mo._theta_centres(f, nb)
    tgt = mo.sector_target(sec)
    nan = np.full(nb, np.nan)
    st = SectorTable(sid=sec["id"], freq_ghz=f, band=rm.band_for_frequency(f).name,
                     rcs_ref_dbsm=10.0 * math.log10(tgt.rcs_at(f)), theta_bin_deg=float(mo.THETA_BIN_DEG),
                     theta_deg=np.asarray(theta, float), h=_scan_h(f, nb), valid=np.zeros(nb, bool),
                     x_avail_db=nan.copy(), r_bin_km=nan.copy(), n_samples=np.zeros(nb, np.int64),
                     threshold=nan.copy(), pfa=nan.copy(), shape=nan.copy(), short=np.zeros(nb, bool),
                     waveform=[None] * nb)
    sec_p = dict(sec, _eclipse_rho=eclipse_rho) if eclipse_rho > 0.0 else sec
    for i in range(nb):
        w = plan["wf"][i]
        if w is None or not float(plan["positions"][i]) > 0.0:
            continue
        reach = float(plan["range_km"][i]) * float(plan["pulse_scale"][i]) ** 0.25
        key = None
        bm = None
        if rows is not None:
            key = (i, id(w), float(f), float(plan["pfa"][i]), plan.get("beam_spacing_hpbw"), reach,
                   bool(plan["short"][i]), float(eclipse_rho))
            got = rows.get(key)
            if got is not None and got[0] is w:
                bm = got[1]
        if bm is None:
            bm = mc.bin_model(w, f, float(theta[i]), tgt, sec_p, float(plan["pfa"][i]), plan.get("beam_spacing_hpbw"),
                              reach, bool(plan["short"][i]))
            if key is not None:
                rows[key] = (w, bm)                  # (the waveform kept with its row: its id stays its own)
                if len(rows) > ROWS_MAX:
                    rows.pop(next(iter(rows)))
        st.valid[i] = True
        st.x_avail_db[i], st.r_bin_km[i] = bm.x_avail_db, bm.r_bin_km
        st.n_samples[i], st.threshold[i], st.pfa[i], st.shape[i] = bm.n, bm.threshold, bm.pfa, bm.shape
        st.short[i] = bm.short
        st.waveform[i] = getattr(w, "name", None)
        st.models[i] = bm
    return st


def build(plan: dict, mission: dict, rows_of=None) -> LookTables:
    """The look tables of a detailed plan (radar.loop.plan.rebuild) of mission (the kept calculation's mission): every
    search sector with a kept plan. rows_of (RT-5): sector result -> its volume's dict of solved rows, or None."""
    res = plan["result"]
    secs = {s["id"]: s for s in mission.get("sectors", [])}
    ecl = mc.plan_eclipse_rho(res)
    out = {}
    for r in res.get("sectors", []):
        p = r.get("_plan")
        if not p or r["id"] not in secs:
            continue
        out[r["id"]] = sector_table(secs[r["id"]], p, ecl.get(r["id"], 0.0),
                                    rows_of(r) if rows_of is not None else None)
    return LookTables(TABLES_VERSION, plan.get("mission_sig"), plan.get("t_s"), out)


def cache_path(plan_cache: str) -> str:
    """<plan cache stem>.tables.pkl next to the plan cache (regenerable, excluded locally from git)."""
    return f"{os.path.splitext(plan_cache)[0]}.tables.pkl"


def load_or_build(plan: dict, mission: dict, path: Optional[str] = None) -> LookTables:
    """The tables of plan, read from path when they are there, of this version and of this plan, else built and
    written there."""
    if path and os.path.exists(path):
        try:
            with open(path, "rb") as fh:
                t = pickle.load(fh)
            if (isinstance(t, LookTables) and t.version == TABLES_VERSION and t.mission_sig == plan.get("mission_sig")
                    and t.t_s == plan.get("t_s")):
                return t
        except Exception:  # noqa: BLE001 -- a cache that does not read is rebuilt
            pass
    t = build(plan, mission)
    if path:
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "wb") as fh:
            pickle.dump(t, fh, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
    return t
