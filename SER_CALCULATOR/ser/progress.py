"""Step counter of every run: step n / N, elapsed time and stage, printed (flushed) and written to a progress file."""
from __future__ import annotations

import os
import sys
import time


class Progress:
    def __init__(self, total: int, path: str):
        self.total, self.path, self.n, self.t0 = total, path, 0, time.perf_counter()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"start {time.strftime('%Y-%m-%d %H:%M:%S')}, {total} steps\n")

    def step(self, stage: str) -> None:
        self.n += 1
        self._line(f"step {self.n}/{self.total}  {time.perf_counter() - self.t0:7.1f} s  {stage}")

    def note(self, text: str) -> None:
        self._line(f"         {time.perf_counter() - self.t0:7.1f} s    {text}")

    def done(self) -> None:
        self._line(f"done in {time.perf_counter() - self.t0:.1f} s")

    def _line(self, s: str) -> None:
        print(s, flush=True)
        sys.stdout.flush()
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(s + "\n")
