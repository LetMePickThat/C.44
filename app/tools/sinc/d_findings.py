"""SINC-d: measurements behind the findings D1-D7 (Sincerisation_specification.md section 7). One sub-command per
finding, each result saved in tools/sinc/results/D<n>.json as soon as a case is done (rerun the same command to
resume). Test values only: the gaps measure a model's fidelity against the exact calculation, never the radar.

  python tools/sinc/d_findings.py d1 [mission ...]
      D1: per search volume, the energy per refresh of the exact plan (frozen snapshot, V6.54.0) against the volume's
      instant profile (radar/estimate/cost_profile.compute_instant, what the fast estimate prices) computed plain and with the
      exact run's step 5.2 coupling keys (radar/plan/optimizer._couplings: the eclipse of the common S slots, the Ku energy
      of confirming a false alarm). Shows whether the coupling pass explains the raw estimate's gap.

  python tools/sinc/d_findings.py d45 [workers]
      D4 / D5: every S3 track out of tolerance (or reachable by one model only), its exact cost with each environment
      term dropped in turn (sky noise, self-protection jammer, spectrum exclusions, clutter): which term the fast
      cost misses.
"""
from __future__ import annotations

import os
import sys

from common import APP, Steps, gap_pct, load, save   # noqa: E402

sys.path.insert(0, os.path.join(APP, "tests"))

D1_DEFAULT = ["mission_veille500", "mission_synthetic_mix", "mission_frames", "mission_environment",
              "mission_redundancy_demo", "mission_example"]


def d1(names: list) -> int:
    import numpy as np
    import testbench as tb
    from radar.estimate import cost_profile as cp
    from radar.rf import frames
    from infra import mission as md
    from radar.plan import optimizer as mo
    done = load("D1")
    steps = Steps("D1", total=len(names))
    for name in names:
        if name in done:
            print(f"{name}: already measured (results/D1.json)", flush=True)
            continue
        steps(f"{name}: instant profiles plain / coupled")
        mission = md.load_mission(os.path.join(tb.MISSIONS_DIR, name + ".json"))
        res = tb.load_snapshot(name)["run"]
        keys = mo._couplings(mission, res)
        resolved, _ = frames.resolve(mission)
        g = {**md.GLOBAL_DEFAULTS, **resolved["global"]}
        e0, e1 = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
        by_id = {s["id"]: s for s in res["sectors"]}
        rows = []
        for sec in resolved["sectors"]:
            ex = by_id.get(sec["id"])
            if ex is None or ex.get("status") != "OK":
                continue
            f = float(ex["frequency"]["freq_ghz"])
            exf = ex.get("_faces_planned") or ex["faces"]
            e_ex = sum(float((exf.get(str(k)) or {}).get("energy_J_per_refresh", 0.0)) for k in range(4))
            row = {"volume": sec["id"], "coupling": keys.get(sec["id"], {}), "exact_J": e_ex}
            for tag, s in (("plain", sec), ("coupled", dict(sec, **keys.get(sec["id"], {})))):
                inst = cp.compute_instant(s, g.get("sky"), e0, e1, f)
                if inst.get("status") != "OK":
                    row[tag] = {"status": inst.get("status")}
                    continue
                e = float((np.asarray(inst["pos"], float) * np.asarray(inst["e"], float)).sum())
                row[tag] = {"J": e, "gap_pct": gap_pct(e, e_ex, 1e-9)}
            rows.append(row)
            print(f"  {sec['id']}: exact {e_ex:.4g} J, plain {row['plain'].get('gap_pct')}, "
                  f"coupled {row['coupled'].get('gap_pct')} %  {row['coupling']}", flush=True)
        done[name] = {"volumes": rows}
        save("D1", done)
    steps("done")
    return 0


