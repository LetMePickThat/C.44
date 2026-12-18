"""Track file and the cost of one track (6.4-DI, DI-4d1; framing: Tracking_domain_specification.md section 3 ter).

A track file is the radar's own estimate of its tracks at one instant (the real-time model at T = x - 1 feeds the
exact slice at T = x, user 9 December 2026): never the truth. Format (JSON):

    {"format": "radar-tracks/1", "t_s": <time of the estimate, s>,
     "tracks": [{"id": str, "origin_volume": <id of the search volume that formed it>,
                 "r_km": [x, y, z], "v_kmps": [vx, vy, vz]          (ship frame),
                 "class_probs": {class: p, ...},
                 optional: "identity", "sigma_dcpa_km", "accel_z", "jamming", "t_since_separation_s",
                 "hostile_origin", "designated", "kill_assessment"   (cms/threat.TrackView),
                 "level" (its threat level so far, for the hysteresis), "low_since_s" (cms/threat.low_since)}]}

The cost of a track: the track priced as a small virtual volume (DI-4d framing 3): a cap of its level's angular zone
in its direction, at its range, its sizing class (the smallest RCS among its plausible classes, framing 1), the
settings of its origin volume, at that volume's Ku frequency (framing 2), by the code of the volume budget
(radar/track/tracking: Ku sky, clutter, cheapest update of _track_update).
"""
from __future__ import annotations

import json
import math
from typing import Dict, List, Optional

import numpy as np

from radar.rf import environment as env
from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from cms import threat as th
from radar.track import trackmodel as tm
from radar.track import tracking as trk

FORMAT = "radar-tracks/1"
_VIEW_KEYS = ("identity", "sigma_dcpa_km", "accel_z", "jamming", "t_since_separation_s", "hostile_origin",
              "designated", "kill_assessment")
# keys of the origin volume that do not describe the track's virtual volume: its geometry and frame, its own target
_GEOMETRY_KEYS = ("shape", "phi_min_deg", "phi_max_deg", "eps_min_deg", "eps_max_deg", "phi0_deg", "eps0_deg",
                  "radius_deg", "half_width_deg", "half_height_deg", "frame_m", "frame_eps_offset_deg", "frame",
                  "_relief", "tracking")


# ----------------------------------------------------------------------------- file
def load_tracks(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_tracks(path: str, doc: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)


def _vec3(v) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 3
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v))


def validate_tracks(doc: dict, mission: Optional[dict] = None) -> List[str]:
    """Errors of a track file (empty when it is usable); with the mission, the origin volumes must be its sectors."""
    errs: List[str] = []
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        return [f"track file: format must be '{FORMAT}'"]
    if not isinstance(doc.get("t_s"), (int, float)) or isinstance(doc.get("t_s"), bool):
        errs.append("track file: t_s (time of the estimate) must be a number")
    tracks = doc.get("tracks")
    if not isinstance(tracks, list):
        return errs + ["track file: tracks must be a list"]
    vols = {s["id"] for s in (mission or {}).get("sectors", [])} if mission else None
    seen = set()
    n = th.n_levels()
    for i, t in enumerate(tracks):
        tag = f"track {t.get('id', i) if isinstance(t, dict) else i}"
        if not isinstance(t, dict):
            errs.append(f"{tag}: must be an object")
            continue
        if not isinstance(t.get("id"), str) or not t["id"]:
            errs.append(f"{tag}: id must be a non-empty string")
        elif t["id"] in seen:
            errs.append(f"{tag}: id used twice")
        seen.add(t.get("id"))
        if not _vec3(t.get("r_km")):
            errs.append(f"{tag}: r_km must be 3 numbers (ship frame, km)")
        elif float(np.linalg.norm(t["r_km"])) <= 0.0:
            errs.append(f"{tag}: r_km is the ship's position")
        if not _vec3(t.get("v_kmps")):
            errs.append(f"{tag}: v_kmps must be 3 numbers (ship frame, km/s)")
        try:
            th.capability(t.get("class_probs") or {})
        except (ValueError, TypeError) as e:
            errs.append(f"{tag}: class_probs: {e}")
        if t.get("identity") is not None and t["identity"] not in th.identity_weights():
            errs.append(f"{tag}: identity '{t['identity']}' unknown ({', '.join(th.identity_weights())})")
        if t.get("level") is not None and (not isinstance(t["level"], int) or isinstance(t["level"], bool)
                                           or not 0 <= t["level"] < n):
            errs.append(f"{tag}: level must be an integer in 0-{n - 1}")
        o = t.get("origin_volume")
        if not isinstance(o, str):
            errs.append(f"{tag}: origin_volume (the search volume that formed it) is missing")
        elif vols is not None and o not in vols:
            errs.append(f"{tag}: origin_volume '{o}' is not a volume of the mission")
    return errs


