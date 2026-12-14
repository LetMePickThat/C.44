#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROGRESS -- the progress of an exact calculation (Documentation/radar/Exact_calculation_progress_specification.md, decisions
P1-P4 of the user, 6 December 2026), on the model of the SER calculator (run_all.Tracker, ser_gui.show_progress).

Events (no interface, any process): the calculation writes short lines to a progress file, from whichever process
computes (the main process, the sector workers, the frequency workers: each task is handed the file's path, set()):
    <t>  expect <key>  <label>  <size>       a part known to come (the sectors at the start, the passes of the last
                                             calculation of the same mission); size: for an estimate, else empty
    <t>  begin  <key>  <label>               a part of the work starts (a sector, a mission-level pass)
    <t>  phase  <key>  <phase>  <j>  <n>     inside it, sub-step j of n of a phase is done (j = 0: the phase starts)
    <t>  end    <key>                        the part is done
plus a readable 'step' line per event (step n, elapsed, what: the N3's step counter, P4).

Tracker (main process): reads the new lines, weighs each part by its last measured duration (P1: kept in
DURATIONS_PATH per part, by the part's content), the phases of a part by their last measured shares (equal the first
time); the bar's fraction, the end of the sub-steps running (cap: the bar never goes past it), the measured rate inside
the parts running, the time left (P3) and the label. finish() keeps the measured durations for the next calculation.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from .paths import cache_path

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DURATIONS_PATH = cache_path("sim", "exact_durations.json")     # local, rebuilt by each calculation
SECTOR_PHASES = ("frequencies", "fine frequencies", "beam spacings", "plan")
LAST_KEY = "mission|last"      # the passes of the last calculation (expected by a mission never computed)
DEFAULT_PART_S = 30.0          # a part never measured, when no other part of the calculation was measured either

_PATH: Optional[str] = None
_LOCK = threading.Lock()
_LOCAL = threading.local()          # the part this thread computes
_T0 = time.time()
_STEP = 0


# ----------------------------------------------------------------------------------------------------------- events
def set(path: Optional[str]) -> None:   # noqa: A001 -- the module's verb (progress.set(path))
    """The progress file of this process (None: no events written)."""
    global _PATH
    _PATH = path


def path() -> Optional[str]:
    return _PATH


def _write(fields: List[str], step_what: str) -> None:
    global _STEP
    if not _PATH:
        return
    now = time.time()
    with _LOCK:
        _STEP += 1
        line = "\t".join([f"{now:.3f}"] + [str(f).replace("\t", " ").replace("\n", " ") for f in fields])
        try:
            with open(_PATH, "a", encoding="utf-8") as fh:
                fh.write(line + "\n" + f"step {os.getpid()}.{_STEP}  {now - _T0:.1f} s  {step_what}\n")
        except OSError:
            pass


# ------------------------------------------------------------------------------------------------- cancel (P5)
class Cancelled(Exception):
    """The calculation was asked to stop (check_cancel)."""


_CANCEL = None                      # the calculation's cancel_cb, polled by check_cancel (one calculation at a time)


def set_cancel(cb) -> None:
    global _CANCEL
    _CANCEL = cb


def get_cancel():
    return _CANCEL


def check_cancel() -> None:
    """Raise Cancelled when the calculation was asked to stop (called in every assembly and every long loop of the
    mission-level passes: P5, user 7 December 2026)."""
    cb = _CANCEL
    if cb is not None and cb():
        raise Cancelled()


def options(text: str) -> None:
    """The options of the calculation (P8), first line of the file."""
    _write(["options", "-", text], text)


def expect(key: str, label: str, size: Optional[float] = None) -> None:
    _write(["expect", key, label, "" if size is None else f"{float(size):.6g}"], f"{label}: to come")


def current(key: Optional[str]) -> None:
    """The part this thread computes (phase_now's key); its assemblies counted from 1."""
    _LOCAL.key = key
    _LOCAL.assembly = 0


def new_assembly() -> int:
    """The rank of the next assembly of the mission in the stage running (P9: "assembly 2 - Ku budget 3/8")."""
    _LOCAL.assembly = getattr(_LOCAL, "assembly", 0) + 1
    return _LOCAL.assembly


def assembly() -> int:
    return getattr(_LOCAL, "assembly", 0)


def phase_now(name: str, j: int, n: int) -> None:
    """A phase event of the part this thread computes (nothing outside a part)."""
    key = getattr(_LOCAL, "key", None)
    if key:
        phase(key, name, j, n)


def begin(key: str, label: str) -> None:
    _write(["begin", key, label], f"{label}: start")


def phase(key: str, name: str, j: int, n: int) -> None:
    _write(["phase", key, name, str(int(j)), str(int(n))], f"{key} - {name} {j}/{n}")


def end(key: str) -> None:
    _write(["end", key], f"{key}: done")


def part_key(kind: str, content) -> str:
    """A part's key: its kind and id with a fingerprint of what it computes (a sector edited is a new part)."""
    h = hashlib.sha1(json.dumps(content, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:10]
    return f"{kind}|{h}"


# ---------------------------------------------------------------------------------------------------------- tracker
@dataclass
class _Part:
    label: str
    t0: float
    t_end: Optional[float] = None
    phase: str = ""
    phases: Dict[str, float] = field(default_factory=dict)     # time at which each phase started
    j: int = 0
    n: int = 0
    t_sub: float = 0.0
    frac: float = 0.0        # share of the part done (at the last sub-step)
    cap: float = 0.0         # share at the end of the sub-step running
    rate: float = 0.0        # share per second, measured


def load_durations(p: Optional[str] = None) -> dict:
    try:
        with open(p or DURATIONS_PATH, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class Tracker:
    """The bar of one calculation. expected: {key: (label, size)} of the parts known at the start (size: the estimate
    of a part never measured, relative; None: DEFAULT_PART_S); parts that appear later (mission-level passes) are
    weighed when they begin."""

    def __init__(self, file_path: str, expected: Dict[str, Tuple[str, Optional[float]]],
                 durations_path: Optional[str] = None):
        self.path, self.durations_path = file_path, durations_path or DURATIONS_PATH
        self.known = load_durations(durations_path)
        self.expected = dict(expected)
        self.parts: Dict[str, _Part] = {}
        self.sizes: Dict[str, float] = {k: float(s) for k, (_l, s) in self.expected.items() if s}
        self.order: List[str] = []                       # the parts begun, in order
        self.t0 = time.time()
        self.offset = 0
        self.bar = 0.0
        self.est = {k: self._estimate(k, size) for k, (_lab, size) in self.expected.items()}

    # weights -------------------------------------------------------------------------------------------------------
    def _estimate(self, key: str, size: Optional[float]) -> float:
        rec = self.known.get(key)
        if isinstance(rec, dict) and rec.get("total_s"):
            return float(rec["total_s"])
        rates = [float(r["total_s"]) / float(r["size"]) for r in self.known.values()
                 if isinstance(r, dict) and r.get("total_s") and r.get("size")]
        if size and rates:
            return max(sorted(rates)[len(rates) // 2] * float(size), 0.5)
        same_kind = [float(r["total_s"]) for k, r in self.known.items()
                     if isinstance(r, dict) and r.get("total_s") and k.split("|")[0] == key.split("|")[0]]
        return sorted(same_kind)[len(same_kind) // 2] if same_kind else DEFAULT_PART_S

    def _phase_share(self, key: str, name: str) -> Optional[Tuple[float, float]]:
        """(start, width) of a phase inside its part: the last measured shares, else equal shares of the phases
        (sectors); a mission-level pass whose phases were never measured: None (P9: its counter shown, the bar on
        its expected duration)."""
        rec = self.known.get(key) or {}
        shares = rec.get("phases") if isinstance(rec, dict) else None
        if not key.startswith("sector"):
            if not isinstance(shares, dict) or name not in shares:
                return None
            names = list(shares)                       # (in the order they ran)
            w = [max(float(shares[n]), 1e-3) for n in names]
            tot, i = sum(w), names.index(name)
            return sum(w[:i]) / tot, w[i] / tot
        names = list(SECTOR_PHASES) if key.startswith("sector") else [name]
        if name not in names:
            names.append(name)
        if isinstance(shares, dict) and all(n in shares for n in names):
            w = [max(float(shares[n]), 1e-3) for n in names]
        else:
            w = [1.0] * len(names)
        tot = sum(w)
        i = names.index(name)
        return sum(w[:i]) / tot, w[i] / tot

    # reading -------------------------------------------------------------------------------------------------------
    def poll(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as fh:
                fh.seek(self.offset)
                data = fh.read()
                self.offset = fh.tell()
        except OSError:
            return
        for line in data.splitlines():
            f = line.split("\t")
            if len(f) < 3 or f[1] not in ("expect", "begin", "phase", "end"):
                continue
            t, kind, key = float(f[0]), f[1], f[2]
            if kind == "expect":
                size = float(f[4]) if len(f) > 4 and f[4] else None
                if size:
                    self.sizes[key] = size
                if key not in self.est:
                    self.est[key] = self._estimate(key, size)
                continue
            if kind == "begin":
                self.parts[key] = _Part(label=f[3] if len(f) > 3 else key, t0=t, t_sub=t)
                if key not in self.order:
                    self.order.append(key)
                if key not in self.est:
                    self.est[key] = self._estimate(key, None)
            elif key in self.parts:
                p = self.parts[key]
                if kind == "end":
                    p.t_end, p.frac, p.cap, p.rate = t, 1.0, 1.0, 0.0
                elif len(f) >= 6:
                    name, j, n = f[3], int(f[4]), max(int(f[5]), 1)
                    if name != p.phase:
                        p.phases.setdefault(name, t)
                    share = self._phase_share(key, name)
                    if share is None:                  # (the counter shown, the bar on the expected duration)
                        p.phase, p.j, p.n = name, j, n
                        continue
                    a, w = share
                    new = a + w * min(j / n, 1.0)
                    if new > p.frac and t > p.t_sub:
                        p.rate = (new - p.frac) / (t - p.t_sub)
                    p.phase, p.j, p.n, p.t_sub = name, j, n, t
                    p.frac, p.cap = max(p.frac, new), max(p.cap, a + w * min((j + 1) / n, 1.0))

    # the bar -------------------------------------------------------------------------------------------------------
    def state(self, now: Optional[float] = None) -> dict:
        """{fraction, label, elapsed_s, left_s}: the bar never goes backwards; inside a running part, it moves at the
        part's measured rate, never past the end of its sub-step running."""
        now = time.time() if now is None else now
        self.poll()
        tot = sum(self.est.values()) or 1.0
        done, running = 0.0, []
        for key, e in self.est.items():
            p = self.parts.get(key)
            if p is None:
                continue
            if p.t_end is not None:
                done += e
                continue
            live = min(p.frac + p.rate * max(now - p.t_sub, 0.0), max(p.cap, p.frac))
            if p.rate == 0.0:                       # no sub-step measured yet: its expected duration, to the cap
                live = min(max(now - p.t0, 0.0) / e, max(p.cap, 0.95 if p.cap == 0.0 else p.cap))
            done += e * live
            running.append(p)
        self.bar = max(self.bar, min(done / tot, 1.0))
        el = now - self.t0
        left = el * (1.0 - self.bar) / self.bar if self.bar > 0.02 else max(tot - el, 0.0)
        what = "; ".join(f"{p.label}" + (f" - {p.phase} {p.j}/{p.n}" if p.phase else "") for p in running)
        return {"fraction": self.bar, "label": what or "starting", "elapsed_s": el, "left_s": left}

    def text(self, now: Optional[float] = None) -> str:
        s = self.state(now)
        return f"{100 * s['fraction']:.1f} % · {s['label']} · {fmt_s(s['elapsed_s'])} · about {fmt_s(s['left_s'])} left"

    # durations kept ------------------------------------------------------------------------------------------------
    def finish(self, sizes: Optional[Dict[str, float]] = None, mission_key: Optional[str] = None) -> None:
        """The measured durations of the parts done, kept for the next calculation (P1); mission_key: the
        mission-level passes run, kept for that mission (expected at its next calculation, stages())."""
        self.poll()
        sizes = dict(self.sizes, **(sizes or {}))
        for key, p in self.parts.items():
            if p.t_end is None:
                continue
            total = p.t_end - p.t0
            rec = {"label": p.label, "total_s": round(total, 3)}
            if sizes.get(key):
                rec["size"] = float(sizes[key])
            if p.phases:
                starts = sorted(p.phases.items(), key=lambda kv: kv[1])
                rec["phases"] = {n: round(max((starts[i + 1][1] if i + 1 < len(starts) else p.t_end) - t, 0.0), 3)
                                 for i, (n, t) in enumerate(starts)}
            self.known[key] = rec
        if mission_key:
            self.known[mission_key] = {"stages": [k for k in self.order if k.startswith("stage|")
                                                and self.parts[k].t_end is not None]}
            self.known[LAST_KEY] = self.known[mission_key]     # (P9: a mission never computed expects these)
        tmp = f"{self.durations_path}.{os.getpid()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.known, fh, indent=1)
            os.replace(tmp, self.durations_path)
        except OSError:
            pass


def stages(mission_key: str, durations_path: Optional[str] = None) -> List[Tuple[str, str]]:
    """(key, label) of the mission-level passes of the last calculation of that mission; a mission never computed:
    those of the last calculation of any mission (P9)."""
    d = load_durations(durations_path)
    rec = d.get(mission_key) or d.get(LAST_KEY) or {}
    return [(k, (d.get(k) or {}).get("label", k.split("|", 1)[-1])) for k in rec.get("stages", [])]


def fmt_s(s: float) -> str:
    s = max(float(s), 0.0)
    if s >= 3600:
        return f"{int(s // 3600)} h {int(s % 3600 // 60):02d} min"
    return f"{int(s // 60)} min {int(s % 60):02d} s"