def _track_cost_terms(t: dict, origin: dict, f_ku: float, pw: float, eps_min: float, eps_max: float, sky, level: int,
                      g: dict, drop: tuple) -> dict:
    """trackfile.track_cost with some of its environment terms dropped (drop: 'sky' cold T_sys, 'spj' no jammer
    density, 'excl' no spectrum exclusions, 'clutter' none, 'decept' no verification rate): which term makes the gap
    of the fast cost. Same code path as the exact otherwise (kept in step with radar/track/trackfile.track_cost)."""
    import math
    import numpy as np
    from radar.rf import environment as env
    from radar.plan import optimizer as mo
    from cms import threat as th
    from radar.track import tracking as trk, trackfile as tf
    from radar.track import trackmodel as tm
    dr = tf.direction(t["r_km"])
    if dr["face"] < 0 or dr["theta_deg"] > trk.BAND.scan_limit_deg(f_ku):
        return {"reachable": False, "cost": None}
    lev_s = int(level)
    while True:
        lp = th.level_params(lev_s)
        vsec = trk._with_mission_settings(tf.virtual_volume(t, origin, lp, f_ku), g)
        tgt = mo.sector_target(vsec)
        st = tm.TrackState(tgt, lp.period_s, dr["range_km"], lp.angle_zone_deg, lp.range_acc_m, lp.vr_acc_mps, f_ku,
                           0.0, pd_update=lp.pd_update, nav_axis_deg=vsec.get("_nav_axis_sigma_deg"))
        if st.feasible or lev_s >= th.n_levels() - 1:
            break
        lev_s += 1
    sph = mo._sphere(eps_min, eps_max)
    m = sph.mask(vsec)
    if not m.any():
        return {"reachable": False, "cost": None}
    ku_sky, keep = mo.sector_sky(vsec, sph, m, f_ku, "Ku", sky)
    clut = trk._SectorClutter(vsec, sph, m, sky, f_ku, keep) if (env.surfaces(sky) and "clutter" not in drop) else None
    rad, th_t = vsec["radius_deg"], dr["theta_deg"]
    clutter = (lambda gr, r: clut({"theta_lo": max(0.0, th_t - rad), "theta": th_t + rad}, r)) if clut else None
    t_ku = None if ("sky" in drop or ku_sky is None) else ku_sky["t_sys_budget_k"]
    ctx = (pw, mo.rx_sll_db(vsec), t_ku, mo.range_min_km(vsec), f_ku,
           None if "spj" in drop else env.spj_density_w_hz(vsec, f_ku),
           () if "excl" in drop else trk.exclusions_ku(vsec), clutter)
    gr = {"theta": th_t, "theta_lo": th_t, "pos": np.eye(4)[dr["face"]]}
    upd = trk._track_update(gr, tgt, st, vsec["tracking"][0]["r_max_km"], ctx) if st.feasible else None
    if upd is None:
        return {"reachable": False, "cost": None, "t_sys_k": t_ku}
    dec = bool(vsec.get("jammer_deceptive")) and vsec.get("jammer_type") is not None and "decept" not in drop
    mult = upd["mult"] * (1.0 + (tm.DECEPTION_VERIFY_RATE if dec else 0.0))
    e, tk, _q = trk.look_cost(upd["look"], 1.0)
    e, tk = e * mult / lp.period_s / pw, tk * mult / lp.period_s
    return {"reachable": True, "cost": max(e, tk), "t_sys_k": t_ku}


D45_DROPS = (("all", ()), ("no_sky", ("sky",)), ("no_spj", ("spj", "decept")), ("no_excl", ("excl",)),
             ("no_clutter", ("clutter",)), ("none", ("sky", "spj", "decept", "excl", "clutter")))


