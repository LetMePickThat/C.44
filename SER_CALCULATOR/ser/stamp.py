"""STAMP -- what a result was computed from: the OBJ file (sha256), the parameter values (sha256 of the values
only, so that comments, sources and dates do not invalidate) and the tool version. Every stage stores its stamp; a
stage refuses inputs whose OBJ no longer matches, and run_all.py recomputes a stage whose stamp differs."""
from __future__ import annotations

import hashlib
import json
import os

import numpy as np

from ser import __version__


def file_sha(path: str) -> str:
    """sha256 of a text file (the model OBJ) with CRLF read as LF: git (core.autocrlf) checks the same OBJ out as CRLF
    on one PC and LF on another, and the hash must not depend on the PC (2 Dec 2026)."""
    with open(path, "rb") as fh:
        data = fh.read()
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


# parameters that never change a computed result: checks, display, speed-only settings
NOT_IN_STAMP = ("checks.", "view.", "cuts.", "tool.", "physics.engine", "physics.gpu_batch", "physics.n_workers",
                "models.names", "models.force_mirror_x", "models.refine_off", "models.grid_deg",
                "mesh.refine_warn_", "physics.edge_rho_power")                 # report only (S0 refinement warning)             # the list of models to compute is no input of a result (user 1 Dec 2026:
                                            # adding a model had made every other model out of date)


# parameters each stage depends on (cumulative: a stage depends on those of the earlier stages too)
STAGE_PARAMS = {
    "S0": ("radar.", "models.", "mesh.", "frame.", "angles.symmetry_rule", "angles.use_symmetry",
           "physics.sharp_edge_deg"),
    "S1": ("frequencies.", "polarisation.", "angles.", "physics.rays_per_lambda", "physics.ray_grid",
           "physics.tube_integral", "peaks."),
    "S2": ("physics.max_bounces", "physics.reciprocity"),
    "S3": ("physics.edge",),
}
ORDER = ("S0", "S1", "S2", "S3")


def params_sha(P, stage: str = "", name: str = "") -> str:
    """sha256 of the parameter values a stage depends on (all result parameters when no stage is given); for a model,
    whether its left/right mirror is forced (models.force_mirror_x: only that model's results depend on it)."""
    if stage:
        pref = tuple(x for st in ORDER[:ORDER.index(stage) + 1] for x in STAGE_PARAMS[st])
        keep = lambda k: k.startswith(pref) and not k.startswith(NOT_IN_STAMP)
    else:
        keep = lambda k: not k.startswith(NOT_IN_STAMP)
    vals = {k: v["value"] for k, v in sorted(P._e.items()) if keep(k)}
    vals["__radar_bands__"] = P.bands()
    if name and name in refine_off(P):                # the model's own refinement switch (every stage, S0 included)
        vals["__refine_off__"] = True
    if name and stage not in ("", "S0") and name in forced_mirror(P):
        vals["__mirror_x_forced__"] = True
    if name and stage not in ("", "S0") and name in grid_overrides(P):   # the model's own angular step (GUI)
        vals["__grid_deg__"] = float(grid_overrides(P)[name])
    if name and stage not in ("", "S0"):              # the model's materials (step M2): its assignment and their values
        from ser.materials import stamp_text
        mt = stamp_text(P, name)
        if mt:
            vals["__materials__"] = mt
            # edge weights rho^p (physics.edge_rho_power, 3 Dec 2026): entered only for the materials whose p is not 1,
            # so that the S3 results of models without such materials stay current
            if stage == "S3":
                from ser.materials import TRANSPARENT, edge_powers
                pw = edge_powers(P)
                q = {m: pw["transparent" if d["type"] in TRANSPARENT else "opaque"]
                     for m, d in json.loads(mt)["mats"].items() if d is not None}
                q = {m: p for m, p in q.items() if p != 1.0}
                if q:
                    vals["__edge_rho_power__"] = q
    return hashlib.sha256(json.dumps(vals, sort_keys=True, default=str).encode()).hexdigest()


def obj_path(P, name: str) -> str:
    return os.path.join(P.path_of("models.dir"), f"{name}.obj")


def current(P, name: str, stage: str = "") -> dict:
    return dict(obj_sha=file_sha(obj_path(P, name)), params_sha=params_sha(P, stage, name), tool_version=__version__)


MIRROR_X = "mirror az -> -az (plane nose / el 90)"     # the left/right mirror: x -> -x, plane of the nose and +Y


def refine_off(P) -> list:
    """Models whose curved-surface refinement is not done (models.refine_off; user, 2 Dec 2026: faceted shapes)."""
    try:
        return list(P.get("models.refine_off"))
    except KeyError:
        return []


GRID_MIN_DEG, GRID_MAX_DEG = 0.1, 10.0


