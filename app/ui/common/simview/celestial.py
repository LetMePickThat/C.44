"""The celestial bodies' data: colours (from their maps, cached), map pixels prefetched, textures, meshes, rotation matrices, the atmosphere, the Sun's halo and limb.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from typing import Optional, Tuple
import numpy as np
import pyvista as pv
from radar.rf import frames, geometry as cgeo
from infra.params import P
from truth import ephemeris as eph, geometry as sgeo, scenario as scn
from pathlib import Path
from infra.paths import cache_path
from ui.common.simview.constants import (
    ATM_COLOR, ATM_OPACITY, ATM_SHELLS, BG_COLOR, EARTH_COLOR, MAP_LON, MODEL_DIR, MOON_COLOR, MOON_COLORS,
    ORBIT_ALPHA, ORBIT_HUE_SHARE, ORBIT_MIN_PEAK, PLANET_COLORS, PLANET_NAMES, SATURN_RINGS_KM, SHAPE_MODELS,
    SUN_GLARE_COLOR, SUN_GRANULATION, SUN_HALO_OPACITY, SUN_HALO_R, SUN_HALO_SCALE, SUN_LIMB_COLOR, SUN_LIMB_U,
    SUN_WHITE, TEXTURE_DIR, TEXTURE_FILES, TEXTURE_MAX_PX,
)
from ui.common.simview.util import _rgb


@lru_cache(maxsize=None)
def _unit_shape(kind: str) -> Tuple[np.ndarray, np.ndarray]:
    """(points (p, 3), triangles (f, 3)) of a shape of length and diameter 1 along +Z, centred on the origin."""
    if kind == "cylinder":
        m = pv.Cylinder(center=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), radius=0.5, height=1.0, resolution=16)
    else:
        m = pv.Sphere(radius=0.5, theta_resolution=12, phi_resolution=8)
    m = m.triangulate().clean()
    return np.asarray(m.points, float), m.faces.reshape(-1, 4)[:, 1:].copy()


def _quat_z(q: np.ndarray) -> np.ndarray:
    """(n, 3) the body Z axis in ICRF of Hamilton quaternions [w, x, y, z] (n, 4) body -> ICRF."""
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    return np.c_[2.0 * (x * z + w * y), 2.0 * (y * z - w * x), 1.0 - 2.0 * (x * x + y * y)]


def eph_sun_radius_km() -> float:
    return sgeo.SUN_RADIUS_KM


COLOR_CACHE = Path(cache_path("ui", "orbit_colors.json"))   # E2: the maps' dominant colours (local, not in the repository)
_COLOR_DISK: Optional[dict] = None


def _color_key(body: str, path) -> str:
    """What a cached colour depends on: the map (name, size, date) and the rule's values."""
    st = path.stat()
    plain = PLANET_COLORS.get(body, MOON_COLORS.get(body, ""))
    return f"{body}|{path.name}|{st.st_size}|{st.st_mtime_ns}|{ORBIT_MIN_PEAK}|{ORBIT_HUE_SHARE}|{plain}"


@lru_cache(maxsize=None)
def _body_color(body: str) -> str:
    """_body_color_of, read from COLOR_CACHE when its map has not changed (E2, user 8 November 2026: the 51 maps
    decoded for their colour cost 0.8 s of a scenario's opening)."""
    global _COLOR_DISK
    path = TEXTURE_DIR / TEXTURE_FILES.get(body, f"{body}.jpg")
    if not path.exists():
        return _body_color_of(body)
    if _COLOR_DISK is None:
        try:
            with open(COLOR_CACHE, encoding="utf-8") as fh:
                _COLOR_DISK = dict(json.load(fh))
        except (OSError, ValueError, TypeError):
            _COLOR_DISK = {}
    key = _color_key(body, path)
    got = _COLOR_DISK.get(key)
    if isinstance(got, str):
        return got
    col = _body_color_of(body)
    _COLOR_DISK = {k: v for k, v in _COLOR_DISK.items() if not k.startswith(f"{body}|")}
    _COLOR_DISK[key] = col
    try:                                             # (best effort: a read-only folder only costs the time)
        tmp = f"{COLOR_CACHE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_COLOR_DISK, fh, indent=0, sort_keys=True)
        os.replace(tmp, COLOR_CACHE)
    except OSError:
        pass
    return col


