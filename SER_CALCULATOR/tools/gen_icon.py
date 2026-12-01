#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_ICON -- the icon of the RCS Calculator (user, 1 December 2026): a grey satellite inside its RCS bubble, lobed,
coloured on the turbo scale of the tool, with a reference circle (see draw_rcs). Drawn by Pillow, 4x supersampled, in
the frame and colours of the icons of the radar app (app/tools/gen_app_icon.py: Scenario Editor, Radar Mission
Preparation), copied here so that the RCS tool stays in its own folder. The small sizes drop the details.
Writes SER_CALCULATOR/assets/icons/rcs_calculator.ico (16 to 256 px) and .png (256 px).
Run again whenever the icon changes, then rebuild the launcher (tools/gen_launcher.py), which embeds the icon:
    python tools/gen_icon.py
"""
from __future__ import annotations

import math
import os
from typing import List, Tuple

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "icons")
SIZES = (16, 24, 32, 48, 64, 128, 256)
SS = 4                                  # supersampling
BG, EDGE = "#0f1a2e", "#34466a"         # the frame of the radar app's icons


def _line(d: ImageDraw.ImageDraw, pts: List[Tuple[float, float]], k: float, color: str, width: float) -> None:
    pts_px = [(x * k, y * k) for x, y in pts]
    d.line(pts_px, fill=color, width=round(width * k), joint="curve")
    r = 0.5 * width * k
    for x, y in (pts_px[0], pts_px[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


# RCS Calculator: the RCS bubble of the tool (s1_view), seen flat: radius = RCS, coloured on the turbo scale (blue low
# -> red high), lobes of specular returns broadside (strongest) and nose / tail, a reference circle; the satellite at
# its centre in the grey of the 3D view (view.model_rgb 0.60, edges 0.25), body and two solar wings.
RCS_CENTRE = (128.0, 128.0)
RCS_LOBES = ((90.0, 62.0, 13.0), (270.0, 62.0, 13.0), (0.0, 36.0, 11.0), (180.0, 36.0, 11.0))  # (deg, px, width deg)
RCS_BASE, RCS_RIPPLE = 40.0, 7.0        # px: floor of the bubble, small side lobes
RCS_RING = 70.0                         # px: the reference circle
RCS_TILT_DEG = -30.0                    # the whole drawing inclined, as the other icons
RING = "#8fa6c8"
SAT, SAT_EDGE = "#999999", "#404040"


def _rcs_r(deg: float, small: bool) -> float:
    r = RCS_BASE + (0.0 if small else RCS_RIPPLE * math.cos(math.radians(6.0 * deg)) ** 2)
    for c, h, w in RCS_LOBES:
        dd = (deg - c + 180.0) % 360.0 - 180.0
        r += h * math.exp(-0.5 * (dd / w) ** 2)
    return r


def draw_rcs(size: int) -> Image.Image:
    from matplotlib import colormaps
    px = size * SS
    k = px / 256.0
    small = size < 48
    base = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    ImageDraw.Draw(base).rounded_rectangle((4 * k, 4 * k, 252 * k, 252 * k), radius=46 * k, fill=BG, outline=EDGE,
                                           width=round(5 * k))
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = RCS_CENTRE
    if not small:
        d.ellipse(((cx - RCS_RING) * k, (cy - RCS_RING) * k, (cx + RCS_RING) * k, (cy + RCS_RING) * k),
                  outline=RING, width=round(3 * k))
    turbo = colormaps["turbo"]
    rs = [_rcs_r(a * 0.5, small) for a in range(720)]
    lo, hi = min(rs), max(rs)
    pts = [(cx + r * math.cos(math.radians(a * 0.5)), cy - r * math.sin(math.radians(a * 0.5))) for a, r in enumerate(rs)]
    for i in range(720):                                    # the bubble: thin wedges, colour = radius
        c = turbo(0.12 + 0.83 * (rs[i] - lo) / (hi - lo))
        rgb = tuple(int(255 * v) for v in c[:3]) + (235,)
        q = pts[(i + 1) % 720]
        d.polygon([(cx * k, cy * k), (pts[i][0] * k, pts[i][1] * k), (q[0] * k, q[1] * k)], fill=rgb)
    if not small:
        d.line([(x * k, y * k) for x, y in pts + pts[:1]], fill=BG, width=round(3 * k), joint="curve")
    g = 1.5 if small else 1.0                               # the satellite, thicker at small sizes
    bw, ww, wh = 13.0 * g, 30.0 * g, 10.0 * g               # half body, wing length, half wing height
    for sgn in (1.0, -1.0):
        x0 = cx + sgn * bw
        x1 = cx + sgn * (bw + 4.0 * g + ww)
        _line(d, [(x0, cy), (cx + sgn * (bw + 4.0 * g), cy)], k, SAT_EDGE, 4.0 * g)
        d.rectangle((min(x0 + sgn * 4.0 * g, x1) * k, (cy - wh) * k, max(x0 + sgn * 4.0 * g, x1) * k, (cy + wh) * k),
                    fill=SAT, outline=SAT_EDGE, width=round((3 if small else 2.5) * k))
    d.rectangle(((cx - bw) * k, (cy - bw) * k, (cx + bw) * k, (cy + bw) * k), fill=SAT, outline=SAT_EDGE,
                width=round((4 if small else 3) * k))
    im = im.rotate(RCS_TILT_DEG, resample=Image.BICUBIC, center=(cx * k, cy * k))
    base.alpha_composite(im)
    return base.resize((size, size), Image.LANCZOS)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    frames = {s: draw_rcs(s) for s in SIZES}
    frames[256].save(os.path.join(OUT, "rcs_calculator.png"))
    frames[256].save(os.path.join(OUT, "rcs_calculator.ico"), sizes=[(s, s) for s in SIZES],
                     append_images=[frames[s] for s in SIZES[:-1]])


if __name__ == "__main__":
    main()
