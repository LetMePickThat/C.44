"""Probe of the Player's engine process (RT-PERF, user 15 December 2026): a scenario played at xN without the GUI, the
real-time model's live updates timed, the engine's waits and the threads sampled from inside the engine process.

    python tools/rt_play_probe.py scenarios/TEST_MOON_BASIC.json [--speed 10] [--play 40] [--out probe_dir]
                                  [--seek] [--thread] [--timers [--time module:function ...]] [--capture module:function] [--set key=value ...]

The scenario is copied into the output folder first (the Player's caches are written beside the work file, never
beside the mission). --thread: the live updates computed in a thread of the engine process (tool.display.rt.
update_worker "thread" for this run only) so that the sampler and the timers see them; --timers: wall time per call of
the functions listed in TIMED (in every thread); --capture radar.plan.optimizer:_surface_columns: the arguments of the
first calls of that function during the play pickled to capture_<n>.pkl (to profile it alone, offline: cProfile sees
every thread since Python 3.12, so it cannot profile one function inside the engine process); --set
tool.display.rt.sky_background=false: a parameter's value for this run only (JSON value, else the text). Output (in --out): report.txt (the updates, the pace, the timers, the
threads' CPU and their most frequent frames) and the step counter on the console.
"""
import argparse
import collections
import json
import os
import queue
import shutil
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# (module, function or Class.method) timed with --timers
TIMED = [("radar.rt.play", "LiveComputer.compute"), ("radar.rt.mission", "LiveMission.update"),
         ("radar.rt.livesky", "volume_sky"), ("radar.plan.optimizer", "_environment_surfaces"),
         ("radar.rf.sky", "summarise"), ("radar.rt.surface", "_columns"), ("radar.rt.allocate", "live_plan"),
         ("radar.rt.play", "engine_plan"), ("radar.loop.fastengine", "prepare_update"),
         ("radar.plan.redundancy", "relief")]


# module-level state a captured function reads (restored before the offline call): the detection laws' registry
STATE = ("_LAW_LIST",)


def _sig(frame, n=7):
    out = []
    f = frame
    while f is not None and len(out) < n:
        fn = f.f_code.co_filename.replace("\\", "/")
        if "/app/" in fn or "threading" in fn:
            out.append(f"{fn.rsplit('/', 2)[-2]}/{os.path.basename(fn)}:{f.f_code.co_name}:{f.f_lineno}")
        f = f.f_back
    return " <- ".join(out) or "(no app frame)"


