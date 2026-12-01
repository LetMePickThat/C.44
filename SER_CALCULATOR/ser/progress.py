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

    def chunk_step(self, stage: str, j: int, n: int, planned: int) -> None:
        """One chunk of a GPU run; the engines may cut finer chunks than planned (memory), the total follows at the
        first chunk (user, 1 Dec 2026: S2 showed step 122/208 for chunk 121/351)."""
        if j == 1 and n != planned:
            self.total += n - planned
        self.step(stage)

    def note(self, text: str) -> None:
        self._line(f"         {time.perf_counter() - self.t0:7.1f} s    {text}")

    def done(self) -> None:
        self._line(f"done in {time.perf_counter() - self.t0:.1f} s")

    def _line(self, s: str) -> None:
        print(s, flush=True)
        sys.stdout.flush()
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(s + "\n")
