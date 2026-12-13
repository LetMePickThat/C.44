import sys, os, time
def main():
    sys.path.insert(0, "."); 
    from sim import radar_run as rr
    from radar.loop.engine import Engine, tables_cache_path
    from radar.loop.schedule import OnlineScheduler
    setup = rr.prepare("scenarios/TEST_MOON_KKV_ATTACK.json")
    eng = Engine(setup.inputs, setup.mission, seed=1, tables_path=tables_cache_path(setup.plan_cache))
    s2 = OnlineScheduler(eng.mission, setup.inputs.plan["result"], seed=1, scans=eng.sched.scans)
    t0 = time.perf_counter(); ev = s2.advance(100.0); t1 = time.perf_counter()
    looks = [lk for e in ev for lk in e.looks]
    t2 = time.perf_counter(); ans = setup.oracle.look_many(looks); t3 = time.perf_counter()
    for lk, a in zip(looks, ans): eng.outcome.look(lk, a, s2.slots(lk.band))
    t4 = time.perf_counter()
    nslots = {b: len(s2.slots(b)) for b in ("S", "Ku")}
    sl = s2.slots("S"); share = sum(b - a for a, b in sl) / 100.0
    model = setup.inputs.plan["result"].get("scheduler", {}).get("slots", {})
    loads = {}
    for e in ev:
        if e.band == "S": loads[e.face] = loads.get(e.face, 0.0) + e.duration_s / 100.0
    print("S slot share", round(share, 4), "model", model, "per-face S load", {k: round(v, 4) for k, v in sorted(loads.items())})
    print(f"scheduler {t1-t0:.2f} s ({len(ev)} events, {len(looks)} looks, slots {nslots}); oracle {t3-t2:.2f} s; outcome {t4-t3:.2f} s")
if __name__ == "__main__":
    main()
