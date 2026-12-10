"""Radar Suite (suite/): built from a blank page, independent of the former tools (user, 10 December 2026)."""
import ast
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
FORMER = ("gui", "main", "scenario_tool", "radar_player")      # the former tools and their entry points


def _suite_files():
    out = [os.path.join(APP, "radar_suite.py")]
    for root, _dirs, files in os.walk(os.path.join(APP, "suite")):
        out += [os.path.join(root, f) for f in files if f.endswith(".py")]
    return sorted(out)


def test_suite_never_imports_the_former_tools():
    """G0': no import of gui/ nor of the former tools' entry points in suite/ and radar_suite.py."""
    bad = []
    for path in _suite_files():
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), path)
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                mods = [node.module or ""]
            bad += [f"{os.path.relpath(path, APP)}: {m}" for m in mods
                    if any(m == f or m.startswith(f + ".") for f in FORMER)]
    assert not bad, bad


def test_suite_loads_nothing_of_the_former_tools():
    """G0': the window built (offscreen) on a work file, not one module of gui/ nor of the former entry points is
    loaded, even indirectly through core/, sim/ or loop/."""
    code = ("import os, sys; os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "from PyQt5.QtWidgets import QApplication\n"
            "app = QApplication(sys.argv)\n"
            "from suite.window import SuiteWindow\n"
            "w = SuiteWindow(os.path.join('scenarios', 'KKV test.json'))\n"
            "for i in range(3): w.show_layer(i)\n"
            f"former = {FORMER!r}\n"
            "print(sorted(m for m in sys.modules if any(m == f or m.startswith(f + '.') for f in former)))\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=APP, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1] == "[]", out.stdout
