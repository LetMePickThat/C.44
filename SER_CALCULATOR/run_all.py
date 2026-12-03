#!/usr/bin/env python3
"""RUN_ALL -- the whole RCS pipeline for the models of models.names, recomputing only what changed, then its images, model by model.

For each model and each stage (S0 mesh check, S2 SBR, S3 edges when present), the stage is run when its
output is missing or its stamp (sha256 of the OBJ, sha256 of the parameter values, tool version: ser.stamp) differs
from the current one, and then every later stage of that model is run too. The images of every stage run (az / el
maps s1_maps.py, polar cuts s1_cuts.py and RCS bubbles s1_view.py --no-window, all in one step: render_all.py) are
made right after that model's stages, before the next model starts (user, 1 Dec 2026: a finished model can be studied during the run).

Progress (user, 2 Dec 2026): every step weighs its expected duration (the last one measured for that model, stage and
bands in out/_common/stage_times.json, else the rate of the other models scaled by the area and the ray density), and
the step running is followed live (its own 'step j/N' lines: S0 sub-steps, S2 / S3 GPU chunks, images): run_all
writes 'progress' lines (fraction done, the fraction at the end of the current sub-step, the rate, time left) to
out/_common/progress_run_all.txt, from which the GUI moves its bar every second. The images of a model (maps, cuts,
bubbles of every stage) are one step (render_all.py, one process).

One run at a time (2 Dec 2026): run_all holds a lock on out/_common/run_all.lock (released by the system when the
process ends, even killed); a second run_all (another GUI, a terminal) stops at once with a message. Two runs had
written the same progress file: the images of FR, finished, had put the bar of the F-117A run at 100 %.

Adding a model: put <name>.obj in models.dir and add <name> to models.names in ser_params.toml, then run this.
Changing a model or a parameter: run this; only the stale results are recomputed.

S1 (single bounce PO) is skipped (user, 2 Dec 2026): S2 does the first bounce again by itself and keeps it apart
(Sb_<band>[:, :, 0]), S3 is built on S2 only; S1 is a diagnosis / validation stage, run with --with-s1 or s1_po.py.

  python run_all.py [model ...] [--force] [--images] [--with-s1]
      --force   recompute every stage of the models named (all by default)
      --images  also redraw the images of the stages not recomputed
      --plan    only print what would be computed
      --until SX  stop after stage SX (S0, S1, S2, S3)
      --with-s1   also compute S1 (diagnosis, validation_cylinder.py); not needed by S2 / S3
      --bands S,Ku  compute only these bands (default every band of frequencies.bands); the others already computed are kept
      --only S2,S3  recompute only these stages (S0, S1, S2, S3) of the models named, whatever their state, without
                    the earlier ones (user, 3 Dec 2026: GUI Recompute selected models and its list of stages); an
                    earlier stage out of date is NOT redone, the stages named are built on its stored result
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ser.params import load                       # noqa: E402
from ser.progress import Progress                 # noqa: E402
from ser.stamp import band_state, current, of_npz  # noqa: E402
from ser.stages import take_bands                 # noqa: E402
from ser.materials import assign_path             # noqa: E402
from ser.stages import name as stage_name         # noqa: E402

STAGES = [("S0", "s0_mesh_check.py", "{m}/S0/{m}_mesh.npz"),          # layout: ser/outpaths.py
          ("S1", "s1_po.py", "{m}/S1/{m}_S1.npz"),
          ("S2", "s2_sbr.py", "{m}/S2/{m}_S2.npz"),
          ("S3", "s3_edges.py", "{m}/S3/{m}_S3.npz")]
IMAGE_STAGES = ("S1", "S2", "S3")


def stale(P, out: str, m: str, rel: str, st: str, band: str = "") -> bool:
    """A stage file of a model is to be computed: missing or another stamp; S1..S3 per band (ser.stamp.band_state)."""
    path = os.path.join(out, rel.format(m=m))
    if st == "S0" or not band:
        if not os.path.exists(path):
            return True
        with np.load(path) as z:
            if st == "S0" and "tri_face" not in z.files and os.path.exists(assign_path(P, m)):
                return True                          # materials need the face index of the newer mesh check
            return of_npz(z) != current(P, m, st)
    return band_state(P, m, st, path, band) != "ok"


# the bands of the records made before the 2-18 GHz sub-bands (user, 2 Dec 2026): (lo, hi GHz, rays per lambda)
LEGACY_BANDS = {"S": (2.6, 2.93, 20.0), "Ku": (13.5, 14.5, 10.0)}


def one_weight(P, b: str) -> float:
    """Cost of one band now: rays per direction ~ (rays_per_lambda * f_top)^2, the ray grid being set at the top of
    the band (as the edge pieces and their pairs), times the number of frequencies."""
    rpl, bd = P.get("physics.rays_per_lambda"), P.bands()
    return (float(rpl[b]) * bd[b][1]) ** 2 * int(P.get("frequencies.n_points_per_band"))


def rec_weight(rec: dict, b: str, P) -> float:
    """The cost weight a record measured band b with: its own band_w, else the band of that name before the
    sub-bands (LEGACY_BANDS, 11 frequencies), else the current weight."""
    bw = rec.get("band_w") or {}
    if b in bw:
        return float(bw[b])
    if b in LEGACY_BANDS:
        lo, hi, r = LEGACY_BANDS[b]
        return (r * hi) ** 2 * 11
    return one_weight(P, b)


def band_weight(P, bands) -> float:
    """Relative cost of computing these bands now (first band = 1)."""
    bd = list(P.bands())
    ref = one_weight(P, bd[0])
    return sum(one_weight(P, b) for b in bands) / ref if bands else 1.0


def model_area(out: str, m: str) -> float:
    """Surface of the repaired mesh (m2), 0 when the mesh check has not been run."""
    try:
        from ser import outpaths as OP
        with np.load(OP.mesh(out, m)) as z:
            V, T = z["V"], z["T"]
        return float(0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1).sum())
    except Exception:
        return 0.0


DEFAULT_S = {"S0": 5.0, "S1": 120.0, "S2": 300.0, "S3": 60.0, "images": 30.0}   # no record at all yet


def estimate(P, out: str, times: dict, m: str, st: str, bands, step: float = None) -> float:
    """Expected wall time (s) of a step (_estimate), scaled by the number of directions when the model's angular step
    (step, else its current one: ser.stamp.model_grid) differs from the one of the record (user, 2 Dec 2026)."""
    from ser.stamp import model_grid
    from ser.frame import n_directions
    t = _estimate(P, out, times, m, st, bands)
    if st in ("S1", "S2", "S3"):
        now = float(step) if step else model_grid(P, m)
        was = float((times.get(m, {}).get(st) or {}).get("grid_deg") or P.get("angles.grid_deg"))
        if abs(now - was) > 1e-9:
            t *= n_directions(P, now) / n_directions(P, was)
    return t


def _estimate(P, out: str, times: dict, m: str, st: str, bands) -> float:
    """Expected wall time (s) of a step: the last measured one of this model and stage, scaled to these bands; else
    the median rate of the other models (s per m2 and band weight; images: per stage rendered); else DEFAULT_S. A
    record made before a change of the model is still the best guess: the bar only needs the proportions."""
    unit = (lambda b: max(len(b), 1)) if st == "images" else (lambda b: band_weight(P, b))
    if st == "S0":
        unit = lambda b: 1.0
    rec = times.get(m, {}).get(st)
    same_def = lambda r: all(abs(rec_weight(r, b, P) - one_weight(P, b)) <= 1e-6 * one_weight(P, b) for b in bands)
    if rec and rec.get("s") and sorted(rec.get("bands") or []) == sorted(bands) and (st == "images" or same_def(rec)):
        return max(float(rec["s"]), 0.5)                 # the same step measured
    if rec and rec.get("band_s"):                      # fixed cost + time per band, measured from the GPU chunks
        bs = rec["band_s"]                             # a band measured with another definition: scaled by weight
        rate = [float(bs[b]) / rec_weight(rec, b, P) for b in bs]
        mean_rate = sum(rate) / len(rate)
        per = lambda b: (float(bs[b]) * one_weight(P, b) / rec_weight(rec, b, P)) if b in bs else mean_rate * one_weight(P, b)
        return max(float(rec.get("overhead_s", 0.0)) + sum(per(b) for b in bands), 0.5)
    if rec and rec.get("s"):
        return max(float(rec["s"]) * unit(bands) / unit(rec.get("bands") or []), 0.5)
    rates = []
    for mm, d in times.items():
        r, a = d.get(st), model_area(out, mm) if st not in ("S0", "images") else 1.0
        if r and r.get("s") and a > 0:
            rates.append(float(r["s"]) / (unit(r.get("bands") or []) * a))
    a = model_area(out, m) if st not in ("S0", "images") else 1.0
    if rates and a > 0:
        return max(float(np.median(rates)) * unit(bands) * a, 0.5)
    return DEFAULT_S.get(st, 60.0) * unit(bands)


class Tracker:
    """Fraction of a run_all done, by the expected durations of its steps, followed live inside the running step."""

    def __init__(self, path: str, est: list):
        self.path, self.est, self.k, self.t0 = path, list(est), -1, time.time()
        self.done_actual = self.done_est = 0.0

    def start(self, k: int, label: str):
        self.k, self.label, self.ts, self.sub, self.cap, self.rate, self.what = k, label, time.time(), 0.0, 0.0, 0.0, ""
        self.t_sub, self.marks = self.ts, []
        self.write()

    def child_line(self, line: str):
        """A 'step j/N  t s  what' line of the step running: sub-step j started."""
        import re
        mo = re.match(r"step (\d+)/(\d+)\s+[\d.]+ s\s+(.*)", line)
        if not mo:
            return
        j, n = int(mo.group(1)), max(int(mo.group(2)), 1)
        now = time.time()
        new_sub = min((j - 1) / n, 1.0)
        dt = now - getattr(self, "t_sub", self.ts)
        if new_sub > self.sub and dt > 0:              # rate of the step: share of the step per second, measured
            self.rate = (new_sub - self.sub) / dt
        self.sub, self.cap, self.t_sub, self.what = new_sub, min(j / n, 1.0), now, mo.group(3).strip()
        cb = re.search(r"\s(\S+): chunk \d+/\d+$", self.what)
        self.marks.append((now, cb.group(1) if cb else None))
        self.write()

    def split(self) -> dict:
        """Of the step just finished: the time of each band (its GPU chunks, 'name band: chunk j/n' lines) and the
        fixed rest (start, scene, compilation, report): lets an estimate change bands (user, 2 Dec 2026: on the
        25 cm cylinder the fixed part was 8-11 s of 11-15 s in S)."""
        end = time.time()
        band_s = {}
        for i, (t, b) in enumerate(self.marks):
            if b:
                nxt = self.marks[i + 1][0] if i + 1 < len(self.marks) else end
                band_s[b] = band_s.get(b, 0.0) + nxt - t
        if not band_s:
            return {}
        return dict(band_s={b: round(v, 2) for b, v in band_s.items()},
                    overhead_s=round(max(end - self.ts - sum(band_s.values()), 0.0), 2))

    def finish(self, est_new_rest=None):
        self.done_actual += time.time() - self.ts
        self.write_frac_end()
        self.done_est += self.est[self.k]
        if est_new_rest is not None:                   # better estimates of the later steps (after a mesh check)
            self.est[self.k + 1:] = est_new_rest

    def write_frac_end(self):
        self.sub = self.cap = 1.0
        self.rate = 0.0
        self.write()

    def write(self):
        tot = sum(self.est) or 1.0
        e = self.est[self.k]
        frac = (self.done_est + e * self.sub) / tot
        cap = (self.done_est + e * self.cap) / tot
        rate = e * self.rate / tot
        el = time.time() - self.t0
        # time left: the later steps at their estimate times the speed seen so far, the current one at its own rate
        speed = min(max(self.done_actual / self.done_est, 0.2), 5.0) if self.done_est > 0 else 1.0
        cur_left = (1.0 - self.sub) / self.rate if self.rate > 0 else e * (1.0 - self.sub) * speed
        left = cur_left + speed * sum(self.est[self.k + 1:])
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(f"progress {frac:.5f} cap {cap:.5f} rate {rate:.4e} t {time.time():.2f} el {el:.0f} "
                     f"left {left:.0f} | {self.label}" + (f" -- {self.what}" if self.what else "") + "\n")


def run(cmd, pr: Progress, label: str, tr: Tracker, k: int) -> float:
    pr.step(label)
    tr.start(k, label)
    t0 = time.perf_counter()
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    p = subprocess.Popen([sys.executable, "-u"] + cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", env=env)
    tail = []
    for line in p.stdout:                             # the step's own progress lines, live
        tail = (tail + [line])[-200:]
        if line.startswith("step "):
            tr.child_line(line)
    p.wait()
    if p.returncode:
        sys.stderr.write("".join(tail)[-8000:])
        raise SystemExit(f"{label}: failed (exit {p.returncode})")
    dt = time.perf_counter() - t0
    pr.note(f"{label}: {dt:.1f} s")
    return dt


def lock(out: str):
    """Exclusive lock of out/_common/run_all.lock for the life of this process (None if another run holds it); the
    system releases it when the process ends, however it ends."""
    os.makedirs(os.path.join(out, "_common"), exist_ok=True)
    fh = open(os.path.join(out, "_common", "run_all.lock"), "a+")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.seek(0)
    fh.truncate()
    fh.write(f"pid {os.getpid()} since {time.strftime('%Y-%m-%d %H:%M:%S')}: {' '.join(sys.argv[1:])}\n")
    fh.flush()
    return fh


def main(argv):
    force, images = "--force" in argv, "--images" in argv
    P = load()
    bands = list(P.bands())
    if "--bands" in argv:                            # compute S, Ku or both (user, 1 Dec 2026)
        i = argv.index("--bands")
        bands, rest = take_bands(P, argv[i:])
        argv = argv[:i] + rest
    names_arg = [a for i, a in enumerate(argv) if not a.startswith("--") and not (i and argv[i - 1] in ("--until", "--only"))]
    names = names_arg or list(P.get("models.names"))
    unknown = [n for n in names if n not in P.get("models.names")]
    if unknown:
        raise SystemExit(f"not in models.names of {P.path}: {', '.join(unknown)}")
    out = P.path_of("tool.out_dir")
    only_arg = argv[argv.index("--only") + 1].split(",") if "--only" in argv else []
    stages = [s for s in STAGES if os.path.exists(os.path.join(HERE, s[1]))
              and (s[0] != "S1" or "--with-s1" in argv or "S1" in only_arg)]   # S1 skipped by default (user, 2 Dec 2026)
    if "--until" in argv:
        last = argv[argv.index("--until") + 1]
        if last not in [s[0] for s in stages]:
            raise SystemExit(f"--until must be one of {', '.join(s[0] for s in stages)}")
        stages = stages[:[s[0] for s in stages].index(last) + 1]
    only = None
    if "--only" in argv:                             # recompute these stages only (user, 3 Dec 2026)
        only = only_arg
        bad = [s_ for s_ in only if s_ not in [s[0] for s in stages]]
        if bad:
            raise SystemExit(f"--only: {', '.join(bad)} not among {', '.join(s[0] for s in stages)}")
    # plan: per model, the stages to run and, for S1..S3, the bands each must compute (a band is recomputed from the
    # first stage where it is missing or stale, and in every later stage; a new mesh check redoes every band)
    plan = {}
    for m in names:
        todo, s0_new = [], force
        after = {b: force for b in bands}
        for st, _, rel in stages:
            if st == "S0":
                s0_new = s0_new or stale(P, out, m, rel, st)
                if s0_new:
                    todo.append((st, []))
                    after = {b: True for b in bands}
                continue
            run_b = []
            for b in bands:
                after[b] = after[b] or stale(P, out, m, rel, st, b)
                if after[b]:
                    run_b.append(b)
            if run_b:
                todo.append((st, run_b))
        if only is not None:                         # the stages named, forced, nothing before them
            todo = [(st, [] if st == "S0" else list(bands)) for st, _, _ in stages if st in only]
        plan[m] = todo
    imgs = {m: [st for st in IMAGE_STAGES if (any(t[0] == st for t in plan[m]) or images) and any(s[0] == st for s in stages)]
            for m in names}

    def what(m):
        return ", ".join(stage_name(st) + (f" ({'/'.join(b)})" if b else "") for st, b in plan[m]) or "nothing (up to date)"
    if "--plan" in argv:
        for m in names:
            print(f"{m}: compute {what(m)}; images {', '.join(map(stage_name, imgs[m])) or 'none'}")
        return
    held = lock(out)                                 # one run at a time (GPU, results, progress file)
    if held is None:
        raise SystemExit("another run_all is already running (out/_common/run_all.lock: another GUI or a terminal); "
                         "wait for its end or stop it, then start again")
    from ser import stage_times
    # the steps in order: per model its stages, then ONE step for all its images (user, 2 Dec 2026); one model after
    # the other (user, 1 Dec 2026): a finished model can be studied while the next ones are computed
    steps = []
    for m in names:
        steps += [(m, st, bs) for st, bs in plan[m]]
        if imgs[m]:
            steps.append((m, "images", imgs[m]))
    times = stage_times.read(out)
    est = lambda: [estimate(P, out, times, m, st, bs) for m, st, bs in steps]
    path = os.path.join(out, "_common", "progress_run_all.txt")
    pr = Progress(max(len(steps), 1), path)
    tr = Tracker(path, est())
    for m in names:
        pr.note(f"{m}: to compute {what(m)}")
    scripts = {st: sc for st, sc, _ in stages}
    for k, (m, st, bs) in enumerate(steps):
        if st == "images":
            label = f"{m}: images ({', '.join(map(stage_name, bs))})"
            dt = run(["render_all.py", m, "--stages", ",".join(bs)], pr, label, tr, k)
            stage_times.record(out, m, "images", dt, bs)
        else:
            dt = run(([scripts[st]] + (["--bands", ",".join(bs)] if bs else []) + [m]), pr,
                     f"{m}: {stage_name(st)}" + (f" ({'/'.join(bs)})" if bs else ""), tr, k)
            from ser.stamp import model_grid
            stage_times.record(out, m, st, dt, bs, grid_deg=model_grid(P, m),
                               band_w={b: one_weight(P, b) for b in bs},          # the band definitions measured   # step: estimates at another step
                               **tr.split())   # shown in the GUI table (user, 2 Dec 2026)
        times = stage_times.read(out)
        tr.finish(est()[k + 1:] if st == "S0" else None)    # a new mesh: its area gives better estimates
    pr.done()


if __name__ == "__main__":
    main(sys.argv[1:])
