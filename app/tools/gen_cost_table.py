"""Builds core/estimate/cost_table.json, the table behind the fast cost estimate (core/estimate/cost_estimate.py).
Run from anywhere: python tools/gen_cost_table.py"""
import os, sys, json, itertools, dataclasses
from multiprocessing import Pool
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_OUT = os.environ.get("RADAR_COST_TABLE") or os.path.join(_ROOT, "core", "estimate", "cost_table.json")   # (N4: elsewhere)
sys.path.insert(0, _ROOT)
from core.plan import optimizer as mo  # noqa: E402
from core.rf import radar_model as rm  # noqa: E402
from core.infra import params  # noqa: E402
from core.infra.params import P  # noqa: E402
PPK = rm.BAND_S.p_pk_total_w; F = P.get("tool.cost_table.freq_ghz"); ELEC = P.get("power.face_elec_mw")
# Grid in radar_system.toml [tool.cost_table]: dense enough that interpolation between rows stays within the
# E ~ R^4 law's comfort zone (the old 7000 -> 10000 gap made an 8000 km request look unreachable at every scan
# angle); 70 deg added because linear interpolation under-caught the scan-loss curvature (power 3) near the limit.
RS = P.get("tool.cost_table.range_km")
RCS = P.get("tool.cost_table.rcs_m2")
VS = P.get("tool.cost_table.v_mps")
TH = P.get("tool.cost_table.theta_deg")
def one(args):
    """Cheapest waveform of the optimiser's search space (default 2 m resolution -> 75 MHz) reaching R."""
    R, rcs, v, th = args
    tgt = rm.Target("x", rcs, 1, v)
    best = None; rmax = 0; e_rmax = None
    for w in mo.candidate_waveforms({"range_km": R}):
        try:
            r = rm.solve(w, F, th, tgt, ELEC).range_km
        except ValueError:
            continue
        n, tau = w.n, w.tau_s
        # electrical energy per position (step 1.3), pulse shortened to just reach R (step 3.1, C)
        if r > rmax:
            rmax, e_rmax = r, float(rm.search_position_costs(w)[0])   # longest-reach waveform, full pulse
        if r < R: continue
        e = float(rm.search_position_costs(w, (R / r) ** 4)[0])
        if best is None or e < best[0]:
            best = (e, w.integration[0], n, tau * 1e6, w.pri_s * 1e3, mo.tx_label(dataclasses.asdict(w)))
    return [args, best, rmax, e_rmax]
if __name__ == "__main__":
    jobs = list(itertools.product(RS, RCS, VS, TH))
    import time
    t0, out, step = time.perf_counter(), [], max(1, len(jobs) // 20)
    with Pool() as p:                                  # step counter (user rule, 12 November 2026)
        for i, x in enumerate(p.imap(one, jobs, chunksize=8), 1):
            out.append(x)
            if i % step == 0 or i == len(jobs):
                print(f"[{i}/{len(jobs)} cells | {(time.perf_counter() - t0) / 60:.1f} min]", flush=True)
    tab, reach = {}, {}
    for (R, rcs, v, th), best, rmax, e_rmax in out:
        key = f"{R}|{rcs}|{v}|{th}"
        tab[key] = None if best is None else [best[0], best[1], best[2], round(best[3], 1), round(best[4], 2), best[5]]
        reach[key] = [round(rmax, 1), e_rmax]     # max range of the cell (full power) and that waveform's energy (J)
    json.dump({"R": RS, "RCS": RCS, "V": VS, "TH": TH, "ppk": PPK, "pavg": rm.face_elec_avail_w(ELEC), "t": tab,
               "reach": reach, "params_fingerprint": params.fingerprint(P), "rx_sll_db": rm.RX_SLL_DEFAULT_DB},
              open(_OUT, "w"))
    print(len(tab), sum(1 for x in tab.values() if x is None), "infeasible")
