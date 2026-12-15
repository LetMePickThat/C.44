#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_SYMBOLS_SET2 -- the symbol set Set2 (user, 15 December 2026, A1-A9 accepted): the look of the AEGIS consoles'
NTDS symbology, every object drawn with the "air" frames (open upper halves), line only, no fill; the track's place
is the symbol's centre (a dot when no class is shown). The set tools/gen_symbols.py makes (Set1, MIL-STD-2525 /
APP-6) is kept; tool.display.symbol_set and Tools > Symbol set choose.

  identities  friendly  arc (upper half circle), cyan       hostile  upper half diamond, red
              suspect   the same dashed, red                 unknown  upper half square, yellow
              pending   the same dashed, yellow              neutral  wider and lower half square, green
              (colours: tool.display.identity_colors, MIL-STD-2525C medium, user 8 Nov 2026)
              OWNSHIP   whole circle with a cross inside, friendly cyan
  classes     (in the identity's colour, dimmed, thin line only; user 15 Dec 2026 "styliser davantage")
              RV chevron   DECOY chevron over a bar   ST small square with two arms   SHIP small lozenge
              DEBRIS small cross   GENERIC dot
  multitrack  the frame doubled: a second outline MULTI_GAP inside the first, parallel to it (the same gap on the
              sides and under the top, the feet on the same line; user 15 Dec 2026), the glyph shrunk to MULTI_INNER
Writes into assets/symbols/Set2/ the same file names as Set1 (<identity>_<CLASS>, multi_<identity>_<CLASS>,
frame_<identity>, ownship; .svg and .png 64 x 64) and legend.png. Run again whenever this symbology changes:
    python tools/gen_symbols_set2.py
"""
from __future__ import annotations

import math
import os
import sys
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gen_symbols as g6  # noqa: E402  (the colours, classes, dashes, sizes)

OUT = os.path.join(g6.HERE, "..", "assets", "symbols", "Set2")
SIZE, SS, MULTI_INNER = g6.SIZE, g6.SS, g6.MULTI_INNER
STROKE = 1.5                   # frame outline (px at 64; user 15 Dec 2026: "trop flashy", was 2)
GLYPH_STROKE = 1.25            # class glyph outline
GLYPH_ALPHA = 0.75             # the glyph in the identity's colour, a little dimmed
MULTI_GAP = 5.0                # multitrack: the second outline this far inside the first, everywhere (equidistant)
_COL = g6._COL
IDENTITIES = {                 # name: (frame, colour, dashed)
    "friendly": ("arc", _COL["friendly"], False),
    "hostile": ("chevron", _COL["hostile"], False),
    "suspect": ("chevron", _COL["suspect"], True),
    "neutral": ("wide", _COL["neutral"], False),
    "unknown": ("box", _COL["unknown"], False),
    "pending": ("box", _COL["pending"], True),
}
OWNSHIP_COLOR = IDENTITIES["friendly"][1]
CLASSES = g6.CLASSES
Pt = Tuple[float, float]


# ----------------------------------------------------------------------------- geometry (64 x 64, y down, open frames)
def frame_outline(shape: str) -> List[Pt]:
    """The open frame (a polyline, not closed): its feet on y = 44-46, the track's place at (32, 32)."""
    if shape == "arc":
        return [(32 + 26 * math.cos(math.pi + math.pi * k / 64), 44 + 26 * math.sin(math.pi + math.pi * k / 64))
                for k in range(65)]
    if shape == "chevron":
        return [(5, 44), (32, 8), (59, 44)]
    if shape == "box":
        return [(8, 46), (8, 14), (56, 14), (56, 46)]
    return [(4, 46), (4, 20), (60, 20), (60, 46)]           # neutral: wider and lower


def _inner(pts: List[Pt], d: float) -> List[Pt]:
    """The open frame offset by d toward its inside (parallel: every segment moved by d along its inner normal, the
    corners where the moved segments meet), its two feet on the first frame's foot line."""
    ref = (32.0, 40.0)                                  # (a point inside every frame)
    lines = []
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        if (ref[0] - x0) * nx + (ref[1] - y0) * ny < 0:
            nx, ny = -nx, -ny
        lines.append(((x0 + d * nx, y0 + d * ny), (x1 + d * nx, y1 + d * ny)))

    def meet(a, b):
        (p1, p2), (p3, p4) = a, b
        d1, d2 = (p2[0] - p1[0], p2[1] - p1[1]), (p4[0] - p3[0], p4[1] - p3[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-12:                            # (a smooth arc: consecutive pieces nearly parallel)
            return p2
        s = ((p3[0] - p1[0]) * d2[1] - (p3[1] - p1[1]) * d2[0]) / den
        return (p1[0] + s * d1[0], p1[1] + s * d1[1])
    foot = max(pts[0][1], pts[-1][1])
    base = ((0.0, foot), (64.0, foot))
    out = [meet(base, lines[0])]
    out += [meet(a, b) for a, b in zip(lines[:-1], lines[1:])]
    out.append(meet(lines[-1], base))
    return out


def _shrink(pts: List[Pt], k: float) -> List[Pt]:
    return [(32 + k * (x - 32), 32 + k * (y - 32)) for x, y in pts]


def glyph(cls: str):
    """[(kind, points, filled)] of a class about the track's place (32, 32); kind 'poly' (closed) or 'line'. Thin
    and unfilled (user, 15 December 2026: more stylised)."""
    if cls == "RV":
        return [("line", [(26, 37), (32, 26), (38, 37)], False)]
    if cls == "DECOY":
        return [("line", [(26, 35), (32, 24), (38, 35)], False), ("line", [(26, 39), (38, 39)], False)]
    if cls == "ST":
        return [("poly", [(29.5, 29.5), (34.5, 29.5), (34.5, 34.5), (29.5, 34.5)], False),
                ("line", [(23, 32), (29.5, 32)], False), ("line", [(34.5, 32), (41, 32)], False)]
    if cls == "SHIP":
        return [("poly", [(32, 24), (36, 32), (32, 40), (28, 32)], False)]
    if cls == "DEBRIS":
        return [("line", [(27, 27), (37, 37)], False), ("line", [(37, 27), (27, 37)], False)]
    return [("poly", g6._circle(32, 32, 2.0, 24), True)]    # GENERIC: the dot


def _dashes(pts: List[Pt], on: float = 6.0, off: float = 4.0) -> List[List[Pt]]:
    """The dashes along an open polyline (the frames are open)."""
    out, cur, left, drawing = [], [pts[0]], on, True
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        t = 0.0
        while seg - t > 1e-9:
            step = min(left, seg - t)
            t += step
            p = (x0 + (x1 - x0) * t / seg, y0 + (y1 - y0) * t / seg)
            if drawing:
                cur.append(p)
            left -= step
            if left <= 1e-9:
                if drawing:
                    out.append(cur)
                drawing = not drawing
                left = on if drawing else off
                cur = [p]
    if drawing and len(cur) > 1:
        out.append(cur)
    return out


# ----------------------------------------------------------------------------- SVG
def _path(pts: List[Pt], close: bool) -> str:
    return "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts) + (" Z" if close else "")


def svg(identity: str, cls: str, multi: bool = False) -> str:
    parts = []
    gk = MULTI_INNER if multi else 1.0
    if identity == "ownship":
        col = OWNSHIP_COLOR
        parts.append(f'<circle cx="32" cy="32" r="24" fill="none" stroke="{col}" stroke-width="{STROKE}"/>')
        parts.append(f'<path d="M 32 20 L 32 44 M 20 32 L 44 32" stroke="{col}" stroke-width="{STROKE}"/>')
    else:
        shape, col, dashed = IDENTITIES[identity]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        outs = [frame_outline(shape)] + ([_inner(frame_outline(shape), MULTI_GAP)] if multi else [])
        for o in outs:
            parts.append(f'<path d="{_path(o, False)}" fill="none" stroke="{col}" stroke-width="{STROKE}" '
                         f'stroke-linejoin="round"{dash}/>')
        for kind, pts, filled in glyph(cls or "GENERIC"):
            pts = _shrink(pts, gk)
            op = f' opacity="{GLYPH_ALPHA}"'
            if kind == "line":
                parts.append(f'<path d="{_path(pts, False)}" fill="none" stroke="{col}" '
                             f'stroke-width="{GLYPH_STROKE}" stroke-linecap="round" stroke-linejoin="round"{op}/>')
            else:
                parts.append(f'<path d="{_path(pts, True)}" fill="{col if filled else "none"}" stroke="{col}" '
                             f'stroke-width="{GLYPH_STROKE}" stroke-linejoin="round"{op}/>')
    title = f"{identity} {cls}{' multitrack' if multi else ''}".strip()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 64 64">'
            f"<title>{title}</title>" + "".join(parts) + "</svg>\n")


# ----------------------------------------------------------------------------- PNG
def png(identity: str, cls: str, multi: bool = False) -> Image.Image:
    k = SIZE * SS / 64.0
    img = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    sc = lambda pts: [(x * k, y * k) for x, y in pts]        # noqa: E731
    w = int(round(STROKE * k))
    if identity == "ownship":
        c = g6._rgba(OWNSHIP_COLOR)
        ring = g6._circle(32, 32, 24)
        dr.line(sc(ring + [ring[0]]), fill=c, width=w, joint="curve")
        dr.line(sc([(32, 20), (32, 44)]), fill=c, width=w)
        dr.line(sc([(20, 32), (44, 32)]), fill=c, width=w)
        return img.resize((SIZE, SIZE), Image.LANCZOS)
    shape, col, dashed = IDENTITIES[identity]
    c = g6._rgba(col)
    for o in [frame_outline(shape)] + ([_inner(frame_outline(shape), MULTI_GAP)] if multi else []):
        for piece in (_dashes(o) if dashed else [o]):
            dr.line(sc(piece), fill=c, width=w, joint="curve")
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))       # (the glyph on its own layer, dimmed)
    dg = ImageDraw.Draw(gl)
    gw = int(round(GLYPH_STROKE * k))
    for kind, pts, filled in glyph(cls or "GENERIC"):
        pts = _shrink(pts, MULTI_INNER if multi else 1.0)
        if kind == "line":
            dg.line(sc(pts), fill=c, width=gw, joint="curve")
        elif filled:
            dg.polygon(sc(pts), fill=c, outline=c)
        else:
            dg.line(sc(pts + [pts[0]]), fill=c, width=gw, joint="curve")
    a = gl.getchannel("A").point(lambda v: int(v * GLYPH_ALPHA))
    gl.putalpha(a)
    img = Image.alpha_composite(img, gl)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


