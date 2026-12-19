#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ENGINE SAMPLER -- where the machine time of the engine process goes while a heavy scenario is played (user, 19 December
2026: "log where the machine time goes", the performance is not acceptable). A measurement tool, no effect on what is
played; it lives outside radar/, infra/, cms/ (no cached case invalidated).

A daemon thread reads sys._current_frames() every tool.display.perf_sample_ms and counts, per thread (engine, truth
worker, display look-ahead worker, drift meter, ...):
  - the leaf function of each sample (self time, where the thread stands) and every function of the project on the stack
    (inclusive time, the whole cost of a call and of what it calls); a thread standing in a wait (lock, queue, sleep,
    selector) is counted as "(wait)";
  - the CPU time of each thread (psutil, by native id) and of the engine's child processes (the plan computations):
    samples tell the shape, the CPU times tell the weight.
The table is rewritten every PERIOD_S wall seconds and at stop(), in <work file>.engine_profile.txt.

Switched by tool.display.perf_log (as ui/common/player_perf.py); start() gives None when it is off.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from collections import Counter, defaultdict
from typing import Dict, Optional

from infra.params import P

PERIOD_S = 5.0                                   # wall seconds between two rewrites of the file
_APP = os.path.normcase(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_WAIT_FILES = ("threading.py", "queue.py", "selectors.py", "connection.py", "synchronize.py", "_base.py")


def _short(code) -> str:
    fn = os.path.normcase(code.co_filename)
    rel = os.path.relpath(fn, _APP) if fn.startswith(_APP) else os.path.basename(fn)
    return f"{rel.replace(os.sep, '/')}:{code.co_qualname}"


class EngineSampler(threading.Thread):
    def __init__(self, path: str, period_ms: float, top: int):
        super().__init__(daemon=True, name="engine-sampler")
        self.path, self.dt, self.top = path, max(1.0, float(period_ms)) / 1000.0, int(top)
        self._stop_ev = threading.Event()
        self.n: Counter = Counter()                           # samples per thread
        self.wait: Counter = Counter()                        # ... of them in a wait
        self.leaf: Dict[str, Counter] = defaultdict(Counter)  # thread -> leaf function -> samples
        self.incl: Dict[str, Counter] = defaultdict(Counter)  # thread -> project function on the stack -> samples
        self.t0 = time.perf_counter()
        self._last_write = self.t0
        self._cpu0: Dict[int, float] = {}
        try:
            import psutil
            self._ps = psutil.Process()
            self._cpu_start = self._ps.cpu_times()
            self._child0 = {}
        except Exception:                                      # (no psutil: the samples only)
            self._ps = None

    def stop(self) -> None:
        self._stop_ev.set()
        self.join(timeout=2.0)
        self._write()

    def run(self) -> None:
        me = threading.get_ident()
        while not self._stop_ev.wait(self.dt):
            names = {t.ident: t.name for t in threading.enumerate()}
            for ident, frame in sys._current_frames().items():
                if ident == me:
                    continue
                name = names.get(ident, f"thread-{ident}")
                self.n[name] += 1
                base = os.path.basename(frame.f_code.co_filename)
                if base in _WAIT_FILES:
                    self.wait[name] += 1
                    self.leaf[name]["(wait)"] += 1
                    continue
                self.leaf[name][_short(frame.f_code)] += 1
                seen = set()
                f = frame
                while f is not None:
                    if os.path.normcase(f.f_code.co_filename).startswith(_APP):
                        seen.add(_short(f.f_code))
                    f = f.f_back
                for s in seen:
                    self.incl[name][s] += 1
            now = time.perf_counter()
            if now - self._last_write >= PERIOD_S:
                self._last_write = now
                self._write()

    def _cpu_lines(self, wall: float) -> list:
        out = []
        if self._ps is None:
            return ["(psutil missing: no CPU times)"]
        try:
            tids = {t.native_id: t.name for t in threading.enumerate()}
            tot = 0.0
            rows = []
            for th in self._ps.threads():
                cpu = th.user_time + th.system_time
                tot += cpu
                rows.append((cpu, tids.get(th.id, f"native-{th.id}")))
            out.append(f"engine process CPU {tot:7.1f} s over {wall:.1f} s wall = {100 * tot / max(wall, 1e-9):5.0f} % of one core"
                       " (threads below; a native or numba thread shows as native-<id>)")
            for cpu, nm in sorted(rows, reverse=True)[:12]:
                out.append(f"  thread {nm:<28} CPU {cpu:7.1f} s  {100 * cpu / max(wall, 1e-9):5.0f} %")
            kids = self._ps.children(recursive=True)
            for k in kids:
                try:
                    ct = k.cpu_times()
                    cmd = " ".join(k.cmdline()[1:3])[:60]
                    out.append(f"  child pid {k.pid:<7} CPU {ct.user + ct.system:7.1f} s  {100 * (ct.user + ct.system) / max(wall, 1e-9):5.0f} %  {cmd}")
                except Exception:
                    pass
        except Exception as exc:
            out.append(f"(CPU read failed: {type(exc).__name__}: {exc})")
        return out

    def _write(self) -> None:
        wall = time.perf_counter() - self.t0
        L = [f"# Engine process, where the time goes (ui/common/engine_sampler.py): {wall:.1f} s wall, a sample every "
             f"{1000 * self.dt:.0f} ms, cumulative since the play opened",
             "# samples: leaf = where the thread stands (self time); incl = the function is on the stack (it and what it "
             "calls); % of the thread's samples", ""]
        L += self._cpu_lines(wall) + [""]
        for name, n in self.n.most_common():
            w = self.wait[name]
            L.append(f"== thread {name}: {n} samples, {100 * w / n:.0f} % waiting, {100 * (n - w) / n:.0f} % running")
            L.append("  -- leaf (self):")
            for fn, c in self.leaf[name].most_common(self.top):
                L.append(f"   {100 * c / n:5.1f} %  {fn}")
            L.append("  -- inclusive:")
            for fn, c in self.incl[name].most_common(self.top):
                L.append(f"   {100 * c / n:5.1f} %  {fn}")
            L.append("")
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write("\n".join(L) + "\n")
            os.replace(tmp, self.path)
        except OSError:
            pass


def start(path: str) -> Optional[EngineSampler]:
    """The sampler of this process writing <path>, started; None when tool.display.perf_log is off."""
    if not bool(P.get("tool.display.perf_log")):
        return None
    s = EngineSampler(path, float(P.get("tool.display.perf_sample_ms")), int(P.get("tool.display.perf_sample_top")))
    s.start()
    return s
