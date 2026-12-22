#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PARAMS -- loader of radar_system.toml, the single source of every radar-system value and tool setting.

Every module reads its values here (P.get("band.S.p_pk_trm_w")) instead of holding its own constants, so a change of the
radar architecture is one edit in the file. The file is read once per process, at the first import; worker processes
of the optimiser read the same file (RADAR_PARAMS is inherited from the parent environment).

  P = load()                   the file named by RADAR_PARAMS, else radar_system.toml at the repository root
  P.get("detection.pfa")       a value (KeyError naming the file if missing)
  P.meta("detection.pfa")      the whole entry: Param(value, unit, status, source, date)
  P.section("band.S.losses_db") the values of one section, in file order

Entry of a system section: name = { value = ..., unit = "...", status = "V" | "D" | "?", source = "...", date = "..." }
(all five keys required). [tool.*] sections may give a bare value.

Trace of the readers (step 5.6, parameter traceability, user 29 November 2026): with RADAR_PARAM_TRACE=<directory>,
every read records which module and function read which entry; each process appends each new (entry, module,
function) once to <directory>/<pid>.jsonl at the moment it first occurs, so worker processes that end without a normal
exit lose nothing. A read at the top level of a module (a module constant) is recorded with the function "<module>".
Off by default (one test of a module variable per read). The full test pass N3 sets it; tools/gen_param_trace.py
assembles the files into Documentation/reference/Parameter_traceability.md.
"""
from __future__ import annotations

import json
import os
import sys
import tomllib
from dataclasses import dataclass
from typing import Any, Dict, Iterator, Optional, Tuple

PARAMS_ENV = "RADAR_PARAMS"
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "radar_system.toml")
STATUSES = ("V", "D", "?")
_ENTRY_KEYS = ("value", "unit", "status", "source", "date")
TRACE_ENV = "RADAR_PARAM_TRACE"
_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_THIS_FILE = os.path.abspath(__file__)


class ParamError(ValueError):
    pass


@dataclass(frozen=True)
class Param:
    path: str
    value: Any
    unit: str = ""
    status: str = ""
    source: str = ""
    date: str = ""


class Params:
    def __init__(self, entries: Dict[str, Param], path: str):
        self._entries = entries
        self.path = path
        self.read_keys: set = set()     # keys the code has read (the test bench flags entries nothing reads)
        trace_dir = os.environ.get(TRACE_ENV)
        self._trace_file = os.path.join(trace_dir, f"{os.getpid()}.jsonl") if trace_dir else None
        self._trace_seen: set = set()
        if trace_dir:
            os.makedirs(trace_dir, exist_ok=True)

    def _trace(self, keys) -> None:
        """Record the reader of keys (the first frame outside this file): module path relative to app/, function."""
        f = sys._getframe(2)
        while f is not None and os.path.abspath(f.f_code.co_filename) == _THIS_FILE:
            f = f.f_back
        if f is None:
            return
        fn = os.path.abspath(f.f_code.co_filename)
        mod = os.path.relpath(fn, _APP_DIR).replace(os.sep, "/") if fn.startswith(_APP_DIR) else os.path.basename(fn)
        func = f.f_code.co_name
        new = [(k, mod, func) for k in keys if (k, mod, func) not in self._trace_seen]
        if not new:
            return
        self._trace_seen.update(new)
        try:
            with open(self._trace_file, "a", encoding="utf-8") as fh:
                for k, m, fu in new:
                    fh.write(json.dumps({"key": k, "module": m, "function": fu}) + "\n")
        except OSError:          # a trace that cannot be written never stops a calculation
            pass

    def get(self, key: str) -> Any:
        return self.meta(key).value

    def meta(self, key: str) -> Param:
        try:
            p = self._entries[key]
        except KeyError:
            raise KeyError(f"parameter '{key}' missing from {self.path}") from None
        self.read_keys.add(key)
        if self._trace_file is not None:
            self._trace((key,))
        return p

    def section(self, prefix: str) -> Dict[str, Any]:
        """Values directly under one section, in file order (e.g. "band.S.losses_db" -> {"DSP": 2.0, ...})."""
        n = len(prefix) + 1
        keys = [k for k in self._entries if k.startswith(prefix + ".") and "." not in k[n:]]
        if not keys:
            raise KeyError(f"section '{prefix}' missing from {self.path}")
        self.read_keys.update(keys)
        if self._trace_file is not None:
            self._trace(keys)
        return {k[n:]: self._entries[k].value for k in keys}

    def __iter__(self) -> Iterator[Param]:
        return iter(self._entries.values())


def _walk(node: dict, prefix: str, path: str, out: Dict[str, Param]) -> None:
    tool = prefix == "tool" or prefix.startswith("tool.")
    for name, item in node.items():
        key = f"{prefix}.{name}" if prefix else name
        if isinstance(item, dict) and "value" in item:
            extra = set(item) - set(_ENTRY_KEYS)
            missing = [k for k in _ENTRY_KEYS if k not in item] if not tool else []
            if extra or missing:
                raise ParamError(f"{path}: entry '{key}' "
                                 + (f"has unknown keys {sorted(extra)}" if extra else f"misses {missing}"))
            if "status" in item and item["status"] not in STATUSES:
                raise ParamError(f"{path}: entry '{key}' has status '{item['status']}' (expected V, D or ?)")
            out[key] = Param(key, item["value"], item.get("unit", ""), item.get("status", ""),
                             item.get("source", ""), item.get("date", ""))
        elif isinstance(item, dict):
            _walk(item, key, path, out)
        elif tool:
            out[key] = Param(key, item)
        else:
            raise ParamError(f"{path}: '{key}' is a bare value in a system section (needs value/unit/status/source/date)")


def load(path: Optional[str] = None) -> Params:
    path = path or os.environ.get(PARAMS_ENV) or DEFAULT_PATH
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except FileNotFoundError:
        raise ParamError(f"radar parameter file not found: {path}") from None
    except tomllib.TOMLDecodeError as exc:
        raise ParamError(f"{path}: {exc}") from None
    entries: Dict[str, Param] = {}
    _walk(data, "", path, entries)
    return Params(entries, path)


# Values a derived file (radar/estimate/cost_table.json) does NOT depend on: GUI, CLI and mission-prep settings
_FINGERPRINT_SKIP = ("meta.", "ownship.", "datalink.", "tool.cli.", "tool.display.", "tool.mission_defaults.", "tool.redundancy.", "tool.confirmation.",
                     "tool.frames.", "tool.robustness.", "tool.montecarlo.", "tool.profile.", "tool.loop.", "tool.sinc.", "sim.")


# Values no computation depends on (GUI and CLI settings, file metadata): left out of the cache stamps
_STAMP_SKIP = ("meta.", "ownship.", "datalink.", "tool.cli.", "tool.display.")   # (datalink: the play's link, no cache depends on it)


# (audit 2 M2) display-section keys that a computation reads all the same (the default frequency of the face
# estimates, radar/rf/geometry.VIZ_FREQ_GHZ): in the stamp although tool.display.* is skipped
_STAMP_KEEP = ("tool.display.viz_freq_ghz",)


def values_stamp(params: Optional["Params"] = None) -> str:
    """Hash of the parameter VALUES the computations use (comments, source / date / status texts and the display, CLI
    and meta sections left out): the stamp of the caches (cost profiles, recalibrations, time profiles, flight plans)."""
    import hashlib
    import json
    vals = {p.path: p.value for p in (params if params is not None else P)
            if p.path in _STAMP_KEEP or not p.path.startswith(_STAMP_SKIP)}
    return hashlib.sha256(json.dumps(vals, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def fingerprint(params: "Params") -> str:
    """Hash of every value a derived file depends on (system values + optimiser and cost-table settings). A derived
    file stores it when built; a different fingerprint means the parameter file changed since: rebuild it."""
    import hashlib
    import json
    vals = {p.path: p.value for p in params
            if p.path in _STAMP_KEEP or not p.path.startswith(_FINGERPRINT_SKIP)}
    return hashlib.sha256(json.dumps(vals, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def summary(params: "Params") -> Tuple[int, Dict[str, int]]:
    """Number of system entries and their count per status (tool settings excluded)."""
    counts = {s: 0 for s in STATUSES}
    n = 0
    for p in params:
        if p.status:
            counts[p.status] += 1
            n += 1
    return n, counts


P = load()


def _thread_policy() -> None:
    """(22 December 2026, performance) OMP_WAIT_POLICY from tool.process.omp_wait_policy, before any parallel kernel
    runs (the OpenMP runtime reads it when it starts, at numba's first parallel call); a value already in the
    environment wins, an empty parameter leaves the runtime's default. Inherited by the worker processes."""
    try:
        policy = str(P.get("tool.process.omp_wait_policy") or "")
    except KeyError:                                     # (a parameter file of before this key)
        return
    if policy:
        os.environ.setdefault("OMP_WAIT_POLICY", policy)


_thread_policy()
