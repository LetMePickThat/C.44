"""Transmit time share per face, band and class: online scheduler (engine) against the plan's rho, on TEST_MOON_KKV_ATTACK with its
plan cache. Spec section 8 (Q1, 9 December 2026): measured over a whole number of calibration intervals (default
600 s; the 200 s of the first version gave the calibration x1.5 against its 300 s interval) and the calibration
compared by count as well. Run from app/: python tools/rmpv2_fidelity/engine_vs_plan_loads.py [T_s]"""
import sys
def main():
    sys.path.insert(0, ".")
    from sim import radar_run as rr
    from radar.loop.engine import Engine, tables_cache_path
    from radar.plan import scheduler as sch
    setup = rr.prepare("scenarios/TEST_MOON_KKV_ATTACK.json")
    eng = Engine(setup.inputs, setup.mission, seed=1, tables_path=tables_cache_path(setup.plan_cache))
    res = setup.inputs.plan["result"]
    T = float(sys.argv[1]) if len(sys.argv) > 1 else 600.0
    ev = eng.sched.advance(T)
    got, n_cal = {}, {}
    for e in ev:
        got[(e.face, e.band, e.label)] = got.get((e.face, e.band, e.label), 0.0) + e.duration_s / T
        if e.kind == "cal":
            n_cal[(e.face, e.band)] = n_cal.get((e.face, e.band), 0) + 1
    scans = {sid: v[0] for sid, v in eng.sched.scans.items()}
    for k in range(4):
        cl = sch._classes(k, eng.mission, res, scans)
        for b in ("S", "Ku"):
            for c in cl[b]:
                if c.rho <= 0: continue
                g = got.get((k, b, c.label), 0.0)
                fr = sum(c.dwells) / c.period if c.dwells else None
                extra = ""
                if c.kind == "cal":
                    extra = f"  count {n_cal.get((k, b), 0)} / {T / c.period:g} expected"
                print(f"F{k+1} {b:2} {c.label:28} plan rho {c.rho:.5f}  engine {g:.5f}  ratio {g / c.rho:.3f}"
                      + (f"  scan frame/period {fr:.5f}" if fr else "") + extra)
    for s in res["sectors"]:
        for k, f in s.get("faces", {}).items():
            print(s["id"], "face", k, "positions", f.get("positions"), "time_fraction", f.get("time_fraction"),
                  "scan pointings", scans.get(s["id"], {}).get(int(k), {}).get("pointings"), "plan_positions", scans.get(s["id"], {}).get(int(k), {}).get("plan_positions"))
if __name__ == "__main__":
    main()
