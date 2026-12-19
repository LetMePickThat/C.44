#!/usr/bin/env python3
"""Diagnosis of the tracks that drop and reopen (user, 18 December 2026). Reads, without computing anything, the file
the Player writes during a play (ui/common/track_log.py): <work file>.track_events.txt

    python tools/track_loss_diag.py scenarios/TEST_MOON_MASS_RAID.track_events.txt [--window 30]

Prints: the losses by cause; for each loss the reopening that follows within --window seconds (same number
"re-acquired", or a new number "opened" with the gap and the identity it starts with); the identities lost
(a track with a known identity ending, its successor "pending"); the numbers that were re-acquired most often.
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from infra.params import P

LOAD_FIELDS = ("s_search", "ku_search", "s_conf", "ku_conf", "ku_upd", "lost", "fill", "level")


def read(path):
    rows = []
    for ln in open(path, encoding="utf-8"):
        if ln.startswith("#") or not ln.strip():
            continue
        f = [x.strip() for x in ln.rstrip("\n").split("|")]
        if len(f) < 9 or f[1] == "-":
            continue
        f += ["-"] * (12 - len(f))                    # (an older file: no neighbour columns)
        num = lambda x: float(x) if x not in ("-", "") else None
        rows.append({"t": float(f[0]), "tid": int(f[1]), "ev": f[2], "level": f[3], "mode": f[4], "ident": f[5],
                     "why": f[6], "job": f[7], "upd": f[8], "nn": f[9], "d_km": num(f[10]), "d_sig": num(f[11])})
    return rows


def read_load(path):
    """The LOAD lines (user, 19 Dec 2026): [{t, tws, ku, other, faces: [{field: value} x 4]}]."""
    out = []
    for ln in open(path, encoding="utf-8"):
        if not ln.startswith("#LOAD"):
            continue
        f = [x.strip() for x in ln.rstrip("\n").split("|")]
        v = f[5].split()
        n = len(LOAD_FIELDS)
        out.append({"t": float(f[1]), "tws": int(f[2]), "ku": int(f[3]), "other": int(f[4]),
                    "faces": [{k: float(v[i * n + j]) for j, k in enumerate(LOAD_FIELDS)} for i in range(4)]})
    return out


def read_lossx(path):
    """The #LOSSX lines (user, 19 Dec 2026): one per TWS loss, see ui/common/track_log.py."""
    out = []
    for ln in open(path, encoding="utf-8"):
        if not ln.startswith("#LOSSX"):
            continue
        f = [x.strip() for x in ln.rstrip("\n").split("|")]
        num = lambda x: float(x) if x not in ("", "nan") else float("nan")
        out.append({"t": float(f[1]), "tid": int(f[2]), "sid": f[3], "since": num(f[4]), "before": f[5], "idle": num(f[6]),
                    "upd": f[7], "beam": int(f[8]), "gate": int(f[9]), "other": int(f[10]), "known": int(f[11]),
                    "conf": int(f[12]), "none": int(f[13]), "others": f[14] if len(f) > 14 else ""})
    return out


