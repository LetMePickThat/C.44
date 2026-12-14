"""RTT-0 measurement (Realtime_truth_specification.md section 5): cost per simulated second of the truth stream
(LiveSim stepped in chunks, as a worker would) on the TEST scenarios and on a 128-RV salvo variant of
TEST_MOON_RV_ATTACK (built in memory, the file on disk unchanged). Reports the speed against real time (x), the
worst chunk, and the cost of an event-like restart (restore the checkpoint before t, recompute up to t + lead).
Run from app/:  python tools/rtt_live_cost.py"""
import copy
import os
import sys
import time

APP = os.getcwd()
sys.path.insert(0, APP)

from sim import document  # noqa: E402
from truth import propagate  # noqa: E402

T0 = time.perf_counter()
N = [0]
CHUNK_S = 1.0          # simulated seconds advanced per worker turn
LEAD_S = 10.0          # sim.stream.lead_s proposal (V1)
NAMES = ["TEST_MOON_BASIC", "TEST_MOON_INTERCEPTION", "TEST_MOON_MASS_RAID", "TEST_MOON_RV_ATTACK",
         "TEST_MOON_RV_MANOEUVRE", "TEST_MOON_VELOCITY_FRAME"]


def step(msg):
    N[0] += 1
    print(f"[step {N[0]:3d} | {time.perf_counter() - T0:7.1f} s] {msg}", flush=True)


def salvo(sc, n):
    sc = copy.deepcopy(sc)
    for o in sc.objects if hasattr(sc, "objects") else sc["objects"]:
        lst = o.launches if hasattr(o, "launches") else o.get("launches")
        if lst:
            for la in lst:
                if hasattr(la, "n"):
                    la.n = n
                else:
                    la["n"] = n
            return sc
    raise RuntimeError("no launch found")


def measure(label, sc):
    step(f"{label}: warm-up (numba compile) and first construction")
    LS = propagate.LiveSim
    t1 = time.perf_counter()
    sim = LS(sc)
    t_build = time.perf_counter() - t1
    dur = float(sim.duration) if hasattr(sim, "duration") else None
    if dur is None:
        dur = float(sc.meta["duration_s"] if hasattr(sc, "meta") else sc["meta"]["duration_s"])
    step(f"{label}: stream {dur:g} s simulated in chunks of {CHUNK_S:g} s")
    worst, t, n_chunks, chunks = 0.0, 0.0, 0, []
    t1 = time.perf_counter()
    last = t1
    while t < dur - 1e-9:
        t = min(dur, t + CHUNK_S)
        c0 = time.perf_counter()
        sim.advance_to(t)
        c = time.perf_counter() - c0
        worst = max(worst, c)
        chunks.append(c)
        n_chunks += 1
        if time.perf_counter() - last > 5.0:
            last = time.perf_counter()
            step(f"{label}: t = {t:g} / {dur:g} s")
        if getattr(sim, "done", False):
            break
    wall = time.perf_counter() - t1
    tr = sim.truth()
    rows = tr.r_km.shape[1]
    # event-like restart in the middle: back to the checkpoint before t_mid, recompute to t_mid + lead
    t_mid = min(t, dur) * 0.5
    ck = sim.checkpoint_before(t_mid)
    c0 = time.perf_counter()
    sim.restore(ck)
    sim.advance_to(min(dur, t_mid + LEAD_S))
    t_evt = time.perf_counter() - c0
    sim_s = min(t, dur)
    import numpy as np
    ch = np.array(chunks)
    win = int(round(LEAD_S / CHUNK_S))
    w10 = np.convolve(ch, np.ones(win), "valid").max() if len(ch) >= win else ch.sum()
    res = dict(p99_ms=float(np.percentile(ch, 99)) * 1e3, x_worst_lead=LEAD_S / w10 if w10 else float("inf"),
               first_ms=ch[0] * 1e3,
               label=label, rows=rows, sim_s=sim_s, build_s=t_build, wall_s=wall, x=sim_s / wall if wall else float("inf"),
               worst_chunk_ms=worst * 1e3, event_ms=t_evt * 1e3, ck_back_s=t_mid - ck["t"])
    step(f"{label}: rows {rows}, {sim_s:g} s simulated in {wall:.2f} s = x{res['x']:.0f}, worst chunk "
         f"{res['worst_chunk_ms']:.1f} ms, event restart {res['event_ms']:.1f} ms")
    return res


def main():
    out = []
    for name in NAMES:
        step(f"load {name}")
        doc = document.load(os.path.join(APP, "scenarios", name + ".json"))
        out.append(measure(name, doc.scenario))
        if name == "TEST_MOON_RV_ATTACK":
            out.append(measure(name + " salvo 128", salvo(doc.scenario, 128)))
    print("\n| scenario | rows | simulated s | wall s | x mean | worst 1 s chunk ms (first ms) | p99 chunk ms | x worst "
          f"{LEAD_S:g} s window | event restart ms |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in out:
        print(f"| {r['label']} | {r['rows']} | {r['sim_s']:g} | {r['wall_s']:.2f} | {r['x']:.0f} | "
              f"{r['worst_chunk_ms']:.1f} ({r['first_ms']:.1f}) | {r['p99_ms']:.1f} | {r['x_worst_lead']:.0f} | "
              f"{r['event_ms']:.1f} |")
    step("done")


if __name__ == "__main__":
    main()
