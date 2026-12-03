#!/usr/bin/env python3
"""How much the zero-thickness sheets near grazing weigh on a model (point 7 of the FR review, user 3 Dec 2026).

The known error (two_face.py, sheet_grazing.py): within ~15 deg of a sheet's plane the open edges of the sheet give a
fringe 6-18 dB too high (the far edge's hard Keller term, no shadow transition). This script does no correction; it
measures where that term matters on the stored S3 result:

1. Sheets: connected pieces of two-sided triangles (S0 mesh), with their material(s), area and open-edge length.
2. Open edges of the sheets cut into pieces (S3 length), grouped by sheet and by face-normal direction (planar groups,
   GROUP_DEG); each group's fringe (EdgeEngine on the CPU: the GPU is left to the user's runs) at the band centre on a
   1 deg grid, weighted by w = q of its face's material (rho for the stored S3, rho^2 for the transparent types now).
3. At-risk field R(u) = sum of the groups whose plane the direction grazes within GRAZE_DEG.
4. Against the stored total S (same origin, same frequency): ratio |R|^2 / |S|^2 and the change of the total if R were
   ALPHA too high in amplitude (S' = S - (1 - 1/ALPHA) R), per polarisation; shares of the sphere (cos el weights).

  python diagnostics/sheet_weight.py MODEL OUTDIR [BANDS]        (writes OUTDIR/<model>_sheet_weight.md only)
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from ser.params import load                                    # noqa: E402
from ser import edges as ED, po, frame as F, outpaths as OP     # noqa: E402
from ser import materials as MT                                 # noqa: E402
import s1_po                                                    # noqa: E402

GRAZE_DEG = 15.0      # the sector where the engine is known to be too high (MoM of the plates: 6-18 dB)
GROUP_DEG = 5.0       # planar groups of open-edge pieces: face normals within this angle
ALPHA_DB = 10.0       # assumed excess of the at-risk fringe (middle of 6-18 dB), for the change of the total
STEP = int(os.environ.get("SHEET_STEP", 4))              # stored grid step 0.25 deg -> 1 deg


def sheets(T, two_sided):
    """Connected pieces of two-sided triangles (by shared edges)."""
    idx = np.nonzero(two_sided)[0]
    loc = -np.ones(len(T), int)
    loc[idx] = np.arange(len(idx))
    E = np.concatenate([T[idx][:, [0, 1]], T[idx][:, [1, 2]], T[idx][:, [2, 0]]])
    tri = np.tile(np.arange(len(idx)), 3)
    key = np.sort(E, 1)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    o = np.argsort(inv, kind="stable")
    same = inv[o][1:] == inv[o][:-1]
    a, b = tri[o][:-1][same], tri[o][1:][same]
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(idx), len(idx)))
    n, lab = connected_components(g, directed=False)
    comp = -np.ones(len(T), int)
    comp[idx] = lab
    return n, comp


def normal_groups(nrm, deg):
    """Greedy clusters of unit normals (sign ignored) within deg of the cluster seed."""
    lab = -np.ones(len(nrm), int)
    c = np.cos(np.radians(deg))
    k = 0
    for i in range(len(nrm)):
        if lab[i] >= 0:
            continue
        free = lab < 0
        close = free & (np.abs(nrm @ nrm[i]) >= c)
        lab[close] = k
        k += 1
    return lab


def main(name, outdir, bands):
    P = load()
    t0 = time.perf_counter()
    z0 = np.load(OP.mesh(OP.root(P), name))
    m = s1_po.prepare(P, name)
    V, T = m["V"], m["T"]
    # sheets = the connected parts of the mesh (S0 'comp'); the at-risk edges are their open (free) edges: on FR no
    # triangle is flagged two-sided and no part is closed, every part is an open shell (3 Dec 2026)
    two = np.ones(len(T), bool)
    lib = MT.library(P)
    mat_names, tri_mat = MT.model_materials(P, name, z0["tri_face"])
    if tri_mat is None:
        mat_names, tri_mat = ["pec"], np.zeros(len(T), np.int32)
    area = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    nrm = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-30
    comp = z0["comp"].astype(int)
    nsh = int(comp.max()) + 1
    ed = ED.extract(V, T, float(P.get("physics.sharp_edge_deg")))
    op = ed["kind"] == 1
    L_ed = np.linalg.norm(ed["p2"] - ed["p1"], axis=1)
    L = [f"# {name}: weight of the zero-thickness sheets near grazing (point 7)", "",
         f"Stored S3 of {OP.result(OP.root(P), name, 'S3')} (its own edge weights: see its report); the at-risk "
         f"fringe weighted both ways, rho and rho^p; grazing = within "
         f"{GRAZE_DEG:g} deg of the plane of an open-edge group (normals within {GROUP_DEG:g} deg); assumed excess of "
         f"the at-risk fringe {ALPHA_DB:g} dB (MoM of plates: 6-18 dB); 1 deg grid, band centre; CPU.", "",
         f"Parts: {nsh} ({area.sum():.3f} m2, {int(z0['comp_closed'].sum())} closed); open edges: {op.sum()} "
         f"({L_ed[op].sum():.2f} m).", "",
         "## Parts (15 longest open edges)", "", "| Part | Area (m2) | Open edge (m) | Materials (area share) |",
         "|---|---|---|---|"]
    sh_area = np.bincount(comp[two], area[two], nsh)
    ot = op & two[ed["fa"]]                               # open edges of the sheets (others: edges of holes in solids)
    sh_len = np.bincount(comp[ed["fa"][ot]], L_ed[ot], nsh) if ot.any() else np.zeros(nsh)
    for s in np.argsort(-sh_len)[:15]:
        sel = comp == s
        ma = np.bincount(tri_mat[sel], area[sel], len(mat_names))
        txt = ", ".join(f"{mat_names[i]} {100 * ma[i] / ma.sum():.0f} %" for i in np.argsort(-ma) if ma[i] > 0)
        L.append(f"| {s} | {sh_area[s]:.4f} | {sh_len[s]:.2f} | {txt} |")
    L.append("")
    # open-edge groups by sheet and normal
    eo = np.nonzero(op & two[ed["fa"]])[0]
    gid = -np.ones(len(L_ed), int)
    gn = []
    k = 0
    for s in np.unique(comp[ed["fa"][eo]]):
        e_s = eo[comp[ed["fa"][eo]] == s]
        lab = normal_groups(nrm[ed["fa"][e_s]], GROUP_DEG)
        for j in range(lab.max() + 1):
            sel = e_s[lab == j]
            gid[sel] = k
            n_ = (nrm[ed["fa"][sel]] * np.sign(nrm[ed["fa"][sel]] @ nrm[ed["fa"][sel[0]]])[:, None] * L_ed[sel, None]).sum(0)
            gn.append(n_ / np.linalg.norm(n_))
            k += 1
    gn = np.array(gn)
    L.append(f"Open-edge groups (sheet x plane): {k}.")
    L.append("")
    from ser.edge_gpu import EdgeEngine
    eng = EdgeEngine(V, T, device="cpu")
    zs = np.load(OP.result(OP.root(P), name, "S3"))
    B = F.basis(P)
    az, el = zs["az_deg"][::STEP], zs["el_deg"][::STEP]
    AZ, EL = np.meshgrid(az, el)
    U, Hs, Vs = (np.asarray(x, float).reshape(-1, 3) for x in F.obj_vectors(B, AZ.ravel(), EL.ravel()))
    wsol = np.cos(np.radians(EL.ravel()))
    wsol /= wsol.sum()
    alpha = 10 ** (ALPHA_DB / 20)
    pw_now = MT.edge_powers(P)
    pw_old = {"transparent": 1.0, "opaque": 1.0}
    for band in bands:
        f = po.band_freqs(P, band)
        fc = np.array([f[len(f) // 2]])
        ic = int(np.argmin(np.abs(zs[f"f_{band}_hz"] - fc[0])))
        S = zs[f"S_{band}"][::STEP, ::STEP, ic].reshape(-1, 2, 2)
        lmax = float(P.get("physics.edge_segment_lambda")) * po.C0 / (P.bands()[band][1] * 1e9)
        seg = ED.segments({kk: (v[gid >= 0] if isinstance(v, np.ndarray) and len(v) == len(L_ed) else v)
                           for kk, v in ed.items()}, lmax)
        sg = gid[gid >= 0][seg["edge"]]
        R = {"old": np.zeros_like(S), "now": np.zeros_like(S)}
        tb = time.perf_counter()
        for g in range(k):
            sel = sg == g
            if not sel.any():
                continue
            sub = {kk: v[sel] for kk, v in seg.items()}
            Sg, _, _ = eng.run(U, Hs, Vs, fc, sub)
            Sg = Sg[:, 0]
            fa = sub["fa"]
            mi = np.bincount(tri_mat[fa], sub["length"], len(mat_names))
            mat = lib[mat_names[int(np.argmax(mi))]]
            graze = np.abs(U @ gn[g]) < np.sin(np.radians(GRAZE_DEG))
            for tag, pw in (("old", pw_old), ("now", pw_now)):
                w = MT.edge_q(mat, fc, pw)[0]
                R[tag][graze] += w * Sg[graze]
        L += [f"## {band}, {fc[0] / 1e9:.3f} GHz ({len(seg['mid'])} pieces, {time.perf_counter() - tb:.0f} s)", "",
              "| Pol | Weights | Sphere share grazing a sheet | |R|^2 / |S|^2 > -10 dB | > -3 dB | > 0 dB | "
              f"Change of the total if R is {ALPHA_DB:g} dB too high: median / 95 % / max (dB, grazing directions) | "
              "share > 1 dB |", "|---|---|---|---|---|---|---|---|"]
        anyg = np.zeros(len(U), bool)
        for g in range(k):
            anyg |= np.abs(U @ gn[g]) < np.sin(np.radians(GRAZE_DEG))
        for pol, (a, b) in (("HH", (0, 0)), ("VV", (1, 1)), ("HV", (0, 1))):
            s = S[:, a, b]
            for tag in ("old", "now"):
                r = R[tag][:, a, b]
                q = 10 * np.log10((np.abs(r) ** 2 + 1e-40) / (np.abs(s) ** 2 + 1e-40))
                d = 20 * np.log10((np.abs(s - (1 - 1 / alpha) * r) + 1e-30) / (np.abs(s) + 1e-30))
                dg = np.abs(d[anyg]) if anyg.any() else np.zeros(1)
                sh = lambda msk: 100 * wsol[msk].sum()
                L.append(f"| {pol} | {'rho (p = 1)' if tag == 'old' else 'rho^p (physics.edge_rho_power)'} | {sh(anyg):.1f} % | "
                         f"{sh(q > -10):.1f} % | {sh(q > -3):.1f} % | {sh(q > 0):.1f} % | "
                         f"{np.median(dg):.2f} / {np.percentile(dg, 95):.2f} / {dg.max():.1f} | {sh(np.abs(d) > 1):.1f} % |")
        L.append("")
    L.append(f"Total {time.perf_counter() - t0:.0f} s.")
    os.makedirs(outdir, exist_ok=True)
    fn = os.path.join(outdir, f"{name}_sheet_weight.md")
    open(fn, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(fn)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[2].split(",") if len(a) > 2 else ["S", "Ku"])