def lossx_report(lx):
    if not lx:
        print("\n(no #LOSSX lines in this file: replayed before the TWS loss measure)")
        return
    print(f"\nTWS losses explained ({len(lx)}): entered TWS how long before, idle time, S detections at the track's place")
    for r in lx[:60]:
        verdict = ("NO detection at its place" if r["gate"] == 0 and r["beam"] == 0 else
                   "detections in the beam, none in the range gate" if r["gate"] == 0 else
                   "detections in the gate")
        print(f"  t={r['t']:9.2f} T{r['tid']:<5d} {r['sid']:4s} in TWS {r['since']:6.1f} s (from {r['before']}), idle {r['idle']:5.1f} s, "
              f"{r['upd']} updates | beam {r['beam']}, gate {r['gate']}: other track {r['other']} {r['others']}, "
              f"known {r['known']}, to confirm {r['conf']}, none {r['none']} -> {verdict}")
    nz = sum(1 for r in lx if r["gate"] == 0 and r["beam"] == 0)
    nb = sum(1 for r in lx if r["gate"] == 0 and r["beam"] > 0)
    no = sum(1 for r in lx if r["gate"] > 0 and r["other"] > 0)
    nk = sum(1 for r in lx if r["gate"] > 0 and r["other"] == 0 and r["known"] > 0)
    nc = sum(1 for r in lx if r["gate"] > 0 and r["other"] == 0 and r["known"] == 0)
    print(f"summary: no S detection near the track {nz}; detections in the beam but out of the range gate {nb}; "
          f"detections in the gate taken by another track {no}, known plots {nk}, others {nc}")
    sc = sorted(r["since"] for r in lx if r["since"] == r["since"])
    if sc:
        print(f"time in TWS before the loss: min {sc[0]:.1f}, median {sc[len(sc) // 2]:.1f}, max {sc[-1]:.1f} s "
              f"(about the idle time = the clock of the rule was set when the track entered TWS)")
    print("entered TWS from:", dict(collections.Counter(r["before"] for r in lx)))


