"""SINC-d: measurements behind the findings D1-D7 (Sincerisation_specification.md section 7). One sub-command per
finding, each result saved in tools/sinc/results/D<n>.json as soon as a case is done (rerun the same command to
resume). Test values only: the gaps measure a model's fidelity against the exact calculation, never the radar.

  python tools/sinc/d_findings.py d1 [mission ...]
      D1: per search volume, the energy per refresh of the exact plan (frozen snapshot, V6.54.0) against the volume's
      instant profile (core/cost_profile.compute_instant, what the fast estimate prices) computed plain and with the
      exact run's step 5.2 coupling keys (core/optimizer._couplings: the eclipse of the common S slots, the Ku energy
      of confirming a false alarm). Shows whether the coupling pass explains the raw estimate's gap.
"""
from __future__ import annotations

import os
import sys

from common import APP, Steps, gap_pct, load, save   # noqa: E402

sys.path.insert(0, os.path.join(APP, "tests"))

D1_DEFAULT = ["mission_veille500", "mission_synthetic_mix", "mission_frames", "mission_environment",
              "mission_redundancy_demo", "mission_example"]


def d1(names: list) -> int:
    import numpy as np
    import testbench as tb
    from core import cost_profile as cp, frames, mission as md, optimizer as mo
    done = load("D1")
    steps = Steps("D1", total=len(names))
    for name in names:
        if name in done:
            print(f"{name}: already measured (results/D1.json)", flush=True)
            continue
        steps(f"{name}: instant profiles plain / coupled")
        mission = md.load_mission(os.path.join(tb.MISSIONS_DIR, name + ".json"))
        res = tb.load_snapshot(name)["run"]
        keys = mo._couplings(mission, res)
        resolved, _ = frames.resolve(mission)
        g = {**md.GLOBAL_DEFAULTS, **resolved["global"]}
        e0, e1 = float(g.get("eps_min_deg", -90.0)), float(g.get("eps_max_deg", 90.0))
        by_id = {s["id"]: s for s in res["sectors"]}
        rows = []
        for sec in resolved["sectors"]:
            ex = by_id.get(sec["id"])
            if ex is None or ex.get("status") != "OK":
                continue
            f = float(ex["frequency"]["freq_ghz"])
            exf = ex.get("_faces_planned") or ex["faces"]
            e_ex = sum(float((exf.get(str(k)) or {}).get("energy_J_per_refresh", 0.0)) for k in range(4))
            row = {"volume": sec["id"], "coupling": keys.get(sec["id"], {}), "exact_J": e_ex}
            for tag, s in (("plain", sec), ("coupled", dict(sec, **keys.get(sec["id"], {})))):
                inst = cp.compute_instant(s, g.get("sky"), e0, e1, f)
                if inst.get("status") != "OK":
                    row[tag] = {"status": inst.get("status")}
                    continue
                e = float((np.asarray(inst["pos"], float) * np.asarray(inst["e"], float)).sum())
                row[tag] = {"J": e, "gap_pct": gap_pct(e, e_ex, 1e-9)}
            rows.append(row)
            print(f"  {sec['id']}: exact {e_ex:.4g} J, plain {row['plain'].get('gap_pct')}, "
                  f"coupled {row['coupled'].get('gap_pct')} %  {row['coupling']}", flush=True)
        done[name] = {"volumes": rows}
        save("D1", done)
    steps("done")
    return 0


def main(argv: list) -> int:
    if len(argv) < 2 or argv[1] not in ("d1",):
        print(__doc__)
        return 2
    if argv[1] == "d1":
        return d1(argv[2:] or D1_DEFAULT)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
