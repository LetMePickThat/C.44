#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_APP_ICON -- the icons of the tools, same frame and colours, drawn by Pillow, 4x supersampled:
  - Scenario Editor (user, 30 October 2026), in the colours of its three 3D views: a planet (Global, blue), its orbit
    (Orbital, orange) and on it a manoeuvre node (Ship, green), from which the edited trajectory leaves, dashed;
  - Radar Mission Preparation (user, 10 November 2026): an ultra-simplified ship seen from its side, with watch
    volumes leaving its radar panels (see draw_prep);
  - Radar Mission Player (user, 11 December 2026): range rings, a beam, plots and the play symbol (see draw_player).
The small sizes drop the details and thicken the lines, to stay readable.
Mission-software look (user, 13 December 2026, as the tools' UI): a black display in a square grey frame, the motifs
drawn as lines (no shaded fills), the views' colours kept, a lit element as the UI's keys (dark green in a light green
frame).
Writes assets/icons/<name>.ico (16 to 256 px) and .png (256 px).
Run again whenever the icon changes:
    python tools/gen_app_icon.py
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
BG, EDGE = "#000000", "#6c7279"         # the UI's display black and its frames' grey (ui/theme/tokens)
KEY_FILL, KEY_EDGE = "#17542d", "#3fd581"   # a lit key
BLUE, BLUE_DARK = "#3f90e6", "#1d5a9e"
ORANGE, GREEN, WHITE = "#f0932f", "#3fd581", "#e6e8ea"
PLANET = (114.0, 156.0, 54.0)           # centre x, y, radius, on a 256 px canvas
ORBIT = (96.0, 38.0, math.radians(-24.0))   # semi-axes, tilt
NODE_DEG = 345.0                        # the node's place on the orbit


def _orbit_pt(deg: float) -> Tuple[float, float]:
    a, b, tilt = ORBIT
    x, y = a * math.cos(math.radians(deg)), b * math.sin(math.radians(deg))
    return PLANET[0] + x * math.cos(tilt) - y * math.sin(tilt), PLANET[1] + x * math.sin(tilt) + y * math.cos(tilt)


def _frame(px: int, k: float):
    """The square display: black in a grey frame; (image, clip mask of its inside)."""
    base = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    box = (4 * k, 4 * k, 252 * k, 252 * k)
    ImageDraw.Draw(base).rectangle(box, fill=BG, outline=EDGE, width=max(1, round(6 * k)))
    clip = Image.new("L", (px, px), 0)
    ImageDraw.Draw(clip).rectangle((10 * k, 10 * k, 246 * k, 246 * k), fill=255)
    return base, clip


def _line(d: ImageDraw.ImageDraw, pts: List[Tuple[float, float]], k: float, color: str, width: float) -> None:
    pts_px = [(x * k, y * k) for x, y in pts]
    d.line(pts_px, fill=color, width=round(width * k), joint="curve")
    r = 0.5 * width * k
    for x, y in (pts_px[0], pts_px[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def draw(size: int) -> Image.Image:
    px = size * SS
    k = px / 256.0
    small = size < 48
    im, _clip = _frame(px, k)
    d = ImageDraw.Draw(im)
    width = 18.0 if small else 8.0
    _line(d, [_orbit_pt(a) for a in range(180, 361, 4)], k, ORANGE, width)        # behind the planet
    cx, cy, r = PLANET
    disc = ((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k)
    d.ellipse(disc, fill=BG, outline=BLUE, width=round((16.0 if small else 8.0) * k))   # the planet: a line
    if not small:                                                                  # its equator and a meridian
        d.arc(((cx - r) * k, (cy - 0.32 * r) * k, (cx + r) * k, (cy + 0.32 * r) * k), 0, 180, fill=BLUE,
              width=round(4 * k))
        d.arc(((cx - 0.42 * r) * k, (cy - r) * k, (cx + 0.42 * r) * k, (cy + r) * k), 270, 450, fill=BLUE,
              width=round(4 * k))
    _line(d, [_orbit_pt(a) for a in range(0, 181, 4)], k, ORANGE, width)          # in front of it
    nx, ny = _orbit_pt(NODE_DEG)
    # the edited trajectory: from the node toward the upper right corner
    p0, p1, p2 = (nx, ny), (nx + 2.0, ny - 42.0), (224.0, 34.0)
    path = [((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * p1[1] + t * t * p2[1]) for t in (i / 40.0 for i in range(41))]
    if small:
        _line(d, path[10:], k, WHITE, 14.0)
    else:
        for i in range(14, 40, 8):
            _line(d, path[i:i + 4], k, WHITE, 9.0)
    s = 34.0 if small else 27.0                                                   # the node: a diamond
    d.polygon([((nx + x) * k, (ny + y) * k) for x, y in ((0, -s), (s, 0), (0, s), (-s, 0))],
              fill=KEY_FILL, outline=KEY_EDGE, width=round((8 if small else 6) * k))   # lit, as a key
    return im.resize((size, size), Image.LANCZOS)


# Radar Mission Preparation: the ship seen from its side (+Y, the radiator wings in the X-Z plane seen flat), nose to
# the right, from the 3D model's proportions (149.5 m long, hull radius about 8.6 m aft ending in a truncated aerospike, 6 m at the radar station, the
# station 15.4 m behind the nose tip), the lengths drawn at SHIP_PX per metre and the hull radii exaggerated
# (RADIUS_GAIN) to stay readable; the radiator wings in their steps (RADIATORS, the model's outline, |x| from 9.7 m);
# the radar panels at the station, tilted 25 deg toward the nose: F1 (top, +X) and F3 (bottom, -X) in profile, each
# with its watch volume; F2 (+Y) seen from the front on the hull. Colours of the faces: radar/rf/geometry.FACE_COLORS.
HULL = "#e2e0da"
F1, F2, F3 = "#2f7fd0", "#e08a1e", "#2fa35a"
RADIATOR = "#9aa3ad"
RADIATORS = ((-116.0, -106.0, 21.2), (-106.0, -98.0, 29.3), (-98.0, -76.0, 37.3), (-76.0, -66.0, 30.4),
             (-66.0, -60.0, 16.0))         # (z from, z to, |x| max), m
RADIATOR_X0 = 9.7
AXIS_Y = 128.0                          # the ship's axis on the canvas
NOSE_X = 170.0                          # the nose tip
SHIP_PX = 0.98                          # px per metre along the ship
RADIUS_GAIN = 1.7
PROFILE = ((-128.0, 8.5), (-22.0, 8.6), (0.0, 6.0), (8.0, 4.4), (14.0, 2.8), (15.4, 0.0))   # hull (z m, r m)
SPIKE = ((-128.0, 8.5), (-129.5, 6.1), (-130.5, 5.0), (-131.5, 4.0), (-132.5, 3.5), (-134.0, 2.6))  # aerospike, truncated
SPIKE_COLOR = "#a9acb2"
SPIKE_GAIN = 2.5                        # the spike's length exaggerated, like the radii (6 m of 149.5)
TILT_DEG = 25.0
VOLUME_LEN, VOLUME_HALF_DEG = 96.0, 18.0
ROLL_DEG = 45.0                         # the whole drawing inclined (user, 10 November 2026)


def _ship_pt(z_m: float, r_m: float) -> Tuple[float, float]:
    return NOSE_X + (z_m - 15.4) * SHIP_PX, AXIS_Y - r_m * SHIP_PX * RADIUS_GAIN


def draw_prep(size: int) -> Image.Image:
    px = size * SS
    k = px / 256.0
    small = size < 48
    base, clip = _frame(px, k)                                                    # the volumes stay in the frame
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))                                # the ship and its volumes, level
    gain = 1.6 if small else 1.0                                                  # thicker hull at small sizes
    ax, ay = _ship_pt(0.0, 0.0)
    r_station = 6.0 * SHIP_PX * RADIUS_GAIN * gain
    for side, colour in ((1.0, F1), (-1.0, F3)):                                  # the two volumes in profile
        a = math.radians(-90.0 * side + TILT_DEG * side)                          # boresight, toward the nose
        ox, oy = ax, ay - side * r_station
        arc = [a + math.radians(VOLUME_HALF_DEG) * (2 * i / 24.0 - 1) for i in range(25)]
        wedge = [(ox, oy)] + [(ox + VOLUME_LEN * math.cos(t), oy + VOLUME_LEN * math.sin(t)) for t in arc]
        layer = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        rgb = tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))
        ld = ImageDraw.Draw(layer)
        ld.polygon([(x * k, y * k) for x, y in wedge], fill=rgb + (90 if small else 40,))   # (a faint trace)
        _line(ld, wedge + [(ox, oy)], k, colour, 12.0 if small else 6.0)
        if not small:                                                             # a range ring in the volume
            _line(ld, [(ox + 0.62 * VOLUME_LEN * math.cos(t), oy + 0.62 * VOLUME_LEN * math.sin(t)) for t in arc],
                  k, colour, 4.0)
        im.alpha_composite(layer)
    d = ImageDraw.Draw(im)
    r_hull = 8.6 * SHIP_PX * RADIUS_GAIN * gain                                   # the radiator wings, both sides
    for z0, z1, x1 in RADIATORS:
        xa, xb = _ship_pt(z0, 0.0)[0], _ship_pt(z1, 0.0)[0]
        out = r_hull + (x1 - RADIATOR_X0) * SHIP_PX
        for sgn in (1.0, -1.0):
            ya, yb = AXIS_Y - sgn * 0.5 * r_hull, AXIS_Y - sgn * out
            d.rectangle((xa * k, min(ya, yb) * k, xb * k, max(ya, yb) * k), fill=RADIATOR if small else BG,
                        outline=RADIATOR, width=round(3 * k))                     # (lines)
    top = [(_ship_pt(z, 0)[0], AXIS_Y - (AXIS_Y - _ship_pt(z, r)[1]) * gain) for z, r in PROFILE]
    hull = top + [(x, 2 * AXIS_Y - y) for x, y in reversed(top)]
    d.polygon([(x * k, y * k) for x, y in hull], fill=HULL if small else BG)
    if not small:
        _line(d, hull + [hull[0]], k, HULL, 5.0)                                  # the hull: a line
    spike = [(_ship_pt(-128.0 + (z + 128.0) * SPIKE_GAIN, 0)[0], AXIS_Y - (AXIS_Y - _ship_pt(z, r)[1]) * gain)
             for z, r in SPIKE]   # the engine:
    d.polygon([(x * k, y * k) for x, y in spike + [(x, 2 * AXIS_Y - y) for x, y in reversed(spike)]],  # an aerospike
              fill=SPIKE_COLOR)                                                   # (truncated), not a bell
    half = 2.3 * SHIP_PX * RADIUS_GAIN * (1.8 if small else 1.0)                  # the panels (4.6 m), tilted
    for side, colour in ((1.0, F1), (-1.0, F3)):
        cx, cy = ax, ay - side * r_station
        t = math.radians(TILT_DEG)
        dx, dy = half * math.cos(t), half * math.sin(t) * side
        _line(d, [(cx - dx, cy - dy), (cx + dx, cy + dy)], k, colour, 13.0 if small else 7.0)
    if not small:                                                                 # F2, seen from the front
        r = 6.0
        d.polygon([((ax + r * math.cos(math.radians(22.5 + 45 * i))) * k,
                    (ay + r * math.sin(math.radians(22.5 + 45 * i))) * k) for i in range(8)], fill=F2)
    im = im.rotate(ROLL_DEG, resample=Image.BICUBIC)                              # inclined, nose up to the right
    x0, y0, x1, y1 = im.getchannel("A").getbbox()                                 # then centred in the frame
    art = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    art.alpha_composite(im, (round((px - (x1 - x0)) / 2 - x0), round((px - (y1 - y0)) / 2 - y0)))
    base.paste(art, (0, 0), Image.composite(art.getchannel("A"), Image.new("L", (px, px), 0), clip))
    return base.resize((size, size), Image.LANCZOS)


# Radar Mission Player (user, 11 December 2026): the play of the radar seen as in its ship view: range rings around
# the ship (green, the ship view's colour), a search beam (blue, as the beams of the play), plots (yellow, the pending
# colour; one full and bigger, a confirmed plot) and the play symbol (white) in the lower right corner.
PLOT = "#ffd84a"
RINGS_C = (70.0, 186.0)                 # centre of the rings (the ship), on a 256 px canvas
RINGS_R = (52.0, 100.0, 148.0)
BEAM_DEG = (-62.0, -38.0)               # the beam's edges (screen angles, 0 = right, negative = up)
PLOTS = ((150.0, 92.0, 7.0), (176.0, 128.0, 6.0), (118.0, 70.0, 6.0), (190.0, 74.0, 11.0))   # x, y, radius


def draw_player(size: int) -> Image.Image:
    px = size * SS
    k = px / 256.0
    small = size < 48
    base, clip = _frame(px, k)
    art = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    cx, cy = RINGS_C
    # the beam: a wedge from the ship to the outer ring, translucent
    layer = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    a0, a1 = (math.radians(a) for a in BEAM_DEG)
    rb = RINGS_R[-1] + 30.0
    wedge = [(cx, cy)] + [(cx + rb * math.cos(a0 + (a1 - a0) * i / 16.0), cy + rb * math.sin(a0 + (a1 - a0) * i / 16.0))
                          for i in range(17)]
    rgb = tuple(int(BLUE[i:i + 2], 16) for i in (1, 3, 5))
    ld.polygon([(x * k, y * k) for x, y in wedge], fill=rgb + (110 if small else 50,))
    if not small:
        _line(ld, wedge + [wedge[0]], k, BLUE, 4.0)                               # its edges: lines
    art.alpha_composite(layer)
    d = ImageDraw.Draw(art)
    rings = RINGS_R[1:2] if small else RINGS_R
    for r in rings:                                                               # the range rings
        d.ellipse(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), outline=GREEN,
                  width=round((12.0 if small else 4.0) * k))
    rs = 14.0 if small else 10.0                                                  # the ship
    d.ellipse(((cx - rs) * k, (cy - rs) * k, (cx + rs) * k, (cy + rs) * k), fill=WHITE)
    for i, (x, y, r) in enumerate(PLOTS):                                         # the plots
        if small and i in (0, 2):
            continue
        r = r * (2.0 if small else 1.0)
        if i == len(PLOTS) - 1:                                                   # a confirmed plot: full, bigger
            d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=PLOT, outline=BG,
                      width=round(3 * k))
        else:
            d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=PLOT)
    # the play symbol, lower right, on a lit square key (the UI's keys) so it reads over the rings
    px0, py0, pr = 188.0, 190.0, 50.0 if small else 42.0
    d.rectangle(((px0 - pr) * k, (py0 - pr) * k, (px0 + pr) * k, (py0 + pr) * k), fill=KEY_FILL, outline=KEY_EDGE,
                width=round((10.0 if small else 6.0) * k))
    t = 0.55 * pr
    d.polygon([((px0 - 0.5 * t) * k, (py0 - 0.87 * t) * k), ((px0 + t) * k, py0 * k),
               ((px0 - 0.5 * t) * k, (py0 + 0.87 * t) * k)], fill=WHITE)
    base.paste(art, (0, 0), Image.composite(art.getchannel("A"), Image.new("L", (px, px), 0), clip))
    return base.resize((size, size), Image.LANCZOS)


ICONS = (("scenario_editor", draw), ("radar_mission_preparation", draw_prep), ("radar_mission_player", draw_player))


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for name, fn in ICONS:
        frames = {s: fn(s) for s in SIZES}
        frames[256].save(os.path.join(OUT, f"{name}.png"))
        frames[256].save(os.path.join(OUT, f"{name}.ico"), sizes=[(s, s) for s in SIZES],
                         append_images=[frames[s] for s in SIZES[:-1]])


if __name__ == "__main__":
    main()
