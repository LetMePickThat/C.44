#!/usr/bin/env python3
"""EXPORT_TRUTH -- the compact truth table of a model for the scenario simulator of the radar app (step F of
app/Documentation/truth/RV_flight_specification.md, decisions F-1 to F-8 of the user, 6 Dec 2026).

From the Bounces + edges results out/<MODEL>/S3/<MODEL>_S3.npz (0.25 deg el / az grid, 11 frequencies per band, complex
scattering matrix S[..., f, i receive, j transmit], 0 H, 1 V, sigma = 4 pi |S|^2):
  - bands: the radar's S and Ku, the frequencies kept those that bracket its usable band (band.<B>.usable_lo_ghz /
    usable_hi_ghz of app/radar_system.toml): the smallest run of the calculator's frequencies covering it (F-3);
  - grid: 0.5 deg in el (-90..90) and az (0..359.5), each cell the MEAN POWER over the 0.5 deg cell centred on it
    (the 0.25 deg points at -0.25, 0, +0.25 deg weighted 1/4, 1/2, 1/4 in each direction, az wrapping, the poles
    renormalised) plus the weighted standard deviation in dB of the points of the cell (F-1);
  - polarisation (F-2): for a dual-polarised receiver the power received for a linear transmission
    e = cos(psi) V + sin(psi) H is sigma(psi) = cos^2 psi PV + sin^2 psi PH + 2 sin psi cos psi C with
    PV = 4 pi (|S_HV|^2 + |S_VV|^2), PH = 4 pi (|S_HH|^2 + |S_VH|^2), C = 4 pi Re(S_.V^* . S_.H) (m^2); the three are
    stored (cell means), and the deviations of PV and PH.
The aspect frame is the calculator's (ser/frame.py): direction to the radar u = (cos el cos az, cos el sin az, sin el)
in (nose, az 90, el 90) = (+Z, +X, +Y) of the model, H = e_az, V = e_el.

Output (float32, compressed): app/assets/rcs/<MODEL>_truth.npz and its report <MODEL>_truth.md; progress in
out/_common/export_truth_progress.txt.

  python tools/export_truth.py MODEL [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import tomllib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from ser import __version__, frame as FR, outpaths as OP      # noqa: E402,F401
from ser.params import load                                   # noqa: E402

APP_TOML = os.path.join(ROOT, "..", "app", "radar_system.toml")
DEFAULT_OUT = os.path.join(ROOT, "..", "app", "assets", "rcs")
BANDS = ("S", "Ku")                    # the radar's bands (F-3)
STEP_DEG = 0.5                         # the truth grid (decision of 6 Dec 2026)
PROGRESS = os.path.join(ROOT, "out", "_common", "export_truth_progress.txt")


def radar_band(name: str) -> tuple:
    """(usable_lo_ghz, usable_hi_ghz) of the radar's band from app/radar_system.toml."""
    with open(APP_TOML, "rb") as fh:
        t = tomllib.load(fh)
    b = t["band"][name]
    return float(b["usable_lo_ghz"]["value"]), float(b["usable_hi_ghz"]["value"])


def bracket(f_hz: np.ndarray, lo_ghz: float, hi_ghz: float) -> np.ndarray:
    """Indices of the smallest run of frequencies covering [lo, hi] (one below lo and one above hi when they exist)."""
    f = f_hz * 1e-9
    i0 = int(np.searchsorted(f, lo_ghz, side="right")) - 1
    i1 = int(np.searchsorted(f, hi_ghz, side="left"))
    i0, i1 = max(i0, 0), min(i1, len(f) - 1)
    return np.arange(i0, i1 + 1)


