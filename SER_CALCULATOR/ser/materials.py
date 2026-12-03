"""MATERIALS -- the surface materials of the models (step M1, user 2 Dec 2026).

Library: the [materials.<name>] entries of ser_params.toml (type and parameters; types pec, conductor, dielectric,
coated_pec, slab, resistive_sheet). Assignment: models/<model>.materials.json, one material per polygon of the source
OBJ (face index = order of the 'f' lines), the faces not listed taking material_assign.default_material. The file
carries the sha256 of the OBJ it was made for: if the OBJ changes, the assignment is flagged to be checked.

Macro faces (editor selection only): neighbouring polygons whose normals are less than an angle apart are one macro face
(a cylinder of many facets stays one face); the assignment is stored per polygon, so it does not depend on that angle.
No physics here: the materials enter the computation in step M2.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

TYPES = {"pec": (), "conductor": ("sigma_s_m",), "dielectric": ("eps_r",),
         "coated_pec": ("thickness_m", "eps_r", "mu_chi0", "mu_fr_ghz"), "slab": ("thickness_m", "eps_r"),
         "resistive_sheet": ("rs_ohm_sq",)}
VERSION = 1
THICK_TYPES = ("slab", "coated_pec")               # the types with a thickness (thickness_m)
# editor groups (user, 2 Dec 2026: folding categories), in this order; a material gives its own in 'category'
CATEGORIES = ("Metals", "Composites and structure", "Radomes and windows", "IR domes", "Canopy films and sheets",
              "Absorbers and coatings", "Thermal protection and ablatives", "Satellite thermal and power", "Other")
NOT_PHYSICS = ("category", "label")   # library fields left out of the stamps (display_rgb stays in: older stamps)


def variant(name: str, thickness_m: float) -> str:
    """Key of a material at a thickness of its own (thickness override of some faces, user 2 Dec 2026)."""
    return f"{name}@{1e3 * float(thickness_m):g}mm"


class Library(dict):
    """{name: {type, <parameters>, display_rgb, category}}; a key '<name>@<t>mm' (variant) gives the material with
    thickness_m = t / 1000 (faces whose thickness is overridden in the editor)."""

    @staticmethod
    def _split(key):
        if isinstance(key, str) and "@" in key and key.endswith("mm"):
            base, t = key.rsplit("@", 1)
            try:
                return base, float(t[:-2]) / 1e3
            except ValueError:
                return None, None
        return None, None

    def __missing__(self, key):
        base, t = self._split(key)
        if base is not None and dict.__contains__(self, base) and self[base]["type"] in THICK_TYPES:
            return dict(self[base], thickness_m=t)
        raise KeyError(key)

    def __contains__(self, key):
        if dict.__contains__(self, key):
            return True
        base, _ = self._split(key)
        return base is not None and dict.__contains__(self, base) and self[base]["type"] in THICK_TYPES

    def get(self, key, default=None):
        return self[key] if key in self else default


def library(P) -> "Library":
    """{name: {type, <parameters>, display_rgb, category}} of every material of the parameter file, checked."""
    out = Library()
    for k in P._e:
        if k.startswith("materials.") and k.count(".") == 2:
            _, name, field = k.split(".")
            out.setdefault(name, {})[field] = P.get(k)
    for name, m in out.items():
        t = m.get("type")
        if t not in TYPES:
            raise ValueError(f"{P.path}: materials.{name}.type '{t}' unknown ({', '.join(TYPES)})")
        miss = [f for f in TYPES[t] if f not in m]
        if miss:
            raise ValueError(f"{P.path}: materials.{name} ({t}) needs {', '.join(miss)}")
        m.setdefault("display_rgb", [0.7, 0.7, 0.7])
        m.setdefault("category", "Other")
    d = default_material(P)
    if d not in out:
        raise ValueError(f"{P.path}: material_assign.default_material '{d}' is not in the library")
    return out


def default_material(P) -> str:
    return str(P.get("material_assign.default_material"))


# ---------------------------------------------------------------- the source OBJ, polygon by polygon
@dataclass
class Faces:
    V: np.ndarray            # (n, 3) vertices, welded
    T: np.ndarray            # (m, 3) triangles
    tri_face: np.ndarray     # (m,) source polygon of each triangle
    n_faces: int             # polygons of the OBJ
    face_obj: np.ndarray     # (n_faces,) object / group index of each polygon
    obj_names: List[str]
    area: np.ndarray         # (n_faces,) m2
    normal: np.ndarray       # (m, 3) unit normal of each triangle


def source_faces(P, name: str) -> Faces:
    """The source OBJ of a model triangulated polygon by polygon (the triangles keep their polygon index)."""
    from ser import mesh as M
    path = os.path.join(P.path_of("models.dir"), f"{name}.obj")
    raw = M.read_obj(path, float(P.get("models.unit_m")))
    T, tface, _ = M.triangulate(raw, float(P.get("mesh.weld_tol_m")), face_index=True)   # as S0
    V, lab = M.weld(raw.verts, float(P.get("mesh.weld_tol_m")))
    T = lab[T]
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = 0.5 * np.linalg.norm(cr, axis=1)
    nrm = cr / np.where(a > 0, 2 * a, 1.0)[:, None]
    area = np.bincount(tface, weights=a, minlength=len(raw.polys))
    return Faces(V, T, tface, len(raw.polys), np.asarray(raw.poly_obj), list(raw.obj_names), area, nrm)


def macro_faces(fc: Faces, angle_deg: float) -> np.ndarray:
    """(n_faces,) macro face label of every polygon: polygons sharing an edge with normals less than angle_deg apart
    belong to the same macro face (and every triangle of one polygon to the same one)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    T, nt = fc.T, len(fc.T)
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    E.sort(axis=1)
    tri = np.tile(np.arange(nt), 3)
    o = np.lexsort((E[:, 1], E[:, 0]))
    E, tri = E[o], tri[o]
    same = np.flatnonzero(np.all(E[1:] == E[:-1], axis=1))
    a, b = tri[same], tri[same + 1]
    cos = (fc.normal[a] * fc.normal[b]).sum(1)
    keep = (cos >= np.cos(np.radians(angle_deg))) | (fc.tri_face[a] == fc.tri_face[b])
    # graph on polygons: an edge kept joins the polygons of its two triangles; a polygon's own triangles are one node
    pa, pb = fc.tri_face[a[keep]], fc.tri_face[b[keep]]
    n = fc.n_faces
    g = coo_matrix((np.ones(len(pa)), (pa, pb)), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    return lab


# ---------------------------------------------------------------- the assignment file
def assign_path(P, name: str) -> str:
    return os.path.join(P.path_of("models.dir"), f"{name}.materials.json")


def _ranges(idx: np.ndarray) -> List[List[int]]:
    idx = np.unique(idx)
    if not len(idx):
        return []
    cut = np.flatnonzero(np.diff(idx) != 1)
    starts = np.r_[idx[0], idx[cut + 1]]
    ends = np.r_[idx[cut], idx[-1]]
    return [[int(s), int(e)] for s, e in zip(starts, ends)]


def load_assignment(P, name: str, n_faces: Optional[int] = None) -> dict:
    """{'materials': (n_faces,) array of material names, 'thickness_m': (n_faces,) own thickness (NaN = the
    material's), 'obj_sha_ok': bool, 'path', 'exists'}; faces not listed take the default material."""
    from ser.stamp import file_sha, obj_path
    path = assign_path(P, name)
    if n_faces is None:
        n_faces = source_faces(P, name).n_faces
    mats = np.full(n_faces, default_material(P), dtype=object)
    thick = np.full(n_faces, np.nan)
    if not os.path.exists(path):
        return dict(materials=mats, thickness_m=thick, obj_sha_ok=True, path=path, exists=False)
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    for mat, rr in d.get("faces", {}).items():
        for s, e in rr:
            mats[s:min(e, n_faces - 1) + 1] = mat
    for t, rr in d.get("thickness_mm", {}).items():                  # thickness overrides (user, 2 Dec 2026)
        for s, e in rr:
            thick[s:min(e, n_faces - 1) + 1] = float(t) / 1e3
    ok = d.get("obj_sha") == file_sha(obj_path(P, name)) and d.get("n_faces") == n_faces
    return dict(materials=mats, thickness_m=thick, obj_sha_ok=ok, path=path, exists=True)


def face_keys(mats: np.ndarray, thick: Optional[np.ndarray]) -> np.ndarray:
    """Material key of every polygon: its material, or its variant at its own thickness (Library)."""
    keys = np.asarray(mats, dtype=object).copy()
    if thick is not None:
        for i in np.flatnonzero(np.isfinite(thick)):
            keys[i] = variant(keys[i], thick[i])
    return keys


def save_assignment(P, name: str, mats: np.ndarray, thick: Optional[np.ndarray] = None) -> str:
    """Write models/<model>.materials.json: the faces of every material but the default one, as index ranges, and
    the faces with a thickness of their own ('thickness_mm': {mm: ranges}, only for materials with a thickness)."""
    from ser.stamp import file_sha, obj_path
    d = default_material(P)
    mats = np.asarray(mats, dtype=object)
    faces = {str(m): _ranges(np.flatnonzero(mats == m)) for m in sorted(set(mats) - {d})}
    doc = dict(version=VERSION, model=name, obj=f"{name}.obj", obj_sha=file_sha(obj_path(P, name)),
               n_faces=int(len(mats)), default_material=d, saved=time.strftime("%Y-%m-%d %H:%M"), faces=faces)
    path = assign_path(P, name)
    tmp = path + ".tmp"
    head = {k: v for k, v in doc.items() if k != "faces"}
    lines = [json.dumps(head, indent=1)[:-2] + ',\n "faces": {']             # one line of ranges per material
    lines += [f' {json.dumps(m)}: {json.dumps(r, separators=(",", ":"))}' + ("," if i < len(faces) - 1 else "")
              for i, (m, r) in enumerate(faces.items())]
    lib = library(P)
    tk = {}
    if thick is not None:
        th = np.asarray(thick, float)
        ok = np.isfinite(th) & np.array([lib.get(m, {}).get("type") in THICK_TYPES for m in mats], bool)
        for t in sorted(set(np.round(1e3 * th[ok], 6))):
            tk[f"{t:g}"] = _ranges(np.flatnonzero(ok & np.isclose(1e3 * th, t, rtol=0, atol=1e-6)))
    if tk:
        lines += [" },", ' "thickness_mm": {']
        lines += [f' {json.dumps(t)}: {json.dumps(r, separators=(",", ":"))}' + ("," if i < len(tk) - 1 else "")
                  for i, (t, r) in enumerate(tk.items())]
    lines += [" }", "}"]
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
    return path


def area_by_material(fc: Faces, mats: np.ndarray) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for m in sorted(set(mats)):
        out[str(m)] = float(fc.area[np.asarray(mats) == m].sum())
    return out


# ---------------------------------------------------------------- physics: reflection coefficients (step M2)
# Coefficients of the TANGENTIAL electric field (both -1 on a perfect conductor), time convention e^{+j omega t}
# (eps = eps' - j eps''), the tool's phase convention (exp(+2 j k s) for a point s closer to the radar). Transmission
# line view of a layered surface: TE: Z0 = eta0 / cos(theta), Z_i = eta0 mu_r k0 / kz_i; TM: Z0 = eta0 cos(theta),
# Z_i = eta0 kz_i / (k0 eps_r); kz_i = k0 sqrt(mu_r eps_r - sin^2 theta) with Im(kz) <= 0 (decaying).
ETA0 = 376.730313668
EPS0 = 8.8541878128e-12
C0 = 299792458.0
ANGLE_STEP_DEG = 0.5                 # the tables: incidence angle 0 .. 90 deg by this step


def _cplx(v) -> complex:
    return complex(v[0], v[1]) if isinstance(v, (list, tuple)) else complex(v)


def _kz(k0, er, mr, s2):
    kz = k0 * np.sqrt(mr * er - s2 + 0j)
    return np.where(np.imag(kz) > 0, -kz, kz)


def reflection(mat: dict, f_hz: float, cos_t: np.ndarray):
    """(gamma_TE, gamma_TM) of a material at frequency f for incidence cosines cos_t (complex arrays). slab and
    resistive_sheet are free-standing sheets here (reflection only; their transmission is step M3)."""
    cos_t = np.clip(np.asarray(cos_t, float), 1e-6, 1.0)
    s2 = 1.0 - cos_t ** 2
    k0 = 2 * np.pi * f_hz / C0
    t = mat["type"]
    if t == "pec":
        g = -np.ones_like(cos_t, dtype=complex)
        return g, g.copy()
    z0te, z0tm = ETA0 / cos_t, ETA0 * cos_t

    def zz(er, mr):
        kz = _kz(k0, er, mr, s2)
        return ETA0 * mr * k0 / kz, ETA0 * kz / (k0 * er), kz
    if t in ("conductor", "dielectric"):
        er = (1.0 - 1j * float(mat["sigma_s_m"]) / (2 * np.pi * f_hz * EPS0)) if t == "conductor" else _cplx(mat["eps_r"])
        zte, ztm, _ = zz(er, 1.0)
    elif t == "coated_pec":
        er = _cplx(mat["eps_r"])
        mr = 1.0 + float(mat["mu_chi0"]) / (1.0 + 1j * f_hz / (float(mat["mu_fr_ghz"]) * 1e9))
        mr = complex(mr.real, -abs(mr.imag))                   # lossy: mu' - j mu''
        z1te, z1tm, kz = zz(er, mr)
        tn = np.tan(kz * float(mat["thickness_m"]))
        zte, ztm = 1j * z1te * tn, 1j * z1tm * tn               # layer on a perfect conductor
    elif t == "slab":
        er = _cplx(mat["eps_r"])
        z1te, z1tm, kz = zz(er, 1.0)
        tn = np.tan(kz * float(mat["thickness_m"]))
        zte = z1te * (z0te + 1j * z1te * tn) / (z1te + 1j * z0te * tn)
        ztm = z1tm * (z0tm + 1j * z1tm * tn) / (z1tm + 1j * z0tm * tn)
    elif t == "resistive_sheet":
        rs = float(mat["rs_ohm_sq"])
        zte, ztm = rs * z0te / (rs + z0te), rs * z0tm / (rs + z0tm)
    else:
        raise ValueError(f"material type '{t}' unknown")
    return (zte - z0te) / (zte + z0te), (ztm - z0tm) / (ztm + z0tm)


TRANSPARENT = ("slab", "resistive_sheet")          # types with a transmitted ray (step M3)
BRANCH_MIN = 0.03                                    # M3 (user 2 Dec 2026): a reflected or transmitted branch whose
                                                     # coefficient stays under this (amplitude) over the band is dropped
MAX_CROSSINGS = 2                                    # M3: transparent surfaces crossed at most on the way back


def transmission(mat: dict, f_hz: float, cos_t: np.ndarray):
    """(t_TE, t_TM) of the tangential electric field through a free-standing slab or resistive sheet (free space on
    both sides, the ray going on in the same direction; lateral shift of the slab neglected); 0 for opaque types.
    ABCD of the layer between two Z0: t = 2 / (A + B / Z0 + C Z0 + D)."""
    cos_t = np.clip(np.asarray(cos_t, float), 1e-6, 1.0)
    t = mat["type"]
    if t not in TRANSPARENT:
        z = np.zeros_like(cos_t, dtype=complex)
        return z, z.copy()
    s2 = 1.0 - cos_t ** 2
    k0 = 2 * np.pi * f_hz / C0
    out = []
    for z0, te in ((ETA0 / cos_t, True), (ETA0 * cos_t, False)):
        if t == "resistive_sheet":
            A, B, Cc, D = 1.0, 0.0, 1.0 / float(mat["rs_ohm_sq"]), 1.0
        else:
            er = _cplx(mat["eps_r"])
            kz = _kz(k0, er, 1.0, s2)
            z1 = ETA0 * k0 / kz if te else ETA0 * kz / (k0 * er)
            ph = kz * float(mat["thickness_m"])
            A, B, Cc, D = np.cos(ph), 1j * z1 * np.sin(ph), 1j * np.sin(ph) / z1, np.cos(ph)
        out.append(2.0 / (A + B / z0 + Cc * z0 + D))
    return out[0], out[1]


def tables(lib: Dict[str, dict], names: List[str], freqs) -> np.ndarray:
    """(n_mat, n_f, n_angle, 4 [r_TE, r_TM, t_TE, t_TM], 2 [re, im]) float32 tables of the materials 'names'
    (index order), angle from the normal 0 .. 90 deg by ANGLE_STEP_DEG (t = 0 for the opaque types)."""
    ang = np.radians(np.arange(0.0, 90.0 + 1e-9, ANGLE_STEP_DEG))
    out = np.zeros((len(names), len(freqs), len(ang), 4, 2), np.float32)
    for i, m in enumerate(names):
        for j, f in enumerate(freqs):
            c = np.cos(ang)
            for q, g in enumerate(reflection(lib[m], float(f), c) + transmission(lib[m], float(f), c)):
                out[i, j, :, q, 0], out[i, j, :, q, 1] = g.real, g.imag
    return out


def transparent_flags(lib: Dict[str, dict], names: List[str]) -> np.ndarray:
    """1 for the materials of 'names' that transmit (slab, resistive_sheet), else 0."""
    return np.array([1 if lib[m]["type"] in TRANSPARENT else 0 for m in names], np.int32)


def model_materials(P, name: str, tri_face: Optional[np.ndarray]):
    """(names, index per triangle of the repaired mesh) of a model, or (None, None) when it is all perfect conductor
    (no assignment file, or every face pec): the stages then keep their perfect-conductor kernels."""
    path = assign_path(P, name)
    if not os.path.exists(path):
        return None, None
    lib = library(P)
    with open(path, encoding="utf-8") as fh:
        n_faces = int(json.load(fh)["n_faces"])
    a = load_assignment(P, name, n_faces)
    if not a["obj_sha_ok"]:
        raise RuntimeError(f"{path}: made for another version of {name}.obj; check it in the Materials editor")
    mats = face_keys(a["materials"], a["thickness_m"])                # variants for the thickness overrides
    used = sorted(set(mats))
    unknown = [m for m in used if m not in lib]
    if unknown:
        raise ValueError(f"{path}: materials not in the library: {', '.join(unknown)}")
    if all(lib[m]["type"] == "pec" for m in used):
        return None, None
    if tri_face is None:
        raise RuntimeError(f"{name}: the mesh check result has no face index (made before materials); run the mesh "
                           f"check again (python s0_mesh_check.py {name})")
    idx = {m: i for i, m in enumerate(used)}
    return used, np.array([idx[m] for m in mats[tri_face]], np.int32)


def stamp_text(P, name: str) -> str:
    """What the results of a model depend on in its materials: the assignment file and the definitions of the
    materials it uses ('' when none); entered in the stamps of S1..S3."""
    path = assign_path(P, name)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    lib = library(P)
    used = sorted(set(d.get("faces", {})) | {default_material(P)})
    phys = lambda m: None if lib.get(m) is None else {k: v for k, v in lib[m].items() if k not in NOT_PHYSICS}
    doc = dict(faces=d.get("faces"), n_faces=d.get("n_faces"), obj_sha=d.get("obj_sha"), mats={m: phys(m) for m in used})
    if d.get("thickness_mm"):                                         # only when there are overrides (stamps kept)
        doc["thickness_mm"] = d["thickness_mm"]
    return json.dumps(doc, sort_keys=True, default=str)


# ---------------------------------------------------------------- symmetry of the assignment (user, 2 Dec 2026)
SYM_BREAK_MAX = 1e-3     # a symmetry is kept by the stages while at most this share of the area changes material


def mirror_partners(V: np.ndarray, T: np.ndarray, Rs) -> list:
    """For each matrix R of Rs (acting on vectors of V, V centred on the symmetry centre): (j, d), the triangle of
    the surface closest to the image of every triangle's centre and its distance (exact closest point; the nearest
    triangle centre or a sampled surface misread the material borders: FR's symmetric assignment read 0.4-0.8 %
    asymmetric, 0.03 % exactly)."""
    import open3d as o3d
    sc = o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.core.Tensor(V.astype(np.float32)), o3d.core.Tensor(T.astype(np.uint32)))
    cen = V[T].mean(1)
    out = []
    for R in Rs:
        q = sc.compute_closest_points(o3d.core.Tensor((cen @ np.asarray(R).T).astype(np.float32)))
        j = q["primitive_ids"].numpy().astype(np.int64)
        d = np.linalg.norm(q["points"].numpy().astype(np.float64) - cen @ np.asarray(R).T, axis=1)
        out.append((j, d))
    return out


