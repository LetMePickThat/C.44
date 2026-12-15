#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHARED -- a truth stream's record in shared memory (RTT-1 task 7, user 15 December 2026;
Documentation/truth/Realtime_truth_specification.md section 3.2): the simulation process owns the stream and writes
its record; a display process maps the same arrays read-only and builds the Truth / Geometry of the record so far.

DW-2 (dynamic world, user 15 December 2026, G4): the record has no size fixed in advance (its time axis grows by
chunks, rows are added by live events: truth/stream.py), so the shared blocks come in generations. Each time the
stream's arrays are replaced (grown, or a run with other rows), publish() moves them into new blocks, writes the
generation's spec (pickled) in a block named <base>_g<generation> and bumps the generation in the header (a block of
its own, the same for the whole play). A reader that sees a new generation in the header maps it; the owner keeps the
last two generations (a reader between the header and the blocks finds them), the older ones released.

  SharedRecord(stream)  owner side: moves the arrays, publish(), spec() (picklable: to send to the reader), close()
  SharedReader(spec)    reader side: header(), truth(), geometry(), close()
"""
from __future__ import annotations

import os
import pickle
import secrets
from multiprocessing import shared_memory
from typing import Dict, Optional

import numpy as np

_SIM_ARRAYS = ("t_log", "r_log", "v_log", "att_q", "t_appear", "t_impact", "t_pn", "miss")
_HEADER = ("j_log", "done", "epoch", "geo_n", "gen")
_KEEP_GENS = 2                                           # (G4: the last two generations kept by the owner)


def _to_shared(a: np.ndarray, keep: list) -> tuple:
    """A shared-memory copy of a (its block kept in keep), (view, (name, shape, dtype))."""
    shm = shared_memory.SharedMemory(create=True, size=max(1, a.nbytes))
    keep.append(shm)
    v = np.ndarray(a.shape, a.dtype, buffer=shm.buf)
    v[...] = a
    return v, (shm.name, a.shape, a.dtype.str)


def _release(blocks: list, unlink: bool) -> list:
    """Close (and unlink) the blocks; those still viewed by an array in this process are returned (tried again
    later)."""
    left = []
    for shm in blocks:
        try:
            shm.close()
        except BufferError:                              # (an array of this process still views it)
            left.append(shm)
            continue
        if unlink:
            try:
                shm.unlink()
            except FileNotFoundError:                    # (Windows: freed with its last handle)
                pass
    return left


class SharedRecord:
    """Owner side: the stream's record (and geometry, when it has one) in shared memory, by generations (DW-2)."""

    def __init__(self, stream):
        self.stream = stream
        self.base = f"rtt{os.getpid():x}{secrets.token_hex(4)}"
        self.gen = 0
        self._gens: list = []                            # the blocks of the generations kept (oldest first)
        self._stale: list = []                           # blocks released but still viewed here (tried again)
        self._sim_views: Dict[str, np.ndarray] = {}
        self._geo_views: Dict[str, np.ndarray] = {}
        self._hblock: list = []
        self.header, self.header_spec = _to_shared(np.zeros(len(_HEADER)), self._hblock)
        stream.shared = self                             # (the stream publishes after each advance and seek)
        self.publish()

    # ------------------------------------------------------------------ generations
    def _changed(self) -> bool:
        sim, geo = self.stream.sim, self.stream.geo
        if any(getattr(sim, k) is not self._sim_views.get(k) for k in _SIM_ARRAYS):
            return True
        ga = geo.arrays if geo is not None and geo.arrays is not None else {}
        return set(ga) != set(self._geo_views) or any(a is not self._geo_views[k] for k, a in ga.items())

    def _share(self) -> None:
        """A new generation: the stream's arrays moved into new blocks, its spec written, the older ones released."""
        keep: list = []
        sim, geo = self.stream.sim, self.stream.geo
        arrays, geo_arrays, geo_static = {}, {}, None
        self._sim_views, self._geo_views = {}, {}
        for name in _SIM_ARRAYS:
            v, spec = _to_shared(getattr(sim, name), keep)
            setattr(sim, name, v)
            arrays[name], self._sim_views[name] = spec, v
        if geo is not None and geo.arrays is not None:
            for k, a in list(geo.arrays.items()):
                v, spec = _to_shared(a, keep)
                geo.arrays[k] = v
                geo_arrays[k], self._geo_views[k] = spec, v
            geo_static = dict(geo.static)
        rows = sim.rows
        spec = {"arrays": arrays, "geo_arrays": geo_arrays, "geo_static": geo_static, "body": sim.body,
                "ids": [w.id for w in rows], "classes": [w.cls for w in rows], "group_of": [w.group for w in rows],
                "att_ids": [rows[i].id for i in sim.att_cols], "att_jit": sim._att_jit()}
        blob = pickle.dumps(spec, protocol=pickle.HIGHEST_PROTOCOL)
        self.gen += 1
        shm = shared_memory.SharedMemory(create=True, name=f"{self.base}_g{self.gen}", size=8 + len(blob))
        shm.buf[:8] = len(blob).to_bytes(8, "little")
        shm.buf[8:8 + len(blob)] = blob
        keep.append(shm)
        self._gens.append(keep)
        while len(self._gens) > _KEEP_GENS:
            self._stale += self._gens.pop(0)
        self._stale = _release(self._stale, unlink=True)

    def publish(self) -> None:
        """The record's state for the readers (after each advance; the data are written before): a new generation
        first when the stream's arrays were replaced."""
        if self._changed():
            self._share()
        elif self._stale:
            self._stale = _release(self._stale, unlink=True)
        st = self.stream
        geo = st.geo
        self.header[:] = (st.sim.j_log, float(st.sim.done), st.epoch, geo.n if geo is not None else 0, self.gen)

    def spec(self) -> dict:
        """What a reader needs to attach (picklable; the same for the whole play: the generations are found from
        the header)."""
        return {"base": self.base, "header": self.header_spec}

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
        self._sim_views, self._geo_views = {}, {}
        self.stream.shared = None
        blocks = [b for g in self._gens for b in g] + self._stale + self._hblock
        self._gens, self._hblock = [], []
        self._stale = _release(blocks, unlink=True)


