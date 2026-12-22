#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SIM_VIEW -- the 3D views and the playback of a run (a truth record and its geometry), with the radar's picture over
them. One class, SimView, used by three applications (so code idle in one of them is often live in another):

  Radar Mission Player   (ui/gui/player_window.py)  editable view, radar layer on (ui/common/radar_layer.py: the engine
                         process, its plots, tracks, beams, RADAR STATUS), the truth propagated live (RTT-4: the shared
                         record followed by grow_run, incremental while it only grows), the view keys TRUTH / RADAR DATA /
                         TAC DISP, the tactical display (symbols, multitracks, manual classification menu, RV launch),
                         the ownship's live manoeuvres (maneuver_node, U6 marks);
  Scenario Editor        (ui/common/scenario_tab.py) the scenario's approximate preview (sim/preview) at each valid
                         change, a node drag previewed in a background thread (_PreviewWorker), the real computation
                         (sim/run, a separate process) and the journals ("Record run...", "Open run...");
  Mission Preparation    (ui/common/scene_view.py)   read_only: a run looked at, never edited; the range gauge
                         (range_gauge, cost profiles polled), the "played only" volumes (played_only).

Views (VIEWS): global (inertial, around the central body: the bodies at their true places, textured and lit by the
Sun, their orbits, the paths and event marks), ship (the ship's frame, 1:1 in km, range rings, the ship model and the
mission volumes) and orbital (the local orbital frame); one set of display options common to the three
([tool.display.view_common]), each view its own camera.

Playback: _tick at tool.display.sim_fps, one render per frame (the Qt repaint, _render), at least MIN_IDLE_MS left to
the event loop; with the radar, the clock is the engine's instant and the volumes are rebuilt at most every
scene_view.PLAY_HEAVY_S (turned with their frames in between).

Sections of the class, in file order: construction; the preview and the real computation (Editor); show_run /
grow_run and time; the radar layer's drawing (start / stop / reset, plots, tracks and trails, uplink, beams, RADAR
STATUS, hold lines, pace); events; view modes and profiles; rebuild and celestial bodies; camera (clipping, log depth,
zoom bounds, follow); ship model and mission volumes; paths, coasts and range rings; dynamic actors (_poly, _surface,
symbols, labels, data boxes); closest approaches; frames (_draw_frame, _frame_global, _frame_ship); volumes' build
(background meshes, LRU caches); picking and menus; encounter planning; the Info panel.

