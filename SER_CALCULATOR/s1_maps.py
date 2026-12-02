#!/usr/bin/env python3
"""MAPS -- redraw the az / el maps of a stage from its stored results (no computation).

  python s1_maps.py [model ...] [--stage S1|S2|S3]
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser.params import load                       # noqa: E402
from ser import outpaths as OP                    # noqa: E402
import s1_po                                       # noqa: E402
from s1_view import STAGES, take_stage             # noqa: E402

POLS = {"S1": ("HH", "VV"), "S2": ("HH", "VV", "HV"), "S3": ("HH", "VV", "HV")}


def main(argv):
    stage, argv = take_stage(argv)
    P = load()
    for m in argv or list(P.get("models.names")):
        out = OP.sdir(OP.root(P), m, stage)
        z = np.load(os.path.join(out, f"{m}_{stage}.npz"))
        G = dict(az=z["az_deg"], el=z["el_deg"])
        res = {b: (z[f"f_{b}_hz"], z[f"S_{b}"], None) for b in P.bands() if f"S_{b}" in z}   # the bands computed
        for f in s1_po.maps(P, m, out, G, res, stage, STAGES[stage], POLS[stage]):
            print(os.path.join(out, f), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