def symmetry_check(P, name: str, fc: "Faces", mats: np.ndarray) -> dict:
    """The symmetries the stages would use for this model (those S0 found in the geometry, and the forced left/right
    mirror) tested against an assignment (mats, one material per polygon of the source OBJ, saved or not), on the
    source mesh. Per symmetry: share of the area whose image misses the surface (geometry, beyond
    mesh.symmetry_area_tol_m), share whose image lands on another material (materials, geometry matched), whether the
    stages keep it, the polygons on both sides of every material break and the pairs of materials involved.
    Raises FileNotFoundError without the mesh check result."""
    from ser import frame as F, mesh as M
    from ser.stamp import MIRROR_X, forced_mirror
    from ser import outpaths as OP
    s0 = OP.mesh(OP.root(P), name)
    if not os.path.exists(s0):
        raise FileNotFoundError(f"{s0}: run the mesh check (S0) first")
    with np.load(s0) as z:
        Vr = z["V"]
        syms = [str(x) for x in z["symmetries_used"]] if bool(P.get("angles.use_symmetry")) else []
    forced = name in forced_mirror(P) and MIRROR_X not in syms
    if forced:
        syms.append(MIRROR_X)
    res = dict(syms=[], forced=forced, use_symmetry=bool(P.get("angles.use_symmetry")))
    if not syms:
        return res
    c = 0.5 * (Vr.min(0) + Vr.max(0))                 # the centre the stages turn the model about (s1_po.prepare)
    B = F.basis(P)
    V = fc.V - c
    T = fc.T
    a = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    tot = float(a.sum()) or 1.0
    tm = np.asarray(mats)[fc.tri_face]
    tol = float(P.get("mesh.symmetry_area_tol_m"))
    for s_, (j, d) in zip(syms, mirror_partners(V, T, [M.symmetry_obj(s_, B) for s_ in syms])):
        geo = d > tol
        brk = ~geo & (tm[j] != tm)
        polys = np.zeros(fc.n_faces, bool)
        polys[fc.tri_face[brk]] = True
        polys[fc.tri_face[j[brk]]] = True
        pairs = {}
        for x, y, w in zip(tm[brk], tm[j[brk]], a[brk]):
            k = tuple(sorted((str(x), str(y))))
            pairs[k] = pairs.get(k, 0.0) + float(w)
        share = float(a[brk].sum() / tot)
        res["syms"].append(dict(name=s_, forced=forced and s_ == MIRROR_X, geo_share=float(a[geo].sum() / tot),
                                break_share=share, kept=share <= SYM_BREAK_MAX or (forced and s_ == MIRROR_X),
                                polys=polys, pairs=pairs))
    return res


