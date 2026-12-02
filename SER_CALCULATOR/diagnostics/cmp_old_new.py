"""New 2-18 GHz results of a model against the S / Ku backup, at the frequencies closer than 20 MHz.
  python cmp_old_new.py MODEL BANDS [BACKUP_OUT_DIR]   (default: RADARv6_backups/SER_out_S-Ku_avant-2-18GHz beside the repo)"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # SER_CALCULATOR
M = sys.argv[1]; bands = sys.argv[2].split(",")
B = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "..", "..", "RADARv6_backups", "SER_out_S-Ku_avant-2-18GHz")
N = os.path.join(ROOT, "out")
db = lambda x: 10 * np.log10(np.maximum(4 * np.pi * np.abs(x) ** 2, 1e-30))
for st in ("S2", "S3"):
    o = np.load(f"{B}/{M}/{st}/{M}_{st}.npz"); n = np.load(f"{N}/{M}/{st}/{M}_{st}.npz")
    w = np.cos(np.radians(o["el_deg"]))[:, None] * np.ones(len(o["az_deg"]))[None, :]
    def wq(x, q):
        i = np.argsort(x.ravel()); c = np.cumsum(w.ravel()[i]); return x.ravel()[i][np.searchsorted(c, q * c[-1])]
    for b in bands:
        if f"S_{b}" not in n or f"S_{b}" not in o:
            print(st, b, "not in both files"); continue
        fo, fn = o[f"f_{b}_hz"], n[f"f_{b}_hz"]
        for k in range(len(fn)):
            j = int(np.argmin(abs(fo - fn[k])))
            if abs(fo[j] - fn[k]) > 20e6: continue
            for pol, (a, c) in (("HH", (0, 0)), ("VV", (1, 1)), ("HV", (0, 1))):
                A = db(o[f"S_{b}"][:, :, j, a, c]); Bn = db(n[f"S_{b}"][:, :, k, a, c]); d = Bn - A; s = A > -30
                print(f"{st} {b} {fn[k]/1e9:.3f}/{fo[j]/1e9:.3f} GHz {pol}: median {wq(A,.5):.2f} -> {wq(Bn,.5):.2f}; "
                      f"|diff| median {wq(np.abs(d),.5):.2f}, 95 % {wq(np.abs(d),.95):.2f} dB; above -30 dBsm: median "
                      f"{np.median(np.abs(d[s])) if s.any() else float('nan'):.2f} dB ({100*s.mean():.0f} % of cells); max {A.max():.2f} -> {Bn.max():.2f}")
