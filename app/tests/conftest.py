"""pytest configuration shared by the test files.

Parallel run (pytest-xdist, requirements-dev.txt; pytest.ini: -n 6 --dist loadgroup): every test is independent
(own inputs, tmp_path, parameter files through RADAR_PARAMS in subprocesses; the derived caches are written
atomically). The tests using the module fixture `runs` (every test mission through the optimiser) are kept in one
worker so the fixture is computed once. Sequential run: python -m pytest -n 0.

Progress (test protocol, 23 October 2026): the duration of every test is kept in tests/.test_durations.json (local,
not in the repository) at the end of each run; during a run, tests/.progress.txt gives the tests done / to do, the
share of the total computation done (weighted by the last known durations; a new test counts as the longest known
one, a prudent estimate), the elapsed time,
the estimated time left and the tests running. The longest tests are started first.

Numba cache (10 November 2026): the compiled kernels of the tests go to cache/tests/numba/<process> (local, not in
the repository; tests/.numba_cache until 13 December 2026, with the app's other caches since), one folder per test process, never to the application's __pycache__: several processes writing the
same numba cache at once (pytest-xdist) left it inconsistent, and `python -m sim.run` then crashed reading it (access
violation in sim/propagate._rk4_compiled; the cache written by a sequential run was sound). Set before numba is
imported; the subprocesses of a test inherit it.

Test history (user, 15 December 2026: find the tests that always pass, to take them out and lighten the suite): the
controller appends one row per test to tests/test_history.csv (local, not in the repository) as soon as the test ends,
so a run killed half-way keeps what it did: time, run_id, kind, commit, test, outcome (passed / failed / error /
skipped), duration_s, workers. tests/run_tests.py gives its passes one run_id and kind (RADAR_RUN_ID, RADAR_RUN_KIND) and
adds its N3 items that are not pytest (self-test, cases, cost table, impact report) as N3::<item>.
Summary: python tools/test_history.py.
"""
import csv
import json
import os
import re
import subprocess
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_NUMBA = os.path.join(os.path.dirname(_HERE), "cache", "tests", "numba")
_WORKER = os.environ.get("PYTEST_XDIST_WORKER")
if _WORKER:                     # (a worker: its own folder, not the one it inherits from the controller)
    os.environ["NUMBA_CACHE_DIR"] = os.path.join(_NUMBA, _WORKER)
else:
    os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(_NUMBA, "main"))

import pytest  # noqa: E402

DURATIONS = os.path.join(_HERE, ".test_durations.json")
SLOW_LIST = os.path.join(_HERE, "slow_tests.json")   # (user, 13 December 2026) the slow tier, rebuilt by every N3
SLOW_S = 10.0                                           # a test is slow when its last known duration passes this, s
CASE_FILES = ("test_snapshots.py", "test_reference.py")  # slow whatever their last duration: their cases are computed
                                                        # again whenever the code's fingerprint changes (N3 only)


def slow_ids() -> set:
    try:
        with open(SLOW_LIST, encoding="utf-8") as fh:
            return set(json.load(fh)["slow"])
    except (OSError, ValueError, KeyError):
        return set()


def write_slow_list(durations: dict) -> list:
    """The slow tier from the measured durations (tests/run_tests.py N3, at its end)."""
    root = os.path.dirname(_HERE)
    slow = sorted(k for k, v in durations.items() if float(v) >= SLOW_S
                  and os.path.exists(os.path.join(root, k.split("::")[0])))   # (a test file since removed: left out)
    with open(SLOW_LIST, "w", encoding="utf-8") as fh:
        json.dump({"threshold_s": SLOW_S, "slow": slow}, fh, indent=1)
        fh.write("\n")
    return slow
PROGRESS = os.path.join(_HERE, ".progress.txt")
HISTORY = os.path.join(_HERE, "test_history.csv")
HISTORY_FIELDS = ("time", "run_id", "kind", "commit", "test", "outcome", "duration_s", "workers")
_COMMIT = []


