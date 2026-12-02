"""Which ray paths make the strong return of a direction (review of 3 Dec 2026, item 2.d): CPU ray tracing (open3d) of
the S0 mesh of a model, specular bounces as in the SBR, for each bounce the hits whose reflected ray goes back toward
the radar within a cone; grouped by the sequence of OBJ groups hit and by material.
  python trace_paths.py MODEL AZ EL [spacing_mm] [cone_deg]"""
import os, sys, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # SER_CALCULATOR
sys.path.insert(0, ROOT); os.chdir(ROOT)
import open3d as o3d
from ser.params import load
from ser import frame as F, outpaths as OP, materials as MT

name, az, el = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
d = float(sys.argv[4]) / 1e3 if len(sys.argv) > 4 else 0.005
cone = float(sys.argv[5]) if len(sys.argv) > 5 else 2.0
P = load()
z = np.load(OP.mesh(OP.root(P), name))
V, T = z["V"].astype(np.float64), z["T"]
tri_face = z["tri_face"]
groups = []
g = "(none)"
for ln in open(os.path.join(ROOT, "models", f"{name}.obj"), encoding="utf-8", errors="replace"):
    if ln.startswith(("g ", "o ")):
        g = ln[2:].strip()
    elif ln.startswith("f "):
        groups.append(g)
a = MT.load_assignment(P, name)
mats = a["materials"]
c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
nrm = c / np.maximum(np.linalg.norm(c, axis=1), 1e-30)[:, None]
sc = o3d.t.geometry.RaycastingScene()
sc.add_triangles(o3d.core.Tensor(V.astype(np.float32)), o3d.core.Tensor(T.astype(np.uint32)))
B = F.basis(P)
u, H, Vv = (np.asarray(x, float).ravel() for x in F.obj_vectors(B, az, el))
# ray grid normal to u over the projected bounding sphere
ctr = 0.5 * (V.min(0) + V.max(0)); R = np.linalg.norm(V - ctr, axis=1).max() * 1.01
e1 = np.cross(u, [0, 1, 0] if abs(u[1]) < 0.9 else [1, 0, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(u, e1)
s = np.arange(-R, R, d)
A_, B_ = np.meshgrid(s, s)
org = ctr + R * u + A_.ravel()[:, None] * e1 + B_.ravel()[:, None] * e2
dirn = np.tile(-u, (len(org), 1))
alive = np.ones(len(org), bool)
path = [[] for _ in range(len(org))]
res = collections.defaultdict(lambda: [0, 0.0])
first_hits = 0
for b in range(3):
    idx = np.flatnonzero(alive)
    if not len(idx):
        break
    rays = np.hstack([org[idx], dirn[idx]]).astype(np.float32)
    ans = sc.cast_rays(o3d.core.Tensor(rays))
    t = ans["t_hit"].numpy(); prim = ans["primitive_ids"].numpy()
    hit = np.isfinite(t)
    alive[idx[~hit]] = False
    idx, t, prim = idx[hit], t[hit], prim[hit]
    if b == 0:
        first_hits = len(idx)
    n = nrm[prim].copy()
    nd = (n * dirn[idx]).sum(1)
    n[nd > 0] *= -1
    nd = -np.abs(nd)
    pos = org[idx] + t[:, None] * dirn[idx]
    newd = dirn[idx] - 2 * nd[:, None] * n
    for k, i in enumerate(idx):
        path[i].append((groups[tri_face[prim[k]]], mats[tri_face[prim[k]]]))
    back = (newd @ u) > np.cos(np.radians(cone))        # reflected toward the radar
    # shadow toward the radar from the hit (as the SBR for bounces >= 2)
    if back.any():
        jj = np.flatnonzero(back)
        sh = np.hstack([pos[jj] + 1e-4 * n[jj], np.tile(u, (len(jj), 1))]).astype(np.float32)
        free = ~np.isfinite(sc.cast_rays(o3d.core.Tensor(sh))["t_hit"].numpy())
        for k in jj[free]:
            i = idx[k]
            key = (b + 1, " > ".join(f"{gg} [{mm}]" for gg, mm in path[i]))
            res[key][0] += 1
            res[key][1] += d * d          # area of the ray tubes (projected)
    org[idx] = pos + 1e-4 * n
    dirn[idx] = newd
print(f"{name} az {az:g} el {el:g}: {len(org)} rays at {d * 1e3:g} mm, {first_hits} hit; returns within {cone:g} deg "
      f"of the radar, by bounce and path (tube area m2, a specular area A gives about 4 pi A^2 / lambda^2):")
for (b, k), (nr, ar) in sorted(res.items(), key=lambda x: -x[1][1])[:25]:
    print(f"  bounce {b}: {ar:8.4f} m2 ({nr} rays)  {k}")
