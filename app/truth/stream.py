#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STREAM -- the truth propagated while the scenario plays (phase RTT, Documentation/truth/Realtime_truth_specification.md,
user 14-15 December 2026).

TruthStream wraps truth.propagate.LiveSim: the scenario's world is advanced on demand, its record read at any moment up
to t_avail (the last recorded instant), a seek back restores the last checkpoint before the instant (sim.checkpoint_s)
and goes on from there with the same results as in one stretch. Run to the end, the stream gives propagate()'s truth
to the bit.

  t_avail       the last instant the record covers (a read at t <= t_avail is valid; interpolation reads the record
                at or before t and the next one)
  epoch         bumped by each seek back (the record after the checkpoint is rewritten: what a reader cached from
                it is stale)
  advance_to(t) advance until the record covers t (or the run is over)
  ensure(t)     the same, named for the readers: the record covers t when it returns, unless the run ended before
  seek(t)       back to the last checkpoint at or before t (a seek forward is advance_to)
  inject(ev)    a live event of the ownship (RTT-5a, truth/live_events.py): the run taken up with the scenario holding
                the event from the last checkpoint strictly before it (the record before it unchanged), epoch bumped
  cancel(id)    a live event removed the same way (one not played yet)
  events        the live events in force (a seek back drops those after its instant)
  truth()       the record so far (truth.propagate.Truth, views that grow)
  geometry()    the geometry of the record so far (truth.geometry.Geometry at every recorded instant, as the journal's),
                computed block by block as the record grows (with_geometry, RTT-1 task 4)

Task 1 of RTT-1: in the caller's thread, no worker yet (task 3), no shared memory yet (task 7).
"""
from __future__ import annotations

import sys
from typing import Callable, Optional

from truth.propagate import LiveSim, Truth


_RECORD = ("t_log", "r_log", "v_log", "att_q", "t_appear", "t_impact", "t_pn", "miss")
                                                         # (LiveSim's record arrays, kept by a rebuild: truth/shared.py)


from infra.params import P as _P  # noqa: E402

STREAM_PARALLEL = bool(_P.get("sim.stream.parallel_kernels"))   # (read at import: a module constant)


def _par_min_rows() -> Optional[int]:
    """(22 December 2026, performance) The rows from which a live stream's run uses the parallel kernels: None (the
    full computation's sim.parallel_min_rows) when sim.stream.parallel_kernels, else never. A stream advances a
    second of scenario at a time and then waits: its thousands of short parallel calls a second kept every thread of
    the pool awake (TEST_MOON_MASS_RAID at x10, 32 logical cores: 882 s of CPU for 62 s of play, the engine's own
    thread 51 s of them); the kernels give the same bits serial or parallel."""
    return None if STREAM_PARALLEL else sys.maxsize


class TruthStream:
    """The scenario's truth advanced on demand (RTT-1 task 1)."""

    def __init__(self, sc: dict, with_geometry: bool = False):
        self.base_sc = sc                                # the scenario as loaded (the live events not in it)
        self.sc = sc                                     # the scenario run: base_sc with the live events
        self.events: list = []                           # the live events in force (RTT-5a), in their order
        self.sim = LiveSim(sc, par_min_rows=_par_min_rows())
        self.target_supply = None                        # (RV-3) the RV targets' state supplier, re-set on a rebuild
        self.rv_lost = None                              # (RV-4) its lost callback (the self-destruct instants)
        self.duration = self.sim.duration
        self.epoch = 0
        self.geo: Optional[GeometryStream] = GeometryStream(self) if with_geometry else None
        self.shared = None                               # truth.shared.SharedRecord, when the record is shared (task 7)

    def set_target_supply(self, supply, lost=None) -> None:
        """(RV-3) The supplier of the launched RVs' target states (LiveSim.set_target_supply), kept and re-set on
        the new world of every rebuild (a seek back, a live event taken up). lost (RV-4): the self-destruct
        callback, kept the same way."""
        self.target_supply = supply
        self.rv_lost = lost
        self.sim.set_target_supply(supply, lost)

    # ------------------------------------------------------------------ state
    @property
    def t_avail(self) -> float:
        """The last instant the record covers (s)."""
        return float(self.sim.t_log[self.sim.j_log - 1])

    @property
    def done(self) -> bool:
        """The run is over (end date reached or the ship lost): the record will not grow any more."""
        return bool(self.sim.done)

    @property
    def t_sim(self) -> float:
        """The time of the propagated states (at or after t_avail, by less than one record interval)."""
        return float(self.sim.t)

    # ------------------------------------------------------------------ advance
    def advance_to(self, t: float) -> float:
        """Advance until the record can be read at t (t_avail > t: the next record exists) or the run is over;
        returns t_avail."""
        sim = self.sim
        t = min(float(t), self.duration)
        while not sim.done and self.t_avail < t + 1e-9:   # (t_avail > t: a rate at t reads the next record too)
            sim.advance_to(max(t, sim.t + sim.dt))       # (the record lags the states by up to one log step)
        if self.geo is not None:
            self.geo.update()
        if self.shared is not None:
            self.shared.publish()
        return self.t_avail

    def ensure(self, t: float) -> bool:
        """The record can be read at t when this returns True; False when the run ended before t (ship lost)."""
        got = self.advance_to(t)
        return got > t + 1e-9 or (self.done and got >= min(float(t), self.duration) - 1e-9)

    # ------------------------------------------------------------------ seek
    def seek(self, t: float) -> float:
        """Back to the last checkpoint at or before t when t is behind the propagated time (the record after it
        dropped, epoch bumped); forward: advance_to(t). The live events after t are dropped (the operator's actions
        after a seek back belonged to the history played over again). Returns t_avail."""
        t = max(0.0, min(float(t), self.duration))
        later = [e for e in self.events if e["t_s"] > t + 1e-9]
        if later:
            keep = [e for e in self.events if e["t_s"] <= t + 1e-9]
            self._rebuild(keep, min(e["t_s"] for e in later))
        sim = self.sim
        if t < sim.t - 1e-9:
            ck = sim.checkpoint_before(t)
            sim.restore(ck)
            self.epoch += 1
            if self.geo is not None:
                self.geo.truncate(sim.j_log)
        return self.advance_to(t)

    # ------------------------------------------------------------------ live events (RTT-5a)
    def inject(self, ev: dict, upto: Optional[float] = None) -> float:
        """The live event ev (truth/live_events.py, its effective instant t_s set by the caller) in the run: the
        scenario with it taken up from the last checkpoint strictly before t_s (the record before t_s unchanged, the
        run after it the run of the scenario holding the event from the start), epoch bumped, then advanced up to
        upto (default: the record's end before the event, so that the readers lose nothing). Raises ValueError with
        the problems when the event cannot be added. RTT-5a3: a REMOVE takes an item of the run away (cut short for
        a burn under way). Returns t_avail."""
        from truth import live_events as le
        err = (le.check_remove(self.base_sc, self.events, ev) if ev.get("kind") == le.REMOVE   # (RTT-5a3)
               else le.check(self.sc, ev))
        if err:
            raise ValueError("; ".join(err))
        if any(e["id"] == ev["id"] for e in self.events):
            raise ValueError(f"a live event numbered {ev['id']} is already in the run")
        back = self.t_avail
        self._rebuild(self.events + [dict(ev)], float(ev["t_s"]))
        return self.advance_to(back if upto is None else upto)

    def cancel(self, eid: int, upto: Optional[float] = None) -> float:
        """The live event numbered eid removed (taken up from the checkpoint strictly before it, as inject); raises
        KeyError when there is none. Returns t_avail."""
        ev = next((e for e in self.events if e["id"] == eid), None)
        if ev is None:
            raise KeyError(eid)
        back = self.t_avail
        self._rebuild([e for e in self.events if e["id"] != eid], float(ev["t_s"]))
        return self.advance_to(back if upto is None else upto)

    def _rebuild(self, events: list, t_change: float) -> None:
        """The run of base_sc with events, taken up from the last checkpoint strictly before t_change (a checkpoint
        at t_change has applied that instant's events: sim/live.resume), the checkpoints before it kept. The same
        rows: the record arrays are kept (the same objects: they may live in shared memory, truth/shared.py). DW-1
        (dynamic world, user 15 December 2026): rows added (an RV launched, an object or a group appearing): the new
        run's own record, its past copied row by row from the former one (LiveSim.restore with source: the new rows
        empty before their appearance, as in a run holding them from the start)."""
        from truth import live_events as le
        old = self.sim
        sc = le.apply_all(self.base_sc, events)
        new = LiveSim(sc, third=old.third, par_min_rows=old.par_min_rows)
        ck = old.checkpoint_before(t_change - 1e-6)
        same = [w.id for w in new.rows] == [w.id for w in old.rows]
        if same:
            for name in _RECORD:
                setattr(new, name, getattr(old, name))
            new.checkpoints = [c for c in old.checkpoints if c["t"] <= ck["t"] + 1e-9]
            new.restore(ck)
        else:                                            # (a shared record: a new generation at publish, DW-2)
            new.restore(ck, source=old)
        self.sim, self.sc, self.events = new, sc, list(events)
        if self.target_supply is not None:               # (RV-3: the new world feeds its RVs the same way)
            new.set_target_supply(self.target_supply, self.rv_lost)
        self.epoch += 1
        if self.geo is not None:
            self.geo.prep = None                         # (prepared on the scenario: taken again)
            if same:
                self.geo.truncate(new.j_log)
            else:
                self.geo.remap(new.j_log)
        if self.shared is not None:
            self.shared.publish()

    # ------------------------------------------------------------------ read
    def truth(self) -> Truth:
        """The record so far (views of the record arrays): readable strictly before t_avail while the run goes on
        (Truth.complete False: a read at or past it raises TruthAhead or is bounded, propagate.AHEAD_MODE), up to
        its end once done."""
        import dataclasses
        return dataclasses.replace(self.sim.truth(), complete=bool(self.sim.done))

    def geometry(self):
        """The geometry of the record so far (with_geometry; views valid up to t_avail)."""
        return self.geo.view()

    def checkpoint_t(self, t: float) -> Optional[float]:
        """The instant of the checkpoint a seek to t would restore (None when t is ahead of the propagated time)."""
        if t >= self.sim.t - 1e-9:
            return None
        return float(self.sim.checkpoint_before(t)["t"])


# ---------------------------------------------------------------------- the geometry block by block (RTT-1 task 4)
class GeometryStream:
    """The geometry (truth.geometry.geometry) of a stream's recorded instants, computed for each new block of records
    as the record grows and kept in arrays sized for the whole run (the record's own size): the same values as the
    geometry of the whole record computed at once (journal, sim/run.py). An instant's geometry is computed once the
    next record exists (the ship's rotation and the attitudes interpolate up to it): it covers t_avail minus one
    record interval while the run goes on, t_avail at its end (t_geo)."""

    def __init__(self, stream: "TruthStream"):
        self.stream = stream
        self.n = 0                                       # records whose geometry is computed
        self.arrays: Optional[dict] = None
        self.static: Optional[dict] = None
        self.prep = None                                 # truth.geometry.geometry_prep (taken again for other rows)
        self.cuts: list = []                             # the record indices of the seeks back (readers that build
                                                         # on the geometry drop what follows the lowest new one)

    def _alloc(self, g) -> None:
        import dataclasses
        import numpy as np
        n_log = len(self.stream.sim.t_log)               # (the record's capacity: both grow, DW-2)
        self.arrays, self.static = {}, {}
        for f in dataclasses.fields(g):
            v = getattr(g, f.name)
            if isinstance(v, np.ndarray) and f.name != "rcs_offset_db" and v.ndim >= 1:
                a = np.empty((n_log,) + v.shape[1:], v.dtype)
                self.arrays[f.name] = a
            else:
                self.static[f.name] = v

    def update(self) -> None:
        """The geometry of the records written since the last call."""
        from truth import geometry as geo
        sim = self.stream.sim
        j = sim.j_log if sim.done else sim.j_log - 1    # (an instant's geometry interpolates the ship's rotation and
        if j <= self.n:                                  # the attitudes up to the next record: wait for it)
            return
        tr = self.stream.truth()                         # (its instants up to the record before the last: readable)
        if self.prep is None:                            # (per object, once per stream: RTT-1, 15 December 2026)
            self.prep = geo.geometry_prep(self.stream.sc, tr)
        g = geo.geometry(self.stream.sc, tr, sim.t_log[self.n:j], prep=self.prep)
        if self.arrays is None:
            self._alloc(g)
        self._grow(j)
        for k, a in self.arrays.items():
            v = getattr(g, k)
            if v is not None:
                a[self.n:j] = v
        self.n = j

    def _grow(self, j: int) -> None:
        """DW-2: the arrays' capacity at least j instants (doubled; replaced: a shared record takes a generation)."""
        import numpy as np
        n = len(next(iter(self.arrays.values())))
        if j <= n:
            return
        m = max(j, 2 * n, len(self.stream.sim.t_log))
        for k, a in list(self.arrays.items()):
            out = np.empty((m,) + a.shape[1:], a.dtype)
            out[:n] = a
            self.arrays[k] = out

    # (fields of the ship and the bodies: not per object)
    _SHIP_FIELDS = ("t_s", "ship_m", "body_dir_ship", "body_range_km", "body_radius_deg", "body_face",
                    "body_theta_deg", "ship_shadow")

    def remap(self, j: int) -> None:
        """DW-2 (dynamic world): the run's rows changed (a body added) and its record kept up to j: the geometry
        computed up to there kept by object id, a new object's columns those of an object that does not exist yet
        (the geometry of the scenario holding it from the start: it appears later); prepared again."""
        import numpy as np
        from truth import geometry as geo
        self.prep = None
        if self.arrays is None:
            self.n = 0
            return
        keep = min(self.n, j)
        tr = self.stream.truth()
        self.prep = geo.geometry_prep(self.stream.sc, tr)
        g0 = geo.geometry(self.stream.sc, tr, self.stream.sim.t_log[:1], prep=self.prep)   # (t = 0: before any
        old_ids = {oid: c for c, oid in enumerate(self.static["ids"])}                    # live body)
        cols = [(c, old_ids.get(oid)) for c, oid in enumerate(g0.ids)]
        cap = max(len(next(iter(self.arrays.values()))), len(self.stream.sim.t_log))
        arrays, old = {}, self.arrays
        self._alloc(g0)
        for k in self.arrays:
            v0, a = getattr(g0, k), old.get(k)
            out = np.empty((cap,) + v0.shape[1:], v0.dtype)
            if a is not None and keep:
                if k in self._SHIP_FIELDS:
                    out[:keep] = a[:keep]
                else:
                    for c, oc in cols:
                        out[:keep, c] = a[:keep, oc] if oc is not None else v0[0, c]
            arrays[k] = out
        self.arrays = arrays
        self.n = keep
        self.cuts.append(keep)

    @property
    def t_geo(self) -> float:
        """The last instant whose geometry is computed (-inf: none yet)."""
        return float(self.stream.sim.t_log[self.n - 1]) if self.n else float("-inf")

    def truncate(self, j: int) -> None:
        """A seek back: the geometry after the record j dropped (computed again as the record grows)."""
        self.n = min(self.n, j)
        self.cuts.append(self.n)

    def view(self):
        """truth.geometry.Geometry of the records computed so far (views of the arrays)."""
        from truth.geometry import Geometry
        if self.arrays is None:
            self.update()
        n = self.n
        kw = dict(self.static)
        kw.update({k: a[:n] for k, a in self.arrays.items()})
        return Geometry(**kw)


# ---------------------------------------------------------------------- kernels warmed up at load (RTT-1 task 2)
def _warm_scenario(n_rv: int) -> dict:
    """A short scenario that goes through the compiled kernels of the propagation (truth/fast.py): a ship launching
    n_rv RVs at a target that burns in a turning frame then inertially, a group of n_rv standalone guided RVs;
    n_rv >= sim.parallel_min_rows takes the parallel kernels, fewer the serial ones."""
    from truth import scenario as scn
    sc = {"meta": {"name": "warm-up", "epoch_utc": "2050-01-01T00:00:00Z", "duration_s": 20.0},
          "ship": {"orbit": {"type": "elements", "a_km": 7000.0, "e": 0.0, "i_deg": 51.6, "raan_deg": 0.0,
                             "argp_deg": 0.0, "nu_deg": 0.0},
                   "launches": [{"t_s": 1.0, "n": n_rv, "target": "K1", "block": "auto"}]},
          "objects": [{"id": "K1", "class": "SHIP",
                       "state": {"type": "relative", "range_km": 300.0, "phi_deg": 0.0, "eps_deg": 90.0,
                                 "v_close_mps": 2000.0},
                       "manoeuvres": [{"type": "burn", "t_s": 0.0, "duration_s": 5.0, "accel_mps2": [0.0, 0.0, 1.0],
                                       "frame": "rtn"},
                                      {"type": "burn", "t_s": 5.0, "duration_s": 5.0, "accel_mps2": [0.0, 1.0, 0.0],
                                       "frame": "inertial"}]}],
          "groups": [{"id": "G1", "class": "RV", "n": n_rv, "around": "K1", "pos_sigma_m": 500.0,
                      "vel_sigma_mps": 5.0, "manoeuvres": [{"type": "pn", "t_s": 0.0}]}]}
    return scn.normalise(sc)


_WARM = {"done": False, "s": 0.0}


def warm_up(force: bool = False) -> float:
    """Run the warm-up scenarios once per process (serial and parallel kernels), so that no compilation (a new code
    version or install: several seconds) and no cache load falls in the play; returns the seconds it took (0 when
    already done)."""
    import time
    from truth import fast
    if (_WARM["done"] and not force) or not fast.USE_NUMBA:
        return 0.0
    from truth import propagate as prop
    t0 = time.perf_counter()
    for n in (2, max(2, prop.PARALLEL_MIN_ROWS)):
        LiveSim(_warm_scenario(n)).run()
    _WARM["done"], _WARM["s"] = True, time.perf_counter() - t0
    return _WARM["s"]


# ---------------------------------------------------------------------- the worker (RTT-1 task 3)
def stream_settings() -> dict:
    """The Player's side of [sim.stream] (RTT-3/4): in_player (the engine process owns the truth, propagated live),
    lookahead_s (the display's record ahead of the played instant), display_refresh_ms (the view's growth period)."""
    from infra.params import P
    return {"in_player": bool(P.get("sim.stream.in_player")),
            "lookahead_s": float(P.get("sim.stream.lookahead_s")),
            "display_refresh_ms": float(P.get("sim.stream.display_refresh_ms"))}


class StreamWorker:
    """A TruthStream advanced in a thread of its own so that its record stays sim.stream.lead_s ahead of the played
    instant (set_play), sim.stream.chunk_s at a time, waiting sim.stream.idle_ms when the lead is reached. The
    readers read the record without the lock (it only grows past t_avail; a seek back bumps the epoch). lag: the
    lead under sim.stream.lead_min_s while the run goes on (the play clock waits, TRUTH LAG). The numba kernels
    release the GIL (nogil), the parallel ones run under fast.PAR_LOCK."""

    def __init__(self, stream: TruthStream, lead_s: Optional[float] = None, chunk_s: Optional[float] = None):
        import threading
        from infra.params import P
        self.stream = stream
        self.lead_s = float(P.get("sim.stream.lead_s") if lead_s is None else lead_s)
        self.lead_min_s = float(P.get("sim.stream.lead_min_s"))
        self.chunk_s = float(P.get("sim.stream.chunk_s") if chunk_s is None else chunk_s)
        self.idle_s = 1e-3 * float(P.get("sim.stream.idle_ms"))
        self.lock = threading.RLock()                    # around every change of the stream
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._paused = False
        self.t_play = 0.0
        self.error: Optional[BaseException] = None
        self.cap_fn: Optional[Callable[[], Optional[float]]] = None
                                                         # (audit 5 C1, RV feed) the stream computes up to this
                                                         # truth instant at most while it answers a value; None
                                                         # from it: no gate (the owner sets it, e.g. the RV
                                                         # feed's horizon while a track-sourced RV is in flight)
        self._thread = threading.Thread(target=self._run, name="truth-stream", daemon=True)

    # ------------------------------------------------------------------ control
    def start(self) -> "StreamWorker":
        self._thread.start()
        return self

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread.is_alive():
            self._thread.join(timeout)

    @property
    def alive(self) -> bool:
        return self._thread.is_alive()

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False
        self._wake.set()

    def set_play(self, t: float) -> None:
        """The played instant (the radar engine's): the worker keeps the record lead_s ahead of it."""
        self.t_play = float(t)
        self._wake.set()

    def seek(self, t: float) -> float:
        """A seek of the play to t: the stream back to its checkpoint before t (or on to t), the played instant
        set; returns t_avail."""
        with self.lock:
            got = self.stream.seek(t)
        self.set_play(t)
        return got

    def ensure(self, t: float) -> bool:
        """The record can be read at t when this returns True (advanced here, in the caller's thread, if the worker
        is behind); False when the run ended before t."""
        if self.stream.t_avail > t + 1e-9:
            return True
        with self.lock:
            return self.stream.ensure(t)

    # ------------------------------------------------------------------ state
    @property
    def target(self) -> float:
        target = min(self.t_play + self.lead_s, self.stream.duration)
        if self.cap_fn is not None:                      # (audit 5 C1: the feed's horizon while it gates)
            cap = self.cap_fn()
            if cap is not None:
                target = min(target, cap)
        return target

    @property
    def lead(self) -> float:
        return self.stream.t_avail - self.t_play

    @property
    def lag(self) -> bool:
        """TRUTH LAG: the record less than lead_min_s ahead of the played instant while the run goes on."""
        st = self.stream
        return not st.done and self.lead < min(self.lead_min_s, st.duration - self.t_play) - 1e-9

    # ------------------------------------------------------------------ the thread
    def _run(self) -> None:
        st = self.stream
        try:
            while not self._stop.is_set():
                if self._paused or st.done or st.t_avail >= self.target - 1e-9:
                    self._wake.wait(self.idle_s)
                    self._wake.clear()
                    continue
                with self.lock:
                    st.advance_to(min(st.t_avail + self.chunk_s, self.target))
        except BaseException as e:                       # (kept for the owner: the play shows it, never silent)
            self.error = e
