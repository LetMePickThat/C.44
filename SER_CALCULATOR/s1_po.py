#!/usr/bin/env python3
"""S1 -- physical optics of the first bounce with exact shadowing, every direction of the grid, both radar bands.

Input: <tool.out_dir>/<model>/S0/<model>_mesh.npz (repaired mesh, symmetries usable). Directions: the regular az / el grid and
the fine cone around the nose and the fine side band normal to it (ser.frame, ship frame since 1 December 2026); poles and symmetric directions computed
once (ser.po.unique_directions). Bands read from the radar file, frequencies.n_points_per_band points each.

Outputs in <tool.out_dir>/<model>/S1/ (ser/outpaths.py): <model>_S1.npz (scattering matrix [[HH, HV], [VH, VV]] per direction and frequency,
complex, sigma = 4 pi |S|^2), <model>_S1.md (report), <model>_S1_<band>_<pol>.png (maps at the band centre),
progress.txt (step counter).

  python s1_po.py [model ...]                full computation (all models of models.names by default)
  python s1_po.py --bands S [model ...]      compute only these bands (comma list); the other bands already in
                                             <model>_S1.npz are kept, each with its own stamp (ser.stamp.save_bands)
  python s1_po.py --probe [model]            timing run on tool.s1_probe_directions directions (default US_B)
"""
from __future__ import annotations

import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ser import __version__, frame as F, mesh as M, po      # noqa: E402
from ser.params import load                                 # noqa: E402
from ser import outpaths as OP                    # noqa: E402
from ser.progress import Progress                           # noqa: E402
from ser.units import label as rcs_label, ticks as rcs_ticks  # noqa: E402

TASKS_PER_WORKER = 10


def prepare(P, name: str, note=None):
    """note(text): optional, called at each part of the preparation (a step line of the run's counter)."""
    note = note or (lambda _t: None)
    note("reading the mesh check")
    s0 = OP.mesh(OP.root(P), name)
    if not os.path.exists(s0):
        raise FileNotFoundError(f"{s0}: run s0_mesh_check.py first")
    z = np.load(s0)
    from ser.stamp import check_obj
    check_obj(P, name, z, s0)
    V, T = z["V"], z["T"]
    c = 0.5 * (V.min(0) + V.max(0))
    Vc = V - c
    lo, hi = Vc.min(0), Vc.max(0)
    corners = np.array([[x, y, w] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for w in (lo[2], hi[2])])
    syms = [str(s) for s in z["symmetries_used"]] if bool(P.get("angles.use_symmetry")) else []
    from ser.stamp import MIRROR_X, forced_mirror
    forced = name in forced_mirror(P) and MIRROR_X not in syms
    if forced:                                    # the left/right mirror imposed (user, 1 Dec 2026): half the directions
        syms.append(MIRROR_X)
    B = F.basis(P)
    # materials (step M2, user 2 Dec 2026): the material of every triangle; a symmetry the assignment does not keep
    # is not used (the forced mirror is kept, flagged)
    from ser import materials as MT
    note("materials")
    mat_names, tri_mat = MT.model_materials(P, name, z["tri_face"] if "tri_face" in z.files else None)
    sym_dropped = []
    if tri_mat is not None and syms:
        note(f"symmetries kept by the materials ({len(syms)} to check)")
    if tri_mat is not None and syms:
        a_ = 0.5 * np.linalg.norm(np.cross(Vc[T[:, 1]] - Vc[T[:, 0]], Vc[T[:, 2]] - Vc[T[:, 0]]), axis=1)
        # the image of every triangle's centre matched to the triangle of the surface closest to it (MT.mirror_partners;
        # the same test as the Check symmetry button of the materials editor, MT.symmetry_check)
        keep_s = []
        for s_, (j_, _) in zip(syms, MT.mirror_partners(Vc, T, [M.symmetry_obj(s_, B) for s_ in syms])):
            bad = float(a_[tri_mat[j_] != tri_mat].sum() / a_.sum())
            if bad <= MT.SYM_BREAK_MAX or (forced and s_ == MIRROR_X):
                keep_s.append(s_)
            else:
                sym_dropped.append(f"{s_} ({100 * bad:.1f} % of the area changes material)")
        syms = keep_s
    mats = [M.symmetry_obj(s, B) for s in syms]
    from ser.stamp import model_grid
    G = F.grids(P, model_grid(P, name))                # the model's own angular step (GUI; user, 2 Dec 2026)
    AZ, EL = np.meshgrid(G["az"], G["el"])
    note(f"directions ({AZ.size} on the grid) and their symmetry classes")
    vm = [x.reshape(-1, 3) for x in F.obj_vectors(B, AZ, EL)]
    vc = F.obj_vectors(B, G["cone_az"], G["cone_el"])
    u_main = vm[0]
    U = np.concatenate([vm[0], vc[0]])
    Hs = np.concatenate([vm[1], vc[1]])              # H, V of every direction (OBJ frame), used from S2 on
    Vs = np.concatenate([vm[2], vc[2]])
    first, inv = _unique(U, mats, forced, B)
    # narrow peaks predicted from the geometry (ser/peaks.py; user 3 Dec 2026): one list of directions per band
    from ser import peaks as PK
    note("narrow-peak directions")
    pk = PK.directions(P, name, Vc, T, z["two_sided"], tri_mat, mat_names, model_grid(P, name), B)
    peaks = {}
    for b, d in pk["per_band"].items():
        az_, el_ = d["az"], d["el"]
        if forced and len(az_):
            # the +X side computed, the -X side its mirror image (as the grid): the peaks of the -X side replaced by
            # the images of those of the +X side, so that the mirror pairs share one computation
            right = np.mod(az_, 360.0) <= 180.0
            az_ = np.concatenate([az_[right], np.mod(-az_[right], 360.0)])
            el_ = np.concatenate([el_[right], el_[right]])
            u_ = np.round(F.sat_vectors(az_, el_)[0], 7)
            _, k_ = np.unique(u_, axis=0, return_index=True)
            az_, el_ = az_[np.sort(k_)], el_[np.sort(k_)]
        peaks[b] = (az_, el_)
    return dict(V=Vc, T=T, centre=c, corners=corners, syms=syms, mats=mats, G=G, U=U, Hs=Hs, Vs=Vs, first=first, inv=inv,
                n_main=len(u_main), shape=AZ.shape, forced=forced, mat_names=mat_names, tri_mat=tri_mat,
                sym_dropped=sym_dropped, B=B, peaks=peaks, peak_info=pk, _band={})


