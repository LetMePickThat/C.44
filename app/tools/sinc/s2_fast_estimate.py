"""SINC S2: the fast estimate (cost_estimate.live_allocation, as the live views compute it: cost profiles computed
here, "wait") against the exact calculation, per face (energy drawn, S time, Ku time) and per volume (revisit
served), on the test missions whose exact run is frozen in tests/snapshots (V6.54.0: no new exact calculation).
Two variants: B raw (realloc NONE, no calibration: a mission never computed exactly) judged against
tool.sinc.face_tol_pct, and C recalibrated (the calibration measured on this exact run, as after an exact
calculation of the same instant) for information. Each mission saved as soon as it is done (results/S2.json:
resumes after a crash). Run from app/: python tools/sinc/s2_fast_estimate.py [mission ... | path of a work file with its exact kept]"""
from __future__ import annotations

import os
import sys

from common import APP, TOL, Steps, gap_pct, load, save, state   # noqa: E402

sys.path.insert(0, os.path.join(APP, "tests"))
import testbench as tb                                       # noqa: E402
from core import calibration, frames, margin                 # noqa: E402
from core import cost_estimate as ce                         # noqa: E402
from core import geometry as geo                             # noqa: E402
from core import mission as md                               # noqa: E402
from core.params import P                                    # noqa: E402

E_FLOOR_MW = 1e-3          # faces below 1 kW: no meaningful ratio
T_FLOOR = 1e-5             # time shares below 1e-5: idem


def faces_exact(res: dict) -> list:
    _s, u = margin.utilisation(res)
    return [{"energy_MW": float(res["power_allocation"]["faces"][str(k)]["need_MW"]), "S_time": float(u[k]["S time"]),
             "Ku_time": float(u[k]["Ku time"])} for k in range(4)]


def faces_est(alloc: dict) -> list:
    return [{"energy_MW": float(alloc["faces"][str(k)]["energy"]) / 1e6, "S_time": float(alloc["faces"][str(k)]["S time"]),
             "Ku_time": float(alloc["faces"][str(k)]["Ku time"])} for k in range(4)]


def compare(est: list, ex: list, saturated: bool = False) -> list:
    """Per face and quantity: the gap, judged against face_tol_pct AND the absolute floor face_abs_floor (a share of
    the face resource: the reference power for the energy, the time for S and Ku; SINC-d D1); a saturated mission
    (SINC-d D3) is judged by its verdict (judge_verdict), its face figures given for information."""
    from core import radar_model as rm
    ref = {"energy_MW": float(rm.FACE_ELEC_POWER_MW), "S_time": 1.0, "Ku_time": 1.0}
    rows = []
    for k in range(4):
        for q, fl in (("energy_MW", E_FLOOR_MW), ("S_time", T_FLOOR), ("Ku_time", T_FLOOR)):
            g = gap_pct(est[k][q], ex[k][q], fl)
            st = state(g, TOL["face_tol_pct"])
            if st == "OUT" and abs(est[k][q] - ex[k][q]) <= TOL["face_abs_floor"] * ref[q]:
                st = "OK (floor)"
            if saturated and st != "n/a":
                st = "info"
            rows.append({"face": k + 1, "quantity": q, "estimate": est[k][q], "exact": ex[k][q], "gap_pct": g,
                         "state": st})
    return rows


def judge_verdict(alloc: dict, res: dict) -> dict:
    """SINC-d D3: a saturated mission (the estimate's status or the exact verdict not OK): the two agree when both say
    the mission is not served as asked (estimate DEGRADED / NOT_TENABLE, exact ALERT / NOK) or both OK."""
    e_st = str(alloc.get("status"))
    x_st = str((res.get("verdict") or {}).get("state"))
    agree = (e_st == "OK") == (x_st == "OK")
    return {"estimate": e_st, "exact": x_st, "state": "OK" if agree else "OUT"}


def _work(path: str):
    """A work file (scenario + mission): the mission as the exact calculation used it and its last kept exact result
    at t_nav (tools/sinc/exact_workfile.py)."""
    from sim import document as d
    doc = d.load(path)
    mission = d.working_mission(doc, path)
    t = (mission.get(d.LINK_KEY) or {}).get("t_s")
    ent = [e for e in d.kept_entries(mission.get(d.RESULTS_KEY)) if e.get("t_s") == t]
    if not ent:
        raise ValueError(f"{path}: no exact calculation kept at t = {t}: run tools/sinc/exact_workfile.py first")
    used = {k: v for k, v in mission.items() if k not in d.DERIVED_KEYS}
    return used, ent[-1]["exact"]