def track_view(t: dict) -> th.TrackView:
    """The threat view (cms/threat) of a track of the file."""
    kw = {k: t[k] for k in _VIEW_KEYS if t.get(k) is not None}
    return th.TrackView(r_km=tuple(float(x) for x in t["r_km"]), v_kmps=tuple(float(x) for x in t["v_kmps"]),
                        class_probs=dict(t["class_probs"]), **kw)


# ----------------------------------------------------------------------------- the virtual volume of a track
def sizing_class(probs: Dict[str, float], f_ghz: float) -> str:
    """DI-4d framing 1: the class of smallest RCS at f among the plausible ones (p >= threat.p_min after
    normalisation), else among every class of non-zero probability (prudent: the look must detect the worst
    plausible case)."""
    tot = float(sum(probs.values()))
    if tot <= 0.0:
        raise ValueError("class_probs: empty or all zero")
    p_min = float(th.P.get("threat.p_min"))
    cands = [c for c, p in probs.items() if p / tot >= p_min] or [c for c, p in probs.items() if p > 0.0]
    unknown = [c for c in cands if c not in rm.TARGETS]
    if unknown:
        raise ValueError(f"class(es) {', '.join(unknown)} not in the target library ({', '.join(rm.TARGETS)})")
    return min(sorted(cands), key=lambda c: rm.TARGETS[c].rcs_at(f_ghz))


def direction(r_km) -> dict:
    """Ship-frame direction of a position: phi, eps (deg), range (km), owner face (-1 = none) and scan angle there."""
    r = np.asarray(r_km, float)
    d = float(np.linalg.norm(r))
    u = r / d
    own, w, _, _ = mo.face_of(u[0], u[1], u[2])
    face = int(own)
    return {"phi_deg": math.degrees(math.atan2(u[1], u[0])) % 360.0, "eps_deg": math.degrees(math.asin(u[2])),
            "range_km": d, "face": face,
            "theta_deg": math.degrees(math.acos(min(1.0, float(w)))) if face >= 0 else None}


TWS_MAX_LEVEL = int(th.P.get("tool.loop.track_tws_max_level"))


def in_volume(r_km, sec: dict) -> bool:
    """The position (ship frame, km) inside the volume (its angular shape in its frame, its range)."""
    import types
    r = np.asarray(r_km, float)
    n = float(np.linalg.norm(r))
    if not n > 0.0 or n > float(sec.get("range_km", math.inf)):
        return False
    d = r / n
    ns = types.SimpleNamespace(phi=np.array([math.degrees(math.atan2(d[1], d[0])) % 360.0]),
                               eps=np.array([math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))]))
    try:
        return bool(mo.Sphere._mask(ns, sec)[0])
    except (KeyError, ValueError, TypeError, IndexError):   # (audit 2 L8: a malformed volume only;
        return False                                              #  any other error is a bug, not a silent Ku)


def tws(t: dict, origin: dict, level: int) -> bool:
    """SK-F (user, 12 December 2026): the track is held in TWS by its volume's search, no Ku update: its level at most
    tool.loop.track_tws_max_level, its volume's revisit at most the level's period (B1), and inside its volume."""
    return (int(level) <= TWS_MAX_LEVEL
            and float(origin.get("rr_target_s", math.inf)) <= th.level_params(level).period_s + 1e-9
            and in_volume(t["r_km"], origin))