# ---------------------------------------------------------------- edges (step M4, user 2 Dec 2026)
# The fringe (edge) terms of S3 are those of a perfect conductor; an edge between faces of other materials is weighted
# by w = (q_a + q_b) / 2, q = rho^p of the face's material, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence (1 for
# a perfect conductor), p = physics.edge_rho_power (transparent types 2, others 1: point 2 of the FR review, user
# 3 Dec 2026, against the MoM of resistive sheets), an open sheet edge by q of its face: first-order approximation (the
# exact impedance-wedge diffraction, Maliuzhinets, is not modelled). A double-diffraction pair is weighted by the
# product of its two edges.
def rho(mat: dict, freqs) -> np.ndarray:
    out = []
    for f in freqs:
        gte, gtm = reflection(mat, float(f), np.array([1.0]))
        out.append(-(gte[0] + gtm[0]) / 2)
    return np.array(out, complex)


def edge_classes(tri_mat, fa: np.ndarray, fb: np.ndarray):
    """(class key per piece, list of keys): key = (material of face a, material of face b or -1), sorted."""
    ma = tri_mat[fa]
    mb = np.where(fb >= 0, tri_mat[np.maximum(fb, 0)], -1)
    lo, hi = np.where(mb < 0, ma, np.minimum(ma, mb)), np.where(mb < 0, -1, np.maximum(ma, mb))
    keys = sorted(set(zip(lo.tolist(), hi.tolist())))
    idx = {k: i for i, k in enumerate(keys)}
    return np.array([idx[k] for k in zip(lo.tolist(), hi.tolist())], np.int32), keys


