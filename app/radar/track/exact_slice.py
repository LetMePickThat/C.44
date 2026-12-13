"""The exact slice (6.4-DI, DI-4e; user 9 December 2026: "the exact calculation is a slice at a moment T = x the
player picks, its inputs the results at T = x-1 of the real-time model").

    exact_slice(mission, track_doc, plan=None) -> {"t_s", "admission", "tracks", "result", "verdict"}

Inputs: the mission, the radar's track file at T = x-1 (radar/track/trackfile, the estimate, never Truth) and the plan in
force (an optimizer.run() result of the mission with no track, computed when not given).
Steps (decision DI-3c / DI-3d):
  1. every track priced at its level of now on its face (tracking.track_file_loads: threat score with hysteresis,
     exact Ku look at its geometry, cut-offs of the domain of interest, cost > kappa x S, low threat);
  2. admission, in the order protected first, then the higher level, then the lower cost / S: a track takes the
     resources the plan in force leaves under the load ceiling; when there are none left, it is admitted anyway
     if it is protected or if the mission gives the reallocation to the tracks (realloc_mode PRIO_TRACK: the
     search is then degraded, P5 then P4, never P1, by the allocation rule), else it is cut (lack of resources);
  3. the search planned again under the admitted tracks (optimizer.run with the mission key _track_file: the
     tracks' loads on their faces, the allocation rule with a demand per track, the scheduler), and the complete
     verdict (validation.verdict, one row per track).
"""
from __future__ import annotations

import copy
from typing import Optional

from radar.plan import margin
from infra import mission as md
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from cms import threat as th
from radar.track import trackfile as tf
from radar.track import tracking as trk
from radar.plan import validation

LACK = "cut: lack of resources (the search keeps them, realloc_mode is not PRIO_TRACK)"


def _admission_order(r: dict) -> tuple:
    return (not th.protected(int(r["level"]), bool(r.get("designated"))), -int(r["level"]),
            float(r.get("cost_per_threat", 0.0)), str(r["id"]))


def admit(rows: list, plan: dict, mission: dict) -> list:
    """Step 2: the decision of each track priced by step 1 (rows of tracking.track_file_loads) against the face loads
    of the plan in force. The energy added to a face: the track's transmit energy drawn through the power chain over
    the face's cap (the verdict's energy load), its Ku time as it is."""
    faces = (plan.get("tracking") or {}).get("faces", {})
    p_avg = float(plan["global"]["face_elec_avail_kW"]) * 1e3
    ceil = margin.load_ceiling(mission)
    realloc = margin.realloc_mode(mission) == "PRIO_TRACK"
    load = {k: [float(faces.get(str(k), {}).get("total_energy", 0.0)),
                float(faces.get(str(k), {}).get("total_ku_time", 0.0))] for k in range(4)}
    cap = {k: max(float(faces.get(str(k), {}).get("cap_MW", rm.FACE_FEEDER_MAX_MW)) * 1e6, 1.0) for k in range(4)}
    out = []
    for r in sorted(rows, key=_admission_order):
        if not r["kept"]:
            out.append({"id": r["id"], "admitted": False, "reason": r["cut_reason"]})
            continue
        if r.get("mode") == "tws":                      # (SK-F, C: the search holds it, nothing to admit)
            out.append({"id": r["id"], "admitted": True, "reason": "TWS: held by its volume's search"})
            continue
        k = int(r["face"])
        de, dt = float(r["e"]) * p_avg / rm.CHAIN_EFF / cap[k], float(r["tk"])
        fits = load[k][0] + de <= ceil + 1e-12 and load[k][1] + dt <= ceil + 1e-12
        prot = th.protected(int(r["level"]), bool(r.get("designated")))
        if fits or prot or realloc:
            load[k][0] += de
            load[k][1] += dt
            out.append({"id": r["id"], "admitted": True,
                        "reason": "unused resources" if fits else
                        ("protected track: the search degraded" if prot else "the search degraded (PRIO_TRACK)")})
        else:
            out.append({"id": r["id"], "admitted": False, "reason": LACK})
    return out


def exact_slice(mission: dict, track_doc: dict, plan: Optional[dict] = None, workers: Optional[int] = None) -> dict:
    errs = tf.validate_tracks(track_doc, mission)
    if errs:
        raise ValueError("track file: " + "; ".join(errs))
    m = copy.deepcopy(mission)
    m.pop("_track_file", None)
    md.normalise_tracking(m)
    if plan is None:
        plan = mo.run(copy.deepcopy(m), workers=workers)
    g = plan["global"]
    secs = {s["id"]: trk._with_mission_settings(s, m.get("global", {})) for s in m["sectors"]}
    f_ku = {s["id"]: s["ku_freq_ghz"] for s in (plan.get("tracking") or {}).get("sectors", [])}
    sky = m.get("global", {}).get("sky")
    rows = trk.track_file_loads(track_doc, m, secs, f_ku, float(g["face_elec_avail_kW"]) * 1e3,
                                (g["eps_min_deg"], g["eps_max_deg"]), sky)["tracks"]
    adm = admit(rows, plan, m)
    by_id = {a["id"]: a for a in adm}
    cost = {r["id"]: {k: v for k, v in r.items() if k in tf_COST_KEYS} for r in rows}
    doc2 = copy.deepcopy(track_doc)
    for t in doc2["tracks"]:
        t["_cost"] = cost[t["id"]]
        a = by_id[t["id"]]
        if not a["admitted"] and a["reason"] == LACK:
            t["_cut"] = LACK
    m2 = dict(m, _track_file=doc2)
    res = mo.run(m2, workers=workers)
    partial = [d for d in ((res.get("power_allocation") or {}).get("rule") or {}).get("demands", [])
               if str(d["label"]).startswith("track ") and d["level"] < 1.0 - 1e-6]
    return {"t_s": float(track_doc["t_s"]), "admission": adm,
            "tracks": (res.get("tracking") or {}).get("track_file", {}).get("tracks", []),
            "tracks_partly_served": [{"id": d["label"][len("track "):], "served_fraction": d["level"]}
                                     for d in partial],
            "result": res, "verdict": validation.verdict(m2, res)}


# the keys of a track's cost (radar/track/trackfile.track_cost) carried to the second pass
tf_COST_KEYS = ("id", "origin_volume", "level", "level_served", "score", "face", "theta_deg", "range_km", "sizing_class", "f_ku_ghz",
                "period_s", "e", "tk", "q_w", "cost", "reachable", "mode", "p_loss", "why", "driver")
