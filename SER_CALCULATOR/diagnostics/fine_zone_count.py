"""Framing of the automatic fine zones (3 Dec 2026): how many directions per model and band, for draft rules.
Facets: coplanar triangles merged (normal within 0.5 deg, same plane within 1 cm); a facet counts when its specular
peak 4 pi A^2 / lambda^2 (PEC) reaches PEAK_DBSM; zone = disc of half-width K lobes (lobe = lambda / L, L = sqrt(A))
at step lobe / Q. Edges: collinear pieces merged (direction within 0.5 deg, same line within 1 cm); an edge counts when
L^2 / pi reaches EDGE_DBSM; zone = band of half-width K lobes across its great circle (step lobe / Q), ALONG deg along.
No symmetry, no overlap removal (upper bound)."""
import os, sys, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # SER_CALCULATOR
sys.path.insert(0, ROOT); os.chdir(ROOT)
from ser.params import load
from ser import edges as ED, outpaths as OP
PEAK_DBSM, EDGE_DBSM, K, Q, ALONG = 0.0, -10.0, 2.0, 4.0, 1.0
P = load()
C0 = 299792458.0
print(f"rules: facet peak >= {PEAK_DBSM} dBsm, edge L^2/pi >= {EDGE_DBSM} dBsm, half-width {K} lobes, step lobe/{Q}, along edges {ALONG} deg")
print("model | band (top f) | facets kept | fine dirs facets | edges kept | fine dirs edges | total | main grid 1 deg")
for name in P.get("models.names"):
    z = np.load(OP.mesh(OP.root(P), name)); V, T = z["V"], z["T"]
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); A = 0.5 * np.linalg.norm(c, axis=1)
    n = c / np.maximum(2 * A, 1e-30)[:, None]
    d = (n * V[T[:, 0]]).sum(1)
    key = [tuple(np.round(n[i] / 0.0087).astype(int)) + (int(round(d[i] / 0.01)),) for i in range(len(T))]
    area = collections.defaultdict(float)
    for i, k in enumerate(key):
        area[k] += A[i]
    fa = np.array(list(area.values()))
    ed = ED.extract(V, T, float(P.get("physics.sharp_edge_deg")))
    seg = ED.segments(ed, 1e9)
    mid, L_ = seg["mid"], seg["length"]
    t = seg["t"] if "t" in seg else seg["dir"]
    t = t * np.sign(t[:, [int(np.argmax(np.abs(t).sum(0)))]] + 1e-12)
    off = mid - (mid * t).sum(1)[:, None] * t
    lines = collections.defaultdict(float)
    for i in range(len(L_)):
        lines[tuple(np.round(t[i] / 0.0087).astype(int)) + tuple(np.round(off[i] / 0.01).astype(int))] += L_[i]
    el_ = np.array(list(lines.values()))
    for b, (lo, hi) in P.bands().items():
        lam = C0 / (hi * 1e9)
        kf = 10 * np.log10(4 * np.pi * fa ** 2 / lam ** 2) >= PEAK_DBSM
        lobe = np.degrees(lam / np.sqrt(fa[kf]))
        nf = int(kf.sum() * (2 * K * Q) ** 2 * np.pi / 4)
        ke = 10 * np.log10(el_ ** 2 / np.pi) >= EDGE_DBSM
        ne = int(ke.sum() * (2 * K * Q + 1) * 360 / ALONG)
        print(f"{name} | {b} ({hi:g} GHz) | {kf.sum()} | {nf} | {ke.sum()} | {ne} | {nf + ne} | 65160")