def edge_powers(P=None) -> dict:
    """physics.edge_rho_power: {transparent: p, opaque: p}."""
    if P is None:
        from ser.params import load
        P = load()
    v = P.get("physics.edge_rho_power")
    return {"transparent": float(v["transparent"]), "opaque": float(v["opaque"])}


def edge_q(mat: dict, freqs, powers: dict) -> np.ndarray:
    """rho^p of a material (p by transparent / opaque type)."""
    p = powers["transparent" if mat["type"] in TRANSPARENT else "opaque"]
    r = rho(mat, freqs)
    return r if p == 1.0 else r ** p


def edge_weight(lib: Dict[str, dict], names: List[str], key, freqs, powers: Optional[dict] = None) -> np.ndarray:
    powers = powers or edge_powers()
    a, b = key
    qa = edge_q(lib[names[a]], freqs, powers)
    return qa if b < 0 else 0.5 * (qa + edge_q(lib[names[b]], freqs, powers))


EDGE_MERGE = 2e-3                    # classes whose weights differ by less than this (relative) are computed together


def edge_groups(tri_mat, fa, fb, lib, names, freqs):
    """(group per piece, [(keys, weight over freqs)]): the classes of edge_classes merged when their weights agree
    within EDGE_MERGE at every frequency (weight of a group: the mean of its classes, by number of pieces), so that
    the per-group runs of S3 (and the pairs of double diffraction) stay few."""
    cls, keys = edge_classes(tri_mat, fa, fb)
    pw = edge_powers()
    W = [edge_weight(lib, names, k, freqs, pw) for k in keys]
    n = np.bincount(cls, minlength=len(keys))
    gid = -np.ones(len(keys), int)
    groups = []
    for i in range(len(keys)):
        if gid[i] >= 0:
            continue
        mem = [j for j in range(len(keys)) if gid[j] < 0 and np.all(np.abs(W[j] - W[i]) <= EDGE_MERGE * np.abs(W[i]))]
        for j in mem:
            gid[j] = len(groups)
        w = sum(n[j] * W[j] for j in mem) / max(sum(n[j] for j in mem), 1)
        groups.append(([keys[j] for j in mem], w))
    return gid[cls].astype(np.int32), groups


