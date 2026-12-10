"""B1 measurement: optimizer.positions_table replaced in memory by the real search lattice (mean of the scan frames),
cost and verdict effect on the test missions. python b1.py <app dir>"""
import json, math, os, sys, time
from concurrent.futures import ProcessPoolExecutor

# 8 Dec 2026: the replacement lives in memory in this script's worker only; the exact calculation's own process pools
# (optimizer, montecarlo) re-import the original positions_table, so with MAX_WORKERS > 1 most sectors were counted
# analytically in BOTH runs (0.0 % everywhere but the small missions). One process per exact calculation, always.
os.environ["RADAR_MAX_WORKERS"] = "1"

APP = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
STAT = {"n": 0, "t": 0.0}


def install(patched):
    sys.path.insert(0, APP); os.chdir(APP)
    import numpy as np
    from core.plan import optimizer as mo, scanorder as so
    from core.rf import radar_model as rm
    orig = mo.positions_table

    def lattice_table(sph, m, f_ghz, spacing_hpbw=None, keep=None):
        t0 = time.perf_counter()
        _, unscanned = orig(sph, m, f_ghz, spacing_hpbw, keep)
        lim = rm.band_for_frequency(f_ghz).scan_limit_deg(f_ghz)
        nb = int(math.ceil(rm.SECTOR_RADIUS_DEG / mo.THETA_BIN_DEG)) + 1
        d = rm._spacing(spacing_hpbw) * rm._pattern(f_ghz).tx.hpbw * rm.lambda_m(f_ghz) / rm.ARRAY_ENVELOPE_M
        sel = m & sph.scan_zone & (sph.theta <= lim)
        if keep is not None:
            sel = sel & (np.asarray(keep) > 0.5)
        out = {k: np.zeros(nb) for k in range(4)}
        for k in range(4):
            s = sel & (sph.owner == k)
            if not s.any():
                continue
            uu, vv = so.face_uv(sph, k)
            for sh in range(so.N_SHIFTS):
                pts = so.lattice(s, uu, vv, d, sh, math.sin(math.radians(lim)))
                if len(pts):
                    th = np.degrees(np.arcsin(np.minimum(1.0, np.hypot(pts[:, 0], pts[:, 1]))))
                    np.add.at(out[k], np.minimum((th / mo.THETA_BIN_DEG).astype(int), nb - 1), 1.0 / so.N_SHIFTS)
        STAT["n"] += 1; STAT["t"] += time.perf_counter() - t0
        return out, unscanned

    def timed_orig(*a, **k):
        t0 = time.perf_counter(); r = orig(*a, **k)
        STAT["n"] += 1; STAT["t"] += time.perf_counter() - t0
        return r
    mo.positions_table = lattice_table if patched else timed_orig


def one(args):
    name, patched = args
    install(patched)
    from core.plan import optimizer as mo
    from core.infra import mission as md
    t0 = time.perf_counter()
    res = mo.run(md.load_mission(os.path.join(APP, "tests", "missions", name)), workers=1)
    wall = time.perf_counter() - t0
    v = res.get("verdict", {})
    cons = {c["id"]: (c["state"], c.get("value"), c.get("load")) for c in v.get("constraints", [])}
    secs = {s["id"]: {"pos": sum(float(f.get("positions", 0)) for f in s.get("faces", {}).values()),
                      "tf": sum(float(f.get("time_fraction", 0)) for f in s.get("faces", {}).values()),
                      "ef": sum(float(f.get("energy_fraction", 0)) for f in s.get("faces", {}).values()),
                      "status": s.get("status")} for s in res.get("sectors", [])}
    return name, patched, wall, dict(STAT), v.get("state"), v.get("counts"), cons, secs


def main():
    sys.path.insert(0, APP)
    names = ("mission_example.json", "mission_example.csv", "mission_veille500.json", "mission_redundancy_demo.json",
             "mission_synthetic_mix.json", "mission_sky_demo.json", "mission_target_library.json",
             "mission_environment.json", "mission_frames.json")
    jobs = [(n, p) for n in names for p in (False, True)]
    # each run is kept in b1_partial.jsonl as soon as it ends (8 Dec 2026: a run killed for lack of memory lost its
    # finished missions); a rerun skips the runs already there. Memory: each optimizer.run opens its own process pools
    # (about 9 processes of ~1 GB): 2 or 3 workers on a 64 GB PC, never beside an N3.
    from concurrent.futures import as_completed
    part = os.path.join(os.path.dirname(os.path.abspath(__file__)), "b1_partial.jsonl")
    out = {}
    if os.path.exists(part):
        for line in open(part, encoding="utf-8"):
            r = json.loads(line)
            out[(r[0], r[1])] = r
    todo = [j for j in jobs if j not in out]
    with ProcessPoolExecutor(max_workers=int(sys.argv[2]) if len(sys.argv) > 2 else 3) as ex:
        futs = {ex.submit(one, j): j for j in todo}
        for f in as_completed(futs):
            r = f.result()
            out[(r[0], r[1])] = r
            with open(part, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(r, default=str) + "\n")
            print("done", r[0], "lattice" if r[1] else "analytic", f"{r[2]:.0f} s", flush=True)
    rows = []
    for n in names:
        a, b = out[(n, False)], out[(n, True)]
        rows.append(f"\n== {n}: run {a[2]:.0f} s -> {b[2]:.0f} s ({b[2] - a[2]:+.0f} s); positions_table {a[3]['n']} calls "
                    f"{a[3]['t']:.1f} s -> {b[3]['t']:.1f} s; verdict {a[4]} -> {b[4]}; counts {a[5]} -> {b[5]}")
        for sid in a[7]:
            x, y = a[7][sid], b[7].get(sid, {})
            if x["pos"] > 0:
                rows.append(f"   {sid}: positions {x['pos']:.0f} -> {y.get('pos', 0):.0f} ({100 * (y.get('pos', 0) / x['pos'] - 1):+.1f} %), "
                            f"time {x['tf']:.5f} -> {y.get('tf', 0):.5f} ({100 * (y.get('tf', 0) / max(x['tf'], 1e-12) - 1):+.1f} %), "
                            f"energy {x['ef']:.4f} -> {y.get('ef', 0):.4f}, status {x['status']} -> {y.get('status')}")
        for cid in sorted(set(a[6]) | set(b[6])):
            sa, sb = a[6].get(cid), b[6].get(cid)
            if sa is None or sb is None or sa[0] != sb[0]:
                rows.append(f"   state change {cid}: {sa} -> {sb}")
    txt = "\n".join(rows)
    print(txt)
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "b1_result.txt"), "w", encoding="utf-8").write(txt)


if __name__ == "__main__":
    main()