The positions are interpolated at each frame (Hermite, truth.geometry.states_at_many, only the rows needed); the face,
aspect and RCS read from the geometry at the nearest record. The radar's estimates are drawn from the radar layer
only, never from the truth (the truth is the TRUTH key's debug view).
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple
import numpy as np
import pyvista as pv
from PyQt5.QtCore import QProcess, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QButtonGroup, QMenu, QToolButton, QComboBox, QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QShortcut, QVBoxLayout, QWidget,
)
from PyQt5.QtGui import QCursor, QKeySequence
from pyvistaqt import QtInteractor
from radar.rf import geometry as cgeo
from infra.params import P
from ui.common import camera_util as cu, controls as uc, radar_layer as rl, view3d as v3
from ui.common.player_perf import Timed
from ui import theme
from truth import engine, geometry as sgeo, propagate as prop, scenario as scn
from ui.theme.tokens import VIEW_TEXT_PX as _TEXT_PX
from ui.common.track_names import track_name
from ui.common.simview.constants import AUTO_RENDER_HZ
from ui.common.simview.constants import (
    BG_COLOR, CENTRAL, DATA_FONT, DYN, IDENTITY_COLORS, MESH_CACHE_MAX, MESH_RES_DEG, NEAR_TOL, PATH_STRIDE_REGROW,
    PLAY_BAR_LIFT_PX, PLAY_BUTTON_PX, RADAR_KEYS_AT_START, SHIP_COLOR, SPEEDS, TEXT_COLOR, TRACK_SEL, UI_SCALE_START,
    VIEWS, VIEW_COLORS, VIEW_OWN_KEYS, VIEW_PROFILES,
)
from ui.common.simview.util import (
    _LRU, _Labels, _dispose, _group_mean, _near_camera_precision, _pair, _path_stride, _rgb, _row, _rows_at,
    _set_points, _span_text, _title, _value_box, _view_button_style,
)
from ui.common.simview.celestial import prefetch_maps, stop_prefetch
from ui.common.simview.workers import _PreviewWorker
from ui.common.simview.texts import AT_ENTRIES, operator_menu_entries, operator_menu_entries_many, shown_ship_name
from ui.common.simview.editor import EditorMixin
from ui.common.simview.playback import PlaybackMixin
from ui.common.simview.radar_view import RadarViewMixin
from ui.common.simview.radar_draw import RadarDrawMixin
from ui.common.simview.celestial_layer import CelestialLayerMixin
from ui.common.simview.camera_ctl import CameraMixin
from ui.common.simview.markers import MarkersMixin
from ui.common.simview.paths_rings import PathsRingsMixin
from ui.common.simview.symbols import SymbolsMixin
from ui.common.simview.data_boxes import DataBoxesMixin
from ui.common.simview.volume_layer import VolumeLayerMixin
from ui.common.simview.picking import PickingMixin
from ui.common.simview.encounter import EncounterMixin
from ui.common.simview.info_text import InfoMixin
from ui.common.simview.constants import (  # noqa: F401  (re-exported: the module's API before the split)
    ALERT_COLOR, APP_DIR, ARROW_DEG, ATM_COLOR, ATM_OPACITY, ATM_SHELLS, BEAM_COLOR, BEAM_OPACITY,
    BEAM_OUTLINE_OPACITY, BODY_AMBIENT, BODY_KNOT_S, BODY_NAMES, BODY_ORBIT_NEAR, BODY_ORBIT_POINTS, BODY_PARENT,
    BODY_SEL, BODY_SHAPES, BOX_CHAR_W, BOX_GAP, BOX_LINE_H, BOX_MAX_PLACED, BOX_PAD_PX, BOX_PLACES, BOX_RETURN_PX,
    BOX_RINGS, BOX_SELECT_COLOR, BOX_SELECT_FILL, BOX_SELECT_PX, BOX_TEXT_S, CELESTIAL_INFO, CLICK_PX, CLIP_EVERY,
    COAST_DV_TOL_KMS, COAST_REUSE_S, COAST_STEPS, COAST_STEP_S, CONFIRMED_SIZE_PX, CONF_LOOK_COLOR, CPA_CROSS,
    CPA_LIVE_CHUNK, CPA_REFINE_ITER, DI_COLOR, DI_OPACITY, DRAG_FLEET_HZ, EARTH_COLOR, EQ_NODE_DOWN, EQ_NODE_UP,
    FARTHEST_APHELION_KM, FOLLOW_MIN_KM, FPS, FPS_FONT, FPS_SHOWN, INFO_WIDEST, KM_PER_MODEL_UNIT, LINK_SEL,
    LIVE_MARK, LOG_DEPTH_FAR_KM, LOG_DEPTH_GLSL, LOG_DEPTH_NEAR_KM, MAP_LON, MARK_FONT, MARK_GROUP_PX, MARK_PX,
    MAX_VIEW_MARGIN, MIN_CAMERA_KM, MIN_IDLE_MS, MODEL_DIR, MODEL_NAMES, MOON_COLOR, MOON_COLORS, MOON_DATA,
    MOON_NAMES, MOON_PART_PX, MT_COUNT_GAP_PX, MT_SEL, MULTITRACK_OFF_KM, MULTITRACK_PX, MUTED_COLOR, NEAR_FRAC,
    NODE_BOX_PX, NODE_DOWN, NODE_UP, ORBIT_ALPHA, ORBIT_HUE_SHARE, ORBIT_KEEP_PX, ORBIT_MIN_PEAK, OWNSHIP,
    OWNSHIP_IDENTITY, PATH_BUDGET_PTS, PATH_MAX_PTS, PATH_TURN_DEG, PLANET_COLORS, PLANET_DATA, PLANET_DOT_PX,
    PLANET_MARK_PX, PLANET_NAMES, PLANNED_DASH_PX, PLAN_MARK_COLOR, PLAYED_REFRESH_S, PLAY_HEAVY_S, PLOT_SIZE_PX,
    PROJ_ARC_DEG, PROJ_ARC_PTS, PROJ_DOT_PX, RADAR_BOX_PERIOD_S, RADAR_SPEEDS, RING_COLOR, RING_COVER,
    RING_HIDDEN_BISECT, RING_HIDDEN_DOT_PX, RING_HYST, RING_LABEL_OFF, RING_MAX, RING_MIN_SIN_EL, RING_POINTS,
    RING_STEP_FRAC, SATURN_RINGS_KM, SCREEN_MARGIN, SELECT_COLOR, SELECT_PX, SHAPE_MODELS, SIDEREAL_MONTH_S,
    SIDEREAL_YEAR_S, SPOKE_LABEL_FRAC, SPOKE_STEP_DEG, SUN_COLOR, SUN_GLARE_COLOR, SUN_GRANULATION, SUN_HALO_OPACITY,
    SUN_HALO_R, SUN_HALO_SCALE, SUN_LIMB_COLOR, SUN_LIMB_U, SUN_WHITE, SYMBOL_PX, TACTICAL_CLASS_MIN_PROB,
    TARGET_BARS, TARGET_PX, TEXTURE_DIR, TEXTURE_FILES, TEXTURE_MAX_PX, TRACKS_SEL, TRACK_SIZE_PX, TRAIL_ALPHA,
    TRAIL_SMOOTH_S, TRAIL_STEP_S, TRIAD_FRAC, TURN_DEG_PX, UI_BUTTON_PX, UI_SCALES, VEL_ARROW_PX, VEL_WHITE,
    VIEW_BUTTON_IDLE, VIEW_COMMON, VIEW_KEYS_AT_START, VIEW_KEY_H, VOL, VOL_AMBIENT, VOL_DIFFUSE, VOL_EDGE_DEG,
    VOL_GREY, VOL_REBUILD_DEG, VOL_SIL_CELLS, VOL_SIL_COLOR, VOL_SIL_PX, WIRE_COLORS, WIRE_MOON, WIRE_PLANET,
    WIRE_STEP_DEG, _UP,
)
from ui.common.simview.util import (  # noqa: F401  (re-exported: the module's API before the split)
    VBO_NEAR_PLANE_SHIFT_SCALE, _LOGGED, _as_groups, _ident_rgb, _log_once, _nice, _pairs, _polylines,
    _set_user_matrix, _shade_periods, _symbol_texture, symbol_path,
)
from ui.common.simview.celestial import (  # noqa: F401  (re-exported: the module's API before the split)
    COLOR_CACHE, PREFETCH_WORKERS, SUN_ROTATION, _PIX, _add_atmosphere, _add_sun_halo, _add_sun_limb, _atm_mesh,
    _body_color, _body_color_of, _body_mesh, _color_key, _earth_matrix, _has_texture, _iau_matrix, _map_pixels,
    _moon_matrix, _orbit_line_color, _phobos_mesh, _pixels, _place_halo, _place_limb, _quat_z, _rings_mesh,
    _rings_texture, _shape_mesh, _sun_matrix, _sun_pixels, _sun_texture, _synchronous_matrix, _texture, _unit_shape,
    eph_sun_radius_km,
)
from ui.common.simview.volume_mesh import (  # noqa: F401  (re-exported: the module's API before the split)
    VOL_CORNER_WINDOW_DEG, _build_volume_meshes, _emit_alive, _ground_moved, _ground_view, _piece_limits,
    _rim_corner_edges, _volume_lines_source,
)
from ui.common.simview.screen_lines import (  # noqa: F401  (re-exported: the module's API before the split)
    _arrowheads, _cam_axes, _coast_reuse, _dashes, _occluded, _pairs_seq,
)
from ui.common.simview.workers import (  # noqa: F401  (re-exported: the module's API before the split)
    NON_PHYSICAL_ITEM_KEYS, NON_PHYSICAL_META_KEYS, NON_PHYSICAL_SHIP_KEYS, _WORKERS, _physics, _renaming,
    _stop_workers,
)
from ui.common.simview.texts import (  # noqa: F401  (re-exported: the module's API before the split)
    _aspect_text, _char_text, _class_tag, _dist_text, _kv, _manual_tag, _rcs_text, _vec_lines, body_info_lines,
    celestial_info, selected_tracks, track_mode_name,
)

