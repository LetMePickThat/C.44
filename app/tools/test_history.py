"""Summary of the test history (tests/test_history.csv, written by tests/conftest.py and tests/run_tests.py).

User, 15 December 2026: every run's pass / fail is logged, to find the tests that always pass and take them out of
the suite (2 to 3 hours of tests once or twice a day is too much).

    python tools/test_history.py                  every test: runs, passed, failed, last failure, mean duration
    python tools/test_history.py --always [N]     the tests that passed in every one of at least N runs (default 5),
                                                  the costliest first (the candidates to take out)
    python tools/test_history.py --failing        the tests that failed at least once, the latest failure first
    python tools/test_history.py --since 2026-12-15   only the rows from that date on

A run is one row per test (a test run twice in a run counts twice). 'skipped' counts as neither pass nor fail.
"""
import csv
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, "tests", "test_history.csv")


def load(since: str = "") -> list:
    if not os.path.exists(HISTORY):
        return []
    with open(HISTORY, encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r.get("time", "") >= since]


def summary(rows: list) -> dict:
    """test -> {runs, passed, failed, skipped, last_fail, last_run, mean_s, runs_ids}."""
    out = defaultdict(lambda: {"runs": 0, "passed": 0, "failed": 0, "skipped": 0, "last_fail": "", "last_run": "",
                               "total_s": 0.0, "timed": 0})
    for r in rows:
        s = out[r["test"]]
        s["runs"] += 1
        o = r.get("outcome", "")
        if o == "passed":
            s["passed"] += 1
        elif o in ("failed", "error"):
            s["failed"] += 1
            s["last_fail"] = max(s["last_fail"], r["time"])
        else:
            s["skipped"] += 1
        s["last_run"] = max(s["last_run"], r["time"])
        try:
            s["total_s"] += float(r.get("duration_s") or 0.0)
            s["timed"] += 1
        except ValueError:
            pass
    for s in out.values():
        s["mean_s"] = s["total_s"] / s["timed"] if s["timed"] else 0.0
    return dict(out)


def _fmt(s: float) -> str:
    return f"{s:.1f} s" if s < 60 else f"{s / 60:.1f} min"


def main(argv) -> int:
    since = ""
    if "--since" in argv:
        since = argv[argv.index("--since") + 1]
    rows = load(since)
    if not rows:
        print(f"no history yet ({HISTORY})")
        return 0
    stats = summary(rows)
    n_runs = len({r["run_id"] for r in rows})
    print(f"# Test history: {len(rows)} rows, {n_runs} runs, {len(stats)} tests"
          f"{' since ' + since if since else ''} (tests/test_history.csv)\n")
    if "--always" in argv:
        i = argv.index("--always")
        n_min = int(argv[i + 1]) if i + 1 < len(argv) and argv[i + 1].isdigit() else 5
        sel = sorted(((t, s) for t, s in stats.items() if s["failed"] == 0 and s["passed"] >= n_min),
                     key=lambda x: -x[1]["mean_s"])
        print(f"## Always passed in at least {n_min} runs: {len(sel)} tests, "
              f"{_fmt(sum(s['mean_s'] for _t, s in sel))} per pass on one worker\n")
        print("| Test | Passed | Mean duration | Last run |\n|---|---|---|---|")
        for t, s in sel:
            print(f"| `{t}` | {s['passed']} | {_fmt(s['mean_s'])} | {s['last_run']} |")
        return 0
    if "--failing" in argv:
        sel = sorted(((t, s) for t, s in stats.items() if s["failed"]), key=lambda x: x[1]["last_fail"], reverse=True)
        print(f"## Failed at least once: {len(sel)} tests\n")
        print("| Test | Failed | Passed | Last failure | Mean duration |\n|---|---|---|---|---|")
        for t, s in sel:
            print(f"| `{t}` | {s['failed']} | {s['passed']} | {s['last_fail']} | {_fmt(s['mean_s'])} |")
        return 0
    print("| Test | Runs | Passed | Failed | Skipped | Last failure | Mean duration |\n|---|---|---|---|---|---|---|")
    for t, s in sorted(stats.items(), key=lambda x: (-x[1]["failed"], -x[1]["mean_s"])):
        print(f"| `{t}` | {s['runs']} | {s['passed']} | {s['failed']} | {s['skipped']} | {s['last_fail'] or '-'} "
              f"| {_fmt(s['mean_s'])} |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