# ----------------------------------------------------------------------------- files
def _write(name: str, identity: str, cls: str, multi: bool = False) -> None:
    with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg(identity, cls, multi))
    png(identity, cls, multi).save(os.path.join(OUT, name + ".png"))


def legend() -> Image.Image:
    """Every symbol on one sheet, on the views' dark background: a row per identity, a column per class, then the
    multitracks' column (RV)."""
    cell, left, top = 84, 110, 40
    ids = list(IDENTITIES) + ["ownship"]
    cols = ["(frame)"] + list(CLASSES) + ["multi RV"]
    sheet = Image.new("RGBA", (left + cell * len(cols), top + cell * len(ids)), g6._rgba("#0b1020"))
    dr = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for j, name in enumerate(cols):
        dr.text((left + j * cell + 10, 12), name, fill=g6._rgba("#E6E6E6"), font=font)
    for i, ident in enumerate(ids):
        y = top + i * cell
        dr.text((10, y + 28), ident, fill=g6._rgba("#E6E6E6"), font=font)
        for j, name in enumerate(cols):
            if ident == "ownship" and j > 0:
                continue
            cls, multi = ("RV", True) if name == "multi RV" else ("" if j == 0 else name, False)
            sheet.alpha_composite(png(ident, cls, multi), (left + j * cell + 10, y + 6))
    return sheet


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    n = 0
    for ident in IDENTITIES:
        _write(f"frame_{ident}", ident, "")
        n += 1
        for cls in CLASSES:
            _write(f"{ident}_{cls}", ident, cls)
            _write(f"multi_{ident}_{cls}", ident, cls, multi=True)
            n += 2
    _write("ownship", "ownship", "")
    legend().save(os.path.join(OUT, "legend.png"))
    print(f"{n + 1} symbols (SVG + PNG) and legend.png in {os.path.normpath(OUT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
