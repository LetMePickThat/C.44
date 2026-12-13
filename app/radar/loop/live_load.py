"""The radar's load measured on what it actually plays (user, 13 December 2026): RADAR STATUS shows, per face, the
transmit time per band, the processing load, the memory traffic and the data transported, from the tasks the
scheduler executed, never from the plan's forecast (a real-time engine may have no plan of the load in advance).

Each executed task (an event of the played step: face, band, duration, its source or its injected job) costs:
  - transmit time: its duration on its face and band;
  - processing: the operations, bits and memory traffic of ONE dwell of its kind (radar/plan/compute.look_cost through
    compute._streams, the same model as the plan's budget): a search dwell its volume's cost on that face (the mean
    over its waveforms weighted by their rates), a confirmation its volume's confirmation dwell, a track update the
    tracking dwell plus compute.TRACK_OPS; a calibration none [D].
Summed over the last window of scenario time, divided by it: per second. The capacity of the processing follows
compute.budget: (ceiling - static - transport power) / energy per operation, the transport power from the bits measured.
Measuring only: nothing here changes what the engine decides."""
from __future__ import annotations

from collections import deque
from typing import Deque, Dict, Optional, Tuple

import numpy as np

from radar.plan import compute as cp

BANDS = ("S", "Ku")
CAL_COST = (0.0, 0.0, 0.0)          # a calibration dwell: no processing counted (D)


def _mean_cost(looks) -> Tuple[float, float, float]:
    """(ops, bits, memory bits) of one dwell: the mean over the stream's looks weighted by their rates."""
    w = sum(r for r, _c, _b in looks)
    if w <= 0:
        return 0.0, 0.0, 0.0
    ops = sum(r * sum(c["ops"].values()) for r, c, _b in looks) / w
    bits = sum(r * c["bits"] for r, c, _b in looks) / w
    mem = sum(r * c["mem_bits"] for r, c, _b in looks) / w
    return ops, bits, mem


