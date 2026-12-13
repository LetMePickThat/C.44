"""R-1 (user, 13 December 2026): the project's files by segment -- truth/ (the world), radar/ (RF, planning,
tracking, the radar in the loop), cms/ (combat management), sim/ (the orchestration), infra/, ui/. No code imports a
module by its former path (infra/legacy.py keeps them only for the files pickled before the move). Radar Suite dropped
and ui/suite renamed ui/common (user, 13 December 2026): ui.suite.* is a former path too."""
import ast
import os

from infra import legacy

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", "scenarios", "assets", "Documentation", ".git"}


def _sources():
    for root, dirs, files in os.walk(APP):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                yield os.path.join(root, f)


def test_no_former_module_path():
    bad = []
    for path in _sources():
        if path.endswith(os.path.join("infra", "legacy.py")):
            continue
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                mods = [node.module or ""] + [f"{node.module}.{a.name}" for a in node.names]
            else:
                continue
            bad += [f"{os.path.relpath(path, APP)}:{node.lineno}: {m}" for m in mods
                    if m in legacy.PACKAGES or m.split(".")[0] in legacy.PACKAGES or legacy.new_name(m)]
    assert not bad, bad


def test_former_paths_resolve():
    """A file pickled before R-1 names its classes by their former modules: they load as the new ones."""
    import pickle
    from radar.loop.tables import LookTables
    from radar.rf.antenna import Beam
    data = pickle.dumps(Beam, protocol=0).replace(b"radar.rf.antenna", b"core.rf.antenna")
    assert pickle.loads(data) is Beam
    assert pickle.loads(pickle.dumps(LookTables, protocol=0).replace(b"radar.loop.tables", b"loop.tables")) is LookTables


def test_ui_suite_paths_resolve():
    """ui/suite renamed ui/common (user, 13 December 2026): a class pickled under ui.suite.<module> (or the former
    suite.<module>) loads as the one of ui.common.<module>."""
    import pickle
    from ui.common.selection import Selection
    data = pickle.dumps(Selection, protocol=0)
    assert pickle.loads(data.replace(b"ui.common.selection", b"ui.suite.selection")) is Selection
    assert pickle.loads(data.replace(b"ui.common.selection", b"suite.selection")) is Selection


def test_common_never_imports_an_app():
    """ui/common/ (the parts the three apps share) never imports ui/gui/ nor an app's entry point (the rule of the
    former tests/test_suite.py, user 10 December 2026, kept for the shared package)."""
    former = ("ui.gui", "main", "scenario_tool", "radar_player")
    bad = []
    for root, _dirs, files in os.walk(os.path.join(APP, "ui", "common")):
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(root, f)
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), path)
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    mods = [node.module or ""]
                bad += [f"{os.path.relpath(path, APP)}: {m}" for m in mods
                        if any(m == x or m.startswith(x + ".") for x in former)]
    assert not bad, bad