class SharedReader:
    """Reader side: the same arrays mapped read-only, the generation the header names; truth() and geometry() of
    the record so far."""

    def __init__(self, spec: dict):
        self.base = spec["base"]
        self._hblock: list = []
        self._header = self._map(spec["header"], self._hblock)
        self.gen = 0
        self.spec: Optional[dict] = None
        self.arrays: Dict[str, np.ndarray] = {}
        self.geo_arrays: Dict[str, np.ndarray] = {}
        self._gens: list = []
        self._stale: list = []
        self.header()

    @staticmethod
    def _map(s: tuple, keep: list) -> np.ndarray:
        name, shape, dtype = s
        shm = shared_memory.SharedMemory(name=name)
        keep.append(shm)
        v = np.ndarray(shape, np.dtype(dtype), buffer=shm.buf)
        v.flags.writeable = False
        return v

    def _attach(self, gen: int) -> bool:
        """Map the generation gen; False when the owner has already released it (read the header again)."""
        try:
            shm = shared_memory.SharedMemory(name=f"{self.base}_g{gen}")
        except FileNotFoundError:
            return False
        try:
            n = int.from_bytes(bytes(shm.buf[:8]), "little")
            spec = pickle.loads(bytes(shm.buf[8:8 + n]))
        finally:
            shm.close()
        keep: list = []
        try:
            arrays = {k: self._map(s, keep) for k, s in spec["arrays"].items()}
            geo_arrays = {k: self._map(s, keep) for k, s in spec["geo_arrays"].items()}
        except FileNotFoundError:
            _release(keep, unlink=False)
            return False
        self.spec, self.arrays, self.geo_arrays, self.gen = spec, arrays, geo_arrays, gen
        self._gens.append(keep)
        while len(self._gens) > _KEEP_GENS:             # (the older ones closed once no view of this process holds
            self._stale += self._gens.pop(0)            #  them any more)
        self._stale = _release(self._stale, unlink=False)
        return True

    def header(self) -> dict:
        """The record's state now; the generation it names mapped first (DW-2)."""
        for _ in range(100):
            h = self._header.copy()
            gen = int(h[4])
            if gen == self.gen or self._attach(gen):
                return {"j_log": int(h[0]), "done": bool(h[1]), "epoch": int(h[2]), "geo_n": int(h[3]), "gen": gen}
        raise RuntimeError("shared record: no generation could be mapped")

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
        """truth.geometry.Geometry of the instants whose geometry the owner computed (None: no geometry yet)."""
        from truth.geometry import Geometry
        n = self.header()["geo_n"]
        if self.spec["geo_static"] is None:
            return None
        kw = dict(self.spec["geo_static"])
        kw.update({k: v[:n] for k, v in self.geo_arrays.items()})
        return Geometry(**kw)

    def close(self) -> None:
        self.arrays, self.geo_arrays, self._header = {}, {}, None
        blocks = [b for g in self._gens for b in g] + self._stale + self._hblock
        self._gens, self._hblock = [], []
        self._stale = _release(blocks, unlink=False)


def probe(spec: dict) -> dict:
    """Read a shared record from another process (the test of task 7): sums of what it sees."""
    rd = SharedReader(spec)
    tr = g = None
    try:
        tr, g = rd.truth(), rd.geometry()
        return {"header": rd.header(), "t_last": float(tr.t_s[-1]), "r_sum": float(np.nansum(tr.r_km)),
                "q_sum": float(np.nansum(tr.att_q)), "complete": tr.complete, "ids": list(tr.ids),
                "range_sum": float(np.nansum(g.range_km)) if g is not None else None,
                "geo_n": len(g.t_s) if g is not None else 0}
    finally:
        del tr, g
        rd.close()