def _body_color_of(body: str) -> str:
    """A body's dominant colour (its orbit's, user 30 October 2026): of its map's eight colours (median cut; a mean
    washes them out: the Earth's came out grey), the most frequent coloured one, else its plain colour; brightened up to
    ORBIT_MIN_PEAK on its brightest channel to stand out on the black."""
    path = TEXTURE_DIR / TEXTURE_FILES.get(body, f"{body}.jpg")
    rgb = None
    if path.exists():
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        im = Image.open(path)
        im.draft("RGB", (256, 128))
        q = im.convert("RGB").resize((128, 64)).quantize(colors=8)
        pal = q.getpalette()
        counts = sorted(q.getcolors(), reverse=True)                # (count, index), most frequent first
        total = float(sum(c for c, _i in counts))

        def sat(i):
            c = np.array(pal[3 * i:3 * i + 3], float)
            return (c.max() - c.min()) / max(c.max(), 1.0)
        # a coloured part over ORBIT_HUE_SHARE of the map before a grey or white one (the Earth: its oceans, not its
        # clouds); else the most frequent
        hue = [i for c, i in counts if sat(i) > 0.2 and c / total >= ORBIT_HUE_SHARE]
        idx = hue[0] if hue else counts[0][1]
        rgb = np.array(pal[3 * idx:3 * idx + 3], float)
        if sat(idx) < 0.12 and body in PLANET_COLORS:       # a grey map (the Earth's earth2, Titan's radar one):
            rgb = None                                       # its plain colour (blue, orange) says it better
    if rgb is None:
        col = PLANET_COLORS.get(body, MOON_COLORS.get(body, EARTH_COLOR if body == "earth" else MOON_COLOR))
        rgb = np.array(_rgb(col), float)
    peak = max(float(rgb.max()), 1.0)
    if peak < ORBIT_MIN_PEAK:
        rgb = rgb * ORBIT_MIN_PEAK / peak
    return "#%02x%02x%02x" % tuple(int(round(min(255.0, x))) for x in rgb)


@lru_cache(maxsize=None)
def _orbit_line_color(body: str) -> str:
    """The colour an orbit is drawn in: its body's at ORBIT_ALPHA over the background, drawn opaque (user, 8 November
    2026: the orbits flickered as the view turned. A translucent line goes through VTK's order-independent
    translucency, outside the window's multisampling: 1 px stairs without antialiasing that crawled at each step of
    a rotation; opaque, the multisampling smooths it, 9 grey levels across the line instead of 1)."""
    c, bg = np.array(_rgb(_body_color(body)), float), np.array(_rgb(BG_COLOR), float)
    return "#%02x%02x%02x" % tuple(int(round(x)) for x in ORBIT_ALPHA * c + (1.0 - ORBIT_ALPHA) * bg)


def _has_texture(body: str) -> bool:
    return (TEXTURE_DIR / TEXTURE_FILES.get(body, f"{body}.jpg")).exists() or body == "moon"


_PIX: dict = {}                                   # E3: maps being decoded ahead, by key ("sun" its photosphere)
_PIX_POOL = None
PREFETCH_WORKERS = 4                              # E3: maps decoded at once (D)


