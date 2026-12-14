"""SINC, the sincerisation pass (Documentation/fidelity/Sincerisation_specification.md): shared helpers of the measurement
scripts. The tolerances are read from radar_system.toml [tool.sinc] (to tighten later: edit them and run again); the
results are written as JSON under tools/sinc/results/ (committed after each step: nothing lost on a crash), every
script prints a step counter live and writes it to its progress file (user rule). Test values only: the gaps
measure the fidelity of a model against the exact calculation, never the radar's performance."""
from __future__ import annotations

import json
import os
import sys
import time

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if APP not in sys.path:
    sys.path.insert(0, APP)

from infra.params import P                     # noqa: E402

RESULTS = os.path.join(APP, "tools", "sinc", "results")
TOL = {k: float(P.get(f"tool.sinc.{k}")) for k in (
    "face_tol_pct", "volume_tol_pct", "track_tol_pct", "track_face_tol_pct", "prob_tol_abs", "fa_tol_sigma",
    "fa_tol_pct", "slice_identity_rtol", "face_abs_floor")}


class Steps:
    """Step counter: printed live and appended to <name>.progress.txt in the results folder."""

    def __init__(self, name: str, total: int = 0):
        os.makedirs(RESULTS, exist_ok=True)
        self.t0, self.n, self.total = time.perf_counter(), 0, total
        self.path = os.path.join(RESULTS, f"{name}.progress.txt")
        open(self.path, "w", encoding="utf-8").close()

    def __call__(self, stage: str) -> None:
        self.n += 1
        tot = f"/{self.total}" if self.total else ""
        line = f"[step {self.n}{tot} | {(time.perf_counter() - self.t0) / 60:6.1f} min] {stage}"
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def gap_pct(model: float, exact: float, floor: float = 0.0) -> float | None:
    """(model / exact - 1) in percent; None when the exact is below floor (no meaningful ratio)."""
    if exact is None or model is None or abs(exact) <= floor:
        return None
    return 100.0 * (float(model) / float(exact) - 1.0)


def state(gap: float | None, tol: float) -> str:
    if gap is None:
        return "n/a"
    return "OK" if abs(gap) <= tol else "OUT"


def load(name: str) -> dict:
    p = os.path.join(RESULTS, f"{name}.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(name: str, data: dict) -> str:
    """Atomic write of a result file (each case saved as soon as it is done: a crash loses one case at most)."""
    os.makedirs(RESULTS, exist_ok=True)
    p = os.path.join(RESULTS, f"{name}.json")
    tmp = p + f".{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True, default=str)
    os.replace(tmp, p)
    return p