# the module's API (names imported from here by the apps and the tests; most are defined in ui/common/simview/)
__all__ = [
    'ALERT_COLOR', 'APP_DIR', 'ARROW_DEG', 'ATM_COLOR', 'ATM_OPACITY', 'ATM_SHELLS', 'AT_ENTRIES', 'BEAM_COLOR',
    'BEAM_OPACITY', 'BEAM_OUTLINE_OPACITY', 'BG_COLOR', 'BODY_AMBIENT', 'BODY_KNOT_S', 'BODY_NAMES',
    'BODY_ORBIT_NEAR', 'BODY_ORBIT_POINTS', 'BODY_PARENT', 'BODY_SEL', 'BODY_SHAPES', 'BOX_CHAR_W', 'BOX_GAP',
    'BOX_LINE_H', 'BOX_MAX_PLACED', 'BOX_PAD_PX', 'BOX_PLACES', 'BOX_RETURN_PX', 'BOX_RINGS', 'BOX_SELECT_COLOR',
    'BOX_SELECT_FILL', 'BOX_SELECT_PX', 'BOX_TEXT_S', 'CELESTIAL_INFO', 'CENTRAL', 'CLICK_PX', 'CLIP_EVERY',
    'COAST_DV_TOL_KMS', 'COAST_REUSE_S', 'COAST_STEPS', 'COAST_STEP_S', 'COLOR_CACHE', 'CONFIRMED_SIZE_PX',
    'CONF_LOOK_COLOR', 'CPA_CROSS', 'CPA_LIVE_CHUNK', 'CPA_REFINE_ITER', 'CameraMixin', 'CelestialLayerMixin',
    'DATA_FONT', 'DI_COLOR', 'DI_OPACITY', 'DRAG_FLEET_HZ', 'DYN', 'DataBoxesMixin', 'EARTH_COLOR', 'EQ_NODE_DOWN',
    'EQ_NODE_UP', 'EditorMixin', 'EncounterMixin', 'FARTHEST_APHELION_KM', 'FOLLOW_MIN_KM', 'FPS', 'FPS_FONT',
    'FPS_SHOWN', 'IDENTITY_COLORS', 'INFO_WIDEST', 'InfoMixin', 'KM_PER_MODEL_UNIT', 'LINK_SEL', 'LIVE_MARK',
    'LOG_DEPTH_FAR_KM', 'LOG_DEPTH_GLSL', 'LOG_DEPTH_NEAR_KM', 'MAP_LON', 'MARK_FONT', 'MARK_GROUP_PX', 'MARK_PX',
    'MAX_VIEW_MARGIN', 'MESH_CACHE_MAX', 'MESH_RES_DEG', 'MIN_CAMERA_KM', 'MIN_IDLE_MS', 'MODEL_DIR', 'MODEL_NAMES',
    'MOON_COLOR', 'MOON_COLORS', 'MOON_DATA', 'MOON_NAMES', 'MOON_PART_PX', 'MT_COUNT_GAP_PX', 'MT_SEL',
    'MULTITRACK_OFF_KM', 'MULTITRACK_PX', 'MUTED_COLOR', 'MarkersMixin', 'NEAR_FRAC', 'NEAR_TOL', 'NODE_BOX_PX',
    'NODE_DOWN', 'NODE_UP', 'NON_PHYSICAL_ITEM_KEYS', 'NON_PHYSICAL_META_KEYS', 'NON_PHYSICAL_SHIP_KEYS',
    'ORBIT_ALPHA', 'ORBIT_HUE_SHARE', 'ORBIT_KEEP_PX', 'ORBIT_MIN_PEAK', 'OWNSHIP', 'OWNSHIP_IDENTITY',
    'PATH_BUDGET_PTS', 'PATH_MAX_PTS', 'PATH_STRIDE_REGROW', 'PATH_TURN_DEG', 'PLANET_COLORS', 'PLANET_DATA',
    'PLANET_DOT_PX', 'PLANET_MARK_PX', 'PLANET_NAMES', 'PLANNED_DASH_PX', 'PLAN_MARK_COLOR', 'PLAYED_REFRESH_S',
    'PLAY_BAR_LIFT_PX', 'PLAY_BUTTON_PX', 'PLAY_HEAVY_S', 'PLOT_SIZE_PX', 'PREFETCH_WORKERS', 'PROJ_ARC_DEG',
    'PROJ_ARC_PTS', 'PROJ_DOT_PX', 'PathsRingsMixin', 'PickingMixin', 'PlaybackMixin', 'QMenu', 'RADAR_BOX_PERIOD_S',
    'RADAR_KEYS_AT_START', 'RADAR_SPEEDS', 'RING_COLOR', 'RING_COVER', 'RING_HIDDEN_BISECT', 'RING_HIDDEN_DOT_PX',
    'RING_HYST', 'RING_LABEL_OFF', 'RING_MAX', 'RING_MIN_SIN_EL', 'RING_POINTS', 'RING_STEP_FRAC', 'RadarDrawMixin',
    'RadarViewMixin', 'SATURN_RINGS_KM', 'SCREEN_MARGIN', 'SELECT_COLOR', 'SELECT_PX', 'SHAPE_MODELS', 'SHIP_COLOR',
    'SIDEREAL_MONTH_S', 'SIDEREAL_YEAR_S', 'SPEEDS', 'SPOKE_LABEL_FRAC', 'SPOKE_STEP_DEG', 'SUN_COLOR',
    'SUN_GLARE_COLOR', 'SUN_GRANULATION', 'SUN_HALO_OPACITY', 'SUN_HALO_R', 'SUN_HALO_SCALE', 'SUN_LIMB_COLOR',
    'SUN_LIMB_U', 'SUN_ROTATION', 'SUN_WHITE', 'SYMBOL_PX', 'SimView', 'SymbolsMixin', 'TACTICAL_CLASS_MIN_PROB',
    'TARGET_BARS', 'TARGET_PX', 'TEXTURE_DIR', 'TEXTURE_FILES', 'TEXTURE_MAX_PX', 'TEXT_COLOR', 'TRACKS_SEL',
    'TRACK_SEL', 'TRACK_SIZE_PX', 'TRAIL_ALPHA', 'TRAIL_SMOOTH_S', 'TRAIL_STEP_S', 'TRIAD_FRAC', 'TURN_DEG_PX',
    'UI_BUTTON_PX', 'UI_SCALES', 'UI_SCALE_START', 'VBO_NEAR_PLANE_SHIFT_SCALE', 'VEL_ARROW_PX', 'VEL_WHITE',
    'VIEWS', 'VIEW_BUTTON_IDLE', 'VIEW_COLORS', 'VIEW_COMMON', 'VIEW_KEYS_AT_START', 'VIEW_KEY_H', 'VIEW_OWN_KEYS',
    'VIEW_PROFILES', 'VOL', 'VOL_AMBIENT', 'VOL_CORNER_WINDOW_DEG', 'VOL_DIFFUSE', 'VOL_EDGE_DEG', 'VOL_GREY',
    'VOL_REBUILD_DEG', 'VOL_SIL_CELLS', 'VOL_SIL_COLOR', 'VOL_SIL_PX', 'VolumeLayerMixin', 'WIRE_COLORS',
    'WIRE_MOON', 'WIRE_PLANET', 'WIRE_STEP_DEG', '_LOGGED', '_LRU', '_Labels', '_PIX', '_PreviewWorker', '_UP',
    '_WORKERS', '_add_atmosphere', '_add_sun_halo', '_add_sun_limb', '_arrowheads', '_as_groups', '_aspect_text',
    '_atm_mesh', '_body_color', '_body_color_of', '_body_mesh', '_build_volume_meshes', '_cam_axes', '_char_text',
    '_class_tag', '_coast_reuse', '_color_key', '_dashes', '_dispose', '_dist_text', '_earth_matrix', '_emit_alive',
    '_ground_moved', '_ground_view', '_group_mean', '_has_texture', '_iau_matrix', '_ident_rgb', '_kv', '_log_once',
    '_manual_tag', '_map_pixels', '_moon_matrix', '_near_camera_precision', '_nice', '_occluded',
    '_orbit_line_color', '_pair', '_pairs', '_pairs_seq', '_path_stride', '_phobos_mesh', '_physics',
    '_piece_limits', '_pixels', '_place_halo', '_place_limb', '_polylines', '_quat_z', '_rcs_text', '_renaming',
    '_rgb', '_rim_corner_edges', '_rings_mesh', '_rings_texture', '_row', '_rows_at', '_set_points',
    '_set_user_matrix', '_shade_periods', '_shape_mesh', '_span_text', '_stop_workers', '_sun_matrix', '_sun_pixels',
    '_sun_texture', '_symbol_texture', '_synchronous_matrix', '_texture', '_title', '_unit_shape', '_value_box',
    '_vec_lines', '_view_button_style', '_volume_lines_source', 'body_info_lines', 'celestial_info',
    'eph_sun_radius_km', 'operator_menu_entries', 'operator_menu_entries_many', 'prefetch_maps', 'selected_tracks',
    'sgeo', 'shown_ship_name', 'stop_prefetch', 'symbol_path', 'track_mode_name', 'track_name',
]


