"""Scan frame transmit time / revisit against the plan's time_fraction on two small missions (fix A check), averaged
over the N_SHIFTS frame shifts of the lattice as the plan counts its positions (spec section 8, Q4, 9 December 2026).
Run from app/: python tools/rmpv2_fidelity/scan_tx_vs_plan.py"""
import sys, json
def main():
    sys.path.insert(0, ".")
    from core.infra import mission as md
    from core.plan import optimizer as mo, scanorder as so, scheduler as sch
    for rng_km, eps in ((500.0, (-60.0, 60.0)), (2000.0, (-30.0, 50.0))):
        sec = dict(md.new_sector([]), eps_min_deg=eps[0], eps_max_deg=eps[1], phi_min_deg=0.0, phi_max_deg=90.0, range_km=rng_km)
        mission = {"global": md.empty_mission()["global"], "sectors": [sec]}
        res = mo.run(json.loads(json.dumps(mission)), workers=1, diagnostics=False)
        m = sch.mission_for_replay(mission, res)
        r = res["sectors"][0]
        g = res["global"]
        sph = mo._sphere(g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0))
        scans = [so.sector_scan(m["sectors"][0], r, sph, m["global"].get("sky"), sh) for sh in range(so.N_SHIFTS)]
        rr = float(r["rr_target_s"])
        for k in sorted(scans[0]):
            tf = r["faces"][str(k)]["time_fraction"]
            per = [sc[k]["frame_tx_s"] / rr for sc in scans if k in sc]
            pts = [sc[k]["pointings"] for sc in scans if k in sc]
            mean = sum(per) / len(per)
            print(f"range {rng_km:g} face {k}: plan {tf:.6f}  scan (mean of {len(per)} shifts) {mean:.6f} (x{mean / tf:.4f}; "
                  f"per shift " + " ".join(f"x{p / tf:.4f}" for p in per) + f")  pointings {sum(pts) / len(pts):.1f} / "
                  f"{scans[0][k]['plan_positions']:.1f}")
if __name__ == "__main__":
    main()