def one(name: str, steps: Steps) -> dict:
    case = os.path.splitext(os.path.basename(name))[0] + ("_csv" if name.endswith(".csv") else "")
    if name.endswith(".json") and os.path.sep in os.path.normpath(name) and os.path.exists(name):
        mission, res = _work(name)
    else:
        res = tb.load_snapshot(case)["run"]
        mission = md.load_mission(os.path.join(tb.MISSIONS_DIR, name))
    meas = calibration.measure(mission, res)
    resolved, _ = frames.resolve(mission)
    g = {**md.GLOBAL_DEFAULTS, **resolved["global"]}
    secs = [dict(s) for s in resolved["sectors"]]
    e0, e1 = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
    grid = geo.SphereGrid(float(P.get("tool.display.grid_res_deg")))
    table = ce.cached_table()
    meas_c = {sid: {"e": v["e"], "t": v["t"], "f": v.get("f")} for sid, v in meas.items()}   # (as the view: the exact's f)
    meas_c[ce.ALWAYS_ON_KEY] = [float(res["power_allocation"]["faces"][str(k)]["always_on_MW"]) * 1e6 for k in range(4)]
    meas_c[ce.ECLIPSE_KEY] = calibration.eclipse_rho(res)     # (SINC-d D1: the exact run's eclipse of the S slots)
    ex = faces_exact(res)
    out = {"exact": ex, "variants": {}}
    for tag, calib in (("B_raw", None), ("C_recalibrated", meas_c)):
        steps(f"{case}: live estimate {tag}")
        alloc = ce.live_allocation(table, secs, grid, e0, e1, g.get("sky"), dict(g, realloc_mode="NONE"), calib=calib,
                                   profiles="wait", relief="wait")
        est = faces_est(alloc)
        verdict = judge_verdict(alloc, res)
        # (saturated: the estimate does not serve every volume, or the exact rule is SHORT of a face's power; an exact
        # NOK for other reasons, e.g. tracks out of reach, is no saturation and its faces stay judged)
        saturated = verdict["estimate"] != "OK" or (res.get("power_allocation") or {}).get("status") == "SHORT"
        if not saturated:
            verdict["state"] = "n/a"
        rr = {sid: float(r.get("rr_tenable_s", 0.0)) for sid, r in (alloc.get("by_sector") or {}).items()}
        rr_ex = {s["id"]: s.get("rr_est_mission_s") for s in res["sectors"]}
        vol = [{"volume": sid, "rr_estimate_s": rr[sid], "rr_exact_s": rr_ex.get(sid),
                "gap_pct": gap_pct(rr[sid], rr_ex.get(sid), 1e-9),
                "state": state(gap_pct(rr[sid], rr_ex.get(sid), 1e-9), TOL["volume_tol_pct"])} for sid in sorted(rr)]
        out["variants"][tag] = {"faces": compare(est, ex, saturated), "volumes": vol, "status": alloc.get("status"),
                                "verdict": verdict, "saturated": saturated, "eclipse_rho": alloc.get("eclipse_rho"),
                                "measure_e": {s: v["e"] for s, v in meas.items()},
                                "measure_t": {s: v["t"] for s, v in meas.items()}}
    return out


def main(argv: list) -> int:
    res_name = os.environ.get("SINC_S2_NAME", "S2")         # (SINC-d: S2_after, the measure after the corrections)
    names = argv[1:] or list(tb.MISSIONS)
    done = load(res_name)
    steps = Steps(res_name, total=2 * len(names))
    for n in names:
        if n in done:
            print(f"{n}: already measured (results/S2.json)", flush=True)
            continue
        try:
            done[n] = one(n, steps)
        except Exception as exc:                       # noqa: BLE001 -- one mission's failure recorded, the next goes on
            done[n] = {"error": f"{type(exc).__name__}: {exc}"}
            print(f"{n}: ERROR {done[n]['error']}", flush=True)
        save(res_name, done)
    steps("done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