class LiveLoad:
    """The load per face over the last `window_s` of scenario time, from the events the engine executed."""

    def __init__(self, window_s: float):
        self.window_s = float(window_s)
        self._sched_id: Optional[int] = None
        self._src_cost = np.zeros((0, 3))
        self._inj: Dict[Tuple[int, int, str], Tuple[float, float, float]] = {}
        self._steps: Deque[Tuple[float, np.ndarray]] = deque()     # (t1 of a step, [tx S, tx Ku, ops, bits, mem] x 4)

    def _costs(self, eng) -> None:
        """The cost of one dwell of each source of the scheduler (and of the injected jobs), at a new engine."""
        from radar.loop.plan import played as played_plan
        sch = eng.sched
        res = played_plan(eng.inputs.plan)["result"]
        streams = cp._streams(eng.mission, res, cp._nulled_faces(eng.mission))
        by: Dict[Tuple[int, str, str, Optional[str]], Tuple[float, float, float]] = {}
        for k in range(4):
            for b in BANDS:
                kinds: Dict[str, list] = {}
                for s in streams[k][b]:
                    by[(k, b, s["kind"], s["sector"])] = _mean_cost(s["looks"])
                    kinds.setdefault(s["kind"], []).extend(s["looks"])
                for kind, looks in kinds.items():
                    by[(k, b, kind, None)] = _mean_cost(looks)
        n = len(sch.src_kind)
        cost = np.zeros((n, 3))
        for si in range(n):
            lane = int(sch.src_i[si, 0])
            k, b = int(sch.lane_face[lane]), BANDS[int(sch.lane_band[lane])]
            kind, sec = sch.src_kind[si], sch.src_sector[si]
            cost[si] = self._kind_cost(by, k, b, kind, sec)
        self._src_cost = cost
        self._inj = {(k, bi, j): self._kind_cost(by, k, b, "confirm" if j == "job" else "update", None)
                     for k in range(4) for bi, b in enumerate(BANDS) for j in ("job", "inj")}
        self._sched_id = id(sch)

    @staticmethod
    def _kind_cost(by, k: int, b: str, kind: str, sec) -> Tuple[float, float, float]:
        if kind == "cal":
            return CAL_COST
        if kind == "search":
            return by.get((k, b, "search", sec)) or by.get((k, b, "search", None)) or (0.0, 0.0, 0.0)
        if kind in ("confirm", "init"):          # (no confirmation stream, RULES LIGHT's S: a search dwell's cost)
            return (by.get((k, b, "confirm", sec)) or by.get((k, b, "confirm", None))
                    or by.get((k, b, "search", sec)) or by.get((k, b, "search", None)) or (0.0, 0.0, 0.0))
        # (no tracking stream, RULES LIGHT: the band's confirmation dwell, the same Ku look)
        ops, bits, mem = (by.get((k, b, "track", sec)) or by.get((k, b, "track", None))
                          or by.get((k, b, "confirm", None)) or by.get((k, b, "search", None)) or (0.0, 0.0, 0.0))
        return ops + cp.TRACK_OPS, bits, mem                       # update, burn-through: a tracking dwell

    def take(self, eng, t1: float, ev: dict) -> None:
        """One played step's executed events."""
        if self._sched_id != id(eng.sched):
            self._costs(eng)
        acc = np.zeros((5, 4))
        n = len(ev.get("t_s", ()))
        if n:
            face = np.asarray(ev["face"], np.int64)
            band = np.asarray(ev["band"], np.int64)
            dur = np.asarray(ev["duration_s"], float)
            src = np.asarray(ev["src"], np.int64)
            job = np.asarray(ev.get("job", np.full(n, -1)), np.int64)
            for bi in (0, 1):
                m = band == bi
                acc[bi] = np.bincount(face[m], weights=dur[m], minlength=4)[:4]
            cost = np.zeros((n, 3))
            own = (src >= 0) & (src < len(self._src_cost))
            cost[own] = self._src_cost[src[own]]
            jobs = getattr(eng.sched, "_jobs", {}) or {}
            for e in np.flatnonzero(~own):          # (a Ku track update is a job too: told by its label "track N")
                lab = str(jobs.get(int(job[e]), ("",))[0]) if job[e] >= 0 else ""
                kind = "job" if job[e] >= 0 and not lab.startswith("track") else "inj"
                cost[e] = self._inj.get((int(face[e]), int(band[e]), kind), (0.0, 0.0, 0.0))
            for q in range(3):
                acc[2 + q] = np.bincount(face, weights=cost[:, q], minlength=4)[:4]
        self._steps.append((float(t1), acc))
        while self._steps and self._steps[0][0] <= t1 - self.window_s + 1e-9:   # (float drift of the steps' t1)
            self._steps.popleft()

    def reset(self) -> None:
        self._steps.clear()

    def status(self, t_now: float, t_start: float) -> Dict[int, Dict[str, float]]:
        """Per face: tx_S, tx_Ku (fraction of the time on air per band), ops_per_s, capacity_ops_per_s, load
        (fraction of the capacity), mem_TBps, mem_frac (of the memory bandwidth), bits_per_s; {} before a step."""
        if not self._steps:
            return {}
        span = min(self.window_s, t_now - t_start)
        if span <= 1e-9:
            return {}
        tot = sum((a for _t, a in self._steps), np.zeros((5, 4))) / span
        out = {}
        for k in range(4):
            bits = float(tot[3, k])
            cap = max(0.0, (cp.CEILING_W - cp.STATIC_FRAC * cp.CEILING_W - cp.E_BIT_J * bits) / cp.E_OP_J)
            ops = float(tot[2, k])
            out[k] = {"tx_S": float(tot[0, k]), "tx_Ku": float(tot[1, k]), "ops_per_s": ops,
                      "capacity_ops_per_s": cap, "load": ops / cap if cap > 0 else float("inf"),
                      "mem_TBps": float(tot[4, k]) / 8e12, "mem_frac": float(tot[4, k]) / cp.MEMORY_BW_BPS,
                      "bits_per_s": bits}
        return out
