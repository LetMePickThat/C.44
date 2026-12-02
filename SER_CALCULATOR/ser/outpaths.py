"""Layout of the outputs (tool.out_dir), in one place:

    <out>/<model>/<stage>/   the files of one model and one stage (S0: <model>_S0.md, <model>_mesh.npz; S1-S3:
                             <model>_<stage>.npz / .md, maps, cuts, bubbles), file names unchanged
    <out>/_common/<stage>/   the files of a stage common to all models (S0_summary.md, checks.md, progress*.txt,
                             materials_checks.md, MoM caches)
    <out>/_common/           progress_run_all.txt, stage_times.json, validation/, comparison images

`out` is the output root (P.path_of("tool.out_dir")); make=True creates the folder."""
import os

COMMON = "_common"


def root(P) -> str:
    return P.path_of("tool.out_dir")


def _mk(d: str, make: bool) -> str:
    if make:
        os.makedirs(d, exist_ok=True)
    return d


def sdir(out: str, name: str, stage: str, make: bool = False) -> str:
    """Folder of one model and one stage."""
    return _mk(os.path.join(out, name, stage), make)


def sfile(out: str, name: str, stage: str, fn: str) -> str:
    return os.path.join(out, name, stage, fn)


def mesh(out: str, name: str) -> str:
    """The repaired mesh of S0, input of every later stage."""
    return sfile(out, name, "S0", f"{name}_mesh.npz")


def result(out: str, name: str, stage: str, ext: str = "npz") -> str:
    """<model>_<stage>.npz / .md of S0-S3 (S0: the report; its mesh is mesh())."""
    return sfile(out, name, stage, f"{name}_{stage}.{ext}")


def common(out: str, *parts: str, make: bool = False) -> str:
    """<out>/_common/<parts...>; with make=True the folder of the path is created (the path itself when it has no
    extension)."""
    p = os.path.join(out, COMMON, *parts)
    if make:
        os.makedirs(p if not os.path.splitext(p)[1] else os.path.dirname(p), exist_ok=True)
    return p