def _commit() -> str:
    """HEAD's short hash, '+dirty' when tracked files differ from it (once per process)."""
    if not _COMMIT:
        root = os.path.dirname(_HERE)
        try:
            h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True,
                               timeout=20).stdout.strip()
            dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root,
                                   capture_output=True, text=True, timeout=20).stdout.strip()
            _COMMIT.append((h or "?") + ("+dirty" if dirty else ""))
        except (OSError, subprocess.SubprocessError):
            _COMMIT.append("?")
    return _COMMIT[0]


def run_id() -> str:
    """The run's id: the one tests/run_tests.py gives its whole pass, else this process's own."""
    rid = os.environ.get("RADAR_RUN_ID")
    if not rid:
        rid = os.environ["RADAR_RUN_ID"] = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    return rid


def history_append(rows) -> None:
    """Appends rows (dicts with HISTORY_FIELDS; time, run_id and commit filled when missing) to HISTORY."""
    try:
        new = not os.path.exists(HISTORY)
        with open(HISTORY, "a", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=HISTORY_FIELDS)
            if new:
                w.writeheader()
            for r in rows:
                w.writerow({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "run_id": run_id(), "commit": _commit(),
                            **r})
    except OSError:
        pass


def _clean_id(nodeid: str) -> str:
    return re.sub(r"@[^:\[\]]*$", "", nodeid)      # xdist's loadgroup suffix (test@runs)