def _unique(U, mats, forced, B):
    """(first, inv) of po.unique_directions; with a forced mirror the +X side (az 90 side) is the one computed for
    every mirror pair, the -X side is its image (user, 1 Dec 2026: the half of the model not used shown in red in the
    preview); np.unique keeps the first occurrence, so the directions are ordered +X side first."""
    if not forced:
        return po.unique_directions(U, mats)
    n90 = np.asarray(F.obj_vectors(B, 90.0, 0.0)[0], float)
    order = np.argsort(U @ n90 < -1e-12, kind="stable")
    f_, i_ = po.unique_directions(U[order], mats)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    return order[f_], i_[rank]


def band_set(m, band: str) -> dict:
    """The directions of one band: the grid and the fine cone / side band of the model (m['U'], shared by the bands)
    followed by the peak directions of that band (m['peaks'][band]); U, Hs, Vs, first, inv as in prepare(), n_fix =
    the shared part, peak_az / peak_el in deg. Cached in m."""
    if band in m["_band"]:
        return m["_band"][band]
    az_, el_ = m["peaks"].get(band, (np.zeros(0), np.zeros(0)))
    if len(az_):
        up, hp, vp = F.obj_vectors(m["B"], az_, el_)
        U = np.concatenate([m["U"], up.reshape(-1, 3)])
        Hs = np.concatenate([m["Hs"], hp.reshape(-1, 3)])
        Vs = np.concatenate([m["Vs"], vp.reshape(-1, 3)])
        first, inv = _unique(U, m["mats"], m["forced"], m["B"])
    else:
        U, Hs, Vs, first, inv = m["U"], m["Hs"], m["Vs"], m["first"], m["inv"]
    bs = dict(U=U, Hs=Hs, Vs=Vs, first=first, inv=inv, n_fix=len(m["U"]), peak_az=az_, peak_el=el_)
    m["_band"][band] = bs
    return bs


def n_chunks_bands(P, m, bands, batch: int) -> int:
    """Chunks of batch directions over the bands (each band its own peak directions)."""
    return sum(math.ceil(len(band_set(m, b)["first"]) / batch) for b in bands)


