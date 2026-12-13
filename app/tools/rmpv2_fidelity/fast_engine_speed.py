"""RMPv2 R1 g-4 (spec section 9): speed of the fast engine against the Python engine on a work file, headless (1 s
steps) and played (0.05 s steps), with the counts of both (looks, echoes, detections, false alarms).
    python tools/rmpv2_fidelity/fast_engine_speed.py "scenarios/TEST_MOON_KKV_ATTACK.json" 300
Needs the plan cache of the work file (the rebuild otherwise: long). x = scenario time / wall time. Each run has its
own oracle (one RCS generator per oracle): played and headless of the fast engine must then give the same counts."""
import os
import sys
import time


def main(argv):
    sys.path.insert(0, ".")
    from sim import radar_run as rr
    from radar.loop.engine import Engine, PLAY_STEP_S, tables_cache_path
    from radar.loop.fastengine import FastEngine
    path = argv[0] if argv else "scenarios/TEST_MOON_KKV_ATTACK.json"
    T = float(argv[1]) if len(argv) > 1 else 300.0
    setup = rr.prepare(path)
    T = min(T, setup.duration_s)
    tp = tables_cache_path(setup.plan_cache)
    FastEngine(setup.inputs, setup.mission, seed=1, tables_path=tp).advance(1.0)     # (the kernel compiled)
    rows = []
    for name, cls in (("python", Engine), ("fast", FastEngine)):
        for mode, step in (("headless", 1.0), ("played", PLAY_STEP_S)):
            if name == "python" and mode == "played" and T > 60.0:
                continue                                                              # (long: headless is enough)
            setup = rr.prepare(path)                 # (a new oracle: its RCS generator is not shared between runs)
            eng = cls(setup.inputs, setup.mission, seed=1, tables_path=tp)
            t0 = time.perf_counter()
            r = eng.run_to(T, step)
            dt = time.perf_counter() - t0
            n_lk = r.n_looks if hasattr(r, "n_looks") else len(r.looks)
            fa = sum(d.echo_index < 0 for d in r.detections)
            rows.append((name, mode, dt, T / dt, n_lk, len(r.echoes), len(r.detections) - fa, fa))
            print(f"{name:6s} {mode:8s} {dt:8.2f} s  x{T / dt:7.1f}  looks {n_lk}  echoes {len(r.echoes)}  "
                  f"detections {len(r.detections) - fa}  false alarms {fa}", flush=True)
    print(f"scenario {T:g} s of {os.path.basename(path)}; target x100 required, x150 aimed (N4)")


if __name__ == "__main__":
    main(sys.argv[1:])
