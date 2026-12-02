"""PO -- physical optics of the first bounce by ray tubes, with exact shadowing (step S1).

For a direction u to the radar (OBJ frame) a square grid of rays, spacing d = lambda_top / physics.rays_per_lambda[band],
covers the projection of the model's extent on the plane normal to u; the rays travel along -u from the plane at
distance R from the centre of the extent. Only the FIRST hit of each ray counts (exact shadowing). Every surface is
treated as two-sided (rule B4 for open sheets; the merged back-to-back pairs; a closed outward shell is only ever hit
on its outer side from outside), so the result does not depend on the winding.

Monostatic PO of a PEC (incident E = p E0 exp(-j k k_i.r), k_i = -u, scattering amplitude S_qp with sigma = 4 pi |S|^2):
    S_qp = -(j k / 2 pi) (q.p) I,   I = integral over the lit surface of (n.u) exp(2 j k u.r) dS
so the first bounce has S_HH = S_VV and no cross polarisation. Per ray tube, (n.u) dS = da db (its own cross
section) and the phase across its footprint on the hit facet is exact (physics.tube_integral = analytic):
    I_tube = d^2 sinc(k d p1) sinc(k d p2) exp(2 j k (R - t)),   p_i = (n.e_i) / (n.u),   sinc(x) = sin x / x
with t the hit distance along the ray and e1, e2 the axes of the ray grid. The phase reference is the centre of the
model's extent.
"""
from __future__ import annotations

import time
from typing import Dict, List, Tuple

import numpy as np

C0 = 299792458.0
_SCENE = None
_RAD = None


# --------------------------------------------------------------------------------------------------------------------
# directions: unique set, merged poles and symmetries
def _keys(u: np.ndarray) -> np.ndarray:
    q = np.rint(u * 1e6).astype(np.int64) + 1_000_000
    return (q[:, 0] << 42) | (q[:, 1] << 21) | q[:, 2]


def _group(mats: List[np.ndarray]) -> List[np.ndarray]:
    G = [np.eye(3)]
    grew = True
    while grew:
        grew = False
        for a in list(G):
            for m in mats:
                c = m @ a
                if not any(np.allclose(c, g) for g in G):
                    G.append(c)
                    grew = True
    return G


def unique_directions(u: np.ndarray, sym_mats: List[np.ndarray]) -> Tuple[np.ndarray, np.ndarray]:
    """(index into u of the directions to compute, map of every direction to its computed one). Directions equal to
    1e-6 (the poles at every azimuth) and directions images of each other by a symmetry of the model share one
    computation (monostatic RCS invariant; S1 only, where S_HH = S_VV and HV = VH = 0)."""
    rep = np.full(len(u), np.iinfo(np.int64).max)
    for g in _group(sym_mats):
        rep = np.minimum(rep, _keys(u @ g.T))
    _, first, inv = np.unique(rep, return_index=True, return_inverse=True)
    return first, inv.ravel()


# --------------------------------------------------------------------------------------------------------------------
# worker
def init_worker(V: np.ndarray, T: np.ndarray, n_threads: int = 0) -> None:
    global _SCENE, _RAD
    import open3d as o3d
    if n_threads:
        try:
            o3d.utility.set_num_threads(n_threads)          # not every build exposes it; Embree then uses all
        except AttributeError:
            pass
    sc = o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.core.Tensor(V.astype(np.float32)), o3d.core.Tensor(T.astype(np.uint32)))
    _SCENE = sc
    _RAD = float(np.linalg.norm(V, axis=1).max()) * 1.01 + 1e-3