def peaks_text(m, bands) -> str:
    """The peak directions of a model for the reports."""
    pk = m["peak_info"]
    per = ", ".join(f"{b} {len(band_set(m, b)['peak_az'])} ({pk['per_band'][b]['n_facet_zones']} facet zones)"
                    for b in bands if b in pk["per_band"])
    return (f"narrow-peak directions (ser/peaks.py): {pk['n_circles']} edge circles ({pk['n_edge_dirs']} directions), "
            f"per band {per}")


def materials_text(P, m) -> str:
    """The materials of a model for the reports (area per material of the repaired mesh)."""
    if m.get("tri_mat") is None:
        return "materials: perfect conductor everywhere"
    V, T = m["V"], m["T"]
    a_ = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    parts = [f"{nm} {a_[m['tri_mat'] == i].sum():.4g} m²" for i, nm in enumerate(m["mat_names"])]
    txt = "materials (models/<model>.materials.json): " + ", ".join(parts)
    if m.get("sym_dropped"):
        txt += "; symmetries not used because of the materials: " + "; ".join(m["sym_dropped"])
    return txt


def syms_text(m) -> str:
    """The symmetries of a model for the reports, the imposed mirror flagged."""
    from ser.stamp import MIRROR_X
    return ", ".join(f"{x} (forced, models.force_mirror_x)" if (x == MIRROR_X and m.get("forced")) else x
                     for x in m["syms"]) or "none"


