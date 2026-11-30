#!/usr/bin/env python3
"""S1 -- physical optics of the first bounce with exact shadowing, every direction of the grid, both radar bands.

Input: <tool.out_dir>/S0/<model>_mesh.npz (repaired mesh, symmetries usable). Directions: the regular az / el grid and
the fine cone around the nose (ser.frame, convention of 30 November 2026); poles and symmetric directions computed
once (ser.po.unique_directions). Bands read from the radar file, frequencies.n_points_per_band points each.

Outputs in <tool.out_dir>/S1/: <model>_S1.npz (scattering matrix [[HH, HV], [VH, VV]] per direction and frequency,
complex, sigma = 4 pi |S|^2), <model>_S1.md (report), <model>_S1_<band>_<pol>.png (maps at the band centre),
progress.txt (step counter).

  python s1_po.py [model ...]                full computation (all models of models.names by default)
  python s1_po.py --bands S [model ...]      recompute only these bands (comma list), the others kept from the
                                             existing <model>_S1.npz; report and maps rewritten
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
from ser.progress import Progress                           # noqa: E402
from ser.units import label as rcs_label                    # noqa: E402

TASKS_PER_WORKER = 10


def prepare(P, name: str):
    s0 = os.path.join(P.path_of("tool.out_dir"), "S0", f"{name}_mesh.npz")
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
    mats = [M.SYMMETRY_CANDIDATES[s] for s in syms]
    B = F.basis(P)
    G = F.grids(P)
    AZ, EL = np.meshgrid(G["az"], G["el"])
    vm = [x.reshape(-1, 3) for x in F.obj_vectors(B, AZ, EL)]
    vc = F.obj_vectors(B, G["cone_az"], G["cone_el"])
    u_main = vm[0]
    U = np.concatenate([vm[0], vc[0]])
    Hs = np.concatenate([vm[1], vc[1]])              # H, V of every direction (OBJ frame), used from S2 on
    Vs = np.concatenate([vm[2], vc[2]])
    first, inv = po.unique_directions(U, mats)
    return dict(V=Vc, T=T, centre=c, corners=corners, syms=syms, mats=mats, G=G, U=U, Hs=Hs, Vs=Vs, first=first, inv=inv,
                n_main=len(u_main), shape=AZ.shape)


class Engine:
    """physics.engine: 'gpu' (ser.po_gpu, NVIDIA Warp) or 'cpu' (ser.po, Open3D / Embree, physics.n_workers
    processes). run(U, f, d, corners, on_chunk) -> (S, rays, hits, busy seconds)."""

    def __init__(self, P, m):
        self.kind = P.get("physics.engine")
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

    def run(self, U, f, d, corners, on_chunk=None):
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
    out_dir = os.path.join(P.path_of("tool.out_dir"), "S1")
    os.makedirs(out_dir, exist_ok=True)
    pr = Progress(2 + 2, os.path.join(out_dir, "progress_probe.txt"))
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
            S, rays, hits, busy = eng.run(m["U"][sel], f, d, m["corners"])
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


def maps(P, name: str, out_dir: str, G, res, stage: str = "S1", label: str = "PO first bounce",
         pols=("HH", "VV")) -> list:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    files = []
    lo, hi = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm"))
    for band, (f, Sm, _) in res.items():
        ic = len(f) // 2
        for pol in pols:
            i, j = "HV".index(pol[0]), "HV".index(pol[1])
            fig, ax = plt.subplots(figsize=(16, 8.4), dpi=int(P.get("view.map_dpi")))
            im = ax.imshow(sigma_dbsm(Sm[:, :, ic, i, j]), origin="lower", aspect="auto", cmap="jet", vmin=lo, vmax=hi,
                           interpolation="nearest",
                           extent=(G["az"][0] - 0.5, G["az"][-1] + 0.5, G["el"][0] - 0.5, G["el"][-1] + 0.5))
            ax.set_xlabel("azimuth (deg), from the nose (+Y OBJ) toward +Z OBJ")
            ax.set_ylabel("elevation (deg), toward +X OBJ")
            ax.set_xticks(range(0, 361, 30))
            ax.set_yticks(range(-90, 91, 30))
            ax.set_xticks(range(0, 361, 10), minor=True)
            ax.set_yticks(range(-90, 91, 10), minor=True)
            ax.grid(True, which="major", color="white", lw=0.4, alpha=0.5)
            ax.set_title(f"{name}, {stage} ({label}), {pol}, {f[ic] / 1e9:.3f} GHz")
            cb = fig.colorbar(im, ax=ax, label="RCS in dBsm (m² equivalent)")
            ticks = np.arange(np.ceil(lo / 10) * 10, hi + 1e-9, 10.0)
            cb.set_ticks(ticks)
            cb.set_ticklabels([rcs_label(float(t), "\n") for t in ticks])
            fig.tight_layout()
            fn = f"{name}_{stage}_{band}_{pol}.png"
            fig.savefig(os.path.join(out_dir, fn))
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
    md = os.path.join(out_dir, f"{name}_S1.md")
    keep = [b for b in P.bands() if b not in bands]
    if keep:
        if not os.path.exists(npz):
            raise FileNotFoundError(f"{npz}: needed to keep the bands {', '.join(keep)}; run without --bands first")
        z = np.load(npz)
        for b in keep:
            res[b] = (z[f"f_{b}_hz"], z[f"S_{b}"], z[f"S_cone_{b}"])
            st = z[f"stat_{b}"] if f"stat_{b}" in z else None
            stats[b] = (dict(d=float(z[f"ray_spacing_{b}_m"]), rays_mean=st[0], rays_max=st[1], hits_mean=st[2],
                             wall=st[3]) if st is not None else dict(d=float(z[f"ray_spacing_{b}_m"]), row=_old_row(md, b)))
    try:
        for band in bands:
            f = po.band_freqs(P, band)
            d = po.ray_spacing(P, band)
            t0 = time.perf_counter()
            S, rays, hits, busy = eng.run(m["U"][m["first"]], f, d, m["corners"],
                                          lambda j, n, b=band: pr.step(f"{name} {b}: chunk {j}/{n}"))
            wall = time.perf_counter() - t0
            Sa = po.full_matrix(S[m["inv"]])
            Sm = Sa[:m["n_main"]].reshape(m["shape"] + Sa.shape[1:])
            res[band] = (f, Sm, Sa[m["n_main"]:])
            stats[band] = dict(d=d, rays_mean=float(rays.mean()), rays_max=float(rays.max()),
                               hits_mean=float(hits.mean()), wall=wall)
    finally:
        eng.close()
    res = {b: res[b] for b in P.bands()}
    stats = {b: stats[b] for b in P.bands()}
    pr.step(f"{name}: writing results, report, maps")
    G = m["G"]
    from ser.stamp import current
    sv = dict(**current(P, name, "S1"), version=__version__, az_deg=G["az"], el_deg=G["el"], cone_az_deg=G["cone_az"], cone_el_deg=G["cone_el"],
              centre_obj_m=m["centre"], symmetries_used=np.array(m["syms"], dtype=str),
              frame=np.array([P.get("frame.nose_axis"), P.get("frame.az90_axis"), P.get("frame.el90_axis")]),
              note=np.array("S[..., f, i, j]: i, j = 0 H, 1 V (receive, transmit); sigma = 4 pi |S|^2; phase "
                            "reference = centre_obj_m; first bounce only (HV = VH = 0)"))
    for band, (f, Sm, Sc) in res.items():
        sv[f"f_{band}_hz"], sv[f"S_{band}"], sv[f"S_cone_{band}"] = f, Sm, Sc
        sv[f"ray_spacing_{band}_m"] = stats[band]["d"]
        if "row" not in stats[band]:
            s = stats[band]
            sv[f"stat_{band}"] = np.array([s["rays_mean"], s["rays_max"], s["hits_mean"], s["wall"]])
    np.savez_compressed(os.path.join(out_dir, f"{name}_S1.npz"), **sv)
    pngs = maps(P, name, out_dir, G, res)

    w = np.cos(np.radians(G["el"]))[:, None] * np.ones(len(G["az"]))[None, :]
    r = [f"# S1 -- {name}: physical optics, first bounce, exact shadowing", "",
         f"SER_CALCULATOR {__version__}; {time.strftime('%Y-%m-%d %H:%M')}; mesh `out/S0/{name}_mesh.npz` "
         f"({len(m['T'])} triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ; symmetries used: "
         f"{', '.join(m['syms']) or 'none'}.", "",
         f"Directions: grid {m['shape'][0]} el × {m['shape'][1]} az + {len(G['cone_az'])} in the fine cone = "
         f"{len(m['U'])}, of which {len(m['first'])} distinct computed; {eng.label}; total "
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
    r += ["", "## RCS at the band centre (HH = VV at the first bounce, dBsm)", "",
          "| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |", "|---|---|---|---|---|---|"]
    for band, (f, Sm, _) in res.items():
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
    bands = list(P.bands())
    if argv[:1] == ["--bands"]:
        if len(argv) < 2:
            raise SystemExit("--bands needs a comma list of bands, e.g. --bands S")
        bands = [b for b in argv[1].split(",") if b]
        unknown = [b for b in bands if b not in P.bands()]
        if unknown:
            raise SystemExit(f"unknown band(s) {', '.join(unknown)}; radar bands: {', '.join(P.bands())}")
        argv = argv[2:]
    names = argv or list(P.get("models.names"))
    out_dir = os.path.join(P.path_of("tool.out_dir"), "S1")
    os.makedirs(out_dir, exist_ok=True)
    prep = {n: prepare(P, n) for n in names}
    n_steps = sum(2 + len(bands) * n_chunks_of(P, len(m["first"])) for m in prep.values())
    pr = Progress(n_steps, os.path.join(out_dir, "progress.txt"))
    for n in names:
        run_model(P, n, pr, out_dir, prep[n], bands)
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
