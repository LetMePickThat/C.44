"""SINC S1 (real-time engine vs plan) and S5 (engine statistics), on TEST_MOON_KKV_ATTACK with its exact calculation at t_nav
(tools/sinc/exact_workfile.py; plan rebuilt and cached by sim.radar_run.prepare). Over T s (default 600: a whole
number of calibration intervals):
  A  transmit time share per face, band and class: the fast engine's scheduler against the plan's rho
     (radar.plan.scheduler._classes), judged per face at tool.sinc.face_tol_pct (classes below 1e-4 for information);
  S5 the engine's draws: (a) false alarms per face per second against the plan's mean (sum over the looks of the
     plan's false alarms per pointing; within tool.sinc.fa_tol_sigma of Poisson, else fa_tol_pct) and against the
     tracking budget's false_alarms_per_rr_face / revisit; (b) detection fraction of the true echoes against the
     mean Pd of their own SNR (noncentral chi-square of the look's samples and threshold; prob_tol_abs);
  C  tracks of a track file: a file written from the Truth geometry at t_nav (every object seen by a face, range,
     direction and range rate, its class; origin = the volume whose centre is nearest; a measurement input, never
     read by the radar as Truth), the exact slice (radar.track.exact_slice) with the plan, then the scheduler on the
     slice's result: the transmit share of each track class against its rho.
Results: results/S1.json and results/S5.json (with the report lines). Run from app/:
    python tools/sinc/s1_engine.py [T_s]"""
from __future__ import annotations

import copy
import math
import os
import sys
from collections import defaultdict

import numpy as np
from scipy import stats

from common import APP, TOL, Steps, gap_pct, load, save, state   # noqa: E402

from radar.track import exact_slice as xs  # noqa: E402
from radar.rf import frames  # noqa: E402
from radar.rf import radar_model as rm  # noqa: E402
from radar.plan import scheduler as sch  # noqa: E402
from radar.track import trackfile as tf  # noqa: E402
from radar.loop.fastengine import FastEngine            # noqa: E402
from radar.loop.fastsched import FastScheduler          # noqa: E402
from radar.loop.engine import tables_cache_path         # noqa: E402
from sim import radar_run as rr                   # noqa: E402

WORK = os.path.join(APP, "scenarios", "TEST_MOON_KKV_ATTACK.json")
RHO_MIN = 1e-4


def class_rows(events, sched, mission, res, T):
    got = defaultdict(float)
    for e in events:
        got[(e.face, e.band, e.label)] += e.duration_s / T
    scans = {sid: v[0] for sid, v in sched.scans.items()}
    rows = []
    for k in range(4):
        cl = sch._classes(k, mission, res, scans)
        for b in ("S", "Ku"):
            for c in cl[b]:
                if c.rho <= 0:
                    continue
                g = got.get((k, b, c.label), 0.0)
                gp = gap_pct(g, c.rho, 0.0)
                rows.append({"face": k + 1, "band": b, "class": c.label, "kind": c.kind, "rho": c.rho, "engine": g,
                             "gap_pct": gp, "state": state(gp, TOL["face_tol_pct"]) if c.rho >= RHO_MIN else "info"})
    return rows