def _frame(u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    a = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(u, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(u, e1)


def tube_po(args) -> Tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Directions U (n, 3, OBJ frame, model centred), wavenumbers k (nf,), ray spacing d, bounding box corners ->
    (S (n, nf) complex, rays cast (n,), hits (n,), seconds)."""
    import open3d as o3d
    U, k, d, corners = args
    t0 = time.perf_counter()
    out = np.zeros((len(U), len(k)), np.complex128)
    n_rays = np.zeros(len(U), np.int64)
    n_hit = np.zeros(len(U), np.int64)
    R = _RAD
    for i, u in enumerate(U):
        e1, e2 = _frame(u)
        pa, pb = corners @ e1, corners @ e2
        na = max(1, int(np.ceil((pa.max() - pa.min()) / d)))
        nb = max(1, int(np.ceil((pb.max() - pb.min()) / d)))
        a = (pa.min() + pa.max()) / 2 + (np.arange(na) - (na - 1) / 2) * d
        b = (pb.min() + pb.max()) / 2 + (np.arange(nb) - (nb - 1) / 2) * d
        A, Bm = np.meshgrid(a, b, indexing="ij")
        org = R * u + A.reshape(-1, 1) * e1 + Bm.reshape(-1, 1) * e2
        rays = np.empty((len(org), 6), np.float32)
        rays[:, :3] = org
        rays[:, 3:] = -u
        hit = _SCENE.cast_rays(o3d.core.Tensor(rays))
        t = hit["t_hit"].numpy()
        ok = np.isfinite(t)
        n_rays[i], n_hit[i] = len(rays), int(ok.sum())
        if not ok.any():
            continue
        nrm = hit["primitive_normals"].numpy()[ok].astype(np.float64)
        th = t[ok].astype(np.float64)
        nu = nrm @ u
        good = np.abs(nu) > 1e-9
        nu, nrm, th = nu[good], nrm[good], th[good]
        p1, p2 = (nrm @ e1) / nu, (nrm @ e2) / nu
        kd = k[None, :] * d / np.pi                      # np.sinc(x) = sin(pi x) / (pi x)
        w = (d * d) * np.sinc(kd * p1[:, None]) * np.sinc(kd * p2[:, None])
        ph = np.exp(2j * k[None, :] * (R - th)[:, None])
        out[i] = -(1j * k / (2 * np.pi)) * (w * ph).sum(0)
    return out, n_rays, n_hit, time.perf_counter() - t0


# --------------------------------------------------------------------------------------------------------------------
# driver for one model and one band
def band_freqs(P, band: str) -> np.ndarray:
    """The frequencies (Hz) of a band: the centres of n_points_per_band equal slices (frequencies.placement
    'slice_centres', user 2 Dec 2026) or both ends included ('ends', the former rule)."""
    lo, hi = P.bands()[band]
    n = int(P.get("frequencies.n_points_per_band"))
    how = P.get("frequencies.placement")
    if how == "slice_centres":
        return (lo + (np.arange(n) + 0.5) * (hi - lo) / n) * 1e9
    if how == "ends":
        return np.linspace(lo, hi, n) * 1e9
    raise ValueError(f"{P.path}: frequencies.placement '{how}' unknown (slice_centres, ends)")


def ray_spacing(P, band: str) -> float:
    if P.get("physics.ray_grid") != "per_band":
        raise ValueError(f"{P.path}: physics.ray_grid '{P.get('physics.ray_grid')}' unknown (only 'per_band')")
    if P.get("physics.tube_integral") != "analytic":
        raise ValueError(f"{P.path}: physics.tube_integral '{P.get('physics.tube_integral')}' unknown (only 'analytic')")
    rpl = P.get("physics.rays_per_lambda")
    if isinstance(rpl, dict):
        if band not in rpl:
            raise ValueError(f"{P.path}: physics.rays_per_lambda has no value for the {band} band")
        rpl = rpl[band]
    return C0 / (P.bands()[band][1] * 1e9) / float(rpl)


def run(pool, U: np.ndarray, freqs: np.ndarray, d: float, corners: np.ndarray, chunk: int, on_chunk=None):
    """S (n, nf) for the directions U through the worker pool, chunk directions per task."""
    k = 2 * np.pi * freqs / C0
    tasks = [(U[i:i + chunk], k, d, corners) for i in range(0, len(U), chunk)]
    S = np.zeros((len(U), len(k)), np.complex128)
    rays = np.zeros(len(U), np.int64)
    hits = np.zeros(len(U), np.int64)
    busy = 0.0
    for j, (s, nr, nh, sec) in enumerate(pool.imap(tube_po, tasks)):
        sl = slice(j * chunk, j * chunk + len(s))
        S[sl], rays[sl], hits[sl] = s, nr, nh
        busy += sec
        if on_chunk:
            on_chunk(j + 1, len(tasks))
    return S, rays, hits, busy


def full_matrix(S: np.ndarray) -> np.ndarray:
    """(..., nf) first-bounce amplitude -> (..., nf, 2, 2) [[HH, HV], [VH, VV]]."""
    M = np.zeros(S.shape + (2, 2), np.complex64)
    M[..., 0, 0] = S
    M[..., 1, 1] = S
    return M
