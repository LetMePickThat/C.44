import sys, json
def main():
    sys.path.insert(0, ".")
    from core import mission as md, optimizer as mo, scanorder as so, scheduler as sch
    for rng_km, eps in ((500.0, (-60.0, 60.0)), (2000.0, (-30.0, 50.0))):
        sec = dict(md.new_sector([]), eps_min_deg=eps[0], eps_max_deg=eps[1], phi_min_deg=0.0, phi_max_deg=90.0, range_km=rng_km)
        mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
        res = mo.run(json.loads(json.dumps(mission)), workers=1, diagnostics=False)
        m = sch.mission_for_replay(mission, res)
        r = res["sectors"][0]
        g = res["global"]
        sph = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0))
        sc = so.sector_scan(m["sectors"][0], r, sph, m["global"].get("sky"))
        old = dict(r); old.pop("scan_tx_by_bin")
        sc_old = so.sector_scan(m["sectors"][0], old, sph, m["global"].get("sky"))
        for k, v in sc.items():
            tf = r["faces"][str(k)]["time_fraction"]
            print(f"range {rng_km:g} face {k}: plan {tf:.6f}  scan 1-deg {v['frame_tx_s'] / r['rr_target_s']:.6f} "
                  f"(x{v['frame_tx_s'] / r['rr_target_s'] / tf:.3f})  scan 5-deg {sc_old[k]['frame_tx_s'] / r['rr_target_s'] / tf:.3f}"
                  f"  pointings {v['pointings']} / {v['plan_positions']:.1f}")
if __name__ == "__main__":
    main()
