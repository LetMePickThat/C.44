import sys
def main():
    sys.path.insert(0, ".")
    from sim import radar_run as rr
    from loop.engine import Engine, tables_cache_path
    from core import scheduler as sch
    setup = rr.prepare("scenarios/KKV test.json")
    eng = Engine(setup.inputs, setup.mission, seed=1, tables_path=tables_cache_path(setup.plan_cache))
    res = setup.inputs.plan["result"]
    T = 200.0
    ev = eng.sched.advance(T)
    got = {}
    for e in ev:
        got[(e.face, e.band, e.label)] = got.get((e.face, e.band, e.label), 0.0) + e.duration_s / T
    scans = {sid: v[0] for sid, v in eng.sched.scans.items()}
    for k in range(4):
        cl = sch._classes(k, eng.mission, res, scans)
        for b in ("S", "Ku"):
            for c in cl[b]:
                if c.rho <= 0: continue
                g = got.get((k, b, c.label), 0.0)
                fr = sum(c.dwells) / c.period if c.dwells else None
                print(f"F{k+1} {b:2} {c.label:28} plan rho {c.rho:.5f}  engine {g:.5f}  ratio {g / c.rho:.3f}" + (f"  scan frame/period {fr:.5f}" if fr else ""))
    for s in res["sectors"]:
        for k, f in s.get("faces", {}).items():
            print(s["id"], "face", k, "positions", f.get("positions"), "time_fraction", f.get("time_fraction"),
                  "scan pointings", scans.get(s["id"], {}).get(int(k), {}).get("pointings"), "plan_positions", scans.get(s["id"], {}).get(int(k), {}).get("plan_positions"))
if __name__ == "__main__":
    main()