def grid_steps() -> list:
    """The angular steps a model can take (user, 2 Dec 2026: 0.1 to 10 deg): the divisors 30 / n of 30 deg written
    with at most 3 decimals, so that the grid holds the 30 deg nodes of the radar tables (and 90 deg) exactly."""
    out = set()
    for n in range(1, 1000):
        g = 30.0 / n
        if GRID_MIN_DEG - 1e-12 <= g <= GRID_MAX_DEG + 1e-12 and abs(g - round(g, 3)) < 1e-12:
            out.add(round(g, 3))
    return sorted(out)


def snap_grid(x: float) -> float:
    """The valid angular step nearest to x (clamped to 0.1 .. 10 deg)."""
    x = min(max(float(x), GRID_MIN_DEG), GRID_MAX_DEG)
    return min(grid_steps(), key=lambda g: (abs(g - x), g))


def grid_overrides(P) -> dict:
    """models.grid_deg: {model: angular step} set in the GUI (user, 2 Dec 2026); the others take angles.grid_deg."""
    try:
        return dict(P.get("models.grid_deg"))
    except KeyError:
        return {}


def model_grid(P, name: str) -> float:
    """Angular step of the main az / el grid of a model, deg."""
    return float(grid_overrides(P).get(name, P.get("angles.grid_deg")))


def forced_mirror(P) -> list:
    """Models whose left/right mirror (MIRROR_X) is used even when S0 did not find it exact (user, 1 Dec 2026: half
    the directions computed, the other side by mirror; approximate for a model that is not exactly symmetric)."""
    try:
        return list(P.get("models.force_mirror_x"))
    except KeyError:
        return []


# ---------------------------------------------------------------- results per band (user, 1 Dec 2026)
# Every stage file (S1..S3) holds the bands computed so far, each with its own stamp (stamp_<band>, the json of
# current() when that band was computed); a band never computed is absent. Files written before keep the file stamp.
def band_keys(b: str):
    return (f"f_{b}_hz", f"S_{b}", f"S_cone_{b}", f"Sb_{b}", f"Sb_cone_{b}", f"ray_spacing_{b}_m", f"stat_{b}",
            f"Se_{b}", f"Se_cone_{b}", f"Sdd_{b}", f"stamp_{b}",
            f"S_peak_{b}", f"Sb_peak_{b}", f"Se_peak_{b}", f"peak_az_deg_{b}", f"peak_el_deg_{b}")   # narrow peaks


def band_stamp(z, b: str) -> dict:
    if f"stamp_{b}" in z:
        return json.loads(str(z[f"stamp_{b}"]))
    return of_npz(z)


def bands_in(z, P) -> list:
    return [b for b in P.bands() if f"S_{b}" in z]


def band_state(P, name: str, stage: str, path: str, b: str, cur: dict = None) -> str:
    """'ok', 'stale' or 'missing' for one band of a stage file."""
    if not os.path.exists(path):
        return "missing"
    try:
        with np.load(path) as z:
            if f"S_{b}" not in z and not (stage == "S0"):
                return "missing"
            st = of_npz(z) if stage == "S0" else band_stamp(z, b)
    except Exception:                          # being written
        return "missing"
    return "ok" if st == (cur or current(P, name, stage)) else "stale"


def save_bands(path: str, sv: dict, new_bands, P) -> list:
    """Write a stage file: the bands just computed (sv) plus, from the file already there, every other band computed
    before on the same direction grid, with its own stamp. Returns the bands kept from the earlier file."""
    for b in new_bands:
        sv[f"stamp_{b}"] = np.array(json.dumps({k: str(sv[k]) for k in ("obj_sha", "params_sha", "tool_version")}))
    kept = []
    if os.path.exists(path):
        with np.load(path) as z:
            same = all(k in z and np.array_equal(z[k], sv[k]) for k in ("az_deg", "el_deg", "cone_az_deg", "cone_el_deg"))
            for b in P.bands():
                if b in new_bands or f"S_{b}" not in z or not same:
                    continue
                for k in band_keys(b):
                    if k in z:
                        sv[k] = z[k]
                if f"stamp_{b}" not in z:
                    sv[f"stamp_{b}"] = np.array(json.dumps(of_npz(z)))
                kept.append(b)
    np.savez_compressed(path, **sv)
    return kept


def of_npz(z) -> dict:
    return {k: (str(z[k]) if k in z else "") for k in ("obj_sha", "params_sha", "tool_version")}


def check_obj(P, name: str, z, what: str) -> None:
    """Stop when the input of a stage was made from another version of the model's OBJ."""
    cur = file_sha(obj_path(P, name))
    got = str(z["obj_sha"]) if "obj_sha" in z else ""
    if got != cur:
        raise RuntimeError(f"{what}: made from another version of models/{name}.obj (or before stamps existed); "
                           f"run python run_all.py {name}  (or the earlier stages) first")