def tws_cost(t: dict, origin: dict, level: int) -> dict:
    """The cost row of a TWS track (track_cost's keys): nothing on the Ku timeline nor the energy (the search's looks
    hold it), mode "tws"."""
    d = direction(t["r_km"])
    return {"id": t["id"], "origin_volume": origin.get("id"), "level": int(level), "level_served": int(level),
            "score": th.score(track_view(t)).score, "face": d["face"], "theta_deg": d["theta_deg"],
            "range_km": d["range_km"], "sizing_class": sizing_class(t["class_probs"], trk.KU_REF_GHZ),
            "f_ku_ghz": None, "period_s": th.level_params(level).period_s, "e": 0.0, "tk": 0.0, "q_w": 0.0,
            "cost": 0.0, "reachable": True, "mode": "tws", "p_loss": None, "why": None}


def virtual_volume(t: dict, origin: dict, lp: th.LevelParams, f_ku: float) -> dict:
    """DI-4d framing 3: the origin volume's settings, its geometry replaced by a cap of the level's angular zone
    (radius at least the raster step) in the track's direction, its target by the track's sizing class, one bracket
    of one track at the level around the track's range."""
    dr = direction(t["r_km"])
    sec = {k: v for k, v in origin.items() if k not in _GEOMETRY_KEYS and k not in rm.SECTOR_TARGET_KEYS}
    sec.update(id=f"{origin.get('id', '?')}/{t['id']}", shape="cap", phi0_deg=dr["phi_deg"], eps0_deg=dr["eps_deg"],
               radius_deg=max(lp.angle_zone_deg / 2.0, mo.D_RES_DEG),
               target_type=sizing_class(t["class_probs"], f_ku))
    sec["tracking"] = [{"r_min_km": dr["range_km"], "r_max_km": dr["range_km"], "n_targets": 1.0,
                        "rr_s": lp.period_s, "angle_zone_deg": lp.angle_zone_deg, "range_acc_m": lp.range_acc_m,
                        "vr_acc_mps": lp.vr_acc_mps, "pd_update": lp.pd_update}]
    return sec


# ----------------------------------------------------------------------------- the cost of a track
def track_cost(t: dict, origin: dict, f_ku: float, p_avg_max_w: float, eps_min: float, eps_max: float,
               sky: Optional[dict] = None, level: Optional[int] = None, mission_global: Optional[dict] = None) -> dict:
    """Load of one track on its face, per second, as fractions of the face resources ("e" energy, "tk" Ku TX time,
    "q_w" heat), at its level's quality (level: the one given, else the track's, else that of its score), with
    "cost" = max(e, tk) (the cut-off of cms/threat.cut_reason). reachable False (cost inf) when no Ku look holds it
    (no face, beyond the Ku scan limit, range, jammer, clutter or accuracy)."""
    view = track_view(t)
    thr = th.score(view)
    if level is None:
        level = t.get("level")
    lev = th.level_of(thr.score, previous=None) if level is None else int(level)
    dr = direction(t["r_km"])
    out = {"id": t["id"], "origin_volume": origin.get("id"), "level": lev, "level_served": lev, "score": thr.score,
           "face": dr["face"], "theta_deg": dr["theta_deg"], "range_km": dr["range_km"],
           "sizing_class": sizing_class(t["class_probs"], f_ku), "f_ku_ghz": f_ku,
           "period_s": th.level_params(lev).period_s, "e": 0.0, "tk": 0.0, "q_w": 0.0, "cost": math.inf,
           "reachable": False, "mode": None, "p_loss": None, "why": None}
    if dr["face"] < 0 or dr["theta_deg"] > trk.BAND.scan_limit_deg(f_ku):
        out["why"] = "out of every face's Ku scan zone"
        return out
    # a level whose period and accuracies the filter cannot hold for the sizing class (its manoeuvres: the steady
    # state not feasible) is served at a higher level (6.4-DI, DI-4f [D]); SINC-d D6 (user, 10 December 2026, decision
    # 23 revisited): at the CHEAPEST level at or above it that the filter holds and a Ku look reaches (a level just
    # tenable is marginal and dear: 16 x the L9 cost measured at 200 km), never below the level asked
    best, why = None, None
    for lev_s in range(lev, th.n_levels()):
        x = _cost_at_level(t, origin, f_ku, p_avg_max_w, eps_min, eps_max, sky, lev_s, mission_global, dr)
        if x.get("why_level") == "infeasible":
            continue
        if not x["reachable"]:
            why = why or x["why"]
            continue
        if best is None or x["cost"] < best["cost"] * (1.0 - 1e-12):
            best = x
    if best is None:
        lp = th.level_params(th.n_levels() - 1)
        out.update(level_served=th.n_levels() - 1, period_s=lp.period_s,
                   why=why or "no Ku look holds the track at its level (range, jammer, clutter or accuracy)")
        return out
    out.update({k: v for k, v in best.items() if k not in ("why_level",)})
    return out


