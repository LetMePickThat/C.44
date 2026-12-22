"""The view's constants: display parameters read from radar_system.toml, colours, sizes, the bodies' tables, the selection keys.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import math
import os
from radar.rf import geometry as cgeo
from infra.params import P
from ui.common import view3d as v3
from truth import ephemeris as eph, scenario as scn

FPS =int(P.get("tool.display.sim_fps"))
BOX_TEXT_S = float(P.get("tool.display.sim_box_text_s"))   # the data boxes' texts during the playback: at most once per this
BODY_SHAPES = {"SHIP": ("cylinder", 130.0, 15.0),   # the objects at their size in the 3D views: shape, length and
               "RV": ("cylinder", 1.5, 0.5),      # diameter, m; a cylinder along the nose (user, 8 November 2026)
               "DEBRIS": ("sphere", 1.0, 1.0), "DECOY": ("sphere", 1.0, 1.0)}
from ui.theme.tokens import VIEW_TEXT_PX as _TEXT_PX   # (one size for every text of the view: user 13 Dec 2026)
MARK_FONT = _TEXT_PX                             # events' labels: px at UI size 100 %
MARK_GROUP_PX = 8.0                               # ... of one kind, points this close on screen: one label (D, 8 Nov 2026)
DRAG_FLEET_HZ = 10.0                             # node drag: the whole preview drawn at most this often (D, 8 Nov 2026)
MESH_CACHE_MAX = 24                              # volumes' meshes kept (a gauge at 1 deg: up to ~130 000 cells)
MESH_RES_DEG = 1.0                              # the mission volumes' and range gauge's meshes (km), display only (D,
                                                 # 12 Nov 2026: at 0.5 deg 5 s and 800 000 triangles per instant on
                                                 # TEST_MOON_BASIC, at 1 deg 1.1 s and 4x fewer; the estimate keeps its grid)
APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))   # (the real computation runs there)
MAX_VIEW_MARGIN = float(P.get("tool.display.sim_max_view_margin"))   # farthest zoom out: the solar system (user)
FARTHEST_APHELION_KM = max(el[0] * (1.0 + el[1]) for el, _r in eph.PLANET_ELEMENTS.values()) * eph.AU_KM
MIN_CAMERA_KM = 1e-3 * float(P.get("tool.display.sim_min_camera_m"))   # nearest zoom in, to any focal point (user)
TURN_DEG_PX = v3.TURN_DEG_PX                      # mouse rotation (shared: ui/common/view3d.py)
SPEEDS = tuple(int(x) for x in P.get("tool.display.editor_play_speeds"))   # the Scenario Editor's playback speeds (audit 2 N16)
RADAR_SPEEDS = tuple(int(x) if float(x).is_integer() else float(x)
                     for x in P.get("tool.loop.play_speeds"))   # RMPv2 R5-min M13: with the radar layer on
VOL_REBUILD_DEG = 0.5                             # V5: a volume is turned in place, rebuilt past this turn of its frame
#   or this move of the central body seen from the ship (G1, user 10 November 2026: 5 deg let a volume low on the
#   horizon pass through the ground until the next rebuild; was 5)
RING_STEP_FRAC = 0.25                             # V4: range rings spaced this share of the visible half-height apart
RING_COVER = 1.1                                  # ... out to this x the farthest corner of the 3D view
RING_MIN_SIN_EL = 0.2                             # (a view almost in the rings' plane: at most 5 x the half-height)
RING_LABEL_OFF = 0.02                             # ring values beside the azimuth 0 and 180 lines, this x the half-height (D)
SPOKE_STEP_DEG = 45.0                             # ship view: azimuth spokes every this
SPOKE_LABEL_FRAC = 0.9                            # ... labelled at this x the visible half-height
RING_MAX = 60                                     # rings at most
RING_HYST = 2.0                                   # the rings' step kept while within this factor of the ideal one (D)
RING_POINTS = 121
RING_HIDDEN_DOT_PX = tuple(float(x) for x in P.get("tool.display.sim_ring_hidden_dot_px"))
RING_HIDDEN_BISECT = 12                           # the ends of a hidden arc refined to 2^-this of a ring's step (D)
RING_COLOR = "#4a5266"
PATH_MAX_PTS = 400                                # L3, global view: points of a whole-run path (trail, planned) at least
PATH_TURN_DEG = 1.0                               # ... finer, so that a path turns at most this per segment (user, 11
PATH_BUDGET_PTS = 400_000                         # Nov 2026: a longer scenario showed an orbit's segments again), within
                                                  # this many points for all the paths together (frame time)
# the live record (RTT-4): the paths' stride computed again only once the record grew by this factor since (it was
# computed again at every display refresh, 500 ms, over the whole record)
PATH_STRIDE_REGROW = float(P.get("tool.display.sim.path_stride_regrow"))
COAST_STEP_S = 10.0                               # L3: RK4 step of the orbital velocity vector's free fall, s (D)
COAST_STEPS = (20, 200)                           # ... its step count kept between these (smooth, 1000+ objects)
COAST_REUSE_S = 0.2           # the free falls propagated again at most this often, wall time (display speed, user
#                               12 December 2026: 1.4 ms a frame); between, read on the last propagation (D)
COAST_DV_TOL_KMS = 1e-3       # ... propagated again at once when a body's velocity leaves it by more (a burn) (D)
# the objects and their geometry (points, trajectories, trails, range projection) in the colour of their
# classification (user, 29 October 2026), the identity frames' colours of the symbology (tools/gen_symbols.py), both
# read from tool.display.identity_colors
IDENTITY_COLORS = v3.IDENTITY_COLORS                # (shared: ui/common/view3d.py)
if set(IDENTITY_COLORS) != set(scn.IDENTITIES):
    raise ValueError(f"tool.display.identity_colors: one colour per identity expected, {', '.join(scn.IDENTITIES)}")
OWNSHIP_IDENTITY = "friendly"                     # OWNSHIP is friendly (user): always drawn in that colour
SHIP_COLOR = IDENTITY_COLORS[OWNSHIP_IDENTITY]    # its point, trajectory and trail
KM_PER_MODEL_UNIT = 1e-3 / cgeo._M                # 1:1: the model's scene units to km (its true size)
# the view's options panel, background and text colours: shared with the mission preparation (ui/common/view3d.py)
BG_COLOR, TEXT_COLOR = v3.BG_COLOR, v3.TEXT_COLOR
# the widest Info lines of an object or the ship (side_width: the column fits them and the bodies' facts)
INFO_WIDEST = ("classification\tsuspect", "reference frame\tjupiter equator", "position x\t-1234567.890 km", "velocity x\t-12.34567 km/s",
               "block loss\t12.34 dB / pass", "rate x\t-12.345 deg/s", "range\t1234567.890 km", "Sun hidden\t100 %",
               "longitude of ascending node\t359.999 deg", "closest approach in\t> 12345.6 s (after the end)", "closest distance\t< 1234567.890 km",
               "radar cross section (Ku band)\t-123.4 dBsm")
SYMBOL_PX = v3.SYMBOL_PX                  # (the symbols' files: v3.symbol_dir(), the set in use)
SELECT_PX = float(P.get("tool.display.select_px"))  # px: the square around the selected body (user, 14 Dec 2026)
VIEW_KEY_H = float(P.get("tool.display.view_key_height_factor"))   # the "3D view" column's keys' height (U1-U2)
# multitracks (user, 29 October 2026): objects of one identity and class closer than this on screen (centre to
# centre, x the UI size) drawn as one symbol with a doubled outline, their number under it in the frame's colour
MULTITRACK_PX = float(P.get("tool.display.sim_multitrack_px"))
MULTITRACK_OFF_KM = float(P.get("tool.display.sim_multitrack_off_km"))   # ... none when zoomed in under this (user)
MT_COUNT_GAP_PX = 4.5                             # ... the number this far under the symbol (D)
MT_SEL = "<multi>"                                # a multitrack's selection key: MT_SEL + its members' ids, "|"
SELECT_COLOR = str(P.get("tool.display.select_color"))   # ... its colour (user, 14 Dec 2026: grey)
# box selection (user, 15 December 2026, B1-B9): a left drag over the view selects the radar tracks inside its box
BOX_SELECT_PX = float(P.get("tool.display.box_select_drag_px"))
BOX_SELECT_COLOR = str(P.get("tool.display.box_select_color"))
BOX_SELECT_FILL = float(P.get("tool.display.box_select_fill_alpha"))
TRACKS_SEL = "<tracks>"                           # several radar tracks' selection key: TRACKS_SEL + numbers, "|"
BODY_KNOT_S = 30.0                                # s of the run between two computations of the bodies' places
ORBIT_KEEP_PX = 0.25                              # px: a body's orbit moved less than this on screen stays as drawn
CLIP_EVERY = 15                                   # frames between two clipping computations, the camera still
# the data boxes kept apart (user, 1 November 2026, _place_boxes): (x, y) directions of the eight places, the first the
# usual one, right of the symbol
BOX_PLACES = ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1))
BOX_RINGS = 3                                     # ... tried at 1, 2, 3 times the symbol's distance
BOX_MAX_PLACED = 200                              # ... above this number of boxes, each stays beside its symbol
BOX_CHAR_W, BOX_LINE_H = 0.56, 1.2                # estimated width of a character, height of a line: x the font's size
BOX_PAD_PX, BOX_RETURN_PX = 4.0, 12.0             # free margin of a new place; of the usual place, to go back to it
NODE_BOX_PX = 70.0                                # half width kept free around the manoeuvre node
# the target and its marks (user, 1 November 2026): shapes in half widths, a NaN point lifts the pen
TARGET_PX = 92                                    # px: the four bars around the target's symbol (D)
MARK_PX = 20                                      # px: a node or closest-approach mark on a planned path (D)
_UP = (float("nan"), 0.0)
TARGET_BARS = ((0.0, 0.62), (0.0, 1.0), _UP, (0.0, -0.62), (0.0, -1.0), _UP,
               (0.62, 0.0), (1.0, 0.0), _UP, (-0.62, 0.0), (-1.0, 0.0))
NODE_UP = ((0.0, 1.0), (-0.87, -0.5), (0.87, -0.5), (0.0, 1.0))             # the target's nodes: triangles
NODE_DOWN = ((0.0, -1.0), (-0.87, 0.5), (0.87, 0.5), (0.0, -1.0))
EQ_NODE_UP = ((0.0, 1.0), (-0.7, 0.0), (0.0, -0.4), (0.7, 0.0), (0.0, 1.0))  # the equatorial nodes: kites
EQ_NODE_DOWN = ((0.0, -1.0), (-0.7, 0.0), (0.0, 0.4), (0.7, 0.0), (0.0, -1.0))
CPA_CROSS = ((-1.0, -1.0), (1.0, 1.0), _UP, (-1.0, 1.0), (1.0, -1.0))
LIVE_MARK = ((0.0, 1.0), (1.0, 0.0), (0.0, -1.0), (-1.0, 0.0), (0.0, 1.0))   # U6: an ownship manoeuvre to come
UI_SCALES, UI_SCALE_START, UI_BUTTON_PX = v3.UI_SCALES, v3.UI_SCALE_START, v3.UI_BUTTON_PX   # "UI size" (view3d)
PLAY_BUTTON_PX = 40                               # the width of the |<, play / pause and >| buttons, px
PLAY_BAR_LIFT_PX = 4                                   # the playback bar raised over the window's foot
BOX_GAP = 0.15                                    # data box: its gap to the symbol, share of the symbol's size (D)
CPA_LIVE_CHUNK = 64                               # live closest approaches: objects per vectorised pass (memory)
CPA_REFINE_ITER = 40                             # golden-section steps refining the closest approach between records
MUTED_COLOR = v3.MUTED_COLOR
EARTH_COLOR = "#4a78b5"
ATM_COLOR = "#8cc4ff"                             # the Earth's atmosphere: a halo seen at the limb
ATM_SHELLS = tuple(1.0 + 0.04 * (k / 10) ** 1.5 for k in range(1, 11))   # its shells' radii / the Earth's: denser
ATM_OPACITY = 0.07                                # at the surface, fading out (outermost ~250 km, exaggerated to be
                                                  # readable); the opacity of each shell
SUN_COLOR = "#e0a800"
SUN_HALO_R = float(P.get("tool.display.sim_sun_halo_r"))            # the Sun's halo: outer radius / the Sun's
SUN_HALO_OPACITY = float(P.get("tool.display.sim_sun_halo_opacity"))   # at the limb, exponential to 0 at the edge
SUN_HALO_SCALE = float(P.get("tool.display.sim_sun_halo_scale"))       # its e-folding length / the Sun's radius
SUN_LIMB_U = float(P.get("tool.display.sim_sun_limb_u"))               # limb darkening, linear coefficient
# the Sun as seen from space (user, 30 October 2026): the photosphere's warm white (~5772 K), the map's granulation
# kept at SUN_GRANULATION, darker and more orange toward the limb, a warm white glare around it
SUN_WHITE = (255, 244, 234)
SUN_GRANULATION = 0.15
SUN_LIMB_COLOR = (205, 105, 35)
SUN_GLARE_COLOR = (255, 238, 210)
# the Player's radar display ([tool.display.sim], moved out of the code 17 December 2026, values unchanged)
ALERT_COLOR = str(P.get("tool.display.sim.alert_color"))          # the radar layer's alerts (pace badge M4, drift M18)
PLOT_SIZE_PX = float(P.get("tool.display.sim.plot_size_px"))      # M12: a detection's dot (user, 10 December 2026)
CONFIRMED_SIZE_PX = float(P.get("tool.display.sim.confirmed_size_px"))   # gap E (E5): a confirmed plot, bigger
TRACK_SIZE_PX = float(P.get("tool.display.sim.track_size_px"))    # gap F: a track's dot
# Tactical display (user, 14 December 2026): a track's inner glyph is the CMS's most probable class from this
# probability on, the identity frame alone below it
TACTICAL_CLASS_MIN_PROB = float(P.get("tool.display.tactical_class_min_prob"))
# TACDISP-PLOTS (user, 14 December 2026): the radar display keys' states at start (tool.display.radar_*)
RADAR_KEYS_AT_START = {k: bool(P.get(f"tool.display.radar_{k}")) for k in
                       ("beams", "s_plots", "ku_plots", "s_plot_data", "ku_plot_data", "false_alarms")}
# VIEW-TOGGLES (user, 14 December 2026): TRUTH, RADAR DATA and TAC DISP, three independent keys (any combination but
# none); their states at start in the Player (SimView.set_view_keys); a view that never plays the radar (the Scenario
# Editor, the mission preparation) starts with TRUTH alone
VIEW_KEYS_AT_START = {"truth": bool(P.get("tool.display.view_truth_on")),
                      "radar": bool(P.get("tool.display.view_radar_data_on")),
                      "tactical": bool(P.get("tool.display.view_tac_disp_on"))}


DI_COLOR = str(P.get("tool.display.di_sphere_color"))        # the domain of interest (INT DOM, user 15 Dec 2026)
DI_OPACITY = float(P.get("tool.display.di_sphere_opacity"))
VOL_GREY = str(P.get("tool.display.sim.volume_grey"))   # a volume with the responsibility zones off (user, 12 Dec 2026)
PLAN_MARK_COLOR = str(P.get("tool.display.sim.plan_mark_color"))   # the changes of plan on the timeline (12 Dec 2026)
MODEL_NAMES = {"realtime": "REAL-TIME MODEL", "mission_plans": "MISSION PLANS", "light_online": "RULES LIGHT ONLINE"}
CONF_LOOK_COLOR = str(P.get("tool.display.sim.conf_look_color"))   # gap E (E5): the confirmation looks
BEAM_COLOR = str(P.get("tool.loop.beam_color"))     # M20: the search beams really transmitted (user, 10 December 2026)
BEAM_OPACITY = float(P.get("tool.loop.beam_opacity"))
BEAM_OUTLINE_OPACITY = float(P.get("tool.loop.beam_outline_opacity"))
# M20: a longer gap between two frames than the looks are kept by the engine: the instant alone (one definition)
RADAR_BOX_PERIOD_S = float(P.get("tool.display.sim.radar_box_period_s"))   # M17: RADAR STATUS refreshed at most this often
PLAYED_REFRESH_S = float(P.get("tool.display.sim.played_refresh_s"))      # the volumes' revisit played read this often
PLAY_HEAVY_S = float(P.get("tool.display.pmiss_play_heavy_s"))   # light playback: the volumes rebuilt at most this often (as scene_view)
MIN_IDLE_MS = int(P.get("tool.display.sim.min_idle_ms"))   # event-loop time kept between two frames (mouse live, playing)
REPEAT_FRAME_MAX_S = float(P.get("tool.display.sim.repeat_frame_max_s"))   # a frame equal to the last not drawn again, up to this long
AUTO_RENDER_HZ = float(P.get("tool.display.sim.auto_render_hz"))   # pyvistaqt's own render timer (0: off)
SIDEREAL_MONTH_S = 27.321661 * 86400.0            # the Moon's orbit drawn over one sidereal month
SIDEREAL_YEAR_S = 365.256363 * 86400.0            # the Earth's orbit around the Sun drawn over one sidereal year
# a celestial body selected shows its orbit and those of the bodies orbiting it (user, 29 October 2026; not for the
# scenario's objects): its parent, its period
BODY_PARENT = {"moon": ("earth", SIDEREAL_MONTH_S), "earth": ("sun", SIDEREAL_YEAR_S)}
BODY_ORBIT_POINTS = 361
FPS_FONT = _TEXT_PX                               # px: the frame-rate counter
DATA_FONT = _TEXT_PX                              # px: the objects' data boxes and the celestial bodies' names,
#                                                   one size (user, 30 October 2026), x the UI size
BODY_AMBIENT = 0.12                               # global view: a body's night side, share of its lit colour
BODY_ORBIT_NEAR = 61                               # ... its points about t, computed at each frame (D)
ORBIT_ALPHA = 0.7                                 # an orbit: its body's colour at this share over the background
ORBIT_MIN_PEAK = 170.0                            # an orbit's colour: its brightest channel at least this (D)
ORBIT_HUE_SHARE = 0.2                             # ... a coloured part of the map at least this share (D)
PROJ_ARC_DEG = 2.0                                # the arc to the range projection: one point per this many degrees
PROJ_ARC_PTS = (3, 91)                            # ... points per arc kept between (D)
# the lines told apart (user, 30 October 2026): a trail fades into the past, a planned trajectory dashed, the orbital
# velocity vector lighter with an arrowhead, the arcs to the range projection dotted (not dashed like a plan)
TRAIL_ALPHA = float(P.get("tool.display.sim_trail_alpha"))
TRAIL_STEP_S = float(P.get("tool.display.trail_step_s"))       # radar track trails: a point every this (T1)
TRAIL_SMOOTH_S = float(P.get("tool.display.trail_smooth_s"))   # ... each the mean of the estimates over this (T2)
PLANNED_DASH_PX = tuple(float(x) for x in P.get("tool.display.sim_planned_dash_px"))
PROJ_DOT_PX = tuple(float(x) for x in P.get("tool.display.sim_proj_dot_px"))
VEL_WHITE = float(P.get("tool.display.sim_vel_white"))
VEL_ARROW_PX = float(P.get("tool.display.sim_vel_arrow_px"))
VIEWS = (("global", "Global view", "Inertial, around the central body"),
         ("ship", "Ship view", "Around the ship, in the ship's frame: the world turns when the ship turns"),
         ("orbital", "Orbital view", "Around the ship, in its local orbital frame (X prograde, Y normal, Z radial): "
                                     "the ship's model turns, the objects keep their azimuth"))
# VIEW-COMMON (user, 14 December 2026, replaces each view its own settings of 30 October 2026): one set of display
# options common to the three views, the durations included ([tool.display.view_common]); each view keeps its own
# button colour and its ship axes (VIEW_OWN_KEYS, [tool.display.view_<mode>]; user, 14 December 2026). VIEW_PROFILES: each view's whole profile at start.
VIEW_COMMON = dict(P.section("tool.display.view_common"))
VIEW_PROFILES = {mode: dict(VIEW_COMMON, **P.section(f"tool.display.view_{mode}")) for mode, _text, _tip in VIEWS}
VIEW_COLORS = {mode: prof.pop("color") for mode, prof in VIEW_PROFILES.items()}
VIEW_OWN_KEYS = tuple(k for k in P.section("tool.display.view_global") if k != "color")
VIEW_BUTTON_IDLE = float(P.get("tool.display.sim_view_button_idle"))
ARROW_DEG = 25.0                                  # the arrowhead's wings from its shaft (D)
SCREEN_MARGIN = 1.2                               # dashes cut beyond this x the view's half-width and half-height
FOLLOW_MIN_KM = 50.0                              # "follow the ship": framed span at least this
FPS_SHOWN = [False]                               # the frame-rate counter shown (Tools > FPS counter, off at start)
TRIAD_FRAC = 0.03                                 # ship triad length, share of the camera distance
TEXTURE_DIR = cgeo.MOON_TEXTURE_PATH.parent       # assets/textures (equirectangular, 2:1)
TEXTURE_FILES = {"earth": "earth2.jpg", "moon": "moon.jpg", "sun": "sun.jpg"}   # the Earth: earth2 (user, 29 October 2026)
# the planets (user, 29 October 2026): positions truth/ephemeris.py, size, pole and rotation [sim.planets], textures
# <name>.jpg (Saturn's rings saturn_rings.png); too small on screen, a dot and their name
PLANET_NAMES = {"Mercury": "mercury", "Venus": "venus", "Mars": "mars", "Jupiter": "jupiter", "Saturn": "saturn",
                "Uranus": "uranus", "Neptune": "neptune", "Pluto": "pluto"}
PLANET_DATA = {k: dict(P.get(f"sim.planets.{k}")) for k in PLANET_NAMES.values()}
PLANET_MARK_PX = float(P.get("tool.display.sim_planet_mark_px"))
VOL_SIL_PX = float(P.get("tool.display.sim_volume_silhouette_px"))   # a whole volume's silhouette (user, 12 Dec 2026)
VOL_SIL_COLOR = str(P.get("tool.display.sim_volume_silhouette_color"))
VOL_AMBIENT = float(P.get("tool.display.sim_volume_ambient"))   # a whole volume lit softly (user, 12 Dec 2026)
VOL_DIFFUSE = float(P.get("tool.display.sim_volume_diffuse"))
VOL_EDGE_DEG = float(P.get("tool.display.sim_volume_edge_deg"))   # a fold this sharp is a volume's limit
VOL_SIL_CELLS = 8000                                 # the silhouette computed on at most so many triangles
PLANET_DOT_PX = 5.0                               # ... the dot's size, px (D)
PLANET_COLORS = {"mercury": "#a8a29a", "venus": "#e8d6a8", "mars": "#d2694a", "jupiter": "#d8b98c",
                 "saturn": "#e3cf96", "uranus": "#9fd9e0", "neptune": "#5b7fe0", "pluto": "#c8b49a",
                 "sun": "#e0a800", "earth": "#4a78b5", "moon": "#bfbfbf"}   # (D; the Sun, the Earth, the Moon too)
SATURN_RINGS_KM = tuple(float(x) for x in P.get("tool.display.sim_saturn_rings_km"))
BODY_PARENT.update({p: ("sun", SIDEREAL_YEAR_S * eph.PLANET_ELEMENTS[p][0][0] ** 1.5)    # (Kepler: P ~ a^1.5)
                    for p in PLANET_NAMES.values()})
BODY_PARENT.update({m: (el["planet"], float(el["period_d"]) * 86400.0) for m, el in eph._MOONS.items()})
NEAR_FRAC = 0.01                                  # near clipping plane at least this x the camera distance
NEAR_TOL = 1e-15                                  # near / far clipping ratio: Pluto's orbit drawn, the ship at 50 m
# logarithmic depth (user, 30 October 2026): no near plane serves both the ship at 50 m and Saturn at 60 000 km (a linear
# depth buffer told neither its rings from the planet nor a path from a body); bounds in km, 1 mm to beyond Pluto
LOG_DEPTH_NEAR_KM, LOG_DEPTH_FAR_KM = 1e-6, 1e11
LOG_DEPTH_GLSL = (f"gl_FragDepth = clamp(log(1.0 / (gl_FragCoord.w * {LOG_DEPTH_NEAR_KM:e})) / "
                  f"{math.log(LOG_DEPTH_FAR_KM / LOG_DEPTH_NEAR_KM):f}, 0.0, 1.0);\n")
                                                  # (bodies drawn front faces only: no self-occlusion far away)
# the major moons (user, 29 October 2026): positions truth/ephemeris.py ([sim.moons], JPL mean elements), spheres of
# their mean radius in a colour of their own (Phobos: its shape model, assets/models/Phobos.obj, and its map); a
# moon drawn as a dot only once it parts from its planet's on screen (MOON_PART_PX)
MOON_NAMES = {n.capitalize(): n for n in eph.MOON_NAMES}
MOON_DATA = {n: dict(eph._MOONS[n]) for n in eph.MOON_NAMES}
MOON_PART_PX = 12.0                               # px: a moon's dot (and name) only this far from its planet's (D)
# CEL OBJS PART (user, 13 December 2026): the wire spheres in hues the interface never uses (not the volumes' grey,
# the faces' blue / orange / green, the identities, the plots' yellow, the tracks' cyan / magenta, the keys): rose
# for the Sun, lavender for the Earth and the planets, sand for the Moon and the moons (D)
WIRE_COLORS = {"sun": "#d47fa6", "earth": "#9d8ee0", "moon": "#c2a173"}
WIRE_PLANET, WIRE_MOON = "#9d8ee0", "#c2a173"
WIRE_STEP_DEG = 15.0                              # CEL OBJS PART: the wire spheres' grid (user, 13 Dec 2026; D)
MOON_COLOR = "#b4b0aa"                            # (D) and a few of their own:
MOON_COLORS = {"io": "#e3cf6a", "europa": "#e6dfd0", "ganymede": "#a99d8f", "callisto": "#6f665c",
               "titan": "#d9a45a", "enceladus": "#f2f2f2", "iapetus": "#8f7f6c", "triton": "#d3c4bb",
               "charon": "#a39e98", "phobos": "#8a7d70", "deimos": "#a29484"}
MODEL_DIR = cgeo.MOON_TEXTURE_PATH.parent.parent / "models"
# the moons drawn by their shape model (assets/models/<Name>.obj, km): the model's axes taken as the body frame's
# (IAU: X the long axis, toward the planet; Z the pole, the short axis), checked on each model, 29 October 2026
# (axes: the model's columns taken as X, Y, Z, or "principal": its long, middle, short axes; scale: None, km,
# or "radius": to the moon's mean radius)
SHAPE_MODELS = {"phobos": ("Phobos.obj", (2, 0, 1), None),       # the model: Z long, Y short (Stickney at 49 W)
                "deimos": ("Deimos.obj", (0, 1, 2), None),       # the model in the IAU frame already
                "amalthea": ("Amalthea.obj", (0, 1, 2), None),   # Stooke (PDS): X long, Z short, km
                "thebe": ("Thebe.obj", (0, 1, 2), None),
                "larissa": ("Larissa.obj", (0, 1, 2), None),
                "hyperion": ("Hyperion.obj", "principal", None),  # Thomas (PDS): chaotic rotation, axes by convention
                # (its map laid in the model's frame: its great crater on the model's deepest basin)
                "iapetus": ("Iapetus.obj", (0, 1, 2), "radius")}  # Schenk: unit radius ~1.45, Z the pole (its ridge)
TEXTURE_MAX_PX = 8192                                     # a map wider than this read at this width (the GPU)
# the maps' longitudes (user's maps, checked on known features, 29 October 2026): (east longitude of the left edge,
# 1: east to the right / -1: west to the right); the others: -180, east to the right (0 at the centre)
MAP_LON = {**{n: (0.0, 1) for n in ("io", "europa", "mimas", "enceladus", "tethys", "dione", "rhea", "titan",
                                    "iapetus")}}      # 0 to 360 E from the left: Pele, Loki; Herschel, Odysseus, Xanadu
# (Ganymede, Callisto, Phobos: the default, checked on Galileo Regio and Osiris, Valhalla, Stickney)
PLANET_COLORS.update({n: MOON_COLORS.get(n, MOON_COLOR) for n in MOON_DATA})   # (their dots)
BODY_NAMES = {"Earth": "earth", "Moon": "moon", "Sun": "sun", **PLANET_NAMES, **MOON_NAMES}   # the bodies to centre on
OWNSHIP = "<ship>"                                # the ship's key in the views (row "ship" of the truth), apart
                                                  # from any object id; shown under its scenario name (own_name())
CENTRAL = "central body"
DYN = "dyn_"                                      # prefix of the actors redrawn at every frame
CLICK_PX = 15.0                                   # a click picks the body drawn within this (pixels)
VOL = "vol_"                                      # prefix of the mission-volume actors


TRACK_SEL = "<track>"                             # a radar track's selection key: TRACK_SEL + its number (user 13 Dec)
LINK_SEL = "<link>"                               # a data-link friendly object's selection key: LINK_SEL + its link number (UL-INFO)
BODY_SEL = "<body>"                               # a celestial body's selection key: BODY_SEL + its name
CELESTIAL_INFO = TEXTURE_DIR.parent / "celestial_info.json"   # the Info box of a body (display only)
