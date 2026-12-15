#!/usr/bin/env python3
"""Test protocol (23 October 2026): pick the test level from what changed, say why, run it.

  python tests/run_tests.py            automatic level (below)
  python tests/run_tests.py N1|N2|N3   forced level
  python tests/run_tests.py N4         the flexibility battery (on demand only, never automatic)
  python tests/run_tests.py --dry      only say what would run

Levels:
  N1  model self-test + the tests whose last known duration is under FAST_S (tests/.test_durations.json, written by
      tests/conftest.py at the end of every run).
  N2  N1 + the tests pytest-testmon finds affected by the changed Python code + the tests depending on the modules
      that read a changed [tool.*] entry of radar_system.toml; never the snapshot tests (tests/test_snapshots.py),
      kept for N3 (user, option b: they run nearly all the code, so testmon would select them for any change).
  N3  the full pass, with a global progress bar (25 October 2026): self-test, cost table, every test case computed
      once, impact report (tests/.impact_last.md), the whole suite; the refreeze (update_snapshots) stays a decision.
  N4  (user, 14 November 2026) the flexibility battery, tests/test_flexibility.py: the model run with modified
      parameter files (larger / smaller arrays, more TRMs per TRSA), each in its own process with its own cost table;
      the physics must follow without code changes. On demand only: no other level runs it.
Automatic: N3 when there is no reference yet, or when a model entry (outside [tool.*]) of radar_system.toml changed
since the last successful run; else N2 when code, tests or [tool.*] changed; else N1. The parameter file of the last
successful run is kept in tests/.params_last_run.toml (local, not in the repository).
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
PARAMS = os.path.join(ROOT, "radar_system.toml")
LAST = os.path.join(TESTS, ".params_last_run.toml")
DURATIONS = os.path.join(TESTS, ".test_durations.json")
TESTMON_DB = os.path.join(ROOT, ".testmondata")
FAST_S = 10.0                  # N1: tests faster than this (last known duration, s)
SNAPSHOT_TESTS = "tests/test_snapshots.py"   # N3 only (option b)
REFERENCE_TESTS = "tests/test_reference.py"  # N3 only, with the snapshots once every case is cached (5 December 2026:
#   inside the suite they recomputed the cases not yet cached and their reset of the trace folder erased the readers
#   recorded by the other workers)
FINAL_TESTS = (SNAPSHOT_TESTS, REFERENCE_TESTS)


def _flat(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict) and not ("value" in v and "status" in v):
            out.update(_flat(v, key + "."))
        else:
            out[key] = v.get("value") if isinstance(v, dict) and "value" in v else v
    return out


def params_changes() -> tuple:
    """(model keys changed, [tool.*] sections changed) since the last successful run; None if no reference."""
    if not os.path.exists(LAST):
        return None
    with open(PARAMS, "rb") as fh:
        now = _flat(tomllib.load(fh))
    with open(LAST, "rb") as fh:
        old = _flat(tomllib.load(fh))
    changed = sorted(k for k in set(now) | set(old) if now.get(k) != old.get(k))
    model = [k for k in changed if not k.startswith("tool.")]
    tool = sorted({".".join(k.split(".")[:2]) for k in changed if k.startswith("tool.")})
    return model, tool


def modules_reading(sections) -> list:
    """Python modules of the tool whose source names one of the [tool.*] sections."""
    out = []
    for d in ("radar", "infra", "cms", "truth", "sim", "ui", "tools"):
        for f in sorted(glob.glob(os.path.join(ROOT, d, "**", "*.py"), recursive=True)):
            src = open(f, encoding="utf-8").read()
            if any(re.search(re.escape(s) + r"[.\"']", src) for s in sections):
                out.append(os.path.relpath(f, ROOT).replace(os.sep, "/"))
    return out


def tests_depending_on(modules) -> set:
    """Tests whose last testmon record executed one of the modules (empty without a testmon database)."""
    if not modules or not os.path.exists(TESTMON_DB):
        return set()
    con = sqlite3.connect(TESTMON_DB)
    try:                           # testmon 2.2 schema; file names relative to the root, with "/"
        rows = con.execute("SELECT DISTINCT te.test_name FROM test_execution te "
                           "JOIN test_execution_file_fp tf ON tf.test_execution_id = te.id "
                           "JOIN file_fp fp ON fp.id = tf.fingerprint_id WHERE fp.filename IN (%s)"
                           % ",".join("?" * len(modules)), modules).fetchall()
    except sqlite3.Error:
        return set()
    finally:
        con.close()
    return {r[0] for r in rows}


def fast_tests() -> set:
    try:
        with open(DURATIONS, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return set()
    return {k for k, v in d.items() if v < FAST_S}


def _collect(*extra) -> set:
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "-p", "no:xdist",
                        *extra], cwd=ROOT, capture_output=True, text=True)
    return {ln.strip() for ln in r.stdout.splitlines() if "::" in ln}


def _testmon_known() -> set:
    if not os.path.exists(TESTMON_DB):
        return set()
    con = sqlite3.connect(TESTMON_DB)
    try:
        return {r[0] for r in con.execute("SELECT test_name FROM test_execution")}
    except sqlite3.Error:
        return set()
    finally:
        con.close()


def testmon_selection() -> set:
    """Tests testmon selects for the changed code (collection only, nothing run), plus every test testmon has no
    record of yet (its database fills at the first run of each test: until then the test is always selected)."""
    return _collect("--testmon") | (_collect() - _testmon_known())


def choose(level: str):
    """(level, reason, node ids or None for the whole suite)."""
    ch = params_changes()
    if level == "auto":
        if ch is None:
            return "N3", "no reference run yet (tests/.params_last_run.toml)", None
        model, tool = ch
        if model:
            return "N3", f"model entries changed in radar_system.toml: {', '.join(model[:8])}" + \
                         (" ..." if len(model) > 8 else ""), None
    if level == "N3":
        return "N3", "forced", None
    fast = fast_tests()
    if level == "N1":
        fast = {i for i in fast if not i.startswith(FINAL_TESTS)}
        return "N1", f"forced: {len(fast)} tests under {FAST_S:g} s", sorted(fast)
    tool = ch[1] if ch else []
    mods = modules_reading(tool)
    by_tool = tests_depending_on(mods)
    by_code = testmon_selection()
    ids = {i for i in fast | by_tool | by_code if not i.startswith(FINAL_TESTS)}
    why = [f"{len(fast)} fast tests"]
    if by_code:
        why.append(f"{len(by_code)} affected by the code (testmon)")
    if tool:
        why.append(f"{len(by_tool)} depending on {', '.join(mods) or '-'} (changed {', '.join(tool)})")
    if level == "auto" and not by_code and not tool:
        return "N1", "nothing changed since the last run: " + why[0], sorted(fast)
    return "N2", "; ".join(why), sorted(ids)


# ----------------------------------------------------------------------------- full pass N3 (25 October 2026)
N3_DURATIONS = os.path.join(TESTS, ".n3_durations.json")   # last duration of every N3 item (local)
N3_PROGRESS = os.path.join(TESTS, ".n3_progress.txt")       # the bar, readable while the pass runs (local)
IMPACT_OUT = os.path.join(TESTS, ".impact_last.md")         # impact report of the last N3 (local)
N3_DEFAULT_S = {"self-test": 20.0, "cost table": 150.0, "impact report": 10.0, "test suite": 600.0}
N3_DEFAULT_CASE_S = 300.0      # a case never timed yet: prudent


def _bar(frac: float, width: int = 30) -> str:
    n = int(round(max(0.0, min(1.0, frac)) * width))
    return "#" * n + "-" * (width - n)


class N3Progress:
    """Global progress bar of a full pass, weighted by the last known duration of each item (step or test case).
    Inside an item the bar advances with its elapsed time, held below its end until it finishes; inside the test
    suite it follows tests/.progress.txt (the weighted progress of conftest.py). Shown on one line in a terminal,
    a line every 30 s otherwise, and always written to tests/.n3_progress.txt."""

    def __init__(self, items):
        try:
            with open(N3_DURATIONS, encoding="utf-8") as fh:
                self.known = json.load(fh)
        except (OSError, ValueError):
            self.known = {}
        self.items = list(items)
        self.expected = {i: self.known.get(i, N3_DEFAULT_S.get(i, N3_DEFAULT_CASE_S)) for i in self.items}
        self.done, self.t0 = {}, time.time()
        self.running: dict = {}        # item -> its start time (several at once: cases 2 at a time + the suite, C6 / C7)
        self.tty = sys.stdout.isatty()
        self.last_line = 0.0

    def start(self, item):
        self.running[item] = time.time()
        self.show(force=True)

    def finish(self, item, rc=None):
        t0 = self.running.pop(item, None)
        self.done[item] = time.time() - (t0 if t0 is not None else time.time())
        if rc is not None and not item.startswith(("test suite", "snapshot tests")):   # (pytest logs its own tests)
            _history_item(item, rc, self.done[item])
        self.known[item] = self.done[item]
        try:
            with open(N3_DURATIONS, "w", encoding="utf-8") as fh:
                json.dump(self.known, fh, indent=1)
        except OSError:
            pass
        self.show(force=True)

    def _inner(self, item) -> float:
        """Share of a running item done."""
        t0 = self.running[item]
        if item.startswith("test suite"):
            try:
                with open(os.path.join(TESTS, ".progress.txt"), encoding="utf-8") as fh:
                    m = re.search(r"computation done: ([0-9.]+) %", fh.read())
                if m and os.path.getmtime(os.path.join(TESTS, ".progress.txt")) >= t0:
                    return float(m.group(1)) / 100.0
            except OSError:
                pass
        return min(0.95, (time.time() - t0) / max(self.expected[item], 1.0))

    def show(self, force: bool = False):
        tot = sum(self.expected.values()) or 1.0
        done_w = sum(self.expected[i] for i in self.done)
        cur_w = sum(self.expected[i] * self._inner(i) for i in self.running)
        frac = (done_w + cur_w) / tot
        el = time.time() - self.t0
        left = el * (1.0 - frac) / frac if frac > 0.02 else tot - el
        k = len(self.done) + len(self.running)
        now = time.time()
        cur = ", ".join(f"{i} {(now - t0) / 60:.1f} / ~{self.expected[i] / 60:.1f} min"
                        for i, t0 in self.running.items()) or "-"
        line = (f"[N3] [{_bar(frac)}] {100 * frac:5.1f} % | {len(self.done)} done, {len(self.running)} running "
                f"(item {k}/{len(self.items)}): {cur} | elapsed {el / 60:.1f} min, left ~{max(left, 0.0) / 60:.1f} min")
        try:
            with open(N3_PROGRESS + ".tmp", "w", encoding="utf-8") as fh:
                fh.write(line + "\n" + "done: " + ", ".join(f"{i} {d / 60:.1f} min" for i, d in self.done.items())
                         + "\n")
            os.replace(N3_PROGRESS + ".tmp", N3_PROGRESS)
        except OSError:
            pass
        if self.tty:
            print("\r" + line[:240].ljust(240), end="", flush=True)
        elif force or now - self.last_line >= 30.0:
            print(line, flush=True)
            self.last_line = now


def _history_item(item: str, rc: int, duration_s: float) -> None:
    """An N3 item that is not pytest, in the test history (tests/conftest.py, user 15 December 2026)."""
    try:
        sys.path.insert(0, TESTS)
        import conftest as _cf
        _cf.history_append([{"kind": os.environ.get("RADAR_RUN_KIND", "N3"), "test": f"N3::{item}",
                             "outcome": "passed" if rc == 0 else "failed", "duration_s": round(duration_s, 3),
                             "workers": os.environ.get("N3_CASE_WORKERS", "")}])
    except Exception:                       # noqa: BLE001  (the history never stops a pass)
        pass


def _run_with_bar(prog: N3Progress, item: str, cmd, **kw) -> int:
    """One N3 item as a subprocess (its memory is freed when it ends), the bar refreshed every 2 s."""
    prog.start(item)
    log = open(os.path.join(TESTS, f".n3_{re.sub(r'[^a-z0-9]+', '_', item.lower())}.log"), "w", encoding="utf-8")
    p = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, **kw)
    while p.poll() is None:
        time.sleep(2.0)
        prog.show()
    log.close()
    prog.finish(item, p.returncode)
    return p.returncode


# N3 shortened (user, 12 November 2026; the last N3 took 155 min): C6 the cases run N3_CASES_AT_ONCE at a time, each
# with N3_CASE_WORKERS optimiser workers (RADAR_MAX_WORKERS); C7 the tests that do not read the cases run meanwhile on
# N3_SUITE_WORKERS pytest workers, the snapshot tests after the cases; C8 the cost table is rebuilt only when stale.
# Total processes ~ cases x (1 + workers) + suite workers, kept under the logical CPUs (Windows froze at 100 % CPU).
# (user, 12 December 2026: one thing at a time) the N3 phases run one after the other, each with every core: the
# cases first (N3_CASES_AT_ONCE x N3_CASE_WORKERS = the cores), then the suite alone; they ran side by side before
# (2 x 4 + 4 workers), the three fighting for the processor (the N3 of 12 December: 137 min)
_CORES = os.cpu_count() or 8
N3_CASE_WORKERS = int(os.environ.get("N3_CASE_WORKERS", "4"))
N3_CASES_AT_ONCE = int(os.environ.get("N3_CASES_AT_ONCE", str(max(1, _CORES // N3_CASE_WORKERS))))
N3_SUITE_WORKERS = int(os.environ.get("N3_SUITE_WORKERS", str(_CORES)))
# (user, 15 December 2026) tests left out of the N3's suite (pytest --deselect): N3_DESELECT_DEFAULT unless the
# environment gives N3_DESELECT="file::test,file::test" (N3_DESELECT="" runs them all). Left out by default (user,
# 15 December 2026: "garder le test de saturation hors du N3"): test_saturation_table_only_when_asked, ~94 min of the
# ~140 min suite, running at both N3 memory kills; run it alone, by name, when the saturation table changes.
N3_DESELECT_DEFAULT = "tests/test_physics.py::test_saturation_table_only_when_asked"
N3_DESELECT = [t.strip() for t in os.environ.get("N3_DESELECT", N3_DESELECT_DEFAULT).split(",") if t.strip()]


def _start(prog: "N3Progress", item: str, cmd, env=None):
    prog.start(item)
    log = open(os.path.join(TESTS, f".n3_{re.sub(r'[^a-z0-9]+', '_', item.lower())}.log"), "w", encoding="utf-8")
    return item, subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env), log


def _run_concurrently(prog: "N3Progress", jobs, at_once: int, extra=()) -> dict:
    """jobs [(item, cmd, env)] run at most at_once at a time; extra [(item, cmd, env)] started at once beside them
    (they do not count in at_once). -> {item: return code}."""
    todo, running, res = list(jobs), [], {}
    job_items = {j[0] for j in jobs}
    for it, cmd, env in extra:
        running.append(_start(prog, it, cmd, env))
    while todo or running:
        while todo and sum(1 for it, _p, _l in running if it in job_items) < at_once:
            it, cmd, env = todo.pop(0)
            running.append(_start(prog, it, cmd, env))
        time.sleep(2.0)
        for r in list(running):
            it, p, log = r
            if p.poll() is not None:
                log.close()
                prog.finish(it, p.returncode)
                res[it] = p.returncode
                running.remove(r)
        prog.show()
    return res


PARAM_READS = os.path.join(TESTS, ".param_reads")   # step 5.6: readers of the parameters, one directory per N3 item


def _trace_env(item: str, reset: bool = False, **extra) -> dict:
    """Environment of an N3 item with its own directory of parameter readers (infra/params.py, RADAR_PARAM_TRACE).
    reset: the item always runs in full, so its former readers go first (a case resets its own directory only when it
    is computed again, tests/testbench.compute_case)."""
    d = os.path.join(PARAM_READS, item)
    if reset and os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    return dict(os.environ, RADAR_PARAM_TRACE=d, **extra)


def _cost_table_current(py: str) -> bool:
    return subprocess.run([py, "-c", "import sys; from radar.estimate import cost_estimate as ce; t = ce.load_table(); "
                                     "sys.exit(0 if t is not None and t.is_current else 1)"], cwd=ROOT).returncode == 0


def full_pass() -> int:
    """N3: self-test, cost table (only when stale), every test case computed once (kept by tests/testbench.py with the
    code fingerprint, T1), several at a time, then the tests that do not read the cases (alone, every core, 12 December
    2026: the phases no longer side by side); then the impact report
    against the frozen snapshots (tests/.impact_last.md) and the snapshot tests (they read the cases already
    computed). Each item runs in its own process. The refreeze stays a decision: python tests/update_snapshots.py
    after reading the report (instant, from the computed cases)."""
    sys.path.insert(0, TESTS)
    import testbench as tb
    cases = tb.case_names()
    py = sys.executable
    stale = not _cost_table_current(py)
    items = (["self-test"] + (["cost table"] if stale else []) + [f"case {c}" for c in cases]
             + ["test suite (no snapshots)", "impact report", "snapshot tests"])
    prog = N3Progress(items)
    res = {"self-test": _run_with_bar(prog, "self-test", [py, os.path.join("radar", "rf", "radar_model.py"), "--selftest"],
                                      env=_trace_env("self_test", reset=True))}
    if stale:
        res["cost table"] = _run_with_bar(prog, "cost table", [py, os.path.join("tools", "gen_cost_table.py")],
                                          env=_trace_env("cost_table", reset=True))
    else:
        print("[N3] cost table current: not rebuilt", flush=True)
    jobs = [(f"case {c}", [py, "-c", "import sys; sys.path.insert(0, 'tests'); "
                                     f"import testbench as tb; tb.compute_case({c!r})"],
             _trace_env(f"case_{c}", RADAR_MAX_WORKERS=str(N3_CASE_WORKERS))) for c in cases]
    suite = [("test suite (no snapshots)", [py, "-m", "pytest", "--testmon-noselect", "-rf", "-n", str(N3_SUITE_WORKERS),
                                            "--ignore", SNAPSHOT_TESTS, "--ignore", REFERENCE_TESTS]
              + [a for t in N3_DESELECT for a in ("--deselect", t)],
              _trace_env("suite", reset=True, RADAR_N3_REGEN="1", RADAR_ALL_TESTS="1"))]
    res.update(_run_concurrently(prog, jobs, N3_CASES_AT_ONCE))       # phase 1: the cases, every core
    res.update(_run_concurrently(prog, suite, 1))                       # phase 2: the suite alone, every core
    res["impact report"] = _run_with_bar(prog, "impact report", [py, os.path.join("tests", "impact_report.py"),
                                                                 "-o", IMPACT_OUT])
    res["snapshot tests"] = _run_with_bar(prog, "snapshot tests", [py, "-m", "pytest", "--testmon-noselect", "-rf",
                                                                   "-n", "0", SNAPSHOT_TESTS, REFERENCE_TESTS],
                                          env={**os.environ, "RADAR_ALL_TESTS": "1"})
    try:                                    # the slow tier from this pass's durations (user, 13 December 2026)
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import conftest as _cf
        print(f"[N3] slow tier rebuilt: {len(_cf.write_slow_list(_cf._load_durations()))} tests", flush=True)
    except Exception as e:                  # noqa: BLE001
        print(f"[N3] slow tier not rebuilt: {e}", flush=True)
    if prog.tty:
        print()
    el = time.time() - prog.t0
    bad = [k for k, v in res.items() if v != 0]
    print(f"\n[N3] {'PASSED' if not bad else 'FAILED: ' + ', '.join(bad)} in {el / 60:.1f} min "
          f"(logs: tests/.n3_*.log; impact report: tests/.impact_last.md)")
    print(f"commit line: Tests: N3 full pass ({el / 60:.1f} min){'' if not bad else ' -- FAILURES'}")
    # step 5.6: the traceability document, regenerated only from a complete collection of the readers (every case
    # computed, the suite run to its end even with failed tests: pytest 1; an interruption or an error is 2 and more)
    suite_rc = res.get("test suite (no snapshots)")
    complete = (res.get("self-test") == 0 and all(res.get(f"case {c}") == 0 for c in cases) and suite_rc in (0, 1)
                and res.get("cost table", 0) == 0)
    if complete:
        g = subprocess.run([py, os.path.join("tools", "gen_param_trace.py")], cwd=ROOT, capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if k != "RADAR_PARAM_TRACE"})
        lines = [ln for ln in (g.stdout or "").splitlines() if ln.startswith("traceability")]
        print(f"[N3] {lines[-1] if lines and g.returncode == 0 else 'traceability: generation FAILED: ' + (g.stderr or '')[-300:]}"
              f" (Documentation/reference/Parameter_traceability.md)")
    else:
        print("[N3] traceability not regenerated: the collection of the readers is incomplete (a case, the self-test or "
              "the suite did not finish)")
    # step 5.6: the reference cases (verification matrix from the design reference, sheets from the frozen archive)
    g = subprocess.run([py, os.path.join("tools", "gen_reference_cases.py")], cwd=ROOT, capture_output=True, text=True)
    print(f"[N3] reference cases: {'regenerated' if g.returncode == 0 else 'generation FAILED: '}"
          f"{((g.stdout or '') + (g.stderr or '')).strip()[-300:]} (Documentation/reference/Reference_cases.md)")
    if not bad:
        shutil.copyfile(PARAMS, LAST)
    print("then, if the changes are intended: python tests/update_snapshots.py (from the computed cases) and the "
          "JOURNAL.md entry")
    return 0 if not bad else 1


def main(argv) -> int:
    dry = "--dry" in argv
    args = [a for a in argv if a != "--dry"]
    level = args[0] if args else "auto"
    os.environ.setdefault("RADAR_RUN_ID", time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}")   # (test history)
    os.environ.setdefault("RADAR_RUN_KIND", level)
    if level not in ("auto", "N1", "N2", "N3", "N4"):
        print(__doc__)
        return 2
    if level == "N4":
        t0 = time.time()
        env = {**os.environ, "RADAR_N4": "1", "RADAR_ALL_TESTS": "1"}
        print("[N4] flexibility battery (tests/test_flexibility.py), several minutes per variant")
        rc = subprocess.run([sys.executable, "-m", "pytest", "--testmon-noselect", "-rf", "-n", "0",
                             os.path.join("tests", "test_flexibility.py")], cwd=ROOT, env=env).returncode
        el = time.time() - t0
        print(f"\n[N4] {'PASSED' if rc == 0 else 'FAILED'} in {el / 60:.1f} min")
        print(f"commit line: Tests: N4 flexibility battery ({el / 60:.1f} min){'' if rc == 0 else ' -- FAILURES'}")
        return 0 if rc == 0 else 1
    lvl, why, ids = choose(level)
    if os.environ.get("RADAR_RUN_KIND") == "auto":
        os.environ["RADAR_RUN_KIND"] = lvl
    n = "all" if ids is None else str(len(ids))
    print(f"[{lvl}] {why} -> {n} tests" + (" + cost table, every case, impact report (full pass)" if lvl == "N3" else ""))
    if dry:
        return 0
    if lvl == "N3":
        return full_pass()
    t0 = time.time()
    st = subprocess.run([sys.executable, os.path.join("radar", "rf", "radar_model.py"), "--selftest"], cwd=ROOT).returncode
    cmd = [sys.executable, "-m", "pytest", "--testmon-noselect", "-rf"]
    if ids is not None:
        ids = sorted(set(ids) & _collect())   # durations may name tests renamed since: pytest refuses an unknown id
        n = str(len(ids))
        if not ids:
            cmd = None
        else:
            cmd.extend(ids)        # on the command line: an @file is lost by the xdist workers (23 October 2026)
    rc = subprocess.run(cmd, cwd=ROOT).returncode if cmd else 0
    el = time.time() - t0
    ok = st == 0 and rc == 0
    print(f"\n[{lvl}] {'PASSED' if ok else 'FAILED'}: self-test {'ok' if st == 0 else 'FAILED'}, {n} tests, "
          f"{el / 60:.1f} min")
    print(f"commit line: Tests: {lvl} ({n} tests, {el / 60:.1f} min){'' if ok else ' -- FAILURES'}")
    if ok:
        shutil.copyfile(PARAMS, LAST)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
