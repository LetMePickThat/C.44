"""Step counter of every run: step n / N, elapsed time and stage, printed (flushed) and written to a progress file."""
from __future__ import annotations

import os
import sys
import time


PREP_TOTAL = 10 ** 6      # provisional total while preparing: the bar of run_all stays at the start of the step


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

    def start_prep(self) -> None:
        """Before the number of steps is known (the models are being prepared): the preparation steps are shown with a
        provisional total (user, 3 Dec 2026: S3 of FR showed nothing for 9 min); set_total() gives the real one."""
        self.total = PREP_TOTAL

    def set_total(self, rest: int) -> None:
        """The steps still to come once the preparation is done."""
        self.total = self.n + rest

    def done(self) -> None:
        self._line(f"done in {time.perf_counter() - self.t0:.1f} s")

    def _line(self, s: str) -> None:
        print(s, flush=True)
        sys.stdout.flush()
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(s + "\n")
