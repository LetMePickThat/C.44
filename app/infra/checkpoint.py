#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHECKPOINT -- resume of an interrupted exact calculation (Documentation/radar/Exact_calculation_progress_specification.md,
decision P7 of the user, 7 December 2026: "each step saved as soon as it ends, so that a new run after an abort
resumes at the last phase completed").

A memoised replay: every costly part of the calculation (the plan of a sector, each assembly, the allocation's
confirmation, the reallocation, the relief, the relief's run of the mission, the saturation table, the redundancies)
is written to disk as soon as it ends; a new run of the same calculation replays the control flow and every part
already done comes back from the disk at once, so that the work starts again after the last part completed.

  - keys: hierarchical, the part's kind and its rank among the parts of that kind in the enclosing part
    ("relief#0", "assemble#3"), numbered in the order the calculation asks them (the replay asks them in the same
    order); the sectors by their content ("content|sector:<hash>"); a part that comes back from the disk is not
    entered, its inner parts are not visited; a part computed on a cancelled run is never written;
  - validity: a folder per (mission computed, parameter fingerprint, model version, options): anything else starts
    from the beginning (P7);
  - storage: <mission>.checkpoints/<validity>/ next to the mission (the tool's folder for a mission not saved),
    one pickle per part, written atomically; removed once the calculation has ended and been kept (clear());
  - only the calculation's own thread records (the threads of side_by_side pass through);
  - the values are copies taken when the part ends (pickle): a caller that changes them afterwards changes them again
    in the replay, in the same order.
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
import shutil
import threading
from typing import Any, Callable, Dict, List, Optional

_STATE = threading.local()        # the active checkpointer of this thread (None: no checkpoints)


def fingerprint(mission: dict, extra: Optional[dict] = None) -> str:
    """The validity of a set of checkpoints: the mission computed, the parameters' values stamp (audit 2 M1: not the
    cost-table fingerprint, which skips the optimiser, redundancy, confirmation, frames and Monte-Carlo settings the
    exact plan reads), the model version and the options (extra)."""
    from infra import params
    from radar.rf import radar_model as rm
    blob = json.dumps({"mission": mission, "params": params.values_stamp(params.P), "model": rm.MODEL_VERSION,
                       "extra": extra or {}}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:20]


def content_key(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


class Checkpointer:
    """The checkpoints of one calculation (root: <folder>/<validity>)."""

    def __init__(self, folder: str, validity: str, stop_after: Optional[int] = None):
        self.root = os.path.join(folder, validity)
        os.makedirs(self.root, exist_ok=True)
        self.thread = threading.get_ident()
        self.scopes: List[Dict[str, int]] = [{}]
        self.path: List[str] = []
        self.hits = 0                 # parts that came back from the disk
        self.saved = 0                # parts written by this run
        self.stop_after = stop_after  # (tests: an interruption after that many parts written)

    def _file(self, key: str) -> str:
        name = hashlib.sha1(key.encode("utf-8")).hexdigest()[:24]
        return os.path.join(self.root, name + ".pkl")

    def key(self, kind: str) -> str:
        n = self.scopes[-1].get(kind, 0)
        self.scopes[-1][kind] = n + 1
        return "/".join(self.path + [f"{kind}#{n}"])

    def load(self, key: str):
        p = self._file(key)
        if not os.path.exists(p):
            return False, None
        try:
            with open(p, "rb") as fh:
                k, value = pickle.load(fh)
            if k != key:
                return False, None
        except Exception:  # noqa: BLE001 -- an unreadable checkpoint is computed again
            return False, None
        self.hits += 1
        return True, value

    def save(self, key: str, value) -> None:
        p = self._file(key)
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "wb") as fh:
            pickle.dump((key, value), fh, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, p)
        self.saved += 1
        if self.stop_after is not None and self.saved >= self.stop_after:
            raise Interrupted(f"interrupted after {self.saved} parts (test)")


class Interrupted(BaseException):
    """A simulated interruption (tests): it stands for the process being killed, so no `except Exception` of the
    calculation may take it (15 December 2026: the relief's own `except Exception` in radar/plan/optimizer.py took it,
    the run went on without its relief, and the resume read the relief back: test_resume_after_an_interruption)."""


def active() -> Optional[Checkpointer]:
    ck = getattr(_STATE, "ck", None)
    if ck is None or ck.thread != threading.get_ident():
        return None
    return ck


def start(folder: Optional[str], validity: str, stop_after: Optional[int] = None) -> Optional[Checkpointer]:
    """The checkpointer of a calculation (folder None: none)."""
    if folder and os.path.isdir(folder):            # (the parts of another mission, parameters or model: stale)
        for d in os.listdir(folder):
            if d != validity:
                shutil.rmtree(os.path.join(folder, d), ignore_errors=True)
    _STATE.ck = Checkpointer(folder, validity, stop_after) if folder else None
    return _STATE.ck


def stop() -> None:
    _STATE.ck = None


def part(kind: str, fn: Callable[[], Any]):
    """fn() as a part of the calculation: from the disk when it was done by a former run, else computed and written.
    The parts it holds are numbered inside it."""
    ck = active()
    if ck is None:
        return fn()
    key = ck.key(kind)
    hit, value = ck.load(key)
    if hit:
        return value
    ck.path.append(key.rsplit("/", 1)[-1])
    ck.scopes.append({})
    try:
        value = fn()
    finally:
        ck.scopes.pop()
        ck.path.pop()
    ck.save(key, value)
    return value


def cached(key: str):
    """(hit, value) of a part keyed by its content (the sectors: the same content gives the same plan wherever it
    is asked); save_cached() writes it."""
    ck = active()
    if ck is None:
        return False, None
    return ck.load("content|" + key)


def save_cached(key: str, value) -> None:
    ck = active()
    if ck is not None:
        ck.save("content|" + key, value)


def saved_parts(folder: Optional[str], validity: str) -> int:
    """The parts a former run left for this calculation (0: it starts from the beginning)."""
    root = os.path.join(folder, validity) if folder else None
    if not root or not os.path.isdir(root):
        return 0
    return sum(1 for f in os.listdir(root) if f.endswith(".pkl"))


def clear(folder: Optional[str]) -> None:
    """The checkpoints of a mission removed (the calculation ended and was kept: P7)."""
    if folder and os.path.isdir(folder):
        shutil.rmtree(folder, ignore_errors=True)