def load_report(rows, load, window):
    """Each loss crossed with the LOAD lines of the `window` seconds before it, all faces (the face of a track is not
    in the log): the shedding level reached, the highest buffer fill, the Ku updates and search looks of the window
    against the run's median; then the losses with and without shedding."""
    if not load:
        print("\n(no LOAD lines in this file: replayed before 19 Dec 2026)")
        return
    med = lambda x: sorted(x)[len(x) // 2] if x else 0.0
    base_upd = med([sum(fc["ku_upd"] for fc in r["faces"]) for r in load])
    base_srch = med([sum(fc["s_search"] for fc in r["faces"]) for r in load])
    print(f"\nload before each loss (window {window:g} s, run median per period: Ku updates {base_upd:g}, S search looks {base_srch:g}):")
    shed = collections.Counter()
    shown = 0
    for e in rows:
        if e["ev"] != "lost":
            continue
        w = [r for r in load if e["t"] - window - 1e-9 <= r["t"] < e["t"] + 1e-9]
        if not w:
            continue
        lv = max(fc["level"] for r in w for fc in r["faces"])
        fill = max(fc["fill"] for r in w for fc in r["faces"])
        upd = sum(sum(fc["ku_upd"] for fc in r["faces"]) for r in w) / len(w)
        srch = sum(sum(fc["s_search"] for fc in r["faces"]) for r in w) / len(w)
        shed[(e["mode"], int(lv))] += 1
        if shown < 40:
            print(f"  t={e['t']:9.2f} T{e['tid']:<5d} {e['mode']:4s} ({e['why']}): shedding level {int(lv)}, buffer {fill:.2f}, "
                  f"Ku updates/s {upd:.0f}, S search looks/s {srch:.0f}")
            shown += 1
    print("\nlosses by mode and highest shedding level in the window:")
    for k, v in sorted(shed.items()):
        print(f"  {v:5d}  mode {k[0]:4s} level {k[1]}")
    lvl = collections.Counter(max(int(fc["level"]) for fc in r["faces"]) for r in load)
    print(f"seconds of the run by highest face level: {dict(sorted(lvl.items()))} of {len(load)}")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--window", type=float, default=30.0)
    ap.add_argument("--load-window", type=float, default=float(P.get("tool.display.track_log_diag_window_s")))
    a = ap.parse_args(argv)
    rows = read(a.path)
    print(f"{len(rows)} events")
    cnt = collections.Counter(r["ev"] for r in rows)
    print("by event:", dict(cnt))
    ends = [r for r in rows if r["ev"] in ("lost", "dropped")]
    print("\nlosses by cause:")
    for k, v in collections.Counter((r["ev"], r["why"] or "-", r["mode"]) for r in ends).most_common():
        print(f"  {v:5d}  {k[0]:8s} {k[1]:28s} mode {k[2]}")
    cause = collections.Counter()
    for r in ends:
        w = r["why"]
        cause[(r["ev"], "merged" if "merged" in w else (w.split(" (")[0] or "-"), r["mode"])] += 1
    print("\ncauses (merged into Tn grouped):")
    for k, v in cause.most_common():
        print(f"  {v:5d}  {k[0]:8s} {k[1]:34s} mode {k[2]}")
    print("\nnearest neighbour at the end, in transverse sigmas (median, share under 1 / 3 / 10 sigmas, n with a value):")
    for lab, sel in (("lost TWS", lambda r: r["ev"] == "lost" and r["mode"] == "tws"),
                     ("lost Ku", lambda r: r["ev"] == "lost" and r["mode"] == "ku"),
                     ("dropped merged", lambda r: r["ev"] == "dropped" and "merged" in r["why"]),
                     ("dropped other", lambda r: r["ev"] == "dropped" and "merged" not in r["why"])):
        v = sorted(r["d_sig"] for r in rows if sel(r) and r["d_sig"] is not None)
        if v:
            q = lambda x: sum(1 for z in v if z < x) / len(v)
            km = sorted(r["d_km"] for r in rows if sel(r) and r["d_km"] is not None)
            print(f"  {lab:16s} median {v[len(v) // 2]:8.2f} sigma ({km[len(km) // 2]:.3f} km), "
                  f"<1: {q(1):.0%}, <3: {q(3):.0%}, <10: {q(10):.0%}, n={len(v)}")
    ops = [r for r in rows if r["ev"] == "opened" and r["d_sig"] is not None]
    if ops:
        v = sorted(r["d_sig"] for r in ops)
        print(f"  {'opened':16s} median {v[len(v) // 2]:8.2f} sigma, <3: {sum(1 for z in v if z < 3) / len(v):.0%}, n={len(v)}")
    opens = [r for r in rows if r["ev"] in ("opened", "re-acquired")]
    same = new = none = 0
    lost_ident = 0
    gaps_same, gaps_new = [], []
    print("\nlost tracks and what follows (first 40):")
    shown = 0
    for e in ends:
        if e["ev"] != "lost":
            continue
        nxt = [o for o in opens if e["t"] < o["t"] <= e["t"] + a.window and (o["tid"] == e["tid"] or o["ev"] == "opened")]
        back = [o for o in nxt if o["tid"] == e["tid"]]
        if back:
            same += 1
            gaps_same.append(back[0]["t"] - e["t"])
            res = f"same number back after {back[0]['t'] - e['t']:.1f} s (identity {back[0]['ident']})"
        elif nxt:
            new += 1
            o = nxt[0]
            gaps_new.append(o["t"] - e["t"])
            if e["ident"] not in ("pending", ""):
                lost_ident += 1
            res = f"new T{o['tid']} after {o['t'] - e['t']:.1f} s (identity {o['ident']})"
        else:
            none += 1
            res = "nothing within the window"
        if shown < 40:
            print(f"  t={e['t']:9.2f} T{e['tid']:<5d} lost ({e['why']}; {e['mode']}, level {e['level']}, "
                  f"identity {e['ident']}, {e['upd']} updates) -> {res}")
            shown += 1
    print(f"\nlost then: same number {same}, a new number (identity lost) {new}, nothing {none}; "
          f"of the new numbers, the lost track had an identity: {lost_ident}")
    for nm, g in (("same number", gaps_same), ("new number", gaps_new)):
        if g:
            g.sort()
            print(f"  gap {nm}: median {g[len(g) // 2]:.1f} s, max {g[-1]:.1f} s")
    reacq = collections.Counter(r["tid"] for r in rows if r["ev"] == "re-acquired")
    if reacq:
        print("\nmost re-acquired numbers:", reacq.most_common(8))
    load_report(rows, read_load(a.path), a.load_window)
    lossx_report(read_lossx(a.path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