def _map_pixels(body: str) -> Optional[np.ndarray]:
    """A body's map in RGB (an indexed or transparent map would draw wrong), at most TEXTURE_MAX_PX wide; None: no
    map file."""
    path = TEXTURE_DIR / TEXTURE_FILES.get(body, f"{body}.jpg")
    if not path.exists():
        return None
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    if im.width > TEXTURE_MAX_PX:
        im.draft("RGB", (TEXTURE_MAX_PX, TEXTURE_MAX_PX // 2))      # (a JPEG decoded at a smaller scale)
        if im.width > TEXTURE_MAX_PX:
            im = im.resize((TEXTURE_MAX_PX, max(1, round(im.height * TEXTURE_MAX_PX / im.width))), Image.BILINEAR)
    return np.asarray(im.convert("RGB"))


def _sun_pixels() -> Optional[np.ndarray]:
    """The Sun's map as the photosphere seen from space: its warm white, the map's granulation kept as at most
    SUN_GRANULATION toward the limb's warmer colour (the map's orange washed out)."""
    path = TEXTURE_DIR / TEXTURE_FILES["sun"]
    if not path.exists():
        return None
    from PIL import Image
    a = np.asarray(Image.open(path).convert("L"), float)
    g = (a - a.mean()) / max(a.std(), 1e-6)                # granulation, unit contrast
    k = np.clip(SUN_GRANULATION * (1.0 - np.clip(g, -2.0, 2.0) / 2.0) / 2.0, 0.0, SUN_GRANULATION)
    white, warm = np.array(SUN_WHITE, float), np.array(SUN_LIMB_COLOR, float)
    return (white + k[..., None] * (warm - white)).clip(0, 255).astype(np.uint8)   # (its dimmer parts warmer, not grey)


def prefetch_maps() -> None:
    """E3 (user, 8 November 2026: 1.5 s of a scenario's opening decoding maps one after the other): the maps the
    global view puts on at once (the Earth, the Moon, the Sun, the planets) decoded in background threads, several at
    a time, from the moment the view is created; each taken (and forgotten here) when first drawn. Once."""
    global _PIX_POOL
    if _PIX_POOL is not None:
        return
    from concurrent.futures import ThreadPoolExecutor
    _PIX_POOL = ThreadPoolExecutor(max_workers=PREFETCH_WORKERS, thread_name_prefix="maps")
    _PIX["sun"] = _PIX_POOL.submit(_sun_pixels)
    for b in ("earth", "moon", *PLANET_NAMES.values()):
        _PIX[b] = _PIX_POOL.submit(_map_pixels, b)


def stop_prefetch() -> None:
    """The maps not yet decoded dropped and the decoding threads let go (a view's window closes: the next map read
    decodes it then, _pixels). A map under way finishes in its thread; nothing new is started."""
    if _PIX_POOL is None:
        return
    for key in [k for k, f in _PIX.items() if not f.running() and not f.done()]:
        _PIX.pop(key, None)
    _PIX_POOL.shutdown(wait=False, cancel_futures=True)


def _pixels(key: str) -> Optional[np.ndarray]:
    """A map's pixels: decoded ahead (waited for if under way), else now."""
    fut = _PIX.pop(key, None)
    if fut is not None:
        try:
            return fut.result()
        except Exception:                            # noqa: BLE001 -- decoded again here, its error shown as before
            pass
    return _sun_pixels() if key == "sun" else _map_pixels(key)


@lru_cache(maxsize=None)
def _texture(body: str) -> Optional[pv.Texture]:
    """Equirectangular texture of a body (TEXTURE_DIR/TEXTURE_FILES[body]; the Moon falls back on the procedural
    one), read once (_map_pixels, decoded ahead by prefetch_maps for the bodies drawn at once); repeated (a shape
    model's seam triangles reach past u = 1)."""
    path = TEXTURE_DIR / TEXTURE_FILES.get(body, f"{body}.jpg")
    if path.exists():
        tex = pv.Texture(_pixels(body))                                  # (pyvista: the first row at the top)
    elif body == "moon":
        tex = pv.Texture(cgeo.moon_texture())
    else:
        return None
    tex.interpolate = True
    tex.mipmap = True
    tex.repeat = True
    return tex


@lru_cache(maxsize=None)        # (user, 13 December 2026: the moons' map edges make more than 8 keys, rebuilt each switch)
def _body_mesh(radius_km: float, n_lon: int = 180, n_lat: int = 90, lon_left: float = -180.0,
               sense: int = 1) -> pv.PolyData:
    """Sphere in the body-fixed frame (Z the pole, X the prime meridian) with equirectangular texture coordinates:
    u = sense (longitude east - lon_left) / 360 (MAP_LON: the map's left edge at lon_left, east to the right for
    sense 1, west for -1; by default -180, east to the right), v = (latitude + 90) / 180 (north at the top)."""
    lon = np.radians(np.linspace(-180.0, 180.0, n_lon + 1))
    lat = np.radians(np.linspace(-90.0, 90.0, n_lat + 1))
    lo, la = np.meshgrid(lon, lat, indexing="ij")
    pts = radius_km * np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1).reshape(-1, 3)
    uv = np.stack([sense * (np.degrees(lo) - lon_left) / 360.0, (np.degrees(la) + 90.0) / 180.0],
                  axis=-1).reshape(-1, 2)                     # (continuous across the map's edge: texture repeat)
    i, j = np.meshgrid(np.arange(n_lon), np.arange(n_lat), indexing="ij")
    a = (i * (n_lat + 1) + j).ravel()
    quads = np.stack([np.full(a.size, 4), a, a + n_lat + 1, a + n_lat + 2, a + 1], axis=1).ravel()
    mesh = pv.PolyData(pts, faces=quads)
    mesh.active_texture_coordinates = uv
    return mesh.compute_normals(auto_orient_normals=True)


def _phobos_mesh() -> Optional[pv.PolyData]:
    return _shape_mesh("phobos")


@lru_cache(maxsize=None)                          # (asked for every moon at every frame: all kept)
def _shape_mesh(name: str) -> Optional[pv.PolyData]:
    """A moon's shape model (km, SHAPE_MODELS) in its body frame (IAU: X its long axis, toward its planet; Z its pole,
    the short axis), centred on its centroid, with an equirectangular mapping of its map computed from the shape
    (planetocentric longitude east from X, latitude: the models' own coordinates do not make one map); the triangles
    across the 180 deg meridian split there. None without a model (a sphere then)."""
    if name not in SHAPE_MODELS or not (MODEL_DIR / SHAPE_MODELS[name][0]).exists():
        return None
    m = pv.read(str(MODEL_DIR / SHAPE_MODELS[name][0])).triangulate()
    _file, axes, scale = SHAPE_MODELS[name]
    p = np.asarray(m.points, float)
    p = p - p.mean(axis=0)
    native = p                                               # (its map: laid in the model's own frame)
    if axes == "principal":                                  # its long, middle, short axes as X, Y, Z
        w, vec = np.linalg.eigh(np.cov(p.T))
        vec = vec[:, np.argsort(w)[::-1]]
        if np.linalg.det(vec) < 0:
            vec[:, 2] = -vec[:, 2]
        p = p @ vec
    else:
        p = p[:, list(axes)]
        native = p                                           # (a body frame by its axes: the map's too)
    if scale == "radius":                                    # (a model of unit size: at the moon's mean radius)
        p = p * float(eph._MOONS[name]["radius_km"]) / float(np.linalg.norm(p, axis=1).mean())
    faces = m.faces.reshape(-1, 4)[:, 1:]
    tri = p[faces].reshape(-1, 3)                            # one point per corner: each triangle its own UVs
    src = native[faces].reshape(-1, 3)
    d = src / np.linalg.norm(src, axis=1)[:, None]
    lon = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
    left, sense = MAP_LON.get(name, (-180.0, 1))
    u = ((sense * (lon - left) / 360.0) % 1.0).reshape(-1, 3)
    v = (np.degrees(np.arcsin(np.clip(d[:, 2], -1.0, 1.0))) + 90.0) / 180.0
    wrap = u.max(axis=1) - u.min(axis=1) > 0.5               # across the seam: its small u past 1 (texture repeat)
    u[wrap] = np.where(u[wrap] < 0.5, u[wrap] + 1.0, u[wrap])
    n = len(faces)
    out = pv.PolyData(tri, faces=np.hstack([np.full((n, 1), 3), np.arange(3 * n).reshape(-1, 3)]).ravel())
    out.active_texture_coordinates = np.c_[u.ravel(), v]
    return out.compute_normals(split_vertices=False, auto_orient_normals=True)


def _synchronous_matrix(rel: np.ndarray, vel: np.ndarray) -> np.ndarray:
    """Body-fixed -> ICRF of a moon locked on its planet: X toward the planet, Z along its orbit's normal."""
    x = -rel / np.linalg.norm(rel)
    z = np.cross(rel, vel)
    z = z / np.linalg.norm(z)
    return np.column_stack([x, np.cross(z, x), z])


@lru_cache(maxsize=1)
def _rings_mesh() -> pv.PolyData:
    """Saturn's rings in its equatorial plane (km), the texture across them from the inner to the outer edge."""
    ring = pv.Disc(inner=SATURN_RINGS_KM[0], outer=SATURN_RINGS_KM[1], r_res=1, c_res=180)
    r = np.linalg.norm(ring.points[:, :2], axis=1)
    ring.active_texture_coordinates = np.c_[(r - SATURN_RINGS_KM[0]) / (SATURN_RINGS_KM[1] - SATURN_RINGS_KM[0]),
                                            np.full(len(r), 0.5)]
    return ring


@lru_cache(maxsize=1)                             # (read once: user, 13 December 2026, faster view switches)
def _rings_texture() -> Optional[pv.Texture]:
    path = TEXTURE_DIR / "saturn_rings.png"
    if not path.exists():
        return None
    tex = pv.Texture(str(path))
    tex.interpolate = True
    return tex


def _earth_matrix(epoch, t_s: float) -> np.ndarray:
    """Earth-fixed -> ICRF: a turn by the Greenwich mean sidereal time about the pole (ICRF Z, as the propagation,
    P2; IAU 1982 GMST, UT1 taken as UTC)."""
    d = ((epoch - eph._J2000).total_seconds() + t_s) / 86400.0
    th = math.radians((280.46061837 + 360.98564736629 * d) % 360.0)
    c, s = math.cos(th), math.sin(th)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


SUN_ROTATION = dict(P.get("sim.sun_rotation"))     # IAU pole and prime meridian of the Sun


def _sun_matrix(epoch, t_s: float) -> np.ndarray:
    """Sun-fixed -> ICRF (user, 29 October 2026: the bodies turn on themselves)."""
    return _iau_matrix(SUN_ROTATION, epoch, t_s)


def _iau_matrix(rot: dict, epoch, t_s: float) -> np.ndarray:
    """Body-fixed -> ICRF of a body with an IAU rotation (the Sun, the planets): Z the IAU pole, X the prime meridian
    W = w0 + rate x days from J2000 (IAU WGCCRE: R = Rz(ra0 + 90) Rx(90 - dec0) Rz(W))."""
    d = ((epoch - eph._J2000).total_seconds() + t_s) / 86400.0
    a = math.radians(float(rot["pole_ra_deg"]) + 90.0)
    b = math.radians(90.0 - float(rot["pole_dec_deg"]))
    w = math.radians((float(rot["w0_deg"]) + float(rot["rate_deg_day"]) * d) % 360.0)

    def rz(x):
        c, s = math.cos(x), math.sin(x)
        return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])

    cb, sb = math.cos(b), math.sin(b)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cb, -sb], [0.0, sb, cb]])
    return rz(a) @ rx @ rz(w)


