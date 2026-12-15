#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHARED -- a truth stream's record in shared memory (RTT-1 task 7, user 15 December 2026;
Documentation/truth/Realtime_truth_specification.md section 3.2): the simulation process owns the stream and writes
its record; a display process maps the same arrays read-only and builds the Truth / Geometry of the record so far.

The record arrays of LiveSim (t_log, r_log, v_log, att_q, and the live t_appear, t_impact, t_pn, miss) and the
GeometryStream arrays are allocated at their full size from the start: they are moved once into shared memory
(copied, then the stream writes there: LiveSim and GeometryStream only write through their attributes, restore
in place). A small header (j_log, done, epoch, geometry count) is published by the owner after each advance.

  SharedRecord(stream)  owner side: moves the arrays, publish(), spec() (picklable: to send to the reader), close()
  SharedReader(spec)    reader side: header(), truth(), geometry(), close()
"""
from __future__ import annotations

from multiprocessing import shared_memory
from typing import Dict, Optional

import numpy as np

_SIM_ARRAYS = ("t_log", "r_log", "v_log", "att_q", "t_appear", "t_impact", "t_pn", "miss")
_HEADER = ("j_log", "done", "epoch", "geo_n")


def _to_shared(a: np.ndarray, keep: list) -> tuple:
    """A shared-memory copy of a (its block kept in keep), (view, (name, shape, dtype))."""
    shm = shared_memory.SharedMemory(create=True, size=max(1, a.nbytes))
    keep.append(shm)
    v = np.ndarray(a.shape, a.dtype, buffer=shm.buf)
    v[...] = a
    return v, (shm.name, a.shape, a.dtype.str)


class SharedRecord:
    """Owner side: the stream's record (and geometry, when it has one) moved into shared memory."""

    def __init__(self, stream):
        self.stream = stream
        self._shm: list = []
        self.arrays: Dict[str, tuple] = {}
        sim = stream.sim
        sim.reserve_full()                               # (the blocks sized for the whole run: they grow in DW-2)
        for name in _SIM_ARRAYS:
            v, spec = _to_shared(getattr(sim, name), self._shm)
            setattr(sim, name, v)
            self.arrays[name] = spec
        self.geo_arrays: Dict[str, tuple] = {}
        self.geo_static: Optional[dict] = None
        geo = stream.geo
        if geo is not None:
            if geo.arrays is None:                       # (its arrays are sized at its first block: one record
                from infra.params import P               # and the next)
                stream.advance_to(float(P.get("sim.log_step_s")))
            if geo.arrays is not None:
                for k, a in geo.arrays.items():
                    v, spec = _to_shared(a, self._shm)
                    geo.arrays[k] = v
                    self.geo_arrays[k] = spec
                self.geo_static = dict(geo.static)
        self.header, self.header_spec = _to_shared(np.zeros(len(_HEADER)), self._shm)
        stream.shared = self                             # (the stream publishes after each advance and seek)
        self.publish()

    def publish(self) -> None:
        """The record's state for the readers (after each advance; the data are written before)."""
        st = self.stream
        geo = st.geo
        self.header[:] = (st.sim.j_log, float(st.sim.done), st.epoch, geo.n if geo is not None else 0)

    def spec(self) -> dict:
        """What a reader needs to attach (picklable)."""
        sim = self.stream.sim
        rows = sim.rows
        return {"arrays": self.arrays, "header": self.header_spec, "geo_arrays": self.geo_arrays,
                "geo_static": self.geo_static, "body": sim.body, "ids": [w.id for w in rows],
                "classes": [w.cls for w in rows], "group_of": [w.group for w in rows],
                "att_ids": [rows[i].id for i in sim.att_cols], "att_jit": sim._att_jit()}

    def close(self) -> None:
        """Release the blocks (the stream's arrays are copied back to private memory first: it can go on)."""
        sim = self.stream.sim
        for name in _SIM_ARRAYS:
            setattr(sim, name, np.array(getattr(sim, name)))
        geo = self.stream.geo
        if geo is not None and geo.arrays is not None:
            for k in list(geo.arrays):
                geo.arrays[k] = np.array(geo.arrays[k])
        self.header = None
        self.stream.shared = None
        for shm in self._shm:
            shm.close()
            try:
                shm.unlink()
            except FileNotFoundError:                    # (Windows: freed with its last handle)
                pass
        self._shm = []


class SharedReader:
    """Reader side: the same arrays mapped read-only; truth() and geometry() of the record so far."""

    def __init__(self, spec: dict):
        self.spec = spec
        self._shm: list = []
        self.arrays = {k: self._map(s) for k, s in spec["arrays"].items()}
        self.geo_arrays = {k: self._map(s) for k, s in spec["geo_arrays"].items()}
        self._header = self._map(spec["header"])

    def _map(self, s: tuple) -> np.ndarray:
        name, shape, dtype = s
        shm = shared_memory.SharedMemory(name=name)
        self._shm.append(shm)
        v = np.ndarray(shape, np.dtype(dtype), buffer=shm.buf)
        v.flags.writeable = False
        return v

    def header(self) -> dict:
        h = self._header.copy()
        return {"j_log": int(h[0]), "done": bool(h[1]), "epoch": int(h[2]), "geo_n": int(h[3])}

    def truth(self):
        """truth.propagate.Truth of the record so far (views; complete once the owner's run is over). The
        attitude events and the RV records are not shared (sent with the turns)."""
        from truth.propagate import Truth
        h = self.header()
        j, a, s = h["j_log"], self.arrays, self.spec
        return Truth(body=s["body"], ids=s["ids"], classes=s["classes"], t_s=a["t_log"][:j], r_km=a["r_log"][:j],
                     v_kms=a["v_log"][:j], t_appear_s=a["t_appear"], t_impact_s=a["t_impact"],
                     t_pn_start_s=a["t_pn"], miss_km=a["miss"], group_of=s["group_of"], att_ids=s["att_ids"],
                     att_t_s=a["t_log"][:j], att_q=a["att_q"][:j], att_jit=s["att_jit"], complete=h["done"])

    def geometry(self):
        """truth.geometry.Geometry of the instants whose geometry the owner computed (None: no geometry)."""
        from truth.geometry import Geometry
        if self.spec["geo_static"] is None:
            return None
        n = self.header()["geo_n"]
        kw = dict(self.spec["geo_static"])
        kw.update({k: v[:n] for k, v in self.geo_arrays.items()})
        return Geometry(**kw)

    def close(self) -> None:
        self.arrays, self.geo_arrays, self._header = {}, {}, None
        for shm in self._shm:
            shm.close()
        self._shm = []


def probe(spec: dict) -> dict:
    """Read a shared record from another process (the test of task 7): sums of what it sees."""
    rd = SharedReader(spec)
    try:
        tr, g = rd.truth(), rd.geometry()
        return {"header": rd.header(), "t_last": float(tr.t_s[-1]), "r_sum": float(np.nansum(tr.r_km)),
                "q_sum": float(np.nansum(tr.att_q)), "complete": tr.complete,
                "range_sum": float(np.nansum(g.range_km)) if g is not None else None,
                "geo_n": len(g.t_s) if g is not None else 0}
    finally:
        rd.close()
