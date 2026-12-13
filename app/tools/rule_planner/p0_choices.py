#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RULE PLANNER P0 -- the exact optimiser's real choices on the reference missions (Documentation/
Rule_planner_specification.md, step P0). Read only: no calculation, the results already kept are read.

Sources: the frozen reference cases of the latest version (tests/reference/<version>/mission_*.json, their mission
inputs in tests/missions/), and the latest kept exact calculation of the work files TEST_MOON_KKV_ATTACK and TEST_MOON_VELOCITY_FRAME
(scenarios/*.json, results.kept[-1].exact).

Per search volume: its need (range, revisit, closing speed, target, resolution, Pd, false alarms per revisit) and the
exact's choices (frequency among the valid centres, beam spacing, receive weighting, the waveforms of its scan bins:
pulse, pulses, PRI, bandwidth, integration, multibeam mode, Pfa, duty), and the spread of the alternatives its flight
table evaluated (frequency x spacing: the energy and time of the best and of the others), i.e. what the searches gain.

Writes tools/rule_planner/results/p0_choices.json and prints a summary.
    python tools/rule_planner/p0_choices.py
"""
from __future__ import annotations

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)

OUT = os.path.join(HERE, "results", "p0_choices.json")
WORK_FILES = ("TEST_MOON_KKV_ATTACK.json", "TEST_MOON_VELOCITY_FRAME.json")


def _latest_reference() -> str:
    dirs = [d for d in glob.glob(os.path.join(APP, "tests", "reference", "V*")) if os.path.isdir(d)]
    return max(dirs, key=lambda d: tuple(int(x) for x in os.path.basename(d)[1:].split(".")))


def _sources():
    ref = _latest_reference()
    for f in sorted(glob.glob(os.path.join(ref, "mission_*.json"))):
        name = os.path.basename(f)
        res = json.load(open(f, encoding="utf-8"))["run"]
        mpath = os.path.join(APP, "tests", "missions", name)
        mis = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {}
        yield f"{os.path.basename(ref)}/{name[:-5]}", mis, res
    for name in WORK_FILES:
        p = os.path.join(APP, "scenarios", name)
        if not os.path.exists(p):
            continue
        d = json.load(open(p, encoding="utf-8"))
        kept = (d.get("results") or {}).get("kept") or []
        if kept and kept[-1].get("exact"):
            yield f"work/{name[:-5]}", d.get("mission") or kept[-1].get("mission") or {}, kept[-1]["exact"]


_WF_KEYS = ("theta_lo_deg", "theta_hi_deg", "tau_us", "n_pulses", "pri_ms", "sig_bw_mhz", "integration", "modulation",
            "tx_mode", "b_tx", "tx_cut", "pfa", "duty_pct", "staggered", "agility_mhz", "frequency_draws",
            "unamb_range_km", "blind_range_km", "positions", "doppler_max_kHz", "velocity_hypotheses")


def _volume(case: str, mis_sec: dict, s: dict) -> dict:
    tgt = s.get("target") or {}
    ft = s.get("flight_table") or {}
    entries = [e for e in ft.get("entries", []) if e.get("energy_max") is not None]
    chosen = next((e for e in entries if e.get("chosen")), None)
    alt = [e for e in entries if not e.get("chosen") and not e.get("degraded")]
    spread = None
    if chosen and alt and chosen["energy_max"] > 0:
        spread = {"alternatives": len(alt),
                  "energy_best_alt_ratio": min(e["energy_max"] for e in alt) / chosen["energy_max"],
                  "energy_worst_alt_ratio": max(e["energy_max"] for e in alt) / chosen["energy_max"],
                  "spacings": sorted({e.get("spacing") for e in entries}),
                  "freqs_ghz": sorted({e.get("freq_ghz") for e in entries})}
    rng = s.get("range_km") or {}
    res = s.get("range_resolution_m") or {}
    return {
        "case": case, "id": s.get("id"), "status": s.get("status"), "frame": s.get("frame"),
        "need": {"range_km": rng.get("requested") if isinstance(rng, dict) else None,
                 "rr_s": s.get("rr_target_s"), "v_close_max_mps": mis_sec.get("v_close_max_mps"),
                 "v_close_min_mps": mis_sec.get("v_close_min_mps"),
                 "rcs_m2": tgt.get("rcs_m2"), "fluctuation": tgt.get("fluctuation"), "type": tgt.get("type"),
                 "resolution_m": res.get("requested") if isinstance(res, dict) else None,
                 "pd_cumulative": s.get("pd_cumulative"), "fa_per_rr": s.get("fa_per_rr"),
                 "positions": s.get("positions_total")},
        "choice": {"freq_ghz": (s.get("frequency") or {}).get("freq_ghz"),
                   "centres_valid": (s.get("frequency") or {}).get("centres_valid"),
                   "centres_evaluated": (s.get("frequency") or {}).get("centres_evaluated"),
                   "spacing_hpbw": s.get("beam_spacing_hpbw"), "rx_sll_db": s.get("rx_sll_db"),
                   "range_at_worst_scan_km": rng.get("at_worst_scan") if isinstance(rng, dict) else None,
                   "waveforms": [{k: w.get(k) for k in _WF_KEYS} for w in (s.get("wf_set") or [])]},
        "flight_table_spread": spread,
    }


def main() -> None:
    vols = []
    for case, mis, res in _sources():
        msecs = {m.get("id"): m for m in mis.get("sectors", [])}
        for s in res.get("sectors", []):
            vols.append(_volume(case, msecs.get(s.get("id"), {}), s))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(vols, f, indent=1, default=str)
    print(f"{len(vols)} volumes -> {OUT}")
    for v in vols:
        n, c, sp = v["need"], v["choice"], v["flight_table_spread"]
        wfs = c["waveforms"]
        modes = sorted({f"{w['tx_mode']}x{w['b_tx']}" for w in wfs})
        print(f"{v['case']:<36} {v['id']:<10} {str(v['status']):<9} R {n['range_km']} km RR {n['rr_s']} s "
              f"v {n['v_close_max_mps']} RCS {n['rcs_m2']} {n['fluctuation']} | f {c['freq_ghz']} sp {c['spacing_hpbw']} "
              f"sll {c['rx_sll_db']} wf {len(wfs)} tau {[w['tau_us'] for w in wfs]} N {[w['n_pulses'] for w in wfs]} "
              f"PRI {[w['pri_ms'] for w in wfs]} {modes}"
              + (f" | alt E x{sp['energy_best_alt_ratio']:.2f}..x{sp['energy_worst_alt_ratio']:.2f}" if sp else ""))


if __name__ == "__main__":
    main()