def d45(workers: int) -> int:
    """D4 / D5: for every S3 track out of tolerance or whose reachability disagrees, the exact cost with each
    environment term dropped in turn (D45_DROPS); 'none' (every term dropped) should give the fast cost back up to
    its memo grid (+0 .. +8 %)."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    s3 = load("S3")
    done = load("D45")
    todo = [c for k, c in s3.items() if k not in done and "error" not in c
            and (c.get("state") == "OUT" or not c.get("reach_agree", True))]
    steps = Steps("D45", total=len(todo))
    with ProcessPoolExecutor(workers) as ex:
        futs = {ex.submit(_d45_case, c): c for c in todo}
        for i, fu in enumerate(as_completed(futs)):
            c = futs[fu]
            try:
                done[c["key"]] = fu.result()
            except Exception as exc:                   # noqa: BLE001 -- recorded, the others go on
                done[c["key"]] = {"error": f"{type(exc).__name__}: {exc}"}
            steps(c["key"])
            if i % 10 == 9:
                save("D45", done)
    save("D45", done)
    steps("done")
    return 0


def _d45_case(c: dict) -> dict:
    import math
    from radar.rf import frames, radar_model as rm
    from infra import mission as md
    from radar.track import tracking as trk
    m = md.load_mission(os.path.join(APP, "tests", "missions", c["mission"]))
    r, _ = frames.resolve(m)
    g = {**md.GLOBAL_DEFAULTS, **r["global"]}
    origin = trk._with_mission_settings(next(s for s in r["sectors"] if s["id"] == c["volume"]), g)
    p, e = math.radians(c["phi"]), math.radians(c["eps"])
    u = (math.cos(e) * math.cos(p), math.cos(e) * math.sin(p), math.sin(e))
    t = {"id": c["key"], "origin_volume": c["volume"], "r_km": [c["r_km"] * x for x in u],
         "v_kmps": [-5.0 * x for x in u], "class_probs": {c["cls"]: 1.0}, "identity": "unknown"}
    pw = rm.face_elec_avail_w(float(g["face_elec_mw"]))
    out = {"mission": c["mission"], "volume": c["volume"], "level": c["level"], "face": c.get("face"),
           "fast_cost": c.get("fast_cost"), "exact_cost": c.get("exact_cost")}
    for tag, drop in D45_DROPS:
        x = _track_cost_terms(t, origin, trk.KU_REF_GHZ, pw, float(g["eps_min_deg"]), float(g["eps_max_deg"]),
                              g.get("sky"), c["level"], g, drop)
        out[tag] = x["cost"]
        out[tag + "_t_sys_k"] = x.get("t_sys_k")
    return out


D6_RANGES = (100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500)


def d6() -> int:
    """D6: mission_example S02 (KKV class, cap 15 deg), the track at the volume's centre, ranges 100-500 km, levels
    L0 / L6 / L9: the exact cost (trackfile.track_cost) against the fast cost as coded (filter state shared on a range
    rounded UP by TRACK_STATE_RANGE_STEP) and with the state at the track's own range (step ~1): does the state's
    rounding make the fast cost miss the short-range rise? Also the update mode (single look / cluster)."""
    import math
    from radar.estimate import cost_estimate as ce
    from radar.rf import frames, radar_model as rm
    from infra import mission as md
    from radar.track import tracking as trk, trackfile as tf
    m = md.load_mission(os.path.join(APP, "tests", "missions", "mission_example.json"))
    r, _ = frames.resolve(m)
    g = {**md.GLOBAL_DEFAULTS, **r["global"]}
    origin = trk._with_mission_settings(next(s for s in r["sectors"] if s["id"] == "S02"), g)
    pw = rm.face_elec_avail_w(float(g["face_elec_mw"]))
    p, e = math.radians(float(origin["phi0_deg"])), math.radians(float(origin["eps0_deg"]))
    u = (math.cos(e) * math.cos(p), math.cos(e) * math.sin(p), math.sin(e))
    res_name = os.environ.get("SINC_D6_NAME", "D6")
    done = load(res_name)
    steps = Steps(res_name, total=len(D6_RANGES) * 3)
    step0 = ce.TRACK_STATE_RANGE_STEP
    for lev in (0, 6, 9):
        for rk in D6_RANGES:
            key = f"S02|L{lev}|{rk}"
            if key in done:
                continue
            steps(key)
            t = {"id": key, "origin_volume": "S02", "r_km": [rk * x for x in u], "v_kmps": [-5.0 * x for x in u],
                 "class_probs": {"KKV": 1.0}, "identity": "unknown"}
            x = tf.track_cost(t, origin, trk.KU_REF_GHZ, pw, float(g["eps_min_deg"]), float(g["eps_max_deg"]),
                              g.get("sky"), level=lev, mission_global=g)
            row = {"range_km": rk, "level": lev, "exact": x["cost"] if x["reachable"] else None,
                   "exact_mode": x.get("mode"), "exact_level_served": x.get("level_served")}
            for tag, stp in (("fast", step0), ("fast_state_exact_range", 1.000001)):
                ce.TRACK_STATE_RANGE_STEP = stp
                ce._TRACK_TABLE.clear()
                ce._TRACK_STATES.clear()
                f = ce.fast_track_cost(t, origin, lev, pw, sky=g.get("sky"), eps_min=float(g["eps_min_deg"]),
                                       eps_max=float(g["eps_max_deg"]), mission_global=g)
                row[tag] = f["cost"] if f["reachable"] else None
                row[tag + "_gap_pct"] = gap_pct(row[tag], row["exact"], 0.0)
            ce.TRACK_STATE_RANGE_STEP = step0
            done[key] = row
            save(res_name, done)
            print(f"  {key}: exact {row['exact']:.3g} ({row['exact_mode']}, L{row['exact_level_served']}), fast "
                  f"{row['fast_gap_pct']:+.1f} %, state at own range {row['fast_state_exact_range_gap_pct']:+.1f} %",
                  flush=True)
    steps("done")
    return 0


def main(argv: list) -> int:
    if len(argv) >= 2 and argv[1] == "d6":
        return d6()
    if len(argv) < 2 or argv[1] not in ("d1", "d45"):
        print(__doc__)
        return 2
    if argv[1] == "d1":
        return d1(argv[2:] or D1_DEFAULT)
    if argv[1] == "d45":
        return d45(int(argv[2]) if len(argv) > 2 else 6)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
