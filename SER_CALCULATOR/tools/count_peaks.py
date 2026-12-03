#!/usr/bin/env python3
"""Count the narrow-peak directions (ser/peaks.py) every model would add, without computing any RCS.

  python tools/count_peaks.py [model ...]
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ser import frame as F, materials as MT, outpaths as OP, peaks as PK   # noqa: E402
from ser.params import load                                                  # noqa: E402
from ser.stamp import model_grid                                             # noqa: E402


def main(argv):
    P = load()
    names = argv or list(P.get("models.names"))
    B = F.basis(P)
    print("model | grid | flat regions | straight edges | edge circles / dirs | facet zones per band (zones / dirs) "
          "| added (union) | grid + fine now | ratio")
    for n in names:
        t0 = time.perf_counter()
        z = np.load(OP.mesh(OP.root(P), n))
        V = z["V"] - 0.5 * (z["V"].min(0) + z["V"].max(0))
        T = z["T"]
        mat_names, tri_mat = MT.model_materials(P, n, z["tri_face"] if "tri_face" in z.files else None)
        g = model_grid(P, n)
        r = PK.directions(P, n, V, T, z["two_sided"], tri_mat, mat_names, g, B)
        base = F.n_directions(P, g)
        pb = ", ".join(f"{b} {d['n_facet_zones']} / {d['n_facet_dirs']}" for b, d in r["per_band"].items())
        print(f"{n} | {g:g} deg | {r['n_regions']} | {r['n_straight_edges']} | {r['n_circles']} / {r['n_edge_dirs']} | "
              f"{pb} | {len(r['az'])} | {base} | +{100 * len(r['az']) / base:.1f} % ({time.perf_counter() - t0:.1f} s)")


if __name__ == "__main__":
    main(sys.argv[1:])