def engine_entry(out_dir, thread_updates, timers, capture, sets, *args):
    """The engine process (ui/common/radar_process.main_entry) with the sampler and the timers."""
    import importlib
    import psutil
    sets = dict(sets)
    if thread_updates:
        sets["tool.display.rt.update_worker"] = "thread"
    if sets:
        from infra import params as pm
        real_get = pm.P.get

        def get(key, *a, **k):
            return sets[key] if key in sets else real_get(key, *a, **k)
        pm.P.get = get
    tm = collections.defaultdict(lambda: [0, 0.0])
    tm_lock = threading.Lock()
    if timers:
        extra = [tuple(t.split(":", 1)) for t in (timers if isinstance(timers, list) else [])]
        for mod, name in TIMED + extra:
            m = importlib.import_module(mod)
            obj, attr = (getattr(m, name.split(".")[0]), name.split(".")[1]) if "." in name else (m, name)
            fn = getattr(obj, attr)

            def wrap(fn=fn, key=f"{mod.rsplit('.', 1)[-1]}.{name}"):
                def w(*a, **k):
                    t0 = time.perf_counter()
                    try:
                        return fn(*a, **k)
                    finally:
                        with tm_lock:
                            r = tm[key]
                            r[0] += 1
                            r[1] += time.perf_counter() - t0
                return w
            setattr(obj, attr, wrap())
    if capture:
        import pickle
        mod, fname = capture.split(":")
        m = importlib.import_module(mod)
        owner, attr = (getattr(m, fname.split(".")[0]), fname.split(".")[1]) if "." in fname else (m, fname)
        fn0 = getattr(owner, attr)
        n_cap = [0]
        cap_lock = threading.Lock()

        def captured(*a, **k):
            with cap_lock:
                take = bool(go[0]) and n_cap[0] < 3
                if take:
                    n_cap[0] += 1
                    i = n_cap[0]
            if take:
                try:
                    with open(os.path.join(out_dir, f"capture_{i}.pkl"), "wb") as fh:
                        state = {n: list(getattr(m, n)) for n in STATE if hasattr(m, n)}   # (process state read)
                        args = a
                        if owner is not m:            # (a method: its arguments without self, and self's cfg)
                            state["self_cfg"] = getattr(a[0], "cfg", None)
                            args = a[1:]
                        pickle.dump((mod, fname, args, k, state), fh, protocol=pickle.HIGHEST_PROTOCOL)
                except Exception as exc:  # noqa: BLE001 -- not picklable: said, the play goes on
                    print(f"capture failed: {exc}", flush=True)
            return fn0(*a, **k)
        setattr(owner, attr, captured)
    from ui.common import radar_process
    proc = psutil.Process()
    counts = collections.defaultdict(collections.Counter)
    go, cpu0, stop, me = [0.0], {}, threading.Event(), [None]
    go_file = os.path.join(out_dir, "go")

    def dump():
        natives = {t.native_id: t.name for t in threading.enumerate()}
        lines = [f"sampled play: {time.time() - go[0] if go[0] else 0.0:.1f} s wall, process CPU "
                 f"{sum(proc.cpu_times()[:2]):.1f} s since its start"]
        with tm_lock:
            for k, (n, t) in sorted(tm.items(), key=lambda x: -x[1][1]):
                lines.append(f"timer {k:36s} calls {n:6d}  total {t:8.2f} s  mean {1e3 * t / max(n, 1):9.1f} ms")
        busy = []
        for t in proc.threads():
            c = t.user_time + t.system_time - cpu0.get(t.id, 0.0)
            if c > 0.05:
                busy.append((c, natives.get(t.id, "(native)")))
        lines.append(f"threads with CPU during the play: {len(busy)}, total {sum(c for c, _ in busy):.1f} s")
        for c, name in sorted(busy, reverse=True)[:12]:
            lines.append(f"  {name:28s} {c:7.1f} s")
        for name, c in list(counts.items()):
            tot = sum(c.values())
            lines.append(f"\n== {name}: {tot} samples")
            for sig, k in c.most_common(8):
                lines.append(f"  {100 * k / tot:5.1f} %  {sig}")
        with open(os.path.join(out_dir, "engine.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


    def sampler():
        me[0] = threading.get_ident()
        last = time.time()
        while not stop.is_set():
            if not go[0]:
                if os.path.exists(go_file):
                    go[0] = time.time()
                    for t in proc.threads():
                        cpu0[t.id] = t.user_time + t.system_time
                    with tm_lock:
                        tm.clear()                   # (the preparation's calls left out)
                else:
                    time.sleep(0.05)
                    continue
            names = {t.ident: t.name for t in threading.enumerate()}
            for ident, fr in sys._current_frames().items():
                if ident != me[0]:
                    counts[names.get(ident, str(ident))][_sig(fr)] += 1
            if time.time() - last > 2.0:
                try:
                    dump()
                except Exception:  # noqa: BLE001 -- a dump during a change: the next one
                    pass
                last = time.time()
            time.sleep(0.01)
    threading.Thread(target=sampler, name="probe-sampler", daemon=True).start()
    try:
        radar_process.main_entry(*args)
    finally:
        stop.set()
        dump()


def _sets(items) -> dict:
    out = {}
    for it in items:
        k, v = it.split("=", 1)
        try:
            out[k.strip()] = json.loads(v)
        except ValueError:
            out[k.strip()] = v
    return out


def main(argv) -> int:
    import multiprocessing as mp
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("--speed", type=float, default=10.0)
    ap.add_argument("--play", type=float, default=40.0, help="wall seconds of play")
    ap.add_argument("--out", default=os.path.join(ROOT, "cache", "rt_play_probe"))
    ap.add_argument("--thread", action="store_true")
    ap.add_argument("--timers", action="store_true")
    ap.add_argument("--set", action="append", default=[], help="key=value for this run only")
    ap.add_argument("--time", action="append", default=[], help="module:function (or Class.method) timed too")
    ap.add_argument("--capture", default="", help="module:function whose first calls' arguments are pickled")
    ap.add_argument("--prepare-timeout", type=float, default=900.0)
    ap.add_argument("--seek", action="store_true", help="a seek to the start instant sent at ready, as the display does")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for f in ("go", "engine.txt"):
        if os.path.exists(os.path.join(a.out, f)):
            os.remove(os.path.join(a.out, f))
    wp = os.path.join(a.out, os.path.basename(a.scenario))
    shutil.copyfile(a.scenario, wp)
    ctx = mp.get_context("spawn")
    cq, oq = ctx.Queue(), ctx.Queue()
    p = ctx.Process(target=engine_entry, args=(a.out, a.thread, (a.time or True) if a.timers else False, a.capture, _sets(a.set), wp, 0.0, a.speed, 30, cq, oq, os.getpid(),
                                               None))
    t0 = time.time()
    p.start()
    rep = [f"scenario {a.scenario}, x{a.speed:g}, {a.play:g} s of play, updates in a "
           f"{'thread' if a.thread else 'process'}, timers {'on' if a.timers else 'off'}, set {_sets(a.set)}"]
    print(f"step 1/3 preparing the engine process ({a.scenario})", flush=True)
    info = None
    while info is None:
        try:
            m = oq.get(timeout=5.0)
        except queue.Empty:
            if time.time() - t0 > a.prepare_timeout or not p.is_alive():
                print("FAILED: no ready", flush=True)
                p.terminate()
                return 1
            print(f"  preparing {time.time() - t0:5.0f} s", flush=True)
            continue
        if m[0] in ("failed", "error"):
            print("FAILED", m[1], flush=True)
            p.terminate()
            return 1
        if m[0] == "ready":
            info = m[1]
        if m[0] == "progress":                       # (the Player's bar: text, fraction; -1: none)
            rep.append(f"progress {time.time() - t0:6.1f} s  {m[2]:6.3f}  {m[1]}")
    rep.append(f"ready in {time.time() - t0:.1f} s, model {info.get('model')}")
    print(f"step 2/3 ready in {time.time() - t0:.1f} s; playing {a.play:g} s at x{a.speed:g}", flush=True)
    if a.seek:                                       # (the display's seek at "ready": its wall time, to its turn)
        ws = time.time()
        cq.put(("seek", 0.0, 1))
        while True:
            m = oq.get(timeout=a.prepare_timeout)
            if m[0] in ("failed", "error"):
                print("FAILED", m[1], flush=True)
                p.terminate()
                return 1
            if m[0] == "turn" and m[1].get("seq") == 1:
                break
        rep.append(f"seek at ready answered in {time.time() - ws:.1f} s")
        print(f"  seek at ready answered in {time.time() - ws:.1f} s", flush=True)
    open(os.path.join(a.out, "go"), "w").close()
    cq.put(("play",))
    w0 = last = time.time()
    t = t_last = 0.0
    turns = lags = 0
    while time.time() - w0 < a.play:
        try:
            m = oq.get(timeout=0.5)
        except queue.Empty:
            m = None
        if m and m[0] == "turn":
            d = m[1]
            turns += 1
            t = d["t"]
            lags += bool(d.get("truth_lag"))
            r = d.get("replan")
            if r is not None:
                line = (f"update at play t {t:7.1f} s: asked {r.get('t_asked_s')} adopted {r.get('t_done_s')} "
                        f"why {r.get('why')}: live {r.get('live_s', 0.0):.2f} s, plan {r.get('plan_wall_s', 0.0):.2f} s"
                        f"{', ERROR ' + str(r.get('error')) if r.get('error') else ''}")
                rep.append(line)
                print("  " + line, flush=True)
        elif m and m[0] == "error":
            print("ERROR", m[1], flush=True)
            rep.append(f"ERROR {m[1]}")
            break
        if time.time() - last >= 5.0:
            line = (f"wall {time.time() - w0:5.1f} s: t {t:7.1f} s, x over 5 s {(t - t_last) / (time.time() - last):5.2f}"
                    f", turns {turns}, truth lag {lags}")
            rep.append(line)
            print("  " + line, flush=True)
            last, t_last = time.time(), t
    rep.append(f"played {a.play:g} s of wall time: t = {t:.1f} s, x {t / a.play:.2f} (asked x{a.speed:g})")
    print(f"step 3/3 played: t = {t:.1f} s, x {t / a.play:.2f}", flush=True)
    time.sleep(3.0)                                   # (a last dump of the sampler)
    cq.put(("stop",))
    t1 = time.time()
    while p.is_alive() and time.time() - t1 < 10.0:
        try:
            oq.get(timeout=0.2)
        except queue.Empty:
            pass
    if p.is_alive():
        p.terminate()
    eng = os.path.join(a.out, "engine.txt")
    with open(os.path.join(a.out, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rep) + "\n\n")
        if os.path.exists(eng):
            fh.write(open(eng, encoding="utf-8").read())
    print(f"report: {os.path.join(a.out, 'report.txt')}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
