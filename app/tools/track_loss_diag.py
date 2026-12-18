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
import sys


def read(path):
    rows = []
    for ln in open(path, encoding="utf-8"):
        if ln.startswith("#") or not ln.strip():
            continue
        f = [x.strip() for x in ln.rstrip("\n").split("|")]
        if len(f) < 9 or f[1] == "-":
            continue
        rows.append({"t": float(f[0]), "tid": int(f[1]), "ev": f[2], "level": f[3], "mode": f[4], "ident": f[5],
                     "why": f[6], "job": f[7], "upd": f[8]})
    return rows


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--window", type=float, default=30.0)
    a = ap.parse_args(argv)
    rows = read(a.path)
    print(f"{len(rows)} events")
    cnt = collections.Counter(r["ev"] for r in rows)
    print("by event:", dict(cnt))
    ends = [r for r in rows if r["ev"] in ("lost", "dropped")]
    print("\nlosses by cause:")
    for k, v in collections.Counter((r["ev"], r["why"] or "-", r["mode"]) for r in ends).most_common():
        print(f"  {v:5d}  {k[0]:8s} {k[1]:28s} mode {k[2]}")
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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