class SimView(EditorMixin,
              PlaybackMixin,
              RadarViewMixin,
              RadarDrawMixin,
              CelestialLayerMixin,
              CameraMixin,
              MarkersMixin,
              PathsRingsMixin,
              SymbolsMixin,
              DataBoxesMixin,
              VolumeLayerMixin,
              PickingMixin,
              EncounterMixin,
              InfoMixin,
              QWidget):
    """3D views (S6) and playback (S7) of the global simulator: the Radar Mission Player's view, the Scenario
    Editor's preview and the Mission Preparation's global view (see the module's docstring)."""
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
        # built in named steps, in this order (each step reads what the steps before it made; fix B2, 17 December 2026)
        self._init_state(grid, get_path, read_only)
        self._build_view_keys()
        self._build_options()
        self._build_ui_size()
        self._build_plotter()
        self._build_view_panel()
        play = self._build_playback_bar()
        self._build_info_panels(play)
        self._init_editor_state()

    def _init_state(self, grid, get_path, read_only: bool) -> None:
        """__init__, step 1: the view's state (scenario, run, selection, caches) before any widget."""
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
        self._mesh_cache = _LRU(MESH_CACHE_MAX)        # the volumes' meshes by what they are drawn from (_mesh_key)
        self.get_path = get_path
        self.pending: Optional[dict] = None       # latest valid scenario from the editor
        self.sc: Optional[dict] = None
        self.truth = None
        self.g: Optional[sgeo.Geometry] = None
        self.t = 0.0
        self._rec_gen = 0                         # the record shown, its generation (show_run; _rec_key)
        self._rec_stamp = None                    # ... its stamp (grow_run: a rewrite of the live record)
        self._cpa_cache: Dict[int, tuple] = {}    # the Info box's closest approaches (_cpa)
        self.mission: Optional[dict] = None       # D (phase 6 merge): the mission being edited, drawn live
        self._hidden_ids: set = set()             # its sectors hidden (ticked off in the mission panel)
        self._reset_dynamic()
        self._r_far = 10.0                        # km: the run's farthest object (the ship view's home)
        self.selected: Optional[str] = None
        self.custom_info: Optional[Callable[[], str]] = None   # Info of a thing outside the view (a launch cell)

    def _build_view_keys(self) -> None:
        """__init__, step 2: the view keys (global / ship / orbital), the progress bar and the status label."""
        # ---- B14 (user, 29 October 2026, replaces the ribbon B13): the view's controls (kind, centre, recentre,
        # "Layers") in the playback bar, the events as marks on its slider; the preview's state in the window's
        # status bar (status_widgets); "Open run..." and "Record run..." in the window's menu (file_commands); the
        # playback bar under the view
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
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setMaximumWidth(160)
        self.progress.setFormat("%p %")
        self.status = uc.ElideLabel("No propagation yet")

    def _build_options(self) -> None:
        """__init__, step 3: the view's option switches and durations, the radar layer and its display keys, the options' categories."""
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
        self.sp_trail = self.sp_dur                     # (the former name, read by tests/test_sim.py)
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

    def _build_ui_size(self) -> None:
        """__init__, step 4: the UI size keys and Recenter view."""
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

    def _build_plotter(self) -> None:
        """__init__, step 5: the 3D view (plotter), its render dispatcher, mouse observers, manoeuvre node, sky, FPS counter and perf timing."""
        self.plotter = QtInteractor(self, auto_update=AUTO_RENDER_HZ if AUTO_RENDER_HZ > 0.0 else False)
        self._hub = cu.render_hub(self.plotter)            # the one place that renders, the callbacks before a render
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
        self._hub.add(self._clip)                          # (the view's render dispatcher: camera_util.render_hub)
        # a frame-rate counter at the top right (user, 30 October 2026): the renders of the last second
        self._fps_times: List[float] = []
        self._add_fps()
        self._hub.add(self._fps_tick)
        # R5m-e: the render of the window timed for the player's perf log (ui/common/player_perf.py)
        self._render_t: Optional[tuple] = None
        self._tick_end: Optional[float] = None
        self._vol_heavy = 0.0                            # R5m-e: the last full rebuild of the volumes while playing
        self._hub.add(lambda: self._perf_render(True), window=True)
        self.plotter.ren_win.AddObserver("EndEvent", lambda *_a: self._perf_render(False))
        from ui.common.view_notice import add_axes_marker
        add_axes_marker(self.plotter)                    # (bottom left, the UI's look: user 13 December 2026)
        self.plotter.renderer.GetActiveCamera().AddObserver("ModifiedEvent", lambda *_a: self._on_camera())

    def _build_view_panel(self) -> None:
        """__init__, step 6: the options panel (3D view): view keys, UI / HMI size, the options' grid, the option pairs."""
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
            if v3.mission_look():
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

    def _build_playback_bar(self) -> QHBoxLayout:
        """__init__, step 7: the playback bar (view keys, data link, playback keys, speed, pace, slider, time), the clock; returns the bar."""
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
        self._radar_box = None                          # M17, M18: RADAR STATUS (the status box once the radar is ready)
        self._radar_box_wall = 0.0
        self._reset_radar_display()                      # (the radar's drawing state, empty)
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
        return play

    def _build_info_panels(self, play: QHBoxLayout) -> None:
        """__init__, step 8: the Info and RADAR STATUS column, the side panel, the view's layout (3D view over the playback bar)."""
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

    def _init_editor_state(self) -> None:
        """__init__, step 9: the Scenario Editor's state (preview, node-drag fleet, real computation)."""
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

    def stop_background(self) -> None:
        """The window closes: the playback, the preview to come and the real computation stopped before the view
        goes (a frame drawn without its render window)."""
        self._playing = False
        self.timer.stop()
        self.radar.deactivate()
        self.preview_timer.stop()
        self.fleet_timer.stop()
        if self._pworker is not None:
            self._pworker.stop()
            self._pworker = None
        self._stop_calc()
        nt = self.__dict__.get("_notice_timer")
        if nt is not None:
            nt.stop()
        for pool in ("_lines_pool", "_vol_pool"):     # the volumes' background builds: nothing more started
            ex = self.__dict__.pop(pool, None)
            if ex is not None:
                ex.shutdown(wait=False, cancel_futures=True)
        self._vol_job = None
        stop_prefetch()                               # (the maps not yet decoded: dropped)

    def show_run(self, sc: dict, truth, g: sgeo.Geometry, label: str = "", edits: Optional[int] = None,
                 rebuild: bool = True) -> None:
        """Display a propagated run (from the worker, a journal or the live front); edits: the manoeuvres' changes it
        takes in (the node's count when it was launched; None: all of them); rebuild False (L5: the same bodies and
        central body as the run shown, an edit taken up by the front): the scene kept, its data replaced."""
        if getattr(self.plotter, "_closed", False):    # (the view closed while the worker ran)
            return
        self._run_edits = self.node.edits if edits is None else edits
        self._live_cache = None
        self._rec_gen += 1                            # (another record: the caches keyed on it miss, _rec_key)
        self._rec_stamp = None
        # the camera framed again only for a file loaded, a journal or another central body: a propagation after an
        # edit (the manoeuvre node, a form) keeps the zoom and the place chosen (user, 8 November 2026)
        keep = (not self._reframe_next and self.truth is not None and truth is not None
                and self.truth.body.name == truth.body.name)
        self._reframe_next = False
        self.sc, self.truth, self.g = sc, truth, g
        self.sky.set_visible(self._sky_on(), False)    # (the skybox once a scenario is there)
        self._mt_input = None                          # (rows of the former run: fewer objects now, until the next frame)
        self._cpa_cache = {}                          # the closest approaches of the run shown (_cpa, _keep_cpa)
        # global view: the paths through every n-th truth record, n fixed for the run (no shimmer while playing)
        n_all = self.extent() / prop.LOG_STEP_S + 1.0      # (L5: the live run grows; DW-5c F7: t_known, endless)
        self._stride_n = max(len(truth.t_s), n_all)
        self._path_stride = _path_stride(truth, self._stride_n)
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

    def grow_run(self, truth, g, key=None) -> None:
        """RTT-4: the live record shown grew (or was rewritten after a seek back): its views taken, the scene kept,
        the instant shown kept; the farthest range a running maximum (the camera never zooms in by itself).
        Incremental (audit of 17 December 2026: every display refresh, 500 ms, installed the whole run again, its
        cost growing with the record): a record that only grew (_appended) has only what its new records change taken
        (_grow); a rewritten one (a seek back, a live event, other rows) is shown again whole, as before. key: the
        caller's stamp of the record (the shared record's epoch and generation), a change of it meaning a rewrite."""
        if self.sc is None or getattr(self.plotter, "_closed", False):
            return
        r_far, t = self._r_far, self.t
        stamp = self._record_stamp(key)
        if self._appended(truth, g, stamp):
            self._grow(truth, g)
        else:
            self.show_run(self.sc, truth, g, label="truth (live)", rebuild=False)
        self._rec_stamp = stamp
        self._r_far = max(r_far, self._r_far)
        self.t = t

    def _record_stamp(self, key=None):
        """What tells a rewrite of the live record apart from its growth: the caller's key, else the shared record's
        epoch (a seek restarts the stream on a new epoch) when the radar layer maps one; None: not known."""
        if key is not None:
            return key
        shared = getattr(self.radar, "shared", None)
        try:
            return ("epoch", int(shared.header()["epoch"])) if shared is not None else None
        except Exception:  # noqa: BLE001 -- (the record released meanwhile: not known)
            return None

    def _appended(self, truth, g, stamp) -> bool:
        """The record shown is the head of the new one: the same rows and scenario, as long or longer, the same stamp,
        and its last record (instant, states, attitude, geometry) unchanged to the bit (a rewrite that changed the
        past changes it: a live manoeuvre, an attitude waypoint)."""
        old_t, old_g = self.truth, self.g
        if (old_t is None or old_g is None or truth is None or g is None
                or stamp != getattr(self, "_rec_stamp", None) or list(truth.ids) != list(old_t.ids)
                or truth.body.name != old_t.body.name or len(truth.t_s) < len(old_t.t_s)
                or len(g.t_s) < len(old_g.t_s) or not len(old_t.t_s) or not len(old_g.t_s)):
            return False
        k, kg = len(old_t.t_s) - 1, len(old_g.t_s) - 1
        try:
            return bool(truth.t_s[k] == old_t.t_s[k] and g.t_s[kg] == old_g.t_s[kg]
                        and np.array_equal(truth.r_km[k], old_t.r_km[k], equal_nan=True)
                        and np.array_equal(truth.v_kms[k], old_t.v_kms[k], equal_nan=True)
                        and np.array_equal(truth.att_q[min(k, len(truth.att_q) - 1)],
                                           old_t.att_q[min(k, len(old_t.att_q) - 1)], equal_nan=True)
                        and np.array_equal(g.range_km[kg], old_g.range_km[kg], equal_nan=True))
        except (AttributeError, IndexError, TypeError):
            return False

    def _grow(self, truth, g) -> None:
        """grow_run's incremental path: the new records taken (show_run's work limited to what they change: the
        farthest range over the new records, the events, the markers and the closest approaches kept where still
        right, the paths' stride kept until the record grew by a quarter); the frame drawn by the next tick while
        playing, now when paused."""
        n_g_old = len(self.g.t_s)
        self._run_edits = self.node.edits
        self._live_cache = None
        self._reframe_next = False
        self.truth, self.g = truth, g
        n_all = max(len(truth.t_s), self.extent() / prop.LOG_STEP_S + 1.0)
        if n_all > PATH_STRIDE_REGROW * getattr(self, "_stride_n", 0.0):
            self._stride_n = n_all
            self._path_stride = _path_stride(truth, n_all)
        self.status.setText(f"truth (live): {len(g.ids)} objects, {_span_text(self.sc, truth)}")
        self.t = min(self.t, self.duration())
        rr = g.range_km[n_g_old:]
        rr = rr[np.isfinite(rr)]
        if rr.size:
            self._r_far = max(self._r_far, float(rr.max()))
        self._navigation = engine.Navigation(self.sc, truth)
        if not self.node.dragging():
            self.node.invalidate()
        self._fill_lists()
        self._fill_events()
        self._enable_playback(True)
        self._keep_cpa(n_g_old)
        self._compute_markers()
        if not self._playing:
            self._draw_frame()
            self._draw_volumes()

    def _rec_key(self) -> tuple:
        """The record shown, as the caches see it (they were keyed on the Truth / Geometry objects, which the live
        record renews at each growth): its generation (show_run) and lengths."""
        return (self._rec_gen, len(self.truth.t_s) if self.truth is not None else 0,
                len(self.g.t_s) if self.g is not None else 0)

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
            r, v = _rows_at(tr, float(t), [0])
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
        """The preview's (or the radar's) state and progress, for the window's status bar."""
        return [self.status, self.progress]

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
        self._body_parted = {k for k in self.__dict__.get("_body_parted", set()) if k.startswith("body_")} if keep \
            else set()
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
            self._hub.now()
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

    # ------------------------------------------------------------------ dynamic layer (updated in place)
    def _reset_dynamic(self) -> None:
        """After plotter.clear(): forget the dynamic actors, labels and volumes (they were removed with it); the label
        sets let go with their renderer observers (_dispose: one more per set at each rebuild before)."""
        for lab in self.__dict__.get("_lab", {}).values():
            _dispose(lab)
        self._dyn: Dict[str, list] = {}               # name -> [topology key, mesh, actor]
        self._screen_src: Dict[str, tuple] = {}       # the lines drawn on screen's terms (_screen_lines)
        self._proj_src: Optional[tuple] = None        # the range projection's copies and colours
        self._limbs: list = []                        # (the Sun's limb disc, its centre, its radius) as placed
        self._lab: Dict[str, "_Labels"] = {}
        self._orbit_last: Dict[str, tuple] = {}       # (the orbits' actors went with the clear: drawn again)
        self._glyphs: Dict[str, tuple] = {}           # (their actors went too)
        self._box_slots: Dict[tuple, int] = {}
        old = self.__dict__.get("_vol")
        vol = old                                     # (a view switch: the volumes kept, their actors still there)
        if not (getattr(self, "_switching_view", False) and vol
                and all(self.plotter.renderer.HasViewProp(a) for a in vol["actors"])):
            vol = None
            if old:
                _dispose(old.get("line_labels"))
        self._vol: Optional[dict] = vol
        self._model: Optional[dict] = None
        self._used: set = set()
        self._sym_layers: Dict[str, v3.SymbolLayer] = {}   # the symbols, one layer per tag (_symbols; on this _dyn)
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

    def _labels(self, name: str, pts: np.ndarray, texts: List[str], color: str, size: int = 15,
                box: bool = False) -> None:
        self._used.add(name)
        lab = self._lab.get(name)
        if lab is None:
            lab = self._lab[name] = _Labels(self.plotter, color, size, box)
        lab.set(np.asarray(pts, float), texts)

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
        time); every request of one event-loop turn merged (the render dispatcher, camera_util.RenderHub)."""
        self._hub.request()

    def _draw_frame(self) -> None:
        own = self.__dict__.get("_active_frame") is None
        if own:                                       # (radar.active read once for the frame: _radar_active)
            self._active_frame = bool(self.radar.active)
        try:
            self._draw_frame_now()
        finally:
            if own:
                self._active_frame = None

    def _draw_frame_now(self) -> None:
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

    TIME_WIDEST = "time 999999.99 s   2050-01-01 00:00:00 UTC"     # (its width: the time label never resizes)
    PACE_WIDEST = ("x100 / x100", "radar stopped")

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

    def _add_waiting(self) -> None:
        """The centre notice (ui/common/view_notice.py): WAITING FOR MISSION FILE while no scenario is loaded, then the
        loading's state and progress until the radar is ready (user, 13 December 2026)."""
        from ui.common.view_notice import ViewNotice
        self.notice = ViewNotice(self.plotter.renderer, _TEXT_PX + 4, plotter=self.plotter)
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
        groups, rgb = self._path_groups(idx, clusters)   # (no truth trail: the trails are the tracks', 13 Dec 2026)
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
            ran = self._apply_centre(reframe=getattr(self, "_centre_pending", False))
            self._centre_pending = False
            if not ran:                               # (_on_camera drew them already)
                self._update_rings()
            return
        pos = (ro[ex] - r[0]) @ m                                            # the view's
        k = self._k()
        js = np.flatnonzero(ex)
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
        if self.cb_planned.isChecked():               # the records from t to the run's end
            nrow = self.node.row() if self.node.replaces_path else None
            keep = [kk for kk, gr in enumerate(groups) if not (len(gr) == 1 and gr[0] == nrow)]
            self._ship_lines(f"{DYN}planned", [cols[kk] for kk in keep], rgb[keep], g.t_s >= self.t, "planned",
                             line_width=1.5)
        self.node.draw()
        if self.cb_orbit.isChecked():                 # the free falls relative to OWNSHIP's own (user)
            self._coast_lines(self._ship_coast(r, v, _group_mean(r, groups), _group_mean(v, groups)), rgb)
        self._screen_pts = {g.ids[j]: pos[jj] for jj, j in enumerate(js)}
        ran = self._apply_centre(reframe=getattr(self, "_centre_pending", False))
        self._centre_pending = False
        self._axes_dirs = s_v.T                       # (rows: the ship's axes in the view)
        if self.cb_axes.isChecked():                  # the ship's axes, constant on screen
            self._scaled(f"{DYN}ship_axes", np.zeros((3, 3)), s_v.T, cell_rgb=self._triad_rgb, line_width=3)
            self._labels(f"{DYN}ship_axes_lbl", 1.05 * self._screen_len(np.zeros((1, 3)))[:, None] * s_v.T,
                         ["X", "Y", "Z (nose)"], TEXT_COLOR, DATA_FONT)
        self._vol_view = s_v
        self._place_volumes()
        if not ran:                                   # (_on_camera drew them already)
            self._update_rings()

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