def cell_stats(p: np.ndarray, el_src: np.ndarray, az_src: np.ndarray):
    """(mean, std in dB) over the 0.5 deg cells of the powers p (n_el, n_az, ...) on the 0.25 deg grid."""
    assert abs(el_src[1] - el_src[0] - 0.25) < 1e-9 and abs(az_src[1] - az_src[0] - 0.25) < 1e-9
    ne, na = p.shape[:2]
    rows = np.arange(0, ne, 2)                         # el -90, -89.5, ... 90
    cols = np.arange(0, na, 2)                         # az 0, 0.5, ... 359.5
    w1 = {-1: 0.25, 0: 0.5, 1: 0.25}
    s = np.zeros((len(rows), len(cols)) + p.shape[2:])
    s2 = np.zeros_like(s)
    wsum = np.zeros((len(rows),) + (1,) * (p.ndim - 1))
    for de, we in w1.items():
        r = rows + de
        ok = (r >= 0) & (r < ne)                       # (the poles: renormalised)
        rr = np.clip(r, 0, ne - 1)
        for da, wa in w1.items():
            c = (cols + da) % na                       # az wraps
            x = p[rr][:, c]
            w = (we * wa) * ok.astype(float).reshape((-1,) + (1,) * (p.ndim - 1))
            s += w * x
            db = 10.0 * np.log10(np.maximum(x, 1e-30))
            s2 += w * db
        wsum = wsum + (we * ok.astype(float)).reshape((-1,) + (1,) * (p.ndim - 1))
    mean = s / wsum
    mdb = s2 / wsum
    var = np.zeros_like(s)
    for de, we in w1.items():                          # second pass: the spread around the mean in dB
        r = rows + de
        ok = (r >= 0) & (r < ne)
        rr = np.clip(r, 0, ne - 1)
        for da, wa in w1.items():
            c = (cols + da) % na
            db = 10.0 * np.log10(np.maximum(p[rr][:, c], 1e-30))
            w = (we * wa) * ok.astype(float).reshape((-1,) + (1,) * (p.ndim - 1))
            var += w * (db - mdb) ** 2
    return mean, np.sqrt(var / wsum), el_src[rows], az_src[cols]


def signed_cell_mean(c: np.ndarray) -> np.ndarray:
    """The same weighted cell mean for a signed quantity (the cross term C)."""
    ne, na = c.shape[:2]
    rows, cols = np.arange(0, ne, 2), np.arange(0, na, 2)
    s = np.zeros((len(rows), len(cols)) + c.shape[2:])
    wsum = np.zeros((len(rows),) + (1,) * (c.ndim - 1))
    for de, we in {-1: 0.25, 0: 0.5, 1: 0.25}.items():
        r = rows + de
        ok = (r >= 0) & (r < ne)
        rr = np.clip(r, 0, ne - 1)
        wr = (we * ok.astype(float)).reshape((-1,) + (1,) * (c.ndim - 1))
        for da, wa in {-1: 0.25, 0: 0.5, 1: 0.25}.items():
            s += wa * wr * c[rr][:, (cols + da) % na]
        wsum = wsum + wr
    return s / wsum


