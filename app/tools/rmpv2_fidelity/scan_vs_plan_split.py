import sys, pickle, glob, math
import numpy as np
def main():
    sys.path.insert(0, ".")
    from radar.plan import scheduler as sch, optimizer as mo, scanorder as so
    p = [x for x in glob.glob("scenarios/TEST_MOON_KKV_ATTACK.plan_*.pkl") if not x.endswith(".tables.pkl")][0]
    plan = pickle.load(open(p, "rb")); res = plan["result"]
    from sim import radar_run as rr
    setup = rr.prepare("scenarios/TEST_MOON_KKV_ATTACK.json")
    m = sch.mission_for_replay(setup.mission, res)
    secs = {s["id"]: s for s in m["sectors"]}
    r = next(x for x in res["sectors"] if x["id"] == "S01")
    pl = r["_plan"]
    g = res.get("global", {})
    sph = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0))
    sc = so.sector_scan(secs["S01"], r, sph, m.get("global", {}).get("sky"))
    v = sc[0]
    th = np.array([math.degrees(math.asin(min(1.0, math.hypot(u, w)))) for grp in v["dwell_uv"] for (u, w) in grp])
    t5 = sum(v["dwell_times_s"])
    t1 = 0.0
    hist_scan = np.zeros(len(pl["wf"])); 
    for x in th:
        i = min(int(x // 1.0), len(pl["wf"]) - 1)
        while i > 0 and pl["wf"][i] is None: i -= 1
        w = pl["wf"][i]; t1 += w.n * w.tau_s * pl["pulse_scale"][i]
        hist_scan[i] += 1
    plan_face = np.array(pl["positions"]) / 4.0
    print("pointings", len(th), "plan positions per face", plan_face.sum())
    print("frame time (5-deg pulse scale, scan)", t5, "-> /rr", t5 / 2.0)
    print("frame time (1-deg pulse scale on the scan's pointings)", t1, "-> /rr", t1 / 2.0)
    plan_t = sum(plan_face[i] * pl["wf"][i].n * pl["wf"][i].tau_s * pl["pulse_scale"][i] for i in range(len(pl["wf"])) if pl["wf"][i] is not None)
    print("plan frame time", plan_t, "-> /rr", plan_t / 2.0)
    # distribution difference over theta, 5-deg groups
    for a in range(0, 76, 5):
        s = slice(a, a + 5)
        print(f"  theta {a:2}-{a+5:2}: scan pointings {hist_scan[s].sum():6.1f}  plan positions {plan_face[s].sum():6.1f}")
if __name__ == "__main__":
    main()
