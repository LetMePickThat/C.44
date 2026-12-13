"""Energy buffer of the S TRM: 25 J (longest pulse 2.0 ms) against 50 J (4.0 ms) on one far volume.

User, 12 December 2026: is a larger buffer worth it for very long range search? One exact calculation per value on
far_ship.json (ship 800 m2 at 8000 km, RR 120 s, 50 x 30 deg), every other parameter as in radar_system.toml (the
script checks the model is the optimistic set, V6.57.1 or later). Run from app/:

    python tools/buffer_compare/run_compare.py

Writes tools/buffer_compare/out/: p25.toml / p50.toml (the two parameter files), out25.txt / out50.txt (the
optimiser's report), r25.json / r50.json (the results), progress.txt (step, elapsed, stage). Scratch study, not a
reference case.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "out")
KEY = "e_buf_trm_j         = { value = 25.0,"


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(APP, "radar_system.toml"), encoding="utf-8") as fh:
        src = fh.read()
    if src.count(KEY) != 1:
        sys.exit("radar_system.toml: the S buffer is not 25 J (the optimistic set, model V6.57.1): pull first")
    t0 = time.time()
    values = (25, 50)
    for i, v in enumerate(values, 1):
        par = os.path.join(OUT, f"p{v}.toml")
        with open(par, "w", encoding="utf-8") as fh:
            fh.write(src.replace(KEY, f"e_buf_trm_j         = {{ value = {v:.1f},"))
        line = f"step {i}/{len(values)}: S buffer {v} J, started at {time.time() - t0:.0f} s"
        print(line, flush=True)
        with open(os.path.join(OUT, "progress.txt"), "w", encoding="utf-8") as fh:
            fh.write(line + "\n")
        env = dict(os.environ, RADAR_PARAMS=par)
        with open(os.path.join(OUT, f"out{v}.txt"), "w", encoding="utf-8") as fh:
            rc = subprocess.call([sys.executable, "-m", "radar.plan.optimizer", os.path.join(HERE, "far_ship.json"),
                                  os.path.join(OUT, f"r{v}.json")], cwd=APP, env=env, stdout=fh,
                                 stderr=subprocess.STDOUT)
        print(f"  done (exit {rc}), elapsed {(time.time() - t0) / 60:.1f} min", flush=True)
    with open(os.path.join(OUT, "progress.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"finished, {(time.time() - t0) / 60:.1f} min\n")


if __name__ == "__main__":
    main()
