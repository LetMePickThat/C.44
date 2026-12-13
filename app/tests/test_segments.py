"""R-1 (user, 13 December 2026): the project's files by segment -- truth/ (the world), radar/ (RF, planning,
tracking, the radar in the loop), cms/ (combat management), sim/ (the orchestration), infra/, ui/. No code imports a
module by its former path (infra/legacy.py keeps them only for the files pickled before the move)."""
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
                    if m.split(".")[0] in legacy.PACKAGES or legacy.new_name(m)]
    assert not bad, bad


def test_former_paths_resolve():
    """A file pickled before R-1 names its classes by their former modules: they load as the new ones."""
    import pickle
    from radar.loop.tables import LookTables
    from radar.rf.antenna import Beam
    data = pickle.dumps(Beam, protocol=0).replace(b"radar.rf.antenna", b"core.rf.antenna")
    assert pickle.loads(data) is Beam
    assert pickle.loads(pickle.dumps(LookTables, protocol=0).replace(b"radar.loop.tables", b"loop.tables")) is LookTables
