#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CALC_PROCESS -- the mission preparation's plan calculation in a process of its own, stopped at once on Cancel (user,
11 December 2026: "the cancel that waits for the end of the step in progress is too long; on Cancel ask for a
confirmation; if yes, stop the calculations immediately").

A thread cannot be stopped from outside in Python, so the calculation (core.plan.optimizer.run: REFERENCE, RULES
STANDARD or RULES LIGHT) runs in one calculation process, kept between calculations (its caches stay warm: the
second plan of a mission is much faster than the first), with its own pool of worker processes. A stop kills that
process and every process it started (psutil, the whole tree), at once; the next calculation starts a fresh one (a
cold start: the first plan pays the imports and the caches again). The parts already done stay on disk
(core/infra/checkpoint.py writes each part atomically): the next calculation of the same mission resumes after them.

  CalcServer.run(mission, progress_file, checkpoint_dir, on_event, stop) -> result
      the mission computed in the calculation process; on_event(kind, *args) receives ("progress", done, total, id)
      and ("stage", text) as they come; stop() is polled every 0.1 s: True kills the process tree and returns
      {"cancelled": True, "sectors": [], "warnings": ["stopped at once"]}. RuntimeError when the process fails or dies.
  server()   the calculation process of this application (one; started on first use)
  shutdown() the calculation process and its workers killed (application exit)
No Qt here.
"""
from __future__ import annotations

import atexit
import multiprocessing
import threading
from typing import Callable, Optional

POLL_S = 0.1                     # stop polled this often while the calculation runs


def _serve(conn) -> None:
    """The calculation process: one mission at a time, its events sent back as they come."""
    from core.plan import optimizer as mo
    while True:
        try:
            msg = conn.recv()
        except EOFError:
            return
        if msg is None:
            return
        try:
            if msg[0] == "mission_plans":                 # every plan of the mission (sim/mission_plans.compute)
                from sim import mission_plans as mps
                _op, path, kind = msg
                res = mps.compute(path, kind, progress_cb=lambda d, n, s: conn.send(("progress", d, n, s)),
                                  stage_cb=lambda text: conn.send(("stage", text)))
                conn.send(("done", res))
                continue
            mission, progress_file, checkpoint_dir = msg
            res = mo.run(mission, progress_cb=lambda d, n, s: conn.send(("progress", d, n, s)),
                         stage_cb=lambda text: conn.send(("stage", text)), progress_file=progress_file,
                         checkpoint_dir=checkpoint_dir)
            conn.send(("done", res))
        except Exception as exc:  # noqa: BLE001 -- surfaced to the window
            conn.send(("failed", f"{type(exc).__name__}: {exc}"))


def _kill_tree(pid: int) -> None:
    """The process pid and every process it started, killed at once."""
    import psutil
    try:
        root = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return
    procs = root.children(recursive=True) + [root]
    for p in procs:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=5)


class CalcServer:
    def __init__(self):
        self._proc = None
        self._conn = None
        self._lock = threading.Lock()

    def _start(self) -> None:
        ctx = multiprocessing.get_context("spawn")
        parent, child = ctx.Pipe()
        # (not daemonic: it starts its own pool of workers; it ends when its pipe closes, and is killed at exit)
        self._proc = ctx.Process(target=_serve, args=(child,), name="radar-calculation", daemon=False)
        self._proc.start()
        child.close()
        self._conn = parent

    def kill(self) -> None:
        """The calculation process and its workers killed (the next run starts a fresh one)."""
        if self._proc is not None and self._proc.is_alive():
            _kill_tree(self._proc.pid)
        if self._conn is not None:
            try:
                self._conn.close()
            except OSError:
                pass
        self._proc, self._conn = None, None

    def run(self, mission: dict, progress_file: Optional[str], checkpoint_dir: Optional[str],
            on_event: Callable[..., None], stop: Callable[[], bool]) -> dict:
        return self._call((mission, progress_file, checkpoint_dir), on_event, stop,
                          {"cancelled": True, "sectors": [], "warnings": ["stopped at once (Cancel)"]})

    def mission_plans(self, path: str, kind: str, on_event: Callable[..., None], stop: Callable[[], bool]) -> dict:
        """Every plan of the work file at path (sim/mission_plans.compute, Mission_plans_specification.md), of type
        kind; a stop keeps the instants already done on disk (the next calculation resumes after them)."""
        return self._call(("mission_plans", path, kind), on_event, stop, {"cancelled": True, "complete": False})

    def _call(self, msg, on_event: Callable[..., None], stop: Callable[[], bool], cancelled: dict) -> dict:
        with self._lock:
            if self._proc is None or not self._proc.is_alive():
                self._start()
            self._conn.send(msg)
            while True:
                if stop():
                    self.kill()
                    return dict(cancelled)
                try:
                    ready = self._conn.poll(POLL_S)
                except (EOFError, OSError):
                    ready = True
                if not ready:
                    if not self._proc.is_alive():
                        self.kill()
                        raise RuntimeError("the calculation process ended without a result (out of memory?)")
                    continue
                try:
                    msg = self._conn.recv()
                except (EOFError, OSError):
                    self.kill()
                    raise RuntimeError("the calculation process ended without a result (out of memory?)")
                kind = msg[0]
                if kind == "done":
                    return msg[1]
                if kind == "failed":
                    raise RuntimeError(msg[1])
                on_event(*msg)


_SERVER: Optional[CalcServer] = None


def server() -> CalcServer:
    global _SERVER
    if _SERVER is None:
        _SERVER = CalcServer()
    return _SERVER


def shutdown() -> None:
    if _SERVER is not None:
        _SERVER.kill()


atexit.register(shutdown)