def part_a_s5(setup, T: float, steps: Steps):
    steps("A + S5: fast engine headless over T")
    eng = FastEngine(setup.inputs, setup.mission, seed=1, tables_path=tables_cache_path(setup.plan_cache))
    res = setup.inputs.plan["result"]
    sched = eng.sched
    st = eng.advance(T)
    rows = class_rows(st.events, sched, eng.mission, res, T)
    # S5 (a) false alarms per face
    fa_n = defaultdict(int)
    for dt in st.detections:
        if dt.echo_index < 0:
            fa_n[dt.face] += 1
    fa_mean = defaultdict(float)
    faces = np.asarray(st.ev["face"])[st.lk_e] if st.n_looks else np.zeros(0, int)
    for p, k in zip(st.lk_p.tolist(), faces.tolist()):
        fa_mean[int(k)] += float(eng.p_fa[p])
    budget = defaultdict(float)
    for t in (res.get("tracking") or {}).get("sectors", []):
        sec = next((s for s in res["sectors"] if s["id"] == t["id"]), {})
        rr_s = float(sec.get("rr_est_mission_s") or sec.get("rr_target_s") or 0.0)
        for k, v in enumerate(t.get("false_alarms_per_rr_face", [0.0] * 4)):
            if rr_s > 0:
                budget[k] += float(v) / rr_s * T
    fa_rows = []
    for k in range(4):
        n, mu = fa_n[k], fa_mean[k]
        sig = (n - mu) / math.sqrt(mu) if mu > 0 else None
        gp = gap_pct(n, mu, 0.0)
        ok = (sig is not None and abs(sig) <= TOL["fa_tol_sigma"]) or (gp is not None and abs(gp) <= TOL["fa_tol_pct"])
        fa_rows.append({"face": k + 1, "count": n, "mean_of_draws": mu, "sigma": sig, "gap_pct": gp,
                        "budget_mean": budget[k], "budget_gap_pct": gap_pct(mu, budget[k], 0.0),
                        "state": "n/a" if mu <= 0 and n == 0 else ("OK" if ok else "OUT")})
    # S5 (b) detection of the true echoes against the Pd of their SNR
    look_j = {int(i): j for j, i in enumerate(st.lk_id.tolist())}
    det = {(dt.look_id, dt.echo_index) for dt in st.detections if dt.echo_index >= 0}
    pd_sum, n_e, n_d = 0.0, 0, 0
    per_echo_idx = defaultdict(int)
    for e in st.echoes:
        idx = per_echo_idx[e.look_id]
        per_echo_idx[e.look_id] += 1
        j = look_j.get(int(e.look_id))
        if j is None or e.snr_db is None:
            continue
        from radar.loop.schedule import parse_plan_ref
        sid, i = parse_plan_ref(sched.p_ref[int(st.lk_p[j])])
        tb_ = eng.tables.sectors.get(sid)
        if tb_ is None or not tb_.valid[i]:
            continue
        n_s, thr = int(tb_.n_samples[i]), float(tb_.threshold[i])
        lam = 10.0 ** (float(e.snr_db) / 10.0)
        pd_sum += float(stats.ncx2.sf(2.0 * thr, 2 * n_s, max(2.0 * lam, 1e-300)))
        n_e += 1
        n_d += (int(e.look_id), idx) in det
    pd_row = {"echoes": n_e, "detected": n_d, "fraction": n_d / n_e if n_e else None,
              "mean_pd_of_snr": pd_sum / n_e if n_e else None}
    if n_e:
        diff = pd_row["fraction"] - pd_row["mean_pd_of_snr"]
        se = math.sqrt(max(pd_row["mean_pd_of_snr"] * (1 - pd_row["mean_pd_of_snr"]), 1e-12) / n_e)
        pd_row.update(diff=diff, se=se, state="OK" if abs(diff) <= TOL["prob_tol_abs"] else "OUT")
    return rows, fa_rows, pd_row, eng


def truth_track_file(setup, t_s: float) -> dict:
    g = setup.oracle.g
    i = int(np.argmin(np.abs(np.asarray(g.t_s) - t_s)))
    resolved, _ = frames.resolve(copy.deepcopy(setup.mission))
    cent = []
    for s in resolved["sectors"]:
        if s.get("shape") == "cap":
            p, e = math.radians(float(s["phi0_deg"])), math.radians(float(s["eps0_deg"]))
        else:
            a, b = float(s["phi_min_deg"]), float(s["phi_max_deg"])
            p = math.radians((a + ((b - a) % 360.0 or 360.0) / 2.0) % 360.0)
            e = math.radians((float(s["eps_min_deg"]) + float(s["eps_max_deg"])) / 2.0)
        cent.append((s["id"], np.array([math.cos(e) * math.cos(p), math.cos(e) * math.sin(p), math.sin(e)])))
    tracks = []
    for j, oid in enumerate(g.ids):
        if not bool(g.exists[i, j]) or int(g.face[i, j]) < 0 or int(g.occulted_by[i, j]) >= 0:
            continue
        u = np.asarray(g.dir_ship[i, j], float)
        r = float(g.range_km[i, j])
        if not np.isfinite(r) or not np.all(np.isfinite(u)):
            continue
        cls = g.classes[j] if g.classes[j] in rm.TARGETS else "KKV"
        origin = max(cent, key=lambda c: float(c[1] @ u))[0]
        vr = float(g.range_rate_mps[i, j]) / 1000.0
        tracks.append({"id": str(oid), "origin_volume": origin, "r_km": (r * u).tolist(), "v_kmps": (vr * u).tolist(),
                       "class_probs": {cls: 1.0}})
    return {"format": tf.FORMAT, "t_s": float(g.t_s[i]), "tracks": tracks}


