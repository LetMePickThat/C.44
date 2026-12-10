"""SINC S3: the fast cost of one track (cost_estimate.fast_track_cost: the exact update under a cold sky on a memo
grid rounded up) against its exact cost (trackfile.track_cost: the track's virtual volume with the origin volume's
settings, sky noise, clutter, jammers), on test tracks written here (never Truth, never a reference): for each origin
volume of three test missions (mission_example: cold sky; mission_sky_demo: Sun, Earth, Moon; mission_environment:
Earth clutter, self-protection jammer, jammed volume), four directions (the volume's centre = inside; +25, +90 and
+180 deg of azimuth = outside, the last ones on other faces), three ranges (0.2, 0.6, 1.0 x min(range, DI radius)),
three levels (L0, L6, L9), a closing track at 5 km/s of the volume's target class. Judged per track against
tool.sinc.track_tol_pct and per face (sum) against track_face_tol_pct. Each case saved as soon as it is done
(results/S3.json: resumes). Run from app/: python tools/sinc/s3_track_cost.py [workers] [result name, default S3]"""
from __future__ import annotations

import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from common import APP, TOL, Steps, gap_pct, load, save, state   # noqa: E402

from core import cost_estimate as ce                         # noqa: E402
from core import frames                                      # noqa: E402
from core import mission as md                               # noqa: E402
from core import radar_model as rm                           # noqa: E402
from core import threat as th                                # noqa: E402
from core import tracking as trk                             # noqa: E402
from core import trackfile as tf                             # noqa: E402

MISSIONS = ("mission_example.json", "mission_sky_demo.json", "mission_environment.json")
D_AZ = (0.0, 25.0, 90.0, 180.0)
R_FRAC = (0.2, 0.6, 1.0)
LEVELS = (0, 6, 9)
V_KMPS = 5.0


def _centre(s: dict) -> tuple:
    if s.get("shape") == "cap":
        return float(s["phi0_deg"]), float(s["eps0_deg"])
    a, b = float(s["phi_min_deg"]), float(s["phi_max_deg"])
    w = (b - a) % 360.0 or 360.0
    return (a + w / 2.0) % 360.0, (float(s["eps_min_deg"]) + float(s["eps_max_deg"])) / 2.0


def _mission(name: str):
    m = md.load_mission(os.path.join(APP, "tests", "missions", name))
    r, _ = frames.resolve(m)
    g = {**md.GLOBAL_DEFAULTS, **r["global"]}
    return r, g


def cases() -> list:
    out = []
    for name in MISSIONS:
        r, _g = _mission(name)
        for s in r["sectors"]:
            phi0, eps0 = _centre(s)
            cls = s.get("target_type") or "KKV"
            r_top = min(float(s["range_km"]), th.di_radius_km(None))
            for da in D_AZ:
                for fr in R_FRAC:
                    for lev in LEVELS:
                        out.append({"key": f"{name}|{s['id']}|az+{da:g}|r{fr:g}|L{lev}", "mission": name,
                                    "volume": s["id"], "phi": (phi0 + da) % 360.0, "eps": eps0,
                                    "r_km": fr * r_top, "level": lev, "cls": cls, "inside": da == 0.0})
    return out


def run_case(c: dict) -> dict:
    r, g = _mission(c["mission"])
    origin = trk._with_mission_settings(next(s for s in r["sectors"] if s["id"] == c["volume"]), g)
    p, e = math.radians(c["phi"]), math.radians(c["eps"])
    u = (math.cos(e) * math.cos(p), math.cos(e) * math.sin(p), math.sin(e))
    t = {"id": c["key"], "origin_volume": c["volume"], "r_km": [c["r_km"] * x for x in u],
         "v_kmps": [-V_KMPS * x for x in u], "class_probs": {c["cls"]: 1.0}, "identity": "unknown"}
    pw = rm.face_elec_avail_w(float(g["face_elec_mw"]))
    x = tf.track_cost(t, origin, trk.KU_REF_GHZ, pw, float(g["eps_min_deg"]), float(g["eps_max_deg"]), g.get("sky"),
                      level=c["level"], mission_global=g)
    f = ce.fast_track_cost(t, origin, c["level"], pw, sky=g.get("sky"), eps_min=float(g["eps_min_deg"]),
                           eps_max=float(g["eps_max_deg"]), mission_global=g)
    xe, fe = (x["cost"] if x["reachable"] else None), (f["cost"] if f["reachable"] else None)
    gap = gap_pct(fe, xe, 0.0) if (xe is not None and fe is not None) else None
    return {**c, "face": x.get("face"), "theta_deg": x.get("theta_deg"), "exact_reachable": bool(x["reachable"]),
            "fast_reachable": bool(f["reachable"]), "exact_cost": xe, "fast_cost": fe, "exact_e": x.get("e"),
            "exact_tk": x.get("tk"), "fast_e": f.get("e"), "fast_tk": f.get("tk"),
            "exact_level_served": x.get("level_served"), "fast_level_served": f.get("level_served"),
            "exact_why": x.get("why"), "gap_pct": gap, "state": state(gap, TOL["track_tol_pct"]),
            "reach_agree": bool(x["reachable"]) == bool(f["reachable"])}


def main(argv: list) -> int:
    workers = int(argv[1]) if len(argv) > 1 else 6
    name = argv[2] if len(argv) > 2 else "S3"
    done = load(name)
    todo = [c for c in cases() if c["key"] not in done]
    steps = Steps(name, total=len(todo))
    print(f"S3: {len(done)} cases already measured, {len(todo)} to do, {workers} workers", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        futs = {ex.submit(run_case, c): c for c in todo}
        for i, fu in enumerate(as_completed(futs)):
            c = futs[fu]
            try:
                done[c["key"]] = fu.result()
            except Exception as exc:                   # noqa: BLE001 -- recorded, the others go on
                done[c["key"]] = {**c, "error": f"{type(exc).__name__}: {exc}"}
            g = done[c["key"]].get("gap_pct")
            steps(f"{c['key']}: " + ("error" if "error" in done[c["key"]] else
                                     ("gap n/a" if g is None else f"gap {g:+.1f} %")))
            if i % 10 == 9 or i == len(todo) - 1:
                save(name, done)
    save(name, done)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
