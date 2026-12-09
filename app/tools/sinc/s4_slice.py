"""SINC S4: consistency of the exact slice (core/exact_slice). (1) An empty track file gives the plan back: the second
pass of the slice (the search planned again under no track) against the plan, every value within the test bench's
1e-9 relative (tool.sinc.slice_identity_rtol), the slice's own keys (track_file*, "_" keys) left out. (2) DI-4j in
the real exact calculation: one live track born in a volume with a peak lowers that volume's peak bracket by one.
Missions: mission_example (no peak), mission_synthetic_mix (peak of tracks KV 8 at L6). Results: results/S4.json.
Run from app/: python tools/sinc/s4_slice.py"""
from __future__ import annotations

import copy
import math
import os
import sys

from common import APP, TOL, Steps, load, save   # noqa: E402

sys.path.insert(0, os.path.join(APP, "tests"))
import testbench as tb                           # noqa: E402
from core import exact_slice as xs               # noqa: E402
from core import mission as md                   # noqa: E402
from core import optimizer as mo                 # noqa: E402
from core import trackfile as tf                 # noqa: E402

MISSIONS = ("mission_example.json", "mission_synthetic_mix.json")


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if not str(k).startswith(("_", "track_file"))}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def peaks(mission: dict) -> dict:
    return {s["id"]: [b.get("n_targets") for b in s.get("tracking") or []] for s in mission["sectors"]}


def main() -> int:
    done = load("S4")
    steps = Steps("S4", total=3 * len(MISSIONS))
    for n in MISSIONS:
        if n in done:
            continue
        m = md.load_mission(os.path.join(tb.MISSIONS_DIR, n))
        steps(f"{n}: plan (exact calculation)")
        plan = mo.run(copy.deepcopy(m), workers=4)
        steps(f"{n}: slice with an empty track file")
        out = xs.exact_slice(m, {"format": tf.FORMAT, "t_s": 0.0, "tracks": []}, plan=plan, workers=4)
        diffs = tb.differences(strip(tb.to_plain(plan)), strip(tb.to_plain(out["result"])))
        row = {"identity_diffs": len(diffs), "first_diffs": [(p, str(a)[:80], str(b)[:80]) for p, a, b in diffs[:15]],
               "identity_state": "OK" if not diffs else "OUT", "rtol": TOL["slice_identity_rtol"]}
        sec = next((s for s in m["sectors"] if float(s.get("n_targets_peak") or 0) > 0), None)
        if sec is not None:
            steps(f"{n}: slice with one live track born in {sec['id']} (DI-4j)")
            r_s = m.copy()
            md.normalise_tracking(r_s)
            u = (1.0, 0.0, 0.0)
            doc = {"format": tf.FORMAT, "t_s": 0.0, "tracks": [
                {"id": "LIVE", "origin_volume": sec["id"], "r_km": [300.0 * x for x in u], "v_kmps": [-3.0 * x for x in u],
                 "class_probs": {"KKV": 1.0}}]}
            m2 = dict(copy.deepcopy(m), _track_file=doc)
            md.normalise_tracking(m2)
            before = peaks(r_s)[sec["id"]]
            after = peaks(m2)[sec["id"]]
            row["peak_reserve"] = {"volume": sec["id"], "n_targets_peak": sec["n_targets_peak"], "bracket_before": before,
                                   "bracket_with_one_live_track": after,
                                   "state": "OK" if (before and after and math.isclose(after[0], before[0] - 1.0))
                                   or (before == [1.0] and after == []) else "OUT"}
        else:
            steps(f"{n}: no volume with a peak of tracks (DI-4j not applicable)")
        done[n] = row
        save("S4", done)
    steps("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
