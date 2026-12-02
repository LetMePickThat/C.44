"""STAGE_TIMES -- the wall time of the last computation of every stage of every model (user, 2 Dec 2026: shown in the
GUI table). run_all.py records each stage it runs in out/_common/stage_times.json:
    {model: {stage: {"s": seconds, "bands": ["S", "Ku"] or [], "when": "YYYY-MM-DD HH:MM"}}}
Before the first record, the last run_all log (out/_common/progress_run_all.txt) is read once to start the file.
"""
from __future__ import annotations

import json
import os
import re
import time

FILE = "stage_times.json"
LOG = "progress_run_all.txt"


def _path(out: str) -> str:
    return os.path.join(out, "_common", FILE)                # ser/outpaths.py: COMMON


def _from_log(out: str) -> dict:
    """The stage times of the last run_all log ('  <t> s    <model>: <stage name> (<bands>): <secs> s' lines)."""
    from ser.stages import NAMES
    log = os.path.join(out, "_common", LOG)
    if not os.path.exists(log):
        return {}
    by_name = {v: k for k, v in NAMES.items()}
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(log)))
    res = {}
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = re.match(r"^\s*[\d.]+ s\s+(.+?): (.+?)(?: \(([^)]*)\))?: ([\d.]+) s\s*$", line)
            if m and m.group(2) in by_name:
                res.setdefault(m.group(1), {})[by_name[m.group(2)]] = dict(
                    s=float(m.group(4)), bands=m.group(3).split("/") if m.group(3) else [], when=when)
    return res


def read(out: str) -> dict:
    p = _path(out)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}
    d = _from_log(out)
    if d:
        _write(out, d)
    return d


def _write(out: str, d: dict) -> None:
    tmp = _path(out) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1, sort_keys=True)
    os.replace(tmp, _path(out))


def record(out: str, model: str, stage: str, seconds: float, bands, **extra) -> None:
    """extra: band_s {band: s} and overhead_s of a GPU stage (run_all.Tracker.split), for the progress estimates."""
    d = read(out)
    d.setdefault(model, {})[stage] = dict(s=round(float(seconds), 1), bands=list(bands or []),
                                          when=time.strftime("%Y-%m-%d %H:%M"), **extra)
    _write(out, d)


def text(seconds: float) -> str:
    """'53 s', '2.4 min', '1.2 h'."""
    if seconds < 60:
        return f"{seconds:.0f} s" if seconds >= 10 else f"{seconds:.1f} s"
    if seconds < 3600:
        return f"{seconds / 60:.1f} min"
    return f"{seconds / 3600:.1f} h"
