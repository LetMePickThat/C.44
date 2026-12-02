"""REPORT -- a stage report (<model>_<stage>.md) that keeps the bands kept from the earlier run (user, 2 Dec 2026: the
S3 report of the F-117A only showed the band of the last run although the file held both)."""
from __future__ import annotations

import os
import re


def _band(row: str):
    m = re.match(r"^\|\s*([^|]+?)\s*\|", row)
    return m.group(1) if m else None


def merge_kept(path: str, lines: list, kept, order) -> list:
    """The new report lines with, in each band table (a header '| Band |' and its '|---' line), the rows of the bands
    in kept taken from the report already at path, rows ordered by band (order); the 'Maps:' line gets their maps."""
    kept = [b for b in kept]
    if not kept or not os.path.exists(path):
        return lines
    with open(path, encoding="utf-8") as fh:
        old = fh.read().splitlines()
    rank = {b: i for i, b in enumerate(order)}
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        if ln.startswith("| Band |") and i + 1 < len(lines) and lines[i + 1].startswith("|---"):
            out.append(lines[i + 1])
            j = i + 2
            rows = []
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(lines[j])
                j += 1
            if ln in old:                                    # the same table in the old report
                k = old.index(ln) + 2
                while k < len(old) and old[k].startswith("|"):
                    if _band(old[k]) in kept:
                        rows.append(old[k])
                    k += 1
            rows.sort(key=lambda r: rank.get(_band(r), len(rank)))   # stable: the rows of one band keep their order
            out += rows
            i = j
            continue
        i += 1
    maps_old = next((x for x in old if x.startswith("Maps: ")), "")
    extra = [p for p in re.findall(r"`([^`]+)`", maps_old) if any(f"_{b}_" in p for b in kept)]
    if extra:
        for n, x in enumerate(out):
            if x.startswith("Maps: "):
                have = re.findall(r"`([^`]+)`", x)
                allp = sorted(set(have) | set(extra), key=lambda p: next((rank[b] for b in order if f"_{b}_" in p), 99))
                out[n] = "Maps: " + ", ".join(f"`{p}`" for p in allp) + "."
    return out