def part_c(setup, T: float, steps: Steps, t_s=None):
    t_nav = float(setup.inputs.meta["t_nav_s"]) if t_s is None else float(t_s)
    doc = truth_track_file(setup, t_nav)
    steps(f"C: exact slice at t = {doc['t_s']:g} s with {len(doc['tracks'])} tracks from the Truth geometry")
    plan_res = setup.inputs.plan["result"]
    out = xs.exact_slice(copy.deepcopy(setup.mission), doc, plan=plan_res, workers=4)
    res2 = out["result"]
    steps("C: scheduler on the slice's result over T")
    m2 = sch.mission_for_replay(copy.deepcopy(setup.mission), res2)
    fs = FastScheduler(m2, res2, seed=1)
    ev = fs.advance(T)
    events = fs.events_as_objects(ev) if isinstance(ev, dict) else ev
    rows = [r for r in class_rows(events, fs, m2, res2, T) if r["class"].startswith("track ")]
    adm = [{k: a.get(k) for k in ("id", "admitted", "reason")} for a in out["admission"]]
    return {"t_s": doc["t_s"], "n_tracks": len(doc["tracks"]), "admission": adm, "rows": rows,
            "tracks": [{k: t.get(k) for k in ("id", "face", "level", "level_served", "kept", "cut_reason", "tk",
                                               "period_s", "reachable")} for t in out["tracks"]],
            "verdict_state": out["verdict"].get("state")}


def lines_s1(d: dict) -> list:
    out = ["Engine (radar/loop/fastengine scheduler) against the plan's rho on TEST_MOON_KKV_ATTACK over "
           f"{d['T_s']:g} s; judged per class at +/-{TOL['face_tol_pct']:g} % when rho >= {RHO_MIN:g}.", "",
           "| Face | Band | Class | plan rho | engine | gap | state |", "|---|---|---|---|---|---|---|"]
    for r in d["A"]:
        out.append(f"| F{r['face']} | {r['band']} | {r['class']} | {r['rho']:.5f} | {r['engine']:.5f} | "
                   + ("n/a" if r["gap_pct"] is None else f"{r['gap_pct']:+.1f} %") + f" | {r['state']} |")
    for key in [k for k in d if k == "C" or k.startswith("C_")]:
      c = d[key]
      if c:
        out += ["", f"Tracks of a track file (Truth geometry at t = {c['t_s']:g} s, {c['n_tracks']} tracks; slice verdict "
                f"{c['verdict_state']}): admitted {sum(a['admitted'] for a in c['admission'])}, track classes in the "
                f"scheduler {len(c['rows'])}.", "", "| Face | Track class | rho | engine | gap | state |",
                "|---|---|---|---|---|---|"]
        for r in c["rows"]:
            out.append(f"| F{r['face']} | {r['class']} | {r['rho']:.2e} | {r['engine']:.2e} | "
                       + ("n/a" if r["gap_pct"] is None else f"{r['gap_pct']:+.1f} %") + f" | {r['state']} |")
    return out


