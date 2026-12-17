#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SIM_VIEW -- the 3D views and the playback of the global simulator, on the right of the Scenario tab (roadmap phase 6,
passes S6 and S7; framing V1-V5 and L1-L6 validated by the user on 29 October 2026, block F of 28 October).

  V1 one plotter, a selector Global view / Ship view;
  V2 "Propagate" in a background thread (progress bar, cancelled by a newer request); "auto" re-propagates 1 s after
     every valid change while rows x steps stays below tool.display.sim_auto_max_cells;
  V3 global view, true scale (km, ICRF axes from the central body): the Earth and the Moon in every scenario, at
     their true places and turning (Earth: textured TEXTURE_DIR/earth2.jpg, turned by its sidereal angle; Moon:
     textured, near side toward the Earth) and the Moon's orbit over a sidereal month; the trajectories over the
     whole run coloured by class (ship in black), the Sun (textured, at its true place and size, 1 AU away,
     lighting the scene with parallel rays: day and night sides), the Earth's atmosphere as a halo at its limb
     (user, 29 October 2026, in the ship view too), markers for appearances, manoeuvres,
     proportional-navigation starts and impacts; the ship drawn as a triad showing its attitude, of constant size
     on screen; a double-click on a body (OWNSHIP included, in either view; the Earth, the Moon, the Sun in the
     global view) centres the view on it and follows it, on nothing back to the default centre; zoom with the wheel at any time, playback included
     (each frame leaves MIN_IDLE_MS to the event loop);
  V4 ship view (ship frame): the ship model, faces, objects at their exact direction and at 1:1 in km (the ship
     shown by its axes, the volumes at their true size; the log range scale removed, user 29 October 2026: it bent the
     paths too much), range rings of about constant size on screen whose round range values
     follow the zoom, lines of sight coloured by owner face,
     grey when occulted or outside every face, orange when masked by the structure;
  V5 the volumes of the linked mission at the current time (the navigation at t, truth/engine.py): built once, then
     turned with their frame at every frame (rebuilt past VOL_REBUILD_DEG of turn);
  performance (user, 29 October 2026, measured): the dynamic actors are created once and their points updated in
     place, labels by one vtkLabeledDataMapper each, one render per frame (the Qt repaint);
  L1 play / pause, step +/- (journal step), slider, speed x1 .. x100 000 (no reverse: user, 29 October 2026); time from the epoch and UTC;
  L2 tool.display.sim_fps frames per second: positions interpolated at each frame (Hermite), the face / aspect / RCS
     read from the geometry at the nearest recorded instant;
  L3 trails of a chosen duration (each view's profile, tool.display.view_*), planned trajectories (from t to the run's
     end), labels, orbital velocity vectors of a chosen duration and noses (ship view) on demand;
  L4 the events (appearances, manoeuvres, PN starts, impacts, attitude events, shadow) as marks on the playback
     slider (user, 29 October 2026, replaces the list): a balloon gives their detail, a click goes there;
  L5 information on the object clicked: state, range, range rate, face, theta, aspect,
     RCS S and Ku, occultation, masking; for OWNSHIP: state, altitude, nose, angular rate, shadow; dark background;
  L6 "Run" writes the journal (sim/run.py, background thread), "Open run..." replays a journal without recomputing;
  B14 (user, 29 October 2026): the view's controls in the playback bar under the 3D view, the information in a
     column of its own; the propagation automatic ("Propagate" in the window's header only for a scenario too large), its
     state in the window's status bar; "Record run..." (L6 "Run") and "Open run..." in the window's menu.
No RF here (F9): step 6.4 adds the looks and the tracks to the same player.
"""
from __future__ import annotations

import atexit
import dataclasses
import copy
import json
import math
import os
import sys
from functools import lru_cache
import time
import weakref
from datetime import timedelta
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pyvista as pv
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
from PyQt5.QtCore import QProcess, QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (QButtonGroup, QMenu, QToolButton, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                             QMessageBox, QProgressBar, QPushButton, QShortcut, QVBoxLayout, QWidget)
from PyQt5.QtGui import QCursor, QFont, QFontMetrics, QKeySequence
from pyvistaqt import QtInteractor

from radar.rf import frames
from radar.rf import geometry as cgeo
from radar.rf import hold as rhold
from radar.plan import optimizer as opt
from infra.params import P
from ui.common import scene_view as sv
from ui.common import controls as uc
from ui.common import radar_layer as rl
from ui.common.player_perf import Timed
from ui.common import sky as gsky
from ui.common import view3d as v3
from ui import theme
from truth import attitude as att
from truth import encounter as enc
from truth import engine
from truth import ephemeris as eph
from truth import fast
from truth import geometry as sgeo
from sim import preview
from truth import propagate as prop
from truth import scenario as scn
from pathlib import Path

from infra.paths import cache_path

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
APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # (the real computation runs there)
AUTO_MAX_CELLS = float(P.get("tool.display.sim_auto_max_cells"))   # (former propagation; unused by the live view)
PROP_TIP_IDLE = "Only for large scenarios, after a change: smaller ones propagate by themselves"
PROP_TIP_NEEDED = "The scenario changed and is too large for the automatic propagation: propagate it"
MAX_VIEW_MARGIN = float(P.get("tool.display.sim_max_view_margin"))   # farthest zoom out: the solar system (user)
FARTHEST_APHELION_KM = max(el[0] * (1.0 + el[1]) for el, _r in eph.PLANET_ELEMENTS.values()) * eph.AU_KM
MIN_CAMERA_KM = 1e-3 * float(P.get("tool.display.sim_min_camera_m"))   # nearest zoom in, to any focal point (user)
TURN_DEG_PX = v3.TURN_DEG_PX                      # mouse rotation (shared: ui/common/view3d.py)
SPEEDS = (1, 10, 100, 1000, 10000, 100000)     # x10 000 and x100 000: the Moon on its orbit (user)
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
OPTION_COLUMNS, PAIR_NAME, PAIR_PAD, OPTION_MARGIN = v3.OPTION_COLUMNS, v3.PAIR_NAME, v3.PAIR_PAD, v3.OPTION_MARGIN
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
OCC_COLOR = "#a0a0a0"
MASK_COLOR = "#e07b00"
ALERT_COLOR = "#ff8c00"                             # the radar layer's alerts (pace badge M4, drift M18)
PLOT_SIZE_PX = 6.0                                  # M12: a detection's dot (user, 10 December 2026)
CONFIRMED_SIZE_PX = 9.0                             # gap E (E5): a confirmed plot, full and bigger [D]
TRACK_SIZE_PX = 9.0                                 # gap F: a track's dot
TRACK_TWS_COLOR = "#33CCFF"                         # gap F: a TWS track (L0-L3)
TRACK_L10_COLOR = "#FF00FF"                         # gap F: L10, close hostile RVs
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


def _class_tag(t: dict) -> str:
    """(G4) ' RV 0.82': the CMS's most probable class of a track and its probability ('' before its first answer);
    (MANUAL-CHAR, user 14 December 2026) ' RV M': the class the operator gave it by hand, 'M' for manual."""
    pr = t.get("class_probs")
    if not pr:
        return ""
    c = max(pr, key=pr.get)
    return f" {c} M" if t.get("class_manual") else f" {c} {pr[c]:.2f}"


AT_ENTRIES = ""                                  # the track menu's top-level entries (operator_menu_entries)


def operator_menu_entries(row: dict) -> Dict[str, list]:
    """MANUAL-ID / MANUAL-CHAR (user, 14 December 2026): the TAC DISP track menu's entries from the track's row:
    {"Classification": [...], "Characterisation": [...]}, each a list of (text, value, checked, enabled), value "" the
    removal. The identities: cms.MANUAL_IDENTITIES; the classes: cms.manual_classes() (the classes the CMS can
    propose: the target library minus cms.class_excluded). (ORT, user 16 December 2026) An own RV track: every entry
    greyed (its identity, class and active tracking are the system's)."""
    from cms.cms import MANUAL_IDENTITIES, manual_classes
    pr = row.get("class_probs") or {}
    cls = max(pr, key=pr.get) if pr else None
    ident = [(i.capitalize(), i, bool(row.get("manual")) and row.get("identity") == i, True) for i in MANUAL_IDENTITIES]
    ident.append(("Remove manual classification", "", False, bool(row.get("manual"))))
    chars = [(c, c, bool(row.get("class_manual")) and cls == c, True) for c in manual_classes()]
    chars.append(("Remove manual characterisation", "", False, bool(row.get("class_manual"))))
    # (user, 15 December 2026) at the menu's top level: Force / Prohibit Active Tracking, one greyed while the other
    # is checked; a checked one chosen again removes it
    at = row.get("at_op") or ""
    top = [("Force Active Tracking", "force", at == "force", at != "prohibit"),
           ("Prohibit Active Tracking", "prohibit", at == "prohibit", at != "force")]
    out = {AT_ENTRIES: top, "Classification": ident, "Characterisation": chars}
    if row.get("ort"):
        out = {k: [(text, value, False, False) for text, value, _c, _e in v] for k, v in out.items()}
    return out


def operator_menu_entries_many(rows: List[dict]) -> Dict[str, list]:
    """Box selection (user, 15 December 2026, B6): the track menu's entries for several tracks at once: an entry
    checked when every track has it, enabled when any track can take it."""
    per = [operator_menu_entries(r) for r in rows] or [operator_menu_entries({})]
    out = {}
    for title, entries in per[0].items():
        out[title] = [(text, value, all(p[title][n][2] for p in per), any(p[title][n][3] for p in per))
                      for n, (text, value, _c, _e) in enumerate(entries)]
    return out


def track_mode_name(mode: str) -> str:
    """A track's mode as the operator reads it: a track updated in Ku is in "active tracking" (user, 15 December
    2026), TWS as is."""
    return "ACTIVE TRACKING" if str(mode).lower() == "ku" else str(mode).upper()


def selected_tracks(sel: Optional[str]) -> List[str]:
    """The track keys (TRACK_SEL + number) of a selection: one track, several (box selection), else none."""
    if not sel:
        return []
    if sel.startswith(TRACKS_SEL):
        return [f"{TRACK_SEL}{n}" for n in sel[len(TRACKS_SEL):].split("|") if n]
    return [sel] if sel.startswith(TRACK_SEL) else []


def _manual_tag(t: dict) -> str:
    """(MANUAL-ID, user 14 December 2026) ' hostile M': the identity the operator gave a track by hand, 'M' for manual
    ('' when the identity is the CMS's own)."""
    return f" {t.get('identity') or 'pending'} M" if t.get("manual") else ""


def _char_text(t: dict) -> str:
    """(MANUAL-CHAR, user 14 December 2026) The Info panel's characterisation line: 'RV M (operator)' for a class given
    by hand, 'RV 0.82 (CMS)' for the CMS's most probable class, 'pending (CMS)' before its first answer."""
    pr = t.get("class_probs")
    if not pr:
        return "pending (CMS)"
    c = max(pr, key=pr.get)
    if t.get("ort"):                                   # (ORT: the class the system gives an own RV)
        return f"{c} (system: ORT)"
    return f"{c} M (operator)" if t.get("class_manual") else f"{c} {pr[c]:.2f} (CMS)"


def track_color(mode: str, level: int) -> str:
    """Gap F: TWS cyan; Ku green (L4) to red (L9); L10 magenta."""
    if mode == "tws":
        return TRACK_TWS_COLOR
    if level >= 10:
        return TRACK_L10_COLOR
    x = min(max((level - 4) / 5.0, 0.0), 1.0)
    return "#{:02X}{:02X}00".format(int(255 * x), int(255 * (1.0 - x)))


DI_COLOR = str(P.get("tool.display.di_sphere_color"))        # the domain of interest (INT DOM, user 15 Dec 2026)
DI_OPACITY = float(P.get("tool.display.di_sphere_opacity"))
VOL_GREY = "#9aa0aa"                                # a volume with the responsibility zones off (user, 12 Dec 2026)
PLAN_MARK_COLOR = "#4fa8ff"                         # the changes of plan on the timeline (user, 12 Dec 2026) [D]
from radar.loop.replan import SKY_AGE_WARN_S                        # RT-6, user #30: the sky's age amber beyond this
MODEL_NAMES = {"realtime": "REAL-TIME MODEL", "mission_plans": "MISSION PLANS", "light_online": "RULES LIGHT ONLINE"}
CONF_LOOK_COLOR = "#FFD700"                         # gap E (E5): the confirmation looks [D]
BEAM_COLOR = str(P.get("tool.loop.beam_color"))     # M20: the search beams really transmitted (user, 10 December 2026)
BEAM_OPACITY = float(P.get("tool.loop.beam_opacity"))
BEAM_OUTLINE_OPACITY = float(P.get("tool.loop.beam_outline_opacity"))
BEAM_KEEP_S = 10.0                                  # M20: a longer gap between two frames: the instant alone
RADAR_BOX_PERIOD_S = 0.25                           # M17: the counters' box refreshed at most this often (wall time)
MIN_IDLE_MS = 1                                   # event-loop time kept between two frames (mouse live while playing)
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
BODY_ORBIT_COLOR = "#8a8a8a"                      # (a body without a colour of its own)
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


class _Cancelled(Exception):
    pass


def _ground_view(nav) -> Optional[Tuple[np.ndarray, float]]:
    """G1 (user, 10 November 2026): the central body seen from the ship at the navigation of a volume build: the
    direction of its centre in the ship frame and its apparent radius (deg); None without an orbit. The volumes are
    cut by the ground (the useful range): they are rebuilt when it has moved by more than VOL_REBUILD_DEG."""
    if nav is None or not nav.has_orbit or not nav.body_radius_km:
        return None
    d = float(np.linalg.norm(nav.r))
    if d <= 0.0:
        return None
    u = nav.r_si.T @ (-np.asarray(nav.r, float) / d)
    return u, math.degrees(math.asin(min(1.0, float(nav.body_radius_km) / d)))


def _ground_moved(ref, now) -> bool:
    """True when the central body seen from the ship has turned or grown by more than VOL_REBUILD_DEG since ref."""
    if ref is None or now is None:
        return (ref is None) != (now is None)
    ang = math.degrees(math.acos(float(np.clip(ref[0] @ now[0], -1.0, 1.0))))
    return ang > VOL_REBUILD_DEG or abs(ref[1] - now[1]) > VOL_REBUILD_DEG


_WORKERS = set()                                  # the workers alive, whatever became of their views


@atexit.register
def _stop_workers() -> None:
    """A thread still running at the exit would abort the tool. The preview worker waits for its next job on a
    condition and never reads `cancelled`: its own stop() (10 November 2026: waiting for it without it kept the process
    alive after the tool's window was closed, and a sequential pytest session from ending)."""
    for w in list(_WORKERS):
        if hasattr(w, "stop"):
            w.stop()
        else:
            w.cancelled = True
            w.wait()


class SimWorker(QThread):
    """Runs job(progress_cb) in the background; a newer request cancels it at its next progress call. No parent: a
    view closed or deleted meanwhile must not destroy a running thread (it aborts the tool)."""
    progress = pyqtSignal(str, float)
    done = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, job: Callable):
        super().__init__()
        self.job, self.cancelled = job, False
        _WORKERS.add(self)
        self.finished.connect(lambda: _WORKERS.discard(self))

    def _cb(self, stage: str, f: float) -> None:
        if self.cancelled:
            raise _Cancelled()
        self.progress.emit(stage, f)

    def run(self) -> None:
        try:
            self.done.emit(self.job(self._cb))
        except _Cancelled:
            pass
        except Exception as exc:                    # shown to the operator; the view keeps the last result
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class _PreviewWorker(QThread):
    """The scenario editor's previews during a node drag (SimView._preview_async): one thread, the last scenario
    submitted computed next (the ones in between dropped), each result emitted with its request number. No parent,
    kept in _WORKERS while it runs (as SimWorker)."""
    ready = pyqtSignal(int, object, object, object, float, int, str)

    def __init__(self):
        super().__init__()
        import threading
        self._cv = threading.Condition()
        self._job: Optional[tuple] = None
        self._stop = False
        _WORKERS.add(self)
        self.finished.connect(lambda: _WORKERS.discard(self))

    def submit(self, seq: int, sc: dict, edits: int) -> None:
        with self._cv:
            self._job = (seq, sc, edits)
            self._cv.notify()

    def stop(self) -> None:
        with self._cv:
            self._stop, self._job = True, None
            self._cv.notify()
        self.wait()

    def run(self) -> None:
        while True:
            with self._cv:
                while self._job is None and not self._stop:
                    self._cv.wait()
                if self._stop:
                    return
                (seq, sc, edits), self._job = self._job, None
            t0 = time.perf_counter()
            try:
                truth = preview.preview(sc)
                g = sgeo.lazy_geometry(sc, truth)
                self.ready.emit(seq, sc, truth, g, 1e3 * (time.perf_counter() - t0), edits, "")
            except Exception as exc:                  # (a scenario the model refuses: the former view kept)
                self.ready.emit(seq, sc, None, None, 0.0, edits, f"{type(exc).__name__}: {exc}")


def propagate_job(sc: dict) -> Callable:
    def job(cb):
        truth = prop.propagate(sc, progress_cb=lambda k, n: cb("propagation", k / max(n, 1)))
        cb("geometry", 0.0)
        return sc, truth, sgeo.geometry(sc, truth)
    return job


def run_job(path: str) -> Callable:
    def job(cb):
        from sim import run as simrun
        simrun.run(path, cb)
        sc, truth, g, _nav, _meta = engine.load_journal(engine.journal_paths(path)[0])
        return sc, truth, g
    return job


# attributes with no effect on the scenario's physics (user, 29 October 2026): changing them shows the run again
# without propagating: an object's or a group's classification (its identity, "identity") and the scenario's name.
# (Its characterisation, the class, changes the RCS and the dynamics: it propagates.)
NON_PHYSICAL_ITEM_KEYS = ("identity",)
NON_PHYSICAL_META_KEYS = ("name",)
NON_PHYSICAL_SHIP_KEYS = ("name",)                # the ship's name (user, 29 October 2026)


def _physics(sc: dict) -> dict:
    """A copy without the attributes that do not change the propagation."""
    c = copy.deepcopy(sc)
    for k in NON_PHYSICAL_META_KEYS:
        c.get("meta", {}).pop(k, None)
    for k in NON_PHYSICAL_SHIP_KEYS:
        c.get("ship", {}).pop(k, None)
    for kind in ("objects", "groups"):
        for o in c.get(kind, []):
            for k in NON_PHYSICAL_ITEM_KEYS:
                o.pop(k, None)
    return c


def _renaming(old: Optional[dict], new: dict) -> Optional[Dict[str, str]]:
    """{old id: new id} ({} for no renaming) when the scenarios differ only by the names of objects and groups (and
    the references to them: a group's "around", an attitude's target) and by attributes with no effect on the
    physics (NON_PHYSICAL_*), else None: no propagation needed."""
    if old is None:
        return None
    kinds = ("objects", "groups")
    if any(len(old.get(k, [])) != len(new.get(k, [])) for k in kinds):
        return None
    names = {a["id"]: b["id"] for k in kinds for a, b in zip(old.get(k, []), new.get(k, [])) if a["id"] != b["id"]}
    if len(set(names.values())) != len(names):
        return None
    c = _physics(old)

    def retarget(wps):
        for w in wps or []:
            a = w.get("attitude", {})
            if a.get("type") == "target" and a.get("id") in names:
                a["id"] = names[a["id"]]

    retarget(c.get("ship", {}).get("attitude"))
    for k in kinds:
        for o in c.get(k, []):
            o["id"] = names.get(o["id"], o["id"])
            if k == "groups" and o.get("around") in names:
                o["around"] = names[o["around"]]
            retarget(o.get("attitude"))
    return names if c == _physics(new) else None


def _first_records(tr, n: int):
    """The truth's first n records (views; L5: the instants whose geometry is computed)."""
    return dataclasses.replace(tr, t_s=tr.t_s[:n], r_km=tr.r_km[:n], v_kms=tr.v_kms[:n], att_t_s=tr.att_t_s[:n],
                               att_q=tr.att_q[:n])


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


def _span_text(sc: dict, truth) -> str:
    """The run's length for the status line: "<d> s", or without an end date (DW-5c) the span computed so far."""
    if not scn.endless(sc):
        return f"{float(sc['meta']['duration_s']):g} s"
    if truth is not None and getattr(truth, "complete", True) and len(truth.t_s):
        return f"first {float(truth.t_s[-1]):g} s (no end date)"
    return "no end date"


def cells(sc: dict) -> float:
    """Rows x steps of a normalised scenario (the cost of a propagation)."""
    n = 1 + len(sc.get("objects", [])) + sum(int(g.get("n", 0)) for g in sc.get("groups", []))
    return n * float(sc["meta"]["duration_s"]) / float(sc["meta"]["step_s"])


def eph_sun_radius_km() -> float:
    return sgeo.SUN_RADIUS_KM


_rgb = v3.rgb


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


def _nice(x: float) -> float:
    """The 1-2-5 round value nearest to x in log (ring ranges)."""
    e = math.floor(math.log10(x))
    m = x / 10.0 ** e
    best = min((1.0, 2.0, 5.0, 10.0), key=lambda c: abs(math.log10(m / c)))
    return best * 10.0 ** e


def _pairs(n: int) -> np.ndarray:
    """Lines of segment j from point j to point n + j."""
    return np.column_stack([np.full(n, 2), np.arange(n), n + np.arange(n)]).ravel()


def _set_user_matrix(actor, u: np.ndarray) -> None:
    """actor.user_matrix = u (4, 4) at a tenth of its cost: 50 bodies are placed at each frame."""
    m = actor.GetUserMatrix()
    if m is None:
        actor.user_matrix = u
    else:
        m.DeepCopy(u.ravel().tolist())


VBO_NEAR_PLANE_SHIFT_SCALE = 5                   # vtkOpenGLVertexBufferObject::NEAR_PLANE_SHIFT_SCALE (enum not wrapped)


def _near_camera_precision(actor, mesh) -> None:
    """The actor drawn by a polydata mapper whose vertex buffer is shifted to the camera's near plane, rebuilt as the
    camera moves (VTK's default shifts it to the data's centre once: a 4000 km trail kept in float32 about its middle
    is drawn in 0.1 m steps, its segments in all directions seen from a few metres, user 8 November 2026)."""
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    m = vtkPolyDataMapper()
    m.ShallowCopy(actor.GetMapper())                 # (scalars, colour mode, array: as pyvista set them)
    m.SetInputData(mesh)
    m.SetVBOShiftScaleMethod(VBO_NEAR_PLANE_SHIFT_SCALE)
    actor.SetMapper(m)


def _set_points(mesh, pts: np.ndarray) -> None:
    """mesh.points = pts, in place when the count is the same (pyvista's setter costs 0.1 ms: 100 meshes per frame)."""
    data = mesh.GetPoints().GetData()
    view = vtk_to_numpy(data)
    if view.shape != pts.shape:
        mesh.points = pts
        return
    view[:] = pts
    data.Modified()
    mesh.GetPoints().Modified()


def _as_groups(rows) -> List[np.ndarray]:
    """Rows (indices) as groups of one, or groups (arrays of indices) as given."""
    return [np.atleast_1d(np.asarray(g, int)) for g in rows]


def _group_mean(x: np.ndarray, groups: List[np.ndarray]) -> np.ndarray:
    """x (..., n, 3) -> (..., n_groups, 3): each group the mean of its members where they exist (a multitrack's
    path, user 29 October 2026), a group of one its member."""
    out = np.empty(x.shape[:-2] + (len(groups), 3))
    one = np.array([len(g) == 1 for g in groups], bool)
    if one.any():
        out[..., one, :] = x[..., np.array([g[0] for g, o in zip(groups, one) if o], int), :]
    import warnings
    for gi in np.flatnonzero(~one):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)      # (no member there yet: NaN)
            out[..., gi, :] = np.nanmean(x[..., groups[gi], :], axis=-2)
    return out


def _polylines(pts: np.ndarray, ok: np.ndarray):
    """One polyline per column of pts (n_t, n, 3) through its points where ok (n_t, n), in time order, all in one
    pass (1000+ objects): (points, VTK lines, point count of each kept column, kept columns); a column of fewer than
    two points is left out; None: none left."""
    cnt = ok.sum(axis=0)
    keep = np.flatnonzero(cnt >= 2)
    if not len(keep):
        return None
    pts = pts[:, keep].transpose(1, 0, 2)[ok[:, keep].T]                  # object-major, time order
    c = cnt[keep]
    heads = np.cumsum(np.r_[0, c[:-1] + 1])                                # where each polyline's count goes
    lines = np.empty(int(c.sum()) + len(c), int)
    body = np.ones(len(lines), bool)
    body[heads] = False
    lines[heads] = c
    lines[body] = np.arange(int(c.sum()))
    return pts, lines, c, keep


def _build_volume_meshes(specs: list) -> list:
    """A background rebuild's meshes (a worker thread): per (mesh key, (grid, volume, scan window, sky), whole) the
    entry of the mesh cache, (parts, outline) as _draw_volumes builds them, or the whole volume's parts alone for
    its limits with the zones on."""
    out = []
    for key, args, whole in specs:
        try:
            parts, outline = cgeo.build_sector_volumes_km_smooth(*args, whole=whole)
        except (KeyError, TypeError, ValueError):      # (left out, as _draw_volumes leaves it)
            continue
        parts = [(k, p_, None) for k, p_ in parts]
        lines = None                                   # (a whole volume: its lines' sources too, drawn with it;
        if whole:                                      # made after, they were missing 1 s at each rebuild, user)
            polys = [p_ for _k, p_, _o in parts if p_.n_points]
            try:
                lines = (polys, _volume_lines_source(polys)) if polys else None
            except Exception:                          # (made later by _vol_lines)
                lines = None
        out.append((key, parts if isinstance(key, tuple) else (parts, outline), lines))
    return out


VOL_CORNER_WINDOW_DEG = 0.5      # a rim's turn judged over this on each side (a corner cut across a cell, user 12 Dec 2026)


def _rim_corner_edges(p: np.ndarray, rim: np.ndarray, wall_tri: np.ndarray) -> np.ndarray:
    """The walls' radial edges at the corners of the cap's rim (rim: its edges, vertex pairs): where the rim turns by
    more than VOL_EDGE_DEG over VOL_CORNER_WINDOW_DEG on each side (the cut crosses a corner inside a cell, its fold
    split in two below the threshold: the corner's line was lost); one per corner (the most turned point)."""
    if not len(rim) or not len(wall_tri):
        return np.zeros((0, 2), np.int64)
    nb: Dict[int, list] = {}
    for i, j in rim.tolist():
        nb.setdefault(i, []).append(j)
        nb.setdefault(j, []).append(i)
    r = np.linalg.norm(p, axis=1)
    u = p / np.maximum(r, 1e-30)[:, None]
    w = math.radians(VOL_CORNER_WINDOW_DEG)

    def reach(v, prev):                              # the first point at least w away along the rim
        while True:
            nxt = [x for x in nb[v] if x != prev]
            if len(nb[v]) != 2 or not nxt:
                return None
            prev, v = v, nxt[0]
            if math.acos(max(-1.0, min(1.0, float(u[v] @ u[start])))) >= w:
                return v

    turn = {}
    for start, ns in nb.items():
        if len(ns) != 2:
            continue
        pb, pa = reach(ns[0], start), reach(ns[1], start)
        if pb is None or pa is None:
            continue
        x = u[start]
        tb = u[start] - u[pb]
        ta = u[pa] - u[start]
        tb -= x * (tb @ x)
        ta -= x * (ta @ x)
        nb_, na_ = np.linalg.norm(tb), np.linalg.norm(ta)
        if nb_ > 0 and na_ > 0:
            turn[start] = math.degrees(math.acos(max(-1.0, min(1.0, float(tb @ ta / (nb_ * na_))))))
    cand = np.asarray([v for v, t in turn.items() if t > VOL_EDGE_DEG], np.int64)
    if not len(cand):
        return np.zeros((0, 2), np.int64)
    tc = np.asarray([turn[v] for v in cand])
    near = (u[cand] @ u[cand].T) >= math.cos(w)          # (the candidates of one corner: within the window)
    rank = (tc[None, :] > tc[:, None]) | ((tc[None, :] == tc[:, None]) & (cand[None, :] < cand[:, None]))
    corners = cand[~(near & rank).any(axis=1)].tolist()   # (the most turned point of its corner)
    if not corners:
        return np.zeros((0, 2), np.int64)
    we = np.sort(np.vstack([wall_tri[:, [0, 1]], wall_tri[:, [1, 2]], wall_tri[:, [2, 0]]]), axis=1)
    we = np.unique(we, axis=0)
    cs = np.asarray(corners)
    out = []
    for v in cs:
        cand = we[(we[:, 0] == v) | (we[:, 1] == v)]
        for i, j in cand:
            o = j if i == v else i
            if r[o] < 1e-9 * r[v] or float(u[o] @ u[v]) > 1.0 - 1e-9:      # (radial: down to the inner range or the radar)
                out.append((i, j))
    return np.asarray(out, np.int64).reshape(-1, 2)


def _emit_alive(signal_of, value) -> None:
    """A background job's result sent to the view (signal_of: its signal, read here), unless the view was closed
    meanwhile."""
    try:
        signal_of().emit(value)
    except RuntimeError:                                  # (its window closed: nothing to show it in)
        pass


def _piece_limits(src: pv.PolyData, tags: np.ndarray) -> pv.PolyData:
    """A volume's limits from its pieces (C, user 12 December 2026; cgeo.PIECE_*): the edges where two pieces meet
    (cap and walls, walls and inner cap, the tangent cone's two rims), the tangent cone's free rim, and the walls'
    own folds by more than VOL_EDGE_DEG (a box's corners); never a line inside a cap, however steep (the ground near
    a horizon folded by more than VOL_EDGE_DEG at every refined triangle: strokes that were no limit)."""
    tri = src.faces.reshape(-1, 4)[:, 1:]
    n = max(src.n_points, 1)
    e = np.sort(np.stack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], axis=1), axis=2).reshape(-1, 2)
    c = np.repeat(np.arange(len(tri)), 3)
    key = e[:, 0].astype(np.int64) * n + e[:, 1]
    o = np.argsort(key, kind="stable")
    key, c, e = key[o], c[o], e[o]
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    cnt = np.diff(np.r_[first, len(key)])
    p = src.points
    e01, e12, e20 = p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 1]], p[tri[:, 0]] - p[tri[:, 2]]
    nrm = np.cross(e01, -e20)
    area2 = np.linalg.norm(nrm, axis=1)
    longest2 = np.max([np.einsum("ij,ij->i", x, x) for x in (e01, e12, e20)], axis=0)
    flat = area2 < 1e-4 * np.maximum(longest2, 1e-30)   # (a sliver: its normal is noise, no fold judged on it --
    nrm /= np.maximum(area2, 1e-30)[:, None]             # a wall on a cut's tiny segments filled a wedge with lines)
    two = first[cnt == 2]                                # (an edge of more than two cells: two pieces almost on
                                                         # one another, e.g. the volume's rim 0.06 deg from the dead
                                                         # cone's; left out, as the feature edges left it out)
    a, b = c[two], c[two + 1]
    fold = np.degrees(np.arccos(np.clip(np.abs(np.einsum("ij,ij->i", nrm[a], nrm[b])), 0.0, 1.0)))
    wall = cgeo.PIECE_WALL
    keep = (tags[a] != tags[b]) | ((tags[a] == wall) & (tags[b] == wall) & (fold > VOL_EDGE_DEG) & ~flat[a] & ~flat[b])
    one = first[cnt == 1]
    rim = one[tags[c[one]] == cgeo.PIECE_CONE]          # (the cone's rim on the ground side: its own points)
    cap_wall = two[((tags[a] == wall) ^ (tags[b] == wall)) & ((tags[a] <= cgeo.PIECE_GROUND) | (tags[b] <= cgeo.PIECE_GROUND))]
    seg = np.vstack([e[two][keep], e[rim], _rim_corner_edges(p, e[cap_wall], tri[tags == wall])])
    if not len(seg):
        return pv.PolyData()
    lines = np.column_stack([np.full(len(seg), 2), seg]).astype(np.int64).ravel()
    return pv.PolyData(p, lines=lines).clean()


def _volume_lines_source(polys: list):
    """What a volume's lines are taken from (a worker thread: VTK lets the others run), its parts joined and their
    points merged within a tolerance (exactly, the seams stayed open; vtkCleanPolyData took 2 s, the static one
    0.4 s): (its limits, the edges folding by more than VOL_EDGE_DEG; the light mesh of its silhouette, decimated to
    VOL_SIL_CELLS triangles at most, faces ordered alike: the silhouette compares neighbours)."""
    from vtkmodules.vtkFiltersCore import vtkStaticCleanPolyData
    merged = polys[0] if len(polys) == 1 else polys[0].append_polydata(*polys[1:])
    f = vtkStaticCleanPolyData()
    f.SetInputData(merged)
    f.SetTolerance(1e-6)
    f.Update()
    src = pv.wrap(f.GetOutput()).triangulate()
    tags = np.asarray(src.cell_data["piece"]) if "piece" in src.cell_data else None
    src = pv.PolyData(src.points, src.faces)           # (its faces only: no stray line or vertex)
    if tags is not None and len(tags) == src.n_cells:
        limits = _piece_limits(src, tags)
    else:
        limits = src.extract_feature_edges(feature_angle=VOL_EDGE_DEG, boundary_edges=False, non_manifold_edges=False,
                                           feature_edges=True, manifold_edges=False)
    if src.n_cells > VOL_SIL_CELLS:
        src = src.decimate(1.0 - VOL_SIL_CELLS / src.n_cells)
    src = src.compute_normals(cell_normals=True, point_normals=False, consistent_normals=True, split_vertices=False)
    return limits, src


def _occluded(pts: np.ndarray, eye: np.ndarray, discs: list) -> Tuple[np.ndarray, np.ndarray]:
    """Which points are hidden from eye by a sphere of discs (centre, radius): (mask, distance from eye to the first
    surface on the way to each point, its own distance when none)."""
    d = np.asarray(pts, float) - eye
    dist = np.linalg.norm(d, axis=-1)
    u = d / np.maximum(dist, 1e-300)[..., None]
    entry = dist.copy()
    for c, rad in discs:
        m = np.asarray(c, float) - eye
        along = u @ m
        h2 = rad * rad - (m @ m - along * along)
        first = along - np.sqrt(np.maximum(h2, 0.0))
        hit = (h2 > 0.0) & (first > 0.0) & (first < entry)
        entry = np.where(hit, first, entry)
    return entry < dist, entry


def _cam_axes(cam, size) -> Tuple[np.ndarray, np.ndarray, float]:
    """The camera's position, its axes (rows: right, up, forward) and the world length of one pixel at unit depth."""
    pos = np.asarray(cam.GetPosition(), float)
    fwd = np.asarray(cam.GetDirectionOfProjection(), float)
    up = np.asarray(cam.GetViewUp(), float)
    up = up - (up @ fwd) * fwd
    up /= max(float(np.linalg.norm(up)), 1e-12)
    k = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(size[1], 1)
    return pos, np.array([np.cross(fwd, up), up, fwd]), k


def _coast_reuse(path: np.ndarray, t0: float, h: float, t: float, n: int, r: np.ndarray, v: np.ndarray
                 ) -> Optional[np.ndarray]:
    """The free falls of r, v at t over n steps of h read on a propagation from t0 (path (m, rows, 3) on steps of h):
    three-point (quadratic) interpolation, each row moved to start exactly at r; None when a row's velocity at t
    differs from the propagation's by more than COAST_DV_TOL_KMS (a burn since t0) or its position by more than
    1 km, or a row has a state the propagation has not (propagated again)."""
    m = len(path)

    def at(tau: np.ndarray):
        sv = (np.asarray(tau, float) - t0) / h
        k = np.clip(np.rint(sv).astype(np.int64), 1, m - 2)
        x = (sv - k)[:, None, None]
        p0, p1, p2 = path[k - 1], path[k], path[k + 1]
        pos = p0 * (x * (x - 1.0) / 2.0) + p1 * (1.0 - x * x) + p2 * (x * (x + 1.0) / 2.0)
        vel = (p0 * (2.0 * x - 1.0) / 2.0 - 2.0 * x * p1 + p2 * (2.0 * x + 1.0) / 2.0) / h
        return pos, vel
    p_t, v_t = at(np.array([t]))
    p_t, v_t = p_t[0], v_t[0]
    ok = np.isfinite(r[:, 0]) & np.isfinite(v[:, 0])
    if not np.isfinite(p_t[ok]).all() or np.isfinite(p_t[~ok]).any():
        return None
    if ok.any() and (np.max(np.linalg.norm(v_t[ok] - v[ok], axis=1)) > COAST_DV_TOL_KMS
                     or np.max(np.linalg.norm(p_t[ok] - r[ok], axis=1)) > 1.0):
        return None
    out = at(t + h * np.arange(n + 1))[0]
    out[:, ok] += (r[ok] - p_t[ok])[None]
    out[0, ok] = r[ok]
    return out


def _dashes(pts: np.ndarray, counts: np.ndarray, rgb: np.ndarray, cam, size, on_px: float, off_px: float):
    """Polylines (pts in order, counts points each, rgb per point) cut into dashes of on_px every on_px + off_px on
    screen (user, 30 October 2026), each polyline's dashes counted from its start; the parts out of the view (beyond
    SCREEN_MARGIN, behind the near plane) left out: (points, VTK lines, rgb per point), two points per dash."""
    pos, axes, k = _cam_axes(cam, size)
    q = (np.asarray(pts, float) - pos) @ axes.T                          # camera axes: x right, y up, z depth
    pid = np.repeat(np.arange(len(counts)), counts)
    i0 = np.flatnonzero(pid[:-1] == pid[1:])
    a, b, sp = q[i0], q[i0 + 1], pid[i0]
    t0, t1 = np.zeros(len(i0)), np.ones(len(i0))
    keep = np.ones(len(i0), bool)
    tx, ty = SCREEN_MARGIN * 0.5 * size[0] * k, SCREEN_MARGIN * 0.5 * size[1] * k
    zn = 1e-6 * cam.GetDistance()                     # (not the clipping range: stale before a render)
    for f in (lambda p: p[:, 2] - zn, lambda p: tx * p[:, 2] - p[:, 0], lambda p: tx * p[:, 2] + p[:, 0],
              lambda p: ty * p[:, 2] - p[:, 1], lambda p: ty * p[:, 2] + p[:, 1]):
        fa, fb = f(a), f(b)
        keep &= ~((fa < 0) & (fb < 0))
        with np.errstate(divide="ignore", invalid="ignore"):
            tc = fa / (fa - fb)
        t0 = np.where((fa < 0) & (fb >= 0), np.maximum(t0, tc), t0)
        t1 = np.where((fb < 0) & (fa >= 0), np.minimum(t1, tc), t1)
    keep &= t1 > t0
    p0, p1 = a + t0[:, None] * (b - a), a + t1[:, None] * (b - a)
    z0, z1 = np.where(keep, p0[:, 2], 1.0), np.where(keep, p1[:, 2], 1.0)   # (kept: in front of the camera)
    s0, s1 = p0[:, :2] / z0[:, None] / k, p1[:, :2] / z1[:, None] / k     # px
    ln = np.where(keep, np.linalg.norm(s1 - s0, axis=1), 0.0)
    if not len(ln):
        return np.zeros((0, 3)), None, np.zeros((0, 3))
    base = np.cumsum(ln) - ln
    first = np.r_[True, sp[1:] != sp[:-1]]
    start = base - base[first][np.cumsum(first) - 1]                     # px along its polyline from its start
    per = on_px + off_px
    jmin = np.floor((start - on_px) / per).astype(np.int64) + 1
    jmax = np.ceil((start + ln) / per).astype(np.int64) - 1
    n = np.where(keep & (ln > 0), np.maximum(jmax - jmin + 1, 0), 0)
    if not n.sum():
        return np.zeros((0, 3)), None, np.zeros((0, 3))
    seg = np.repeat(np.arange(len(n)), n)
    j = jmin[seg] + np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
    sa = np.clip(j * per - start[seg], 0.0, ln[seg]) / ln[seg]
    sb = np.clip(j * per + on_px - start[seg], 0.0, ln[seg]) / ln[seg]

    def at(s):                                                           # screen share -> point (perspective)
        t = s * z0[seg] / ((1.0 - s) * z1[seg] + s * z0[seg])
        return pos + (p0[seg] + t[:, None] * (p1[seg] - p0[seg])) @ axes

    out = np.empty((2 * len(seg), 3))
    out[0::2], out[1::2] = at(sa), at(sb)
    return out, _pairs_seq(len(seg)), np.repeat(np.asarray(rgb)[i0][seg], 2, axis=0)


def _pairs_seq(n: int) -> np.ndarray:
    """Lines of segment j from point 2j to point 2j + 1."""
    return np.column_stack([np.full(n, 2), 2 * np.arange(n), 2 * np.arange(n) + 1]).ravel()


def _arrowheads(tips: np.ndarray, back: np.ndarray, rgb: np.ndarray, cam, size, px: float):
    """Two wings of px on screen at each tip, ARROW_DEG from the shaft coming from back, in the screen's plane."""
    pos, axes, k = _cam_axes(cam, size)
    tips, back = np.asarray(tips, float), np.asarray(back, float)
    view = tips - pos
    depth = view @ axes[2]
    ok = depth > 0
    vv = view / np.maximum(np.linalg.norm(view, axis=1), 1e-300)[:, None]
    d = tips - back
    d = d - np.sum(d * vv, axis=1)[:, None] * vv
    dn = np.linalg.norm(d, axis=1)
    ok &= dn > 0
    d = d / np.maximum(dn, 1e-300)[:, None]
    side = np.cross(d, vv)
    ln = (px * k * depth)[:, None]
    c, s = math.cos(math.radians(ARROW_DEG)), math.sin(math.radians(ARROW_DEG))
    tips, d, side, ln, rgb = tips[ok], d[ok], side[ok], ln[ok], np.asarray(rgb)[ok]
    out = np.empty((4 * len(tips), 3))
    out[0::4], out[1::4] = tips, tips - ln * (c * d + s * side)
    out[2::4], out[3::4] = tips, tips - ln * (c * d - s * side)
    return out, _pairs_seq(2 * len(tips)), np.repeat(rgb, 4, axis=0).astype(np.uint8)


def _value_box(value: float, lo: float, hi: float, dec: int, suffix: str, tip: str) -> QDoubleSpinBox:
    """A number beside a view switch (its duration)."""
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(dec)
    w.setValue(value)
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)                  # redrawn once the number is typed, not at each digit
    w.setToolTip(tip)
    return w


def _view_button_style(color: str) -> str:
    """A view's button: its colour always (user, 30 October 2026), pale, full while its view is shown."""
    r, g, b = _rgb(color)
    return (f"QToolButton {{ background: rgba({r}, {g}, {b}, {VIEW_BUTTON_IDLE:.0%}); border: 1px solid {color}; "
            f"border-radius: 3px; padding: 3px 8px; }} "
            f"QToolButton:checked {{ background: {color}; color: white; }}")


_row, _pair, _title = v3.row, v3.pair, v3.title   # the options panel (shared: ui/common/view3d.py)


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


_Labels = v3.Labels                               # labels at 3D points (shared: ui/common/view3d.py)


SHIP_CODE = str(P.get("ownship.code"))             # the tracks numbered AAxxxx (user, 13 December 2026)


def shown_ship_name(sc: Optional[dict]) -> str:
    """The ship's name on screen (user, 13 December 2026): the scenario's default name (OWNSHIP) shown as the specific
    ship's, ownship.name; a name the scenario gives, as given. Display only: the ids and files keep theirs."""
    name = scn.ship_name(sc) if sc else scn.DEFAULT_SHIP_NAME
    return str(P.get("ownship.name")) if name == scn.DEFAULT_SHIP_NAME else name


def track_name(n) -> str:
    """A track's shown number: the ship's code, then its unique number on four digits (after 9999: from 0001 again).
    The tracker numbers its tracks from 0: the first one shown as 0001 (user, 13 December 2026: it showed NE9999)."""
    return f"{SHIP_CODE}{int(n) % 9999 + 1:04d}"


TRACK_SEL = "<track>"                             # a radar track's selection key: TRACK_SEL + its number (user 13 Dec)
LINK_SEL = "<link>"                               # a data-link friendly object's selection key: LINK_SEL + its link number (UL-INFO)
BODY_SEL = "<body>"                               # a celestial body's selection key: BODY_SEL + its name
CELESTIAL_INFO = TEXTURE_DIR.parent / "celestial_info.json"   # the Info box of a body (display only)


@lru_cache(maxsize=1)
def celestial_info() -> dict:
    """The facts shown for the Earth, the Moon and the Sun (assets/celestial_info.json), {} if missing."""
    try:
        with open(CELESTIAL_INFO, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _kv(label: str, value: str) -> str:
    """One row of the Info box (controls.InfoTable): its label, a tab, its value."""
    return f"{label}\t{value}"


def _dist_text(d: float) -> str:
    """A distance (km) in km, or in m below 1 km (to 0.1 mm below 1 m)."""
    return f"{d:.3f} km" if d >= 1.0 else f"{1e3 * d:.1f} m" if d >= 1e-3 else f"{1e3 * d:.4f} m"


def _rcs_text(band: str, dbsm: float) -> str:
    """A data box's radar cross section (user, 6 December 2026): in dBsm, in m2 between brackets; '--' when unknown
    (the object not there at that record)."""
    if not np.isfinite(dbsm):
        return f"RCS {band} --"
    m2 = 10.0 ** (dbsm / 10.0)
    return f"RCS {band} {dbsm:.1f} dBsm ({m2:.3g} m²)"


def _aspect_text(angle: float, el: float, az: float) -> str:
    """An object's aspect (user, 6 December 2026): el / az of the radar in its body frame when known (an RCS table, or
    a full attitude: for information), else its single angle off the nose (a class model); '--' when unknown."""
    if np.isfinite(el) and np.isfinite(az):
        return f"el {el:.1f} / az {az:.1f} deg"
    return f"{angle:.1f} deg" if np.isfinite(angle) else "--"


def body_info_lines(name: str) -> List[str]:
    """The facts of a celestial body (celestial_info.json), one per row, under their short labels."""
    info = celestial_info()
    labels = info.get("labels", {})
    facts = info.get("bodies", {}).get(name, {})
    return [_kv("name", name)] + [_kv(labels.get(f, f), facts.get(f, "")) for f in info.get("fields", [])]


def _vec_lines(label: str, vec, unit: str, dec: int) -> List[str]:
    """A vector on three lines, one component each."""
    return [_kv(f"{label} {a}", f"{float(x):.{dec}f} {unit}".rstrip()) for a, x in zip("xyz", vec)]


symbol_path, _symbol_texture = v3.symbol_path, v3.symbol_texture   # (shared: ui/common/view3d.py)


def _path_stride(truth, n_records: float) -> int:
    """Every how many truth records the global view's paths are drawn: at most PATH_TURN_DEG of turn per segment for
    the fastest-turning body (each body's median turn per record: an impulse is not a turn), at least
    PATH_MAX_PTS points per path, at most PATH_BUDGET_PTS for all the paths."""
    count = max(1, math.ceil(n_records / PATH_MAX_PTS))
    try:
        v = np.asarray(truth.v_kms, float)
        if len(v) < 3:
            return count
        k = np.arange(0, len(v) - 1, max(1, (len(v) - 1) // 2000))       # (a sample of the records: periodic paths)
        a, b = v[k], v[k + 1]
        na, nb = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2)
        ok = (na > 1e-9) & (nb > 1e-9)
        cosang = np.einsum("ijk,ijk->ij", a, b) / np.where(ok, na * nb, 1.0)
        ang = np.where(ok, np.degrees(np.arccos(np.clip(cosang, -1.0, 1.0))), np.nan)
        if not np.isfinite(ang).any():
            return count
        with np.errstate(all="ignore"):
            per_body = np.nanmedian(ang, axis=0)                  # (each body's usual turn: an impulse is not one)
        if not np.isfinite(per_body).any():
            return count
        per_rec = float(np.nanmax(per_body))                      # (deg of turn per record, the fastest body)
        turn = max(1, int(PATH_TURN_DEG / max(per_rec, 1e-9))) if per_rec > 0 else count
        budget = max(1, math.ceil(n_records * v.shape[1] / PATH_BUDGET_PTS))
        return max(1, min(count, max(turn, budget)))
    except (AttributeError, ValueError, IndexError):
        return count


def _segments(a: np.ndarray, b: np.ndarray) -> pv.PolyData:
    pts = np.empty((2 * len(a), 3))
    pts[0::2], pts[1::2] = a, b
    lines = np.hstack([[2, 2 * i, 2 * i + 1] for i in range(len(a))])
    return pv.PolyData(pts, lines=lines)


class SimView(QWidget):
    """3D views (S6) and playback (S7) of the global simulator."""
    run_shown = pyqtSignal()                      # a run (propagation or journal) is shown
    picked = pyqtSignal(str)                      # a body clicked in the view (OWNSHIP, an object id, a multitrack)
    # an event's mark clicked that belongs to a manoeuvre (user, 8 November 2026): its owner's kind ("ship",
    # "objects", "groups"), id ("ship" for the ship) and index in the owner's manoeuvres (after picked)
    manoeuvre_picked = pyqtSignal(str, str, int)
    live_line_picked = pyqtSignal(str)            # U6 (Player): an ownship manoeuvre's mark clicked, its line's key
    launch_requested = pyqtSignal(str)            # DW-4 L1 (Player): "Launch RV at <object>" chosen, the object's id
    launch_track_requested = pyqtSignal(list)     # (RV-5) "Launch RV at T0xx" chosen in TAC DISP / RADAR DATA, the
                                                  # tracks' numbers (the launch window opened on the first)
    _lines_ready = pyqtSignal(object)             # a volume's lines' sources made in the background (_vol_lines)
    _vol_ready = pyqtSignal(object)               # a rebuild's meshes made in the background (_vol_background)

    def __init__(self, grid: Optional[cgeo.SphereGrid] = None, get_path: Callable[[], Optional[str]] = lambda: None,
                 parent=None, read_only: bool = False):
        """read_only: a run looked at, never edited (the mission preparation's global view, user 10 November 2026):
        no manoeuvre node."""
        super().__init__(parent)
        self.read_only = read_only
        self.launch_offered = False               # DW-4 L1: the Player offers "Launch RV at <object>" (live truth)
        self._lines_ready.connect(self._lines_done)
        self._vol_ready.connect(self._vol_done)
        self.range_gauge = False                  # the mission preparation's range gauge (user, 10 November 2026)
        prefetch_maps()                                # E3: the maps decoded while the window opens
        self.grid = grid or cgeo.SphereGrid(float(P.get("tool.display.grid_res_deg")))
        # the volumes' meshes (km) on their own, coarser raster: display only, the estimate keeps self.grid (user, 12
        # November 2026: 5 s and 800 000 triangles per instant at 0.5 deg on TEST_MOON_BASIC, 1.1 s at 1 deg)
        self.mesh_grid = (self.grid if abs(MESH_RES_DEG - float(getattr(self.grid, "res_deg", MESH_RES_DEG))) < 1e-9
                          else cgeo.SphereGrid(MESH_RES_DEG))
        self._mesh_cache: Dict[str, tuple] = {}        # the volumes' meshes by what they are drawn from (_mesh_key)
        self.get_path = get_path
        self.pending: Optional[dict] = None       # latest valid scenario from the editor
        self.sc: Optional[dict] = None
        self.truth = None
        self.g: Optional[sgeo.Geometry] = None
        self.t = 0.0
        self.worker: Optional[SimWorker] = None
        self._queued: Optional[Callable] = None
        self.mission: Optional[dict] = None       # D (phase 6 merge): the mission being edited, drawn live
        self._hidden_ids: set = set()             # its sectors hidden (ticked off in the mission panel)
        self._reset_dynamic()
        self._r_far = 10.0                        # km: the run's farthest object (the ship view's home)
        self.selected: Optional[str] = None
        self.custom_info: Optional[Callable[[], str]] = None   # Info of a thing outside the view (a launch cell)

        # ---- B14 (user, 29 October 2026, replaces the ribbon B13): the view's controls (kind, centre, recentre,
        # "Layers") in the playback bar, the events as marks on its slider; the propagation automatic, its
        # state and "Propagate" in the window's status bar (status_widgets); "Open run..." and "Record run..." in the window's menu
        # (file_commands); the playback bar under the view
        # three views side by side (user, 30 October 2026: the orbital view a third one beside the two)
        self.view_mode = "global"
        self.view_buttons: Dict[str, QToolButton] = {}
        self._view_group = QButtonGroup(self)
        self._view_group.setExclusive(True)
        for mode, text, tip in VIEWS:
            b = QToolButton()
            b.setText(text)
            b.setCheckable(True)
            b.setChecked(mode == self.view_mode)
            b.setToolTip(tip)
            if uc.Toggle.BUTTON:      # the mission look (user, 13 December 2026): green keys, rectangular, joined,
                k = uc.Toggle         # one lit at a time as PART / FULL
                b.setStyleSheet(
                    f"QToolButton {{ background: {k.KEY_OFF}; border: 1px solid {k.KEY_OFF_EDGE}; border-radius: 0; "
                    f"padding: 3px 0; }} QToolButton:checked {{ background: {k.KEY_ON}; "
                    f"border: 1px solid {k.KEY_ON_EDGE}; }} QToolButton:disabled {{ background: {k.KEY_OFF}; "
                    f"color: {k.KEY_TEXT_OFF}; border: 1px solid {k.KEY_TEXT_OFF}; }}" + ("" if not self.view_buttons else
                                                               " QToolButton, QToolButton:checked { border-top: none; }"))   # (stacked: user 13 Dec 2026)
                b.setMinimumWidth(b.fontMetrics().horizontalAdvance("M" * 14) + 8)
            else:
                b.setStyleSheet(_view_button_style(VIEW_COLORS[mode]))
            b.clicked.connect(lambda _c=False, m=mode: self.set_view(m))
            self._view_group.addButton(b)
            self.view_buttons[mode] = b
        # always there, greyed unless a large scenario changed (user, 30 October 2026), in the status bar
        self.bt_prop = uc.tool_button("Propagate", self.propagate, "SP_BrowserReload", tip=PROP_TIP_IDLE)
        self.bt_prop.setEnabled(False)
        self._launched: Optional[dict] = None     # the scenario of the last propagation started
        self.bt_prop.setVisible(False)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setMaximumWidth(160)
        self.progress.setFormat("%p %")
        self.status = uc.ElideLabel("No propagation yet")

        # ---- L3 / V3 / V5 toggles (their states at start: the shown view's profile, _apply_profile)
        # the names of the celestial bodies apart from the objects' data boxes (user, 30 October 2026); the boxes whole
        # (full), or only the id, the range and the closing speed (partial)
        self.cb_object_labels = uc.Toggle("Display object datablocks", tip="The objects' data boxes (the volumes' labels go with "
                                  "Display radar volumes)")
        self.tg_object_full = uc.Toggle("full", two_way=True, off_text="partial" if uc.Toggle.BUTTON else "",
                                        tip="Object labels: the whole data box (full), or the id, the range and the "
                                            "closing speed only (partial)")
        self.lb_object_partial = QLabel("" if uc.Toggle.BUTTON else "partial")   # (the mission look: PART is a key)
        self.cb_object_labels.toggled.connect(self.tg_object_full.setEnabled)
        self.cb_object_labels.toggled.connect(self.lb_object_partial.setEnabled)
        self.tg_object_full.toggled.connect(lambda _on: self._draw_frame())
        self.cb_vectors = uc.Toggle("Display Z axis on all objects", tip="Ship and orbital views: each object's Z axis (its "
                                   "nose, where it points)")
        self.cb_trails = uc.Toggle("Display track trails", tip="Each radar track's past estimated positions over the "
                                   "duration beside (the radar's estimate, never Truth; user, 13 December 2026)")
        # a duration under each of the trails, the orbital velocity vectors and the tracks' velocity vectors (user,
        # 13 December 2026), each view its own (profile duration_s, orbit_duration_s, track_vel_duration_s)
        self.sp_dur = _value_box(1.0, 1.0, 1e7, 0, " s", "The track trails' length in time, s")
        self.sp_orbit = _value_box(1.0, 1.0, 1e7, 0, " s", "The orbital velocity vectors' free fall: over this time, s")
        self.sp_track_vel = _value_box(1.0, 1.0, 1e7, 0, " s", "The radar tracks' velocity vectors: over this time, s")
        self.sp_trail = self.sp_dur
        for sp_ in (self.sp_dur, self.sp_orbit, self.sp_track_vel):
            sp_.valueChanged.connect(lambda _x: self._draw_frame() if self.truth is not None else None)
        self.cb_planned = uc.Toggle("Display planned trajectory", tip="Each body's trajectory from t to the run's end")
        self.cb_orbit = uc.Toggle("orbital velocity vector", tip="Each body's path from its state at t under the "
                                  "local gravity alone (no burn, no guidance) over the duration beside (ship view: "
                                  "relative to the ship's own free fall)")
        # the body the view is centred on and follows: chosen by a double-click on it in the view (an object,
        # OWNSHIP, or in the global view the Earth, the Moon, the Sun), back to the default by a double-click on
        # nothing (user, 29 October 2026: no "centre on" list)
        self.centre = CENTRAL
        self.cb_volumes = uc.Toggle("Display radar volumes", tip="The mission's volumes and their labels (range, "
                                    "revisit asked, achieved by the plan, played)")
        self.cb_bodies = uc.Toggle("Display celestial objects")
        self.cb_bodies.setToolTip("Every view (user, 13 December 2026): the central body, the body it turns about, the "
                                  "bodies turning about it and the Sun, at their true directions, distances and "
                                  "sizes, with their names and (global view) their orbits; off, the central body "
                                  "alone in the global view")
        self.cb_bodies.toggled.connect(lambda _on: self._draw_frame())
        # FULL: the bodies textured and lit as before; PART: their plain colour, no texture, no lighting (user, 13
        # December 2026)
        self.tg_bodies_full = uc.Toggle("full", two_way=True, off_text="partial" if uc.Toggle.BUTTON else "",
                                        tip="Celestial objects: textured and lit (full), or in their plain colour "
                                            "without texture nor lighting (partial)")
        self.lb_bodies_partial = QLabel("" if uc.Toggle.BUTTON else "partial")
        self.cb_bodies.toggled.connect(self.tg_bodies_full.setEnabled)
        self.cb_bodies.toggled.connect(self.lb_bodies_partial.setEnabled)
        self.tg_bodies_full.toggled.connect(lambda _on: self._draw_frame() if self.truth is not None else None)
        for cb in (self.cb_object_labels, self.cb_vectors, self.cb_trails, self.cb_planned,
                   self.cb_orbit):
            cb.toggled.connect(lambda _on: self._draw_frame())
        self.cb_volumes.toggled.connect(lambda _on: self._draw_volumes(force=True))
        # the volumes' datablocks on their own (user, 12 December 2026)
        self.cb_volume_labels = uc.Toggle("Display radar volume datablocks", checked=True,
                                          tip="Each radar volume's datablock: range and revisit asked, the figures of "
                                              "the plan, the revisit played")
        self.cb_volume_labels.toggled.connect(lambda _on: (self._place_volumes(), self._render()))
        self.cb_proj = uc.Toggle("Enable 2D plane range projection")
        self.cb_proj.setToolTip("Ship view: a copy of each object in the plane of the range rings, at its range from "
                                "the ship (read on the rings), linked to the object by the arc of the sphere of that "
                                "range around the ship")
        self.cb_proj.toggled.connect(lambda _on: self._draw_frame())
        # partial: the objects and their copies in the plane, linked by the dashed arcs; full (user, 29 October
        # 2026): the copies only, a 2D view in the plane of the rings (the objects, their arcs not drawn)
        self.tg_proj_full = uc.Toggle("full", two_way=True, off_text="partial" if uc.Toggle.BUTTON else "",
                                      tip="Range projection: the objects and their copies (partial), or the copies "
                                          "only, every body and path in the plane of the rings (full)")
        self.lb_proj_partial = QLabel("" if uc.Toggle.BUTTON else "partial")   # (the mission look: PART is a key)
        self.cb_proj.toggled.connect(self.tg_proj_full.setEnabled)
        self.cb_proj.toggled.connect(self.lb_proj_partial.setEnabled)
        self.tg_proj_full.toggled.connect(lambda _on: self._draw_frame())
        # D: the faces' responsibility zones (ship view), one switch for the four (user, 29 October 2026)
        # (user, 12 December 2026) also the volumes' colours: on, each face's part in its colour; off, grey
        self.cb_zones = uc.Toggle("Display array responsibility zones", tip="On: the faces' zones, the radar volumes coloured by "
                                  "the face responsible for each part; off: the volumes in transparent grey")
        self.cb_zones.toggled.connect(lambda _on: (self._show_faces(), self._draw_volumes(force=True)))
        # RMPv2 R5-min (M1): the radar layer, the work file's radar played beside Truth; started by the Radar
        # Mission Player only (ui/gui/player_window.py; user 10 December 2026: the editor prepares, it does not play)
        self.radar = rl.RadarLayer(self)
        self.live_marks = False                       # U6 / U7 (the Player, RTT-5a2): the ownship's manoeuvres to come
        #                                               and the judged horizon on its planned path
        self.radar.status.connect(self._radar_status)
        self.radar.ready.connect(self._radar_ready)
        self.radar.failed.connect(self._radar_failed)
        self.radar.notice.connect(self._radar_notice)
        # the axes the ship carries (user, 29 October 2026): its X, Y, Z axes and the faces' (arrays') normals of
        # the model, the 1:1 ship axes, the attitude triad of the global view
        self.cb_events = uc.Toggle("Display event marks in 3D view", tip="Global view: the events' marks and their texts on "
                                   "the paths")
        self.cb_events.toggled.connect(lambda _on: self._draw_frame())
        self.cb_rings = uc.Toggle("Display range rings", tip="Ship and orbital views: the range rings around the ship and "
                                  "their azimuth spokes (user, 13 December 2026)")
        self.cb_rings.toggled.connect(lambda _on: self._draw_frame())
        self.cb_di = uc.Toggle("Display domain of interest", tip="The domain of interest: the sphere on the ship "
                               "where the tracks may live (mission option di_radius_km), very light grey; off at start")
        self.cb_di.toggled.connect(lambda _on: self._draw_frame())
        self.cb_axes = uc.Toggle("Display ship axes")
        self.cb_axes.toggled.connect(lambda _on: self._draw_frame())
        # the objects drawn by their symbol (classification frame, characterisation glyph), else by a dot (user)
        self.cb_symbols = uc.Toggle("Display tactical symbology")
        self.cb_symbols.toggled.connect(lambda _on: self._draw_frame())
        # the multitracks on or off (user, 6 December 2026): off, every object its own symbol, however close
        self.cb_grouping = uc.Toggle("Allow close object grouping", tip="With the symbols: the objects of one classification and "
                                     "characterisation close on screen drawn as one symbol with their number")
        self.cb_grouping.toggled.connect(lambda _on: self._draw_frame())
        self.cb_symbols.toggled.connect(self.cb_grouping.setEnabled)
        # the star background (user, 29 October 2026): the real sky (skybox) or the plain background; the
        # constellation lines on demand
        self.tg_sky = uc.Toggle("Display skybox",
                                tip="The stars at their true directions (Yale Bright Star Catalogue), or the plain "
                                    "background")
        self.tg_sky.toggled.connect(lambda _on: self._show_sky())   # (no constellation lines: user, 12 Dec 2026)
        # VIEW-COMMON (user, 14 December 2026): the options common to the three views, a change in one holding in the
        # others (the durations too); each view's own ship axes (VIEW_OWN_KEYS) kept while another view is shown; the
        # profiles at start (VIEW_PROFILES); the UI size stays common
        self._profiles = {mode: dict(prof) for mode, prof in VIEW_PROFILES.items()}
        self._profile_widgets = {
            "skybox": self.tg_sky,
            "object_labels": self.cb_object_labels,
            "object_labels_full": self.tg_object_full, "symbols": self.cb_symbols, "grouping": self.cb_grouping, "events": self.cb_events, "planned_trajectory": self.cb_planned,
            "trails": self.cb_trails, "duration_s": self.sp_dur, "orbital_vector": self.cb_orbit,
            "orbit_duration_s": self.sp_orbit, "track_vel_duration_s": self.sp_track_vel,
            "ship_axes": self.cb_axes, "domain_of_interest": self.cb_di, "range_rings": self.cb_rings, "noses": self.cb_vectors,
            "mission_volumes": self.cb_volumes, "volume_labels": self.cb_volume_labels, "responsibility_zones": self.cb_zones,
            "celestial_objects": self.cb_bodies, "celestial_objects_full": self.tg_bodies_full, "range_projection": self.cb_proj,
            "range_projection_full": self.tg_proj_full}
        # the same columns in both sections (user, 30 October 2026): each switch at the same place in its cell, a pair
        # on a whole line, the durations under one another, the pairs' two-way switches in the second column
        proj_pair = _pair(self.cb_proj, self.lb_proj_partial, self.tg_proj_full)
        # the radar's display switches (user, 12 December 2026: in the options, category Radar; shown only while the
        # radar runs): M20 the search beams really transmitted, the data block of each plot; on at start
        # (their states at start: tool.display.radar_*, user 14 December 2026)
        self.bt_beams = uc.Toggle("Display radar beams", checked=RADAR_KEYS_AT_START["beams"],
                                  tip="The search beams the arrays transmit (real aperture and -3 dB beamwidth), each "
                                      "shown for its real dwell, at least one frame")
        # S and Ku plots, each with its data blocks (user, 13 December 2026)
        self.bt_s_plots = uc.Toggle("Display S plots", checked=RADAR_KEYS_AT_START["s_plots"],
                                    tip="The search detections (S band)")
        self.bt_ku_plots = uc.Toggle("Display Ku plots", checked=RADAR_KEYS_AT_START["ku_plots"],
                                     tip="The measures of the Ku track updates, at their measured direction and range")
        self.bt_ku_data = uc.Toggle("Display Ku plot datablocks", checked=RADAR_KEYS_AT_START["ku_plot_data"],
                                    tip="The data block of each Ku plot: instant, face, range and range rate, azimuth "
                                        "and elevation in the ship frame, SNR, the track it updated")
        self.bt_plot_data = uc.Toggle("Display S plot datablocks", checked=RADAR_KEYS_AT_START["s_plot_data"],
                                      tip="The data block of each plot: what the radar knows of it (instant, face and "
                                          "band, range and range rate, azimuth and elevation in the ship frame, SNR, "
                                          "state of its confirmation)")
        # (user, 12 December 2026) only the confirmed plots: the detections not confirmed (pending or rejected)
        # hidden
        self.bt_show_fa = uc.Toggle("Display false alarms", checked=RADAR_KEYS_AT_START["false_alarms"],
                                    tip="The detections the radar has not confirmed (waiting for their confirmation, or "
                                        "rejected by it) shown too; off: only the confirmed plots")
        # the radar tracks' velocity vector, extrapolated over the time beside (user, 13 December 2026)
        self.bt_track_vel = uc.Toggle("Track velocity vector", checked=True,
                                      tip="Each radar track's velocity drawn as a curve segment: its free fall "
                                          "under the local gravity over the duration beside (the radar's estimate, "
                                          "never Truth)")
        for b in (self.bt_beams, self.bt_s_plots, self.bt_ku_plots, self.bt_plot_data, self.bt_ku_data,
                  self.bt_show_fa, self.bt_track_vel):
            b.toggled.connect(lambda _c: self._draw_frame() if self.truth is not None else None)
        # by category (user, 12 December 2026), the ship and orbital views' own switches last in each one
        # the switches each view shows (user, 13 December 2026: the options harmonised between the views): the Z
        # axes and the range projection in the ship and orbital views, the zones in the global and ship views (not
        # the orbital one), the celestial objects in every view
        r_noses, r_zones = _row(self.cb_vectors), _row(self.cb_zones)
        r_bodies = _pair(self.cb_bodies, self.lb_bodies_partial, self.tg_bodies_full)
        r_rings = _row(self.cb_rings)
        self._view_rows = {w: ("ship", "orbital") for w in (r_noses, r_rings) + proj_pair}
        self._view_rows[r_zones] = ("global", "ship")
        self.lb_dur = QLabel(uc.key_legend("Duration") if uc.Toggle.BUTTON else "Duration")
        self.lb_dur.setToolTip(self.sp_dur.toolTip())
        self._categories = (
            ("Objects", (_row(self.cb_symbols), _row(self.cb_grouping),
                         _pair(self.cb_object_labels, self.lb_object_partial, self.tg_object_full),
                         _row(self.cb_planned),
                         _pair(self.cb_orbit, QLabel(), v3.sub_field("DUR", self.sp_orbit)) if uc.Toggle.BUTTON
                         else _row(self.cb_orbit), _row(self.cb_events), r_noses)
             + (() if uc.Toggle.BUTTON else (_row(self.lb_dur, self.sp_dur),))),
            # OPT-PAIRS (user, 14 December 2026): SHIP AXES | ARR ZONES, then RDR VLMS | VLM DATA; S PLTS | S DATA
            # and KU PLTS | KU DATA on one line each, the main key on the left (its second greyed while it is off)
            ("Ship", (_row(self.cb_axes), r_zones, _row(self.cb_volumes), _row(self.cb_volume_labels), r_rings,
                      proj_pair, _row(self.cb_di))),
            ("Radar", (_row(self.bt_beams), _row(self.bt_show_fa), _row(self.bt_s_plots), _row(self.bt_plot_data),
                       _row(self.bt_ku_plots), _row(self.bt_ku_data),
                       _pair(self.bt_track_vel, QLabel(), v3.sub_field("DUR", self.sp_track_vel)) if uc.Toggle.BUTTON
                       else _row(self.bt_track_vel),
                       _pair(self.cb_trails, QLabel(), v3.sub_field("DUR", self.sp_dur)) if uc.Toggle.BUTTON
                       else _row(self.cb_trails))),
            ("Environment", (_row(self.tg_sky), r_bodies)))
        # UI size (user, 29 October 2026): the icons and texts of the 3D view, - / + (shared: ui/common/view3d.py)
        self.ui_scale = UI_SCALE_START
        self.ui_size = v3.UiSize(self)
        self.ui_size.changed.connect(self._ui_scale_changed)
        self.bt_ui_minus, self.bt_ui_plus, self.lb_ui = self.ui_size.minus, self.ui_size.plus, self.ui_size.label
        self._array_view = np.zeros(3)                       # the apertures in the view's frame (_frame_ship)
        self.bt_recentre = v3.recenter_button(self.recentre, "Global view: back to the central body or the body double-clicked, level with "
                                    "the central body's equator; zoom and direction of view kept. Ship view: back "
                                    "to the view at start. Orbital view: on the ship, from the zenith, 0 deg up, "
                                    "90 deg to the right; zoom kept")

        self.plotter = QtInteractor(self)
        self.plotter.setMinimumWidth(400)
        # the whole view's least width is the 3D view's, not its playback bar's (~800 px with the time label at its
        # fixed width): on a narrow screen (16:10 at 125-150 % scaling) the bar's labels are cut before the window's
        # columns are squeezed or pushed off the screen (Rationalised_UI_spec.md section 13.1); a wide screen unchanged
        self.setMinimumWidth(self.plotter.minimumWidth())
        v3.keep_scale_on_resize(self.plotter)          # (user, 13 November 2026: the zoom kept on a resize)
        # right drag: turntable about the view's vertical; the left button picks and centres (user, 29 October 2026)
        v3.install_rotation(self.plotter, axis=self._turn_axis, on_click=self._on_right_click)
        self.target_key: Optional[str] = None          # the target's selection key (_rows_of)
        self._glyphs: Dict[str, tuple] = {}
        self._poly_color: Dict[str, Optional[str]] = {}  # the colour each dynamic actor has (_poly)
        self._cone_topo: Dict[tuple, tuple] = {}     # the beams' faces and outlines per (count, sides) (_draw_cones)
        self._body_knots: tuple = (None, {})            # the ephemerides at the knots around t (_bodies_at)
        self._moon_mats: Dict[str, np.ndarray] = {}     # each moon's last turn (_ship_bodies)
        self._mt_codes: tuple = (None, np.zeros(0, int), [])   # (run, each row's code of identity and class, identities)
        self._orbit_last: Dict[str, tuple] = {}         # each orbit as last drawn (_orbit_kept)
        self._clip_state = (-1, 0)                      # the camera's time at the last clipping, frames since (_clip)
        self._box_slots: Dict[tuple, int] = {}          # each data box's place (_place_boxes)
        self.plotter.iren.interactor.AddObserver("LeftButtonPressEvent", self._on_click, 1.0)
        self._box0: Optional[Tuple[int, int]] = None     # box selection: the left press's place (B1)
        self._boxing = False
        self._box_actors = None
        self.plotter.iren.interactor.AddObserver("MouseMoveEvent", self._on_box_move, 0.5)
        self.plotter.iren.interactor.AddObserver("LeftButtonReleaseEvent", self._on_box_release, 0.5)
        # the manoeuvre node (user, 29 October 2026): its own presses before the click above
        from ui.common.maneuver_node import NodeTool
        self.node = NodeTool(self)
        self.node.enabled = not self.read_only
        self.node.install(self.plotter.iren.interactor)
        self.plotter._ui_scale = self.ui_scale
        self.sky = v3.space_background(self.plotter)       # the black of space, the stars under the scene
        self._add_waiting()                                # (no scenario yet: a black view and a notice)
        self._apply_profile(self.view_mode)
        self.plotter.renderer.SetNearClippingPlaneTolerance(NEAR_TOL)
        self.plotter.renderer.AddObserver("StartEvent", lambda *_a: self._clip())
        # a frame-rate counter at the top right (user, 30 October 2026): the renders of the last second
        self._fps_times: List[float] = []
        self._add_fps()
        self.plotter.renderer.AddObserver("StartEvent", lambda *_a: self._fps_tick())
        # R5m-e: the render of the window timed for the player's perf log (ui/common/player_perf.py)
        self._render_t: Optional[tuple] = None
        self._tick_end: Optional[float] = None
        self._vol_heavy = 0.0                            # R5m-e: the last full rebuild of the volumes while playing
        self.plotter.ren_win.AddObserver("StartEvent", lambda *_a: self._perf_render(True))
        self.plotter.ren_win.AddObserver("EndEvent", lambda *_a: self._perf_render(False))
        from ui.common.view_notice import add_axes_marker
        add_axes_marker(self.plotter)                    # (bottom left, the UI's look: user 13 December 2026)
        self.plotter.renderer.GetActiveCamera().AddObserver("ModifiedEvent", lambda *_a: self._on_camera())
        # user, 29 October 2026: the view's options under the Info box, in the side column (no longer in the
        # playback bar), one per line; the layers as on / off switches (the ship view's own ones and their title
        # shown in the ship view only)
        self.view_panel = QGroupBox("3D view")
        vcol = QVBoxLayout(self.view_panel)
        vcol.setContentsMargins(8, 4, 8, 6)
        vcol.setSpacing(4)
        # the view keys stacked (user, 13 December 2026: the column narrower), joined in the mission look
        head = QVBoxLayout() if uc.Toggle.BUTTON else QHBoxLayout()
        if uc.Toggle.BUTTON:
            head.setSpacing(0)                            # (the view keys joined, user 13 December 2026)
        for b in self.view_buttons.values():
            head.addWidget(b, 0, Qt.AlignLeft) if uc.Toggle.BUTTON else head.addWidget(b)
        if not uc.Toggle.BUTTON:
            head.addStretch(1)
        # (Recenter view on the second line, user 13 December 2026: it set the column's width on the first)
        lead = []                                     # (the mission look: lines of the options' grid, Recenter view
        if uc.Toggle.BUTTON:                          #  beside Global view in its second column, user 13 Dec 2026)
            lead.append((head, self.bt_recentre))
        else:
            vcol.addLayout(head)
        # UI size on the second line, as in the RMP's panel (user, 13 December 2026: the view's options at the same
        # place and in the same order in the three tools: the views and Recenter view, UI size, then the sections)
        line2 = QHBoxLayout()
        line2.addWidget(self.ui_size.widget())
        line2.addStretch(1)
        self.hmi_size = None
        if uc.Toggle.BUTTON:                          # (the standard keys: HMI SIZE under TAC DISP SIZE)
            lead.append((self.ui_size.widget(), None))
            if v3.UiSize.COMPACT and theme.rationalised():
                # HMI SIZE on its own line under TAC DISP SIZE (user, 13 December 2026): the whole HMI but the 3D
                # view (ui/theme.set_hmi_scale); the mission look only
                self.hmi_size = v3.UiSize(self, legend="HMI SIZE", scales=theme.HMI_SCALES,
                                          start=theme.hmi_scale(), what="keys, texts, panels and columns (not the 3D view)")
                self.hmi_size.changed.connect(theme.set_hmi_scale)
                strip = self.hmi_size.widget()
                theme.on_hmi(strip, lambda _s: (setattr(self.hmi_size, "scale", theme.hmi_scale()),
                                                self.hmi_size.show()))   # (another window's HMI SIZE)
                lead.append((strip, None))
        else:
            line2.addWidget(self.bt_recentre)
            vcol.addLayout(line2)
        titles = {name: _title(name) for name, _ws in self._categories}
        self._radar_opts = (titles["Radar"],) + tuple(x for w in self._categories[2][1]   # (a pair: its widgets)
                                                      for x in (w if isinstance(w, tuple) else (w,)))
        vcol.addLayout(v3.options_grid(tuple((titles[name], ws) for name, ws in self._categories), lead))
        theme.on_hmi(self.view_panel, lambda _w: self._tall_keys())   # (U1-U2; again at each HMI SIZE)
        for w in self._radar_opts:                    # the radar's switches shown always, greyed while no radar runs
            w.setEnabled(False)                       # (user, 13 December 2026: the radar UI with no mission loaded)
        # OPT-PAIRS (user, 14 December 2026): a main key off greys its second key (its state kept, applied again when
        # the main key is back on); with the radar keys' own greying (their rows, while no radar runs)
        self._opt_pairs = ((self.cb_volumes, self.cb_volume_labels), (self.bt_s_plots, self.bt_plot_data),
                           (self.bt_ku_plots, self.bt_ku_data))
        for main, _sub in self._opt_pairs:
            main.toggled.connect(lambda _on: self._sync_pairs())
        self._sync_pairs()

        # ---- L1 playback
        play = QHBoxLayout()
        self.bt_back = QPushButton("|<")
        self.bt_back.clicked.connect(lambda: self.step(-1))
        self.bt_play = QPushButton()                  # the symbols, not the words (user, 30 October 2026)
        self.bt_play.setIcon(uc.std_icon(self.bt_play, "SP_MediaPlay"))
        self.bt_play.setToolTip("Play / pause (Space)")
        self.bt_play.clicked.connect(self.toggle_play)
        self.bt_fwd = QPushButton(">|")
        self.bt_fwd.clicked.connect(lambda: self.step(1))
        for b in (self.bt_back, self.bt_play, self.bt_fwd):        # one size (user, 30 October 2026)
            b.setFixedSize(PLAY_BUTTON_PX, self.bt_back.sizeHint().height())
        self.cb_speed = QComboBox()
        self.cb_speed.addItems([f"x{s}" for s in SPEEDS])
        self.cb_speed.setCurrentIndex(0)                 # x1 at start (user, 12 December 2026)
        self.cb_speed.currentIndexChanged.connect(self._on_speed)
        self._speeds = SPEEDS                           # (RADAR_SPEEDS while the radar layer runs)
        self.lb_pace = QLabel()                         # R5-min M4: x asked / x achieved, orange when not held
        self.lb_pace.setToolTip("Radar layer: speed asked / speed the engine achieves (orange below "
                                f"{100 * float(P.get('tool.loop.pace_alert_frac')):.0f} %: the clock slows down)")
        self.lb_pace.setVisible(False)
        # M16 (user, 10 December 2026), VIEW-TOGGLES (user, 14 December 2026): TRUTH, RADAR DATA and TAC DISP in the
        # playback bar, three independent keys (Both removed: TRUTH with another overlays them); the last key on cannot
        # be switched off; RADAR DATA and TAC DISP greyed until the radar runs. TRUTH alone at start here; the Player
        # sets its start states (VIEW_KEYS_AT_START)
        self.view_keys: Dict[str, bool] = {"truth": True, "radar": False, "tactical": False}
        self.radar_view_buttons: Dict[str, QToolButton] = {}
        for mode, text, tip in (("truth", "Truth", "The scenario's objects (with another key: overlaid on the radar's)"),
                                ("radar", "Radar data", "The radar's raw data: S and Ku plots, their datablocks, false "
                                 "alarms, beams (each by its key), and the tracks as dots with their labels"),
                                ("tactical", "TAC DISP", "Tactical display: the radar's tracks at their estimated "
                                 "positions, drawn with the tactical symbols; identity adopted by the ship and the "
                                 "operator (pending by default; right-click: manual classification), never the "
                                 "scenario's truth")):
            b = QToolButton()
            b.setText(text)
            b.setCheckable(True)
            b.setChecked(self.view_keys[mode])
            b.setToolTip(tip)
            b.setEnabled(mode == "truth")               # (shown always, greyed until the radar runs: user 13 Dec 2026)
            b.clicked.connect(lambda c=False, m=mode: self.set_view_key(m, bool(c)))
            self.radar_view_buttons[mode] = b
        # DATALINK UP / DWN (user, 16 December 2026): the ship transmits its tracks to the friendly objects / receives their
        # messages; on at start, greyed until the radar runs
        self.dl_buttons: Dict[str, QToolButton] = {}
        for key, text, tip in (("up", "DATALINK UP", "On: the ship transmits its tracks to the friendly objects. Off: no "
                                "transmission (on again: every live track sent at once)"),
                               ("down", "DATALINK DWN", "On: the ship receives the messages the friendly objects send. "
                                "Off: none received (the link objects vanish, their associations with the tracks end)")):
            b = QToolButton()
            b.setText(text)
            b.setCheckable(True)
            b.setChecked(True)
            b.setToolTip(tip)
            b.setEnabled(False)
            b.clicked.connect(lambda _c=False: self._send_datalink())
            self.dl_buttons[key] = b
        self._radar_on = False                          # (the radar's controls shown only while it plays)
        self._beam_t_prev: Optional[float] = None        # M20: the instant of the frame before (the looks between)
        self._radar_box = None                          # M17, M18: the counters and the drift over the 3D view
        self._radar_box_wall = 0.0
        self.slider = uc.MarkedSlider()                 # L4: the events as marks on it
        self.slider.setRange(0, 10000)
        self.slider.valueChanged.connect(self._on_slider)
        self.time_label = QLabel()
        # Truth / Radar / Both first, then the playback keys next to the progress bar (user, 13 December 2026)
        # (user, 13 December 2026: the keys were cut at the bottom in full screen, the window 1 px past the screen:
        # the bar raised a few pixels, the keys centred on the progress bar, the progress bar of the keys' height)
        play.setContentsMargins(0, 0, 0, PLAY_BAR_LIFT_PX)
        theme.on_hmi(self.slider, lambda w: w.setFixedHeight(uc.std_key_size().height()))   # (the keys' height)
        for w in (*self.radar_view_buttons.values(), *self.dl_buttons.values(), self.bt_back, self.bt_play, self.bt_fwd, self.cb_speed,
                  self.lb_pace):
            play.addWidget(w, 0, Qt.AlignVCenter)
        play.addWidget(self.slider, 1, Qt.AlignVCenter)
        play.addWidget(self.time_label, 0, Qt.AlignVCenter)
        theme.on_hmi(self.time_label, lambda _w: self._fit_bar_labels())
        if not self.read_only:                        # (read only, the mission preparation: its instant is the owner's,
            QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play, context=Qt.WindowShortcut)   # no own clock)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)                # rescheduled by _tick: the event loop always gets its turn
        self.timer.timeout.connect(self._tick)
        self._wall = 0.0
        self._playing = False
        self._valid = True                            # the editor's scenario passes its validation (set_valid)

        # ---- L5 information
        # (user, 29 October 2026, replaces R3 / B12: a box over the 3D view) the information on the body clicked in
        # the view (a double-click also centres on it) in a column of its own (side_panel, placed by the window right
        # of the options column)
        self.info = uc.InfoTable()                                # label and value columns, the window's font
        # one piece of information per line, no wrapping and no horizontal scroll (user, 29 October 2026): the
        # column's width at start fits the longest line (side_width)
        info_box = self.info_box = QGroupBox("Info")    # (the Player moves it to its own column: U5)
        il = QVBoxLayout(info_box)
        il.setContentsMargins(4, 4, 4, 4)
        il.addWidget(self.info)
        # the left column: the setting of the system and its UI (the view's options); the right column: the tactical
        # information (Info) on the objects, tracks... (user, 13 December 2026); each window places both
        self.side_panel = QWidget()
        sl = QVBoxLayout(self.side_panel)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.view_panel)
        sl.addStretch(1)
        theme.on_hmi(self.side_panel, lambda w: w.setMinimumWidth(self._keys_need()))   # (again at each HMI SIZE)
        from ui.common.radar_status import RadarStatusPanel
        self.status_box = RadarStatusPanel()                      # RADAR STATUS under Info, drawn (user, 13 Dec 2026)
        self.info_panel = QWidget()
        rcol = QVBoxLayout(self.info_panel)
        rcol.setContentsMargins(0, 0, 0, 0)
        rcol.addWidget(info_box, 1)
        rcol.addWidget(self.status_box.box, 0)
        self.info_panel.setMinimumWidth(220)
        self.events: List[Tuple[float, str]] = []                 # L4: (t, text), sorted
        self.play_bar = play
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.plotter.interactor, 1)
        lay.addLayout(play)
        self._show_view_options()

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(1000)
        self.debounce.timeout.connect(self.propagate)
        self.load_timer = QTimer(self)                # a scenario just loaded: at the next turn of the event loop
        self.load_timer.setSingleShot(True)
        self.load_timer.setInterval(0)
        self.load_timer.timeout.connect(self.propagate)
        # the scenario editor (fork RADARv6_RS, user 8 November 2026): while editing, the scenario's preview
        # (sim/preview, approximate, computed at once) shown at each change, a node drag included; once validated, the
        # real computation (sim/run, its journal the radar's entry point) in a separate process, then its run shown
        self._live = False                            # a scenario was loaded: its changes are previewed
        self._mode: Optional[str] = None              # what is shown: "preview" or "run" (a journal)
        self._preview_sc: Optional[dict] = None       # the scenario waiting for its preview (one per event-loop turn)
        self._preview_ms = 0.0                        # the last preview's cost
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(0)
        self.preview_timer.timeout.connect(self._do_preview)
        self._preview_seq = 0                         # each preview asked; a background one shown only if newer than
        self._preview_shown = 0                       # ... the one shown (its number)
        self._pworker: Optional[_PreviewWorker] = None   # a node drag's previews (_preview_async)
        self._fleet_wall = 0.0                        # ... the last one drawn (wall clock), the one waiting its turn
        self._fleet_held: Optional[tuple] = None
        self.fleet_timer = QTimer(self)
        self.fleet_timer.setSingleShot(True)
        self.fleet_timer.timeout.connect(self._fleet_due)
        self.scenario_source: Optional[Callable[[], dict]] = None   # the editor's scenario now (a node drag)
        self.calc: Optional[QProcess] = None          # the real computation under way
        self._calc_path: Optional[str] = None
        self._reframe_next = True                     # the next run shown frames the camera (a file loaded)
        self._enable_playback(False)

    # ------------------------------------------------------------------ V2 computations
    def set_scenario(self, sc: dict) -> None:
        """The editor's scenario after a valid change (normalised); a change of object or group names, or of
        attributes with no effect on the physics (classification, scenario name), only updates the run shown,
        without propagating again (user, 29 October 2026)."""
        self.pending = sc
        self._show_sky()                               # (the skybox once a scenario is there)
        if self.truth is not None and self.sc is not None:
            names = _renaming(self.sc, sc)             # no effect on the paths (classification, names): the view
            if names is not None:                      # at once (user, 29 October 2026), nothing computed again
                self._rename(sc, names)
                return
        self._stop_calc()                              # (a real computation of the former scenario: stale)
        if self._live:
            self._preview_soon(sc)

    def _update_prop(self, busy: Optional[bool] = None) -> None:
        """"Propagate" active only when the user has to act: a large scenario, valid, changed since its last
        propagation, none under way."""
        self.bt_prop.setEnabled(False)                # (nothing to start: the preview follows the edits)

    def _rename(self, sc: dict, names: Dict[str, str]) -> None:
        """The run shown under the new names (rows, group members, attitudes, events), the scenario kept."""
        tr, g = self.truth, self.g
        group = [names.get(x, x) if x else x for x in tr.group_of]
        ids = []
        for i, oid in enumerate(tr.ids):
            if i and group[i] and "#" in oid:
                ids.append(f"{group[i]}#{oid.rsplit('#', 1)[1]}")
            else:
                ids.append(names.get(oid, oid))
        row = dict(zip(tr.ids, ids))
        tr.ids, tr.group_of = ids, group
        tr.att_ids = [row.get(x, x) for x in tr.att_ids]
        tr.att_events = [dict(e, id=row.get(e.get("id"), e.get("id"))) for e in tr.att_events]
        g.ids = [row.get(x, x) for x in g.ids]
        if self.selected:
            self.selected = row.get(self.selected, self.selected)
        self.sc = sc
        self._navigation = engine.Navigation(sc, tr)
        self._fill_lists(row)
        self._fill_events()
        self._colour_rows()
        self._draw_frame()

    def own_name(self) -> str:
        """The ship's name in the views (the scenario's ship.name, OWNSHIP by default)."""
        return shown_ship_name(self.sc)

    def _colour_rows(self) -> None:
        """Each row's colour: the colour of its classification (OWNSHIP: friendly)."""
        tr = self.truth
        self._row_ident = ["ship"] + [scn.identity_of(self.sc, tr.ids[i], tr.group_of[i] or None)
                                      for i in range(1, len(tr.ids))]
        self._row_rgb = np.array([_rgb(SHIP_COLOR if i == 0 else IDENTITY_COLORS.get(c, "#888888"))
                                  for i, c in enumerate(self._row_ident)], np.uint8)

    def _fill_lists(self, row: Optional[Dict[str, str]] = None) -> None:
        """The body the view is centred on kept (renamed by row), the default centre if it is no longer in the run."""
        cur = (row or {}).get(self.centre, self.centre)
        self.centre = cur if cur in [OWNSHIP] + self.g.ids + list(BODY_NAMES) else CENTRAL

    def set_centre(self, name: str) -> None:
        """Centre the view on this body (CENTRAL: the default centre) and frame what is around it."""
        self.centre = name or CENTRAL
        self._apply_centre(reframe=True)

    def propagate(self) -> None:
        """The preview of the scenario now."""
        if self.pending is not None:
            self._live = True
            self._preview_soon(self.pending)

    def _preview_soon(self, sc: dict) -> None:
        """The preview of sc at the next turn of the event loop (several changes meanwhile: the last one)."""
        self._preview_sc = sc
        if not self.preview_timer.isActive():
            self.preview_timer.start()

    def _do_preview(self) -> None:
        """The scenario's preview computed and shown (sim/preview: approximate, user 8 November 2026)."""
        sc, self._preview_sc = self._preview_sc, None
        if sc is None or getattr(self.plotter, "_closed", False):
            return
        self._preview_seq += 1                         # (a node drag's preview still under way: stale)
        self._preview_shown = self._preview_seq
        t0 = time.perf_counter()
        try:
            truth = preview.preview(sc)
        except Exception as exc:                       # (a scenario the model refuses: the former view kept)
            self.status.setText(f"preview failed: {type(exc).__name__}: {exc}")
            return
        g = sgeo.lazy_geometry(sc, truth)
        self._show_preview(sc, truth, g, 1e3 * (time.perf_counter() - t0), self.node.edits)

    def _preview_async(self, sc: dict) -> None:
        """During a node drag (user, 8 November 2026: the node lagged behind the mouse, the whole preview computed
        and drawn at each mouse event, 0.4 s): the preview computed in a background thread, the last scenario sent
        winning, shown when ready; the node follows the mouse meanwhile."""
        self._preview_seq += 1
        if self._pworker is None:
            self._pworker = _PreviewWorker()
            self._pworker.ready.connect(self._preview_ready)
            self._pworker.start()
        self._pworker.submit(self._preview_seq, sc, self.node.edits)

    def _preview_ready(self, seq: int, sc: dict, truth, g, ms: float, edits: int, err: str) -> None:
        if seq <= self._preview_shown or getattr(self.plotter, "_closed", False):
            return                                     # (older than the one shown, or than the release's own preview)
        if err:
            self._preview_shown = seq
            self.status.setText(f"preview failed: {err}")
            return
        wait = 1.0 / DRAG_FLEET_HZ - (time.perf_counter() - self._fleet_wall)
        if self.node.dragging() and wait > 0.0:        # the fleet drawn DRAG_FLEET_HZ times a second at most: the
            self._fleet_held = (seq, sc, truth, g, ms, edits)   # mouse's other events move the node alone
            if not self.fleet_timer.isActive():
                self.fleet_timer.start(int(math.ceil(1e3 * wait)))
            return
        self._fleet_held = None
        self._preview_shown = seq                      # (newer edits may be under way: shown meanwhile, behind them)
        self._fleet_wall = time.perf_counter()
        self._show_preview(sc, truth, g, ms, edits)

    def _fleet_due(self) -> None:
        held, self._fleet_held = self._fleet_held, None
        if held is not None and held[0] > self._preview_shown and not getattr(self.plotter, "_closed", False):
            self._preview_shown = held[0]
            self._fleet_wall = time.perf_counter()
            self._show_preview(*held[1:])

    def _show_preview(self, sc: dict, truth, g, ms: float, edits: int) -> None:
        self._preview_ms = ms
        same = (self.truth is not None and list(self.truth.ids) == list(truth.ids)
                and self.truth.body.name == truth.body.name and self._mode == "preview")
        self._mode = "preview"
        self.show_run(sc, truth, g, "preview", edits=edits, rebuild=not same)
        self.status.setText(f"preview (approximate): {len(g.ids)} objects, {_span_text(sc, truth)}, "
                            f"{self._preview_ms:.0f} ms")

    def _run_complete(self) -> bool:
        """The run shown is whole (a preview is computed in one go, a journal read whole); RTT-4: the record of the
        truth propagated live is not, until its run is over (Truth.complete)."""
        return self.truth is None or bool(getattr(self.truth, "complete", True))

    def node_edited(self, final: bool) -> None:
        """The manoeuvre node changed a value (user, 8 November 2026): the whole preview follows during a drag, in the
        background (every body reading the edited one too: an RV's interception); at the release the editor's
        validation sends the scenario (set_scenario)."""
        if final or not self._live or self.scenario_source is None:
            return
        try:
            sc = self.scenario_source()
        except Exception:                              # (an editor state that does not normalise: wait)
            return
        self._preview_async(sc)

    def propagate_loaded(self) -> None:
        """A scenario just created or opened: its preview at once (user, 30 October 2026); not for a scenario with
        problems (pending would still be the former one)."""
        self._view_cams = {}                          # (another scenario: every view at its default place again,
        #                                               user 13 December 2026)
        self._reframe_next = True                     # (its run framed by the camera, the next edits keep it)
        self._stop_calc()
        if self._valid and self.pending is not None:
            self._live = True
            self._preview_soon(self.pending)

    def stop_background(self) -> None:
        """The window closes: the playback, the preview to come and the real computation stopped before the view
        goes (a frame drawn without its render window)."""
        self._playing = False
        self.timer.stop()
        self.radar.deactivate()
        self.load_timer.stop()
        self.debounce.stop()
        self.preview_timer.stop()
        self.fleet_timer.stop()
        if self._pworker is not None:
            self._pworker.stop()
            self._pworker = None
        self._stop_calc()
        self._queued = None
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancelled = True
            self.worker.wait()

    # ------------------------------------------------------------------ the real computation (validated scenario)
    def run_journal(self) -> None:
        """The validated scenario's real computation (sim/run: the full model, its journal written next to the
        scenario, the radar's entry point), in a separate process (the view stays fluid), then its run shown."""
        path = self.get_path()
        if path is None:
            QMessageBox.information(self, "Simulator", "Save the scenario first: the journal is written next to it.")
            return
        if not self._valid:
            QMessageBox.information(self, "Simulator", "The scenario has problems: correct them before computing it.")
            return
        self._stop_calc()
        proc = QProcess(self)
        proc.setProgram(sys.executable)
        proc.setArguments(["-u", "-m", "sim.run", path])
        proc.setWorkingDirectory(APP_DIR)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self._calc_output)
        proc.finished.connect(self._calc_finished)
        self.calc, self._calc_path = proc, path
        self.status.setText("real computation: starting...")
        self.progress.setValue(0)
        proc.start()

    def _calc_output(self) -> None:
        """The computation's progress (lines "<stage> <percent> %" ended by a carriage return, sim/run.main)."""
        if self.calc is None:
            return
        text = bytes(self.calc.readAllStandardOutput()).decode("utf-8", "replace")
        self._calc_log = (getattr(self, "_calc_log", "") + text)[-2000:]
        parts = [x.strip() for x in text.replace("\n", "\r").split("\r") if x.strip()]
        if not parts:
            return
        last = parts[-1].split()
        if len(last) >= 3 and last[-1] == "%":
            try:
                f = float(last[-2]) / 100.0
            except ValueError:
                return
            self.progress.setValue(int(round(1000 * f)))
            self.status.setText(f"real computation: {last[0]} {100 * f:.0f} %")

    def _calc_finished(self, code: int, _status=None) -> None:
        proc, path = self.calc, self._calc_path
        self.calc = None
        if proc is None or path is None:
            return
        if code != 0:
            tail = getattr(self, "_calc_log", "").strip().splitlines()
            self.status.setText(f"real computation failed ({code}): {tail[-1] if tail else ''}")
            return
        try:
            sc, truth, g, _nav, _meta = engine.load_journal(engine.journal_paths(path)[0])
        except (OSError, ValueError, KeyError) as exc:
            self.status.setText(f"real computation: its journal could not be read: {exc}")
            return
        same = (self.truth is not None and list(self.truth.ids) == list(truth.ids)
                and self.truth.body.name == truth.body.name)
        self._mode = "run"
        self.show_run(sc, truth, g, "computed run", rebuild=not same)

    def _stop_calc(self) -> None:
        """The real computation under way stopped (the scenario changed, the window closes)."""
        proc, self.calc = self.calc, None
        self._calc_log = ""
        if proc is not None:
            try:
                proc.finished.disconnect()
                proc.readyReadStandardOutput.disconnect()
            except TypeError:
                pass
            proc.kill()
            proc.waitForFinished(2000)

    def open_journal(self) -> None:
        from ui.common.scenario_tab import SCENARIO_DIR            # the journals are written next to their scenarios
        start = os.path.dirname(self.get_path()) if self.get_path() else SCENARIO_DIR
        path, _ = QFileDialog.getOpenFileName(self, "Open a run", start, "Simulator journal (*.npz)")
        if not path:
            return
        try:
            sc, truth, g, _nav, _meta = engine.load_journal(path)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Simulator", f"{path}: {exc}")
            return
        self._view_cams = {}                          # (another scenario: every view at its default place again,
        #                                               user 13 December 2026)
        self._reframe_next = True
        self._stop_calc()
        self._mode = "run"
        self.show_run(sc, truth, g, f"journal {path}")

    def _start(self, job: Callable, what: str) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancelled = True
            self._queued = (job, what)
            return
        self.worker = SimWorker(job)
        self.worker.progress.connect(lambda st, f: (self.progress.setValue(int(1000 * f)),
                                                    self.status.setText(f"{st}...")))
        n = self.node.edits                           # the manoeuvres' changes this run takes in
        self.worker.done.connect(lambda res, n=n: self.show_run(*res, label=what, edits=n))
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self._after_worker)
        self.status.setText(f"{what}...")
        self.worker.start()

    def _on_failed(self, msg: str) -> None:
        self.status.setText(f"failed: {msg}")
        self._launched = None                         # (still to propagate)

    def _after_worker(self) -> None:
        if self._queued is not None:
            job, what = self._queued
            self._queued = None
            self.worker = None
            self._start(job, what)
        else:
            self._update_prop(busy=False)

    def show_run(self, sc: dict, truth, g: sgeo.Geometry, label: str = "", edits: Optional[int] = None,
                 rebuild: bool = True) -> None:
        """Display a propagated run (from the worker, a journal or the live front); edits: the manoeuvres' changes it
        takes in (the node's count when it was launched; None: all of them); rebuild False (L5: the same bodies and
        central body as the run shown, an edit taken up by the front): the scene kept, its data replaced."""
        if getattr(self.plotter, "_closed", False):    # (the view closed while the worker ran)
            return
        self._run_edits = self.node.edits if edits is None else edits
        self._live_cache = None
        # the camera framed again only for a file loaded, a journal or another central body: a propagation after an
        # edit (the manoeuvre node, a form) keeps the zoom and the place chosen (user, 8 November 2026)
        keep = (not self._reframe_next and self.truth is not None and truth is not None
                and self.truth.body.name == truth.body.name)
        self._reframe_next = False
        self.sc, self.truth, self.g = sc, truth, g
        self.sky.set_visible(self._sky_on(), False)    # (the skybox once a scenario is there)
        self._mt_input = None                          # (rows of the former run: fewer objects now, until the next frame)
        self._cpa_cache = {}                          # the closest approaches of the run shown
        # global view: the paths through every n-th truth record, n fixed for the run (no shimmer while playing)
        n_all = self.extent() / prop.LOG_STEP_S + 1.0      # (L5: the live run grows; DW-5c F7: t_known, endless)
        self._path_stride = _path_stride(truth, max(len(truth.t_s), n_all))
        self._coast_third = None                      # the other bodies' grid of the orbital vectors (_coast)
        self.progress.setValue(1000)
        self.status.setText(f"{label}: {len(g.ids)} objects, {_span_text(sc, truth)}")
        self.t = min(self.t, self.duration())
        rng = g.range_km[np.isfinite(g.range_km)]
        self._r_far = max(float(rng.max()), 1e-3) if rng.size else 10.0
        self._navigation = engine.Navigation(sc, truth)
        if rebuild or not self.node.dragging():       # the node's preview from the new run (during a drag, kept: it
            self.node.invalidate()                    # starts before the edited manoeuvre, where the runs are alike)
        self._triad_rgb = np.array([_rgb(cgeo.COLORS[k]) for k in ("axis_x", "axis_y", "axis_z")], np.uint8)
        self._colour_rows()
        self._fill_lists()
        self._fill_events()
        self._enable_playback(True)
        if rebuild:
            self._rebuild(keep_camera=keep)
        else:
            self._compute_markers()
            self._draw_frame()
            self._draw_volumes()
        self.run_shown.emit()

    def grow_run(self, truth, g) -> None:
        """RTT-4: the live record shown grew (or was rewritten after a seek back): its views taken, the scene kept,
        the instant shown kept; the farthest range a running maximum (the camera never zooms in by itself)."""
        if self.sc is None or getattr(self.plotter, "_closed", False):
            return
        r_far, t = self._r_far, self.t
        self.show_run(self.sc, truth, g, label="truth (live)", rebuild=False)
        self._r_far = max(r_far, self._r_far)
        self.t = t

    # ------------------------------------------------------------------ time
    def duration(self) -> float:
        """The run's length: the scenario's, or up to the ship's impact when its manoeuvres crash it (the run ends
        there, user 29 October 2026)."""
        if not self.sc:
            return 0.0
        d = scn.duration(self.sc)                    # (DW-5: math.inf without an end date)
        if self.truth is not None and not getattr(self.truth, "complete", True):
            return d                                  # (RTT-4: a live record: its end known once it is over)
        return min(d, float(self.truth.t_s[-1])) if self.truth is not None and len(self.truth.t_s) else d

    def t_known(self) -> float:
        """The last instant the record shown can be read at (RTT-4): the run's end, or the end of a live record so
        far (the reads ahead of the instant shown, PLN TRAJ, attitudes, closest approach, stop there)."""
        if self.truth is not None and not getattr(self.truth, "complete", True) and len(self.truth.t_s):
            return float(self.truth.t_s[-1])
        return self.duration()

    def span(self) -> float:
        """The slider's length (L5): the scenario's, or the run's once complete (it may end at the ship's impact);
        without an end date, the live record's end, growing with it (DW-5c, F6)."""
        if self._run_complete():
            return self.duration()
        d = self.scenario_duration()
        return d if math.isfinite(d) else self.t_known()

    def extent(self) -> float:
        """The run's length for the run-wide sizes (paths' stride, the orbital vectors' grid, the lines' fading): the
        run's (duration()), or without an end date the live record's end so far (DW-5c, F7)."""
        d = self.duration()
        return d if math.isfinite(d) else self.t_known()

    def horizon(self) -> float:
        """The end a preview path may reach (the manoeuvre node): the scenario's end, or without one the live
        record's end so far (DW-5c, F7)."""
        d = self.scenario_duration()
        return d if math.isfinite(d) else self.extent()

    def scenario_duration(self) -> float:
        """The scenario's length (the manoeuvre node's paths: beyond an impact the edit may avoid)."""
        return scn.duration(self.sc) if self.sc else 0.0     # (DW-5: math.inf without an end date)

    def set_controls_visible(self, on: bool) -> None:
        """P1 (user, 29 October 2026): no control of the view (its panel, the events, the playback bar, the state)
        before a file is created or opened; the 3D view alone."""
        self._controls = on
        self.view_panel.setEnabled(on)                  # (no scenario: every key shown, greyed; user 13 December 2026)
        on = True                                       # (user, 13 December 2026: every element of the UI shown at
        self.view_panel.setVisible(on)                  # start, a scenario loaded or not)
        radar_only = (self.lb_pace,)                    # (Truth / Radar / Both shown always, greyed without the radar)
        for i in range(self.play_bar.count()):
            w = self.play_bar.itemAt(i).widget()
            if w is not None:                           # (user, 11 December 2026: Truth / Radar / Both / Beams and
                w.setVisible(on and (w not in radar_only or self._radar_on))   # the pace only with the radar)
        for w in (self.status, self.progress, self.bt_prop):
            if not on:
                w.setVisible(False)
        if on:
            self.status.setVisible(True)
            self.progress.setVisible(True)
        self.side_panel.setVisible(on)
        self.info_panel.setVisible(on)

    def _enable_playback(self, on: bool) -> None:
        for w in (self.bt_back, self.bt_fwd, self.slider, self.cb_speed):
            w.setEnabled(on)
        self.bt_play.setEnabled(on and self._valid and not getattr(self, "_radar_pending", False))

    def set_valid(self, ok: bool) -> None:
        """The editor's validation (user, 30 October 2026): a scenario with problems cannot be played, Play greyed
        and any playback stopped; step and slider still show the last run."""
        self._valid = ok
        self._update_prop()
        if self._playing and not ok:
            self.toggle_play()
        self.bt_play.setEnabled(ok and self.truth is not None and not getattr(self, "_radar_pending", False))

    def set_time(self, t: float) -> None:
        self.t = float(np.clip(t, 0.0, self.duration()))
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(10000 * self.t / max(self.span(), 1e-9))))
        self.slider.blockSignals(False)
        self._draw_frame()
        if not self._playing:
            self._draw_volumes()

    def _on_slider(self, v: int) -> None:
        if self.sc is not None:
            self.set_time(v / 10000.0 * self.span())    # (L5: beyond the front, held at it)
            self.radar.seek(self.t)                      # (R5-min M8: the engine restarts there, empty)

    def step(self, k: int) -> None:
        if self.truth is None:
            return
        tl = self.truth.t_s
        i = int(np.searchsorted(tl, self.t + (1e-9 if k > 0 else -1e-9), side="right" if k > 0 else "left"))
        i = i if k > 0 else i - 1
        self.set_time(float(tl[int(np.clip(i, 0, len(tl) - 1))]))
        self.radar.seek(self.t)

    def toggle_play(self) -> None:
        if getattr(self, "_radar_pending", False):    # (user, 11 December 2026: no play / pause until the radar
            return                                    # is ready)
        if self.read_only and not self._playing:      # (bug of 6 December 2026: the hidden clock of the mission
            return                                    # preparation's global view went on after its pause)
        if self._playing:
            self._playing = False
            self.timer.stop()
            self.radar.pause()
            self._t_paused = self.t                   # (resumed there: the radar engine goes on, its state kept)
            self.bt_play.setIcon(uc.std_icon(self.bt_play, "SP_MediaPlay"))
            self.bt_play.repaint()                    # (the pause shown at once, user 11 November 2026)
            QTimer.singleShot(0, self._after_pause)
        elif self.sc is not None and self._valid:     # (the Space shortcut ignores the greyed button)
            if self.t >= self.duration() and self._run_complete():
                self.t = 0.0
            self._playing = True
            self._wall = time.perf_counter()
            if self.radar.active:
                # restarted (empty) only when the instant shown moved during the pause; the engine runs a little
                # after the pause asked (its own thread): its instant never equals the view's, and every resume
                # emptied its plots (user, 12 December 2026)
                if self.t != getattr(self, "_t_paused", None) and self.t != self.radar.t:
                    self.radar.seek(self.t)
                self.radar.play()
            self.timer.start(0)
            self.bt_play.setIcon(uc.std_icon(self.bt_play, "SP_MediaPause"))

    # ------------------------------------------------------------------ RMPv2 R5-min: the radar layer
    def start_radar(self, path: str, model: Optional[str] = None) -> None:
        """M1, M14 (the Radar Mission Player): the work file's radar prepared in the background (its plan rebuilt when
        its cache is missing or stale), then played with the clock. model (RT-6): the model played (sim.radar_run.
        MODELS; None: tool.display.rt.player_model, the real-time model)."""
        if self._playing:
            self.toggle_play()
        self._radar_pending = True                    # (play / pause greyed until ready or failed)
        self.bt_play.setEnabled(False)
        self._plans_notice = ""
        self.radar.activate(path, t0_s=self.t, speed=1.0, model=model)
        self.notice_busy(True)                        # (the loading in the centre notice: user 13 Dec 2026)

    def stop_radar(self) -> None:
        """The radar stopped, the view's own speeds back."""
        if self._playing:
            self.toggle_play()
        self.radar.deactivate()
        self.slider.set_marks([], group="plans")      # (the changes of plan of the radar stopped)
        self._played = {}                             # (the revisit played with it)
        if getattr(self, "_ach_res", None) is not None:     # (the plan's figures with it)
            self._ach_res = None
            self.set_achieved(None)
        self._radar_pending = False
        self.bt_play.setEnabled(self._valid and self.truth is not None)
        self._radar_on = False
        self._set_speeds(SPEEDS)
        self.lb_pace.setVisible(False)
        self._radar_hidden()

    def _radar_status(self, text: str, frac: float) -> None:
        self.status.setText(text)
        if frac >= 0.0:
            self.progress.setValue(int(round(1000 * frac)))

    def _plan_marks(self, extra=None) -> None:
        """The changes of plan on the timeline (user, 12 December 2026), in their own colour: the instants of the
        mission plans; without them the re-plannings online as they happen (extra: (t, text) to add)."""
        from PyQt5.QtGui import QColor
        setup = getattr(self.radar, "setup", None)
        if setup is None or self.sc is None:
            return
        span = max(self.span(), 1e-9)
        if setup.plan_set is not None:
            from radar.estimate import rules
            kind = rules.display_name(setup.plan_set.get("kind", ""))
            self._plan_mark_list = [(float(r["t_s"]), f"plan {kind} of t = {float(r['t_s']):g} s ({r.get('why', '')}, "
                                                      f"verdict {r.get('verdict')})") for r in setup.plan_set["instants"]]
        elif extra is not None:
            self._plan_mark_list = getattr(self, "_plan_mark_list", []) + [extra]
        elif getattr(setup, "model", "") == "realtime":    # (RT-6: the updates not marked, one every 10 s at least)
            self._plan_mark_list = [(0.0, "real-time model: the live plan, updated on triggers")]
        else:
            self._plan_mark_list = [(0.0, "plan RULES LIGHT of t = 0 s (online)")]
        self.slider.set_marks([(int(round(10000 * t / span)), f"{t:.1f} s  {txt}") for t, txt in self._plan_mark_list],
                              group="plans", color=QColor(PLAN_MARK_COLOR))

    def _radar_notice(self, text: str) -> None:
        """Mission plans decision 6 (user, 11 December 2026): the mission is played without mission plans, said on
        screen once it is loaded (not a refusal)."""
        self._plans_notice = text
        QMessageBox.information(self, "Radar", text)

    def _radar_ready(self) -> None:
        self._radar_pending = False
        self.notice_busy(False)
        self._plan_mark_list = []
        self._plan_marks()
        self.bt_play.setEnabled(self._valid and self.truth is not None)
        self._radar_on = True
        self._set_speeds(RADAR_SPEEDS)
        self.radar.seek(self.t)
        self.lb_pace.setVisible(True)
        for b in (*self.radar_view_buttons.values(), *self.dl_buttons.values()):
            b.setEnabled(True)
        self._send_datalink()                         # (the keys' states to the new process)
        for w in self._radar_opts:
            w.setEnabled(True)
        if self._radar_box is None:                   # (in the right column, no longer over the 3D view)
            self._radar_box = self.status_box
        self._radar_box.set_visible(True)
        self._show_pace()
        self._draw_frame()

    def _send_datalink(self) -> None:
        """DATALINK UP / DWN: the two keys' states to the radar (nothing while it does not run)."""
        if self._radar_on and hasattr(self.radar, "set_datalink"):
            self.radar.set_datalink(self.dl_buttons["up"].isChecked(), self.dl_buttons["down"].isChecked())

    def set_view_key(self, key: str, on: bool) -> bool:
        """VIEW-TOGGLES (user, 14 December 2026): the key "truth", "radar" (RADAR DATA) or "tactical" (TAC DISP) on or
        off, the others kept; the last key on is not switched off. The key's state after."""
        on = bool(on)
        if not on and not any(v for k, v in self.view_keys.items() if k != key):
            on = True                                 # (all off is not allowed)
        self.view_keys[key] = on
        self.radar_view_buttons[key].setChecked(on)
        if self.truth is not None:
            self._draw_frame()
        return on

    def set_view_keys(self, keys: Dict[str, bool]) -> None:
        """The three keys at once (the Player's start states, VIEW_KEYS_AT_START); at least one on (else TRUTH)."""
        ks = {k: bool(keys.get(k, False)) for k in self.view_keys}
        if not any(ks.values()):
            ks["truth"] = True
        self.view_keys = ks
        for k, b in self.radar_view_buttons.items():
            b.setChecked(ks[k])
        if self.truth is not None:
            self._draw_frame()

    def _radar_shows_truth(self) -> bool:
        # (VIEW-TOGGLES: the scenario's objects by the TRUTH key alone, before the radar runs too; OWNSHIP kept)
        return bool(self.view_keys["truth"])

    def _radar_data(self) -> bool:
        """RADAR DATA or TAC DISP on while the radar runs (the radar's data drawn)."""
        return bool(self.radar.active and (self.view_keys["radar"] or self.view_keys["tactical"]))

    def _radar_shows_plots(self) -> bool:
        # (user, 11 December 2026: the plots in every view, the global one included; TACDISP-PLOTS, user 14 December
        # 2026: the tactical display too, the S and Ku plots, their datablocks and the false alarms each by its key)
        return self._radar_data()

    def _radar_shows_tracks(self) -> bool:
        """The radar's tracks drawn: RADAR DATA (dots) or TAC DISP (tactical symbols; both on: symbols, once)."""
        return self._radar_data()

    def _tactical(self) -> bool:
        return bool(self.radar.active and self.view_keys["tactical"])

    def _ship_points(self, pts: np.ndarray, t: float) -> np.ndarray:
        """Points in the ship frame (km from the centre of gravity) -> the view's coordinates at t: the ship and
        orbital views turn them (_ship_to_view); the global view places them in ICRF around OWNSHIP."""
        if self._global():
            r, _v = sgeo.states_at(self.truth, float(t))
            m = self.truth.attitude("ship", float(min(t, self.t_known())))
            return r[0] + np.asarray(pts, float) @ m.T
        return np.asarray(pts, float) @ self._ship_to_view(t).T

    def _ship_points_of(self, pts: np.ndarray, ts: np.ndarray, t_now: float) -> np.ndarray:
        """PLOT-FRAME (user, 14 December 2026): points in the ship frame of their own instants ts (km from the centre
        of gravity) -> the view's coordinates at t_now: global view, placed in ICRF with the ship's position and
        attitude of their instant; ship and orbital views, turned from the ship's axes of their instant to t_now's
        (as _draw_track_trails). The instants clamped to [0, duration]."""
        pts = np.asarray(pts, float)
        out = np.empty_like(pts)
        if not len(pts):
            return out
        tc = np.clip(np.asarray(ts, float), 0.0, self.t_known())
        m_now = None if self._global() else self.truth.attitude("ship", float(min(t_now, self.t_known())))
        for t_k in np.unique(tc):
            sel = tc == t_k
            if m_now is None:
                out[sel] = self._ship_points(pts[sel], float(t_k))
            else:
                rot = self.truth.attitude("ship", float(t_k)).T @ m_now
                out[sel] = self._ship_points(pts[sel] @ rot, t_now)
        return out

    def _draw_detections(self) -> None:
        """M6, M11, M12: one 6-px dot per detection at its measured direction and range, the pending colour (no
        association in R5-min), its opacity falling linearly over tool.loop.detection_persist_s; true targets and
        false alarms alike."""
        name = f"{DYN}radar_plots"
        plots = self.radar.plots_at(self.t) if self._radar_shows_plots() else []
        if plots and not self.bt_show_fa.isChecked():      # (the confirmed plots only: user, 12-13 December 2026)
            plots = [(p, a) for p, a in plots if self.radar.confirmed(p)]
        show_s, show_ku = self.bt_s_plots.isChecked(), self.bt_ku_plots.isChecked()   # (user, 13 December 2026)
        plots = [(p, a) for p, a in plots if (show_ku if p.band == "Ku" else show_s)]
        # the colour of the classification of the plot's track (CMS or operator; pending until then: user)
        trs = self.radar.tracks() if hasattr(self.radar, "tracks") else []
        by_tid = {int(t["track"]): str(t.get("identity") or "pending") for t in trs}
        by_job = {int(t.get("job", -1)): str(t.get("identity") or "pending") for t in trs if t.get("job", -1) >= 0}
        idents = [by_tid.get(int(getattr(p, "track", -1)), "pending") if getattr(p, "track", -1) >= 0
                  else by_job.get(int(p.job), "pending") for p, _a in plots]
        # the plot's shape tells its band (user, 13 December 2026): S a square, Ku a round dot (one actor each)
        shapes = (("", False), ("_ku", True))
        if not plots:
            for sfx, _r in shapes:
                self._poly(name + sfx, np.zeros((0, 3)))
                self._poly(f"{DYN}radar_plots_confirmed{sfx}", np.zeros((0, 3)))
                self._poly(f"{DYN}radar_plots_proj{sfx}", np.zeros((0, 3)))
            return
        ku = np.array([p.band == "Ku" for p, _a in plots], bool)
        # gap E (user, 10 December 2026): the confirmed plots full and bigger, the rejected ones gone (plots_at), the
        # pending ones as before
        conf = np.array([self.radar.confirmed(p) for p, _a in plots], bool)
        pos = np.array([p.pos_ship_km for p, _a in plots], float)
        # PLOT-FRAME (user, 14 December 2026): each plot from the ship's frame of its own instant (the plots turned
        # with OWNSHIP during their persistence before), as the track trails
        pts = self._ship_points_of(sgeo.ARRAY_KM + pos, np.array([p.t_s for p, _a in plots], float), self.t)
        alpha = np.array([a for _p, a in plots])
        # the range projection as for the objects (user, 11 December 2026): partial, the plots and their copies in the
        # plane of the rings linked by the arcs; full, the copies only
        proj_on = self.cb_proj.isChecked() and not self._global()
        if proj_on:
            flat = self._to_plane(pts)
            if self.tg_proj_full.isChecked():
                pts = flat
            else:
                rgb = np.array([_rgb(IDENTITY_COLORS.get(i_, "#FFFF00")) for i_ in idents],
                               np.uint8)                        # (0-255, as the objects' colours)
                self._proj_arcs(f"{DYN}radar_plots_arcs", pts, rgb)
                rgba = np.empty((len(pts), 4), np.uint8)
                rgba[:, :3] = rgb
                rgba[:, 3] = np.clip(np.where(conf, 1.0, alpha) * 0.8 * 255.0, 0, 255).astype(np.uint8)
                for sfx, round_ in shapes:
                    sel = ku if round_ else ~ku
                    self._poly(f"{DYN}radar_plots_proj{sfx}", flat[sel] if sel.any() else np.zeros((0, 3)),
                               rgb=rgba[sel], style="points", point_size=PLOT_SIZE_PX,
                               render_points_as_spheres=round_, lighting=False)
        rgb_all = np.array([_rgb(IDENTITY_COLORS.get(i_, "#FFFF00")) for i_ in idents], np.uint8)
        for nm0, sel0, size, a in ((name, ~conf, PLOT_SIZE_PX, alpha),
                                   (f"{DYN}radar_plots_confirmed", conf, CONFIRMED_SIZE_PX, np.ones(len(plots)))):
            for sfx, round_ in shapes:
                nm, sel = nm0 + sfx, sel0 & (ku if round_ else ~ku)
                if not sel.any():
                    self._poly(nm, np.zeros((0, 3)))
                    continue
                rgba = np.empty((int(sel.sum()), 4), np.uint8)
                rgba[:, :3] = rgb_all[sel]
                rgba[:, 3] = np.clip(a[sel] * 255.0, 0, 255).astype(np.uint8)
                self._poly(nm, pts[sel], rgb=rgba, style="points", point_size=size, render_points_as_spheres=round_,
                           lighting=False)
        # the data blocks, S and Ku each on its switch, in the colour of the classification (one label set each)
        for ident in sorted(set(idents)):
            for band, on in (("S", self.bt_plot_data.isChecked()), ("Ku", self.bt_ku_data.isChecked())):
                ks = [k for k, (p, _a) in enumerate(plots) if on and idents[k] == ident and p.band == band]
                if ks:
                    self._labels(f"{DYN}radar_plot_data_{band}_{ident}", pts[ks],
                                 [self._plot_data(plots[k][0]) for k in ks], IDENTITY_COLORS.get(ident, "#FFFF00"),
                                 size=DATA_FONT, box=True)

    def _draw_tracks(self) -> None:
        """Gap F (user, 12 December 2026): each live track at its estimated position, a dot coloured by mode and level
        (TWS cyan; Ku green at L4 to red at L9; L10 magenta), its velocity vector as its free fall under the local
        gravity over the "Track velocity vector" duration (when on), its label (id,
        level, mode). The radar's estimate only (never Truth)."""
        name = f"{DYN}radar_tracks"
        trs = self.radar.tracks() if (self._radar_shows_tracks() and hasattr(self.radar, "tracks")) else []
        self._track_pts, self._track_rows, self._trk_clusters = {}, {}, []
        if not trs:
            self._poly(name, np.zeros((0, 3)))
            self._poly(f"{DYN}radar_track_vel", np.zeros((0, 3)))
            self._poly(f"{DYN}radar_track_trails", np.zeros((0, 3)))
            if not self._radar_shows_tracks():
                self._trk_hist = {}
            self._labels(f"{DYN}radar_track_labels", np.zeros((0, 3)), [], TRACK_TWS_COLOR, size=DATA_FONT)
            return
        pos = np.array([t["r_km"] for t in trs], float)
        vel = np.array([t["v_kmps"] for t in trs], float)
        # user, 13 December 2026: each track carried to the instant shown (the engine's step may end before or after
        # it): its position moved along its velocity, both turned from the ship's axes of its instant to the shown's
        t_now = float(min(self.t, self.t_known()))
        m_now = self.truth.attitude("ship", t_now)
        for k, t in enumerate(trs):
            ts_ = float(t.get("t_s", t_now))
            if abs(ts_ - t_now) > 1e-6:
                rot = self.truth.attitude("ship", float(min(max(ts_, 0.0), self.t_known()))).T @ m_now
                pos[k] = (pos[k] + (t_now - ts_) * vel[k]) @ rot
                vel[k] = vel[k] @ rot
        self._track_lag_s = max((abs(float(t.get("t_s", t_now)) - t_now) for t in trs), default=0.0)
        q = sgeo.ARRAY_KM + pos                          # from the centre of gravity, ship axes at t
        lead = float(self.sp_track_vel.value())          # (user, 13 December 2026: the operator's duration)
        p0 = self._ship_points(q, self.t)
        self._draw_track_trails(trs, t_now, m_now, {int(t["track"]): p0[k] for k, t in enumerate(trs)})
        # the velocity vector: where the track goes, its free fall from its estimate under the local gravity over the
        # "Track velocity vector" duration (user, 13 December 2026: an unpowered craft follows a curve, not a line),
        # drawn as a bare curve segment, no arrowhead (user, 13 December 2026; global view: ICRF paths; ship and
        # orbital views: relative to the ship's own free fall, in the view's frame at each instant)
        curves = None
        if self.bt_track_vel.isChecked():
            r_s, v_s = sgeo.states_at(self.truth, t_now)
            r_abs = r_s[0] + q @ m_now.T                 # ICRF from the central body (ship axes -> ICRF)
            v_abs = v_s[0] + vel @ m_now.T               # (the track's velocity is relative to the ship's, inertial)
            if self._global():
                curves = self._coast(r_abs, v_abs, lead, "_coast_tracks")
            else:
                curves = self._ship_coast(r_s, v_s, r_abs, v_abs, lead, "_coast_tracks")
        # the range projection as for the plots and the objects (user, 13 December 2026): full, the track, its
        # vector and its label in the plane of the rings; partial, its copy there linked by its arc
        if self.cb_proj.isChecked() and not self._global():
            if self.tg_proj_full.isChecked():
                p0 = self._to_plane(p0)
                if curves is not None:
                    curves = self._to_plane(curves)
            else:
                rgb_ = np.array([_rgb(IDENTITY_COLORS.get(str(t.get("identity") or "pending"), "#FFFF00"))
                                 for t in trs], np.uint8)
                self._proj_arcs(f"{DYN}radar_track_arcs", p0, rgb_)
                self._poly(f"{DYN}radar_track_proj", self._to_plane(p0), rgb=rgb_, style="points",
                           point_size=TRACK_SIZE_PX, render_points_as_spheres=False, lighting=False)
        # the colour of its classification, CMS or operator (pending until then: user, 13 December 2026)
        rgb = np.array([_rgb(IDENTITY_COLORS.get(str(t.get("identity") or "pending"), "#FFFF00")) for t in trs],
                       np.uint8)
        # selectable in every view (user, 13 December 2026): where drawn, with what the radar knows of it
        self._track_pts = {f"{TRACK_SEL}{t['track']}": p0[k] for k, t in enumerate(trs)}
        self._track_rows = {f"{TRACK_SEL}{t['track']}": dict(t, _r=pos[k], _v=vel[k]) for k, t in enumerate(trs)}
        dots = np.ones(len(trs), bool)
        if self._tactical():                          # the tactical display: symbols, a dot only without a file
            dots = self._track_symbols(trs, p0)
        if dots.any():
            self._poly(name, p0[dots], rgb=rgb[dots], style="points", point_size=TRACK_SIZE_PX,
                       render_points_as_spheres=False, lighting=False)
        else:
            self._poly(name, np.zeros((0, 3)))
        pl = _polylines(curves, np.isfinite(curves[..., 0])) if curves is not None else None
        if pl is not None:
            pts, lines, c, keep = pl
            col = np.repeat(np.asarray(rgb[keep], float), c, axis=0).astype(np.uint8)
            self._poly(f"{DYN}radar_track_vel", pts, lines=lines, rgb=col, lighting=False)
        else:
            self._poly(f"{DYN}radar_track_vel", np.zeros((0, 3)))
        for ident in sorted({str(t.get("identity") or "pending") for t in trs}):
            ks = [k for k, t in enumerate(trs) if str(t.get("identity") or "pending") == ident]
            self._labels(f"{DYN}radar_track_labels_{ident}", p0[ks],
                         [f"{track_name(trs[k]['track'])}" + (" ORT" if trs[k].get("ort") else "")   # (ORT: own RV track)
                          + f" L{trs[k]['level']} {trs[k]['mode'].upper()}" + _class_tag(trs[k])
                          + _manual_tag(trs[k]) + (" MAN" if trs[k].get("manoeuvre") else "")
                          + (f" LNK {int(trs[k]['link']):02d}" if trs[k].get("link") is not None else "")   # (UL-CORR)
                          + (" NOT OBS" if trs[k].get("observable") is False else "") for k in ks], IDENTITY_COLORS.get(ident, "#FFFF00"), size=DATA_FONT)

    def _uplink_places(self, msgs: dict, t_now: float) -> Tuple[List[int], np.ndarray]:
        """(Uplink V4) The friendly objects' places in the view at t_now: each received state (ICRF from the central
        body's centre) advanced to t_now along its velocity, taken to the ship's axes, then placed as the tracks
        are (_ship_points). (link numbers, (n, 3)); nothing from the truth."""
        nums = sorted(n for n, m in msgs.items() if m.get("kind") == "state" and m.get("frame") == "inertial")
        if not nums:
            return [], np.zeros((0, 3))
        r = np.array([np.asarray(msgs[n]["r_km"], float) + (t_now - float(msgs[n]["t_s"])) * np.asarray(
            msgs[n]["v_kms"], float) for n in nums])
        r_s, _v = sgeo.states_at(self.truth, t_now)
        m_now = self.truth.attitude("ship", t_now)
        return nums, self._ship_points((r - r_s[0]) @ m_now, self.t)

    def _draw_uplink(self) -> None:
        """TAC DISP (user, 16 December 2026, V1-V9): the friendly objects' own positions received through the data
        link, each as the friendly frame (no class on the link) at TAC DISP SIZE with its link number "LNK 01"; no
        grouping, no selection, no trail; drawn beside the radar's tracks, whether or not the radar holds the same
        body. Only the messages received are read, never the truth."""
        msgs = self.radar.uplink() if (self._tactical() and hasattr(self.radar, "uplink")) else {}
        nums, p = self._uplink_places(msgs, float(min(self.t, self.t_known()))) if msgs else ([], np.zeros((0, 3)))
        held = {int(o["link"]) for o in getattr(self, "_track_rows", {}).values() if o.get("link") is not None}
        if held and len(nums):                         # (UL-CORR C6: a link object a track is associated with is drawn
            keep = [k for k, n in enumerate(nums) if n not in held]      # by the track alone: "T0007 LNK 02")
            nums, p = [nums[k] for k in keep], p[keep]
        self._link_pts = {f"{LINK_SEL}{n}": p[k] for k, n in enumerate(nums)}      # (UL-INFO: pickable, selectable)
        path = v3.tactical_symbol_path("friendly", None)
        if len(nums) and path:
            self._symbols(p, [path] * len(nums), tag="link_")
        elif len(nums):
            self._poly(f"{DYN}uplink_dots", p, rgb=np.tile(_rgb(IDENTITY_COLORS["friendly"]), (len(nums), 1)).astype(np.uint8),
                       style="points", point_size=TRACK_SIZE_PX, render_points_as_spheres=False, lighting=False)
        self._labels(f"{DYN}uplink_labels", p, [f"LNK {n:02d}" for n in nums], IDENTITY_COLORS["friendly"],
                     size=DATA_FONT)

    def _track_symbols(self, trs: list, p0: np.ndarray) -> np.ndarray:
        """Tactical display (user, 14 December 2026): each track's tactical symbol at p0 (v3.tactical_symbol_path: the
        frame and colour of its adopted identity, "pending" by default; the CMS's most probable class from
        TACTICAL_CLASS_MIN_PROB on, the frame alone below it), at the truth symbols' size (TAC DISP SIZE); tracks of
        one identity and shown class close on screen as one multitrack ("grouping" switch), their number under it.
        The tracks' own fields only, never the truth. Returns which tracks have no symbol file (drawn as dots)."""
        idents = [str(t.get("identity") or "pending") for t in trs]
        classes = [v3.track_class(t, TACTICAL_CLASS_MIN_PROB) for t in trs]
        clusters = self._track_clusters(p0, idents, classes) if self.cb_grouping.isChecked() else []
        lone = np.ones(len(trs), bool)
        for c in clusters:
            lone[c["k"]] = False
        ks = np.flatnonzero(lone)
        members = [np.array([k]) for k in ks] + [np.asarray(c["k"]) for c in clusters]
        paths = ([v3.tactical_symbol_path(idents[k], classes[k]) for k in ks] +
                 [v3.tactical_symbol_path(c["ident"], c["cls"], multi=True) for c in clusters])
        q = np.r_[p0[ks], np.array([c["q"] for c in clusters]).reshape(-1, 3)]
        have = [n for n, p in enumerate(paths) if p]
        if have:
            self._symbols(q[have], [paths[n] for n in have])
        if clusters:
            self._mt_counts(clusters)
        self._trk_clusters = [(np.asarray(c["q"], float), [f"{TRACK_SEL}{trs[k]['track']}" for k in c["k"]])
                              for c in clusters]               # (box selection: a multitrack brings its members)
        dots = np.zeros(len(trs), bool)
        for n, p in enumerate(paths):
            if p is None:
                dots[members[n]] = True
        return dots

    def _track_clusters(self, pts: np.ndarray, idents: List[str], classes: List[Optional[str]]) -> List[dict]:
        """The multitracks of the tactical display: the truth objects' screen grouping (fast.multitrack_labels, as
        _multitracks: within MULTITRACK_PX x the UI size of one another, except a track the view shows less than
        MULTITRACK_OFF_KM high at its own depth) by identity and shown class; no data-box link (the track labels are
        not data boxes): k (indices), q (their mean place), ident, cls."""
        if len(pts) < 2:
            return []
        pts = np.asarray(pts, float)
        xy, ok = self._display_xy(pts)
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (pts - np.asarray(cam.GetPosition())) @ fwd
        near = 2.0 * depth * math.tan(math.radians(0.5 * cam.GetViewAngle())) < MULTITRACK_OFF_KM
        names: Dict[Tuple[str, str], int] = {}
        code = np.array([names.setdefault((i, c or ""), len(names)) for i, c in zip(idents, classes)], np.int64)
        code = np.where(ok, code, -1).astype(np.int64)
        labels = fast.multitrack_labels(np.nan_to_num(xy), code, float(MULTITRACK_PX * self.ui_scale), 0.0, 0.0, near)
        keep = np.flatnonzero(labels >= 0)
        keep = keep[np.argsort(labels[keep], kind="stable")]
        groups = np.split(keep, np.flatnonzero(np.diff(labels[keep])) + 1) if len(keep) else []
        return [dict(k=mem, q=pts[mem].mean(axis=0), ident=idents[mem[0]], cls=classes[mem[0]]) for mem in groups]

    def _draw_track_trails(self, trs: list, t_now: float, m_now: np.ndarray, cur_pts: Optional[dict] = None) -> None:
        """TRK TRLS (user, 13 December 2026): each track's past estimates over the DUR beside, fading as the truth
        trails did; global view: ICRF around OWNSHIP at each instant; ship and orbital views: turned to the shown
        instant's axes. Smoothed and cheap (user, 15 December 2026, T1-T4): each estimate placed once on arrival (its
        ICRF offset from OWNSHIP and its ICRF place, from the ship's state and attitude of its instant); the trail
        drawn through one point every TRAIL_STEP_S, each the centred mean of the estimates over TRAIL_SMOOTH_S (a
        point whose window is complete kept), ended at the track's current place; per frame one turn for all."""
        name = f"{DYN}radar_track_trails"
        cur_pts = cur_pts or {}                          # (track number -> its drawn place in the view)
        hist = getattr(self, "_trk_hist", None)
        if hist is None or any(h["t"] and h["t"][-1] > t_now + 1e-6 for h in hist.values()):
            hist = self._trk_hist = {}                   # (a new run, or time went back: start again)
        dur = float(self.sp_dur.value())
        half = 0.5 * TRAIL_SMOOTH_S
        live = {}
        t_kn = self.t_known()
        for t in trs:
            k = int(t["track"])
            live[k] = t
            ts_ = float(t.get("t_s", t_now))
            h = hist.setdefault(k, {"t": [], "c": [], "g": [], "grid": {}})
            if not h["t"] or ts_ > h["t"][-1] + 1e-6:
                tc = float(min(max(ts_, 0.0), t_kn))
                c = (sgeo.ARRAY_KM + np.asarray(t["r_km"], float)) @ self.truth.attitude("ship", tc).T
                r_s, _v = sgeo.states_at(self.truth, tc)
                h["t"].append(ts_)
                h["c"].append(c)
                h["g"].append(r_s[0] + c)
        for k in list(hist):
            h = hist[k]
            if k not in live:
                del hist[k]
                continue
            n = int(np.searchsorted(np.asarray(h["t"]), t_now - dur - half))
            if n:
                for key in ("t", "c", "g"):
                    del h[key][:n]
            for tg in [x for x in h["grid"] if x < t_now - dur]:
                del h["grid"][tg]
            if not h["t"]:
                del hist[k]
        if not self.cb_trails.isChecked() or not hist:
            self._poly(name, np.zeros((0, 3)))
            return
        glob = self._global()
        if glob:
            turn = None
        else:
            turn = m_now @ self._ship_to_view(t_now).T   # (an ICRF offset -> the view at t_now)
        pts, lines, cols = [], [], []
        n0 = 0
        g0 = math.ceil((t_now - dur) / TRAIL_STEP_S) * TRAIL_STEP_S
        for k, h in hist.items():
            ts = np.asarray(h["t"])
            vals = None
            tq, q = [], []
            for tg in np.arange(g0, ts[-1] + 1e-9, TRAIL_STEP_S):
                key = round(float(tg), 6)
                got = h["grid"].get(key)
                if got is None:
                    a_, b_ = np.searchsorted(ts, tg - half), np.searchsorted(ts, tg + half, side="right")
                    if b_ <= a_:
                        continue                         # (no estimate around it: a gap)
                    if vals is None:
                        vals = (np.asarray(h["g"], float), np.asarray(h["c"], float))
                    got = (vals[0][a_:b_].mean(axis=0), vals[1][a_:b_].mean(axis=0))
                    if tg + half <= ts[-1]:                # (its window complete: kept)
                        h["grid"][key] = got
                tq.append(float(tg))
                q.append(got[0] if glob else got[1])
            q = np.asarray(q, float).reshape(-1, 3)
            if not glob:
                q = q @ turn
            cur = cur_pts.get(k)                         # (ended where the track's symbol is drawn)
            if cur is not None:
                q = np.r_[q, np.asarray(cur, float)[None, :]]
                tq.append(t_now)
            if len(q) < 2:
                continue
            if self.cb_proj.isChecked() and self.tg_proj_full.isChecked() and not glob:
                q = self._to_plane(q)
            a = TRAIL_ALPHA * np.clip((np.asarray(tq) - (t_now - dur)) / max(dur, 1e-12), 0.0, 1.0)
            pts.append(q)
            lines.append(np.r_[len(q), np.arange(n0, n0 + len(q))])
            colour = _rgb(IDENTITY_COLORS.get(str(live[k].get("identity") or "pending"), "#FFFF00"))
            cols.append(np.c_[np.repeat(np.asarray(colour, float)[None, :], len(q), 0), 255.0 * a])
            n0 += len(q)
        if not pts:
            self._poly(name, np.zeros((0, 3)))
            return
        self._poly(name, np.concatenate(pts), lines=np.concatenate(lines),
                   rgb=np.concatenate(cols).astype(np.uint8), lighting=False, line_width=2)

    def _plot_data(self, p) -> str:
        """The data block of a plot: what the radar knows (no truth: never whether it is a false alarm)."""
        d = np.asarray(p.dir_ship, float)
        az = math.degrees(math.atan2(d[1], d[0])) % 360.0
        el = math.degrees(math.asin(max(-1.0, min(1.0, float(d[2])))))
        snr = "" if not math.isfinite(p.snr_db) else f"  SNR {p.snr_db:.1f} dB"
        return (f"t {p.t_s:.2f} s  F{p.face} {p.band}\n"
                f"R {p.range_km:.1f} km  Rr {p.range_rate_mps:+.0f} m/s\n"
                f"az {az:.2f}  el {el:+.2f} deg{snr}\n"
                f"{self.radar.plot_status(p)}")

    def _draw_beams(self) -> None:
        """M20: the search beams the arrays transmit, each a truncated cone from its real aperture (the face, or the
        sub-aperture of a partition dwell) at its real -3 dB TX beamwidth to its volume's range (radar/loop/beams.py),
        shown for its real dwell: the looks met since the frame before (a look shorter than a frame drawn in one
        frame); paused, the looks transmitting at the instant. Blue, constant opacity; the confirmations and the
        track updates have no beam before R3 (E1)."""
        name, edge = f"{DYN}radar_beams", f"{DYN}radar_beam_ends"
        t = float(self.t)
        t_a = self._beam_t_prev
        self._beam_t_prev = t
        got = None
        if self._radar_shows_tracks() and self.bt_beams.isChecked():   # (TAC DISP too: its own key, user 14 Dec)
            if t_a is None or t_a > t or t - t_a > BEAM_KEEP_S:   # (a jump, a restart: the instant alone)
                t_a = t
            if t > t_a:
                self._beam_span = t - t_a
            elif getattr(self, "_beam_span", 0.0) > 0.0:     # paused (user, 11 December 2026: no beam was seen, a
                t_a = t - self._beam_span                     # dwell of ms rarely holds the instant): the looks of
            got = self.radar.beams_between(t_a, t)            # the last frame played
        self._draw_cones(name, edge, got, t, BEAM_COLOR)
        self._draw_conf_looks(t_a, t)

    def _draw_cones(self, name: str, edge: str, got, t: float, color: str) -> None:
        """Beams as truncated cones (radar/loop/beams format: base, directions, range, face), in color."""
        if got is None or len(got[2]) == 0:
            self._surface(name, np.zeros((0, 3)), np.zeros(0, np.int64))
            self._poly(edge, np.zeros((0, 3)))
            return
        base, d, rng, _face = got
        n, k = base.shape[0], base.shape[1]
        near = sgeo.ARRAY_KM + 1e-3 * base                                  # (n, k, 3) km from the centre of gravity
        far = near + rng[:, None, None] * d
        pts = self._ship_points(np.concatenate([near, far], axis=1).reshape(-1, 3), t)   # per beam: k near, k far
        topo = self._cone_topo.get((n, k))           # (the faces and outlines of n beams of k sides, kept)
        if topo is None:
            i = np.arange(k)
            j = (i + 1) % k
            quad = np.c_[np.full(k, 4), i, j, k + j, k + i]                 # (k, 5) for one beam
            off = (2 * k * np.arange(n))[:, None, None]
            faces = np.concatenate([np.full((n, k, 1), 4, np.int64), quad[None, :, 1:] + off], axis=2).ravel()
            ring = np.c_[np.full(n, k + 1), (k + np.r_[i, 0])[None, :] + 2 * k * np.arange(n)[:, None]]
            if len(self._cone_topo) > 64:
                self._cone_topo.clear()
            topo = self._cone_topo[(n, k)] = (faces, ring.ravel().astype(np.int64))
        self._surface(name, pts, topo[0], color=color, opacity=BEAM_OPACITY, lighting=False)
        self._poly(edge, pts, lines=topo[1], color=color, opacity=BEAM_OUTLINE_OPACITY, lighting=False)

    def _draw_conf_looks(self, t_a, t) -> None:
        """Gap E: the confirmation looks (S touch, Ku looks and clusters) of the frame as beams like the search ones
        (the face's aperture, the look's real -3 dB width, its real duration) up to the plot each confirms (user, 11
        December 2026), in the confirmation colour."""
        got = (self.radar.conf_beams_between(t_a if t_a is not None else t, t)
               if (self._radar_shows_tracks() and self.bt_beams.isChecked()) else None)
        self._draw_cones(f"{DYN}radar_conf_looks", f"{DYN}radar_conf_ends", got, t, CONF_LOOK_COLOR)

    def _surface(self, name: str, pts: np.ndarray, faces: np.ndarray, **style) -> None:
        """A dynamic surface (the M20 beams): one actor, its mesh replaced in place at each frame (the count of
        beams changes); hidden when not drawn in a frame."""
        self._used.add(name)
        e = self._dyn.get(name)
        if len(pts) == 0:
            if e is not None:
                e[2].SetVisibility(False)
            return
        if e is not None and e[0] == ("surface", len(pts), id(faces)):   # (the same beams' count: points alone)
            _set_points(e[1], np.asarray(pts, float))
            e[1].Modified()
            e[2].SetVisibility(True)
            return
        new = pv.PolyData(np.asarray(pts, float), faces=np.asarray(faces, np.int64))
        if e is None:
            mesh = new
            actor = self.plotter.add_mesh(mesh, name=name, render=False, **style)
            _near_camera_precision(actor, mesh)
            self._dyn[name] = [("surface", len(pts), id(faces)), mesh, actor]
            self._poly_color[name] = style.get("color")
            return
        e[1].ShallowCopy(new)
        e[0] = ("surface", len(pts), id(faces))
        e[1].Modified()
        e[2].SetVisibility(True)

    def _show_radar_box(self, force: bool = False) -> None:
        """M17, M18: per face looks / detections / false alarms per second, then the attitude turned since t_nav and
        the real sky noise against the plan's per face (orange beyond tool.loop.drift_*_alert_*); a few times a
        second of wall time at most."""
        box = self._radar_box
        if box is None:
            return
        if not self.radar.active:                     # (the panel stays shown, idle: user 13 December 2026)
            if box._rows and box._rows[0][0] != "text":
                box.set_idle()
            if getattr(self, "_hold_lines", None):     # (H3: no hold line without the radar)
                self._hold_lines = {}
                self._place_volumes()
            return
        self._hold_refresh()
        now = time.perf_counter()
        if not force and now - self._radar_box_wall < RADAR_BOX_PERIOD_S:
            return
        self._radar_box_wall = now
        res = self.radar.plan_result()                # (user, 12 December 2026: the volumes' second line, the figures
        if res is not getattr(self, "_ach_res", None):     # the plan played now achieves; refreshed at each change)
            self._ach_res = res
            from ui.common.results_tab import achieved_of
            self.set_achieved(achieved_of(res) if res else None)
        now = time.monotonic()                        # (the revisit played, twice a second of wall time)
        if now - getattr(self, "_played_wall", 0.0) >= 0.5:
            self._played_wall = now
            played = self.radar.played_rr()
            if played != getattr(self, "_played", {}):
                self._played = played
                if self._vol:
                    self._place_volumes()
        plan_lines = []                               # the plan's lines (text, colour), drawn by the panel
        period, rec = self.radar.replan()             # rule planner P6: the re-planning of the play
        model = self.radar.model() if hasattr(self.radar, "model") else ""
        if model:                                     # (RT-6: the model played, first)
            kind = ""
            setup = getattr(self.radar, "setup", None)
            if model == "mission_plans" and getattr(setup, "plan_set", None):
                from radar.estimate import rules
                kind = " " + rules.display_name(setup.plan_set.get("kind", ""))
            plan_lines.append((MODEL_NAMES.get(model, model.upper()) + kind, TEXT_COLOR))
        if model == "realtime":                       # RT-6: its last update, the sky's age (user #30)
            from ui.theme import tokens as _tk
            if rec is None:
                plan_lines.append(("live plan: preparing", TEXT_COLOR))
            else:
                plan_lines.append((f"update {rec.get('updates', 0)} of t = {rec['t_asked_s']:.0f} s ({rec['why']}, "
                                   f"{1e3 * rec['plan_wall_s']:.0f} ms, "
                                   f"{'adopted' if rec.get('changed') else 'unchanged'} at "
                                   f"{rec['t_done_s']:.0f} s)", TEXT_COLOR))
                if rec.get("error"):
                    plan_lines.append((f"live update failed ({rec['error'][:60]}): plan kept", ALERT_COLOR))
                age = float(rec.get("sky_age_s", 0.0))
                if age > 0.0:                         # (it grows with the play until the next update)
                    age += max(0.0, float(self.t) - float(rec["t_asked_s"]))
                plan_lines.append((f"sky age {age:.0f} s", _tk.CAUTION if age > SKY_AGE_WARN_S else TEXT_COLOR))
                if rec.get("slow_s", 0.0) > 0.0:
                    plan_lines.append((f"pace slowed: {rec['slow_s']:.1f} s waiting for the sky", ALERT_COLOR))
        elif period < 0:                              # the mission plans, each at its instant
            if rec is None:
                plan_lines.append(("mission plans: plan of t = 0 s", TEXT_COLOR))
            elif rec.get("error"):
                plan_lines.append((f"mission plan of {rec['t_asked_s']:.0f} s not read ({rec['error'][:50]})",
                                   ALERT_COLOR))
            else:
                plan_lines.append((f"mission plan of t = {rec['t_asked_s']:.0f} s ({rec.get('why', '')})", TEXT_COLOR))
        elif period > 0 and rec is not None and not rec.get("error") and rec is not getattr(self, "_plan_mark_rec", None):
            self._plan_mark_rec = rec                 # (online: each re-planning marked when it is done)
            self._plan_marks((float(rec["t_done_s"]), f"plan RULES LIGHT of t = {rec['t_asked_s']:.0f} s "
                                                      f"({rec.get('why', '')}, online)"))
        if period > 0:
            if getattr(self, "_plans_notice", ""):
                plan_lines.append(("NO MISSION PLANS: RULES LIGHT online", ALERT_COLOR))
            if rec is None:
                plan_lines.append((f"re-planning every {period:g} s: plan of t = 0 s", TEXT_COLOR))
            elif rec.get("error"):
                plan_lines.append((f"re-planning failed at {rec['t_asked_s']:.0f} s ({rec['error'][:50]})",
                                   ALERT_COLOR))
            else:
                late = rec["delay_s"] > 1e-6
                plan_lines.append((f"plan of t = {rec['t_asked_s']:.0f} s ({rec['plan_wall_s']:.0f} s to plan"
                                   + (f", {rec['delay_s']:.0f} s late" if late else "") + ")",
                                   ALERT_COLOR if late else TEXT_COLOR))
        r = self.radar                                # RADAR STATUS drawn (user, 13 December 2026: gauges, not text)
        box.set_visible(True)
        box.update_status(shown_ship_name(self.sc),
                          r.live_load() if hasattr(r, "live_load") else {},
                          r.thermal() if hasattr(r, "thermal") else {},
                          r.rates() or {},
                          r.latency() if hasattr(r, "latency") else {},
                          r.track_stats() if hasattr(r, "track_stats") else {},
                          r.tracks() if hasattr(r, "tracks") else [],
                          r.drift(),
                          plan_lines,
                          carried_s=getattr(self, "_track_lag_s", 0.0))

    def _hold_refresh(self) -> None:
        """H1 + H3 (Documentation/radar/Volume_hold_display.md, user 13 December 2026): the volumes the radar no longer holds
        (radar/rf/hold.py: the attitude at t against the plan played and t_nav), their label's hold line with the
        anti-flicker; every tool.display.hold.refresh_s of wall time at most."""
        now = time.monotonic()
        if now - getattr(self, "_hold_wall", 0.0) < rhold.REFRESH_S:
            return
        self._hold_wall = now
        old = getattr(self, "_hold_lines", None) or {}
        lines = {}
        mis = self.mission
        if mis is not None and self.truth is not None:
            try:
                hm = getattr(self, "_hold_map", None)
                if hm is None or hm.mission is not mis:
                    hm = self._hold_map = rhold.HoldMap(mis)
                    self._hold_flags = rhold.HoldFlags()
                _period, rec = self.radar.replan()
                t_nav = float(mis.get("t_nav_s", 0.0) or 0.0)
                t_plan = float(rec["t_asked_s"]) if rec and not rec.get("error") else t_nav
                nav = self._navigation.message
                recs = hm.update(nav(self.t), self.radar.plan_result(), nav(t_plan), nav(t_nav))
                shown = self._hold_flags.step(self.t, {s: rhold.flagged(r) for s, r in recs.items()})
                for s, r in recs.items():             # (shown while the clearing waits: the last line kept)
                    if shown.get(s):
                        ln = rhold.label_line(r) or old.get(s)
                        if ln:
                            lines[s] = ln
            except Exception:  # noqa: BLE001 -- a mission the hold map refuses: no hold line
                lines = {}
        if lines != old:
            self._hold_lines = lines
            if self._vol:
                self._place_volumes()

    def _radar_failed(self, msg: str) -> None:
        self._radar_pending = False
        self.notice_busy(False)
        self.bt_play.setEnabled(self._valid and self.truth is not None)
        self.lb_pace.setVisible(False)
        self._radar_hidden()

    def _radar_hidden(self) -> None:
        self._radar_on = False
        for k, b in self.radar_view_buttons.items():   # (shown always, greyed: user 13 December 2026; TRUTH
            b.setEnabled(k == "truth")                  # never greyed, VIEW-TOGGLES)
        for b in self.dl_buttons.values():
            b.setEnabled(False)
        for w in self._radar_opts:
            w.setEnabled(False)

    def _set_speeds(self, speeds) -> None:
        """The speed list (the editor's, or the radar layer's capped at x100: M4, M13), the nearest speed kept."""
        cur = self._speeds[self.cb_speed.currentIndex()] if self.cb_speed.count() else 1
        self.cb_speed.blockSignals(True)
        self.cb_speed.clear()
        self.cb_speed.addItems([f"x{s:g}" for s in speeds])
        k = max((i for i, s in enumerate(speeds) if s <= cur), default=0)
        self.cb_speed.setCurrentIndex(k)
        self.cb_speed.blockSignals(False)
        self._speeds = tuple(speeds)
        self._on_speed(k)

    def _on_speed(self, k: int) -> None:
        if 0 <= k < len(self._speeds):
            self.radar.set_speed(float(self._speeds[k]))

    def _show_pace(self) -> None:
        """M4: x asked / x achieved, orange when the engine does not hold the pace (the clock slows down)."""
        err = self.radar.error()
        if err:
            self.lb_pace.setText("radar stopped")
            self.lb_pace.setToolTip(err)
            self.lb_pace.setStyleSheet(f"color: {ALERT_COLOR};")
            return
        asked, got, alert = self.radar.pace()
        if asked is None:
            return
        self._show_radar_box()
        lag = bool(getattr(self.radar, "truth_lag", False))     # RTT-3: the truth stream holds the play back
        self.lb_pace.setText(f"x{asked:g} / " + (f"x{got:.0f}" if got is not None else "-")
                             + ("  TRUTH LAG" if lag else "") + ("  PREDICTING..." if self._predicting() else ""))
        self.lb_pace.setStyleSheet(f"color: {ALERT_COLOR}; font-weight: bold;" if alert or lag else "")

    def _predicting(self) -> bool:
        """RTT-5a (A10): after a live event the display's look-ahead record is computed again from the event on; until
        it is sim.stream.lookahead_s ahead of the instant shown again (less sim.stream.lead_s) the predicted future
        (PLN TRAJ, closest approach) stops short of its horizon."""
        if not getattr(self.radar, "live_events", None) or self.truth is None or getattr(self.truth, "complete", True):
            return False
        from infra.params import P
        ahead = float(P.get("sim.stream.lookahead_s"))
        return self.t_known() < min(self.t + ahead, self.scenario_duration()) - float(P.get("sim.stream.lead_s"))

    def _after_pause(self) -> None:
        if not self._playing:
            self._draw_frame()                        # (the data boxes' texts at t)
            self._draw_volumes()

    def _tick(self) -> None:
        """One frame; the next is scheduled after it with at least MIN_IDLE_MS left to the event loop, so the mouse
        (zoom, rotation) stays live during the playback whatever a frame costs."""
        if not self._playing:
            return
        now = time.perf_counter()
        log = self._perf()
        if log is not None and self._tick_end is not None and now - self._tick_end < 1.0:   # (not after a pause)
            log.add("view.gap", now - self._tick_end, 0.0)
        c0 = time.thread_time()
        dt = (now - self._wall) * self._speeds[self.cb_speed.currentIndex()]
        self._wall = now
        t = self.t + dt
        if self.radar.active:                         # R5-min M4: the instant the radar engine reached
            t = self.radar.t
            with Timed(log, "view.pace_box"):
                self._show_pace()
        if t >= self.duration():                      # L5: the end of the run, or the front: the clock waits there
            t = self.duration()
            if self._run_complete():
                self.toggle_play()
        with Timed(log, "view.set_time"):
            self.set_time(t)
        # light playback in the player (R5m-e, user 10 December 2026: the rule of the RMP, scene_view.PLAY_HEAVY_S):
        # while the radar plays, the volumes are only turned with their frames, rebuilt at most every PLAY_HEAVY_S
        # (a rebuild cost up to 440 ms per frame at x100) and on pause (_after_pause)
        light = self.radar.active and now - self._vol_heavy < sv.PLAY_HEAVY_S
        self.defer_rebuild = light
        try:
            with Timed(log, "view.volumes"):
                self._draw_volumes()
        finally:
            self.defer_rebuild = False
        if self.radar.active and not light:
            self._vol_heavy = now
        if log is not None:
            end = time.perf_counter()
            log.add("view.frame", end - now, time.thread_time() - c0)
            asked, achieved, _al = self.radar.pace()
            log.frame(float(self.t), asked, achieved)
            self._tick_end = end
        if self._playing:
            spent_ms = 1000.0 * (time.perf_counter() - now)
            self.timer.start(int(max(MIN_IDLE_MS, 1000.0 / max(FPS, 1) - spent_ms)))

    def _k(self) -> int:
        """Index of the recorded instant nearest to t."""
        return int(np.clip(np.rint(np.interp(self.t, self.g.t_s, np.arange(len(self.g.t_s)))), 0, len(self.g.t_s) - 1))

    # ------------------------------------------------------------------ L4 events
    def _fill_events(self) -> None:
        ev: List[Tuple[float, str]] = []
        tr, sc = self.truth, self.sc
        for i, oid in enumerate(tr.ids):
            if i and tr.t_appear_s[i] > 0.0:
                ev.append((float(tr.t_appear_s[i]), f"{oid} appears"))
            if np.isfinite(tr.t_pn_start_s[i]):
                ev.append((float(tr.t_pn_start_s[i]), f"{oid} starts terminal guidance (PN)"))
            if np.isfinite(tr.t_impact_s[i]):
                ev.append((float(tr.t_impact_s[i]), f"{oid} impacts the {tr.body.name}"))
        for o in [dict(sc.get("ship", {}), id="ship")] + sc.get("objects", []) + sc.get("groups", []):
            for m in o.get("manoeuvres", []):
                if m["type"] in ("impulse", "burn"):
                    ev.append((float(m["t_s"]), f"{o['id']} {m['type']}"))
        for e in tr.att_events:
            ev.append((float(e["t_s"]), f"{e['id']} {e['kind']}"))
        if self.node.dragging():                       # (during a node drag, the former shadow marks: 46 ms each,
            shade = [e for e in getattr(self, "events", []) if e[1].startswith("ship ") and "shadow" in e[1]]
        else:                                          # taken again at the release)
            shade = []
            for a, b in engine._periods(self.g.t_s, self.g.ship_shadow > 0.0):
                shade.append((a, "ship enters the shadow"))
                if b < self.t_known():
                    shade.append((b, "ship leaves the shadow"))
        self.events = sorted(ev + shade)
        span = max(self.span(), 1e-9)
        self.slider.set_marks([(int(round(10000 * t / span)), f"{t:.1f} s  {text}") for t, text in self.events])

    # ------------------------------------------------------------------ drawing
    def _global(self) -> bool:
        return self.view_mode == "global"

    def _orbital(self) -> bool:
        return self.view_mode == "orbital"

    def set_view(self, mode: str) -> None:
        """The view shown: "global", "ship" or "orbital"."""
        self.view_buttons[mode].setChecked(True)
        if mode == self.view_mode:
            return
        cur = self._read_profile()                     # (VIEW-COMMON: the common options carried to every view, the
        for m, prof in self._profiles.items():         # view's own kept for it)
            prof.update({k: v for k, v in cur.items() if m == self.view_mode or k not in VIEW_OWN_KEYS})
        # each view keeps its camera (user, 13 December 2026: its angle, zoom and centre as left), the view's default
        # place the first time it is shown (user, 30 October 2026)
        cams = self.__dict__.setdefault("_view_cams", {})
        if self.truth is not None:
            cams[self.view_mode] = (self._camera_state(), self.centre)
        self.view_mode = mode
        state, self.centre = cams.get(mode, (None, CENTRAL)) if self.truth is not None else (None, CENTRAL)
        self._switching_view = True                   # (from here: a switch, its profile's toggles included)
        try:
            self._apply_profile(mode)
            self._show_view_options()
            self._rebuild(camera=state)
        finally:
            self._switching_view = False

    def _camera_state(self) -> tuple:
        p = self.plotter
        cam = p.camera
        return (cam.GetPosition(), cam.GetFocalPoint(), cam.GetViewUp(), cam.GetViewAngle(),
                getattr(p, "_pivot", None))

    def _read_profile(self) -> dict:
        """The settings on screen (a duration still being typed included)."""
        prof = {}
        for key, w in self._profile_widgets.items():
            if isinstance(w, QDoubleSpinBox):
                w.interpretText()
                prof[key] = w.value()
            else:
                prof[key] = w.isChecked()
        return prof

    def _sync_pairs(self) -> None:
        """OPT-PAIRS: each pair's second key enabled only while its main key is on (the radar's rows greyed apart)."""
        for main, sub in getattr(self, "_opt_pairs", ()):
            sub.setEnabled(main.isChecked())

    def _apply_profile(self, mode: str) -> None:
        """This view's settings on screen, without a drawing per switch: the caller draws once after."""
        prof = self._profiles[mode]
        for key, w in self._profile_widgets.items():
            w.blockSignals(True)
            if isinstance(w, QDoubleSpinBox):
                w.setValue(float(prof[key]))
            else:
                w.setChecked(bool(prof[key]))
                w.set_on_color(VIEW_COLORS[mode])     # the switches in their view's colour (user, 30 October 2026)
            w.blockSignals(False)
        self.tg_proj_full.setEnabled(self.cb_proj.isChecked())
        self.tg_object_full.setEnabled(self.cb_object_labels.isChecked())
        self.tg_bodies_full.setEnabled(self.cb_bodies.isChecked())
        self.lb_object_partial.setEnabled(self.cb_object_labels.isChecked())
        self.lb_proj_partial.setEnabled(self.cb_proj.isChecked())
        self.cb_grouping.setEnabled(self.cb_symbols.isChecked())
        self._sync_pairs()
        self.sky.set_visible(self._sky_on(), False)

    def _turn_axis(self) -> np.ndarray:
        """The vertical of the mouse rotation: the central body's pole (global view, the reference of "Recenter
        view"), the view's Z (ship: the ship's Z, normal to the range rings; orbital: the local radial)."""
        if self._global() and self.truth is not None:
            return self.truth.body.equator()[:, 2]
        return np.array([0.0, 0.0, 1.0])

    def _view_axes(self, t: float) -> np.ndarray:
        """The axes of the ship and orbital views at t (columns, ICRF): the ship's attitude, or the local orbital
        frame of OWNSHIP (pnr: X prograde, Y normal to the orbit, Z radial outward; user 30 October 2026: the
        objects keep their azimuth when the ship turns, its model turns)."""
        tr = self.truth
        if self._orbital():
            r, v = sgeo.states_at(tr, float(t))
            return prop.pnr_matrix(r[0], v[0])
        return tr.attitude("ship", float(min(t, self.t_known())))

    def _azimuth_label(self, phi: float) -> float:
        """The azimuth shown for the angle phi from +X toward +Y: the ship view's own; the orbital view's a bearing
        (user, 30 October 2026): 0 deg prograde, 90 deg on its right (seen from the zenith: -Y), clockwise."""
        return (360.0 - phi) % 360.0 if self._orbital() else phi

    def _ship_to_view(self, t: float) -> np.ndarray:
        """Ship frame -> the view's axes at t (the identity in the ship view)."""
        if not self._orbital():
            return np.eye(3)
        return self._view_axes(t).T @ self.truth.attitude("ship", float(min(t, self.t_known())))

    def _show_view_options(self) -> None:
        """B4 / B14: the ship view's own switches (and their titles) shown in the ship view only; hidden, they keep
        their room, so the "3D view" box keeps the height of the taller of its two states (user, 29 October 2026); the
        title names the view shown (user, 30 October 2026)."""
        for w, modes in self._view_rows.items():
            sp = w.sizePolicy()
            sp.setRetainSizeWhenHidden(True)
            w.setSizePolicy(sp)
            w.setEnabled(self.view_mode in modes)
            w.setVisible(self.view_mode in modes)

    def status_widgets(self) -> list:
        """"Propagate" and the propagation's state, for the window's status bar."""
        return [self.status, self.progress]                # (L5: no Propagate button)

    def file_commands(self) -> list:
        """(text, slot, icon) of the simulator in the window's menu."""
        return [("Record run...", self.run_journal, "SP_MediaPlay"),
                ("Open run...", self.open_journal, "SP_DialogOpenButton")]

    def _rebuild(self, keep_camera: bool = False, camera: Optional[tuple] = None) -> None:
        """The static layer of the current view, then the frame; keep_camera: the camera as it was (a run of the same
        scenario shown again); camera: this camera (_camera_state: a view shown again); else the view's default
        framing."""
        p = self.plotter
        saved = camera if camera is not None else (self._camera_state() if keep_camera else None)
        keep = self._kept_actors()
        self._clear_keeping(keep)
        # (the bodies' textures and lighting of the actors just removed; those of the kept bodies stay)
        self._body_looks = {k: v for k, v in self.__dict__.get("_body_looks", {}).items()
                            if k.startswith("body_")} if keep else {}
        if getattr(self, "_front_ren", None) is not None:
            self._front_ren.RemoveAllViewProps()       # (the layer over the scene: the node's former actors)
        p.set_background(BG_COLOR)
        p.remove_all_lights()
        self._add_fps()                               # (the clear took it away)
        self._reset_dynamic()
        if self.truth is None:
            if not self._global() and self.mission is not None:     # D: the mission alone, before any propagation
                self._build_ship()
                self._draw_volumes(force=True)
            p.render()
            return
        self._in_camera = True                        # (user, 13 December 2026: the camera's ten or so changes below
        try:                                          # each redrew the symbols, rings and marks: once, after)
            if self._global():
                self._build_global()
            else:
                self._build_ship()
            if saved is not None:
                cam = p.camera
                cam.SetPosition(*saved[0])
                cam.SetFocalPoint(*saved[1])
                cam.SetViewUp(*saved[2])
                cam.SetViewAngle(saved[3])
                v3.reset_view_angle(cam)                  # (a view saved with a widened field: back to its value)
                if saved[4] is not None:
                    p._pivot = saved[4]
                p.renderer.ResetCameraClippingRange()
                self._centre_pending = False              # (a centred body followed, not framed again)
        finally:
            self._in_camera = False
        self._on_camera()
        self._draw_frame()
        vol_kept = (getattr(self, "_switching_view", False) and bool(self._vol)
                    and all(p.renderer.HasViewProp(a) for a in self._vol["actors"]))
        self._draw_volumes(force=not vol_kept)        # (kept on a view switch: turned and placed, not rebuilt)

    def _kept_actors(self) -> list:
        """The actors a rebuild keeps (user, 13 December 2026: a view switch took up to 1 s, mostly rebuilding the
        fifty celestial bodies and the ship model and loading their textures again): the global view's bodies and
        the model, built once and hidden while unused; none when one of them left the renderer."""
        ren = self.plotter.renderer
        out = []
        groups = [list(self.__dict__.get("_global_bodies", {}).values()),
                  (self.__dict__.get("_model_kept") or {}).get("actors", [])]
        if getattr(self, "_switching_view", False) and self._vol:
            # a view switch: the mission volumes kept as built, only placed for the new view (user, 13 December
            # 2026: rebuilding their meshes took 0.8 to 2.4 s per switch in a play, the sky having moved since)
            ll = self._vol.get("line_labels")
            labels = [a for it in (ll._items.values() if ll is not None else []) for a in it["actors"]]
            groups.append(list(self._vol["actors"]) + labels)
        for acts in groups:
            if acts and all(ren.HasViewProp(a) for a in acts):
                out += acts
        return out

    def _clear_keeping(self, keep: list) -> None:
        """plotter.clear() but for the actors kept, hidden (their meshes and textures left loaded: user, 13 December
        2026, faster view switches)."""
        p = self.plotter
        if not keep:
            p.clear()
            return
        ren = p.renderer
        kept = {a.GetAddressAsString("") for a in keep}
        props = ren.GetViewProps()
        for a in [props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())]:
            addr = a.GetAddressAsString("")
            if addr not in kept:
                ren._labels.pop(addr, None)
                if hasattr(a, "GetTexture") and a.GetTexture() is not None:
                    a.SetTexture(None)                 # (the maps are shared, _texture: a removal unloaded the kept
                ren.RemoveViewProp(a)                  # bodies' maps, loaded again at the next render, 0.1 s)
        for a in keep:
            a.SetVisibility(False)
        ren.remove_all_lights()
        p.scalar_bars.clear()
        p.mesh = p.mapper = None
        ren.Modified()

    def _build_global(self) -> None:
        p, tr = self.plotter, self.truth
        body = tr.body
        glob = self.__dict__.get("_global_bodies", {})
        if glob and all(p.renderer.HasViewProp(a) for a in glob.values()):
            for a in glob.values():                    # the bodies built before, shown again as built (user, 13 Dec
                a.SetVisibility(True)                  # 2026: faster view switches)
            self._actor_cache = dict(glob)
        else:
            self._actor_cache = {}
            self._body_looks = {}
            self._build_bodies()
            self._global_bodies = {n: a for n, a in p.actors.items() if n.startswith("body_")}
        # the Sun the only light (user, 30 October 2026): a point light at its centre, no fall-off, so that every
        # body is lit from its own direction to the Sun (a light of parallel rays from its direction seen from the
        # central body lit Jupiter or Phobos from a wrong side); no headlight: the night sides dark but for the
        # bodies' small ambient part (BODY_AMBIENT)
        self._sun_light = pv.Light(light_type="scene light", intensity=1.0)
        self._sun_light.positional = True
        self._sun_light.cone_angle = 180.0                  # (a point light, not a spot)
        self._sun_light.attenuation_values = (1.0, 0.0, 0.0)
        p.add_light(self._sun_light)
        self._add_model()                              # OWNSHIP's model, placed at each frame (user, 30 October 2026)
        self._compute_markers()
        extent = max(float(np.nanmax(np.abs(tr.r_km))) if np.isfinite(tr.r_km).any() else 0.0, 2.0 * body.radius_km)
        self._home = (-extent, extent, -extent, extent, -extent, extent)
        p.camera.up = tuple(self._turn_axis())         # level with the mouse rotation's vertical
        p.renderer.reset_camera(render=False, bounds=self._home)   # (no render of the half-built scene: user, 13 Dec 2026)
        p._pivot = (0.0, 0.0, 0.0)
        self._centre_pending = True

    def _build_bodies(self) -> None:
        """The global view's celestial bodies (once: _build_global)."""
        p = self.plotter
        for b in ("earth", "moon"):                    # both bodies in every scenario, placed at each frame
            rad = float(scn.bodies()[b]["radius_km"])
            tex = _texture(b)
            p.add_mesh(_body_mesh(rad), texture=tex, color=None if tex is not None else EARTH_COLOR,
                       smooth_shading=True, ambient=BODY_AMBIENT, culling="back", name=f"body_{b}", render=False)
        _add_atmosphere(p, "body_earth_atm")
        tex = _sun_texture()                           # unit sphere, scaled and placed by _place_bodies
        p.add_mesh(_body_mesh(1.0), texture=tex, color=None if tex is not None else SUN_COLOR, lighting=False,
                   culling="back", name="body_sun", render=False)
        _add_sun_halo(p, "body_sun_halo")
        _add_sun_limb(p, "body_sun_limb")
        for name in PLANET_NAMES.values():             # unit spheres, scaled and placed by _place_bodies, lit by
            tex = _texture(name)                        # the Sun (its point light)
            p.add_mesh(_body_mesh(1.0), texture=tex, color=None if tex is not None else PLANET_COLORS[name],
                       smooth_shading=True, ambient=BODY_AMBIENT, culling="back", name=f"body_{name}", render=False)
        tex = _rings_texture()
        p.add_mesh(_rings_mesh(), texture=tex, color=None if tex is not None else PLANET_COLORS["saturn"],
                   lighting=False, opacity=1.0 if tex is not None else 0.5, name="body_saturn_rings", render=False)
        for name in MOON_DATA:                          # the moons: unit spheres, Phobos its shape (km), lit
            self._add_moon_mesh(p, name, f"body_{name}", lit=True)

    def _compute_markers(self) -> None:
        """The events' places, drawn at each frame (_draw_markers); L5: those within the run computed so far."""
        tr = self.truth
        t_end = float(tr.t_s[-1])
        times, pts, labels, rows, refs = [], [], [], [], []
        for t, text, ref in self._marker_events():
            if t > t_end + 1e-9:
                continue
            r = sgeo.states_at(tr, t)[0]
            oid = text.split()[0]
            if oid in tr.ids and np.isfinite(r[tr.row(oid), 0]):
                times.append(t)
                pts.append(r[tr.row(oid)])
                labels.append(text)
                rows.append(tr.row(oid))
                refs.append(ref)
        self._markers = (np.array(times, float), np.array(pts, float).reshape(-1, 3), labels, np.array(rows, int))
        self._marker_refs = refs

    def _body_orbits(self) -> None:
        """The celestial orbits, with CEL OBJS on, in the global view (user, 13 December 2026): the reference (central)
        body's orbit around its own parent (the Moon around the Earth; a planet around the Sun; none for the Sun) and
        the orbits of the bodies turning about the reference body (risk of collision or stray interaction: the Moon's
        for the Earth, Phobos' and Deimos' for Mars); never the Sun's, no other orbit (no other planet's, no moon of
        another body, none added by a selection). Each over one period centred on t, about its parent's place at t.
        Each orbit its own actor (the GPU draws in single precision
        about an actor's centre: one actor for all, Phobos' orbit at 2e8 km from the scene's centre was drawn in
        16 km steps), the BODY_ORBIT_POINTS of the period outside a window about t, and BODY_ORBIT_NEAR points
        computed again at each frame inside it, an actor of their own (the chords of a period in 360 left the true
        path by up to 8700 km for Mars: the body's own place lies on its line, whatever the zoom)."""
        if not self.cb_bodies.isChecked():               # the orbits go with the celestial objects (user, 13 Dec 2026)
            return
        central = self.truth.body.name
        # the reference body's own orbit, then those of the bodies turning about it (user, 13 December 2026)
        shown = [central] if central in BODY_PARENT and central != "sun" else []
        shown += [b for b, (par, _p) in BODY_PARENT.items() if par == central and b != "sun" and b not in shown]
        keep = set(self._bodies_shown())                 # (user, 13 December 2026: no orbit of a hidden body)
        shown = [b for b in shown if b in keep]
        if not shown:
            return
        now = self._bodies_at()
        for b in shown:
            parent, period = BODY_PARENT[b]
            ts, rel = self._orbit_shape(b)                   # the body about its parent over the period
            step = period / BODY_ORBIT_POINTS
            nc = getattr(self, "_near_cache", {})
            self._near_cache = nc
            hit = nc.get(b)
            if (hit is not None and hit[0] == self._sky_key() and hit[1] is ts and hit[2][0] + step <= self.t
                    <= hit[2][-1] - step):                   # the body still well inside it: kept (all orbits:
                near_t, near, t_lo, t_hi = hit[2], hit[3], hit[2][0], hit[2][-1]    # 51 at each frame, user)
            else:
                lo, hi = self.t - 2.0 * step, self.t + 2.0 * step
                t_lo = ts[ts < lo][-1] if (ts < lo).any() else lo   # (from the coarse points beside it)
                t_hi = ts[ts > hi][0] if (ts > hi).any() else hi
                near_t = np.linspace(t_lo, t_hi, BODY_ORBIT_NEAR)
                near = self._orbit_rel_many(b, near_t)
                nc[b] = (self._sky_key(), ts, near_t, near)
            if self._orbit_kept(b, now[parent], rel, near):
                continue
            before, after = ts < t_lo + 1e-9, ts > t_hi - 1e-9
            pieces = [rel[before], rel[after]]
            pts = [p_ for p_ in pieces if len(p_) >= 1]
            if before.any():
                pts[0] = np.vstack([pts[0], near[:1]])
            if after.any():
                pts[-1] = np.vstack([near[-1:], pts[-1]])
            coarse = [p_ for p_ in pts if len(p_) >= 2]
            if coarse:
                off = np.cumsum([0] + [len(p_) for p_ in coarse])
                lines = np.hstack([np.r_[len(p_), off[k] + np.arange(len(p_))] for k, p_ in enumerate(coarse)])
                self._poly(f"{DYN}orbit_{b}", now[parent] + np.vstack(coarse), lines=lines, color=_orbit_line_color(b),
                           line_width=1)                             # (its body's dominant colour, user)
            self._poly(f"{DYN}orbit_{b}_near", now[parent] + near, lines=np.r_[len(near), np.arange(len(near))],
                       color=_orbit_line_color(b), line_width=1)

    def _orbit_kept(self, b: str, parent: np.ndarray, rel: np.ndarray, near: np.ndarray) -> bool:
        """Whether the orbit of b, drawn about its parent's former place, stays as it is: same points and the parent
        moved less than ORBIT_KEEP_PX on screen where the orbit is nearest to the camera (user, 1 November 2026: its 51
        orbits were sent to the graphics card at each frame). Else it remembers the place of this drawing."""
        last = self._orbit_last.get(b)
        if last is None or last[0] is not rel or last[1] is not near or last[3] != self._sky_key():
            self._orbit_last[b] = (rel, near, parent, self._sky_key(), float(np.linalg.norm(rel, axis=1).max()))
            return False
        cam = self.plotter.camera
        depth = max(float(np.linalg.norm(parent - np.asarray(cam.GetPosition()))) - last[4], 0.0)
        px_size = depth * 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(self.plotter.ren_win.GetSize()[1], 1)
        if float(np.linalg.norm(parent - last[2])) >= ORBIT_KEEP_PX * px_size:
            self._orbit_last[b] = (*last[:2], parent, *last[3:])
            return False
        for name in (f"{DYN}orbit_{b}", f"{DYN}orbit_{b}_near"):
            e = self._dyn.get(name)
            if e is not None:
                self._used.add(name)
                e[2].SetVisibility(True)
        return True

    def _orbit_rel(self, b: str, t: float) -> np.ndarray:
        """The body b about its parent at t (km, ICRF axes)."""
        T = eph.centuries_tt(scn.epoch(self.sc), t)
        parent = BODY_PARENT[b][0]
        if b in MOON_DATA:
            return eph.satellite_planetocentric_km(b, T)
        if b in PLANET_DATA:
            return eph.planet_helio_icrf_km(b, T)
        if b == "earth":
            return -eph.sun_icrf_km(T)
        if b == "moon" and parent == "earth":
            return eph.moon_icrf_km(T)
        raise KeyError(b)

    def _orbit_rel_many(self, b: str, ts: np.ndarray) -> np.ndarray:
        """_orbit_rel at the times ts, (n, 3) km: a moon's at once (E1, user 8 November 2026: one call per point cost
        most of a playback frame and 1.2 s of a lunar scenario's opening), the others one by one."""
        if b in MOON_DATA:
            T = eph.centuries_tt(scn.epoch(self.sc), 0.0) + np.asarray(ts, float) / (86400.0 * 36525.0)
            return eph.satellite_planetocentric_many_km(b, T)
        return np.array([self._orbit_rel(b, float(t)) for t in ts]).reshape(-1, 3)

    def _orbit_shape(self, b: str) -> Tuple[np.ndarray, np.ndarray]:
        """(times, the body b about its parent over one period centred on t, km), computed again when t has moved a
        twentieth of the period (cached: the ephemeris at every frame would slow the playback)."""
        parent, period = BODY_PARENT[b]
        cache = getattr(self, "_orbit_cache", {})
        self._orbit_cache = cache
        hit = cache.get(b)
        if hit is not None and hit[0] == self._sky_key() and abs(hit[1] - self.t) < period / 20.0:
            return hit[2], hit[3]
        ts = self.t + np.linspace(-0.5, 0.5, BODY_ORBIT_POINTS) * period
        out = self._orbit_rel_many(b, ts)
        cache[b] = (self._sky_key(), self.t, ts, out)
        return ts, out

    def _place_bodies(self) -> None:
        """V3: the Earth turned by its sidereal angle (pole on the ICRF Z axis as in the propagation, P2), the Moon
        with its near side toward the Earth (synchronous rotation, IAU pole), at their true places at t."""
        pos_b = self._bodies_at()
        moon_geo = pos_b["moon"] - pos_b["earth"]
        # the ship view's rule (user, 12 December 2026): the reference body, the body it turns about, the bodies
        # turning about it and the Sun only; the others hidden, neither sphere nor dot (TEST_MOON_RV_ATTACK: Sun, Earth, Moon)
        # CEL OBJS off (user, 13 December 2026, the switch now in the global view too): no body at all, the central
        # one included (it showed with its map whatever PART / FULL)
        keep = set(self._bodies_shown()) if self.cb_bodies.isChecked() else set()
        for name in ("sun", "earth", "moon") + tuple(PLANET_NAMES.values()) + tuple(MOON_DATA):
            extra = {"saturn": ("body_saturn_rings",), "earth": ("body_earth_atm",),
                     "sun": ("body_sun_halo", "body_sun_limb")}.get(name, ())
            for actor in (f"body_{name}",) + extra:
                a = self._actor(actor)
                if a is not None and (name not in keep or name not in MOON_DATA):   # (moons: _planet_marks)
                    a.SetVisibility(name in keep)
        for b, pos, m in (("earth", pos_b["earth"], _earth_matrix(scn.epoch(self.sc), self.t)),
                          ("moon", pos_b["moon"], _moon_matrix(moon_geo)),
                          ("sun", pos_b["sun"], eph_sun_radius_km() * _sun_matrix(scn.epoch(self.sc), self.t))):
            if b not in keep:
                continue
            a = self._actor(f"body_{b}")
            if a is not None:
                u = np.eye(4)
                u[:3, :3], u[:3, 3] = m, pos
                _set_user_matrix(a, u)
            if b == "earth" and self._actor("body_earth_atm") is not None:   # (kept: the loop's body is shown)
                u = np.eye(4)
                u[:3, :3], u[:3, 3] = float(scn.bodies()["earth"]["radius_km"]) * np.eye(3), pos
                _set_user_matrix(self._actor("body_earth_atm"), u)
        halo = self._actor("body_sun_halo")
        if halo is not None and "sun" in keep:
            _place_halo(self.plotter, halo, pos_b["sun"], eph_sun_radius_km())
        limb = self._actor("body_sun_limb")
        self._limbs = []
        if limb is not None and "sun" in keep:
            self._limbs = [(limb, pos_b["sun"], eph_sun_radius_km())]
            _place_limb(self.plotter, limb, pos_b["sun"], eph_sun_radius_km())
        ep = scn.epoch(self.sc)
        drawn = {}
        for name in PLANET_NAMES.values():
            if name not in keep:
                continue
            rad = float(PLANET_DATA[name]["radius_km"])
            m = _iau_matrix(PLANET_DATA[name], ep, self.t)
            for actor, k in ((f"body_{name}", rad), ("body_saturn_rings", 1.0) if name == "saturn" else (None, 0.0)):
                a = self._actor(actor) if actor else None
                if a is not None:
                    u = np.eye(4)
                    u[:3, :3], u[:3, 3] = k * m, pos_b[name]
                    _set_user_matrix(a, u)
            drawn[name] = (pos_b[name], rad)
        for name in ("sun", "earth", "moon"):          # a dot too when too small (user, 29 October 2026)
            if name in keep:
                drawn[name] = (pos_b[name], self._body_radius(name))
        for name in MOON_DATA:                          # the major moons
            if name not in keep:
                continue
            a = self._actor(f"body_{name}")
            if a is not None and a.GetVisibility():    # (a hidden one when it shows: _planet_marks)
                self._place_moon(a, name)
            drawn[name] = (pos_b[name], self._body_radius(name))
        self._planets_drawn = drawn
        self._planet_marks()
        light = getattr(self, "_sun_light", None)
        if light is not None:                          # the Sun's point light at its place (around it: at 0)
            light.position = tuple(pos_b["sun"])
            light.focal_point = tuple(pos_b["sun"] + np.array([0.0, 0.0, -1.0]))

    def _place_moon(self, a, name: str) -> None:
        """A moon's actor in the global view at t (two ephemeris calls for its turn: only the moons shown)."""
        u = np.eye(4)
        u[:3, :3], u[:3, 3] = self._moon_matrix_of(name, True), self._bodies_at()[name]
        _set_user_matrix(a, u)

    def _sky_key(self) -> tuple:
        """What the celestial bodies' places depend on (their caches' key; L5: not the run object, which the live
        front replaces as it grows): the epoch and the central body."""
        return (self.sc["meta"].get("epoch_utc"), self.truth.body.name)

    def _bodies_at(self) -> Dict[str, np.ndarray]:
        """Earth, Moon and Sun at t, km from the central body (true places); once per instant of the run shown. The
        50 bodies' ephemerides are computed at every BODY_KNOT_S of the run, a parabola through the three knots
        around t between them (about 3 ms per frame saved; 3 m at most, for Metis); at the highest speeds, where a
        frame jumps over the knots, directly."""
        c = getattr(self, "_bodies_cache", None)
        if c is not None and c[0] == self._sky_key() and c[1] == self.t:
            return c[2]
        if c is not None and c[0] == self._sky_key() and abs(self.t - c[1]) < BODY_KNOT_S:
            k = int(round(self.t / BODY_KNOT_S))
            u = self.t / BODY_KNOT_S - k
            knots = self._body_knots if self._body_knots[0] == self._sky_key() else (self._sky_key(), {})
            self._body_knots = knots
            for j in (k - 1, k, k + 1):
                if j not in knots[1]:
                    knots[1][j] = self._bodies_exact(j * BODY_KNOT_S)
            if len(knots[1]) > 6:
                for j in [j for j in knots[1] if abs(j - k) > 1]:
                    del knots[1][j]
            a, b, d = (knots[1][k + j] for j in (-1, 0, 1))
            w_a, w_b, w_d = 0.5 * u * (u - 1.0), 1.0 - u * u, 0.5 * u * (u + 1.0)
            out = {n: w_a * a[n] + w_b * b[n] + w_d * d[n] for n in b}
        else:
            out = self._bodies_exact(self.t)
        self._bodies_cache = (self._sky_key(), self.t, out)
        return out

    def _bodies_exact(self, t: float) -> Dict[str, np.ndarray]:
        """The bodies at t from the ephemerides."""
        T = eph.centuries_tt(scn.epoch(self.sc), t)
        moon, sun = eph.moon_icrf_km(T), eph.sun_icrf_km(T)
        geo_ = {"earth": np.zeros(3), "moon": moon, "sun": sun}
        geo_.update({p: eph.planet_icrf_km(p, T) for p in PLANET_NAMES.values()})
        geo_.update({m: geo_[MOON_DATA[m]["planet"]] + eph.satellite_planetocentric_km(m, T) for m in MOON_DATA})
        centre = geo_[self.truth.body.name]          # (any body as the central one, user 30 October 2026)
        return {b: x - centre for b, x in geo_.items()}

    def _actor(self, name: str):
        """An actor by its name (the dynamic ones, else the bodies', kept: plotter.actors rebuilds its whole dict at
        each access, too slow for the fifty celestial bodies at every frame)."""
        e = self._dyn.get(name)
        if e is not None:
            return e[2]
        cache = self.__dict__.setdefault("_actor_cache", {})
        if name not in cache:
            cache[name] = self.plotter.actors.get(name)
        return cache[name]

    def _add_moon_mesh(self, p, name: str, actor: str, lit: bool = False):
        """A moon's actor: its shape model (km, placed by its matrix alone), else a unit sphere (scaled by its
        radius), in its colour; its map put on when it is first drawn as a sphere (_map_on: the maps are large);
        lit: by the scene's lights (the global view: the Sun), else unlit (the ship view, unchanged: user)."""
        mesh = _shape_mesh(name)
        sphere = _body_mesh(1.0, 180, 90, *MAP_LON.get(name, (-180.0, 1)))
        a = p.add_mesh(mesh if mesh is not None else sphere, color=MOON_COLORS.get(name, MOON_COLOR),
                       lighting=lit, smooth_shading=lit, ambient=BODY_AMBIENT if lit else 0.0,
                       culling=None if mesh is not None else "back", name=actor, render=False)
        if _has_texture(name):
            self.__dict__.setdefault("_maps_pending", {})[actor] = name
        return a

    def _map_on(self, actor_name: str, a) -> None:
        """A moon's map, read and put on its actor the first time it is drawn as a sphere."""
        pending = getattr(self, "_maps_pending", {})
        name = pending.pop(actor_name, None)
        if name is None or a is None:
            return
        tex = _texture(name)
        if tex is not None:
            a.texture = tex
            a.GetProperty().SetColor(1.0, 1.0, 1.0)

    def _moon_matrix_of(self, name: str, scaled: bool) -> np.ndarray:
        """A moon's body-fixed -> ICRF matrix (locked on its planet), times its radius for a sphere."""
        T = eph.centuries_tt(scn.epoch(self.sc), self.t)
        rel = eph.satellite_planetocentric_km(name, T)
        vel = eph.satellite_planetocentric_km(name, T + 60.0 / 86400.0 / 36525.0) - rel
        m = _synchronous_matrix(rel, vel)
        shape = _shape_mesh(name) is not None
        return m if (shape or not scaled) else float(MOON_DATA[name]["radius_km"]) * m

    def _body_radius(self, b: str) -> float:
        if b in MOON_DATA:
            return float(MOON_DATA[b]["radius_km"])
        if b in PLANET_DATA:
            return float(PLANET_DATA[b]["radius_km"])
        return eph_sun_radius_km() if b == "sun" else float(scn.bodies()[b]["radius_km"])

    def _planet_marks(self) -> set:
        """The celestial bodies as drawn (_planets_drawn: centre, radius, in the view's axes; the planets, the Sun,
        the Earth, the Moon): those under PLANET_MARK_PX of radius on screen hidden and drawn as a dot in their
        colour with their name (user, 29 October 2026), the others as their textured sphere (and Saturn's rings, the
        Earth's atmosphere, the Sun's halo). Each frame and each camera change; the set of the bodies marked."""
        drawn = getattr(self, "_planets_drawn", {})
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        k = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px          # world per px at unit distance
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= max(float(np.linalg.norm(up)), 1e-12)
        right = np.cross(fwd, up)
        dist = cam.GetDistance()
        dirs, rgb, lab_p, lab_t, marked = [], [], [], [], set()
        prefix = "" if self._global() else f"{DYN}sbody_"
        extra = {"saturn": ("saturn_rings",), "earth": ("earth_atm",), "sun": ("sun_halo", "sun_limb")}
        scr, discs = {}, []
        for name, (c, rad) in drawn.items():
            rel = np.asarray(c, float) - pos
            d = float(np.linalg.norm(rel))
            scr[name] = (rel / max(d, 1e-300), d)
            if d > rad and rad / max(d * k, 1e-300) >= PLANET_MARK_PX:     # drawn as its sphere: it hides names
                discs.append((name, np.asarray(c, float) - pos, rad))

        def behind(q: np.ndarray, own: str) -> bool:
            """A name at q hidden by another body's sphere between it and the camera (user, 30 October 2026)."""
            rel = np.asarray(q, float) - pos
            dq = float(np.linalg.norm(rel))
            u = rel / max(dq, 1e-300)
            for other, oc, rad in discs:
                t = float(oc @ u)
                if other != own and 0.0 < t < dq and float(np.linalg.norm(oc - t * u)) < rad:
                    return True
            return False

        for name, (c, rad) in drawn.items():
            rel = np.asarray(c, float) - pos
            d = float(np.linalg.norm(rel))
            small = d > rad and rad / max(d * k, 1e-300) < PLANET_MARK_PX      # (inside it: its sphere)
            if small and name in MOON_DATA and MOON_DATA[name]["planet"] in scr:
                up_, dp = scr[MOON_DATA[name]["planet"]]   # on its planet's dot: neither drawn nor named (user)
                ang = math.acos(float(np.clip(up_ @ (rel / d), -1.0, 1.0)))
                if ang / k < MOON_PART_PX:
                    for actor in (f"{prefix}{name}" if prefix else f"body_{name}",):
                        a = self._actor(actor)
                        if a is not None:
                            a.SetVisibility(False)
                    marked.add(name)
                    continue
            for part in (name,) + tuple(x.split("_", 1)[1] for x in extra.get(name, ())):
                key = name if part == name else f"{name}_{part}"
                actor_name = f"{prefix}{key}" if prefix else f"body_{key}"
                a = self._actor(actor_name)
                if a is not None and prefix and name not in getattr(self, "_sbody_placed", ()):
                    if not small and getattr(self, "_sbody_args", None) is not None:
                        return self._ship_bodies(*self._sbody_args)   # (a dot at its drawing, a sphere now: placed)
                    a.SetVisibility(False)                  # (not placed at this instant: a dot at its drawing)
                    continue
                if a is not None:
                    if not small and not prefix and name in MOON_DATA and not a.GetVisibility():
                        self._place_moon(a, name)
                    a.SetVisibility(not small)
                    if not small:
                        self._map_on(actor_name, a)
            if small:
                marked.add(name)
                u = rel / d
                dirs.append(u)
                rgb.append(_rgb(PLANET_COLORS[name]))
                if not behind(c, name):
                    lab_p.append(pos + dist * u + 6.0 * k * dist * right)     # its name beside the dot
                    lab_t.append(next(n for n, key in BODY_NAMES.items() if key == name))
        self.sky.set_dots(np.array(dirs).reshape(-1, 3), np.array(rgb, np.uint8).reshape(-1, 3), PLANET_DOT_PX)
        if lab_t and self.cb_bodies.isChecked():
            self._labels(f"{DYN}planet_lbl", np.array(lab_p), lab_t, MUTED_COLOR, DATA_FONT)
        else:
            lab = self._lab.get(f"{DYN}planet_lbl")
            if lab is not None:
                lab.actor.SetVisibility(False)
        # the ship view's names at the spheres' centres (_ship_bodies): none on a dot, none behind another body
        names = [(q, n) for q, n in getattr(self, "_sbody_names", [])
                 if n.lower() not in PLANET_DATA and n.lower() not in MOON_DATA and n.lower() not in marked
                 and not behind(q, n.lower())]
        if names and self.cb_bodies.isChecked() and not self._global():
            self._labels(f"{DYN}sbody_lbl", np.array([q for q, _n in names]), [n for _q, n in names], MUTED_COLOR,
                         DATA_FONT)
        else:
            lab = self._lab.get(f"{DYN}sbody_lbl")
            if lab is not None:
                lab.actor.SetVisibility(False)
        return marked

    def _clip(self) -> None:
        """Before every render: the near plane at NEAR_FRAC of the camera's distance to its focal point (at least),
        the far one as VTK computes it (the Sun at 1 AU stays drawn). With the camera inside the scene's bounds (the
        rings all around) VTK put the near plane at NEAR_TOL x far, almost on the camera, and the depth test lost
        all precision: the rings and lines showed through the hull (user, 29 October 2026)."""
        ren = self.plotter.renderer
        cam = ren.GetActiveCamera()
        self._log_depth()
        when, age = self._clip_state
        if cam.GetMTime() == when and age < CLIP_EVERY:    # (the camera still: VTK's walk through 176 actors, 4 ms)
            self._clip_state = (when, age + 1)
            return
        self._in_camera = True                        # a clipping change only: no zoom bound, no ring update
        try:
            ren.ResetCameraClippingRange()
            near, far = cam.GetClippingRange()
            near = max(near, NEAR_FRAC * cam.GetDistance())
            cam.SetClippingRange(near, max(far, 1.01 * near))
        finally:
            self._in_camera = False
        self._clip_state = (cam.GetMTime(), 0)

    def _log_depth(self) -> None:
        """Every actor of the scene writes a logarithmic depth (LOG_DEPTH_*): a relative precision of 3e-6 at any
        distance. All of them or none: two depth laws do not compare. Only the actors new since the last render."""
        ren = self.plotter.renderer
        stamp = ren.GetViewProps().GetMTime()
        if stamp == getattr(self, "_depth_stamp", None):
            return
        self._depth_stamp = stamp
        actors = ren.GetActors()
        actors.InitTraversal()
        for _ in range(actors.GetNumberOfItems()):
            a = actors.GetNextActor()
            sp = a.GetShaderProperty()
            if sp.GetNumberOfShaderReplacements() == 0:
                if a.GetProperty().GetRenderPointsAsSpheres():    # (after VTK's own: its spheres' normals are there)
                    sp.AddFragmentShaderReplacement("//VTK::Coincident::Impl", False,
                                                    "//VTK::Coincident::Impl\n" + LOG_DEPTH_GLSL, False)
                else:
                    sp.AddFragmentShaderReplacement("//VTK::Depth::Impl", True, LOG_DEPTH_GLSL, False)

    def _add_fps(self) -> None:
        """The frame-rate counter: a text at the view's top right corner."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        a = vtkTextActor()
        a.SetInput("- fps")
        tp = a.GetTextProperty()
        tp.SetFontSize(FPS_FONT)
        tp.SetColor(*pv.Color(MUTED_COLOR).float_rgb)
        tp.SetJustificationToRight()
        tp.SetVerticalJustificationToTop()
        a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        a.GetPositionCoordinate().SetValue(0.99, 0.985)
        a.PickableOff()
        a.SetVisibility(FPS_SHOWN[0])                  # (off by default, Tools > FPS counter: user 13 Dec 2026)
        self.plotter.renderer.AddViewProp(a)
        self._fps_actor = a

    def set_fps_visible(self, on: bool) -> None:
        """Tools > FPS counter (ui/theme/chrome)."""
        if getattr(self, "_fps_actor", None) is not None:
            self._fps_actor.SetVisibility(bool(on))
            self._render()

    def _perf(self):
        """R5m-e: the player's perf log while the radar runs, else None (nothing timed)."""
        return self.radar.perf if self.radar.active else None

    def _perf_render(self, start: bool) -> None:
        log = self._perf()
        if log is None:
            return
        if start:
            self._render_t = (time.perf_counter(), time.thread_time())
        elif self._render_t is not None:
            w, c = self._render_t
            log.add("view.render", time.perf_counter() - w, time.thread_time() - c)
            self._render_t = None

    def _fps_tick(self) -> None:
        """Before each render: the renders per second over the last second ("-" with fewer than two: an idle view
        draws only when something changes)."""
        now = time.perf_counter()
        ts = [t for t in self._fps_times if now - t <= 1.0] + [now]
        self._fps_times = ts
        a = getattr(self, "_fps_actor", None)
        if a is not None:
            a.SetInput(f"{(len(ts) - 1) / (ts[-1] - ts[0]):.0f} fps" if len(ts) >= 2 and ts[-1] > ts[0] else "- fps")

    def _max_camera_distance(self) -> Optional[float]:
        """Camera distance at which the half-height of the view (its smaller size on a landscape screen: the bound is
        then reached in every direction, user 29 October 2026) stands for _max_view_km()."""
        if self.truth is None:
            return None
        cam = self.plotter.camera
        w, h = self.plotter.ren_win.GetSize()
        k = math.tan(math.radians(0.5 * cam.GetViewAngle())) * min(w / max(h, 1), 1.0)
        return self._max_view_km() / k if k > 0 else None

    def _max_view_km(self) -> float:
        """The farthest zoom out (user, 30 October 2026: the whole solar system, not much more): MAX_VIEW_MARGIN x
        (the focal point to the Sun + the farthest aphelion, Pluto's), km of half-height."""
        T = eph.centuries_tt(scn.epoch(self.sc), self.t)
        sun = eph.sun_icrf_km(T) - eph.body_icrf_km(self.truth.body.name, T)          # from the central body
        if self._global():
            focal = np.asarray(self.plotter.camera.GetFocalPoint())
            to_sun = float(np.linalg.norm(sun - focal))
        else:
            to_sun = float(np.linalg.norm(sun))                 # (the ship view: about the ship)
        return MAX_VIEW_MARGIN * (to_sun + FARTHEST_APHELION_KM)

    def _min_camera_distance(self) -> Optional[float]:
        """The nearest zoom in: MIN_CAMERA_KM from the focal point, whatever it is (user, 30 October 2026)."""
        return None if self.truth is None else MIN_CAMERA_KM

    def _on_camera(self) -> None:
        """Every camera change (wheel, buttons, follow): the zoom out held at _max_view_km(), then the range rings."""
        if getattr(self, "_in_camera", False):
            return
        self._in_camera = True
        try:
            cam = self.plotter.camera
            d_max, d_min = self._max_camera_distance(), self._min_camera_distance()
            d = cam.GetDistance()
            target = d_max if (d_max is not None and d > d_max) else d_min if (d_min is not None and d < d_min) else None
            if target is not None:
                f = np.asarray(cam.GetFocalPoint())
                u = np.asarray(cam.GetPosition()) - f
                cam.SetPosition(*(f + u / np.linalg.norm(u) * target))
                self.plotter.renderer.ResetCameraClippingRange()
        finally:
            self._in_camera = False
        self._place_symbols()                         # SYMBOL_PX on screen whatever the camera does
        self._place_scaled()                          # the axes and noses too (user)
        self.node.place()                             # the manoeuvre node too
        if self.truth is not None and self._global():
            self._draw_markers()                      # the events' labels grouped again as the zoom changes
        for name in list(getattr(self, "_screen_src", {})):   # dashes and arrowheads constant on screen
            self._draw_screen(name)
        if self._proj_src is not None:
            self._draw_proj_pts()
        for act, c, rad in getattr(self, "_limbs", []):   # the Sun's limb disc in front of it, from the camera
            if act.GetVisibility():
                _place_limb(self.plotter, act, c, rad)
        if self.truth is not None:
            self._planet_marks()                      # (a planet's dot or sphere, as the zoom makes it)
        self._update_rings()
        mt = getattr(self, "_mt_input", None)         # the multitracks formed again when the zoom changes them
        if mt is not None and self.truth is not None and not self._playing:
            if self._mt_signature(mt[0], self._multitracks(*mt)) != getattr(self, "_mt_sig", ()):
                self._redraw_soon()

    def _redraw_soon(self) -> None:
        """One frame drawn after the camera event (not within it)."""
        if not getattr(self, "_redraw_pending", False):
            self._redraw_pending = True

            def go():
                self._redraw_pending = False
                if self.truth is not None and not self._playing and not getattr(self.plotter, "_closed", False):
                    self._draw_frame()                # (not once the view is closed: its window is gone)
            QTimer.singleShot(0, go)

    def edit_manoeuvre(self, row_id: Optional[str], owner: Optional[dict] = None, m: Optional[dict] = None,
                       on_edit: Optional[Callable[[bool], None]] = None,
                       on_release: Optional[Callable[[], None]] = None,
                       t_min: Optional[Callable[[], float]] = None) -> None:
        """The manoeuvre chosen in the editor (ui/common/maneuver_node.py): its node on the path of the body row_id;
        on_release() when a click in the view lets it go; None: no node. t_min: the live mode (the Player's draft,
        RTT-5a2), the earliest instant the node may take."""
        self.node.set_target(row_id, owner, m, on_edit, on_release, t_min)
        if self.truth is not None:
            self._draw_frame()

    def manoeuvre_values_changed(self) -> None:
        """The editor's box changed the manoeuvre's values: the node and the planned trajectory follow at once."""
        self.node.edits += 1
        self.node.invalidate()
        if self.truth is not None and self.node.row() is not None:
            self._draw_frame()

    def zoom(self, f: float) -> None:
        """Move the camera toward its focal point by f (as the wheel; the triad keeps its size on screen)."""
        self.plotter.camera.Dolly(f)
        self.plotter.renderer.ResetCameraClippingRange()
        if not self._playing:
            self._draw_frame()

    def _target(self) -> Optional[np.ndarray]:
        """Position (view coordinates) of the body the view is centred on at t; None: the default centre."""
        name = self.centre
        if self.truth is None or name in ("", CENTRAL):
            return None
        if name.startswith(LINK_SEL):                 # a data-link object: where it is drawn this frame (UL-INFO)
            return getattr(self, "_link_pts", {}).get(name)
        if name.startswith(TRACK_SEL):                # a radar track: its estimate as drawn this frame (_draw_tracks
            return getattr(self, "_track_pts", {}).get(name)     # runs before the centring); gone: none
        if not self._global():
            return np.zeros(3) if name == OWNSHIP else getattr(self, "_screen_pts", {}).get(name)
        if name in BODY_NAMES:
            return self._bodies_at()[BODY_NAMES[name]]
        r, _ = sgeo.states_at(self.truth, self.t)
        i = 0 if name == OWNSHIP else (self.truth.row(name) if name in self.truth.ids else None)
        return None if i is None or not np.isfinite(r[i, 0]) else r[i]

    def _on_vessel(self) -> bool:
        """The view is centred on a vessel (OWNSHIP or an object; the ship view's default centre is the ship), not
        on the central body, the Earth, the Moon or the Sun."""
        if self.centre in ("", CENTRAL):
            return not self._global()
        return self.centre not in BODY_NAMES

    def _apply_centre(self, reframe: bool = False, notify: bool = True) -> None:
        """Centre the camera on the chosen body (reframe: also a distance framing what is around it), or back to the
        default view of the central body / the ship. Its three camera changes count for one (_on_camera), none with
        notify False (the frame drawn after it follows the camera)."""
        if self.truth is None:
            return
        p = self.plotter
        cam = p.camera
        tgt = self._target()
        if tgt is None or reframe:                    # (a new centre or the default one: no pan kept)
            self._pan_off, self._follow_pivot = np.zeros(3), None
        if tgt is not None and not reframe and getattr(p, "_panning", False):
            return                                    # (a middle-button pan held: the follow waits for its end)
        self._in_camera = tgt is not None
        if tgt is None:
            if reframe:
                if self._global():
                    p.camera.up = tuple(self._turn_axis())
                    p.reset_camera(render=False, bounds=getattr(self, "_home", None))
                    p._pivot = (0.0, 0.0, 0.0)
                else:
                    self._ship_home()
                p.render()
            return
        if reframe:
            view = np.asarray(cam.GetPosition()) - np.asarray(cam.GetFocalPoint())
            view = view / max(np.linalg.norm(view), 1e-12)
            if self._global() and self.centre in BODY_NAMES:
                dist = 4.0 * self._body_radius(BODY_NAMES[self.centre])
            elif self._global():
                r, _ = sgeo.states_at(self.truth, self.t)
                d = np.linalg.norm(r - tgt, axis=1)
                d = d[np.isfinite(d) & (d > 1e-9)]
                span = float(np.clip(d.max() if d.size else 0.0, FOLLOW_MIN_KM, 4.0 * self.truth.body.radius_km))
                dist = 4.0 * span
            else:
                dist = max(1.0, 0.3 * float(np.linalg.norm(tgt))) if np.linalg.norm(tgt) > 0 else 0.3 * self._r_far
            cam.SetFocalPoint(*tgt)
            cam.SetPosition(*(tgt + dist * view))
        else:                                          # follow: the camera keeps its offset from the body
            # a middle-button pan (user, 14 December 2026: in the global view too, as in the other views): its end
            # moved the pivot (scene_view.lock_pivot) off the one set here last; that shift is kept as an offset
            # from the body, which the view then follows (Recenter view or a new centre: back to the body)
            last = getattr(self, "_follow_pivot", None)
            if last is not None and tuple(p._pivot) != last:
                self._pan_off = getattr(self, "_pan_off", np.zeros(3)) + (np.asarray(p._pivot) - np.asarray(last))
            tgt = tgt + getattr(self, "_pan_off", np.zeros(3))
            off = tgt - np.asarray(cam.GetFocalPoint())
            cam.SetFocalPoint(*tgt)
            cam.SetPosition(*(np.asarray(cam.GetPosition()) + off))
        p._pivot = tuple(tgt)
        self._follow_pivot = p._pivot
        p.renderer.ResetCameraClippingRange()
        self._in_camera = False
        if notify or reframe:
            self._on_camera()
        if reframe:
            p.render()

    def _marker_events(self) -> List[Tuple[float, str, Tuple[str, str, int]]]:
        """(time, text, origin) of the events marked on the paths; origin = (owner kind "ship" / "objects" / "groups",
        owner id, index of the manoeuvre in the owner's list, -1: none), what a click on the mark selects (user,
        8 November 2026): an impulse or a burn and its node, the start of PN and its homing-guidance line, an
        appearance or an impact its body only. A group's impulses and burns on its first member (#0)."""
        out = []
        tr = self.truth
        sc = self.sc or {}
        owners = {"ship": ("ship", "ship", sc.get("ship", {}))}
        owners.update({o.get("id"): ("objects", o.get("id"), o) for o in sc.get("objects", [])})
        groups = {g.get("id"): g for g in sc.get("groups", [])}

        def owner_of(oid: str):
            if oid in owners:
                return owners[oid]
            gid = oid.rsplit("#", 1)[0] if "#" in oid else None
            return ("groups", gid, groups[gid]) if gid in groups else (None, None, {})

        def pn_index(o: dict) -> int:
            return next((k for k, m in enumerate(o.get("manoeuvres", [])) if m.get("type") == "pn"), -1)
        for i, oid in enumerate(tr.ids):
            kind, own, o = owner_of(oid)
            body = (kind or "", own or oid, -1)
            if i and tr.t_appear_s[i] > 0.0:
                out.append((float(tr.t_appear_s[i]), f"{oid} appears", body))
            if np.isfinite(tr.t_pn_start_s[i]):
                out.append((float(tr.t_pn_start_s[i]), f"{oid} PN", (kind or "", own or oid, pn_index(o))))
            if np.isfinite(tr.t_impact_s[i]):
                out.append((max(float(tr.t_impact_s[i]) - 1e-6, 0.0), f"{oid} impact", body))
        marked = [(kind, own, o, own) for kind, own, o in owners.values()]
        marked += [("groups", gid, g, f"{gid}#0") for gid, g in groups.items()]
        for kind, own, o, row_id in marked:
            for k, m in enumerate(o.get("manoeuvres", [])):
                if m.get("type") in ("impulse", "burn"):
                    out.append((float(m["t_s"]), f"{row_id} {m['type']}", (kind, own, k)))
        return out

    def _add_model(self) -> None:
        """The ship model (hull and arrays) at its true size in km, in the ship's frame."""
        p = self.plotter
        kept = self.__dict__.get("_model_kept")
        if kept and all(p.renderer.HasViewProp(a) for a in kept["actors"]):
            for a in kept["actors"]:                     # built before: shown again as built (user, 13 December 2026:
                a.SetUserMatrix(None)                    # faster view switches)
                a.SetScale(KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT)
                a.SetVisibility(True)
            self._model = kept
            return
        acts = []
        ship = cgeo.build_ship()
        for i, part in enumerate(ship["hull"]):
            acts.append(p.add_mesh(part["mesh"], color=part["color"], smooth_shading=True, name=f"model_hull_{i}",
                                   render=False))
        for d in ship["arrays"]:
            acts.append(p.add_mesh(d["mesh"], color=d["color"], name=f"model_array_{d['k']}", render=False))
        for a in acts:                                   # the model's scene units to km
            a.SetScale(KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT, KM_PER_MODEL_UNIT)
        self._model = self._model_kept = {"actors": acts}
        self._model_r_km = KM_PER_MODEL_UNIT * max(float(np.max(np.linalg.norm(part["mesh"].points, axis=1)))
                                                   for part in ship["hull"] + ship["arrays"])

    def _place_model(self, centre: np.ndarray, m: np.ndarray) -> None:
        """The model's origin (the apertures) at centre, turned by its attitude m (ship frame to scene), the scale to
        km in the same matrix (one actor per part: the GPU's float32 kept near the part, user 30 October 2026)."""
        from vtkmodules.vtkCommonMath import vtkMatrix4x4
        t = np.eye(4)
        t[:3, :3] = KM_PER_MODEL_UNIT * np.asarray(m, float)
        t[:3, 3] = centre
        mat = vtkMatrix4x4()
        mat.DeepCopy(t.ravel())
        for a in self._model["actors"]:
            a.SetScale(1.0, 1.0, 1.0)
            a.SetUserMatrix(mat)

    def _build_ship(self) -> None:
        """V4: the ship model at its true size in km (the ship's axes are the dynamic ones); no equator (a ring
        without a range)."""
        p = self.plotter
        self._add_model()
        self._show_faces()
        p.set_background(BG_COLOR)
        p.enable_lightkit()
        self._centre_pending = True
        self._ship_home()

    def _show_faces(self) -> None:
        """D: the faces' responsibility zones, the four by one switch."""
        for k in range(4):
            a = self.plotter.actors.get(f"face_{k}")
            if a is not None:
                a.SetVisibility(self.cb_zones.isChecked())

    def set_achieved(self, achieved: Optional[dict]) -> None:
        """The figures achieved per volume id (the owner's: the live estimate or the exact results), the labels'
        second line (user, 11 November 2026)."""
        if achieved != getattr(self, "_achieved", None):
            self._achieved = dict(achieved or {})
            if self._vol:
                self._place_volumes()
                self._render()

    def set_mission(self, mission: Optional[dict], hidden=()) -> None:
        """D (phase 6 merge): the mission being edited (its volumes drawn in the ship view, live) and the ids of its
        sectors hidden; None: no volumes. A mission in the one-file format (user, 11 November 2026) carries its flight
        plan, its last exact result and its profile: left out here (the view only draws the volumes; the mission is
        copied at every rebuild)."""
        if mission is not None:
            mission = {k: v for k, v in mission.items() if k not in ("results", "profile", "flight_plan")}
        self.mission = mission
        self._hidden_ids = set(hidden)
        if self.truth is None:
            self._rebuild()
        else:
            self._draw_volumes(force=True)

    def _place_volumes(self) -> None:
        """Mission volumes: their turn (frame at t against the one they were built with); their labels with them."""
        vol = self._vol
        if not vol or (vol.get("hidden") and not self.cb_volumes.isChecked()):
            return                                     # (hidden in a view without them: see _draw_volumes)
        vol.pop("hidden", None)
        pts = []
        s_v = getattr(self, "_vol_view", np.eye(3)) if self._orbital() else np.eye(3)   # (the orbital view's turn)
        origin = self._array_view
        if self._global() and self.truth is not None:
            # the global view (user, 10 November 2026: where the volumes lie in space): from the apertures at the
            # ship's place at t, turned by its attitude at t (ship -> ICRF, the global view's axes)
            r, _v = sgeo.states_at(self.truth, self.t)
            s_v = self.truth.attitude("ship", self.t)
            origin = r[0] + s_v @ sgeo.ARRAY_KM
            if not np.all(np.isfinite(origin)):
                for acts in vol["per_sector"]:
                    for a in acts:
                        a.SetVisibility(False)
                return
        for rot, acts, c in zip(vol.get("rot") or [np.eye(3)] * len(vol["per_sector"]), vol["per_sector"],
                                vol["centres"]):
            rot = s_v @ rot
            u = np.eye(4)
            u[:3, :3] = rot
            u[:3, 3] = origin
            for a in acts:
                a.SetVisibility(True)
            for a in acts:
                _set_user_matrix(a, u)
            pts.append(rot @ c + origin)
        ll = vol.get("line_labels")
        if ll is not None:
            from ui.common.scene_view import LABEL_ASKED, LABEL_NOK, LABEL_OK
            shown = (bool(pts) and self.cb_volume_labels.isChecked()     # (their own switch: user 12 Dec 2026;
                     and self.cb_volumes.isChecked())                     # OPT-PAIRS: greyed with RDR VLMS off)
            ach = getattr(self, "_achieved", {}) or {}
            ids = vol.get("ids") or [str(i) for i in range(len(vol["texts"]))]
            for i, (pt, text, sid) in enumerate(zip(pts, vol["texts"], ids)):
                a = ach.get(sid)
                lines = [(text, LABEL_ASKED)]
                if a:
                    lines.append((v3.achieved_text(a),
                                  LABEL_OK if a["ok"] else LABEL_NOK))
                pl = (getattr(self, "_played", None) or {}).get(sid)
                rl = (a or {}).get("relief") or {}
                asked = (vol.get("rr_asked") or [0.0] * len(ids))[i]
                if pl is not None:                    # (user, 12 December 2026: the revisit played, p99 <= asked)
                    lines.append((f"played RR {pl[0]:.3g} s (p99 {pl[1]:.3g} s)",
                                  LABEL_OK if asked <= 0 or pl[1] <= asked + 1e-9 else LABEL_NOK))
                elif rl.get("by") and float(rl.get("share", 0.0)) >= v3.RELIEF_TOTAL_SHARE and getattr(self, "_played", None):
                    lines.append((f"played by {', '.join(rl['by'])}", LABEL_OK))
                for t, ok_ in v3.label_extra_lines(a):
                    lines.append((t, LABEL_OK if ok_ else LABEL_NOK))
                hl = (getattr(self, "_hold_lines", None) or {}).get(sid)
                if hl:                                # (H3: not held, user 13 December 2026)
                    lines.append(hl)
                ll.put(sid, pt, lines)
            ll.keep(ids[:len(pts)])
            ll.set_all_visible(shown)

    def _ship_home(self) -> None:
        """Default camera of the ship view: the iso view, out to the farthest object of the run (km)."""
        p = self.plotter
        sv.set_default_camera(p)
        k = self._r_far / 1.2
        # the camera aims at the ship's centre, the centre of the range rings and the pivot of the rotations (the
        # mission-preparation default aims 0.12 above it: the rings moved as the view turned, user 29 October 2026)
        pos = (np.asarray(p.camera.position) - np.asarray(p.camera.focal_point)) * k
        if self.truth is not None:
            # the default camera on the side away from the central body (else it may stand inside it: celestial
            # objects drawn)
            r, _ = sgeo.states_at(self.truth, self.t)
            dc = -(r[0] / np.linalg.norm(r[0])) @ self._view_axes(self.t)
            if pos @ dc > 0.0:
                pos = pos - 2.0 * (pos @ dc) * dc
            if self._orbital():                        # from the zenith, 0 deg (prograde) up on screen (user)
                pos = np.array([0.0, 0.0, float(np.linalg.norm(pos))])
                p.camera.up = (1.0, 0.0, 0.0)
        p.camera.focal_point = (0.0, 0.0, 0.0)
        p.camera.position = tuple(pos)
        p._pivot = (0.0, 0.0, 0.0)
        p.renderer.ResetCameraClippingRange()

    def recentre(self) -> None:
        """Back to the view's centre (button "Recenter view"). Global view: the body double-clicked, else the central
        body, the zoom and the direction of view kept (undoes a pan); and the view realigned with the reference
        plane, the equatorial plane of the central body (user, 29 October 2026): its roll undone, the body's north
        pole up on screen. Ship view (user, 30 October 2026): back to the view at start, on the ship (_ship_home).
        Orbital view (user, 30 October 2026): on the ship, from the zenith, 0 deg up and 90 deg to the right (as
        _ship_home), the zoom kept."""
        if self.truth is None:
            return
        cam = self.plotter.camera
        v3.reset_view_angle(cam)                      # (a field of view widened before: back to its value)
        if self._orbital():
            self.centre = CENTRAL
            dist = cam.GetDistance()
            cam.SetFocalPoint(0.0, 0.0, 0.0)
            cam.SetPosition(0.0, 0.0, dist)
            cam.SetViewUp(1.0, 0.0, 0.0)
            self.plotter._pivot = (0.0, 0.0, 0.0)
            self.plotter.renderer.ResetCameraClippingRange()
            self._render()
            return
        if not self._global():
            self.centre = CENTRAL
            self._ship_home()
            self._render()
            return
        tgt = self._target()
        tgt = np.zeros(3) if tgt is None else np.asarray(tgt, float)
        off = tgt - np.asarray(cam.GetFocalPoint())
        cam.SetFocalPoint(*tgt)
        cam.SetPosition(*(np.asarray(cam.GetPosition()) + off))
        pole = self.truth.body.equator()[:, 2]                       # up: the pole of the body's rotation sense
        fwd =np.asarray(cam.GetDirectionOfProjection(), float)
        if self._on_vessel():
            # centred on a vessel (user, 29 October 2026): the camera parallel to the equatorial plane of the body
            # it orbits, looking level at it (the heading kept), the pole up
            flat = fwd - (fwd @ pole) * pole
            if np.linalg.norm(flat) < 1e-6:                          # looking along the pole: any level heading
                flat = np.cross(pole, [1.0, 0.0, 0.0] if abs(pole[0]) < 0.9 else [0.0, 1.0, 0.0])
            fwd = flat / np.linalg.norm(flat)
            cam.SetPosition(*(tgt - cam.GetDistance() * fwd))
        up = pole - (pole @ fwd) * fwd                               # the pole, square to the line of sight
        if np.linalg.norm(up) < 1e-6:                                # looking along the normal: keep the heading
            up = np.asarray(cam.GetViewUp(), float)
        cam.SetViewUp(*(up / np.linalg.norm(up)))
        self.plotter._pivot = tuple(tgt)
        self._pan_off, self._follow_pivot = np.zeros(3), self.plotter._pivot   # (the pan undone)
        self.plotter.renderer.ResetCameraClippingRange()
        self._render()

    @staticmethod
    def _ship_range(r: float) -> Optional[float]:
        """Range (km) drawn at radius r in the ship view (1:1)."""
        return r if r > 0 else None

    def _range_projection(self, pos: np.ndarray, rgb: np.ndarray) -> None:
        """Option "range projection" (user, 29 October 2026): each object copied into the plane of the range rings at
        its drawn range from the ship (the nearest point of the ring of that radius: its direction projected on the
        plane), linked to the object by the arc of the sphere of that radius around the ship (every point of it at
        the same range)."""
        rad = np.linalg.norm(pos, axis=1)
        u = pos / np.maximum(rad, 1e-300)[:, None]
        proj = self._to_plane(pos)
        p = proj / np.maximum(rad, 1e-300)[:, None]
        self._proj_src = (proj, rgb)
        self._draw_proj_pts()
        self._proj_arcs(f"{DYN}proj_arcs", pos, rgb)

    def _proj_arcs(self, name: str, pos: np.ndarray, rgb: np.ndarray) -> None:
        """The arcs of the range projection: from each point to its copy in the plane of the rings, on the sphere of
        its range around the ship (dotted on screen)."""
        rad = np.linalg.norm(pos, axis=1)
        u = pos / np.maximum(rad, 1e-300)[:, None]
        p = self._to_plane(pos) / np.maximum(rad, 1e-300)[:, None]
        th = np.arccos(np.clip(np.sum(u * p, axis=1), -1.0, 1.0))
        # dotted on screen (user, 29 then 30 October 2026: not to be taken for a trail or a planned trajectory,
        # dashed): each arc as a polyline, a point every PROJ_ARC_DEG, cut by _screen_lines
        k = np.clip(np.ceil(np.degrees(th) / PROJ_ARC_DEG) + 1, *PROJ_ARC_PTS).astype(int)
        arc_of = np.repeat(np.arange(len(pos)), k)                           # the arc of each point
        i = np.arange(len(arc_of)) - np.repeat(np.cumsum(k) - k, k)          # its rank on the arc
        s = (i / (k[arc_of] - 1))[:, None]                                   # 0 at the object, 1 in the plane
        t = th[arc_of][:, None]
        sin_t = np.maximum(np.sin(t), 1e-12)
        small = t < 1e-6
        a = np.where(small, 1.0 - s, np.sin((1.0 - s) * t) / sin_t)         # slerp from u (s = 0) to p (s = 1)
        b = np.where(small, s, np.sin(s * t) / sin_t)
        arc = (a * u[arc_of] + b * p[arc_of]) * rad[arc_of][:, None]
        self._screen_lines(name, arc, k, np.repeat(rgb, k, axis=0), PROJ_DOT_PX, front=True,
                           line_width=1.5, opacity=0.8)

    def _draw_proj_pts(self) -> None:
        proj, rgb = self._proj_src
        self._poly(f"{DYN}proj_pts", self._in_front(proj), rgb=rgb, point_size=7, render_points_as_spheres=True,
                   opacity=0.8)

    def _in_front(self, pts: np.ndarray) -> np.ndarray:
        """Points hidden by a celestial body (or inside it) brought halfway to its surface along their line of sight:
        the same place on screen, in front of the body (user, 30 October 2026: the projections stay shown)."""
        discs = list(getattr(self, "_planets_drawn", {}).values())
        if not discs or not len(pts):
            return pts
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        hid, entry = _occluded(pts, eye, discs)
        if not hid.any():
            return pts
        out = np.array(pts, float)
        d = out[hid] - eye
        out[hid] = eye + d * (0.5 * entry[hid] / np.linalg.norm(d, axis=1))[:, None]
        return out

    def _screen_lines(self, name: str, pts: np.ndarray, counts: np.ndarray, rgb: np.ndarray, pattern, *,
                      tips: Optional[tuple] = None, front: bool = False, **style) -> None:
        """Lines whose look is set on screen (user, 30 October 2026): the polylines (pts, counts, rgb per point)
        dashed by pattern (on, off px at UI size 100 %), and / or arrowheads at tips (their points, the points
        before, their rgb); drawn again at each camera change (_on_camera). front: kept in front of the bodies
        (_in_front)."""
        self._screen_src[name] = (pts, counts, rgb, pattern, tips, front, style)
        self._draw_screen(name)

    def _draw_screen(self, name: str) -> None:
        pts, counts, rgb, pattern, tips, front, style = self._screen_src[name]
        if front:
            pts = self._in_front(pts)
        cam, size = self.plotter.camera, self.plotter.ren_win.GetSize()
        if min(size) <= 0:                             # (not shown yet: the widget's size)
            size = (max(self.plotter.width(), 1), max(self.plotter.height(), 1))
        if pattern is not None:
            q, lines, c = _dashes(pts, counts, rgb, cam, size, pattern[0] * self.ui_scale, pattern[1] * self.ui_scale)
            self._poly(name, q, lines=lines, rgb=c, **style)
        if tips is not None:
            q, lines, c = _arrowheads(*tips, cam, size, VEL_ARROW_PX * self.ui_scale)
            self._poly(name + "_tips", q, lines=lines, rgb=c, **style)

    def _to_plane(self, pts: np.ndarray) -> np.ndarray:
        """Points of the ship view moved into the plane of the range rings at the same drawn range (the nearest
        point of the ring of that radius: the direction projected on the plane; on the plane's axis, toward e1)."""
        _h, e1, e2, _c = self._ring_frame()
        nrm = np.cross(e1, e2)
        pts = np.asarray(pts, float)
        rad = np.linalg.norm(pts, axis=-1)
        u = pts / np.maximum(rad, 1e-300)[..., None]
        p = u - (u @ nrm)[..., None] * nrm
        pn = np.linalg.norm(p, axis=-1)
        p = np.where((pn > 1e-9)[..., None], p / np.maximum(pn, 1e-300)[..., None], e1)
        return p * rad[..., None]

    def _full_projection(self) -> bool:
        """Ship view, range projection "full": every body and path drawn in the plane of the rings."""
        return not self._global() and self.cb_proj.isChecked() and self.tg_proj_full.isChecked()

    def _truth_lines(self, name: str, rows, rgb: np.ndarray, t0: float, t1: float, look: str = "", **style) -> None:
        """Global view: the rows' paths over [t0, t1] in their colours, through the truth records on the run's grid
        (_path_stride) between the interpolated states at t0 and t1; not drawn when empty. rows: indices, or groups
        of indices (a multitrack: one path, its members' mean). look "trail": fading from TRAIL_ALPHA at t1 to 0 at
        t0; "planned": dashed on screen."""
        if t1 <= t0 or not len(rows):
            return
        tr = self.truth
        groups = _as_groups(rows)
        ks = np.arange(0, len(tr.t_s), self._path_stride)
        ks = ks[(tr.t_s[ks] > t0) & (tr.t_s[ks] < t1)]
        pts = _group_mean(np.concatenate([sgeo.states_at(tr, t0)[0][None], tr.r_km[ks],
                                          sgeo.states_at(tr, t1)[0][None]]), groups)
        self._styled_lines(name, pts, rgb, np.r_[t0, tr.t_s[ks], t1], t0, t1, look, **style)

    def _styled_lines(self, name: str, pts: np.ndarray, rgb: np.ndarray, ts: np.ndarray, t0: float, t1: float,
                      look: str, **style) -> None:
        """The paths pts (n_t, n, 3) at the times ts in their colours rgb (n, 3), drawn as look says (_truth_lines)."""
        ok = np.isfinite(pts[..., 0])
        pl = _polylines(np.where(ok[..., None], pts, 0.0), ok)
        if pl is None:
            return
        q, lines, c, keep = pl
        col = np.repeat(rgb[keep], c, axis=0)
        if look == "planned":
            self._screen_lines(name, q, c, col, PLANNED_DASH_PX, **style)
            return
        if look == "trail":                            # its opacity along it, from its times (object-major order)
            tt = np.broadcast_to(np.asarray(ts, float)[:, None], ok.shape)[:, keep].T[ok[:, keep].T]
            alpha = TRAIL_ALPHA * np.clip((tt - t0) / max(t1 - t0, 1e-12), 0.0, 1.0)
            col = np.c_[col, 255.0 * alpha].astype(np.uint8)
            style.pop("opacity", None)
        self._poly(name, q, lines=lines, rgb=col, **style)

    def _coast(self, r: np.ndarray, v: np.ndarray, dur: Optional[float] = None,
               cache: str = "_coast_cache") -> np.ndarray:
        """The free fall of the states r, v (n, 3) at t over the orbital vector's duration, or dur (prop.coast: the
        run's gravity, no burn, no guidance), positions (n_pts, n, 3) from the central body; cache: the attribute
        that keeps the propagation (one per user: the objects' vectors, the radar tracks')."""
        dur = self.sp_orbit.value() if dur is None else float(dur)
        need = self.t + dur
        third = getattr(self, "_coast_third", None)
        if prop.THIRD_BODY and (third is None or third[0] < need):            # the bodies' grid over the fall
            span = max(need, 2.0 * self.extent())
            self._coast_third = third = (span, prop.view_third_bodies(self.truth.body.name, scn.epoch(self.sc), span))
        n = int(np.clip(math.ceil(dur / COAST_STEP_S), *COAST_STEPS))
        h = dur / n
        now = time.perf_counter()
        c = getattr(self, cache, None)
        if (c is not None and c["rows"] == len(r) and c["h"] == h and now - c["wall"] < COAST_REUSE_S
                and c["t0"] <= self.t and self.t + dur <= c["t0"] + h * (len(c["path"]) - 3)):
            out = _coast_reuse(c["path"], c["t0"], h, self.t, n, r, v)
            if out is not None:
                return out
        # propagated over a little more than the duration (the frames to come within COAST_REUSE_S, at the speed
        # played), on the same steps: its first n + 1 points are the free fall of t itself
        ext = int(math.ceil(min(self._speeds[self.cb_speed.currentIndex()] * COAST_REUSE_S * 1.5, dur) / h)) + 3
        path = prop.coast(self.truth.body, third[1] if third else None, r, v, self.t, h * (n + ext), n + ext)
        setattr(self, cache, {"rows": len(r), "h": h, "wall": now, "t0": self.t, "path": path})
        return path[:n + 1]

    def _ship_coast(self, r: np.ndarray, v: np.ndarray, rs: np.ndarray, vs: np.ndarray, dur: Optional[float] = None,
                    cache: str = "_coast_cache") -> np.ndarray:
        """Ship view: the rows' free falls from t as the ship view draws a body (as "planned trajectory" does, user
        29 October 2026): relative to OWNSHIP's own free fall at the same instant, in the ship's frame at that instant
        (its attitude of the run, held at the run's end beyond it), at 1:1. Without a
        manoeuvre it lies on the planned trajectory."""
        path = self._coast(np.r_[r[:1], rs], np.r_[v[:1], vs], dur, cache)        # (n_pts, 1 + n, 3)
        ts = self.t + np.linspace(0.0, self.sp_orbit.value() if dur is None else float(dur), len(path))
        if self._orbital():                            # the local orbital frame along OWNSHIP's own fall
            vs_ = np.gradient(path[:, 0], ts, axis=0) if len(ts) > 1 else np.r_[v[:1]]
            ms = prop.pnr_matrix(path[:, 0], vs_)
        else:
            ms = np.array([self.truth.attitude("ship", float(min(t, self.t_known()))) for t in ts])
        rel = np.einsum("kni,kij->knj", path[:, 1:] - path[:, :1], ms)           # ship frame at each instant
        rng = np.linalg.norm(rel, axis=2)
        ok = np.isfinite(rng) & (rng > 0)
        rad = np.where(ok, rng, 1.0)
        return np.where(ok[..., None], rel / np.where(ok, rng, 1.0)[..., None] * rad[..., None], np.nan)

    def _coast_lines(self, path: np.ndarray, rgb: np.ndarray) -> None:
        if self._full_projection():
            path = self._to_plane(path)
        pl = _polylines(path, np.isfinite(path[..., 0]))
        if pl is not None:
            pts, lines, c, keep = pl
            light = (1.0 - VEL_WHITE) * np.asarray(rgb[keep], float) + VEL_WHITE * 255.0   # (user, 30 October 2026)
            col = np.repeat(light, c, axis=0).astype(np.uint8)
            self._poly(f"{DYN}vel", pts, lines=lines, rgb=col, line_width=2)
            end = np.cumsum(c) - 1                                         # each path's last point, its arrowhead
            self._screen_lines(f"{DYN}vel_arrow", pts, c, col, None, tips=(pts[end], pts[end - 1], light),
                               line_width=2)

    def _ship_lines(self, name: str, js, rgb: np.ndarray, sel: np.ndarray, look: str = "", **style) -> None:
        """Ship view: the objects' (columns js of the geometry, or groups of columns: a multitrack's mean) paths
        through the records sel, in their colours, drawn as look says (_truth_lines)."""
        g = self.g
        groups = _as_groups(js)
        if not groups:
            return
        cols = np.unique(np.concatenate(groups))
        where = {c: k for k, c in enumerate(cols)}
        if look == "planned":                          # the records on the run's grid, the next ones in full
            pts, ts = self._planned_records(cols, sel)
        else:
            pts, ts = self._view_records(sel, cols), g.t_s[sel]
        pts = _group_mean(pts, [np.array([where[c] for c in gr]) for gr in groups])
        if self._full_projection():                    # (the gaps kept: NaN)
            pts = np.where(np.isfinite(pts), self._to_plane(np.where(np.isfinite(pts), pts, 0.0)), np.nan)
        self._styled_lines(name, pts, rgb, ts, self.t - self.sp_trail.value(), self.t, look, **style)

    def _view_records(self, sel: np.ndarray, cols: np.ndarray) -> np.ndarray:
        """The objects (columns cols of the geometry) at the records sel, in the view's frame (n_t, n, 3)."""
        g, tr = self.g, self.truth
        if self._orbital() and len(tr.t_s) == len(g.t_s):   # each record in the orbital frame at its instant
            rs = tr.r_km[sel][:, :1]
            ax = prop.pnr_matrix(rs[:, 0], tr.v_kms[sel][:, 0])               # (n_t, 3, 3)
            return np.einsum("kni,kij->knj", tr.r_km[sel][:, cols + 1] - rs, ax)
        rr = g.range_km[sel][:, cols]                                  # (n_t, n)
        # (the geometry's are from the apertures, the view's from the centre of gravity)
        return sgeo.ARRAY_KM + g.dir_ship[sel][:, cols] * np.where(np.isfinite(rr), rr, np.nan)[..., None]

    def _planned_records(self, cols: np.ndarray, sel: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The planned paths of the columns cols: the records sel up to the next point of the run's grid
        (_path_stride), then that grid, computed once per run and view (every record at every frame, 2400 x 200
        points at x10, took 40 of the frame's 48 ms): (n_t, n, 3) and their times."""
        g = self.g
        idx = np.flatnonzero(sel)
        if not len(idx):
            return np.zeros((0, len(cols), 3)), np.zeros(0)
        c = getattr(self, "_grid_paths", None)
        if c is None or c[0] is not g or c[1] != self._orbital():
            ks = np.arange(0, len(g.t_s), self._path_stride)
            c = self._grid_paths = (g, self._orbital(), ks, self._view_records(ks, np.arange(g.range_km.shape[1])))
        ks, grid = c[2], c[3]
        n = int(np.searchsorted(ks, idx[0]))           # the first grid point from here on
        near = idx[idx < ks[n]] if n < len(ks) else idx
        return (np.concatenate([self._view_records(near, cols), grid[n:][:, cols]]),
                np.r_[g.t_s[near], g.t_s[ks[n:]]])

    def _ring_frame(self):
        """(visible half-height at the ship, the rings' plane axes e1, e2, the radius they must reach: the farthest
        corner of the 3D view in that plane). The render window's size (the Qt widget's may differ)."""
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        d0 = float(np.linalg.norm(pos))
        half = d0 * math.tan(math.radians(0.5 * cam.GetViewAngle()))
        w, h = self.plotter.ren_win.GetSize()
        aspect = w / max(h, 1)
        # the rings lie in the ship's XY plane (the PPI rings option, in the screen's plane, removed: user,
        # 29 October 2026, hard to read in practice)
        e1, e2 = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
        sin_el = abs(float(pos[2])) / max(d0, 1e-12)
        cover = RING_COVER * max(half * math.hypot(1.0, aspect), half / max(sin_el, RING_MIN_SIN_EL))
        return half, e1, e2, cover

    def _update_rings(self) -> None:
        """Range rings of the ship view, spaced RING_STEP_FRAC of the visible half-height apart around the ship and
        out to the corners of the whole 3D view (partly drawn there, user 29 October 2026), so they stay at about the
        same place on screen whatever the zoom; each carries the round range (1-2-5) of its radius at this zoom."""
        if self.truth is None or self._global() or getattr(self, "_in_rings", False):
            return
        if not self.cb_rings.isChecked():               # RNG RINGS off (user, 13 December 2026): rings and spokes
            for n in (f"{DYN}rings", f"{DYN}rings_hidden", f"{DYN}spokes"):
                e = self._dyn.get(n)
                if e is not None:
                    e[2].SetVisibility(False)
            for n in (f"{DYN}rings_lbl", f"{DYN}spokes_lbl"):
                lab = self._lab.get(n)
                if lab is not None:
                    lab.actor.SetVisibility(False)
            self._rings_key = None
            return
        self._in_rings = True
        try:
            half, e1, e2, cover = self._ring_frame()
            step = RING_STEP_FRAC * half
            ang = np.linspace(0.0, 2.0 * math.pi, RING_POINTS)
            pts, lines, lab_p, lab_t, seen = [], [], [], [], set()
            # always at the same place on screen (user, 29 October 2026): only the range they carry follows the zoom
            # (round steps in km)
            # the step kept while it stays within RING_HYST of the ideal one (user, 29 October 2026: a slight camera
            # move near a rounding threshold redrew every ring); only the outer rings come and go with the view
            keep = getattr(self, "_ring_keep", {})
            s1 = keep.get("true")
            if s1 is None or not 1.0 / RING_HYST <= s1 / step <= RING_HYST:
                s1 = _nice(step)
            keep["true"] = s1
            values = [k * s1 for k in range(1, min(RING_MAX, int(math.ceil(cover / s1))) + 1)]
            self._ring_keep = keep
            # drawn again only when what they depend on changed (display speed, user 12 December 2026: 3 ms a frame):
            # the camera, the window, the UI size, the spokes' labels and the bodies that may hide a ring, these to
            # the pixel at the ship's distance; else the same actors kept for this frame
            cam = self.plotter.camera
            size = tuple(self.plotter.ren_win.GetSize())
            eye = np.asarray(cam.GetPosition(), float)
            spoke_txt = tuple(f"{self._azimuth_label(a):g}°" for a in np.arange(0.0, 360.0, SPOKE_STEP_DEG))
            tol = max(2.0 * half / max(size[1], 1), 1e-9)
            reach = float(np.linalg.norm(eye)) + (max(values) if values else 0.0)
            near = tuple(sorted((tuple(np.rint(np.asarray(c, float) / tol).astype(np.int64).tolist()), round(rad / tol))
                                for c, rad in getattr(self, "_planets_drawn", {}).values()
                                if float(np.linalg.norm(np.asarray(c, float) - eye)) - float(rad) < reach))
            # CEL OBJS PART (user, 13 December 2026): the bodies opaque as in the global view, no dotted ring behind
            part = self.cb_bodies.isChecked() and not self.tg_bodies_full.isChecked()
            key = (tuple(eye.tolist()), tuple(cam.GetFocalPoint()), tuple(cam.GetViewUp()), cam.GetViewAngle(), size,
                   self.ui_scale, s1, tuple(values), spoke_txt, near, part)
            names = (f"{DYN}rings", f"{DYN}rings_lbl", f"{DYN}rings_hidden", f"{DYN}spokes", f"{DYN}spokes_lbl")
            old = getattr(self, "_rings_key", None)
            if old is not None and old[0] == key and self._rings_kept(names, old[1]):
                return
            self._rings_key = None
            for nice in values:
                # (the zoom bounds hold _max_view_km() at the half-height: beyond, the corners keep their rings)
                if nice in seen:
                    continue
                seen.add(nice)
                rad = nice
                off = len(pts) * RING_POINTS
                pts.append(rad * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2))
                lines.append(np.r_[RING_POINTS, off + np.arange(RING_POINTS)])
                # each value where its ring crosses the azimuths 0 and 180 (user, 30 October 2026)
                lab_p += [sign * rad * e1 + RING_LABEL_OFF * half * e2 for sign in (1.0, -1.0)]
                lab_t += [f"{nice:g} km" if nice >= 1.0 else f"{1e3 * nice:.3g} m"] * 2
            if pts:
                self._poly(f"{DYN}rings", np.vstack(pts), lines=np.hstack(lines), color=RING_COLOR, line_width=1)
                lab_p = np.array(lab_p)
                if part and len(lab_p):                  # (PART: the values behind a body hidden with their ring)
                    vis = ~self._behind_bodies(lab_p, eye)
                    lab_p, lab_t = lab_p[vis], [x for x, k in zip(lab_t, vis) if k]
                self._labels(f"{DYN}rings_lbl", lab_p, lab_t, MUTED_COLOR, DATA_FONT)
                q, counts = self._hidden_arcs(np.array(sorted(seen)), e1, e2)
                if part:
                    q, counts = q[:0], counts[:0]
                self._screen_lines(f"{DYN}rings_hidden", q, counts, np.tile(_rgb(RING_COLOR), (len(q), 1)).astype(np.uint8),
                                   RING_HIDDEN_DOT_PX, line_width=1)
            # azimuth spokes in the rings' plane: from the ship's centre out to the corners of the view every 45 deg,
            # phi from +X toward +Y (the ship frame's convention), labelled inside the view
            az = np.radians(np.arange(0.0, 360.0, SPOKE_STEP_DEG))
            d = np.cos(az)[:, None] * e1 + np.sin(az)[:, None] * e2
            self._poly(names[3], np.r_[np.zeros((len(az), 3)), cover * d], lines=_pairs(len(az)),
                       color="#3a4256", line_width=1)
            self._labels(names[4], SPOKE_LABEL_FRAC * half * d, list(spoke_txt), MUTED_COLOR, DATA_FONT)
            self._rings_key = (key, self._screen_src.get(names[2]))
        finally:
            self._in_rings = False

    def _behind_bodies(self, pts: np.ndarray, eye: np.ndarray) -> np.ndarray:
        """(n,) bool: each point hidden from the eye by a celestial body drawn (its centre and radius)."""
        out = np.zeros(len(pts), bool)
        for c, rad in getattr(self, "_planets_drawn", {}).values():
            c = np.asarray(c, float)
            d = pts - eye
            L = np.linalg.norm(d, axis=1)
            u = d / np.maximum(L, 1e-12)[:, None]
            tc = u @ (c - eye)
            miss2 = np.sum((eye + tc[:, None] * u - c) ** 2, axis=1)
            out |= (tc > 0) & (tc < L) & (miss2 < float(rad) ** 2)
        return out

    def _rings_kept(self, names: tuple, hidden_src) -> bool:
        """The rings' actors of the last drawing kept for this frame (marked used); False when one of them is no
        longer shown as drawn (hidden meanwhile: drawn again)."""
        rings, lbl, hidden, spokes, spokes_lbl = names
        for n in (rings, spokes):
            e = self._dyn.get(n)
            if e is None or not e[2].GetVisibility():
                return False
        for n in (lbl, spokes_lbl):
            lab = self._lab.get(n)
            if lab is None or not lab.actor.GetVisibility():
                return False
        if hidden_src is not None:
            e = self._dyn.get(hidden)
            if len(hidden_src[0]) and (e is None or not e[2].GetVisibility()):
                return False
            self._screen_src[hidden] = hidden_src
            self._used.add(hidden)
        self._used.update((rings, lbl, spokes, spokes_lbl))
        return True

    def _hidden_arcs(self, radii: np.ndarray, e1: np.ndarray, e2: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The parts of the range rings (radii) hidden by a celestial body (user, 30 October 2026, drawn dotted): each
        point brought halfway to the surface along its line of sight, the same place on screen in front of the body
        (the depth test hides the ring itself): (points, count of each arc)."""
        none = np.zeros((0, 3)), np.zeros(0, int)
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        step = 2.0 * math.pi / (RING_POINTS - 1)
        th = step * np.arange(RING_POINTS - 1)

        def at(rad, a):
            return rad[..., None] * (np.cos(a)[..., None] * e1 + np.sin(a)[..., None] * e2)

        grid = at(radii[:, None], th[None, :])
        # (a body whose near side is farther from the eye than every ring point hides none: the planets and their
        # moons, millions of km away, left out at once; each was tested on the whole grid, 4-5 ms a frame)
        reach = float(np.max(np.linalg.norm(grid - eye, axis=-1))) if grid.size else 0.0
        near = [d for d in getattr(self, "_planets_drawn", {}).values()
                if float(np.linalg.norm(np.asarray(d[0], float) - eye)) - float(d[1]) < reach]
        discs = [d for d in near if _occluded(grid, eye, [d])[0].any()]
        if not discs:
            return none
        hid = _occluded(grid, eye, discs)[0]
        rows, a_hid, a_vis, spans = [], [], [], []                # one (hidden side, visible side) per end of an arc
        for i in np.flatnonzero(hid.any(axis=1)):
            h = hid[i]
            if h.all():
                spans.append((radii[i], 0.0, 2.0 * math.pi, None))
                continue
            starts = np.flatnonzero(~h & np.roll(h, -1))          # the point before each hidden arc
            ends = np.flatnonzero(h & np.roll(~h, -1))            # the last point of each
            if ends[0] < starts[0]:
                ends = np.roll(ends, -1)
            for s, e in zip(starts, ends):
                spans.append((radii[i], None, None, len(rows)))
                rows += [radii[i], radii[i]]
                a_hid += [th[s] + step, th[e] + (2.0 * math.pi if e < s else 0.0)]
                a_vis += [th[s], th[e] + step + (2.0 * math.pi if e < s else 0.0)]
        rad = np.array(rows, float)
        a, b = np.array(a_hid, float), np.array(a_vis, float)
        for _ in range(RING_HIDDEN_BISECT if len(a) else 0):      # the place where each arc ends, within the step
            mid = 0.5 * (a + b)
            h = _occluded(at(rad, mid), eye, discs)[0]
            a, b = np.where(h, mid, a), np.where(h, b, mid)
        arcs = []
        for r, a0, a1, k in spans:
            if k is not None:
                a0, a1 = a[k], a[k + 1]
            inner = step * np.arange(math.floor(a0 / step) + 1, math.ceil(a1 / step))
            ring = at(np.array(r), np.r_[a0, inner, a1])
            entry = _occluded(ring, eye, discs)[1]
            d = ring - eye
            arcs.append(eye + d * (0.5 * entry / np.linalg.norm(d, axis=1))[:, None])
        return np.vstack(arcs), np.array([len(x) for x in arcs], int)

    # ------------------------------------------------------------------ dynamic layer (updated in place)
    def _reset_dynamic(self) -> None:
        """After plotter.clear(): forget the dynamic actors, labels and volumes (they were removed with it)."""
        self._dyn: Dict[str, list] = {}               # name -> [topology key, mesh, actor]
        self._screen_src: Dict[str, tuple] = {}       # the lines drawn on screen's terms (_screen_lines)
        self._proj_src: Optional[tuple] = None        # the range projection's copies and colours
        self._limbs: list = []                        # (the Sun's limb disc, its centre, its radius) as placed
        self._lab: Dict[str, "_Labels"] = {}
        vol = self.__dict__.get("_vol")              # (a view switch: the volumes kept, their actors still there)
        if not (getattr(self, "_switching_view", False) and vol
                and all(self.plotter.renderer.HasViewProp(a) for a in vol["actors"])):
            vol = None
        self._vol: Optional[dict] = vol
        self._model: Optional[dict] = None
        self._used: set = set()
        self._sym_pts: Dict[str, np.ndarray] = {}     # the shown symbols' centres (_place_symbols)
        self._box_pts: Dict[str, np.ndarray] = {}     # the data boxes' bodies (_place_symbols)

    def _poly(self, name: str, pts: np.ndarray, lines: Optional[np.ndarray] = None, rgb: Optional[np.ndarray] = None,
              cell_rgb: Optional[np.ndarray] = None, **style) -> None:
        """Show a dynamic polydata: its actor is created once and its points (and colours) updated in place; it is
        rebuilt only when its topology (point count, lines) changes. Hidden when not drawn in a frame."""
        front = style.pop("front", False)             # drawn over everything (the manoeuvre node, 8 November 2026)
        self._used.add(name)
        e = self._dyn.get(name)
        if len(pts) == 0:
            if e is not None:
                e[2].SetVisibility(False)
            return
        key = (len(pts), None if lines is None else lines.tobytes(), rgb is not None, cell_rgb is not None)
        if e is not None and (e[0] == key or (lines is not None and e[0][1] is not None and e[0][2:] == key[2:])):
            mesh = e[1]
            _set_points(mesh, np.asarray(pts, float))
            if e[0] != key:                            # other lines (dashes at each frame): the actor kept
                mesh.lines = lines
                e[0] = key
            if rgb is not None:
                mesh.point_data["rgb"] = rgb
            if cell_rgb is not None:
                mesh.cell_data["rgb"] = cell_rgb
            mesh.Modified()
            if style.get("color", self._poly_color.get(name)) != self._poly_color.get(name):
                self._poly_color[name] = style["color"]    # (one name may serve several bodies: the node's path, a mark)
                e[2].GetProperty().SetColor(*pv.Color(style["color"]).float_rgb)
            e[2].SetVisibility(True)
            return
        if e is not None:
            self.plotter.remove_actor(e[2], render=False)
            if getattr(self, "_front_ren", None) is not None:
                self._front_ren.RemoveActor(e[2])
        mesh = pv.PolyData(np.asarray(pts, float), lines=lines) if lines is not None else pv.PolyData(np.asarray(pts, float))
        if rgb is not None:
            mesh.point_data["rgb"] = rgb
        if cell_rgb is not None:
            mesh.cell_data["rgb"] = cell_rgb
        kw = dict(style)
        if rgb is not None or cell_rgb is not None:
            kw.update(scalars="rgb", rgb=True, preference="point" if rgb is not None else "cell")
        actor = self.plotter.add_mesh(mesh, name=name, render=False, **kw)
        _near_camera_precision(actor, mesh)
        if front:                                     # moved to the layer over the scene: never hidden by a body
            self.plotter.remove_actor(actor, render=False)
            actor.GetProperty().LightingOff()
            self._front_renderer().AddActor(actor)
        self._dyn[name] = [key, mesh, actor]
        self._poly_color[name] = style.get("color")

    def _front_renderer(self):
        """The layer drawn over the scene with its camera (its depth cleared: what it holds is never behind a body,
        user 8 November 2026: the node's radial handle went into the Moon when zoomed out)."""
        r = getattr(self, "_front_ren", None)
        cam = self.plotter.renderer.GetActiveCamera()
        if r is None:
            from vtkmodules.vtkRenderingCore import vtkRenderer
            win = self.plotter.ren_win
            win.SetNumberOfLayers(max(3, win.GetNumberOfLayers()))
            r = self._front_ren = vtkRenderer()
            r.SetLayer(win.GetNumberOfLayers() - 1)
            r.InteractiveOff()
            win.AddRenderer(r)
        if r.GetActiveCamera() is not cam:
            r.SetActiveCamera(cam)
        return r

    def _row_symbol(self, i: int) -> Optional[str]:
        """The symbol file of a row of the truth (0: OWNSHIP)."""
        if i == 0:
            return symbol_path("ownship", None)
        return symbol_path(self._row_ident[i], self.truth.classes[i])

    def _draw_markers(self) -> None:
        """Global view: the places of the events still to come (user, 29 October 2026: a past event's mark goes),
        each in its body's colour (its path's, its identity's), with its text at the UI size."""
        mk = getattr(self, "_markers", None)
        if mk is None or not len(mk[0]) or not self.cb_events.isChecked():
            return
        t, pts, labels, rows = mk
        keep = t >= self.t - 1e-9
        if not self._radar_shows_truth():             # (Radar: OWNSHIP's events only, user 12 December 2026)
            keep &= rows == 0
        if self._live_marks_on():                     # (U6: OWNSHIP's manoeuvres marked from the run's lines)
            refs = getattr(self, "_marker_refs", None) or []
            own = np.array([len(refs) > k and refs[k][0] == "ship" and refs[k][2] >= 0 for k in range(len(t))], bool)
            keep &= ~own
        self._poly(f"{DYN}markers", pts[keep], rgb=self._row_rgb[rows[keep]], point_size=7,
                   render_points_as_spheres=False)   # (flat 2D points, not shaded spheres: user 13 Dec 2026, cost)
        q, texts = self._marker_groups(pts[keep], [x for x, k in zip(labels, keep) if k])
        self._labels(f"{DYN}markers_lbl", q, texts, MUTED_COLOR, MARK_FONT)

    def _live_marks_on(self) -> bool:
        return bool(self.live_marks and self.radar.active and self._global() and self.cb_planned.isChecked())

    def _draw_live_marks(self) -> None:
        """U6 / U7 (the Player, RTT-5a2, user 15 December 2026), global view: on OWNSHIP's planned path a mark in
        SELECT for each of its manoeuvres still to come (the lines of OWNSHIP MANOEUVRES; a click selects its line),
        and a tick in TEXT_3 across the path at the engine's judged horizon, LOCKED (no manoeuvre before it, V7)."""
        from ui.theme import tokens as _tk
        self._live_pts = ([], np.zeros((0, 3)))
        if not self._live_marks_on() or self.truth is None:
            return
        tr, t_end = self.truth, self.t_known()
        keys, q = [], []
        for ln in self.radar.live_lines:
            t = float(ln["t_s"])
            if self.t + 1e-9 < t <= t_end:            # (strictly to come, as the list: never the initial attitude)
                r = sgeo.states_at(tr, t)[0][0]
                if np.isfinite(r[0]):
                    keys.append(str(ln["key"]))
                    q.append(r)
        if q:
            self._live_pts = (keys, np.array(q))
            self._glyph(f"{DYN}live_marks", self._live_pts[1], LIVE_MARK, MARK_PX, color=_tk.SELECT, line_width=2)
        h = float(self.radar.horizon)
        if self.t < h <= t_end:
            r, v = sgeo.states_at(tr, h)
            r, v = r[0], v[0]
            if np.isfinite(r[0]) and np.isfinite(v[0]):
                d, ok = self._display_xy(np.array([r, r + v * max(1.0, 1e-3 * self.extent())]))
                dx, dy = d[1] - d[0]
                n = math.hypot(dx, dy)
                ux, uy = (-dy / n, dx / n) if ok.all() and n > 1e-9 else (0.0, 1.0)   # across the path on screen
                self._glyph(f"{DYN}locked", r[None], ((-ux, -uy), (ux, uy)), MARK_PX, color=_tk.TEXT_3, line_width=2)
                self._labels(f"{DYN}locked_lbl", (r + 0.0)[None], ["LOCKED"], _tk.TEXT_3, MARK_FONT)

    def _live_mark_at(self, x: float, y: float) -> Optional[Tuple[float, str]]:
        """U6: (distance px, key) of the ownship manoeuvre's mark drawn nearest the display point (x, y), within
        CLICK_PX; None: none."""
        keys, q = getattr(self, "_live_pts", ([], None))
        if not keys or not self._live_marks_on():
            return None
        d, ok = self._display_xy(q)
        dist = np.where(ok, np.hypot(d[:, 0] - x, d[:, 1] - y), np.inf)
        k = int(np.argmin(dist))
        return (float(dist[k]), keys[k]) if dist[k] < CLICK_PX else None

    def _row_noses(self, rows: np.ndarray, r: np.ndarray, v: np.ndarray) -> np.ndarray:
        """(n, 3) unit nose (body Z, ICRF) of the truth rows at t: their attitude when they fly waypoints, else their
        class's rule (sgeo.NOSE_RULES: inertial or relative velocity, or toward the ship), as the geometry's."""
        tr = self.truth
        out = np.full((len(rows), 3), np.nan)
        if len(tr.att_ids) and len(tr.att_t_s) >= 2:
            col = {oid: j for j, oid in enumerate(tr.att_ids)}
            ks = [(n, col[tr.ids[i]]) for n, i in enumerate(rows) if tr.ids[i] in col]
            if ks:
                ta = tr.att_t_s
                k = int(np.clip(np.searchsorted(ta, self.t, side="right") - 1, 0, len(ta) - 2))
                u = float(np.clip((self.t - ta[k]) / max(ta[k + 1] - ta[k], 1e-12), 0.0, 1.0))
                n_, j_ = np.array(ks).T
                q0, q1 = tr.att_q[k, j_], tr.att_q[k + 1, j_]
                q1 = np.where((np.einsum("ij,ij->i", q0, q1) < 0.0)[:, None], -q1, q1)   # (the short way)
                q = (1.0 - u) * q0 + u * q1
                out[n_] = _quat_z(q / np.linalg.norm(q, axis=1)[:, None])
        for n, i in enumerate(rows):
            if np.isfinite(out[n, 0]):
                continue
            rule = sgeo.NOSE_RULES.get(tr.classes[i], "ship")
            out[n] = v[i] if rule == "inertial" else v[i] - v[0] if rule == "relative" else r[0] - r[i]
        return out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]

    def _draw_shapes(self, rows: np.ndarray, pos: np.ndarray, noses: np.ndarray) -> None:
        """The objects (truth rows) at their size (BODY_SHAPES, user 8 November 2026): cylinders along their nose,
        spheres; at pos (view's km), noses in the view's axes. One mesh per class, its points relative to the
        camera's focal point (an actor matrix in double precision: the GPU's float32 kept near where one zooms in;
        2000 km from the Moon's centre it would be off by about a decimetre)."""
        tr = self.truth
        ok = np.isfinite(pos[:, 0]) & np.isfinite(noses[:, 0])
        origin = np.asarray(self.plotter.camera.GetFocalPoint(), float)
        by: Dict[str, List[int]] = {}
        for n, i in enumerate(rows):
            if ok[n] and tr.classes[i] in BODY_SHAPES:
                by.setdefault(tr.classes[i], []).append(n)
        for cls, ns in by.items():
            kind, length_m, diam_m = BODY_SHAPES[cls]
            unit, tri = _unit_shape(kind)
            ns = np.asarray(ns)
            z = noses[ns]
            a = np.where((np.abs(z[:, 0]) > 0.9)[:, None], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0])
            x = np.cross(z, a)
            x /= np.linalg.norm(x, axis=1)[:, None]
            y = np.cross(z, x)
            local = unit * (1e-3 * np.array([diam_m, diam_m, length_m]))       # km
            pts = (pos[ns] - origin)[:, None, :] + np.einsum("pj,njk->npk", local, np.stack([x, y, z], axis=1))
            pts = pts.reshape(-1, 3)
            rgb = np.repeat(self._row_rgb[rows[ns]], len(unit), axis=0)
            name = f"{DYN}shape_{cls}"
            self._used.add(name)
            e = self._dyn.get(name)
            key = ("shape", len(ns))
            if e is None or e[0] != key:
                if e is not None:
                    self.plotter.remove_actor(e[2], render=False)
                faces = (tri[None] + (len(unit) * np.arange(len(ns)))[:, None, None]).reshape(-1, 3)
                mesh = pv.PolyData(pts, np.c_[np.full(len(faces), 3), faces].ravel())
                mesh.point_data["rgb"] = rgb
                actor = self.plotter.add_mesh(mesh, name=name, scalars="rgb", rgb=True, render=False)
                _near_camera_precision(actor, mesh)
                e = self._dyn[name] = [key, mesh, actor]
            else:
                _set_points(e[1], pts)
                e[1].point_data["rgb"] = rgb
                e[1].Modified()
            from vtkmodules.vtkCommonMath import vtkMatrix4x4
            mat = vtkMatrix4x4()
            for c in range(3):
                mat.SetElement(c, 3, float(origin[c]))
            e[2].SetUserMatrix(mat)
            e[2].SetVisibility(True)

    def _marker_groups(self, pts: np.ndarray, labels: List[str]) -> Tuple[np.ndarray, List[str]]:
        """The events' labels, those of one kind close on screen as one (user, 8 November 2026, as the multitracks:
        "RV_OS#0 appears" ... 15 times one on another -> "15 x RV_OS appears"): linked when their points are within
        MARK_GROUP_PX or their texts would overlap (fast.multitrack_labels); one label at its first member's place."""
        if len(labels) < 2:
            return pts, labels
        same: Dict[tuple, int] = {}                   # one body's events at one place (an RV appearing and starting
        p1, l1 = [], []                               # its PN at once): one label, their kinds joined
        for p_, x in zip(pts, labels):
            oid, kind = x.split(" ", 1) if " " in x else (x, "")
            key = (oid, tuple(np.round(p_, 6)))
            if key in same:
                l1[same[key]] += f", {kind}"
            else:
                same[key] = len(l1)
                p1.append(p_)
                l1.append(x)
        pts, labels = np.array(p1, float).reshape(-1, 3), l1
        if len(labels) < 2:
            return pts, labels
        xy, ok = self._display_xy(pts)
        kinds: Dict[str, int] = {}
        code = np.array([kinds.setdefault(x.split(" ", 1)[1] if " " in x else x, len(kinds)) for x in labels])
        code = np.where(ok, code, -1)
        font = MARK_FONT * self.ui_scale
        bw = BOX_CHAR_W * font * max(len(x) for x in labels)
        bh = BOX_LINE_H * font
        lab = fast.multitrack_labels(np.nan_to_num(xy), code, MARK_GROUP_PX, float(bw), float(bh),
                                     np.zeros(len(labels), np.bool_))
        q, texts, done = [], [], set()
        for k, x in enumerate(labels):
            if lab[k] < 0:
                q.append(pts[k])
                texts.append(x)
            elif lab[k] not in done:
                done.add(lab[k])
                mem = np.flatnonzero(lab == lab[k])
                ids = [labels[j].split(" ", 1)[0] for j in mem]
                kind = x.split(" ", 1)[1] if " " in x else x
                groups = list(dict.fromkeys(i.rsplit("#", 1)[0] for i in ids))
                if len(groups) == 1:
                    texts.append(f"{len(mem)} x {groups[0]} {kind}")
                else:
                    names = ", ".join(groups[:3]) + (", ..." if len(groups) > 3 else "")
                    texts.append(f"{len(mem)} x {kind} ({names})")
                q.append(pts[mem[0]])
        return np.array(q, float).reshape(-1, 3), texts

    def _path_groups(self, rows: np.ndarray, clusters: List[dict]) -> Tuple[List[np.ndarray], np.ndarray]:
        """The rows as the paths draw them: each lone row, then each multitrack (its members, one path), with their
        colours."""
        lone = np.ones(len(rows), bool)
        for c in clusters:
            lone[c["k"]] = False
        groups = [np.array([i]) for i in rows[lone]] + [rows[c["k"]] for c in clusters]
        return groups, self._row_rgb[[g[0] for g in groups]].reshape(-1, 3)

    def _frame_clusters(self, rows: np.ndarray, pts: np.ndarray) -> List[dict]:
        return self._multitracks(rows, pts) if self._grouping() else []

    def _grouping(self) -> bool:
        """The multitracks formed: the symbols shown and the grouping on."""
        return self.cb_symbols.isChecked() and self.cb_grouping.isChecked()

    def _draw_bodies(self, rows: np.ndarray, pts: np.ndarray, r: np.ndarray, v: np.ndarray, dot_px: int,
                     clusters: Optional[List[dict]] = None) -> None:
        """The truth rows drawn at pts (the view's places): their symbols (or dots) and data boxes; with the
        symbols, the multitracks (user, 29 October 2026): one symbol, one box and their number for each group of
        objects of one identity and class within MULTITRACK_PX of one another on screen."""
        rows, pts = np.asarray(rows, int), np.asarray(pts, float)
        symbols = self.cb_symbols.isChecked()
        if clusters is None:
            clusters = self._frame_clusters(rows, pts)
        self._mt_input = (rows, pts) if self._grouping() else None
        self._mt_sig = self._mt_signature(rows, clusters)
        lone = np.ones(len(rows), bool)
        for c in clusters:
            lone[c["k"]] = False
        tr = self.truth
        self._mt_of = {tr.ids[rows[k]]: c["q"] for c in clusters for k in c["k"]}
        self._mt_click = {MT_SEL + "|".join(tr.ids[rows[k]] for k in c["k"]): c["q"] for c in clusters}
        cq = np.array([c["q"] for c in clusters]).reshape(-1, 3)
        if symbols:
            self._symbols(np.r_[pts[lone], cq], [self._row_symbol(i) for i in rows[lone]] +
                          [symbol_path(c["ident"], c["cls"], multi=True) for c in clusters])
            self._mt_counts(clusters)
        else:
            self._poly(f"{DYN}pts", pts, rgb=self._row_rgb[rows], point_size=dot_px, render_points_as_spheres=True)
        if self.cb_object_labels.isChecked():
            key = (rows[lone].tobytes(), self._mt_sig, self.tg_object_full.isChecked())
            last = getattr(self, "_box_last", None)
            now = time.perf_counter()
            if self._playing and last is not None and last[0] == key and now - last[1] < BOX_TEXT_S:
                texts = last[2]                       # (their places follow at every frame)
            else:
                texts = self._box_texts(rows[lone], r, v) + [self._mt_box(c, rows, r, v) for c in clusters]
                self._box_last = (key, now, texts)
            own = np.r_[rows[lone] == 0, np.zeros(len(cq), bool)]   # (no data box for OWNSHIP: user, 15 Dec 2026)
            self._databox(f"{DYN}labels", np.r_[pts[lone], cq][~own], [x for x, o in zip(texts, own) if not o])

    def _display_xy(self, pts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Display pixels (n, 2) of world points (n, 3), and which lie in front of the camera."""
        ren = self.plotter.renderer
        w, h = self.plotter.ren_win.GetSize()
        m4 = ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(ren.GetTiledAspectRatio(), -1.0, 1.0)
        mm = np.array([[m4.GetElement(i, j) for j in range(4)] for i in range(4)])
        p = np.c_[np.asarray(pts, float), np.ones(len(pts))] @ mm.T
        ok = p[:, 3] > 1e-12
        wq = np.where(ok, p[:, 3], 1.0)
        return np.c_[(p[:, 0] / wq + 1.0) * 0.5 * w, (p[:, 1] / wq + 1.0) * 0.5 * h], ok

    def _mt_box_px(self, rows: np.ndarray) -> Tuple[float, float]:
        """px: the (width, height) of a lone object's data box, the widest of rows' names (0, 0: no data boxes), the
        multitracks' second link (user, 8 November 2026: boxes of objects too close overlapped, a multitrack instead)."""
        if not self.cb_object_labels.isChecked() or not len(rows):
            return 0.0, 0.0
        full = self.tg_object_full.isChecked()
        name = max(len(self.truth.ids[i]) for i in rows)
        chars, lines = (max(name, 28), 7) if full else (max(name, 23), 3)   # (_box_texts: its longest line, its lines)
        font = DATA_FONT * self.ui_scale
        return BOX_CHAR_W * font * chars, BOX_LINE_H * font * lines

    def _multitracks(self, rows: np.ndarray, pts: np.ndarray) -> List[dict]:
        """The groups (two or more) of objects of one identity and class linked on screen by distances under
        MULTITRACK_PX x the UI size, except an object the view shows less than MULTITRACK_OFF_KM high at its own depth
        (zoomed in on it; judged at the focal point before, user 8 November 2026: the far objects behind a ship viewed
        close stayed apart), or whose data boxes would overlap beside their symbols, whatever the zoom (user,
        8 November 2026: their boxes piled up; zoomed in on them, they part on screen and split) (one to the next: a
        chain is one group); OWNSHIP never: k (indices into rows), q (their mean place), ident, cls."""
        if len(rows) < 2:
            return []
        xy, ok = self._display_xy(pts)
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (np.asarray(pts, float) - np.asarray(cam.GetPosition())) @ fwd
        near = 2.0 * depth * math.tan(math.radians(0.5 * cam.GetViewAngle())) < MULTITRACK_OFF_KM
        tr = self.truth
        lim = MULTITRACK_PX * self.ui_scale
        bw, bh = self._mt_box_px(rows[rows > 0])
        if fast.USE_NUMBA:
            c = self._mt_codes
            if c[0] is not self.truth or len(c[1]) != len(tr.ids) or c[2] != self._row_ident:
                names: Dict[Tuple[str, str], int] = {}
                code = np.array([names.setdefault((self._row_ident[i], tr.classes[i]), len(names)) for i in range(len(tr.ids))])
                c = self._mt_codes = (self.truth, code, list(self._row_ident))
            code = np.where(ok & (rows > 0), c[1][rows], -1)
            labels = fast.multitrack_labels(np.nan_to_num(xy), code, float(lim), float(bw), float(bh), near)
            keep = np.flatnonzero(labels >= 0)
            keep = keep[np.argsort(labels[keep], kind="stable")]
            groups = np.split(keep, np.flatnonzero(np.diff(labels[keep])) + 1) if len(keep) else []
            return [dict(k=mem, q=pts[mem].mean(axis=0), ident=self._row_ident[rows[mem[0]]], cls=tr.classes[rows[mem[0]]])
                    for mem in groups]
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        keys: Dict[Tuple[str, str], List[int]] = {}
        for k, i in enumerate(rows):
            if i > 0 and ok[k]:
                keys.setdefault((self._row_ident[i], tr.classes[i]), []).append(k)
        out = []
        for (ident, cls), ks in keys.items():
            if len(ks) < 2:
                continue
            ks = np.array(ks)
            pairs = cKDTree(xy[ks]).query_pairs(lim, output_type="ndarray").reshape(-1, 2)
            pairs = pairs[~near[ks][pairs].any(axis=1)]
            if bw > 0.0 and bh > 0.0:                 # boxes that would overlap (Chebyshev on the box's axes)
                box = cKDTree(xy[ks] / [bw, bh]).query_pairs(1.0 - 1e-9, p=np.inf, output_type="ndarray").reshape(-1, 2)
                pairs = np.r_[pairs, box]
            if not len(pairs):
                continue
            g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(ks), len(ks)))
            n, lab = connected_components(g, directed=False)
            for c in range(n):
                mem = ks[lab == c]
                if len(mem) >= 2:
                    out.append(dict(k=mem, q=pts[mem].mean(axis=0), ident=ident, cls=cls))
        return out

    @staticmethod
    def _mt_signature(rows: np.ndarray, clusters: List[dict]) -> tuple:
        return tuple(sorted(tuple(sorted(int(rows[k]) for k in c["k"])) for c in clusters))

    def _mt_below(self, q: np.ndarray) -> np.ndarray:
        """Under each multitrack's symbol (its number), at the UI size."""
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= max(float(np.linalg.norm(up)), 1e-12)
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        wpp = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px
        depth = np.maximum((q - np.asarray(cam.GetPosition())) @ fwd, 1e-12)[:, None]
        return q - depth * wpp * (0.5 * SYMBOL_PX * self.ui_scale + MT_COUNT_GAP_PX) * up

    def _mt_counts(self, clusters: List[dict]) -> None:
        """The number of objects under each multitrack's symbol, in its frame's colour (one label set per
        identity); kept there by the camera changes (_place_symbols)."""
        self._mt_lbl = {}
        by: Dict[str, List[dict]] = {}
        for c in clusters:
            by.setdefault(c["ident"], []).append(c)
        for ident, cs in by.items():
            name = f"{DYN}mt_n_{ident}"
            q = np.array([c["q"] for c in cs])
            new = name not in self._lab
            self._labels(name, self._mt_below(q), [str(len(c["k"])) for c in cs],
                         IDENTITY_COLORS.get(ident, TEXT_COLOR), DATA_FONT)
            if new:
                tp = self._lab[name].mapper.GetLabelTextProperty()
                tp.SetJustificationToCentered()
                tp.SetVerticalJustificationToTop()
                tp.BoldOn()
            self._mt_lbl[name] = q

    def _mt_box(self, c: dict, rows: np.ndarray, r: np.ndarray, v: np.ndarray) -> str:
        """A multitrack's data box: its number and class, its members' mean range and closing speed to OWNSHIP, and
        the closest approach of the member passing nearest (user, 30 October 2026: CPA and dCPA, as a lone object's)."""
        i = rows[c["k"]]
        r, v = self._live_rv(r, v)                    # (the node's body on its live path)
        rel, vrel = r[i] - r[0], v[i] - v[0]
        rng = np.linalg.norm(rel, axis=1)
        close = -1e3 * np.einsum("ij,ij->i", rel, vrel) / np.maximum(rng, 1e-12)
        lines = [f"{len(i)} x {c['cls']}", f"range {_dist_text(float(rng.mean()))}",
                 f"closing speed {float(close.mean()):+.0f} m/s"]
        if not self.tg_object_full.isChecked():
            return "\n".join(lines)
        t_c, d_c, reached = self._cpa_now()
        dc = d_c[i - 1]
        if np.isfinite(dc).any():
            m = int(i[np.nanargmin(dc)]) - 1
            lines += self._cpa_box(t_c[m], d_c[m], reached[m])
        return "\n".join(lines)

    def _cpa_box(self, tc: float, dc: float, ok: bool) -> List[str]:
        """The CPA and dCPA lines of a data box (none without a future record)."""
        if not np.isfinite(tc):
            return []
        if not ok:                                    # still closing at the run's end
            return [f"closest approach in > {tc - self.t:.0f} s", f"closest distance < {_dist_text(dc)}"]
        return ["closest approach: receding" if tc <= self.t + 1e-6 else f"closest approach in {tc - self.t:.1f} s",
                f"closest distance {_dist_text(dc)}"]

    def reload_symbols(self) -> None:
        """Tools > Symbol set (user, 15 December 2026): the symbols' actors taken away (their textures are the former
        set's), then the frame drawn again with the set in use."""
        for name in [n for n in self._dyn if n.startswith(f"{DYN}sym_")]:
            self.plotter.remove_actor(self._dyn.pop(name)[2], render=False)
        getattr(self, "_sym_pts", {}).clear()
        self._draw_frame()
        self.plotter.render()

    def _symbols(self, pts: np.ndarray, paths: List[Optional[str]], tag: str = "") -> None:
        """The objects' symbols: square billboards facing the camera, SYMBOL_PX on screen, one textured mesh per
        symbol (all its objects at once: 1000+ objects); a row without a symbol file falls back on a white dot. Their
        centres are kept (_sym_pts) so that a camera change resizes and turns them (_place_symbols)."""
        pts = np.asarray(pts, float)
        groups: Dict[str, List[int]] = {}
        missing = []
        for n, path in enumerate(paths):
            (groups.setdefault(path, []) if path else missing).append(n)
        self._sym_pts = getattr(self, "_sym_pts", {})
        for path, rows in groups.items():
            q = pts[rows]
            corners = self._sym_corners(q)
            name = f"{DYN}sym_{tag}{os.path.basename(path)}"      # (tag: another family of symbols in the same frame)
            self._used.add(name)
            self._sym_pts[name] = q
            e = self._dyn.get(name)
            if e is not None and e[0] == len(rows):
                e[1].points = corners
                e[1].Modified()
                e[2].SetVisibility(True)
                continue
            if e is not None:
                self.plotter.remove_actor(e[2], render=False)
            n = len(rows)
            faces = np.hstack([np.full((n, 1), 4), (4 * np.arange(n))[:, None] + np.arange(4)]).ravel()
            mesh = pv.PolyData(corners, faces=faces)
            mesh.active_texture_coordinates = np.tile([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], (n, 1))
            actor = self.plotter.add_mesh(mesh, texture=_symbol_texture(path), lighting=False, name=name,
                                          render=False)
            _near_camera_precision(actor, mesh)       # (a few mm across at hundreds of km, user 8 November 2026)
            self._dyn[name] = [n, mesh, actor]
        if missing:
            self._poly(f"{DYN}pts", pts[missing], color="#ffffff", point_size=8, render_points_as_spheres=True)

    def _sym_corners(self, q: np.ndarray, px: float = SYMBOL_PX) -> np.ndarray:
        """The four corners of each symbol centred on q, facing the camera, px (SYMBOL_PX) x the UI size on
        screen; range projection "full": kept in front of the bodies, the copies stand for the objects."""
        if self._full_projection():
            q = self._in_front(q)
        px = px * self.ui_scale
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= np.linalg.norm(up)
        right = np.cross(fwd, up)
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        k = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px * 0.5 * px
        # each symbol drawn nearer the camera along its line of sight by the ship model's radius (same place on
        # screen): OWNSHIP's stays over its model up close (user, 30 October 2026)
        rel = np.asarray(q, float) - pos
        dist = np.linalg.norm(rel, axis=1)
        pull = np.minimum(getattr(self, "_model_r_km", 0.0), 0.9 * dist)
        q = q - (pull / np.maximum(dist, 1e-300))[:, None] * rel
        return v3.billboard(self.plotter, q, px)        # (shared: ui/common/view3d.py)

    def _place_symbols(self) -> None:
        """After a camera change: every shown symbol (and the selection's square) resized and turned toward the
        camera."""
        for name, q in getattr(self, "_sym_pts", {}).items():
            e = self._dyn.get(name)
            if e is not None and e[2].GetVisibility() and e[0] == len(q):
                e[1].points = self._sym_corners(q)
                e[1].Modified()
        self._place_boxes()                           # the data boxes around their symbols
        for name, q in getattr(self, "_mt_lbl", {}).items():     # the multitracks' numbers under their symbols
            lab = self._lab.get(name)
            if lab is not None and lab.actor.GetVisibility() and len(q) == len(lab._last):
                lab.set(self._mt_below(q), lab._last)
        for name, (pts, shape, px) in self._glyphs.items():
            e = self._dyn.get(name)
            if e is not None and e[2].GetVisibility() and e[0][0] == len(pts) * len(shape):
                e[1].points = self._glyph_pts(pts, shape, px)
                e[1].Modified()
        e = self._dyn.get(f"{DYN}select")
        q = getattr(self, "_sel_pt", None)
        if e is not None and q is not None and e[2].GetVisibility() and e[0][0] == 4 * len(q):
            e[1].points = self._sym_corners(q, SELECT_PX)
            e[1].Modified()

    def _screen_len(self, a: np.ndarray) -> np.ndarray:
        """Length (scene units) at the points a (n, 3) that TRIAD_FRAC of the camera distance stands for at the
        focal point: the same length on screen wherever the point is, whatever the zoom."""
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        depth = (np.asarray(a, float) - np.asarray(cam.GetPosition())) @ fwd
        return TRIAD_FRAC * np.maximum(depth, 1e-9 * cam.GetDistance())

    def _scaled(self, name: str, a: np.ndarray, dirs: np.ndarray, **style) -> None:
        """Segments from the points a (n, 3) along the unit directions dirs (n, 3) (axes, noses) of a constant
        length on screen, kept so by every camera change (_place_scaled, user 29 October 2026: the axes follow
        the zoom)."""
        a, dirs = np.asarray(a, float), np.asarray(dirs, float)
        self._scaled_segs = getattr(self, "_scaled_segs", {})
        self._scaled_segs[name] = (a, dirs)
        self._poly(name, np.r_[a, a + self._screen_len(a)[:, None] * dirs], lines=_pairs(len(a)), **style)

    def _place_scaled(self) -> None:
        """After a camera change: the axes and noses (_scaled) and the 1:1 ship axes' labels at their length."""
        for name, (a, dirs) in getattr(self, "_scaled_segs", {}).items():
            e = self._dyn.get(name)
            if e is not None and e[2].GetVisibility() and e[0][0] == 2 * len(a):
                e[1].points = np.r_[a, a + self._screen_len(a)[:, None] * dirs]
                e[1].Modified()
        lab = self._lab.get(f"{DYN}ship_axes_lbl")
        if lab is not None and lab.actor.GetVisibility() and not self._global():
            lab.set(1.05 * self._screen_len(np.zeros((1, 3)))[:, None] * getattr(self, "_axes_dirs", np.eye(3)),
                    ["X", "Y", "Z (nose)"])

    def _draw_selection(self) -> None:
        """A square around the selected body where the view draws it (an object or OWNSHIP; none for the Earth, the
        Moon, the Sun), SELECT_PX on screen, kept facing the camera (_place_symbols)."""
        sel, q = self.selected, None
        if self.read_only:                                # (mission preparation: OWNSHIP selected for its Info alone,
            sel = None                                    # no square around it; user, 11 November 2026)
        if sel and sel.startswith(MT_SEL):                # a multitrack: its first member's
            sel = sel[len(MT_SEL):].split("|")[0]
        if sel and sel.startswith(TRACKS_SEL):            # several tracks (box selection): a square around each,
            pts = getattr(self, "_track_pts", {})         # one around a multitrack holding some of them (B4)
            qs, done = [], set()
            for key in selected_tracks(sel):
                if key not in pts:
                    continue
                c = next((n for n, (_q, ks) in enumerate(getattr(self, "_trk_clusters", [])) if key in ks), None)
                if c is None:
                    qs.append(pts[key])
                elif c not in done:
                    done.add(c)
                    qs.append(self._trk_clusters[c][0])
            q = np.array(qs, float).reshape(-1, 3) if qs else None
        elif sel and sel.startswith(TRACK_SEL):           # a radar track: where it is drawn (none once gone)
            q = getattr(self, "_track_pts", {}).get(sel)
        elif sel and sel.startswith(LINK_SEL):            # a data-link object: where it is drawn (UL-INFO)
            q = getattr(self, "_link_pts", {}).get(sel)
        elif sel and sel in getattr(self, "_mt_of", {}):    # absorbed in a multitrack: around it (user)
            q = np.asarray(self._mt_of[sel], float)
        elif sel and not sel.startswith(BODY_SEL):
            if self._global():
                r = getattr(self, "_frame_r", None)
                i = 0 if sel == OWNSHIP else (self.truth.row(sel) if sel in self.truth.ids else None)
                if r is not None and i is not None and np.isfinite(r[i, 0]):
                    q = np.asarray(r[i], float)
            else:
                q = np.zeros(3) if sel == OWNSHIP else getattr(self, "_screen_pts", {}).get(sel)
        self._sel_pt = None if q is None else np.asarray(q, float).reshape(-1, 3)
        if q is not None:
            n = len(self._sel_pt)
            lines = np.hstack([np.full((n, 1), 5), 4 * np.arange(n)[:, None] + np.array([0, 1, 2, 3, 0])]).ravel()
            self._poly(f"{DYN}select", self._sym_corners(self._sel_pt, SELECT_PX), lines=lines, color=SELECT_COLOR,
                       line_width=2)

    def select(self, oid: Optional[str]) -> None:
        """Select a body (an object's id, OWNSHIP, None: none) as a click on it in the view would: the square
        around it and its Info (the scenario tool's tree, user 29 October 2026)."""
        self.selected = oid or None
        self.custom_info = None
        self._draw_frame()

    def _labels(self, name: str, pts: np.ndarray, texts: List[str], color: str, size: int = 15,
                box: bool = False) -> None:
        self._used.add(name)
        lab = self._lab.get(name)
        if lab is None:
            lab = self._lab[name] = _Labels(self.plotter, color, size, box)
        lab.set(np.asarray(pts, float), texts)

    def _box_anchor(self, q: np.ndarray) -> np.ndarray:
        """The top-left corner of each body's data box: right of its selection square (BOX_GAP of a symbol apart,
        user 30 October 2026: right of the symbol, the square covered it when the body was selected), level with the
        symbol's top, at the UI size; the box never covers the symbol nor its square."""
        cam = self.plotter.camera
        fwd = np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= np.linalg.norm(up)
        right = np.cross(fwd, up)
        h_px = max(self.plotter.ren_win.GetSize()[1], 1)
        k = math.tan(math.radians(0.5 * cam.GetViewAngle())) / h_px * SYMBOL_PX * self.ui_scale
        half = np.maximum((q - np.asarray(cam.GetPosition())) @ fwd, 1e-12)[:, None] * k   # half a symbol, world
        side = max(1.0, SELECT_PX / SYMBOL_PX) + 2.0 * BOX_GAP          # (in half symbols)
        return q + side * half * right + half * up

    def _box_obstacles(self, xy: np.ndarray, half: float) -> list:
        """Display rectangles (x0, y0, x1, y1) no box may cover: the symbols at xy, the manoeuvre node, the texts of the
        event marks."""
        out = [np.c_[xy - half, xy + half]]
        glyph = self.node._glyph
        if glyph is not None:
            c, ok = self._display_xy(np.asarray(glyph[0], float)[None])
            if ok[0]:
                out.append(np.c_[c - NODE_BOX_PX * self.ui_scale, c + NODE_BOX_PX * self.ui_scale])
        lab = self._lab.get(f"{DYN}markers_lbl")
        if lab is not None and lab.actor.GetVisibility() and len(lab._last):
            c, ok = self._display_xy(lab._pts)
            sz = self._box_size(lab._last)
            out.append(np.c_[c, c + sz][ok])
        return out

    def _box_size(self, texts: List[str]) -> np.ndarray:
        """px: the estimated (width, height) on screen of each text of the data boxes' font."""
        font = DATA_FONT * self.ui_scale
        rows = [t.split("\n") for t in texts]
        return np.array([[BOX_CHAR_W * font * max(map(len, r)), BOX_LINE_H * font * len(r)] for r in rows]).reshape(-1, 2)

    def _place_boxes(self) -> None:
        """The data boxes around their symbols without overlapping (user, 1 November 2026): each takes the first free
        place among eight around its symbol, on BOX_RINGS rings, in the window; beside the symbol when that is free, else
        the place it had (no jumps from one frame to the next). A box moved past the first ring gets a leader line.
        Beyond BOX_MAX_PLACED boxes, each beside its symbol."""
        items = []
        for name, q in self._box_pts.items():
            lab = self._lab.get(name)
            if lab is not None and lab.actor.GetVisibility() and len(q) == len(lab._last):
                items += [(name, n, q[n], lab._last[n]) for n in range(len(q))]
        lines: List[np.ndarray] = []
        if len(items) > BOX_MAX_PLACED or not items:
            for name in {it[0] for it in items}:
                self._lab[name].set(self._box_anchor(self._box_pts[name]), self._lab[name]._last)
            self._poly(f"{DYN}box_leaders", np.zeros((0, 3)))
            return
        qs = np.array([it[2] for it in items])
        xy, front = self._display_xy(qs)
        sizes = self._box_size([it[3] for it in items])
        half = 0.5 * SYMBOL_PX * self.ui_scale
        side = half * (max(1.0, SELECT_PX / SYMBOL_PX) + 2.0 * BOX_GAP)
        w, h = self.plotter.ren_win.GetSize()
        taken = np.concatenate(self._box_obstacles(xy[front], half) + [np.zeros((len(items), 4))])
        n_taken = len(taken) - len(items)
        cam = self.plotter.camera
        pos, fwd = np.asarray(cam.GetPosition()), np.asarray(cam.GetDirectionOfProjection())
        up = np.asarray(cam.GetViewUp(), float)
        up = up - (up @ fwd) * fwd
        up /= np.linalg.norm(up)
        right = np.cross(fwd, up)
        wpp = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(h, 1)  # world size of a pixel at depth 1
        anchors = {name: self._box_anchor(self._box_pts[name]) for name in {it[0] for it in items}}
        last = self._box_slots
        self._box_slots = {}

        def free(x: float, y: float, bw: float, bh: float, pad: float, n: int) -> bool:
            if x < 0.0 or y - bh < 0.0 or x + bw > w or y > h:
                return False
            t = taken[:n]
            return not np.any((x < t[:, 2] + pad) & (x + bw > t[:, 0] - pad) & (y - bh < t[:, 3] + pad) & (y > t[:, 1] - pad))

        for k, (name, n, q, text) in enumerate(items):
            if not front[k]:
                continue
            bw, bh = sizes[k]
            places = [(side * r * dx - (bw if dx < 0 else 0.5 * bw if dx == 0 else 0.0),
                       (half if r == 1 and dy == 0 else side * r * dy) + (bh if dy > 0 else 0.5 * bh if dy == 0 and r > 1 else 0.0))
                      for r in range(1, BOX_RINGS + 1) for dx, dy in BOX_PLACES]
            key = (name, text.split("\n", 1)[0])
            was = last.get(key)
            tries = [(0, BOX_RETURN_PX)] + ([(was, 0.0)] if was is not None else [])
            tries += [(c, BOX_PAD_PX) for c in range(len(places))]
            slot = next((c for c, pad in tries if free(xy[k, 0] + places[c][0], xy[k, 1] + places[c][1], bw, bh, pad,
                                                       n_taken + k)), was or 0)
            self._box_slots[key] = slot
            x, y = xy[k, 0] + places[slot][0], xy[k, 1] + places[slot][1]
            taken[n_taken + k] = (x, y - bh, x + bw, y)
            scale = max(float((q - pos) @ fwd), 1e-12) * wpp
            anchors[name][n] = q + places[slot][0] * scale * right + places[slot][1] * scale * up
            if slot >= len(BOX_PLACES):
                lines.append(np.array([q, anchors[name][n]]))
        for name, a in anchors.items():
            self._lab[name].set(a, self._lab[name]._last)
        pts = np.array(lines).reshape(-1, 3)
        self._poly(f"{DYN}box_leaders", np.r_[pts[0::2], pts[1::2]], lines=_pairs(len(lines)) if lines else None,
                   color=MUTED_COLOR, line_width=1)

    def _databox(self, name: str, pts: np.ndarray, texts: List[str]) -> None:
        """The bodies' data boxes (user, 29 October 2026), beside their symbols, kept there by the camera changes
        (_place_symbols)."""
        pts = np.asarray(pts, float)
        self._box_pts[name] = pts
        self._labels(name, self._box_anchor(pts), texts, TEXT_COLOR, DATA_FONT, box=True)

    def _el_az(self, k: int) -> Tuple[np.ndarray, np.ndarray]:
        """The el / az (deg) of the radar in the bodies' frames at the record k, all objects (NaN: none; a journal
        written before them: none for all)."""
        g = self.g
        if g.aspect_el_deg is None or g.aspect_az_deg is None:
            nan = np.full(len(g.ids), np.nan)
            return nan, nan
        return g.aspect_el_deg[k], g.aspect_az_deg[k]

    def _box_texts(self, rows: np.ndarray, r: np.ndarray, v: np.ndarray) -> List[str]:
        """The data box of each truth row (0: OWNSHIP): its name, altitude and orbital speed; for an object also its
        range, closing speed, time to and range of its closest approach to OWNSHIP (_cpa_all), its radar cross sections
        S and Ku (dBsm, m2) and aspect (el / az, else the angle off the nose) at the record nearest t (user, 6 December 2026). Partial: the name, and
        for an object its range and closing speed."""
        tr = self.truth
        r, v = self._live_rv(r, v)                    # (the node's body on its live path)
        alt = np.linalg.norm(r[rows], axis=1) - tr.body.radius_km
        spd = np.linalg.norm(v[rows], axis=1)
        rel, vrel = r[rows] - r[0], v[rows] - v[0]
        rng = np.linalg.norm(rel, axis=1)
        close = -1e3 * np.einsum("ij,ij->i", rel, vrel) / np.maximum(rng, 1e-12)        # m/s, > 0 closing
        t_c, d_c, reached = self._cpa_now()
        full = self.tg_object_full.isChecked()
        if full and len(rows):                        # the record nearest t (geometry column j = truth row j + 1)
            k = self._k()
            asp, rcs_s, rcs_ku = self.g.aspect_deg[k], self.g.rcs_s_dbsm[k], self.g.rcs_ku_dbsm[k]
            el, az = self._el_az(k)
        out = []
        for n, i in enumerate(rows):
            lines = [self.own_name() if i == 0 else tr.ids[i]]
            if full:
                lines += [f"altitude {alt[n]:.1f} km", f"speed {spd[n]:.3f} km/s"]
            if i:
                lines += [f"range {_dist_text(rng[n])}", f"closing speed {close[n]:+.0f} m/s"]
            if i and full:
                lines += self._cpa_box(t_c[i - 1], d_c[i - 1], reached[i - 1])
                lines += [_rcs_text("S", rcs_s[i - 1]), _rcs_text("Ku", rcs_ku[i - 1]),
                          "aspect " + _aspect_text(asp[i - 1], el[i - 1], az[i - 1])]
            out.append("\n".join(lines))
        return out

    def _cpa_all(self):
        """The closest approach to OWNSHIP of every object (geometry column j = truth row j + 1) from t on, all at
        once (the data boxes, 1000+ objects): (time s, range km, reached in the run) arrays, NaN without a future
        record. The record of the smallest future range, refined by the relative motion at that record (straight
        line, within its two neighbours); cached per record index of t."""
        g, tr = self.g, self.truth
        k0 = int(np.searchsorted(g.t_s, self.t - 1e-9))
        c = getattr(self, "_cpa_all_cache", None)
        if c is not None and c[0] is g and c[1] == k0:
            t_c, d_c, reached = c[2]
        else:
            n = g.range_km.shape[1]
            t_c, d_c, reached = np.full(n, np.nan), np.full(n, np.nan), np.ones(n, bool)
            rr = g.range_km[k0:]
            if len(rr):
                ok = np.isfinite(rr)
                has = ok.any(axis=0)
                ia = k0 + np.argmin(np.where(ok, rr, np.inf), axis=0)
                kt = np.clip(np.searchsorted(tr.t_s, g.t_s[ia] - 1e-9), 0, len(tr.t_s) - 1)
                rows = np.arange(n) + 1
                rel = tr.r_km[kt, rows] - tr.r_km[kt, 0]
                vrel = tr.v_kms[kt, rows] - tr.v_kms[kt, 0]
                dt = -np.einsum("ij,ij->i", rel, vrel) / np.maximum(np.einsum("ij,ij->i", vrel, vrel), 1e-30)
                last = len(g.t_s) - 1
                lo = g.t_s[np.maximum(ia - 1, 0)] - g.t_s[ia]
                hi = g.t_s[np.minimum(ia + 1, last)] - g.t_s[ia]
                dt = np.clip(np.nan_to_num(dt), lo, hi)
                t_c = np.where(has, g.t_s[ia] + dt, np.nan)
                d_c = np.where(has, np.linalg.norm(rel + vrel * dt[:, None], axis=1), np.nan)
                rate = np.nan_to_num(g.range_rate_mps[ia, np.arange(n)], nan=1.0)
                reached = ~((ia == last) & (rate < 0))
            self._cpa_all_cache = (g, k0, (t_c, d_c, reached))
        return np.where(np.isfinite(t_c), np.maximum(t_c, self.t), np.nan), d_c, reached

    # ------------------------------------------------------------------ live values while a manoeuvre is edited
    def _live_track(self) -> Optional[Tuple[int, np.ndarray, np.ndarray, dict]]:
        """While the run shown is behind the manoeuvres' changes (user, 8 November 2026: the boxes follow the node as
        it is pulled, not the full propagation that comes after): the node's body row, its path on the truth's
        records with the node's real-time preview from its start on (km, km/s), and that preview. None otherwise."""
        if (self.truth is None or self.node.edits == getattr(self, "_run_edits", self.node.edits)
                or not self.node.replaces_path):          # (RTT-5a2: a live draft leaves the truth's values shown)
            return None
        i = self.node.row()
        c = self.node._preview() if i is not None else None
        if c is None:
            return None
        tr = self.truth
        r, v = tr.r_km[:, i].copy(), tr.v_kms[:, i].copy()
        late = tr.t_s >= c["t0"]
        for a in range(3):
            r[late, a] = np.interp(tr.t_s[late], c["ts"], c["r"][:, a])
            v[late, a] = np.interp(tr.t_s[late], c["ts"], c["v"][:, a])
        return i, r, v, c

    def _live_rv(self, r: np.ndarray, v: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The states at t (rows: truth rows) with the node's body on its live path (a manoeuvre before t)."""
        lt = self._live_track()
        if lt is None or self.t < lt[3]["t0"]:
            return r, v
        i, _r, _v, c = lt
        r, v = r.copy(), v.copy()
        r[i] = [np.interp(self.t, c["ts"], c["r"][:, a]) for a in range(3)]
        v[i] = [np.interp(self.t, c["ts"], c["v"][:, a]) for a in range(3)]
        return r, v

    def _cpa_now(self):
        """_cpa_all, the closest approaches on the live path while a manoeuvre is edited: the node's body's, every
        object's when it is OWNSHIP's (the same straight-line refinement about the nearest record); cached per
        preview and t."""
        t_c, d_c, reached = self._cpa_all()
        lt = self._live_track()
        if lt is None:
            return t_c, d_c, reached
        i, r_i, v_i, c = lt
        key = self._live_cache
        if key is not None and key[0] is c and key[1] == self.t and key[2] is self.g:
            return key[3]
        tr = self.truth
        rows = np.arange(1, len(tr.ids)) if i == 0 else np.array([i])
        k0 = int(np.searchsorted(tr.t_s, self.t - 1e-9))
        ts = tr.t_s[k0:]
        t_c, d_c, reached = t_c.copy(), d_c.copy(), reached.copy()
        if len(ts):
            r0 = (r_i if i == 0 else tr.r_km[:, 0])[k0:]
            v0 = (v_i if i == 0 else tr.v_kms[:, 0])[k0:]
            last = len(ts) - 1
            for s in range(0, len(rows), CPA_LIVE_CHUNK):
                rr = rows[s:s + CPA_LIVE_CHUNK]
                ro, vo = tr.r_km[k0:, rr], tr.v_kms[k0:, rr]
                if i != 0:
                    ro, vo = r_i[k0:, None], v_i[k0:, None]
                rel, vrel = ro - r0[:, None], vo - v0[:, None]
                rng = np.linalg.norm(rel, axis=2)
                ok = np.isfinite(rng)
                has = ok.any(axis=0)
                ia = np.argmin(np.where(ok, rng, np.inf), axis=0)
                cols = np.arange(len(rr))
                rel_a, vrel_a = rel[ia, cols], vrel[ia, cols]
                dt = -np.einsum("ij,ij->i", rel_a, vrel_a) / np.maximum(np.einsum("ij,ij->i", vrel_a, vrel_a), 1e-30)
                dt = np.clip(np.nan_to_num(dt), ts[np.maximum(ia - 1, 0)] - ts[ia], ts[np.minimum(ia + 1, last)] - ts[ia])
                j = rr - 1
                t_c[j] = np.where(has, np.maximum(ts[ia] + dt, self.t), np.nan)
                d_c[j] = np.where(has, np.linalg.norm(rel_a + vrel_a * dt[:, None], axis=1), np.nan)
                reached[j] = ~((ia == last) & (np.einsum("ij,ij->i", rel_a, vrel_a) < 0))   # still closing at the end
        self._live_cache = (c, self.t, self.g, (t_c, d_c, reached))
        return t_c, d_c, reached

    def _draw_di(self) -> None:
        """INT DOM (user, 15 December 2026): the domain of interest, a sphere of cms.threat.di_radius_km (the mission
        option, else the default) on the ship's centre of gravity, very light grey, unlit."""
        if not self.cb_di.isChecked() or self.truth is None:
            return
        from cms import threat as th
        if getattr(self, "_di_unit", None) is None:
            s = pv.Sphere(radius=1.0, theta_resolution=96, phi_resolution=48)
            self._di_unit = (np.asarray(s.points, float), np.asarray(s.faces, np.int64))
        if self._global():
            r, _v = sgeo.states_at(self.truth, self.t)
            c = r[0]
        else:
            c = np.zeros(3)                                # (the ship and orbital views: on the centre of gravity)
        if not np.all(np.isfinite(c)):
            return
        pts, faces = self._di_unit
        self._surface("di_sphere", pts * th.di_radius_km(self.mission) + c, faces, color=DI_COLOR,
                      opacity=DI_OPACITY, lighting=False)

    def _hide_unused(self) -> None:
        for name, e in self._dyn.items():
            if name not in self._used:
                e[2].SetVisibility(False)
        for name, lab in self._lab.items():
            if name not in self._used:
                lab.actor.SetVisibility(False)
        self._used = set()

    def _render(self) -> None:
        """One render per frame: the Qt repaint renders the window (plotter.render() would render it a second
        time)."""
        self.plotter.update()

    def _draw_frame(self) -> None:
        self._update_time_label()
        if self.truth is None:
            return
        self._used = set()
        self._screen_src = {}                         # the lines drawn on screen's terms (_screen_lines)
        self._proj_src = None
        log = self._perf()
        with Timed(log, "view.ship"):
            if self._global():
                self._frame_global()
            else:
                self._frame_ship()
            self._draw_di()
        with Timed(log, "view.plots"):
            self._draw_detections()
            self._draw_tracks()
            self._draw_uplink()
        with Timed(log, "view.beams"):
            self._draw_beams()
        with Timed(log, "view.selection"):
            self._draw_selection()
        with Timed(log, "view.encounter"):
            self._draw_encounter()
        with Timed(log, "view.hide"):
            self._hide_unused()
            self._style_bodies()                      # (after: a body hidden this frame takes its wire along)
        with Timed(log, "view.boxes"):
            self._place_boxes()
        with Timed(log, "view.info"):
            self._show_info()
        with Timed(log, "view.update"):
            self._render()

    def _style_bodies(self) -> None:
        """CEL OBJS PART / FULL (user, 13 December 2026): PART, every celestial body as a wire sphere in its colour
        (meridians and parallels every WIRE_STEP_DEG; the body drawn black, both sides, hides the far side in every
        view), the body drawn black, no texture, no lighting; FULL, as built (its texture and lighting given
        back). CEL OBJS off: the central body alone, as built."""
        part = self.cb_bodies.isChecked() and not self.tg_bodies_full.isChecked()
        kept = self.__dict__.setdefault("_body_looks", {})
        drawn = set()
        eye = np.asarray(self.plotter.camera.GetPosition(), float)
        for name, a in list(self.plotter.actors.items()):
            if not (name.startswith("body_") or name.startswith(f"{DYN}sbody_")) or not hasattr(a, "GetProperty") \
                    or "_wire" in name:
                continue
            if name.endswith(("_atm", "_halo", "_limb", "_rings")):
                if a.GetVisibility() and part:
                    a.SetVisibility(False)
                continue
            prop = a.GetProperty()
            if name not in kept:
                kept[name] = (a.GetTexture(), prop.GetLighting(), prop.GetColor(), prop.GetBackfaceCulling())
            tex, lit, col, cull = kept[name]
            if part:
                key = name.split("body_", 1)[1]
                a.SetTexture(None)
                prop.SetLighting(False)
                prop.SetColor(0.0, 0.0, 0.0)
                prop.SetBackfaceCulling(False)                  # (the ship view's placement mirrors the mesh: its
                                                                # near faces were culled, the far wires seen through)
                if a.GetVisibility():
                    wname = f"{DYN}{name.replace(DYN, '')}_wire"
                    if self._draw_wire(wname, a, eye, WIRE_COLORS.get(key, WIRE_MOON if key in MOON_DATA
                                                                       else WIRE_PLANET)):
                        drawn.add(wname)
            elif a.GetTexture() is None and tex is not None or prop.GetLighting() != lit:
                a.SetTexture(tex)
                prop.SetLighting(lit)
                prop.SetColor(*col)
                prop.SetBackfaceCulling(cull)
        for wname in getattr(self, "_wires_drawn", set()) - drawn:      # (a wire not drawn this frame: hidden now)
            e = self._dyn.get(wname)
            if e is not None:
                e[2].SetVisibility(False)
        self._wires_drawn = drawn

    def _draw_wire(self, wname: str, body, eye: np.ndarray, color: str) -> bool:
        """A body's wire sphere a little outside the body's mesh, in the view's coordinates; its far side hidden by the
        body drawn black."""
        mesh_r = self.__dict__.setdefault("_wire_r", {})
        inp = body.GetMapper().GetInput()
        # (keyed by the C++ mesh and its points' time, not id(): the input's Python wrapper may be a temporary whose
        # id() is reused by another body's in the same frame, the Moon's wire drawn at the Earth's radius: the
        # flicker with a brutal zoom, user 13 December 2026)
        key = (inp.GetAddressAsString(inp.GetClassName()), inp.GetPoints().GetMTime())
        if key not in mesh_r:
            mesh_r[key] = float(np.linalg.norm(np.asarray(inp.GetPoints().GetData()), axis=1).max())
        m = body.GetUserMatrix()
        u = np.eye(4) if m is None else np.array([[m.GetElement(r, c) for c in range(4)] for r in range(4)])
        base = getattr(self, "_wire_base", None)
        if base is None:
            step = WIRE_STEP_DEG
            t = np.radians(np.linspace(0.0, 360.0, 145))
            segs = [np.c_[np.cos(t) * np.cos(lo), np.cos(t) * np.sin(lo), np.sin(t)]
                    for lo in np.radians(np.arange(0.0, 180.0, step))]
            segs += [np.c_[np.cos(la) * np.cos(t), np.cos(la) * np.sin(t), np.full_like(t, np.sin(la))]
                     for la in np.radians(np.arange(-90.0 + step, 90.0, step))]
            base = self._wire_base = segs
        c = u[:3, 3]
        lin = u[:3, :3] * (mesh_r[key] * 1.004)
        r_w = float(np.linalg.norm(lin[:, 0]))
        to_eye = eye - c
        if float(np.linalg.norm(to_eye)) <= r_w:
            return False
        pts, lines, n = [], [], 0                     # the whole grid: its far side hidden by the body drawn black
        for seg in base:                              # (depth), whatever the camera does between two frames
            pts.append(seg @ lin.T + c)
            lines.append(np.r_[len(seg), n + np.arange(len(seg))])
            n += len(seg)
        self._poly(wname, np.vstack(pts), lines=np.hstack(lines), color=color, line_width=1, lighting=False)
        return True

    TIME_WIDEST = "time 999999.99 s   2050-01-01 00:00:00 UTC"     # (its width: the time label never resizes)
    PACE_WIDEST = ("x100 / x100", "radar stopped")

    def _fit_bar_labels(self) -> None:
        """The playback bar's time and pace labels at the width of their widest text, from the start (user, 13
        December 2026: the time written when a scenario was loaded widened the view's least width by ~330 px, the
        Info column squeezed); again when the HMI's size changes."""
        fm = self.time_label.fontMetrics()
        self.time_label.setFixedWidth(fm.horizontalAdvance(self.TIME_WIDEST) + 4)
        f = QFont(self.lb_pace.font())
        f.setBold(True)
        fb = QFontMetrics(f)
        self.lb_pace.setFixedWidth(max(fb.horizontalAdvance(t) for t in self.PACE_WIDEST) + 4)

    def _update_time_label(self) -> None:
        if self.sc is None:
            self.time_label.setText("")
            return
        utc = scn.epoch(self.sc) + timedelta(seconds=self.t)
        self.time_label.setText(f"time {self.t:9.2f} s   {utc.strftime('%Y-%m-%d %H:%M:%S')} UTC")

    def set_ui_scale(self, step: int) -> None:
        """UI size one step down (-1) or up (+1) among UI_SCALES: the labels, symbols and the selection's square."""
        self.ui_size.step(step)                       # (-> _ui_scale_changed)

    def _ui_scale_changed(self, scale: float) -> None:
        self.ui_scale = scale
        v3.apply_ui_scale(self.plotter, scale)
        self._place_symbols()
        if self.truth is not None:
            self._draw_frame()
        else:
            self._render()

    def _show_sky(self) -> None:
        self.sky.set_visible(self._sky_on(), False)
        self._render()

    def _sky_on(self) -> bool:
        """The skybox shown: switched on and a scenario loaded (user, 13 December 2026: none before, the view black
        with WAITING FOR MISSION FILE)."""
        loaded = self.pending is not None or self.sc is not None
        n = getattr(self, "notice", None)
        if n is not None and n.mode == "wait" and loaded:
            n.set("off")
        return self.tg_sky.isChecked() and loaded

    def _add_waiting(self) -> None:
        """The centre notice (ui/common/view_notice.py): WAITING FOR MISSION FILE while no scenario is loaded, then the
        loading's state and progress until the radar is ready (user, 13 December 2026)."""
        from ui.common.view_notice import ViewNotice
        self.notice = ViewNotice(self.plotter.renderer, _TEXT_PX + 4)
        self._notice_wait_radar = False                # (the Player: busy until the radar is ready)
        self._sky_on()

    def _notice_poll(self) -> None:
        """The busy notice follows the state line and its bar (polled: they are set in many places)."""
        n = getattr(self, "notice", None)
        if n is None or n.mode != "busy":
            self._notice_timer.stop()
            return
        f = self.progress.value() / 1000.0 if self.progress.maximum() > 0 else -1.0
        if self.status.text() != n.text or abs(f - n.frac) > 1e-3:
            n.set("busy", self.status.text(), f)
            self._render()

    def notice_busy(self, on: bool) -> None:
        """The loading shown in the centre notice (on) until the radar is ready, or the notice off."""
        n = getattr(self, "notice", None)
        if n is None:
            return
        if on:
            n.set("busy", self.status.text(), 0.0)
            if not hasattr(self, "_notice_timer"):
                self._notice_timer = QTimer(self)
                self._notice_timer.timeout.connect(self._notice_poll)
            self._notice_timer.start(100)
        else:
            n.set("off")
        self._render()

    def _frame_global(self) -> None:
        tr = self.truth
        self.sky.set_rotation(None)                   # ICRF
        r, v = sgeo.states_at(tr, self.t)
        self._frame_r = r                             # the bodies as drawn (the selection's square)
        ex = np.isfinite(r[:, 0])
        if not self._radar_shows_truth():             # M16 Radar here too (user, 12 December 2026): the objects,
            ex[1:] = False                            # their paths and their events hidden, OWNSHIP kept
        self._apply_centre(reframe=getattr(self, "_centre_pending", False), notify=False)
        self._centre_pending = False
        self._place_bodies()
        self._body_orbits()
        idx = np.flatnonzero(ex)
        clusters = self._frame_clusters(idx, r[idx])
        self._draw_bodies(idx, r[idx], r, v, 8, clusters)
        obj = idx[idx > 0]                            # the objects at their size (user, 8 November 2026)
        self._draw_shapes(obj, r[obj], self._row_noses(obj, r, v))
        # the paths: one per lone body and one per multitrack (its members' mean, user 29 October 2026)
        groups, rgb = self._path_groups(idx, clusters)
        if False:                                     # (user, 13 December 2026: trails are the tracks' now)
            self._truth_lines(f"{DYN}trails", groups, rgb, max(0.0, self.t - self.sp_trail.value()), self.t,
                              "trail", line_width=3)
        if self.cb_planned.isChecked():               # from t to the run's end, OWNSHIP's thicker
            own = np.array([len(g) == 1 and g[0] == 0 for g in groups], bool)
            nrow = self.node.row() if self.node.replaces_path else None   # (a live draft: the truth's path kept)
            mine = np.array([len(g) == 1 and g[0] == nrow for g in groups], bool)   # its live path
            keep = [k for k in range(len(groups)) if not own[k] and not mine[k]]
            self._truth_lines(f"{DYN}planned", [groups[k] for k in keep], rgb[keep], self.t, self.t_known(),
                              "planned", line_width=1.5)
            keep = [k for k in range(len(groups)) if own[k] and not mine[k]]
            self._truth_lines(f"{DYN}planned_ship", [groups[k] for k in keep], rgb[keep], self.t, self.t_known(),
                              "planned", line_width=3)
        self.node.draw()
        self._draw_markers()
        self._draw_live_marks()
        if self.cb_orbit.isChecked() and len(groups):     # free fall from t under the local gravity
            self._coast_lines(self._coast(_group_mean(r, groups), _group_mean(v, groups)), rgb)
        # ship attitude triad, enlarged (V3), of constant size on screen ("ship axes" switch)
        m = tr.attitude("ship", self.t)
        if np.isfinite(r[0, 0]) and self._model is not None:   # the ship model there too (user, 30 October 2026)
            self._place_model(r[0] + m @ sgeo.ARRAY_KM, m)     # (OWNSHIP's point: the centre of gravity)
        if self.cb_axes.isChecked():
            self._scaled(f"{DYN}triad", np.repeat(r[0][None, :], 3, axis=0), m.T, cell_rgb=self._triad_rgb,
                         line_width=3)

    def _frame_ship(self) -> None:
        tr, g = self.truth, self.g
        r, v = sgeo.states_at(tr, self.t)
        m = self._view_axes(self.t)                   # the ship's attitude, or the local orbital frame
        s_v = self._ship_to_view(self.t)
        # the origin of the ship and orbital views is the centre of gravity: the rings, the distances and OWNSHIP's
        # symbol are around it, the model turns about it; the lines of sight and the volumes leave from the apertures
        # (user, 30 October 2026)
        self._array_view = sgeo.ARRAY_KM @ s_v.T
        if self._model is not None:
            self._place_model(self._array_view, s_v)
        self.sky.set_rotation(m.T)                    # the sky in the view's frame: it turns with it
        self._planets_drawn = {}
        self._sbody_names = []
        if self.cb_bodies.isChecked():
            self._ship_bodies(r[0], m)
        else:
            self._planet_marks()                      # (no planet: no dot)
        rows = np.arange(1, len(tr.ids))
        ro = r[rows]
        ex = np.isfinite(ro[:, 0])
        if not self._radar_shows_truth():             # M16 Radar: the objects hidden, the bodies and volumes kept
            ex[:] = False
        if not ex.any():
            self._screen_pts = {}
            # the ship's own position stays known in Radar mode (user, 13 December 2026): its symbol and axes drawn
            self._draw_bodies(np.r_[0], np.zeros((1, 3)), r, v, 9, [])
            self._axes_dirs = s_v.T
            if self.cb_axes.isChecked():
                self._scaled(f"{DYN}ship_axes", np.zeros((3, 3)), s_v.T, cell_rgb=self._triad_rgb, line_width=3)
                self._labels(f"{DYN}ship_axes_lbl", 1.05 * self._screen_len(np.zeros((1, 3)))[:, None] * s_v.T,
                             ["X", "Y", "Z (nose)"], TEXT_COLOR, DATA_FONT)
            self._vol_view = s_v
            self._place_volumes()
            # (user, 12 December 2026: the view's framing done now even with no object drawn, Radar mode: left
            # pending, it ran at the first frame with the objects and reset the camera moved meanwhile)
            self._apply_centre(reframe=getattr(self, "_centre_pending", False))
            self._centre_pending = False
            self._update_rings()
            return
        los = ro[ex] - sgeo.array_state(tr, self.t, r[0], v[0])[0]
        d = (los / np.linalg.norm(los, axis=1)[:, None]) @ tr.attitude("ship", self.t)   # ship frame: the faces
        face = opt.face_of(d[:, 0], d[:, 1], d[:, 2])[0]
        pos = (ro[ex] - r[0]) @ m                                            # the view's
        k = self._k()
        js = np.flatnonzero(ex)
        occ = g.occulted_by[k, js] >= 0
        msk = g.masked[k, js]
        # line of sight coloured by owner face, grey when occulted or outside every face, orange when masked (all
        # the objects at once: 1000+ objects, user 29 October 2026)
        face_rgb = np.array([_rgb(c) for c in cgeo.FACE_COLORS[:4]] + [_rgb(OCC_COLOR)], np.uint8)
        fi = np.where(np.asarray(face) < 0, 4, np.asarray(face)).astype(int)
        los_rgb = face_rgb[fi]
        los_rgb[np.asarray(msk, bool)] = _rgb(MASK_COLOR)
        los_rgb[np.asarray(occ, bool) | (np.asarray(face) < 0)] = _rgb(OCC_COLOR)
        full = self._full_projection()
        if full:                                      # the copies in the plane stand for the objects
            pos = self._to_plane(pos)
        # one line of sight, projection copy and path per lone object and per multitrack (its centre), no nose for
        # a multitrack's members (user, 29 October 2026)
        clusters = self._frame_clusters(js + 1, pos)
        lone = np.ones(len(js), bool)
        for c in clusters:
            lone[c["k"]] = False
        cq = np.array([c["q"] for c in clusters]).reshape(-1, 3)
        sight = np.r_[pos[lone], cq]
        n = len(sight)
        # (the array-object lines: removed with their switch, user 13 December 2026)
        # OWNSHIP's symbol at its centre of gravity (user, 30 October 2026; never in a multitrack)
        self._draw_bodies(np.r_[0, js + 1], np.r_[np.zeros((1, 3)), pos], r, v, 9,
                          [dict(c, k=np.asarray(c["k"]) + 1) for c in clusters])
        if not full:                                  # the objects at their size, in the view's axes (user)
            self._draw_shapes(js + 1, pos, self._row_noses(js + 1, r, v) @ m)
        groups, rgb = self._path_groups(js + 1, clusters)
        cols = [gr - 1 for gr in groups]              # (the geometry's columns)
        if self.cb_proj.isChecked() and not full:
            self._range_projection(sight, rgb)
        if self.cb_vectors.isChecked():
            nose = g.nose_ship[k, js] @ s_v.T
            okn = np.isfinite(nose[:, 0]) & lone
            if okn.any():                             # constant on screen, whatever the zoom
                self._scaled(f"{DYN}nose", pos[okn], nose[okn], color=TEXT_COLOR, line_width=2)
        if False:                                     # (user, 13 December 2026: trails are the tracks' now)
            sel = (g.t_s >= self.t - self.sp_trail.value()) & (g.t_s <= self.t)
            self._ship_lines(f"{DYN}trails", cols, rgb, sel, "trail", line_width=2)
        if self.cb_planned.isChecked():               # the records from t to the run's end
            nrow = self.node.row() if self.node.replaces_path else None
            keep = [kk for kk, gr in enumerate(groups) if not (len(gr) == 1 and gr[0] == nrow)]
            self._ship_lines(f"{DYN}planned", [cols[kk] for kk in keep], rgb[keep], g.t_s >= self.t, "planned",
                             line_width=1.5)
        self.node.draw()
        if self.cb_orbit.isChecked():                 # the free falls relative to OWNSHIP's own (user)
            self._coast_lines(self._ship_coast(r, v, _group_mean(r, groups), _group_mean(v, groups)), rgb)
        self._screen_pts = {g.ids[j]: pos[jj] for jj, j in enumerate(js)}
        self._apply_centre(reframe=getattr(self, "_centre_pending", False))
        self._centre_pending = False
        self._axes_dirs = s_v.T                       # (rows: the ship's axes in the view)
        if self.cb_axes.isChecked():                  # the ship's axes, constant on screen
            self._scaled(f"{DYN}ship_axes", np.zeros((3, 3)), s_v.T, cell_rgb=self._triad_rgb, line_width=3)
            self._labels(f"{DYN}ship_axes_lbl", 1.05 * self._screen_len(np.zeros((1, 3)))[:, None] * s_v.T,
                         ["X", "Y", "Z (nose)"], TEXT_COLOR, DATA_FONT)
        self._vol_view = s_v
        self._place_volumes()
        self._update_rings()

    def _bodies_shown(self) -> tuple:
        """The celestial objects of the ship and orbital views (user, 12 December 2026): the reference (central)
        body, the body it turns about, the bodies turning about it, and the Sun; nothing else (TEST_MOON_RV_ATTACK, about the
        Moon: the Moon, the Earth, the Sun)."""
        ref = self.truth.body.name
        if ref == "sun":
            parent, children = None, ("earth",) + tuple(PLANET_NAMES.values())
        elif ref == "moon":
            parent, children = "earth", ()
        elif ref in MOON_DATA:
            parent, children = MOON_DATA[ref]["planet"], ()
        else:                                          # the Earth or a planet: about the Sun, its moons about it
            parent = "sun"
            children = ("moon",) if ref == "earth" else tuple(m for m, d in MOON_DATA.items() if d["planet"] == ref)
        out = [ref] + ([parent] if parent else []) + list(children) + ["sun"]
        return tuple(dict.fromkeys(out))

    def _ship_bodies(self, r_ship: np.ndarray, m_ship: np.ndarray) -> None:
        """The Earth, the Moon and the Sun in the ship view (box "celestial objects", user 29 October 2026), at their
        true directions from the ship, textured and turned as in the global view (body-fixed -> ship frame), at
        their true distance and size."""
        bodies = self._bodies_at()
        self._sbody_args = (r_ship, m_ship)                # (a camera move that makes a dot a sphere: placed again)
        self._sbody_placed = set()                         # the spheres placed at this instant (_planet_marks)
        self._ship_discs = {}                              # key: (centre, radius) as drawn, for the clicks
        mats = {"earth": _earth_matrix(scn.epoch(self.sc), self.t),
                "moon": _moon_matrix(bodies["moon"] - bodies["earth"]), "sun": _sun_matrix(scn.epoch(self.sc), self.t)}
        mats.update({p: _iau_matrix(PLANET_DATA[p], scn.epoch(self.sc), self.t) for p in self._bodies_shown()
                     if p in PLANET_DATA})
        cam = self.plotter.camera
        pos = np.asarray(cam.GetPosition())
        px = 2.0 * math.tan(math.radians(0.5 * cam.GetViewAngle())) / max(self.plotter.ren_win.GetSize()[1], 1)
        pts, names = [], []
        self._planets_drawn = {}
        # (user, 12 December 2026: the other planets' moons left out of the ship and orbital views, always a dot on
        # their planet seen from the ship; the global view keeps them)
        for b in self._bodies_shown():
            rel = bodies[b] - r_ship                                       # km, ICRF axes
            rng = float(np.linalg.norm(rel))
            rad_true = self._body_radius(b)
            if rng <= rad_true:
                continue
            dist, size = rng, rad_true
            centre = (rel / rng) @ m_ship * dist
            self._ship_discs[b] = (centre, size)
            name = f"{DYN}sbody_{b}"
            # (user, 12 December 2026: celestial objects cost 30 fps) a body under PLANET_MARK_PX on screen is a dot
            # (_planet_marks): its place kept, its sphere neither turned nor placed (hidden as unused); the Sun
            # always placed (its limb)
            if b != "sun" and size < PLANET_MARK_PX * px * float(np.linalg.norm(centre - pos)):
                self._planets_drawn[b] = (centre, size)
                pts.append(centre)
                names.append(b.capitalize())
                continue
            self._used.add(name)
            self._sbody_placed.add(b)
            e = self._dyn.get(name)
            if e is None and b in MOON_DATA:
                e = self._dyn[name] = [None, None, self._add_moon_mesh(self.plotter, b, name)]
            if e is None:
                tex = _sun_texture() if b == "sun" else _texture(b)
                col = SUN_COLOR if b == "sun" else PLANET_COLORS.get(b, EARTH_COLOR)
                act = self.plotter.add_mesh(_body_mesh(1.0), texture=tex, smooth_shading=True, culling="back",
                                            color=None if tex is not None else col,
                                            lighting=(b in ("earth", "moon")), ambient=0.12, name=name, render=False)
                e = self._dyn[name] = [None, None, act]
            if b in MOON_DATA:                                             # (two ephemeris calls: a moon wider than
                seen = size >= px * float(np.linalg.norm(centre - pos))    # a pixel only; 41 moons took 9 ms a frame)
                if seen or b not in self._moon_mats:
                    self._moon_mats[b] = self._moon_matrix_of(b, False)
                mats[b] = self._moon_mats[b]
            u = np.eye(4)
            shape = _shape_mesh(b) is not None                          # (a shape model: in km already)
            u[:3, :3] = (1.0 if shape else size) * (m_ship.T @ mats[b])
            u[:3, 3] = centre
            _set_user_matrix(e[2], u)
            e[2].SetVisibility(True)
            if b == "earth":                                               # the atmosphere's halo at the limb
                self._used.add(name + "_atm")
                h = self._dyn.get(name + "_atm")
                if h is None:
                    h = self._dyn[name + "_atm"] = [None, None, _add_atmosphere(self.plotter, name + "_atm")]
                ua = np.eye(4)
                ua[:3, :3], ua[:3, 3] = size * np.eye(3), centre
                _set_user_matrix(h[2], ua)
                h[2].SetVisibility(True)
            self._planets_drawn[b] = (centre, size)                         # a dot when too small (_planet_marks)
            if b in PLANET_DATA:
                if b == "saturn":
                    self._used.add(f"{DYN}sbody_saturn_rings")
                    h = self._dyn.get(f"{DYN}sbody_saturn_rings")
                    if h is None:
                        tex = _rings_texture()
                        h = self._dyn[f"{DYN}sbody_saturn_rings"] = [None, None, self.plotter.add_mesh(
                            _rings_mesh(), texture=tex, color=None if tex is not None else PLANET_COLORS["saturn"],
                            lighting=False, name=f"{DYN}sbody_saturn_rings", render=False)]
                    ur = np.eye(4)
                    ur[:3, :3], ur[:3, 3] = m_ship.T @ mats[b], centre
                    _set_user_matrix(h[2], ur)
            if b == "sun":                                                 # its halo, at its true size too
                self._used.add(name + "_halo")
                h = self._dyn.get(name + "_halo")
                if h is None:
                    h = self._dyn[name + "_halo"] = [None, None, _add_sun_halo(self.plotter, name + "_halo")]
                _place_halo(self.plotter, h[2], centre, size)
                self._used.add(name + "_limb")
                lb = self._dyn.get(name + "_limb")
                if lb is None:
                    lb = self._dyn[name + "_limb"] = [None, None, _add_sun_limb(self.plotter, name + "_limb")]
                lb[2].SetVisibility(True)
                self._limbs = [(lb[2], centre, size)]
                _place_limb(self.plotter, lb[2], centre, size)
                h[2].SetVisibility(True)
            pts.append(centre)
            names.append(b.capitalize())
        self._sbody_names = list(zip(pts, names))      # (named by _planet_marks, at each camera change too)
        return self._planet_marks()

    def _vol_lines(self, polys: list, i: int, sil: bool) -> list:
        """A volume's lines (user, 12 December 2026), in the silhouette's line: its limits, the edges where its
        whole surface folds by more than VOL_EDGE_DEG (the cap's rim, the blind range, the sector's and the dead
        cone's edges; the faces' parts with the zones are not used, their walls are not limits), and, sil, its
        silhouette seen from the camera (VTK recomputes it at each camera move, on a lighter mesh). What they are
        taken from is made in the background (about 1 s: made at each rebuild of the volumes, it froze the play 5-6 s,
        user 12 December 2026): the lines show when it is ready. The actors, empty until then."""
        from vtkmodules.vtkFiltersHybrid import vtkPolyDataSilhouette
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
        if not polys:
            return []
        cache = self.__dict__.setdefault("_lines_src", {})
        waiting = self.__dict__.setdefault("_lines_wait", {})
        key = tuple(id(p_) for p_ in polys)
        hit = cache.get(key)
        if hit is None or any(a is not b for a, b in zip(hit[0], polys)):
            if len(cache) >= MESH_CACHE_MAX:
                cache.clear()
                waiting.clear()
            hit = cache[key] = (list(polys), None)
            pool = self.__dict__.get("_lines_pool")
            if pool is None:
                from concurrent.futures import ThreadPoolExecutor
                pool = self._lines_pool = ThreadPoolExecutor(max_workers=1)
            pool.submit(_volume_lines_source, list(polys)).add_done_callback(
                lambda f, k=key: _emit_alive(lambda: self._lines_ready, (k, f)))
        ready = hit[1]

        def line_actor(name, mapper):
            mapper.ScalarVisibilityOff()
            act = pv.Actor(mapper=mapper)
            prop = act.GetProperty()
            prop.SetColor(*(c / 255.0 for c in v3.rgb(VOL_SIL_COLOR)))
            prop.SetLineWidth(VOL_SIL_PX)
            prop.LightingOff()
            self.plotter.add_actor(act, name=name, reset_camera=False, render=False)
            return act

        lim_map = vtkPolyDataMapper()
        lim_map.SetInputData(ready[0] if ready is not None else pv.PolyData())
        acts = [line_actor(f"{VOL}{i}_o", lim_map)]
        targets = [("limits", lim_map)]
        if sil:
            f = vtkPolyDataSilhouette()
            f.SetInputData(ready[1] if ready is not None else pv.PolyData())
            f.SetCamera(self.plotter.camera)
            f.SetDirectionToCameraOrigin()
            f.SetEnableFeatureAngle(0)
            f.SetBorderEdges(0)
            sil_map = vtkPolyDataMapper()
            sil_map.SetInputConnection(f.GetOutputPort())
            act = line_actor(f"{VOL}{i}_sil", sil_map)    # (placed by its user matrix as the volume: the
            f.SetProp3D(act)                               # silhouette taken with it)
            acts.append(act)
            targets.append(("sil", f))
        if ready is None:
            waiting.setdefault(key, []).extend(targets)
        return acts

    def _lines_done(self, item) -> None:
        """A volume's lines' sources ready (the main thread): given to the lines drawn from that volume."""
        key, fut = item
        try:
            limits, src = fut.result()
        except Exception:                              # (no line for that volume)
            return
        cache = self.__dict__.setdefault("_lines_src", {})
        hit = cache.get(key)
        if hit is None or hit[1] is not None:
            return
        cache[key] = (hit[0], (limits, src))
        for kind, target in self.__dict__.setdefault("_lines_wait", {}).pop(key, []):
            target.SetInputData(limits if kind == "limits" else src)
        self._render()

    # ------------------------------------------------------------------ V5 mission volumes
    def _clear_volumes(self) -> None:
        if self._vol:
            for a in self._vol["actors"]:
                self.plotter.remove_actor(a, render=False)
            if self._vol.get("labels") is not None:
                self.plotter.remove_actor(self._vol["labels"].actor, render=False)
            if self._vol.get("line_labels") is not None:
                self._vol["line_labels"].clear()
        self._vol = None

    def _poll_profiles(self) -> None:
        """Option (c): a volume's cost profile became ready in the background: the range gauge again."""
        from radar.estimate import cost_profile
        if cost_profile.generation() != self._profile_gen:
            self._profile_poll_on = False
            self._draw_volumes(force=True)
        elif cost_profile.pending():
            QTimer.singleShot(700, self._poll_profiles)
        else:
            self._profile_poll_on = False

    def _vol_background(self) -> bool:
        """A rebuild of the volumes for a turn (user, 12 December 2026): the meshes missing at this instant built in
        a worker thread, the volumes drawn at this instant when they are ready (then turned to t). False: built now
        (the range gauge and the played view, their allocation; none missing)."""
        if self.range_gauge or getattr(self, "played_only", False):
            return False
        if getattr(self, "_vol_job", None) is not None:
            return True                                # (one at a time: the volumes turned until it is done)
        specs: list = []
        t0 = self.t
        self._draw_volumes(force=True, t_build=t0, collect=specs)
        if not specs:
            return False
        pool = self.__dict__.get("_vol_pool")
        if pool is None:
            from concurrent.futures import ThreadPoolExecutor
            pool = self._vol_pool = ThreadPoolExecutor(max_workers=1)
        self._vol_job = (t0, getattr(self, "_vol_gen", 0))
        pool.submit(_build_volume_meshes, specs).add_done_callback(lambda f: _emit_alive(lambda: self._vol_ready, f))
        return True

    def _vol_done(self, fut) -> None:
        """The meshes of a background rebuild ready (the main thread): kept, the volumes drawn at their instant if
        nothing redrew them since, then turned to t."""
        job, self._vol_job = getattr(self, "_vol_job", None), None
        try:
            built = fut.result()
        except Exception:                              # (built now at the next turn)
            return
        lines_src = self.__dict__.setdefault("_lines_src", {})
        for key, val, lines in built:
            if len(self._mesh_cache) >= MESH_CACHE_MAX:
                self._mesh_cache.clear()
            self._mesh_cache[key] = val
            if lines is not None:                      # (the volume's lines ready with it: _vol_lines finds them)
                if len(lines_src) >= MESH_CACHE_MAX:
                    lines_src.clear()
                lines_src[tuple(id(p_) for p_ in lines[0])] = (lines[0], lines[1])
        if job is None or job[1] != getattr(self, "_vol_gen", 0) or self._vol is None:
            return
        self._draw_volumes(force=True, t_build=job[0])
        self._draw_volumes()                           # (turned to t)
        self._render()

    def _mesh_key(self, sec: dict, e0: float, e1: float, sky_ship, alloc: Optional[dict], sid: str) -> Optional[str]:
        """What a volume's meshes are drawn from (None: not kept): the volume at t (its played relief included), the
        scan window, the sky in the ship frame, the mesh raster and, for the range gauge, its record in the allocation
        (share held, reach at full pulse, relief)."""
        try:
            g = None
            if alloc is not None:
                rec = (alloc.get("by_sector") or {}).get(sid) or {}
                g = [rec.get("rho"), (alloc.get("reach") or {}).get(sid),
                     ((alloc.get("relief") or {}).get(sid) or {}).get("code"),
                     (alloc.get("blind") or {}).get(sid)]            # (5.5: the played view's inner range)
            return json.dumps([sec, e0, e1, sky_ship, float(self.mesh_grid.res_deg), g,
                               bool(getattr(self, "played_only", False)), self.cb_zones.isChecked()], sort_keys=True,
                              default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        except (TypeError, ValueError):
            return None

    def _draw_volumes(self, force: bool = False, t_build: Optional[float] = None,
                      collect: Optional[list] = None) -> None:
        """V5: the mission's volumes at t. Built once from the navigation at t (the sectors resolved in the ship
        frame); then each one only TURNED with the change of its frame (ship -> sector matrix at t against the one
        it was built with), rebuilt when a frame has turned by more than VOL_REBUILD_DEG (the clipping by the faces
        and the scan window is the ship's) or when asked (force).
        A rebuild for a turn has its meshes built in the background (user, 12 December 2026: 0.45 s hitches every
        17 s in a play at x1): collect, the meshes missing at t_build listed (mesh key, volume, whole) and nothing
        drawn; t_build, the instant the volumes are built at (default t), then turned to t as usual."""
        if self.mission is None or not self.cb_volumes.isChecked():
            if self._vol and self.mission is not None and getattr(self, "_switching_view", False):
                # a view that does not show them: hidden, kept for the next view that does (user, 13 December 2026:
                # their rebuild made the switch to the global view last 1.5 s)
                for a in self._vol["actors"]:
                    a.SetVisibility(False)
                if self._vol.get("line_labels") is not None:
                    self._vol["line_labels"].set_all_visible(False)
                self._vol["hidden"] = True
            elif self._vol and not self._vol.get("hidden"):
                self._clear_volumes()
                self._render()
            return
        try:
            mis = self.mission
            # the scenario's navigation at t once propagated; before, the mission's own (D, phase 6 merge)
            tb = self.t if t_build is None else t_build
            msg = [self._navigation.message(tb)] if self.truth is not None else mis.get("global", {}).get("nav")
            nav = frames.parse_nav(msg)
            if self._vol is not None and not force:
                turns, rebuild = [], _ground_moved(self._vol.get("ground"), _ground_view(nav))
                for raw, m_ref, off_ref in self._vol["frames"]:
                    m_t, off_t = frames.sector_matrix(raw, nav)
                    rot = np.eye(3) if m_t is None else m_t.T @ m_ref
                    rebuild |= (math.degrees(float(np.linalg.norm(att.rotvec(rot)))) > VOL_REBUILD_DEG
                                or abs(off_t - off_ref) > VOL_REBUILD_DEG)
                    turns.append(rot)
                if rebuild and self._vol_background(): # (the meshes built in the background: turned meanwhile)
                    rebuild = False
                # (light playback or a view switch: turned, rebuilt at the next frame, the view shown first)
                if not rebuild or getattr(self, "defer_rebuild", False) or getattr(self, "_switching_view", False):
                    self._vol["rot"] = turns
                    self._place_volumes()
                    return
            m2 = copy.deepcopy(mis)
            m2.pop("t_nav_s", None)
            if msg is None:
                m2.setdefault("global", {}).pop("nav", None)
            else:
                m2.setdefault("global", {})["nav"] = msg
            m2["global"].pop("sky", None)
            frames.parse_nav(m2["global"].get("nav"))     # (a navigation the model refuses: no volume at all)
        except (OSError, ValueError, KeyError) as exc:
            self.status.setText(f"mission volumes: {exc}")
            return
        # each sector resolved alone (10 November 2026): a sector its frame refuses at t (a limb above the ship) is
        # left out and said, the others drawn
        resolved, skipped = [], []
        for i, sec_raw in enumerate(m2.get("sectors", [])):
            errs = frames.validate_sector(sec_raw, m2["global"], str(sec_raw.get("id", f"#{i + 1}")))
            try:
                resolved.append(None if errs else frames.resolve_sector(sec_raw, m2["global"]))
            except (ValueError, KeyError, TypeError) as exc:
                errs = [str(exc)]
                resolved.append(None)
            if errs:
                skipped.append(errs[0])
        res = {"global": m2["global"], "sectors": resolved}
        if skipped:
            self.status.setText("mission volumes not drawn: " + "; ".join(skipped))
        if collect is None:
            self._clear_volumes()
            self._vol_gen = getattr(self, "_vol_gen", 0) + 1   # (a background build started before: not drawn)
        gl = res.get("global", {})
        e0, e1 = float(gl.get("eps_min_deg", -90.0)), float(gl.get("eps_max_deg", 90.0))
        try:                                         # the sky at t in the ship frame: the ground rule (P4 Q9)
            sky_ship = engine.sky_at(self.sc, self.truth, tb) if self.truth is not None else None
        except Exception:  # noqa: BLE001 -- no sky: the volumes at their full range
            sky_ship = None
        vol = {"actors": [], "frames": [], "per_sector": [], "centres": [], "texts": [], "ground": _ground_view(nav)}
        alloc = None
        if self.range_gauge or getattr(self, "played_only", False):                         # gauge (c): the final allocation rule over every volume (R2)
            from radar.estimate import cost_estimate as ce
            table = ce.cached_table()
            secs = [{**sec, "id": raw.get("id") or f"_idx{i}"}
                    for i, (raw, sec) in enumerate(zip(mis.get("sectors", []), res.get("sectors", []))) if sec is not None]
            try:
                from radar.estimate import calibration  # pass R3d (M1): the last exact run of each volume
                raws = mis.get("sectors", [])
                calib = calibration.view_calibration(raws, [raw.get("id") or f"_idx{i}" for i, raw in enumerate(raws)])
                alloc = (ce.live_allocation_async(table, secs, self.grid, e0, e1, sky_ship, gl, calib=calib,
                                                  relief="background", tag="global")
                         if table is not None and getattr(self, "estimate_allowed", lambda: True)() else None)
            except Exception:  # noqa: BLE001 -- the rule refuses a mission mid-edit: no gauge
                alloc = None
            if (not alloc or alloc.get("stale") or alloc.get("estimating") or alloc.get("relief_pending")) \
                    and table is not None and not getattr(self, "_profile_poll_on", False):
                from radar.estimate import cost_profile  # option (c): the gauge redrawn when the profiles are ready
                self._profile_poll_on, self._profile_gen = True, cost_profile.generation()
                QTimer.singleShot(700, self._poll_profiles)
        for i, (raw, sec) in enumerate(zip(mis.get("sectors", []), res.get("sectors", []))):
            if sec is None:
                continue
            if (raw.get("id") or f"_idx{i}") in self._hidden_ids:
                continue
            # "show effectively played" (user, 12 November 2026): the part another volume serves taken out, a volume
            # served in full not drawn (the fast estimate's relief at the instant shown)
            if getattr(self, "played_only", False) and alloc:
                rel = (alloc.get("relief") or {}).get(raw.get("id") or f"_idx{i}")
                if rel and float(rel.get("share", 0.0)) >= 0.995:
                    continue
                if rel and rel.get("code"):
                    sec = dict(sec, _played_relief=rel["code"])
            # E3 (user, 10 November 2026): the executed volumes, one per face in its colour, and the outline of
            # the WHOLE watched volume at its range in the sector's colour (its coverage hole: inside it, not filled)
            try:
                mg = self.mesh_grid
                sid_i = raw.get("id") or f"_idx{i}"
                ratio_of = (cgeo.held_ratio_function(mg, sec, e0, e1, sky_ship, alloc, sid_i)
                            if self.range_gauge else None)
                # the meshes kept per volume (user, 12 November 2026, performance (1)): rebuilt only when what they
                # are drawn from changed (the volume at t, its relief, the sky, and for the gauge its share held,
                # reach and relief); an edit or a new estimate rebuilds the volumes it changed, not all of them
                mkey = self._mesh_key(sec, e0, e1, sky_ship, alloc if ratio_of is not None else None, sid_i)
                hit = self._mesh_cache.get(mkey) if mkey is not None else None
                if collect is not None:                      # (the meshes missing listed, nothing drawn)
                    if ratio_of is None and mkey is not None:
                        zones = self.cb_zones.isChecked()
                        if hit is None:
                            collect.append((mkey, (mg, sec, e0, e1, sky_ship), not zones))
                        if zones and self._mesh_cache.get((mkey, "whole")) is None:
                            collect.append(((mkey, "whole"), (mg, sec, e0, e1, sky_ship), True))
                    continue
                if hit is not None:
                    parts, outline = hit
                elif ratio_of is not None:                   # the range gauge (km): held range, shortfall
                    green, red = cgeo.build_range_gauge(mg, sec, ratio_of, float(sec["range_km"]),
                                                        played=bool(getattr(self, "played_only", False)))
                    parts = [("green", green, None), ("red", red, None)]
                    outline = cgeo.build_gauge_outline_km(                     # (its limits: edges, from the
                        mg, sec, sky_ship, cgeo.inner_range_function(           # inner range, 5.5)
                            sec, ratio_of, bool(getattr(self, "played_only", False))))
                    if getattr(self, "played_only", False):  # (played: the hole's corners joined to the radar, as
                        hole_e = cgeo.build_hole_edges_km(mg, sec, ratio_of, float(sec["range_km"]),   # its edges)
                                                          (e0, e1))
                        if hole_e.n_points:
                            outline = hole_e if not outline.n_points else outline.append_polydata(hole_e)
                else:
                    parts, outline = cgeo.build_sector_volumes_km_smooth(   # (zones off: one whole volume)
                        mg, sec, e0, e1, sky_ship, whole=not self.cb_zones.isChecked())
                    parts = [(k, p_, None) for k, p_ in parts]
                if hit is None and mkey is not None:
                    if len(self._mesh_cache) >= MESH_CACHE_MAX:
                        self._mesh_cache.clear()
                    self._mesh_cache[mkey] = (parts, outline)
            except (KeyError, TypeError, ValueError):
                continue
            # (the outline in the sector's colour; responsibility zones off, grey as the volume: user 12 Dec 2026)
            col = cgeo.sector_color(i) if self.cb_zones.isChecked() else VOL_GREY
            if ratio_of is not None:                         # (user, 12 November 2026: the outline in the gauge's
                a_ = (((alloc or {}).get("achieved") or {}).get(raw.get("id") or f"_idx{i}")   # colours: held /
                      or (getattr(self, "_achieved", None) or {}).get(raw.get("id") or f"_idx{i}"))   # not held)
                col = "#9aa0aa" if not a_ else (cgeo.GAUGE_GREEN if a_.get("ok") else cgeo.GAUGE_RED)
            acts = []
            for k, poly_k, _out_k in parts:
                if poly_k.n_points:
                    color = ({"green": cgeo.GAUGE_GREEN, "red": cgeo.GAUGE_RED}.get(k)
                             or (cgeo.FACE_COLORS[k] if isinstance(k, int) and k >= 0 else VOL_GREY))
                    gauge = k in ("green", "red")                 # (gauge: unlit, its colours kept at any range)
                    # a whole volume (zones off) lit softly (user, 12 December 2026): mostly ambient, its cap and its
                    # cone close in shade (fully lit, the rim between them showed as a disc), a little relief kept
                    soft = {"ambient": VOL_AMBIENT, "diffuse": VOL_DIFFUSE, "specular": 0.0} if k == -1 else {}
                    acts.append(self.plotter.add_mesh(poly_k, color=color, opacity=0.2, culling=None,
                                                      lighting=not gauge, name=f"{VOL}{i}_s{k}", render=False, **soft))
            # its limits (the rim of the cap, the edges of the sector and of the dead cone) drawn as its silhouette
            # (user, 12 December 2026); the range gauge without them
            # (the volume's sharp edges, taken from its surface: the outline the meshes give missed some, the blind
            # range's and the dead cone's; user 12 December 2026)
            # (the zones on: the limits of the whole volume, the walls between the faces' parts are not its limits)
            # (the range gauge too, user 12 December 2026: the volumes in the Player's style, their limits and
            # silhouette over the gauge's green and red, taken on the whole volume, its allocation aside)
            whole_parts = parts
            if ratio_of is not None or self.cb_zones.isChecked():
                wk = mkey if ratio_of is None else self._mesh_key(sec, e0, e1, sky_ship, None, sid_i)
                wkey = None if wk is None else (wk, "whole")
                whole_parts = self._mesh_cache.get(wkey) if wkey is not None else None
                if whole_parts is None:
                    try:
                        w, _o = cgeo.build_sector_volumes_km_smooth(mg, sec, e0, e1, sky_ship, whole=True)
                    except (KeyError, TypeError, ValueError):
                        w = []
                    whole_parts = [(k_, p_, None) for k_, p_ in w]
                    if wkey is not None:
                        self._mesh_cache[wkey] = whole_parts
            # its limits, and its silhouette with the zones off or the gauge
            acts += self._vol_lines([p_ for k_, p_, _o in whole_parts if p_.n_points], i,
                                    ratio_of is not None or not self.cb_zones.isChecked())
            polys = [p_ for _k, p_, _o in parts if p_.n_points]
            poly = polys[0] if polys else pv.PolyData()
            m_ref, off_ref = frames.sector_matrix(raw, nav)
            vol["frames"].append((raw, np.eye(3) if m_ref is None else m_ref, off_ref))
            vol["per_sector"].append(acts)
            vol["actors"] += acts
            vol["centres"].append(np.asarray(poly.center if poly.n_points else outline.center, float))
            vol["texts"].append(f"{raw.get('id', '?')}  R={raw.get('range_km', 0):.0f} km  "
                                f"RR={raw.get('rr_target_s', 0):g} s")
            vol.setdefault("ids", []).append(str(raw.get("id") or f"_idx{i}"))
            vol.setdefault("rr_asked", []).append(float(raw.get("rr_target_s", 0) or 0))
        if collect is not None:
            return
        vol["rot"] = [np.eye(3)] * len(vol["per_sector"])
        vol["labels"] = _Labels(self.plotter, TEXT_COLOR, DATA_FONT) if vol["per_sector"] else None
        if vol["per_sector"]:                          # two lines, two colours (user, 11 November 2026)
            if vol["labels"] is not None:
                self.plotter.remove_actor(vol["labels"].actor, render=False)
            vol["labels"] = None
            vol["line_labels"] = v3.LineLabels(self.plotter, DATA_FONT, box=False)
        self._vol = vol
        self._place_volumes()
        self._render()

    # ------------------------------------------------------------------ L5 information
    def _on_click(self, obj, _event) -> None:
        """L5 (user, 29 October 2026, no lists): a click near an object (OWNSHIP included) shows its information; a
        double-click centres the view on it, in the global view also on the Earth, the Moon or the Sun (a click on
        its disc), and on nothing back to the default centre."""
        if self.truth is None:
            return
        x, y = obj.GetEventPosition()
        self._box0 = None if (obj.GetShiftKey() or obj.GetControlKey()) else (x, y)   # (B1: VTK keeps those)
        self._boxing = False
        if self.read_only:                            # (read only: OWNSHIP's Info alone, user 10 November 2026)
            if obj.GetRepeatCount() >= 1 and self._pick(x, y) == OWNSHIP:
                self.centre = OWNSHIP                 # a double-click on OWNSHIP: the view back on it, the zoom
                self.recentre()                       # kept (user, 11 November 2026)
            return
        best, best_d = self._pick(x, y, with_distance=True)
        mark = self._live_mark_at(x, y)
        if mark is not None and mark[0] < best_d:     # U6: an ownship manoeuvre's mark nearer than any body: its
            self.live_line_picked.emit(mark[1])       # line selected (a body under it keeps its click)
            return
        ref = None
        hit = self._marker_at(x, y)
        if hit is not None and hit[0] < best_d:      # an event's mark nearer than any body: its body (and manoeuvre)
            _d, row, ref = hit
            best = OWNSHIP if row == 0 else self.truth.ids[row]
        double = obj.GetRepeatCount() >= 1
        members = best[len(MT_SEL):].split("|") if best and best.startswith(MT_SEL) else [best]
        if self.node.target is not None and not any(self.node.owns("ship" if b == OWNSHIP else b) for b in members):
            self.node.release()                       # another body or nothing: the manoeuvre let go (user)
            self._draw_frame()
        if best is not None and best.startswith((TRACK_SEL, LINK_SEL)):   # a radar track or a link object: its Info and square; a double-click
            self._select(best)                                # centres the view on it, as on an object (user, 13
            if double:                                        # December 2026)
                self.set_centre(best)
            return
        if best is not None:
            self._select(best)
            self.picked.emit(best)                    # the editor's tree follows (user, 29 October 2026)
            if ref is not None and ref[2] >= 0:       # ... and its action list, the node shown (user, 8 Nov 2026)
                self.manoeuvre_picked.emit(*ref)
            if double:
                self.set_centre(members[0])           # (a multitrack: centred on its first member)
            return
        body = self._body_under(x, y)
        if body is not None:
            self._select(BODY_SEL + body)                # a celestial body: its facts (user, 29 October 2026)
        elif (self.selected or "").startswith(TRACKS_SEL):
            self._select(None)                           # a click on nothing: the box selection cleared (B5)
        if double:
            self.set_centre(body or CENTRAL)

    def _marker_at(self, x: float, y: float) -> Optional[Tuple[float, int, Tuple[str, str, int]]]:
        """(distance px, truth row, origin) of the event's mark drawn nearest the display point (x, y), within
        CLICK_PX (global view, events shown, marks still to come as _draw_markers); None: none."""
        mk = getattr(self, "_markers", None)
        refs = getattr(self, "_marker_refs", None)
        if mk is None or refs is None or not len(mk[0]) or not self._global() or not self.cb_events.isChecked():
            return None
        t, pts, _labels, rows = mk
        ren = self.plotter.renderer
        best = None
        for k in np.flatnonzero(t >= self.t - 1e-9):
            w = pts[k]
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = math.hypot(dx - x, dy - y)
            if dd < CLICK_PX and (best is None or dd < best[0]):
                best = (dd, int(rows[k]), refs[k])
        return best

    def _pick(self, x: float, y: float, with_distance: bool = False):
        """The selection key of the body drawn nearest the display point (x, y), within CLICK_PX; None: none
        (with_distance: (key, its distance in px, CLICK_PX when none))."""
        pts = self._pick_points()
        ren = self.plotter.renderer
        best, best_d = None, CLICK_PX
        for oid, w in pts.items():
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = math.hypot(dx - x, dy - y)
            if dd < best_d:
                best, best_d = oid, dd
        return (best, best_d) if with_distance else best

    def _pick_points(self) -> dict:
        """The pickable keys and their world places: the bodies drawn (OWNSHIP, the truth's objects when shown, a
        multitrack as one key) and the radar's tracks."""
        if self._global():
            r, _ = sgeo.states_at(self.truth, self.t)
            pts = {(OWNSHIP if i == 0 else oid): r[i] for i, oid in enumerate(self.truth.ids) if np.isfinite(r[i, 0])}
        else:
            pts = dict(getattr(self, "_screen_pts", {}), **{OWNSHIP: np.zeros(3)})
        truth_shown = self._radar_shows_truth()
        if not truth_shown:                           # Radar view: the truth's objects are not drawn, not picked
            pts = {k: q for k, q in pts.items() if k == OWNSHIP}     # (user, 13 December 2026, as the bodies)
        pts.update(getattr(self, "_track_pts", {}))              # the radar's tracks (user, 13 December 2026)
        pts.update(getattr(self, "_link_pts", {}))               # the data link's friendly objects (UL-INFO)
        for key, q in (getattr(self, "_mt_click", {}) if truth_shown else {}).items():   # a multitrack: one
            for oid in key[len(MT_SEL):].split("|"):                                     # target, its members not
                pts.pop(oid, None)
            pts[key] = q
        return pts

    def _body_under(self, x: float, y: float) -> Optional[str]:
        """The celestial body whose disc on screen holds the display point (x, y) (global view; ship view: as drawn
        by "celestial objects"), the nearest to the camera first, but a planet before its moons when the point is on
        both (user, 30 October 2026: a click near a planet and its moons is the planet's); None: none."""
        if self._global():
            at = self._bodies_at()
            keep = set(self._bodies_shown())             # (user, 13 December 2026: a hidden body not picked)
            discs = {name: (at[key], self._body_radius(key)) for name, key in BODY_NAMES.items() if key in keep}
        else:
            discs = {name: getattr(self, "_ship_discs", {})[key] for name, key in BODY_NAMES.items()
                     if self.cb_bodies.isChecked() and key in getattr(self, "_ship_discs", {})}
        ren = self.plotter.renderer
        cam = np.asarray(self.plotter.camera.GetPosition())
        up = np.asarray(self.plotter.camera.GetViewUp(), float)
        hits = []
        for name, (c, rad) in discs.items():
            pc, pe = [], []
            for w, out in ((c, pc), (c + rad * up, pe)):
                ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
                ren.WorldToDisplay()
                out.extend(ren.GetDisplayPoint()[:2])
            if math.hypot(pc[0] - x, pc[1] - y) <= max(math.hypot(pe[0] - pc[0], pe[1] - pc[1]), CLICK_PX):
                hits.append((float(np.linalg.norm(c - cam)), name))
        names = {n for _d, n in hits}
        hits = [h for h in hits if not (BODY_NAMES[h[1]] in MOON_DATA and next(
            (n for n, k in BODY_NAMES.items() if k == MOON_DATA[BODY_NAMES[h[1]]]["planet"]), None) in names)]
        return min(hits)[1] if hits else None

    def _select(self, oid: str) -> None:
        self.select(oid)

    # ------------------------------------------------------------------ the target (user, 1 November 2026)
    def _rows_of(self, key: Optional[str]) -> Optional[np.ndarray]:
        """The truth rows of a selection key (OWNSHIP, an object, a multitrack: its members); None: a celestial body,
        nothing, or bodies absent from this run."""
        if not key or key.startswith(BODY_SEL) or key.startswith(TRACK_SEL) or key.startswith(TRACKS_SEL) \
                or key.startswith(LINK_SEL):
            return None
        tr = self.truth
        ids = key[len(MT_SEL):].split("|") if key.startswith(MT_SEL) else [key]
        rows = [0 if x == OWNSHIP else tr.row(x) for x in ids if x == OWNSHIP or x in tr.ids]
        return np.array(rows, int) if rows else None

    def _on_right_click(self, x: float, y: float) -> None:
        """A right click (not a drag) on a unit other than the one selected: its menu (a body must be selected). TAC
        DISP (MANUAL-ID, MANUAL-CHAR, user 14 December 2026): on a track, its manual classification and
        characterisation menu."""
        if self.truth is not None and self._radar_shows_tracks():   # (RV-5: TAC DISP and RADAR DATA)
            key = self._pick(x, y)
            if key is not None and key.startswith(TRACK_SEL) and key[len(TRACK_SEL):].isdigit():
                many = selected_tracks(self.selected)
                if len(many) > 1 and key in many:      # (B6: a track of the box selection: the menu for all of them)
                    tids = [int(k[len(TRACK_SEL):]) for k in many]
                    QTimer.singleShot(0, lambda: self._classify_menu_many(tids))
                    return
                QTimer.singleShot(0, lambda: self._classify_menu(int(key[len(TRACK_SEL):])))
                return
        if self.truth is None or self.read_only:
            return
        key = self._pick(x, y)
        sel = self._rows_of(self.selected)
        rows = self._rows_of(key)
        target = rows is not None and sel is not None and not np.intersect1d(rows, sel).size
        launch = self.launch_offered and key in self.launch_targets()
        if target or launch:
            QTimer.singleShot(0, lambda: self._target_menu(key, target, launch))   # (out of the interactor's event)

    def launch_targets(self) -> List[str]:
        """DW-4 L1: the truth objects an ownship launch may aim at (ui/common/launch_dialog.launch_targets)."""
        from ui.common.launch_dialog import launch_targets
        return launch_targets(self.sc)

    def live_track_ids(self) -> List[int]:
        """(RV-5) The live radar tracks' numbers (the launch dialog's radar group)."""
        return sorted(int(k[len(TRACK_SEL):]) for k in getattr(self, "_track_rows", {}))

    def _classify_menu(self, tid: int) -> None:
        """MANUAL-ID (user, 14 December 2026): the operator classifies a track by hand (cms.MANUAL_IDENTITIES), or
        removes its manual classification (the CMS's identity back); MANUAL-CHAR (user, 14 December 2026): the
        "Characterisation" submenu beside it, the class by hand (cms.manual_classes()) or its removal (the CMS's
        probabilities back); the engine applies either at its instant (operator_menu_entries). RV-5 (KVL-2): the
        "Launch RV at T0xx" entry on top, greyed while launches are not offered or no round is left; it opens the
        launch window on this track (a live launch at the track's reference)."""
        row = getattr(self, "_track_rows", {}).get(f"{TRACK_SEL}{tid}") or {}
        menu = QMenu(self)
        menu.addSection(track_name(tid))
        fire = menu.addAction(f"Launch RV at {track_name(tid)}")     # (RV-5: functional, the track's number sent)
        from ui.common.launch_dialog import rounds_left
        left = rounds_left(self.sc)
        fire.setEnabled(bool(self.launch_offered) and (left is None or left > 0))
        menu.addSeparator()
        acts = {}
        for title, entries in operator_menu_entries(row).items():
            sub = menu if title == AT_ENTRIES else menu.addMenu(title)
            for text, value, checked, enabled in entries:
                if not value:
                    sub.addSeparator()
                a = sub.addAction(text)
                if value:
                    a.setCheckable(True)
                    a.setChecked(checked)
                a.setEnabled(enabled)
                acts[a] = (title, value if not (title == AT_ENTRIES and checked) else "")
            if title == AT_ENTRIES:
                menu.addSeparator()
        got = menu.exec_(QCursor.pos())
        if got is not None and got is fire:
            self.launch_track_requested.emit([tid])
        elif got in acts:
            title, value = acts[got]
            if title == AT_ENTRIES:
                self.active_tracking_track(tid, value)
            elif title == "Characterisation":
                self.characterise_track(tid, value)
            else:
                self.classify_track(tid, value)

    def _classify_menu_many(self, tids: List[int]) -> None:
        """Box selection (user, 15 December 2026, B6): the track menu applied to every selected track, its title the
        number of tracks; a choice sent to each track's engine as the single menu does. (RV-5: no launch entry: a
        launch has one target, the single track's menu launches.)"""
        rows = [getattr(self, "_track_rows", {}).get(f"{TRACK_SEL}{t}") or {} for t in tids]
        menu = QMenu(self)
        menu.addSection(f"{len(tids)} TRACKS")
        menu.addSeparator()
        acts = {}
        for title, entries in operator_menu_entries_many(rows).items():
            sub = menu if title == AT_ENTRIES else menu.addMenu(title)
            for text, value, checked, enabled in entries:
                if not value:
                    sub.addSeparator()
                a = sub.addAction(text)
                if value:
                    a.setCheckable(True)
                    a.setChecked(checked)
                a.setEnabled(enabled)
                acts[a] = (title, value if not (title == AT_ENTRIES and checked) else "")
            if title == AT_ENTRIES:
                menu.addSeparator()
        got = menu.exec_(QCursor.pos())
        if got in acts:
            title, value = acts[got]
            for tid in tids:
                if title == AT_ENTRIES:
                    self.active_tracking_track(tid, value)
                elif title == "Characterisation":
                    self.characterise_track(tid, value)
                else:
                    self.classify_track(tid, value)

    # ------------------------------------------------------------------ box selection (user, 15 December 2026)
    def _on_box_move(self, obj, _event) -> None:
        """B1: a left drag longer than BOX_SELECT_PX draws the box from the press's place."""
        if self._box0 is None or self.truth is None:
            return
        x, y = obj.GetEventPosition()
        if not self._boxing and math.hypot(x - self._box0[0], y - self._box0[1]) <= BOX_SELECT_PX:
            return
        if self.node.dragging():
            self._box0 = None                          # (a manoeuvre handle's drag keeps the left button)
            return
        self._boxing = True
        self._show_box(self._box0, (x, y))
        self.plotter.render()

    def _on_box_release(self, obj, _event) -> None:
        """B2, B5: the tracks inside the box selected (one: as a click; none: the selection cleared). A box holding
        no track but a single body (OWNSHIP, an object of the truth shown, a multitrack) selects it as a click (user,
        15 December 2026: "la sélection par box doit marcher sur un seul objet")."""
        box0, boxing = self._box0, self._boxing
        self._box0, self._boxing = None, False
        if not boxing or box0 is None:
            return
        self._show_box(None, None)
        keys = self.tracks_in_box(box0, obj.GetEventPosition())
        bodies = [] if keys else self.bodies_in_box(box0, obj.GetEventPosition())
        if len(bodies) > 1:                            # (OWNSHIP inside with an object: the object)
            bodies = [k for k in bodies if k != OWNSHIP]
        if len(bodies) == 1:
            self._select(bodies[0])
            self.picked.emit(bodies[0])                # (the editor's tree follows, as a click)
        elif not keys:
            self._select(None)
        elif len(keys) == 1:
            self._select(keys[0])
        else:
            self._select(TRACKS_SEL + "|".join(k[len(TRACK_SEL):] for k in keys))
        self.plotter.render()

    def bodies_in_box(self, a, b) -> List[str]:
        """The keys of the bodies (not the tracks) drawn inside the display box a-b."""
        x0, x1 = sorted((float(a[0]), float(b[0])))
        y0, y1 = sorted((float(a[1]), float(b[1])))
        ren = self.plotter.renderer
        tracks = set(getattr(self, "_track_pts", {}))
        out = []
        for k, w in self._pick_points().items():
            if k in tracks:
                continue
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, dz = ren.GetDisplayPoint()
            if x0 <= dx <= x1 and y0 <= dy <= y1 and 0.0 <= dz <= 1.0:
                out.append(k)
        return out

    def tracks_in_box(self, a, b) -> List[str]:
        """The track keys drawn inside the display box a-b (B2): a track whose symbol or dot centre is inside, every
        member of a multitrack whose symbol is inside; by track number."""
        x0, x1 = sorted((float(a[0]), float(b[0])))
        y0, y1 = sorted((float(a[1]), float(b[1])))
        ren = self.plotter.renderer

        def inside(w) -> bool:
            ren.SetWorldPoint(float(w[0]), float(w[1]), float(w[2]), 1.0)
            ren.WorldToDisplay()
            dx, dy, dz = ren.GetDisplayPoint()
            return x0 <= dx <= x1 and y0 <= dy <= y1 and 0.0 <= dz <= 1.0
        clusters = getattr(self, "_trk_clusters", [])
        grouped = {k for _q, ks in clusters for k in ks}
        keys = {k for k, w in getattr(self, "_track_pts", {}).items() if k not in grouped and inside(w)}
        for q, ks in clusters:
            if inside(q):
                keys.update(ks)
        return sorted(keys, key=lambda k: int(k[len(TRACK_SEL):]) if k[len(TRACK_SEL):].isdigit() else -1)

    def _show_box(self, a, b) -> None:
        """The box on screen (B3): a dashed outline and a faint fill, in display pixels; a None: hidden."""
        import vtk
        if self._box_actors is not None and not self.plotter.renderer.HasViewProp(self._box_actors[0][1]):
            self._box_actors = None                    # (removed with the scene by a view switch: made again)
        if self._box_actors is None:
            acts = []
            for fill in (True, False):
                poly = vtk.vtkPolyData()
                mapper = vtk.vtkPolyDataMapper2D()
                mapper.SetInputData(poly)
                actor = vtk.vtkActor2D()
                actor.SetMapper(mapper)
                prop = actor.GetProperty()
                prop.SetColor(*[c / 255.0 for c in _rgb(BOX_SELECT_COLOR)])
                prop.SetOpacity(BOX_SELECT_FILL if fill else 1.0)
                prop.SetLineWidth(1.0)
                actor.VisibilityOff()
                self.plotter.renderer.AddViewProp(actor)
                acts.append((poly, actor))
            self._box_actors = acts
        if a is None:
            for _p, actor in self._box_actors:
                actor.VisibilityOff()
            return
        (x0, y0), (x1, y1) = a, b
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        (fpoly, factor), (lpoly, lactor) = self._box_actors
        pts = vtk.vtkPoints()
        for x, y in ring[:4]:
            pts.InsertNextPoint(x, y, 0.0)
        cells = vtk.vtkCellArray()
        cells.InsertNextCell(4)
        for k in range(4):
            cells.InsertCellPoint(k)
        fpoly.SetPoints(pts)
        fpoly.SetPolys(cells)
        fpoly.Modified()
        dpts, dcells, on, off = vtk.vtkPoints(), vtk.vtkCellArray(), 4.0, 3.0    # (dashes of 4 px, 3 px apart)
        for (ax, ay), (bx, by) in zip(ring[:-1], ring[1:]):
            seg = math.hypot(bx - ax, by - ay)
            s = 0.0
            while seg > 0 and s < seg:
                e = min(s + on, seg)
                i0 = dpts.InsertNextPoint(ax + (bx - ax) * s / seg, ay + (by - ay) * s / seg, 0.0)
                i1 = dpts.InsertNextPoint(ax + (bx - ax) * e / seg, ay + (by - ay) * e / seg, 0.0)
                dcells.InsertNextCell(2)
                dcells.InsertCellPoint(i0)
                dcells.InsertCellPoint(i1)
                s = e + off
        lpoly.SetPoints(dpts)
        lpoly.SetLines(dcells)
        lpoly.Modified()
        factor.VisibilityOn()
        lactor.VisibilityOn()

    def classify_track(self, tid: int, identity: str) -> None:
        """MANUAL-ID: the classification sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "classify"):
            self.radar.classify(int(tid), identity or None)

    def active_tracking_track(self, tid: int, value: str) -> None:
        """(User, 15 December 2026) Force / Prohibit Active Tracking sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "active_tracking"):
            self.radar.active_tracking(int(tid), value or None)

    def characterise_track(self, tid: int, cls: str) -> None:
        """MANUAL-CHAR: the characterisation sent to the radar's engine ("" removes it)."""
        if hasattr(self.radar, "characterise"):
            self.radar.characterise(int(tid), cls or None)

    def _target_menu(self, key: str, target: bool = True, launch: bool = False) -> None:
        """A body's menu: "Define as target" (a body selected, the one clicked another); DW-4 L1 (user, 16 December
        2026): "Launch RV at <object>" on a truth object an ownship launch may aim at, when the Player offers launches
        (launch_offered), the launch dialog opened on it (launch_requested)."""
        menu = QMenu(self)
        define = menu.addAction("Define as target") if target else None
        fire = menu.addAction(f"Launch RV at {key}") if launch else None
        got = menu.exec_(QCursor.pos())
        if got is not None and got is define:
            self.define_target(key)
        elif got is not None and got is fire:
            self.launch_requested.emit(key)

    def define_target(self, key: Optional[str]) -> None:
        """The target (one at a time: it replaces the former one): a unit, or a multitrack, whose members are the ones
        of its planned path."""
        self.target_key = key
        self._draw_frame()

    def _track(self, rows: np.ndarray) -> Tuple[np.ndarray, np.ndarray, object]:
        """The planned path of rows on the truth's records, (n_t, 3) km and km/s, their mean for several (as the
        multitrack's path is drawn), the manoeuvre node's real-time preview from its start on when the node's body is
        one of them; and that preview (None: none)."""
        tr = self.truth
        r, v = tr.r_km[:, rows].copy(), tr.v_kms[:, rows].copy()
        pre = None
        row = self.node.row() if self.node.replaces_path else None   # (RTT-5a2: a live draft changes no value)
        at = np.flatnonzero(rows == row) if row is not None else ()
        if len(at):
            pre = self.node._preview()
            if pre is not None:
                late = tr.t_s >= pre["t0"]
                for c in range(3):
                    r[late, at[0], c] = np.interp(tr.t_s[late], pre["ts"], pre["r"][:, c])
                    v[late, at[0], c] = np.interp(tr.t_s[late], pre["ts"], pre["v"][:, c])
        whole = [np.arange(len(rows))]
        return _group_mean(r, whole)[:, 0], _group_mean(v, whole)[:, 0], pre

    def _mark_at(self, t: float, q: np.ndarray) -> np.ndarray:
        """A place of the central body's frame at the time t as the view draws the planned paths."""
        if self._global():
            return np.asarray(q, float)
        q = (q - sgeo.states_at(self.truth, t)[0][0]) @ self._view_axes(min(t, self.t_known()))
        return self._to_plane(q[None])[0] if self._full_projection() else q

    def _glyph(self, name: str, q: np.ndarray, shape: tuple, px: float, **style) -> None:
        """The polyline shape (points in half widths, a NaN point lifts the pen) at each of the points q, px on screen
        and facing the camera, kept so by the camera changes (_place_symbols)."""
        q = np.asarray(q, float)
        self._glyphs[name] = (q, shape, px)
        cuts = [-1] + [n for n, p in enumerate(shape) if p[0] != p[0]] + [len(shape)]
        one = [np.arange(a + 1, b) for a, b in zip(cuts, cuts[1:]) if b - a > 2]
        lines = np.concatenate([np.r_[len(s), s + n * len(shape)] for n in range(len(q)) for s in one])
        self._poly(name, self._glyph_pts(q, shape, px), lines=lines, **style)

    def _glyph_pts(self, q: np.ndarray, shape: tuple, px: float) -> np.ndarray:
        c = self._sym_corners(q, px).reshape(-1, 4, 3)
        mid, right, up = 0.5 * (c[:, 0] + c[:, 2]), 0.5 * (c[:, 1] - c[:, 0]), 0.5 * (c[:, 3] - c[:, 0])
        s = np.nan_to_num(np.array(shape, float))
        return (mid[:, None] + s[None, :, 0, None] * right[:, None] + s[None, :, 1, None] * up[:, None]).reshape(-1, 3)

    def _target_pt(self, rows: np.ndarray) -> Optional[np.ndarray]:
        """Where the view draws the target: its multitrack, or its members' mean."""
        key = self.target_key
        ids = key[len(MT_SEL):].split("|") if key.startswith(MT_SEL) else [key]
        if ids[0] in getattr(self, "_mt_of", {}):
            return np.asarray(self._mt_of[ids[0]], float)
        if self._global():
            pts = sgeo.states_at(self.truth, self.t)[0][rows]
        else:
            shown = getattr(self, "_screen_pts", {})
            pts = np.array([np.zeros(3) if x == OWNSHIP else shown.get(x, np.full(3, np.nan)) for x in ids])
        pts = pts[np.isfinite(pts[:, 0])]
        return pts.mean(axis=0) if len(pts) else None

    def _rgb_text(self, row: int) -> str:
        return "#%02x%02x%02x" % tuple(int(x) for x in self._row_rgb[row])

    def _encounter_planes(self, sel: np.ndarray, tgt: Optional[np.ndarray], tracks: tuple) -> tuple:
        """(orbit normals of the selected path and of the target's, its passages through the equator and through the
        target's plane at the same instant), kept while the run, the pair and the node's preview stay."""
        r_a, v_a, pre_a, r_b, v_b, pre_b = tracks
        tr = self.truth
        pair = None if tgt is None else tgt.tobytes()
        c = getattr(self, "_enc_cache", None)
        if (c is None or c[0] is not tr or c[1] != sel.tobytes() or c[2] != pair or c[3] is not pre_a
                or c[4] is not pre_b):
            n_a = enc.orbit_normal(r_a, v_a)
            n_b = None if tgt is None else enc.orbit_normal(r_b, v_b)
            c = self._enc_cache = (tr, sel.tobytes(), pair, pre_a, pre_b, n_a, n_b,
                                   enc.crossings(tr.t_s, r_a, tr.body.equator()[:, 2]),
                                   [] if tgt is None else enc.crossings(tr.t_s, r_a, n_b))
        return c[5:]

    def _node_marks(self, name: str, found: list, label: str, angle, color: str, up: tuple, down: tuple,
                    at: list, texts: list) -> None:
        """The nodes found drawn on the planned path, ascending as up and descending as down, with their texts."""
        for shape, asc in ((up, True), (down, False)):
            now = [x for x in found if x.ascending == asc]
            if now:
                q = np.array([self._mark_at(x.t_s, x.r_km) for x in now])
                self._glyph(f"{DYN}{name}{int(asc)}", q, shape, MARK_PX, color=color, line_width=2)
                at.append(q)
                side, what = "Ascending" if asc else "Descending", "inclination" if label == "equator" else "plane angle"
                texts.extend(f"{side} node ({label})\n{what} {angle(x):.2f} deg\nin {x.t_s - self.t:.0f} s" for x in now)

    def _draw_encounter(self) -> None:
        """The target's four bars; on the planned path of the selected body its next passages through the equator of
        the central body and, with a target, through the target's plane at the same instant (where a plane change
        aligns the two) with the planes' angle; the closest approach of the two bodies at one instant marked on both
        paths. They follow the manoeuvre node at each of its changes (_track)."""
        tgt = self._rows_of(self.target_key)
        if tgt is not None:
            q = self._target_pt(tgt)
            if q is not None:
                self._glyph(f"{DYN}target", q[None], TARGET_BARS, TARGET_PX, color=self._rgb_text(tgt[0]), line_width=3)
        sel = self._rows_of(self.selected)
        if sel is None or not self.cb_planned.isChecked() or self.read_only:   # (no orbital nodes in the mission
            return                                                          # preparation; user, 11 November 2026)
        if tgt is not None and np.intersect1d(sel, tgt).size:
            tgt = None                                 # (the target selected: no pair)
        tr = self.truth
        r_a, v_a, pre_a = self._track(sel)
        r_b, v_b, pre_b = self._track(tgt) if tgt is not None else (None, None, None)
        n_a, n_b, equator, nodes = self._encounter_planes(sel, tgt, (r_a, v_a, pre_a, r_b, v_b, pre_b))
        at, texts = [], []
        color = self._rgb_text(sel[0])                # the nodes in the colour of the path they lie on
        if self._global() or 0 not in sel:            # (the ship view draws no path of its own for OWNSHIP)
            self._node_marks("eqnode", enc.next_nodes(equator, self.t), "equator",
                             lambda x: enc.angle_deg(n_a[x.k], tr.body.equator()[:, 2]), color, EQ_NODE_UP, EQ_NODE_DOWN,
                             at, texts)
            self._node_marks("tgnode", enc.next_nodes(nodes, self.t), "target plane",
                             lambda x: enc.angle_deg(n_a[x.k], n_b[x.k]), color, NODE_UP, NODE_DOWN,
                             at, texts)
        cpa = None if tgt is None else enc.closest_approach(tr.t_s, r_a, v_a, r_b, v_b, self.t)
        if cpa is not None:
            ends = [(row, q, tag) for row, q, tag in ((sel, cpa.r_a_km, "a"), (tgt, cpa.r_b_km, "b"))
                    if self._global() or 0 not in row]
            for row, q, tag in ends:
                self._glyph(f"{DYN}cpa_{tag}", self._mark_at(cpa.t_s, q)[None], CPA_CROSS, MARK_PX,
                            color=self._rgb_text(row[0]), line_width=2)
            if ends:
                over, under = ("", "") if cpa.reached else ("> ", "< ")
                at.append(self._mark_at(cpa.t_s, ends[0][1])[None])
                texts.append(f"Closest approach\ndistance {under}{_dist_text(cpa.range_km)}\n"
                             f"in {over}{cpa.t_s - self.t:.1f} s\nrelative speed {cpa.v_rel_kms:.3f} km/s")
        if at:
            self._databox(f"{DYN}encounter", np.concatenate(at), texts)

    def _show_multitrack_info(self, ids: List[str]) -> None:
        """A multitrack clicked (user, 29 October 2026): its number, identity and class, then each member and its
        range to OWNSHIP (zoom in to tell them apart)."""
        tr = self.truth
        ids = [x for x in ids if x in tr.ids]
        if not ids:
            self._set_info("")
            return
        r, _v = sgeo.states_at(tr, self.t)
        i0 = tr.row(ids[0])
        ident, cls = self._row_ident[i0], tr.classes[i0]
        lines = [_kv("name", f"{len(ids)} x {cls}"), _kv("characterisation", cls), _kv("classification", ident),
                 _kv("time", f"{self.t:.2f} s"), _kv("members", "range")]
        for oid in ids:
            d = r[tr.row(oid)] - r[0]
            lines.append(_kv(oid, _dist_text(float(np.linalg.norm(d))) if np.isfinite(d[0]) else "not there"))
        self._set_info("\n".join(lines), symbol_path(ident, cls, multi=True))

    def _show_track_info(self, key: str) -> None:
        """A radar track's Info (user, 13 December 2026): what the radar and the CMS know of it, never Truth."""
        t = getattr(self, "_track_rows", {}).get(key)
        if t is None:
            # (TM-1, D13) a track merged into another (one object): which one
            tid = key[len(TRACK_SEL):]
            into = next((o for o in getattr(self, "_track_rows", {}).values()
                         if any(str(m[0]) == tid for m in (o.get("merged") or []))), None)
            state = f"merged into {track_name(into['track'])}" if into is not None else "no longer held"
            self._set_info("\n".join([_kv("track", track_name(tid) if tid.isdigit() else tid), _kv("state", state)]))
            return
        r, v = np.asarray(t["_r"], float), np.asarray(t["_v"], float)
        rng = float(np.linalg.norm(r))
        u = r / max(rng, 1e-12)
        az = math.degrees(math.atan2(u[1], u[0])) % 360.0
        el = math.degrees(math.asin(max(-1.0, min(1.0, float(u[2])))))
        lines = [_kv("track", track_name(t["track"])), _kv("mode", track_mode_name(t["mode"]) + {"force": " (FORCED)", "prohibit": " (AT PROHIBITED)"}.get(t.get("at_op") or "", "")), _kv("level", f"L{t['level']}"),
                 _kv("sector", str(t.get("sector", ""))), _kv("updates", f"{t.get('updates', 0)}"),
                 _kv("age", f"{self.t - float(t.get('t_born_s', self.t)):.1f} s"),
                 _kv("range", f"{rng:.1f} km (sigma {float(t.get('sigma_r_km', float('nan'))):.2f} km)"),
                 _kv("azimuth / elevation", f"{az:.2f} / {el:+.2f} deg (sigma {float(t['sigma_deg']):.3f} deg)"),
                 _kv("range rate", f"{1e3 * float(u @ v):+.0f} m/s"),
                 _kv("relative speed", f"{float(np.linalg.norm(v)):.3f} km/s"),
                 _kv("classification", f"{t.get('identity') or 'pending'}" + (" (system: ORT)" if t.get("ort") else
                                                                              " M (operator)" if t.get("manual")
                                                                              else " (CMS)")),
                 _kv("characterisation", _char_text(t))]
        ch = t.get("char") or {}
        for k_, lab in (("rcs_s", "RCS S"), ("rcs_ku", "RCS Ku")):    # (mean, spread, measures)
            m_ = ch.get(k_)
            if m_ and m_[0] is not None:
                lines.append(_kv(lab, f"{m_[0]:.1f} dBsm" + (f" (spread {m_[1]:.1f} dB" if m_[1] is not None else " (")
                                 + f", {m_[2]} measures)"))
        if ch.get("manoeuvre_z") is not None:
            lines.append(_kv("manoeuvre z", f"{float(ch['manoeuvre_z']):.2f}"))
        if t.get("link") is None and not t.get("ort"):  # (UL-CORR) why this track is not associated with a link object
            lt_, why = t.get("link_test"), t.get("link_why")
            if why:
                lines.append(_kv("link test", why))
            elif lt_ is not None:
                n_, m_, thr_, dp_, dv_, st_, cy_ = lt_[:7]
                mp_, mv_ = lt_[7:9]
                lines.append(_kv("link test", f"LNK {int(n_):02d} " + (f"chi2 {m_:.1f}/{thr_:.1f} (p {mp_:.1f} v {mv_:.1f})" if m_ is not None
                                 else f"too far (>{thr_:.1f})") + f" dp {dp_:.2f} km dv {1e3 * dv_:.0f} m/s {int(st_)}/{int(cy_)}"))
        if t.get("link_level"):                        # (UL-LEVEL N10) the level its live link carries, imposed
            lines.insert(1, _kv("level", f"L{int(t['link_level'][0])} (from LNK {int(t['link_level'][1]):02d})"))
        if t.get("link") is not None:                  # (UL-CORR, user 16 December 2026)
            lines.insert(1, _kv("link", f"LNK {int(t['link']):02d} (uplink: its state and identity are the link's)"))
        elif t.get("link_kept"):                       # (UL-KEEP K8) the identity a link gave it, kept after the link stopped
            id_, n_, tl_ = t["link_kept"]
            lines.insert(1, _kv("link", f"identity from LNK {int(n_):02d} ({id_}, last message "
                                        f"{max(0.0, float(t.get('t_s', tl_)) - float(tl_)):.0f} s ago)"))
        if t.get("ort"):                               # (ORT, user 16 December 2026)
            lines.insert(1, _kv("own RV track", f"ORT {t.get('ort_info') or ''}".rstrip()   # (ORT-H D1: its state)
                                + " (an RV the ownship fired: its level, identity and class the system's)"))
        if t.get("observable") is False:               # (no face can point at it: coasting on its prediction)
            lines.append(_kv("observable", "no (no face can point at it: coasting, no Ku update)"))
        if t.get("manoeuvre"):                         # (TM-1, D13) a manoeuvre detected by the radar, held
            lines.append(_kv("manoeuvre", "detected (gates widened)"))
        for m_ in t.get("merged") or []:               # (TM-1, D13) the duplicates merged into it
            lines.append(_kv("merged", f"{track_name(m_[0])} at {float(m_[1]):.1f} s"))
        probs = t.get("class_probs") or {}
        if probs:
            top = sorted(probs.items(), key=lambda kv: -kv[1])[:4]
            lines.append(_kv("classes (operator)" if t.get("class_manual") else "classes (CMS)",
                             "  ".join(f"{c} {p_:.2f}" for c, p_ in top)))
        self._set_info("\n".join(lines))

    def _show_link_info(self, key: str) -> None:
        """(UL-INFO, user 16 December 2026) Info of a friendly object received through the data link: the fields of its
        last message (instant, age, frame, position and velocity with their sigmas, identity) and, from its position
        carried to the instant shown, range, azimuth / elevation and relative speed in the ship's axes. The message
        only, never the truth."""
        n = int(key[len(LINK_SEL):]) if key[len(LINK_SEL):].isdigit() else -1
        name = f"LNK {n:02d}"
        msgs = self.radar.uplink() if hasattr(self.radar, "uplink") else {}
        m = msgs.get(n)
        if m is None or m.get("kind") != "state":
            self._set_info("\n".join([_kv("link", name), _kv("state", "no longer held")]))
            return
        t_now = float(min(self.t, self.t_known()))
        dt = t_now - float(m["t_s"])
        mate = next((o for o in getattr(self, "_track_rows", {}).values() if o.get("link") == n), None)
        r_s, v_s = sgeo.states_at(self.truth, t_now)
        m_now = self.truth.attitude("ship", t_now)
        r_in, v_in = np.asarray(m["r_km"], float), np.asarray(m["v_kms"], float)
        r = (r_in + dt * v_in - r_s[0]) @ m_now                # (ship's axes, the received state carried to t_now)
        v = (v_in - v_s[0]) @ m_now
        rng = float(np.linalg.norm(r))
        u = r / max(rng, 1e-12)
        az = math.degrees(math.atan2(u[1], u[0])) % 360.0
        el = math.degrees(math.asin(max(-1.0, min(1.0, float(u[2])))))
        sr, sv_ = m.get("sigma_r_km"), m.get("sigma_v_kms")
        lines = [_kv("link", name), _kv("message", f"{m.get('kind')} at {float(m['t_s']):.1f} s ({dt:.1f} s ago)"),
                 _kv("radar track", track_name(mate["track"]) if mate is not None else "none (not associated)"),
                 _kv("frame", str(m.get("frame"))),
                 _kv("identity", str(m.get("identity") or "pending") + " (sent)"),
                 _kv("level", (f"L{int(m['level'])} (sent)" if m.get("level") is not None else "none sent")),   # (UL-LEVEL)
                 _kv("position x/y/z", " / ".join(f"{a:.3f}" for a in r_in) + " km"
                     + (f" (sigma {float(sr):.3f} km)" if sr is not None else "")),
                 _kv("velocity x/y/z", " / ".join(f"{a:.5f}" for a in v_in) + " km/s"
                     + (f" (sigma {float(sv_):.5f} km/s)" if sv_ is not None else "")),
                 _kv("range", f"{rng:.1f} km"),
                 _kv("azimuth / elevation", f"{az:.2f} / {el:+.2f} deg"),
                 _kv("range rate", f"{1e3 * float(u @ v):+.0f} m/s"),
                 _kv("relative speed", f"{float(np.linalg.norm(v)):.3f} km/s")]
        self._set_info("\n".join(lines))

    def _show_tracks_info(self, keys: List[str]) -> None:
        """Box selection's Info (user, 15 December 2026, B4): the number of tracks, then each track's name, adopted
        classification and shown characterisation (the radar's and the CMS's, never Truth)."""
        rows = getattr(self, "_track_rows", {})
        lines = [f"{len(keys)} TRACKS"]
        for k in keys:
            t = rows.get(k)
            tid = k[len(TRACK_SEL):]
            name = track_name(tid) if tid.isdigit() else tid
            lines.append(_kv(name, f"{t.get('identity') or 'pending'}  {_char_text(t)}" if t is not None
                             else "no longer held"))
        self._set_info("\n".join(lines))

    def _set_info(self, text: str, icon: Optional[str] = None) -> None:
        """The information on the selected body, in the Info box of the side column (empty: no body chosen); icon:
        the object's symbol, beside its name."""
        self.info.setPlainText(text)
        self.info.set_icon(icon)

    def show_info_of(self, provider: Optional[Callable[[], str]]) -> None:
        """Info on a thing that is not a body of the view (a launch cell): provider() its rows, asked at each frame;
        no body stays selected; None: nothing. A body selected afterwards replaces it."""
        self.select(None)
        self.custom_info = provider
        self._show_info()

    def _show_info(self) -> None:
        if self.custom_info is not None:
            self._set_info(self.custom_info())
            return
        if self.truth is None or not self.selected:
            self._set_info("")
            return
        if self.selected == OWNSHIP:
            self._show_ship_info()
            return
        if self.selected.startswith(BODY_SEL):
            self._show_body_info(self.selected[len(BODY_SEL):])
            return
        if self.selected.startswith(MT_SEL):
            self._show_multitrack_info(self.selected[len(MT_SEL):].split("|"))
            return
        if self.selected.startswith(TRACKS_SEL):
            self._show_tracks_info(selected_tracks(self.selected))
            return
        if self.selected.startswith(TRACK_SEL):
            self._show_track_info(self.selected)
            return
        if self.selected.startswith(LINK_SEL):
            self._show_link_info(self.selected)
            return
        if self.selected not in self.g.ids:
            self._set_info("")
            return
        tr, g = self.truth, self.g
        i, j, k = tr.row(self.selected), g.ids.index(self.selected), self._k()

        r, v = self._live_rv(*sgeo.states_at(tr, self.t))   # (live while a manoeuvre is edited)
        if not np.isfinite(r[i, 0]):
            self._set_info("\n".join([_kv("name", self.selected), _kv("characterisation", g.classes[j]),
                                      _kv("time", f"{self.t:.2f} s"), _kv("state", "not there at t")]),
                           self._row_symbol(i))
            return
        los = r[i] - r[0]
        rng = float(np.linalg.norm(los))
        rr = 1e3 * float(los @ (v[i] - v[0])) / rng
        d = (los / rng) @ tr.attitude("ship", self.t)
        f, w, _, _ = opt.face_of(d[0], d[1], d[2])
        f = int(f)
        ident = scn.identity_of(self.sc, self.selected, tr.group_of[i] or None)
        occ = g.occulted_by[k, j]
        # short labels (user): charact. = characterisation (class), classif. = classification (identity)
        lines = [_kv("name", self.selected), _kv("characterisation", g.classes[j]), _kv("classification", ident),
                 _kv("time", f"{self.t:.2f} s")]
        lines += self._datalink_lines(self.selected, tr.group_of[i] or None)
        lines += self._orbit_lines(r[i], v[i])
        lines += [_kv("range", f"{rng:.3f} km"), _kv("range rate", f"{rr:+.1f} m/s")]
        lines += self._cpa_lines(i, j)                # closest approach to OWNSHIP (user, 29 October 2026)
        lines.append(_kv("radar face", f"F{f + 1}" if f >= 0 else "none"))
        if f >= 0:
            lines.append(_kv("angle off the face axis", f"{math.degrees(math.acos(min(1.0, float(w)))):.2f} deg"))
        lines += [_kv("recorded at", f"{g.t_s[k]:.1f} s"), _kv("aspect", _aspect_text(g.aspect_deg[k, j], *(a[j] for a in self._el_az(k)))),
                  _kv("radar cross section (S band)", f"{g.rcs_s_dbsm[k, j]:.1f} dBsm"), _kv("radar cross section (Ku band)", f"{g.rcs_ku_dbsm[k, j]:.1f} dBsm"),
                  _kv("cross section from", (f"table {g.rcs_file[j]}" if j < len(g.rcs_file) and g.rcs_file[j]
                                             else "class model")),
                  _kv("hidden by", g.body_names[occ] if occ >= 0 else "no")]
        if np.isfinite(g.block_loss_db[k, j]):
            lines += [_kv("masked by the ship", "yes" if g.masked[k, j] else "no"),
                      _kv("loss through the ship", f"{max(0.0, float(g.block_loss_db[k, j])):.2f} dB / pass")]
        self._set_info("\n".join(lines), self._row_symbol(i))           # its symbol beside its name

    def _datalink_lines(self, oid: str, group: Optional[str]) -> List[str]:
        """(Data link D9, user 16 December 2026) A receiver of the ship's link (sim/datalink.receives): the tracks it
        holds and how long ago the last message received was sent (user, 16 December 2026), while the radar plays."""
        fn = getattr(self.radar, "datalink", None)
        got = fn() if fn is not None else None
        if got is None:
            return []
        from sim.datalink import receives
        if not receives(self.sc, oid, group):
            return []
        n, t_last = got                           # (t_last: the sent instant of the last message received)
        ago = max(0.0, float(self.t) - float(t_last)) if t_last is not None else None
        return [_kv("data link", f"{int(n)} tracks" + (f", last message {ago:.1f} s ago" if ago is not None
                                                        else ", nothing received"))]

    def _cpa(self, i: int, j: int) -> Optional[Tuple[float, float, bool]]:
        """The closest approach to OWNSHIP from t on (user, 29 October 2026): (its time, its range km, reached in the
        run: False when the object is still closing at the run's end). The recorded ranges give the instant, refined
        between its neighbours on the interpolated states (golden section); kept while t stays before it."""
        c = getattr(self, "_cpa_cache", {}).get(i)
        if c is not None and c[0] <= self.t <= c[1]:
            return c[2]
        g, tr = self.g, self.truth
        fut = np.flatnonzero(g.t_s >= self.t)
        rr = g.range_km[fut, j] if len(fut) else np.empty(0)
        ok = np.isfinite(rr)
        if not ok.any():
            return None
        ia = int(fut[np.flatnonzero(ok)[int(np.argmin(rr[ok]))]])

        def rng(t: float) -> float:
            r, _ = sgeo.states_at(tr, t)
            d = float(np.linalg.norm(r[i] - r[0]))
            return d if np.isfinite(d) else math.inf

        a = max(self.t, float(g.t_s[max(ia - 1, 0)]))
        b = min(self.t_known(), float(g.t_s[min(ia + 1, len(g.t_s) - 1)]))
        q = (math.sqrt(5.0) - 1.0) / 2.0
        x1, x2 = b - q * (b - a), a + q * (b - a)
        f1, f2 = rng(x1), rng(x2)
        for _ in range(CPA_REFINE_ITER):
            if b - a < 1e-6:
                break
            if f1 <= f2:
                b, x2, f2 = x2, x1, f1
                x1 = b - q * (b - a)
                f1 = rng(x1)
            else:
                a, x1, f1 = x1, x2, f2
                x2 = a + q * (b - a)
                f2 = rng(x2)
        cands = [(rng(x), x) for x in (a, b, 0.5 * (a + b))] + [(rng(float(g.t_s[ia])), float(g.t_s[ia]))]
        d, t_cpa = min(cands)
        reached = not (ia == len(g.t_s) - 1 and np.isfinite(g.range_rate_mps[ia, j]) and g.range_rate_mps[ia, j] < 0)
        res = (max(t_cpa, self.t), d, reached)
        self._cpa_cache = getattr(self, "_cpa_cache", {})
        self._cpa_cache[i] = (min(self.t, t_cpa), t_cpa, res)
        return res

    def _cpa_lines(self, i: int, j: int) -> List[str]:
        """The Info rows of the closest approach: time before it, its range (live while a manoeuvre of this body or
        of OWNSHIP is edited)."""
        lt = self._live_track()
        if lt is not None and lt[0] in (0, i):
            t_c, d_c, ok = self._cpa_now()
            c = (float(t_c[i - 1]), float(d_c[i - 1]), bool(ok[i - 1])) if np.isfinite(t_c[i - 1]) else None
        else:
            c = self._cpa(i, j)
        if c is None:
            return []
        t_cpa, d, reached = c
        dist = _dist_text(d)
        if not reached:                               # still closing at the run's end
            return [_kv("closest approach in", f"> {t_cpa - self.t:.1f} s (after the end)"),
                    _kv("closest distance", f"< {dist}")]
        return [_kv("closest approach in", f"{t_cpa - self.t:.1f} s" if t_cpa > self.t + 1e-6 else "now (receding)"),
                _kv("closest distance", dist)]

    def _orbit_lines(self, r: np.ndarray, v: np.ndarray) -> List[str]:
        """The state and the orbital elements in the central body's equatorial axes (user, 1 November 2026)."""
        body = self.truth.body
        r, v = r @ body.equator(), v @ body.equator()
        el = prop.state_to_elements(r, v, body.mu)
        return (_vec_lines("position", r, "km", 3) + _vec_lines("velocity", v, "km/s", 5) +
                [_kv("reference frame", f"{body.name} equator"), _kv("semi-major axis", f"{el['a_km']:.3f} km"),
                 _kv("eccentricity", f"{el['e']:.6f}"), _kv("inclination", f"{el['i_deg']:.3f} deg"),
                 _kv("longitude of ascending node", f"{el['raan_deg']:.3f} deg"),
                 _kv("argument of periapsis", f"{el['argp_deg']:.3f} deg"),
                 _kv("true anomaly", f"{el['nu_deg']:.3f} deg")])

    def _show_body_info(self, name: str) -> None:
        """A celestial body's facts (assets/celestial_info.json), one per line, and nothing else (user)."""
        self._set_info("\n".join(body_info_lines(name)))

    def side_width(self) -> int:
        """px: the options column just wide enough for the view's options."""
        return max(self.view_panel.sizeHint().width(), self._keys_need())

    def _tall_keys(self) -> None:
        """U1-U2 (user, 15 December 2026): the "3D view" column's keys (the views, Recenter view, the switches)
        VIEW_KEY_H times the standard key's height, their widths kept; the TAC DISP SIZE / HMI SIZE / DURATION
        strips (their legends and fields) keep theirs."""
        if not uc.Toggle.BUTTON:
            return
        h = round(VIEW_KEY_H * uc.std_key_size().height())
        keys = list(self.view_buttons.values()) + [self.bt_recentre] + self.view_panel.findChildren(uc.Toggle)
        for b in keys:
            b.setProperty("key_height_factor", VIEW_KEY_H)   # (kept by the theme's standard size, chrome)
            b.setFixedHeight(h)

    def _keys_need(self) -> int:
        """px: the mission look, the options' two key columns (the view keys stacked, UI SIZE two keys wide: user
        13 December 2026), the grid's spacing and the panel's margins added; 220 otherwise."""
        if not uc.Toggle.BUTTON:
            return 220
        lay = self.view_panel.layout()
        m = lay.contentsMargins() if lay else None
        return 2 * uc.std_key_size().width() + 8 + (m.left() + m.right() if m else 0) + 6   # (spacing 8, frame 2 x 3)

    def info_width(self) -> int:
        """px: the Info column just wide enough for the widest Info rows (the bodies' facts, INFO_WIDEST)."""
        lines = [x for b in BODY_NAMES for x in body_info_lines(b)] + list(INFO_WIDEST)
        return self.info.needed_width(lines) + 24

    def _show_ship_info(self) -> None:
        tr, g = self.truth, self.g
        r, v = self._live_rv(*sgeo.states_at(tr, self.t))   # (live while a manoeuvre is edited)
        m = tr.attitude("ship", self.t)
        w = engine.ship_rate_dps(tr, self.t)
        k = self._k()
        alt = float(np.linalg.norm(r[0])) - tr.body.radius_km
        lines = [_kv("name", self.own_name()), _kv("classification", OWNSHIP_IDENTITY), _kv("time", f"{self.t:.2f} s")]
        lines += self._orbit_lines(r[0], v[0])
        lines += [_kv("altitude", f"{alt:.1f} km"),
                  _kv("speed", f"{1e3 * float(np.linalg.norm(v[0])):.1f} m/s")]
        lines += _vec_lines("nose direction", m[:, 2] @ tr.body.equator(), "", 4)    # the ship's Z axis, body equator
        lines += _vec_lines("turn rate", w, "deg/s", 3)                         # ship frame
        lines += [_kv("turn rate", f"{float(np.linalg.norm(w)):.3f} deg/s"), _kv("recorded at", f"{g.t_s[k]:.1f} s"),
                  _kv("Sun hidden", f"{100.0 * float(g.ship_shadow[k]):.0f} %")]
        self._set_info("\n".join(lines), symbol_path("ownship", None))
