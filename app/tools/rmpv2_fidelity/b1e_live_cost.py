"""B1-e measurement (RMPv2 spec 7.2, decision 4): live cost of counting the fast estimate's search positions on the
scan lattice (0.2-deg raster), against the live estimate as it is, on TEST_MOON_VELOCITY_FRAME at several instants.
Run from app/:  python <this file>"""
import os
import sys
import time

APP = os.getcwd()
sys.path.insert(0, APP)

from radar.estimate import cost_estimate as ce  # noqa: E402
from radar.rf import frames
from radar.rf import geometry as geo  # noqa: E402
from radar.plan import optimizer as mo  # noqa: E402
from infra.params import P                                # noqa: E402
from sim import document
from truth import engine, propagate              # noqa: E402

T0 = time.perf_counter()
N = [0]


def step(msg):
    N[0] += 1
    print(f"[step {N[0]:3d} | {time.perf_counter() - T0:7.1f} s] {msg}", flush=True)


step("load + propagate TEST_MOON_VELOCITY_FRAME")
doc = document.load(os.path.join(APP, "scenarios", "TEST_MOON_VELOCITY_FRAME.json"))
truth = propagate.propagate(doc.scenario)
mission0 = {k: v for k, v in doc.mission.items() if k != "t_nav_s"}
table = ce.cached_table()
grid = geo.SphereGrid(float(P.get("tool.display.grid_res_deg")))
f = ce.table_freq_ghz()
print("   cost table current:", table.is_current, "| display grid", P.get("tool.display.grid_res_deg"),
      "deg | raster", mo.D_RES_DEG, "deg | f", f, "GHz")

rows = []
for t in (3774.0, 0.0, 7000.0, 12000.0, 18000.0):
    step(f"t = {t:g} s: mission at t")
    m, _ = engine.mission_at(doc.scenario, truth, t, mission=mission0)
    resolved, _ = frames.resolve(m)
    g = resolved["global"]
    secs = [dict(s) for s in resolved["sectors"]]
    sky = g.get("sky")
    e0, e1 = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))

    ce._LIVE_CACHE.clear()
    t1 = time.perf_counter()
    ce.live_allocation(table, secs, grid, e0, e1, sky, g, profiles="wait")
    live_cold = time.perf_counter() - t1           # profiles computed for this instant (first visit)
    ce._LIVE_CACHE.clear()
    t1 = time.perf_counter()
    ce.live_allocation(table, secs, grid, e0, e1, sky, g, profiles="wait")
    live_warm = time.perf_counter() - t1           # profiles cached: the estimate itself

    mo._SPHERES.clear()
    t1 = time.perf_counter()
    sph = mo._sphere(e0, e1)
    t_sph = time.perf_counter() - t1               # once per eps window (kept between instants)

    t_mask = t_sky = 0.0
    inputs = []
    for sec in secs:
        t1 = time.perf_counter()
        msk = sph.mask(sec)
        t_mask += time.perf_counter() - t1
        t1 = time.perf_counter()
        _info, keep = mo.sector_sky(sec, sph, msk, f, "S", sky)
        t_sky += time.perf_counter() - t1
        inputs.append((sec, msk, keep))
    mo._LATTICE_CACHE.clear()
    t1 = time.perf_counter()
    for sec, msk, keep in inputs:
        mo.positions_table(sph, msk, f, mo.grid_spacing(sec), keep)
    t_lat_cold = time.perf_counter() - t1
    t1 = time.perf_counter()
    for sec, msk, keep in inputs:
        mo.positions_table(sph, msk, f, mo.grid_spacing(sec), keep)
    t_lat_warm = time.perf_counter() - t1
    extra = t_mask + t_sky + t_lat_cold
    rows.append((t, live_cold, live_warm, t_sph, t_mask, t_sky, t_lat_cold, t_lat_warm, extra))
    print(f"   live estimate {live_cold:.2f} s first / {live_warm:.2f} s cached profiles | B1-e: sphere {t_sph:.2f} s "
          f"(once), masks {t_mask:.2f} s, sky keep {t_sky:.2f} s, lattice cold {t_lat_cold:.2f} s, warm "
          f"{t_lat_warm:.3f} s -> extra per instant {extra:.2f} s ({len(secs)} volumes)", flush=True)

step("summary")
print("t_s | live_first_s | live_cached_s | sphere_once_s | masks_s | sky_keep_s | lattice_cold_s | lattice_warm_s | "
      "extra_per_instant_s")
for r in rows:
    print(" | ".join(f"{x:.3f}" if i else f"{x:g}" for i, x in enumerate(r)))
print("acceptance (decision 4): extra <= 0.5 s per instant ->", all(r[-1] <= 0.5 for r in rows))