def _moon_matrix(moon_geo_km: np.ndarray) -> np.ndarray:
    """Moon-fixed -> ICRF: Z the IAU pole of [sim.bodies], X (longitude 0) toward the Earth (synchronous rotation,
    librations left out)."""
    b = scn.bodies()["moon"]
    z = frames.unit(float(b["pole_ra_deg"]), float(b["pole_dec_deg"]))
    x = -moon_geo_km - (-moon_geo_km @ z) * z
    x = x / np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], axis=1)


def _add_atmosphere(p, name: str):
    """The Earth's atmosphere: translucent shells (ATM_SHELLS x a unit radius, placed by the Earth's matrix) drawn
    by their far (inner) faces only, so the Earth hides their middle and they show as a halo at the limb, brighter
    at the surface where they overlap."""
    return p.add_mesh(_atm_mesh(), color=ATM_COLOR, opacity=ATM_OPACITY, lighting=False, culling="front", name=name,
                      render=False)


@lru_cache(maxsize=1)                             # (merged once: user, 13 December 2026, faster view switches)
def _atm_mesh() -> pv.PolyData:
    return pv.merge([_body_mesh(k) for k in ATM_SHELLS])


def _add_sun_halo(p, name: str):
    """The Sun's halo, its glare (user, 29 then 30 October 2026): a ring from the solar radius to SUN_HALO_R x it
    (unit radius, placed and scaled by _place_halo), always facing the camera (vtkFollower), in SUN_GLARE_COLOR, its
    opacity SUN_HALO_OPACITY at the limb falling exponentially (SUN_HALO_SCALE) to 0 at its edge; the Sun's near half
    hides its middle. Not pickable (the clicks pick the disc)."""
    from vtkmodules.vtkRenderingCore import vtkFollower, vtkPolyDataMapper
    ring = pv.Disc(inner=1.0, outer=SUN_HALO_R, r_res=40, c_res=96)
    r = np.linalg.norm(ring.points[:, :2], axis=1)
    end = math.exp(-(SUN_HALO_R - 1.0) / SUN_HALO_SCALE)
    alpha = SUN_HALO_OPACITY * np.clip((np.exp(-(r - 1.0) / SUN_HALO_SCALE) - end) / (1.0 - end), 0.0, 1.0)
    rgb = np.array(SUN_GLARE_COLOR, float)
    ring.point_data.set_scalars(np.column_stack([np.tile(rgb, (len(r), 1)), 255.0 * alpha]).astype(np.uint8), "rgba")
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(ring)
    mapper.SetColorModeToDirectScalars()
    act = vtkFollower()
    act.SetMapper(mapper)
    act.SetCamera(p.camera)
    act.GetProperty().LightingOff()
    p.add_actor(act, name=name, reset_camera=False, render=False)
    act.PickableOff()                              # after add_actor, which sets it pickable
    return act