def main(argv: list) -> int:
    T = float(argv[1]) if len(argv) > 1 else 600.0
    steps = Steps("S1", total=4)
    steps("prepare TEST_MOON_KKV_ATTACK (plan cache, Truth journal)")
    setup = rr.prepare(WORK)
    d1, d5 = load("S1"), load("S5")
    if "A" not in d1:
        rows, fa_rows, pd_row, _ = part_a_s5(setup, T, steps)
        d1.update(T_s=T, A=rows)
        outs = [("S1", f"F{r['face']} {r['band']} {r['class']}", f"{r['gap_pct']:+.1f} %", "engine vs plan rho")
                for r in rows if r["state"] == "OUT"]
        d1["_outs"], d1["_report_lines"] = outs, lines_s1(d1)
        save("S1", d1)
        d5 = {"T_s": T, "false_alarms": fa_rows, "pd": pd_row}
        l5 = [f"TEST_MOON_KKV_ATTACK over {T:g} s, seed 1. False alarms per face: the engine's count against the mean of its own "
              "draws (the plan's false alarms per pointing x looks) and against the tracking budget's "
              "false_alarms_per_rr_face / revisit.", "", "| Face | count | mean of the draws | sigma | budget mean | "
              "draws vs budget | state |", "|---|---|---|---|---|---|---|"]
        for r in fa_rows:
            l5.append(f"| F{r['face']} | {r['count']} | {r['mean_of_draws']:.1f} | "
                      + ("n/a" if r["sigma"] is None else f"{r['sigma']:+.2f}") + f" | {r['budget_mean']:.1f} | "
                      + ("n/a" if r["budget_gap_pct"] is None else f"{r['budget_gap_pct']:+.1f} %") + f" | {r['state']} |")
        p = pd_row
        l5 += ["", f"True echoes: {p['echoes']}, detected {p['detected']} (fraction "
               + ("n/a" if p["fraction"] is None else f"{p['fraction']:.4f}") + "), mean Pd of their SNR "
               + ("n/a" if p["mean_pd_of_snr"] is None else f"{p['mean_pd_of_snr']:.4f}")
               + (f", difference {p['diff']:+.4f} (standard error {p['se']:.4f}), {p['state']}" if "diff" in p else "")
               + ". Eclipsed echoes count as not detected in the fraction (a small bias down).",
               "", "Not compared yet: cumulative Pd and confirmation probability (the engine's confirmation and "
               "tracking chain comes with R3)."]
        o5 = [("S5", f"F{r['face']} false alarms", f"{r['count']} vs {r['mean_of_draws']:.1f}", "")
              for r in fa_rows if r["state"] == "OUT"]
        if p.get("state") == "OUT":
            o5.append(("S5", "Pd of the true echoes", f"{p['diff']:+.4f}", f"tolerance {TOL['prob_tol_abs']:g}"))
        d5["_outs"], d5["_report_lines"] = o5, l5
        save("S5", d5)
    if "C" not in d1:
        d1["C"] = part_c(setup, T, steps)
        d1["_outs"] = list(d1.get("_outs", [])) + [
            ("S1", f"F{r['face']} {r['class']}", f"{r['gap_pct']:+.1f} %", "track of the file: engine vs rho")
            for r in d1["C"]["rows"] if r["state"] == "OUT"]
        d1["_report_lines"] = lines_s1(d1)
        save("S1", d1)
    for t_x in EXTRA_T:                      # the other instants of the engagement, with the plan of t_nav held
        key = f"C_{t_x:g}"                   # (A2: as the MVP plays it)
        if key not in d1:
            d1[key] = part_c(setup, T, steps, t_s=t_x)
            d1["_outs"] = list(d1.get("_outs", [])) + [
                ("S1", f"t {t_x:g} s F{r['face']} {r['class']}", f"{r['gap_pct']:+.1f} %", "track of the file: engine vs rho")
                for r in d1[key]["rows"] if r["state"] == "OUT"]
            d1["_report_lines"] = lines_s1(d1)
            save("S1", d1)
    steps("done")
    return 0


EXTRA_T = (430.0, 520.0)     # TEST_MOON_KKV_ATTACK: the KKVs in flight from 234 s to 530 s, t_nav 330 s (mid, end)

if __name__ == "__main__":
    sys.exit(main(sys.argv))