# ---------------------------------------------------------------- one line per material in the editor (user, 2 Dec 2026)
def params_text(mat: dict) -> str:
    """The values a material enters the RCS computation with, short: sigma, eps_r (eps' - j eps'' and tan delta),
    thickness, Debye mu, R_s."""
    t = mat["type"]
    out = []
    if t == "conductor":
        out.append(f"σ {float(mat['sigma_s_m']):.3g} S/m")
    if "thickness_m" in mat and t in THICK_TYPES:
        out.append(f"{1e3 * float(mat['thickness_m']):g} mm")
    if "eps_r" in mat and t in ("dielectric", "coated_pec", "slab"):
        e = _cplx(mat["eps_r"])
        out.append(f"εr {e.real:g} − j{abs(e.imag):.2g} (tan δ {abs(e.imag) / e.real:.2g})")
    if t == "coated_pec" and float(mat.get("mu_chi0", 0)) > 0:
        out.append(f"μ Debye χ0 {float(mat['mu_chi0']):g}, fr {float(mat['mu_fr_ghz']):g} GHz")
    if t == "resistive_sheet":
        out.append(f"Rs {float(mat['rs_ohm_sq']):g} Ω/□")
    if t == "pec":
        out.append("perfect conductor")
    return ", ".join(out)


def normal_db(mat: dict, f_hz: float):
    """(reflected, transmitted) power at normal incidence in dB (|Gamma|^2, |T|^2; transmitted None if opaque)."""
    g, _ = reflection(mat, f_hz, np.array([1.0]))
    r = 10 * np.log10(max(abs(complex(g[0])) ** 2, 1e-30))
    if mat["type"] not in TRANSPARENT:
        return r, None
    tt, _ = transmission(mat, f_hz, np.array([1.0]))
    return r, 10 * np.log10(max(abs(complex(tt[0])) ** 2, 1e-30))