def progress(n: int, total: int, t0: float, stage: str) -> None:
    line = f"[export_truth] step {n}/{total} | elapsed {(time.perf_counter() - t0) / 60:.1f} min | {stage}"
    print(line, flush=True)
    os.makedirs(os.path.dirname(PROGRESS), exist_ok=True)
    with open(PROGRESS, "w", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("model")
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args()
    t0 = time.perf_counter()
    src = os.path.join(ROOT, "out", a.model, "S3", f"{a.model}_S3.npz")
    total = 2 + 2 * len(BANDS)
    progress(1, total, t0, f"open {src}")
    z = np.load(src, allow_pickle=False)
    el_src, az_src = z["el_deg"], z["az_deg"]
    out = {"model": np.array(a.model), "tool_version": z["tool_version"], "frame": z["frame"],
           "note": np.array("direction to the radar u = (cos el cos az, cos el sin az, sin el) in (nose, az 90, el 90) "
                            "of the model; sigma(psi) = cos^2 psi PV + sin^2 psi PH + 2 sin psi cos psi C (m^2) for a "
                            "linear transmission e = cos psi V + sin psi H and a dual-polarised receiver; cells of "
                            f"{STEP_DEG} deg: mean power of the calculator's 0.25 deg points (weights 1/4 1/2 1/4), "
                            "sdV / sdH their standard deviation in dB"),
           "source": np.array(os.path.relpath(src, ROOT).replace("\\", "/")), "step_deg": np.array(STEP_DEG)}
    if "restamp" in z.files:
        out["restamp"] = z["restamp"]
    report = []
    n = 1
    for band in BANDS:
        lo, hi = radar_band(band)
        f = z[f"f_{band}_hz"]
        keep = bracket(f, lo, hi)
        n += 1
        progress(n, total, t0, f"band {band}: read S_{band} (frequencies {', '.join(f'{x * 1e-9:.3f}' for x in f[keep])} GHz)")
        S = z[f"S_{band}"][:, :, keep]                  # (n_el, n_az, nf, 2, 2) complex
        sv, sh = S[..., :, 1], S[..., :, 0]            # the columns: transmit V, transmit H
        k = 4.0 * math.pi
        pv = k * np.sum(np.abs(sv) ** 2, axis=-1)
        ph = k * np.sum(np.abs(sh) ** 2, axis=-1)
        cc = k * np.real(np.sum(np.conj(sv) * sh, axis=-1))
        del S, sv, sh
        n += 1
        progress(n, total, t0, f"band {band}: 0.5 deg cells")
        mv, sdv, el, az = cell_stats(pv, el_src, az_src)
        mh, sdh, _el, _az = cell_stats(ph, el_src, az_src)
        mc = signed_cell_mean(cc)
        out.update({f"f_{band}_hz": f[keep], f"PV_{band}": mv.astype(np.float32), f"PH_{band}": mh.astype(np.float32),
                    f"C_{band}": mc.astype(np.float32), f"sdV_{band}": sdv.astype(np.float32),
                    f"sdH_{band}": sdh.astype(np.float32), f"stamp_{band}": z[f"stamp_{band}"]})
        out["el_deg"], out["az_deg"] = el, az
        # checks for the report: |C| <= sqrt(PV PH) (Cauchy-Schwarz, per point, so for the means too), the nose
        bad = float(np.mean(np.abs(mc) > np.sqrt(mv * mh) * (1 + 1e-4) + 1e-12))
        i_el0, i_az0 = int(np.argmin(np.abs(el))), 0
        i_el0s = int(np.argmin(np.abs(el_src)))
        report.append((band, lo, hi, f[keep], mv, sdv, mh, bad, pv[i_el0s, 0], mv[i_el0, i_az0]))
        del pv, ph, cc
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.model}_truth.npz")
    np.savez_compressed(path, **out)
    progress(total, total, t0, f"written {path}")
    md = [f"# Truth table of {a.model} (SER_CALCULATOR {str(z['tool_version'])})", "",
          f"Source `{out['source']}`; written by `tools/export_truth.py` on {time.strftime('%Y-%m-%d %H:%M')}; "
          f"grid {STEP_DEG} deg, el {len(out['el_deg'])} x az {len(out['az_deg'])}; file "
          f"{os.path.getsize(path) / 1e6:.1f} MB.", "",
          "| Band | Radar band (GHz) | Frequencies kept (GHz) | PV median (dBsm) | PV max (dBsm) | PV nose, 0.25 deg point / 0.5 deg cell (dBsm) | sdV median / 95 % (dB) | PH median (dBsm) | cells with C beyond sqrt(PV PH) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for band, lo, hi, fk, mv, sdv, mh, bad, p0, m0 in report:
        dbv, dbh = 10 * np.log10(np.maximum(mv, 1e-30)), 10 * np.log10(np.maximum(mh, 1e-30))
        md.append(f"| {band} | {lo:g} - {hi:g} | {', '.join(f'{x * 1e-9:.3f}' for x in fk)} | {np.median(dbv):.1f} | "
                  f"{dbv.max():.1f} | {', '.join(f'{10 * math.log10(max(a_, 1e-30)):.1f} / {10 * math.log10(max(b_, 1e-30)):.1f}' for a_, b_ in zip(p0, m0))} | "
                  f"{np.median(sdv):.2f} / {np.percentile(sdv, 95):.2f} | {np.median(dbh):.1f} | {100 * bad:.3f} % |")
    with open(os.path.join(a.out, f"{a.model}_truth.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))
    print(json.dumps({"elapsed_min": round((time.perf_counter() - t0) / 60, 2)}))


if __name__ == "__main__":
    main()