def _load_durations() -> dict:
    try:
        with open(DURATIONS, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _is_controller(config) -> bool:
    """The process that writes the progress: not an xdist worker, and not a collection-only run (run_tests.py
    collects to choose its tests: it must not overwrite the progress of a run going on)."""
    return not hasattr(config, "workerinput") and not config.getoption("collectonly", False)


def _share_threads():
    """Each parallel test process gets its share of the logical CPUs for the numba sums (radar/rf/sky.py)."""
    n = os.environ.get("PYTEST_XDIST_WORKER_COUNT")
    if not n:
        return
    try:
        import numba
        numba.set_num_threads(max(1, min(numba.config.NUMBA_NUM_THREADS, (os.cpu_count() or 1) // int(n))))
    except ImportError:
        pass


_share_threads()


@pytest.hookimpl(tryfirst=True)   # before xdist's own hook, which reads the groups
def pytest_collection_modifyitems(config, items):
    # the N4 battery (model flexibility, user 14 November 2026): only on demand (python tests/run_tests.py N4, which
    # sets RADAR_N4=1); every other pass leaves its tests out
    if not os.environ.get("RADAR_N4"):
        n4 = [it for it in items if it.get_closest_marker("n4") is not None]
        if n4:
            config.hook.pytest_deselected(items=n4)
            items[:] = [it for it in items if it.get_closest_marker("n4") is None]
    # two tiers (user, 13 December 2026: the tests are the main brake on development): a plain run leaves the slow
    # tier out (tests/slow_tests.json); a test named on the command line (file::test) always runs; RADAR_ALL_TESTS=1
    # (the N3) runs everything
    named = any("::" in str(a) for a in config.args)
    if not os.environ.get("RADAR_ALL_TESTS") and not named:
        slow = slow_ids()
        out = [it for it in items if it.nodeid in slow or it.get_closest_marker("slow") is not None
               or os.path.basename(str(it.fspath)) in CASE_FILES]
        if out:
            config.hook.pytest_deselected(items=out)
            items[:] = [it for it in items if it not in out]
    for item in items:
        if "runs" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.xdist_group("runs"))
    known = _load_durations()
    if known:                      # longest first (new tests first), so that one long test does not finish alone at the end
        top = max(known.values())
        items.sort(key=lambda it: -known.get(it.nodeid, top))
    if _is_controller(config) and not _Progress.instance(config).ids:
        _Progress.instance(config).start([it.nodeid for it in items])


class _Progress:
    """Weighted progress of a run, written to PROGRESS by the controlling process."""

    def __init__(self):
        self.ids, self.expected, self.done, self.running, self.measured = [], {}, set(), set(), {}
        self.t0 = time.time()
        self.failed = 0
        self.failed_ids = []
        self.outcome = {}          # test -> passed / failed / error / skipped, over its phases (test history)

    @staticmethod
    def instance(config) -> "_Progress":
        if not hasattr(config, "_radar_progress"):
            config._radar_progress = _Progress()
        return config._radar_progress

    def start(self, ids):
        known = _load_durations()
        top = max(known.values()) if known else 1.0          # a new test: as long as the longest known (prudent)
        self.ids = list(ids)
        self.expected = {i: known.get(i, top) for i in self.ids}
        self.write()

    def write(self, final: bool = False):
        if not self.ids:
            return
        tot = sum(self.expected.values()) or 1.0
        done_w = sum(self.expected.get(i, 0.0) for i in self.done)
        frac = done_w / tot
        el = time.time() - self.t0
        left = el * (1.0 - frac) / frac if frac > 0 else float("nan")
        lines = [f"{'finished' if final else 'running'} {time.strftime('%H:%M:%S')}",
                 f"tests: {len(self.done)} done ({self.failed} failed) / {len(self.ids) - len(self.done)} to do / "
                 f"{len(self.ids)} total",
                 f"computation done: {100.0 * frac:.1f} % (weighted by the last known durations)",
                 f"elapsed {el / 60:.1f} min, estimated left {left / 60:.1f} min",
                 "running: " + (", ".join(sorted(self.running)) or "-"),
                 "failed: " + (", ".join(self.failed_ids) or "-")]
        try:
            with open(PROGRESS + ".tmp", "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            os.replace(PROGRESS + ".tmp", PROGRESS)
        except OSError:
            pass


@pytest.hookimpl(optionalhook=True)   # an xdist hook: absent when xdist is off
def pytest_xdist_node_collection_finished(node, ids):
    prog = _Progress.instance(node.config)
    if not prog.ids:
        prog.start(ids)


def pytest_configure(config):
    config.addinivalue_line("markers", "n4: flexibility battery N4, run on demand only (tests/run_tests.py N4)")
    config.addinivalue_line("markers", "slow: the slow tier, left out of a plain run (tests/slow_tests.json too)")
    config.pluginmanager.register(_ProgressPlugin(config), "radar_progress")


class _ProgressPlugin:
    def __init__(self, config):
        self.config = config
        named = any("::" in str(a) for a in config.args)
        self.kind = os.environ.get("RADAR_RUN_KIND") or (
            "named" if named else "all" if os.environ.get("RADAR_ALL_TESTS") else "plain")
        try:
            n = config.getoption("numprocesses", None)
        except ValueError:
            n = None
        self.workers = str(n or 0)           # (-n of the run: the workers' count is not in the controller's env)

    def pytest_runtest_logstart(self, nodeid, location):
        if _is_controller(self.config):
            p = _Progress.instance(self.config)
            p.running.add(nodeid)
            p.write()

    def pytest_runtest_logreport(self, report):
        if not _is_controller(self.config):
            return
        p = _Progress.instance(self.config)
        p.measured[report.nodeid] = p.measured.get(report.nodeid, 0.0) + report.duration
        if report.failed:
            p.failed += 1
            p.failed_ids.append(f"{report.nodeid} ({report.when})")
        o = p.outcome.get(report.nodeid)
        if report.failed:
            o = "failed" if report.when == "call" else (o if o == "failed" else "error")
        elif report.skipped and o is None:
            o = "skipped"
        elif report.when == "call" and o is None:
            o = "passed"
        p.outcome[report.nodeid] = o
        if report.when == "teardown":
            p.running.discard(report.nodeid)
            p.done.add(report.nodeid)
            p.write()
            history_append([{"kind": self.kind, "test": _clean_id(report.nodeid),
                             "outcome": p.outcome.pop(report.nodeid, None) or "passed",
                             "duration_s": round(p.measured.get(report.nodeid, 0.0), 3),
                             "workers": self.workers}])

    def pytest_sessionfinish(self, session, exitstatus):
        if not _is_controller(self.config):
            return
        p = _Progress.instance(self.config)
        p.write(final=True)
        if not p.measured:
            return
        known = _load_durations()
        known.update({k: round(v, 3) for k, v in p.measured.items() if k in p.done})
        try:
            with open(DURATIONS + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(known, fh, indent=0, sort_keys=True)
            os.replace(DURATIONS + ".tmp", DURATIONS)
        except OSError:
            pass
