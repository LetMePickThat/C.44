"""B1-e-3: path A alone (instant profile switched off) against the exact run, with and without the lattice scale."""
import os, pickle, sys
sys.path.insert(0, os.getcwd())
import numpy as np
from radar.estimate import calibration, cost_profile
from radar.estimate import cost_estimate as ce
d = pickle.load(open("tools/.exact_compare.pkl", "rb"))
cost_profile.get_instant = lambda *a, **k: (None, True)       # path B off: path A (cost profile per volume) only
orig = ce.lattice_scale
for name, fn in (("lattice (V6.53.7)", orig), ("analytic (before B1-e)", lambda sec, grid, *a: np.ones(grid.phi.shape))):
    ce.lattice_scale = fn
    ce._LIVE_CACHE.clear()
    m = calibration.measure(d["mission"], d["res"])
    print(name, "-- exact / estimate per face, energy | S time", flush=True)
    for sid, v in sorted(m.items()):
        print(f"   {sid}: " + " ".join(f"{x:.3f}" for x in v["e"]) + " | " + " ".join(f"{x:.3f}" for x in v["t"]), flush=True)
