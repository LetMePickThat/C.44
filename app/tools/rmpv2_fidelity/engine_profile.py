"""Profile the RMPv2 engine on a work file whose plan is cached: python prof_engine.py <app dir> <work file> <t_end>"""
import cProfile
import os
import pstats
import sys
import time


def main():
    app, wf, t_end = sys.argv[1], sys.argv[2], float(sys.argv[3])
    sys.path.insert(0, app)
    os.chdir(app)
    from sim import radar_run as rr
    from radar.loop.engine import Engine, tables_cache_path
    t0 = time.time()
    setup = rr.prepare(wf)
    t1 = time.time()
    eng = Engine(setup.inputs, setup.mission, seed=setup.seed, tables_path=tables_cache_path(setup.plan_cache))
    t2 = time.time()
    pr = cProfile.Profile()
    pr.enable()
    tot = eng.run_to(t_end, 1.0)
    pr.disable()
    t3 = time.time()
    n_l, n_e, n_d = len(tot.looks), len(tot.echoes), len(tot.detections)
    print(f"prepare {t1 - t0:.1f} s, engine init {t2 - t1:.1f} s, run {t3 - t2:.1f} s for {t_end:g} s of scenario "
          f"-> x{t_end / max(t3 - t2, 1e-9):.3f} real time; looks {n_l} ({n_l / t_end:.0f}/s), echoes {n_e}, "
          f"detections {n_d}; {1e6 * (t3 - t2) / max(n_l, 1):.0f} us per look")
    st = pstats.Stats(pr)
    st.sort_stats("cumulative").print_stats(25)
    st.sort_stats("tottime").print_stats(20)


if __name__ == "__main__":
    main()
