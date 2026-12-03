#!/usr/bin/env python3
"""POST_RUN -- after a full computation of a model, its analyses, then commit + push (user, 4 Dec 2026: FR recomputed
in every band and stage, the analyses made and pushed at once so that the work goes on on the other PC).

1. Waits: a mesh check of the model newer than the start of this script (the full run has started), then no
   run_all.py process left; checks that S0, S2 and S3 are newer than the start and current in every band (else
   stops: nothing analysed, nothing committed).
2. Edge weights |w|^2 (physics.edge_rho_power): the classes of the S3 report against MT.edge_weight at the band
   centre (rho^p); the transparent classes listed with their |w|^2 under rho and rho^p.
3. S2 vs S3 (point 8, cross polarisation): per band, HH / VV / HV, solid-angle weighted median and power mean, at the
   band centre and over the band (mean |S|^2 of its frequencies); the edges alone (first order, double diffraction);
   share of the sphere where the edges exceed S2; against the values before rho^2 (notes of 3 Dec 2026).
4. Open sheet edges near grazing (point 7): diagnostics/sheet_weight.py on the new S3, every band, 1 deg grid (CPU).
5. Extract for the other PC (the npz results are not in git): 1 deg grid, band centre, complex S2 / Se / Sdd
   (HH, VV, HV) and the band-mean power of S2 / S3 in dBsm, Documentation/Working_notes/data/<model>_S2_S3_1deg.npz.
6. git add of the reports (out/<model>/**/*.md, out/_common md / json, the repaired mesh) and of the analyses,
   commit (LMPT), push.

  python diagnostics/post_run.py MODEL [--since "YYYY-MM-DD HH:MM:SS"]   (--since: a run already started then; log: Documentation/Working_notes/<model>_post_run.log)
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from ser.params import load                                    # noqa: E402
from ser import outpaths as OP, materials as MT, po             # noqa: E402

NOTES = os.path.join(ROOT, "Documentation", "Working_notes")
BEFORE = {("S", "S2", "HV"): -26.9, ("S", "S3", "HH"): -11.1, ("S", "S3", "VV"): -10.8, ("S", "S3", "HV"): -22.6,
          ("Ku", "S3", "HH"): -11.0, ("Ku", "S3", "VV"): -11.0, ("Ku", "S3", "HV"): -24.3}   # notes 3 Dec 2026, rho
POLS = (("HH", 0, 0), ("VV", 1, 1), ("HV", 0, 1))
LOG = None


def log(s):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {s}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run_all_alive() -> bool:
    import psutil
    for p in psutil.process_iter(["cmdline"]):
        try:
            if any(a.endswith("run_all.py") for a in (p.info["cmdline"] or [])):
                return True
        except Exception:
            pass
    return False


def wait(P, name, t0):
    mesh = OP.mesh(OP.root(P), name)
    log(f"waiting for a new mesh check of {name} ({mesh})")
    while not (os.path.exists(mesh) and os.path.getmtime(mesh) > t0):
        time.sleep(60)
    log("full run started; waiting for its end (no run_all.py left)")
    while run_all_alive():
        time.sleep(60)
    time.sleep(30)
    from ser.stamp import band_state, current, of_npz
    bad = []
    for st in ("S0", "S2", "S3"):
        path = OP.mesh(OP.root(P), name) if st == "S0" else OP.result(OP.root(P), name, st)
        if not os.path.exists(path) or os.path.getmtime(path) < t0:
            bad.append(f"{st}: not rewritten by the run")
            continue
        cur = current(P, name, st)
        if st == "S0":
            with np.load(path) as z:
                if of_npz(z) != cur:
                    bad.append("S0: out of date")
        else:
            for b in P.bands():
                s_ = band_state(P, name, st, path, b, cur)
                if s_ != "ok":
                    bad.append(f"{st} {b}: {s_}")
    return bad


def wmed(x, w):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, 0.5 * c[-1])])


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-30))


def edge_weights(P, name):
    rep = open(os.path.join(OP.sdir(OP.root(P), name, "S3"), f"{name}_S3.md"), encoding="utf-8").read()
    head = re.search(r"## Edges by material \((.*?)\)\n", rep)
    rows = re.findall(r"^\| (\w+) \| ([^|]+) \| ([\d.]+) \| ([^|]+) \| ([+-][\d.]+) \|$", rep, re.M)
    lib = MT.library(P)
    pw = MT.edge_powers(P)
    pw1 = {"transparent": 1.0, "opaque": 1.0}
    L = ["## 1. Edge weights |w|^2 in the new S3", "",
         f"Report: {head.group(1) if head else '(no edges-by-material section)'}", "",
         "| Band | Faces | Length (m) | |w|^2 reported (dB) | expected rho^p (dB) | rho alone (dB) | check |",
         "|---|---|---|---|---|---|---|"]
    ok = True
    for band, faces, ln, _w, w2 in rows:
        f = np.array([po.band_freqs(P, band)[len(po.band_freqs(P, band)) // 2]])
        first = faces.split(";")[0].strip()
        if "(open sheet edge)" in first:
            a, b = first.replace("(open sheet edge)", "").strip(), None
        else:
            a, b = [x.strip() for x in first.split("/")]
        names = [a] + ([b] if b else [])
        key = (0, 1 if b else -1)
        e = 20 * np.log10(abs(MT.edge_weight(lib, names, key, f, pw)[0]))
        e1 = 20 * np.log10(abs(MT.edge_weight(lib, names, key, f, pw1)[0]))
        good = abs(e - float(w2)) <= 0.05
        ok &= good
        transp = any(lib[n]["type"] in MT.TRANSPARENT for n in names)
        if transp or not good:
            L.append(f"| {band} | {faces.strip()} | {ln} | {float(w2):+.2f} | {e:+.2f} | {e1:+.2f} | "
                     f"{'ok' if good else 'MISMATCH'} |")
    L += ["", f"Classes checked: {len(rows)} (only those with a transparent material or a mismatch listed); "
          f"{'every reported weight equals rho^p' if ok else 'MISMATCH: see the table'}.", ""]
    return L, ok


def s2_s3(P, name):
    z2 = np.load(OP.result(OP.root(P), name, "S2"))
    z3 = np.load(OP.result(OP.root(P), name, "S3"))
    az, el = z3["az_deg"], z3["el_deg"]
    W = np.repeat(np.cos(np.radians(el))[:, None], len(az), 1).ravel()
    W = W / W.sum()
    L = ["## 2. S2 vs S3, cross polarisation first (point 8)", "",
         "Solid-angle weighted, main grid. med = median, mean = power mean, both in dBsm; c = band centre, "
         "b = mean |S|^2 over the band's frequencies; edges = first-order fringe + double diffraction (Se), dd = double "
         "diffraction alone; 'edges > S2' = share of the sphere where |Se|^2 > |S2|^2 at the band centre; before = the "
         "S3 of 3 Dec 2026 (edge weights rho).", "",
         "| Band | Pol | S2 med c | S3 med c | S3 - S2 med c | S2 med b | S3 med b | S3 mean b | edges med c | dd med c | "
         "edges > S2 | before |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    st1 = 4                                          # 1 deg extract
    ext = {"az_deg": az[::st1], "el_deg": el[::st1]}
    for band in P.bands():
        k2, k3 = f"S_{band}", f"S_{band}"
        S2 = z2[k2]
        S3 = z3[k3]
        Se = z3[f"Se_{band}"]
        Sd = z3[f"Sdd_{band}"]
        ic = S3.shape[2] // 2
        ext[f"f_{band}_hz"] = z3[f"f_{band}_hz"]
        for pol, i, j in POLS:
            p2c = 4 * np.pi * np.abs(S2[:, :, ic, i, j]) ** 2
            p3c = 4 * np.pi * np.abs(S3[:, :, ic, i, j]) ** 2
            pec = 4 * np.pi * np.abs(Se[:, :, ic, i, j]) ** 2
            pdc = 4 * np.pi * np.abs(Sd[:, :, ic, i, j]) ** 2
            p2b = 4 * np.pi * (np.abs(S2[:, :, :, i, j]) ** 2).mean(2)
            p3b = 4 * np.pi * (np.abs(S3[:, :, :, i, j]) ** 2).mean(2)
            r = lambda p: wmed(db(p.ravel()), W)
            m3b = db((p3b.ravel() * W).sum())
            share = 100 * W[(pec > p2c).ravel()].sum()
            bef = BEFORE.get((band, "S3", pol))
            L.append(f"| {band} | {pol} | {r(p2c):.1f} | {r(p3c):.1f} | {r(p3c) - r(p2c):+.1f} | {r(p2b):.1f} | "
                     f"{r(p3b):.1f} | {m3b:.1f} | {r(pec):.1f} | {r(pdc):.1f} | {share:.0f} % | "
                     f"{'' if bef is None else f'{bef:.1f}'} |")
            ext[f"S2_{band}_{pol}"] = S2[::st1, ::st1, ic, i, j].astype(np.complex64)
            ext[f"Se_{band}_{pol}"] = Se[::st1, ::st1, ic, i, j].astype(np.complex64)
            ext[f"Sdd_{band}_{pol}"] = Sd[::st1, ::st1, ic, i, j].astype(np.complex64)
            ext[f"P2b_{band}_{pol}_dbsm"] = db(p2b[::st1, ::st1]).astype(np.float16)
            ext[f"P3b_{band}_{pol}_dbsm"] = db(p3b[::st1, ::st1]).astype(np.float16)
        del S2, S3, Se, Sd
        log(f"S2 / S3 {band} done")
    L.append("")
    return L, ext


def git(args):
    r = subprocess.run(["git"] + args, cwd=ROOT, capture_output=True, text=True,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    log(f"git {' '.join(args[:3])}: {r.returncode} {r.stdout.strip()[-300:]} {r.stderr.strip()[-300:]}")
    return r.returncode


def main(name, since=None):
    global LOG
    os.makedirs(os.path.join(NOTES, "data"), exist_ok=True)
    LOG = os.path.join(NOTES, f"{name}_post_run.log")
    t0 = time.mktime(time.strptime(since, "%Y-%m-%d %H:%M:%S")) if since else time.time()
    P = load()
    log(f"results newer than {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t0))} expected")
    bad = wait(P, name, t0)
    if bad:
        log("run not complete, nothing analysed nor committed: " + "; ".join(bad))
        return
    P = load()
    log("analyses")
    rep = [f"# {name}: analyses after the full run of {time.strftime('%Y-%m-%d %H:%M')} (diagnostics/post_run.py)", ""]
    L, ok = edge_weights(P, name)
    rep += L
    log(f"edge weights: {'ok' if ok else 'MISMATCH'}")
    L, ext = s2_s3(P, name)
    rep += L
    data = os.path.join(NOTES, "data", f"{name}_S2_S3_1deg.npz")
    np.savez_compressed(data, **ext)
    rep += [f"Extract for the other PC: `Documentation/Working_notes/data/{os.path.basename(data)}` "
            f"({os.path.getsize(data) / 1e6:.1f} MB; 1 deg grid, band centre: complex S2_/Se_/Sdd_<band>_<pol>, band "
            "mean power P2b_ / P3b_<band>_<pol>_dbsm; az_deg, el_deg, f_<band>_hz).", ""]
    fn = os.path.join(NOTES, f"{name}_post_run.md")
    open(fn, "w", encoding="utf-8").write("\n".join(rep) + "\n")
    log("sheet weight (point 7), every band, CPU")
    try:
        import sheet_weight
        sheet_weight.main(name, NOTES, list(P.bands()))
        rep += [f"## 3. Open sheet edges near grazing (point 7)", "", f"See `{name}_sheet_weight.md`.", ""]
    except Exception as e:
        log(f"sheet weight failed: {type(e).__name__}: {e}")
        rep += ["## 3. Open sheet edges near grazing (point 7)", "", f"Failed: {type(e).__name__}: {e}", ""]
    open(fn, "w", encoding="utf-8").write("\n".join(rep) + "\n")
    log("commit")
    paths = [f"out/{name}", "out/_common", f"models/{name}_S0_repaired.obj",
             f"Documentation/Working_notes/{name}_post_run.md", f"Documentation/Working_notes/{name}_post_run.log",
             f"Documentation/Working_notes/{name}_sheet_weight.md", f"Documentation/Working_notes/data/{name}_S2_S3_1deg.npz"]
    paths = [p for p in paths if os.path.exists(os.path.join(ROOT, p))]
    git(["add", "--"] + paths)
    msg = (f"SER_CALCULATOR: {name} recomputed in every band and stage (edge weights rho^p), reports; analyses for the "
           f"other PC: edge weights {'checked' if ok else 'MISMATCH'}, S2 vs S3 by polarisation (point 8), open sheet "
           f"edges near grazing (point 7), 1 deg extract of S2 / S3")
    if git(["-c", "user.name=LMPT", "-c", "user.email=72825026+LetMePickThat@users.noreply.github.com",
            "commit", "-q", "-m", msg]) == 0:
        git(["push", "-q", "origin", "main"])
    log("done")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[a.index("--since") + 1] if "--since" in a else None)
