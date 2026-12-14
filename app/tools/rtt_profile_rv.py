"""RTT-1a, task 1: where the truth stream spends its time with many guided RVs. cProfile of LiveSim run to the end on
a scenario (default TEST_MOON_MASS_RAID), the top functions by own time and by cumulative time.
Run from app/:  python tools/rtt_profile_rv.py [SCENARIO_NAME]"""
import cProfile
import os
import pstats
import sys
import time

APP = os.getcwd()
sys.path.insert(0, APP)

from sim import document  # noqa: E402
from truth import propagate  # noqa: E402

T0 = time.perf_counter()
N = [0]


def step(msg):
    N[0] += 1
    print(f"[step {N[0]:3d} | {time.perf_counter() - T0:7.1f} s] {msg}", flush=True)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "TEST_MOON_MASS_RAID"
    step(f"load {name}")
    sc = document.load(os.path.join(APP, "scenarios", name + ".json")).scenario
    step("warm-up run (numba kernels compiled, not profiled)")
    propagate.LiveSim(sc).run()
    step("profiled run")
    pr = cProfile.Profile()
    pr.enable()
    propagate.LiveSim(sc).run()
    pr.disable()
    st = pstats.Stats(pr)
    step("top 25 by own time")
    st.sort_stats("tottime").print_stats(25)
    step("top 25 by cumulative time")
    st.sort_stats("cumulative").print_stats(25)
    step("done")


if __name__ == "__main__":
    main()