def _add_sun_limb(p, name: str):
    """The Sun's limb darkening (user, 30 October 2026): a disc over the Sun's face, facing the camera (vtkFollower),
    in SUN_LIMB_COLOR with the opacity u (1 - mu), mu = sqrt(1 - (r/R)^2), I(mu) = 1 - u (1 - mu) the visible's
    linear law; placed by _place_limb in front of the Sun, at the radius of its outline. Not pickable."""
    from vtkmodules.vtkRenderingCore import vtkFollower, vtkPolyDataMapper
    disc = pv.Disc(inner=0.0, outer=1.0, r_res=40, c_res=96)
    r = np.clip(np.linalg.norm(disc.points[:, :2], axis=1), 0.0, 1.0)
    alpha = SUN_LIMB_U * (1.0 - np.sqrt(1.0 - r * r))
    rgb = np.array(SUN_LIMB_COLOR, float)
    disc.point_data.set_scalars(np.column_stack([np.tile(rgb, (len(r), 1)), 255.0 * alpha]).astype(np.uint8), "rgba")
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(disc)
    mapper.SetColorModeToDirectScalars()
    act = vtkFollower()
    act.SetMapper(mapper)
    act.SetCamera(p.camera)
    act.GetProperty().LightingOff()
    p.add_actor(act, name=name, reset_camera=False, render=False)
    act.PickableOff()
    return act