class Engine:
    """physics.engine: 'gpu' (ser.po_gpu, NVIDIA Warp) or 'cpu' (ser.po, Open3D / Embree, physics.n_workers
    processes). run(U, f, d, corners, on_chunk) -> (S, rays, hits, busy seconds)."""

    def __init__(self, P, m):
        self.kind = P.get("physics.engine")
        self.mat = m.get("tri_mat") is not None
        if self.mat:                                  # materials: the S2 engine with one bounce (same first-hit PO)
            if self.kind != "gpu":
                raise ValueError(f"{P.path}: materials need physics.engine = gpu")
            from ser.sbr_gpu import SbrEngine, symmetry_bases
            from ser import materials as MT
            lib, names = MT.library(P), m["mat_names"]
            self.batch = int(P.get("physics.gpu_batch"))
            self.g = SbrEngine(m["V"], m["T"], batch=self.batch, tri_mat=m["tri_mat"],
                               mat_table=lambda fr: MT.tables(lib, names, fr),
                               transparent=MT.transparent_flags(lib, names))
            self.m = m
            self.label = f"GPU {self.g.device} (NVIDIA Warp), materials, {self.batch} directions per launch"
            return
        if self.kind == "gpu":
            from ser.po_gpu import GpuEngine
            self.batch = int(P.get("physics.gpu_batch"))
            self.g = GpuEngine(m["V"], m["T"], batch=self.batch)
            self.label = f"GPU {self.g.device} (NVIDIA Warp), {self.batch} directions per launch"
        elif self.kind == "cpu":
            self.nw = int(P.get("physics.n_workers"))
            self.pool = Pool(self.nw, initializer=po.init_worker,
                             initargs=(m["V"], m["T"], max(1, (os.cpu_count() or self.nw) // self.nw)))
            self.pool.map(_noop, range(self.nw))                       # wait until every worker is ready
            self.label = f"CPU, {self.nw} worker processes (Open3D / Embree)"
        else:
            raise ValueError(f"{P.path}: physics.engine '{self.kind}' unknown (gpu or cpu)")

    def chunk(self, n: int) -> int:
        return self.batch if self.kind == "gpu" else max(1, math.ceil(n / (self.nw * TASKS_PER_WORKER)))

    def n_chunks(self, n: int) -> int:
        return math.ceil(n / self.chunk(n))

    def run(self, U, f, d, corners, on_chunk=None, Hs=None, Vs=None):
        """Hs, Vs: H and V of the directions U (needed with materials, full polarisation)."""
        if self.mat:
            S, rays, hits, sec = self.g.run(U, Hs, Vs, f, d, corners, 1, on_chunk)
            return S[:, 0], rays, hits[:, 0], sec
        if self.kind == "gpu":
            return self.g.run(U, f, d, corners, self.chunk(len(U)), on_chunk)
        return po.run(self.pool, U, f, d, corners, self.chunk(len(U)), on_chunk)

    def close(self):
        if self.kind == "cpu":
            self.pool.close()
            self.pool.join()


def n_chunks_of(P, n: int) -> int:
    if P.get("physics.engine") == "gpu":
        return math.ceil(n / int(P.get("physics.gpu_batch")))
    nw = int(P.get("physics.n_workers"))
    return math.ceil(n / max(1, math.ceil(n / (nw * TASKS_PER_WORKER))))


def probe(P, name: str) -> None:
    n = int(P.get("tool.s1_probe_directions"))
    m = prepare(P, name)
    out_dir = OP.sdir(OP.root(P), name, "S1", make=True)
    pr = Progress(2 + 2, os.path.join(OP.common(OP.root(P), "S1", make=True), "progress_probe.txt"))
    pr.step(f"{name}: building the ray-tracing scene(s) ({len(m['T'])} triangles)")
    eng = Engine(P, m)
    try:
        sel = m["first"][np.linspace(0, len(m["first"]) - 1, n).round().astype(int)]
        lines = []
        for band in P.bands():
            f = po.band_freqs(P, band)
            d = po.ray_spacing(P, band)
            pr.step(f"{name} {band}: {n} directions, ray spacing {d * 1e3:.2f} mm")
            t0 = time.perf_counter()
            S, rays, hits, busy = eng.run(m["U"][sel], f, d, m["corners"], None, m["Hs"][sel], m["Vs"][sel])
            wall = time.perf_counter() - t0
            full = wall * len(m["first"]) / n
            lines.append(f"| {band} | {d * 1e3:.2f} | {rays.mean():.3g} | {hits.mean():.3g} | {wall:.1f} | "
                         f"{busy / rays.sum() * 1e9:.0f} | {full / 60:.1f} |")
            pr.note(f"{band}: {wall:.1f} s wall, extrapolated to {len(m['first'])} directions: {full / 60:.1f} min")
    finally:
        eng.close()
    pr.step("report")
    r = [f"# S1 probe -- {name}", "", f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; "
         f"{n} directions spread over the {len(m['first'])} distinct ones of the grid; {eng.label}; "
         f"{len(m['T'])} triangles; symmetries used: {', '.join(m['syms']) or 'none'}.", "",
         "| Band | Ray spacing (mm) | Rays per direction (mean) | Hits per direction (mean) | Wall time (s) | "
         "Engine time per ray (ns) | Extrapolated full grid (min) |", "|---|---|---|---|---|---|---|"] + lines
    with open(os.path.join(out_dir, f"{name}_S1_probe.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")
    pr.done()


def _noop(_):
    time.sleep(0.2)
    return 0


def sigma_dbsm(S: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.maximum(4 * np.pi * np.abs(S) ** 2, 1e-30))


MAP_FIGSIZE_IN = (16.0, 8.4)                       # az / el maps; the RCS bubbles take the same height and text scale


def view_cmap(P):
    """matplotlib colormap of view.colormap, the same scale as the RCS bubbles (user, 1 Dec 2026)."""
    import matplotlib
    from matplotlib.colors import ListedColormap, hsv_to_rgb
    name = P.get("view.colormap")
    if name == "hsv_blue_red":                     # the bubble's former VTK hue ramp, blue (0.667) -> red (0)
        h = np.linspace(0.667, 0.0, 256)
        return ListedColormap(hsv_to_rgb(np.stack([h, np.ones_like(h), np.ones_like(h)], -1)))
    return matplotlib.colormaps[name]


def maps(P, name: str, out_dir: str, G, res, stage: str = "S1", label: str = "PO first bounce",
         pols=("HH", "VV")) -> list:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ser.fonts import use_in_matplotlib
    use_in_matplotlib(P)                           # the single font of the products (view.font)
    files = []
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    for band, (f, Sm, _) in res.items():
        ic = len(f) // 2
        for pol in pols:
            i, j = "HV".index(pol[0]), "HV".index(pol[1])
            fig, ax = plt.subplots(figsize=MAP_FIGSIZE_IN, dpi=int(P.get("view.map_dpi")))
            db = sigma_dbsm(Sm[:, :, ic, i, j])
            im = ax.imshow(db, origin="lower", aspect="auto", cmap=view_cmap(P), vmin=lo, vmax=hi,
                           interpolation="nearest",
                           extent=(G["az"][0] - 0.5, G["az"][-1] + 0.5, G["el"][0] - 0.5, G["el"][-1] + 0.5))
            an = F.axis_names(P)
            ax.set_xlabel(f"azimuth (deg), from the nose ({an['nose']}) toward {an['az90']} (ship frame)")
            ax.set_ylabel(f"elevation (deg), toward {an['el90']}")
            ax.set_xticks(range(0, 361, 30))
            ax.set_yticks(range(-90, 91, 30))
            ax.set_xticks(range(0, 361, 10), minor=True)
            ax.set_yticks(range(-90, 91, 10), minor=True)
            ax.grid(True, which="major", color="white", lw=0.4, alpha=0.5)
            ax.set_title(f"{name}, {stage} ({label}), {pol}, {f[ic] / 1e9:.3f} GHz")
            cb = fig.colorbar(im, ax=ax, label="RCS in dBsm (m² equivalent)")
            ticks = rcs_ticks(P)
            cb.set_ticks(ticks)
            cb.set_ticklabels([rcs_label(float(t), "\n") for t in ticks])
            fig.tight_layout()
            fn = f"{name}_{stage}_{band}_{pol}.png"
            from s1_view import replace_file           # an image viewer may hold the old picture open
            tmp = os.path.join(out_dir, fn[:-4] + ".tmp.png")
            fig.savefig(tmp)
            replace_file(tmp, os.path.join(out_dir, fn))
            plt.close(fig)
            files.append(fn)
    return files


def _old_row(md_path: str, band: str):
    """The Computation row of an older report for this band (results kept from a run that stored no stats)."""
    if os.path.exists(md_path):
        for line in open(md_path, encoding="utf-8"):
            if line.startswith(f"| {band} | ") and "–" in line.split("|")[2]:
                return line.rstrip("\n") + " (earlier run)"
    return f"| {band} | — | — | — | — | — (earlier run) |"


def run_model(P, name: str, pr: Progress, out_dir: str, m, bands) -> None:
    pr.step(f"{name}: building the ray-tracing scene(s) ({len(m['T'])} triangles)")
    eng = Engine(P, m)
    res, stats = {}, {}
    t_all = time.perf_counter()
    npz = os.path.join(out_dir, f"{name}_S1.npz")
    try:
        for band in bands:
            f = po.band_freqs(P, band)
            d = po.ray_spacing(P, band)
            t0 = time.perf_counter()
            bs = band_set(m, band)                     # grid + fine zones + this band's peak directions
            Fi = bs["first"]
            planned = n_chunks_of(P, len(Fi))
            S, rays, hits, busy = eng.run(bs["U"][Fi], f, d, m["corners"],
                                          lambda j, n, b=band: pr.chunk_step(f"{name} {b}: chunk {j}/{n}", j, n, planned),
                                          bs["Hs"][Fi], bs["Vs"][Fi])
            wall = time.perf_counter() - t0
            if eng.mat:                                # full 2x2 per hit: expanded with the polarisation bases
                from ser.sbr_gpu import expand, symmetry_bases
                Mb = symmetry_bases(bs["U"], bs["Hs"], bs["Vs"], Fi, bs["inv"], m["mats"])
                Sa = expand(S.astype(np.complex64), bs["inv"], Mb)
            else:
                Sa = po.full_matrix(S[bs["inv"]])
            Sm = Sa[:m["n_main"]].reshape(m["shape"] + Sa.shape[1:])
            res[band] = (f, Sm, Sa[m["n_main"]:bs["n_fix"]], Sa[bs["n_fix"]:])
            stats[band] = dict(d=d, rays_mean=float(rays.mean()), rays_max=float(rays.max()),
                               hits_mean=float(hits.mean()), wall=wall)
    finally:
        eng.close()
    res = {b: res[b] for b in P.bands() if b in res}
    stats = {b: stats[b] for b in P.bands() if b in stats}
    pr.step(f"{name}: writing results, report, maps")
    G = m["G"]
    from ser.stamp import current
    sv = dict(**current(P, name, "S1"), version=__version__, az_deg=G["az"], el_deg=G["el"], cone_az_deg=G["cone_az"], cone_el_deg=G["cone_el"],
              centre_obj_m=m["centre"], symmetries_used=np.array(m["syms"], dtype=str),
              frame=np.array([P.get("frame.nose_axis"), P.get("frame.az90_axis"), P.get("frame.el90_axis")]),
              note=np.array("S[..., f, i, j]: i, j = 0 H, 1 V (receive, transmit); sigma = 4 pi |S|^2; phase "
                            "reference = centre_obj_m; first bounce only (HV = VH = 0)"))
    for band, (f, Sm, Sc, Sp) in res.items():
        sv[f"f_{band}_hz"], sv[f"S_{band}"], sv[f"S_cone_{band}"] = f, Sm, Sc
        sv[f"S_peak_{band}"] = Sp
        sv[f"peak_az_deg_{band}"], sv[f"peak_el_deg_{band}"] = band_set(m, band)["peak_az"], band_set(m, band)["peak_el"]
        sv[f"ray_spacing_{band}_m"] = stats[band]["d"]
        if "row" not in stats[band]:
            s = stats[band]
            sv[f"stat_{band}"] = np.array([s["rays_mean"], s["rays_max"], s["hits_mean"], s["wall"]])
    from ser.stamp import save_bands
    kept = save_bands(npz, sv, list(res), P)            # the other bands computed before, each with its own stamp
    pngs = maps(P, name, out_dir, G, {b: v[:3] for b, v in res.items()})

    w = np.cos(np.radians(G["el"]))[:, None] * np.ones(len(G["az"]))[None, :]
    r = [f"# S1 -- {name}: physical optics, first bounce, exact shadowing", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; mesh `out/{name}/S0/{name}_mesh.npz` "
         f"({len(m['T'])} triangles); frame {F.frame_text(P)}; symmetries used: "
         f"{syms_text(m)}; {materials_text(P, m)}; bands computed in this run: {', '.join(res)}"
         f"{'; kept from an earlier run: ' + ', '.join(kept) if kept else ''}.", "",
         f"Directions: grid {m['shape'][0]} el × {m['shape'][1]} az + {G['n_nose_cone']} in the fine nose cone + "
         f"{len(G['cone_az']) - G['n_nose_cone']} in the fine side band = "
         f"{len(m['U'])}, of which {len(m['first'])} distinct computed; {peaks_text(m, list(res))}; {eng.label}; total "
         f"{(time.perf_counter() - t_all) / 60:.1f} min.", "",
         "## Computation", "",
         "| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |",
         "|---|---|---|---|---|---|"]
    for band, s in stats.items():
        f = res[band][0]
        if "row" in s:
            r.append(s["row"])
            continue
        r.append(f"| {band} | {f[0] / 1e9:.3f}–{f[-1] / 1e9:.3f} ({len(f)}) | {s['d'] * 1e3:.2f} | "
                 f"{s['rays_mean']:.3g} / {s['rays_max']:.3g} | {s['hits_mean']:.3g} | {s['wall'] / 60:.1f} |")
    r += ["", "## RCS at the band center (HH = VV at the first bounce, dBsm)", "",
          "| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |", "|---|---|---|---|---|---|"]
    for band, (f, Sm, *_) in res.items():
        ic = len(f) // 2
        s = sigma_dbsm(Sm[:, :, ic, 0, 0])
        i, j = np.unravel_index(np.argmax(s), s.shape)
        o = np.argsort(s.ravel())
        cw = np.cumsum(w.ravel()[o])
        med = s.ravel()[o][np.searchsorted(cw, cw[-1] / 2)]
        i0, j0 = int(np.argmin(np.abs(G["el"]))), 0
        r.append(f"| {band} | {f[ic] / 1e9:.3f} | {s[i0, j0]:.1f} | {s.max():.1f} ({G['az'][j]:.0f}°, {G['el'][i]:.0f}°) | "
                 f"{med:.1f} | {s.min():.1f} |")
    r += ["", "Maps: " + ", ".join(f"`{p}`" for p in pngs) + "."]
    with open(os.path.join(out_dir, f"{name}_S1.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(r) + "\n")


def main(argv):
    P = load()
    if argv[:1] == ["--probe"]:
        probe(P, argv[1] if len(argv) > 1 else "US_B")
        return
    from ser.stages import take_bands
    bands, argv = take_bands(P, argv)
    names = argv or list(P.get("models.names"))
    out = OP.root(P)
    pr = Progress(1, os.path.join(OP.common(out, "S1", make=True), "progress.txt"))
    pr.start_prep()
    prep = {n: prepare(P, n, lambda t, n=n: pr.step(f"{n}: preparing, {t}")) for n in names}
    pr.set_total(sum(2 + sum(n_chunks_of(P, len(band_set(m, b)["first"])) for b in bands) for m in prep.values()))
    for n in names:
        run_model(P, n, pr, OP.sdir(out, n, "S1", make=True), prep[n], bands)
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