def _cost_at_level(t: dict, origin: dict, f_ku: float, p_avg_max_w: float, eps_min: float, eps_max: float,
                   sky: Optional[dict], lev_s: int, mission_global: Optional[dict], dr: dict) -> dict:
    """The exact cost of a track served at level lev_s (track_cost): "why_level" 'infeasible' when the filter cannot
    hold the level for the sizing class; else reachable / cost / e / tk / q_w / mode / p_loss / driver / why."""
    lp = th.level_params(lev_s)
    out = {"level_served": lev_s, "period_s": lp.period_s, "reachable": False, "cost": math.inf, "why": None}
    vsec = virtual_volume(t, origin, lp, f_ku)
    if mission_global:
        vsec = trk._with_mission_settings(vsec, mission_global)
    tgt = mo.sector_target(vsec)
    st = tm.TrackState(tgt, lp.period_s, dr["range_km"], lp.angle_zone_deg, lp.range_acc_m, lp.vr_acc_mps, f_ku,
                       0.0, pd_update=lp.pd_update, nav_axis_deg=vsec.get("_nav_axis_sigma_deg"))
    if not st.feasible:
        return dict(out, why_level="infeasible")
    sph = mo._sphere(eps_min, eps_max)
    m = sph.mask(vsec)
    if not m.any():
        return dict(out, why="direction outside the scan window (eps limits)")
    ku_sky, keep = mo.sector_sky(vsec, sph, m, f_ku, "Ku", sky)
    clut = trk._SectorClutter(vsec, sph, m, sky, f_ku, keep) if env.surfaces(sky) else None
    rad = vsec["radius_deg"]
    th_t = dr["theta_deg"]
    clutter = (lambda gr, r: clut({"theta_lo": max(0.0, th_t - rad), "theta": th_t + rad}, r)) if clut else None
    sll = mo.rx_sll_db(vsec)
    ctx = (p_avg_max_w, sll, ku_sky["t_sys_budget_k"] if ku_sky is not None else None, mo.range_min_km(vsec), f_ku,
           env.spj_density_w_hz(vsec, f_ku), trk.exclusions_ku(vsec), clutter)
    b = vsec["tracking"][0]
    gr = {"theta": th_t, "theta_lo": th_t, "pos": np.eye(4)[dr["face"]]}
    upd = trk._track_update(gr, tgt, st, b["r_max_km"], ctx)
    if upd is None:
        return dict(out, why="no Ku look holds the track at its level (range, jammer, clutter or accuracy)")
    deceptive = bool(vsec.get("jammer_deceptive")) and vsec.get("jammer_type") is not None
    mult = upd["mult"] * (1.0 + (tm.DECEPTION_VERIFY_RATE if deceptive else 0.0))
    e, tk, q = trk.look_cost(upd["look"], 1.0)
    out.update(e=e * mult / lp.period_s / p_avg_max_w, tk=tk * mult / lp.period_s, q_w=q * mult / lp.period_s,
               reachable=True, mode=upd["mode"], p_loss=upd["p_loss"], driver=upd["look"].get("driver"))
    out["cost"] = max(out["e"], out["tk"])
    return out