def _place_limb(p, act, centre, radius_km: float) -> None:
    """The limb disc in front of the Sun (toward the camera, at its near point), at the radius of the Sun's outline
    seen from there (it hides nothing in front of the Sun: a body between stays over it)."""
    c = np.asarray(centre, float)
    cam = np.asarray(p.camera.GetPosition())
    to_cam = cam - c
    d = float(np.linalg.norm(to_cam))
    if d <= radius_km:
        act.SetVisibility(False)
        return
    u = to_cam / d
    front = c + u * radius_km * 0.999                     # (just behind the near point: no fight with the sphere)
    r_out = (d - radius_km) * radius_km / math.sqrt(d * d - radius_km * radius_km)
    act.SetCamera(p.camera)
    act.SetPosition(*(float(x) for x in front))
    act.SetScale(float(r_out))


@lru_cache(maxsize=1)
def _sun_texture() -> Optional[pv.Texture]:
    """The Sun's map as the photosphere seen from space: its warm white, the map's granulation kept as at most
    SUN_GRANULATION toward the limb's warmer colour (the map's orange washed out)."""
    img = _pixels("sun")
    if img is None:
        return None
    tex = pv.Texture(img)
    tex.interpolate = True
    tex.mipmap = True
    return tex


def _place_halo(p, act, centre, radius_km: float) -> None:
    """The halo around the Sun drawn at centre with radius_km (its scene units)."""
    act.SetCamera(p.camera)
    act.SetPosition(*(float(x) for x in centre))
    act.SetScale(float(radius_km))
