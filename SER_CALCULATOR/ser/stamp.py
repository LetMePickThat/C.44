"""STAMP -- what a result was computed from: the OBJ file (sha256), the parameter values (sha256 of the values
only, so that comments, sources and dates do not invalidate) and the tool version. Every stage stores its stamp; a
stage refuses inputs whose OBJ no longer matches, and run_all.py recomputes a stage whose stamp differs."""
from __future__ import annotations

import hashlib
import json
import os

from ser import __version__


def file_sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# parameters that never change a computed result: checks, display, speed-only settings
NOT_IN_STAMP = ("checks.", "view.", "cuts.", "tool.", "physics.engine", "physics.gpu_batch", "physics.n_workers",
                "models.names")             # the list of models to compute is no input of a result (user 1 Dec 2026:
                                            # adding a model had made every other model out of date)


# parameters each stage depends on (cumulative: a stage depends on those of the earlier stages too)
STAGE_PARAMS = {
    "S0": ("radar.", "models.", "mesh.", "frame.", "angles.symmetry_rule", "angles.use_symmetry",
           "physics.sharp_edge_deg"),
    "S1": ("frequencies.", "polarisation.", "angles.", "physics.rays_per_lambda", "physics.ray_grid",
           "physics.tube_integral"),
    "S2": ("physics.max_bounces", "physics.reciprocity"),
    "S3": ("physics.edge",),
}
ORDER = ("S0", "S1", "S2", "S3")


def params_sha(P, stage: str = "") -> str:
    """sha256 of the parameter values a stage depends on (all result parameters when no stage is given)."""
    if stage:
        pref = tuple(x for st in ORDER[:ORDER.index(stage) + 1] for x in STAGE_PARAMS[st])
        keep = lambda k: k.startswith(pref) and not k.startswith(NOT_IN_STAMP)
    else:
        keep = lambda k: not k.startswith(NOT_IN_STAMP)
    vals = {k: v["value"] for k, v in sorted(P._e.items()) if keep(k)}
    vals["__radar_bands__"] = P.bands()
    return hashlib.sha256(json.dumps(vals, sort_keys=True, default=str).encode()).hexdigest()


def obj_path(P, name: str) -> str:
    return os.path.join(P.path_of("models.dir"), f"{name}.obj")


def current(P, name: str, stage: str = "") -> dict:
    return dict(obj_sha=file_sha(obj_path(P, name)), params_sha=params_sha(P, stage), tool_version=__version__)


def of_npz(z) -> dict:
    return {k: (str(z[k]) if k in z else "") for k in ("obj_sha", "params_sha", "tool_version")}


def check_obj(P, name: str, z, what: str) -> None:
    """Stop when the input of a stage was made from another version of the model's OBJ."""
    cur = file_sha(obj_path(P, name))
    got = str(z["obj_sha"]) if "obj_sha" in z else ""
    if got != cur:
        raise RuntimeError(f"{what}: made from another version of models/{name}.obj (or before stamps existed); "
                           f"run python run_all.py {name}  (or the earlier stages) first")
