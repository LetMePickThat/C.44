#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MANEUVER_NODE -- the manoeuvre node of the simulator's 3D views (user, 29 October 2026, after the space-flight
games' node): the impulse or burn chosen in the editor's manoeuvre list sits as a node on its body's path, at its time.
  - six handles, + and - along the pnr axes (prograde, normal, radial, truth/propagate.py pnr_matrix) of the body's
    state at the node, true 3D segments (their length on screen shrinks as their axis turns toward the camera),
    neutral (U1, RTT-5a2, user 15 December 2026: theme v2 keeps amber and red for alerts; each axis tells itself by
    its icon's shape), the handle hovered or pulled in FOCUS: a handle pulled away from its rest place changes the
    delta-v (impulse) or the acceleration (burn) along its axis at a rate that grows as the square of the pull, up to
    sim_node_dv_rate (m/s per s) or sim_node_accel_rate (m/s2 per s) at its stop; pushed toward the centre, it takes
    away; the value is kept in the manoeuvre's own frame (pnr, rtn or inertial);
  - the node's ring dragged along the path chooses the manoeuvre's time (from the playback time on); the ring in
    LINE_2 at rest (U2), FOCUS hovered or dragged; live, its state (U3): a draft FOCUS, pushed by the judged horizon or
    refused CAUTION (set_state);
  - its values in a data box beside it (U4, as the objects' boxes, VIEW_TEXT_PX, in DATA): DV or ACC, the pnr
    components, DUR, T, IN (the time left before it);
  - the editor's box and the node show the same values at all times, each way;
  - the body's planned trajectory follows in real time (prop.preview_path: the body alone under the run's gravity
    with its own impulses and burns, from its last record before the earliest of its manoeuvres; no PN, no Singer);
    the full propagation replaces it once the edit is over (the editor's validation, then the view's automatic
    propagation); drawn thin and dashed in FOCUS (U5: an approximation, told from the truth's planned paths);
  - global view and ship view (there the path relative to the ship in its frame at each instant; no node for the
    ship's own manoeuvres, the ship being the view's centre; none in the full range projection either);
  - live (the Player, RTT-5a2, user 15 December 2026): a draft manoeuvre of the ownship on the truth propagated live;
    the preview starts at the instant played (the manoeuvres still to come and the draft), the truth's planned path
    stays drawn (N6: the preview is approximate), the node never goes before t_min() (the engine's judged horizon,
    V7): caught up by it, it is pushed along (N3).
The node keeps NODE_PX on screen (x the UI size) whatever the zoom; its lines as its body's planned path (U8: 3 px
OWNSHIP, 2 px the others).
"""
from __future__ import annotations

import math
import time
from typing import Callable, List, Optional, Tuple

import numpy as np
from PyQt5.QtCore import QTimer

from infra.params import P
from truth import geometry as sgeo
from truth import propagate as prop
from truth import scenario as scn
from ui.common import camera_util as cu
from ui.common.view3d import rgb as _rgb                 # (the one colour parser of the 3D views)
from ui.theme import tokens as T

NODE_PX = float(P.get("tool.display.sim_node_px"))                # px on screen, handles included (user)
DV_RATE = float(P.get("tool.display.sim_node_dv_rate"))           # impulse: m/s per s at the handle's stop (user)
ACCEL_RATE = float(P.get("tool.display.sim_node_accel_rate"))     # burn: m/s2 per s at the handle's stop (user)
PREVIEW_STEP_S = float(P.get("tool.display.sim_node_preview_step_s"))   # RK4 step of the real-time path (D)
RING_F = float(P.get("tool.display.sim_node_ring_f"))       # ring radius: x NODE_PX (D)
HANDLE_F = float(P.get("tool.display.sim_node_handle_f"))   # handle's end: x NODE_PX (D)
MARK_F = float(P.get("tool.display.sim_node_mark_f"))       # its marker's radius: x NODE_PX (D)
PULL_F = float(P.get("tool.display.sim_node_pull_f"))       # a handle's stop: this x NODE_PX from its rest place (D)
PICK_PAD_PX = float(P.get("tool.display.sim_node_pick_pad_px"))   # a press this near a marker or the ring takes it
# a handle pointing away from the camera (cos > BACK_COS): darker (x BACK_DIM), smaller (x BACK_SIZE)
BACK_COS = float(P.get("tool.display.sim_node_back_cos"))
BACK_DIM = float(P.get("tool.display.sim_node_back_dim"))
BACK_SIZE = float(P.get("tool.display.sim_node_back_size"))
TICK_MS = int(P.get("tool.display.sim_node_tick_ms"))       # a held handle changes the value at this period
RING_POINTS = 48
HANDLE_COLOR = T.TEXT                            # U1 (user, 15 December 2026): the handles at rest, neutral
HOT_COLOR = T.FOCUS                              # U1: the handle or ring hovered or dragged ("what I am changing")
RING_COLORS = {None: T.LINE_2, "draft": T.FOCUS, "caution": T.CAUTION}   # U2 / U3: at rest (editor), live states
LABEL_COLOR, LABEL_PX = T.DATA, T.VIEW_TEXT_PX   # U4: the data box (one colour per text actor: all in DATA)
PREVIEW_COLOR, PREVIEW_WIDTH = T.FOCUS, 1.5      # U5: the approximate path, thin and dashed
LINE_WIDTH = (3, 2)                              # U8: OWNSHIP's node, the others' (px, as their planned paths)
BOX_RIGHT_F = float(P.get("tool.display.sim_node_box_right_f"))   # the data box's top-left corner: x NODE_PX right of
BOX_UP_F = float(P.get("tool.display.sim_node_box_up_f"))         # and above the centre
NAME = "dyn_node_"                               # its actors (the view's dynamic prefix: hidden when not drawn)


ICON_SIGN = float(P.get("tool.display.sim_node_icon_sign"))   # an icon's + or - half width: x its radius (D)


def _ring(r: float, n: int, start_deg: float = 90.0) -> np.ndarray:
    a = np.radians(start_deg) + np.linspace(0.0, 2.0 * math.pi, n + 1)
    return r * np.c_[np.cos(a), np.sin(a)]


_ICONS: dict = {}


def _icon(axis: int, plus: bool) -> List[np.ndarray]:
    """A handle's icon (user, 8 November 2026, after the space-flight games' node; + and - harmonised): polylines
    (k, 2) in units of the marker's radius, x right and y up on screen. Its shape tells the axis: a circle
    (prograde), a triangle (normal), a square (radial); inside, its sign, + or - (no text label, user)."""
    key = (axis, plus)
    if key not in _ICONS:
        shape = (_ring(1.0, 32), _ring(1.25, 3), _ring(1.0, 4, 45.0) * math.sqrt(2.0) * 0.85)[axis]
        c = ICON_SIGN * (0.8 if axis == 1 else 1.0)                          # (within the triangle's inner circle)
        inner = [np.array([[-c, 0.0], [c, 0.0]])] + ([np.array([[0.0, -c], [0.0, c]])] if plus else [])
        _ICONS[key] = [shape] + inner
    return _ICONS[key]


class NodeTool:
    """The manoeuvre node of one SimView (view: its plotter, truth, scenario, time and drawing helpers)."""

    def __init__(self, view):
        self.v = view
        self.enabled = True                      # False: a read-only view (the mission preparation's global view)
        self.target: Optional[dict] = None       # row_id, owner (the editor's dict), m (the manoeuvre), on_edit
        self._cache: Optional[dict] = None       # the preview of the current values
        self._third = None                       # (run key, ThirdBodies)
        self._drag: Optional[dict] = None
        self._screen: Optional[dict] = None      # the glyph as drawn: centre, ring radius, handle ends (display px)
        self._glyph: Optional[tuple] = None      # (q world, axes (3, 3) in the view's axes)
        self._rv: Optional[tuple] = None         # (r, v) ICRF of the body at the node (its pnr components)
        self._hover = None                       # U1: (axis, sign) or "ring" under the mouse, None
        self.state: Optional[str] = None         # U3: None (editor), "draft", "caution" (live)
        self.edits = 0                           # changes made to the manoeuvres (node or box): the run shown is
        #                                          behind them while it was launched before the last one
        self._timer = QTimer(view)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------ the manoeuvre edited
    def set_target(self, row_id: Optional[str], owner: Optional[dict] = None, m: Optional[dict] = None,
                   on_edit: Optional[Callable[[bool], None]] = None,
                   on_release: Optional[Callable[[], None]] = None,
                   t_min: Optional[Callable[[], float]] = None) -> None:
        """The manoeuvre m (a dict of the editor's scenario, edited in place) of the body row_id ("ship", an object
        id, "<group>#0"), owner its scenario entry; on_edit(final) after each change by the node (final: the drag is
        over); on_release() when the view lets the manoeuvre go (a click on another body or on nothing). None: no
        node. t_min: the live mode (the Player): the earliest instant the node may take (called at each frame)."""
        self._stop_drag()
        self._glyph = self._screen = None                # (a camera change must not draw the former node)
        if not self.enabled:
            row_id = None
        self.target = (dict(row_id=row_id, owner=owner, m=m, on_edit=on_edit, on_release=on_release, t_min=t_min)
                       if row_id is not None and m is not None and m.get("type") in ("impulse", "burn") else None)
        self.state = "draft" if self.live else None
        self._hover = self._rv = None
        self.invalidate()

    def set_state(self, state: Optional[str]) -> None:
        """U3 (live): "draft" or "caution" (pushed by the judged horizon, refused), the ring's colour."""
        if self.live and state != self.state:
            self.state = state
            self.place()
            self.v._render()

    @property
    def live(self) -> bool:
        """A draft manoeuvre on the truth propagated live (the Player): the truth's paths stay drawn."""
        return self.target is not None and self.target.get("t_min") is not None

    @property
    def replaces_path(self) -> bool:
        """The node's preview stands for its body's planned path (the editor), not beside it (live)."""
        return self.target is not None and not self.live

    def t_min(self) -> float:
        """The earliest instant the node may take: the instant shown, and in the live mode the engine's judged
        horizon."""
        lo = float(self.v.t)
        if self.live:
            lo = max(lo, float(self.target["t_min"]()))
        return lo

    def invalidate(self) -> None:
        """The values or the run changed: the preview is computed again at the next frame."""
        self._cache = None

    def row(self) -> Optional[int]:
        """The truth row of the body whose path the node redraws, None when no node."""
        tr = self.v.truth
        if self.target is None or tr is None or self.target["row_id"] not in tr.ids:
            return None
        return tr.row(self.target["row_id"])

    def dragging(self) -> bool:
        return self._drag is not None

    def owns(self, oid: Optional[str]) -> bool:
        """Whether the body oid picked in the view (OWNSHIP's own name: "ship") is the node's (a group: any of its
        members)."""
        if self.target is None or oid is None:
            return False
        rid = self.target["row_id"]
        if "#" in rid:
            return oid.rsplit("#", 1)[0] == rid.rsplit("#", 1)[0]
        return oid == rid

    def release(self) -> None:
        """The manoeuvre let go (user, 29 October 2026: a click on another body or on nothing): no node, the
        editor's list without a manoeuvre chosen."""
        if self.target is None:
            return
        cb = self.target.get("on_release")
        self.set_target(None)
        if cb is not None:
            cb()

    # ------------------------------------------------------------------ the real-time path
    def _bodies(self):
        tr, sc = self.v.truth, self.v.sc
        if not prop.THIRD_BODY:
            return None
        return prop.view_third_bodies(tr.body.name, scn.epoch(sc), self.v.horizon() + 10.0)

    def _run_owner(self) -> Optional[dict]:
        """The body's scenario entry in the run shown (the manoeuvres the truth was propagated with)."""
        sc, rid = self.v.sc, self.target["row_id"]
        if rid == "ship":
            return sc.get("ship")
        for o in sc.get("objects", []):
            if o.get("id") == rid:
                return o
        gid = rid.rsplit("#", 1)[0]
        return next((g for g in sc.get("groups", []) if g.get("id") == gid), None)

    def _start(self, i: int, t_from: float) -> Optional[Tuple[float, np.ndarray, np.ndarray]]:
        """The body's last recorded state before t_from (its first one when it appears later)."""
        tr = self.v.truth
        ok = np.isfinite(tr.r_km[:, i, 0])
        if not ok.any():
            return None
        ks = np.flatnonzero(ok & (tr.t_s < t_from - 1e-9))
        k = ks[-1] if len(ks) else np.flatnonzero(ok)[0]
        return float(tr.t_s[k]), tr.r_km[k, i].copy(), tr.v_kms[k, i].copy()

    def _t_from(self, ms: List[dict]) -> float:
        """The earliest time any manoeuvre of the body changes, now or in the run shown. Live: the instant shown,
        earlier when a burn of the draft's list is under way (the truth before is the run's)."""
        if self.live:
            ts = [float(m["t_s"]) for m in ms if m.get("type") in ("impulse", "burn")]
            return min([float(self.v.t)] + ts)
        old = (self._run_owner() or {}).get("manoeuvres", [])
        ts = [float(m["t_s"]) for m in list(ms) + list(old) if m.get("type") in ("impulse", "burn")]
        return min(ts) if ts else self.v.horizon()

    def _preview(self) -> Optional[dict]:
        if self._cache is not None:
            return self._cache
        i = self.row()
        if i is None:
            return None
        tr, m = self.v.truth, self.target["m"]
        ms = self.target["owner"].get("manoeuvres", [])
        st = self._start(i, self._t_from(ms))
        if st is None:
            return None
        t0, r0, v0 = st
        ts, r, v, pre = prop.preview_path(tr.body, self._bodies(), r0, v0, t0, self.v.horizon(), ms,
                                             PREVIEW_STEP_S)
        j = next((k for k, x in enumerate(ms) if x is m), None)
        self._cache = dict(t0=t0, ts=ts, r=r, v=v, node=pre[j] if j is not None else None, view=None)
        return self._cache

    def _to_view(self, ts: np.ndarray, r: np.ndarray) -> np.ndarray:
        """Positions at the times ts as the view draws them: global view, from the central body; ship view,
        relative to the ship in its frame at each instant."""
        if self.v._global():
            return r
        tr, dur = self.v.truth, self.v.extent()
        out = np.empty_like(r)
        rs = sgeo.states_at_many(tr, ts, rows=[0])[0][:, 0]      # (the ship's places at every ts at once, to the bit
        for k, t in enumerate(ts):                              # states_at's; the view's axes per instant: SimView's)
            out[k] = (r[k] - rs[k]) @ self.v._view_axes(float(min(t, dur)))
        return out

    def _view_path(self, c: dict) -> np.ndarray:
        if c["view"] is None or c["view"][0] != self.v.view_mode:
            c["view"] = (self.v.view_mode, self._to_view(c["ts"], c["r"]))
        return c["view"][1]

    # ------------------------------------------------------------------ drawing
    def shown(self) -> bool:
        i = self.row()
        return i is not None and (self.v._global() or i != 0)

    def draw(self) -> None:
        """At each frame: the body's planned trajectory from t (its records up to the preview's start, then the
        preview) and the node at the manoeuvre's time."""
        self._glyph = self._screen = None
        i = self.row()
        if i is None:
            return
        if self.live and not self.dragging():          # (N3: the judged horizon caught the node up: pushed along)
            lo = self.t_min()
            m = self.target["m"]
            if float(m["t_s"]) < lo - 1e-9:
                m["t_s"] = round(lo, 3)
                self.state = "caution"
                self.invalidate()
                cb = self.target.get("on_edit")
                if cb is not None:
                    cb(False)
        c = self._preview()
        if c is None:
            return
        v, t = self.v, self.v.t
        style = dict(line_width=LINE_WIDTH[0] if i == 0 else LINE_WIDTH[1])
        rgb = v._row_rgb[i]
        if not v._global() and i == 0:
            return                                       # the ship view's centre: nothing to draw for its own path
        if t < c["t0"]:
            if v._global():
                v._truth_lines(f"{NAME}path_rec", np.array([i]), rgb[None], t, c["t0"], "planned", **style)
            else:
                g = v.g
                v._ship_lines(f"{NAME}path_rec", np.array([i - 1]), rgb[None], (g.t_s >= t) & (g.t_s <= c["t0"]),
                              "planned", **style)
        pts = self._view_path(c)
        keep = c["ts"] >= t - 1e-9
        pts = pts[keep]
        if len(pts) >= 2:
            if v._full_projection():
                pts = v._to_plane(pts)
            hot = np.asarray(_rgb(PREVIEW_COLOR), dtype=np.asarray(rgb).dtype)[None]    # U5
            v._styled_lines(f"{NAME}path", pts[:, None], hot, c["ts"][keep], t, v.extent(), "planned",
                            line_width=PREVIEW_WIDTH)
        if c["node"] is None or v._full_projection():
            return
        rn, vn = c["node"]
        self._rv = (np.asarray(rn, float), np.asarray(vn, float))
        axes = prop.pnr_matrix(rn, vn).T                 # rows: prograde, normal, radial (ICRF)
        tn = float(self.target["m"]["t_s"])
        if v._global():
            q = rn
        else:
            tr = v.truth
            mm = v._view_axes(float(min(tn, v.extent())))
            q = (rn - sgeo.states_at(tr, tn)[0][0]) @ mm
            axes = axes @ mm
        self._glyph = (np.asarray(q, float), axes)
        self.place()

    def place(self) -> None:
        """The node's glyph at NODE_PX on screen, facing the camera (each frame and each camera change)."""
        if self._glyph is None or self.target is None:
            return
        v = self.v
        q, axes = self._glyph
        cam = v.plotter.camera
        pos, fwd, up, right = cu.camera_basis(cam)
        depth = max(float((q - pos) @ fwd), 1e-12)
        wpp = depth * cu.world_per_px(v.plotter, cam)   # world size of one pixel
        px = NODE_PX * v.ui_scale
        ring_px, end_px, mark_px = RING_F * px, HANDLE_F * px, MARK_F * px
        ang = np.linspace(0.0, 2.0 * math.pi, RING_POINTS)
        circle = np.cos(ang)[:, None] * right + np.sin(ang)[:, None] * up
        pts = [q + ring_px * wpp * circle]
        lines = [np.r_[RING_POINTS, np.arange(RING_POINTS)]]
        dr = self._drag
        ring_hot = self._hover == "ring" or (dr is not None and dr["kind"] == "time")
        cells = [_rgb(HOT_COLOR if ring_hot else RING_COLORS.get(self.state, T.LINE_2))]
        ends = []

        def add(poly: np.ndarray, col) -> None:          # one polyline of the glyph (screen units at end, world)
            off = sum(len(x) for x in pts)
            pts.append(poly)
            lines.append(np.r_[len(poly), off + np.arange(len(poly))])
            cells.append(col)
        cx, cy = self._display(q)
        for a in range(3):
            for s_i, sign in enumerate((1.0, -1.0)):
                # a true 3D segment along its axis (user, 29 October 2026, as in the games: never two handles on one
                # another): its length on screen shrinks as the axis turns toward the camera
                d = sign * axes[a]
                sx, sy = float(d @ right), float(d @ up)
                n = math.hypot(sx, sy)                   # the axis's share in the screen's plane
                if n < 1e-6:                             # along the line of sight: pulled along a fixed direction
                    ux, uy = math.cos(a * 2.0 * math.pi / 3.0) * sign, math.sin(a * 2.0 * math.pi / 3.0) * sign
                else:
                    ux, uy = sx / n, sy / n
                away = float(d @ fwd)                    # > 0: the axis points away from the camera
                front = away <= BACK_COS
                pulled = dr is not None and dr["kind"] == "handle" and dr["axis"] == a and dr["sign"] == sign
                base = _rgb(HOT_COLOR if pulled or self._hover == (a, sign) else HANDLE_COLOR)   # U1
                col = base if front else tuple(int(BACK_DIM * c) for c in base)
                mk = mark_px if front else BACK_SIZE * mark_px   # behind the node: smaller and darker (depth cue)
                e_px = end_px
                if pulled:
                    e_px = end_px + dr["pull"] / max(n, 0.2)    # the pulled marker follows the mouse on screen
                end = q + e_px * wpp * d
                if e_px * n > ring_px + mk:              # the spoke from the ring's edge on screen to the marker
                    w = ux * right + uy * up
                    add(np.array([q + ring_px * wpp * w, end - mk * wpp * w]), col)
                # the handle's icon, upright on screen (user, 8 November 2026, after the space-flight games' node:
                # one shape per axis, + and - alike; inside, its sign + or -; no text label)
                for poly in _icon(a, sign > 0):
                    add(end + mk * wpp * (poly[:, :1] * right + poly[:, 1:] * up), col)
                ex, ey = self._display(q + end_px * wpp * d)      # the marker at rest, where a press takes it
                ends.append(dict(axis=a, sign=sign, x=ex, y=ey, sx=ux, sy=uy, away=away))
        width = LINE_WIDTH[0] if self.row() == 0 else LINE_WIDTH[1]                   # U8
        v._poly(f"{NAME}glyph", np.concatenate(pts), lines=np.concatenate(lines),
                cell_rgb=np.array(cells, np.uint8), line_width=width, front=True)   # (over the bodies, user)
        corner = q + (BOX_RIGHT_F * right + BOX_UP_F * up) * px * wpp                   # U4: beside the handles
        v._labels(f"{NAME}value_lbl", corner[None], [self._value_text()], LABEL_COLOR, LABEL_PX, box=True)
        self._screen = dict(cx=cx, cy=cy, ring=ring_px, mark=mark_px, ends=ends)

    def _value_text(self) -> str:
        """U4: the node's data box (as the objects' boxes): its size, its pnr components (P N R), a burn's duration,
        its instant and, still to come, the time left before it."""
        m = self.target["m"]
        imp = m["type"] == "impulse"
        vec = np.asarray(m.get("dv_mps" if imp else "accel_mps2", [0.0, 0.0, 0.0]), float)
        d = 1 if imp else 2
        out = [f"DV {np.linalg.norm(vec):.1f} M/S" if imp else f"ACC {np.linalg.norm(vec):.2f} M/S2"]
        if self._rv is not None:
            rn, vn = self._rv
            icrf = prop.frame_matrix(m.get("frame", "rtn"), rn, vn, self.v.truth.body.equator()) @ vec
            p = prop.pnr_matrix(rn, vn).T @ icrf
            out.append(f"P {p[0]:+.{d}f}  N {p[1]:+.{d}f}  R {p[2]:+.{d}f}")
        if not imp:
            out.append(f"DUR {float(m.get('duration_s', 0.0)):g} S")
        t = float(m["t_s"])
        out.append(f"T {t:.1f} S")
        if t > float(self.v.t) + 1e-9:
            out.append(f"IN {t - float(self.v.t):.1f} S")
        return "\n".join(out)

    def _display(self, w: np.ndarray) -> Tuple[float, float]:
        x, y = cu.project(self.v.plotter.renderer, w)[0]
        return float(x), float(y)

    # ------------------------------------------------------------------ the mouse
    def install(self, iren) -> None:
        """Observers before the view's own (its click) and the camera style's: a press on the node is the node's."""
        for ev, fn in (("LeftButtonPressEvent", self._press), ("MouseMoveEvent", self._move),
                       ("LeftButtonReleaseEvent", self._release)):
            tag = [None]

            def cb(obj, _ev, fn=fn, tag=tag):
                if fn(*obj.GetEventPosition()):
                    obj.GetCommand(tag[0]).SetAbortFlag(1)
            tag[0] = iren.AddObserver(ev, cb, 2.0)

    def _hit(self, x: float, y: float):
        """What lies under the display point: a handle's marker (its end dict), "ring", or None."""
        s = self._screen
        if s is None or self.target is None:
            return None
        hit = [e for e in s["ends"] if math.hypot(x - e["x"], y - e["y"]) <= s["mark"] + PICK_PAD_PX]
        if hit:                                          # markers on one another: the one in front of the node
            return min(hit, key=lambda e: (e["away"], math.hypot(x - e["x"], y - e["y"])))
        if math.hypot(x - s["cx"], y - s["cy"]) <= s["ring"] + PICK_PAD_PX:
            return "ring"
        return None

    def _press(self, x: float, y: float) -> bool:
        near = self._hit(x, y)
        if near is None:
            return False
        if near == "ring":
            self._drag = dict(kind="time", base=self._base_path())
            return True
        self._drag = dict(kind="handle", axis=near["axis"], sign=near["sign"], end=near, mouse=(x, y), pull=0.0,
                          last=time.perf_counter())
        self._timer.start()
        return True

    def _move(self, x: float, y: float) -> bool:
        dr = self._drag
        if dr is None:                                   # U1: the handle or ring under the mouse lit (no drag)
            near = self._hit(x, y)
            hover = near if near in (None, "ring") else (near["axis"], near["sign"])
            if hover != self._hover:
                self._hover = hover
                self.place()
                self.v._render()
            return False
        if dr["kind"] == "handle":
            dr["mouse"] = (x, y)
            e = dr["end"]
            stop = PULL_F * NODE_PX * self.v.ui_scale
            dr["pull"] = float(np.clip((x - e["x"]) * e["sx"] + (y - e["y"]) * e["sy"], -stop, stop))
            self.place()
            self.v._render()
            return True
        t = self._time_at(dr["base"], x, y)
        if t is not None and abs(t - float(self.target["m"]["t_s"])) > 1e-6:
            self.target["m"]["t_s"] = round(t, 3)
            self._edited(False)
        return True

    def _release(self, _x: float, _y: float) -> bool:
        if self._drag is None:
            return False
        self._stop_drag()
        self._edited(True)
        return True

    def _stop_drag(self) -> None:
        self._timer.stop()
        self._drag = None

    def _tick(self) -> None:
        """A held handle: its pull changes the value along its axis (square law, signed)."""
        dr = self._drag
        if dr is None or dr["kind"] != "handle" or self.target is None:
            self._timer.stop()
            return
        now = time.perf_counter()
        dt, dr["last"] = now - dr["last"], now
        stop = PULL_F * NODE_PX * self.v.ui_scale
        frac = dr["pull"] / stop if stop > 0 else 0.0
        if abs(frac) < 1e-6:
            return
        c = self._preview()
        if c is None or c["node"] is None:
            return
        m = self.target["m"]
        key, rate = ("dv_mps", DV_RATE) if m["type"] == "impulse" else ("accel_mps2", ACCEL_RATE)
        delta = dr["sign"] * rate * frac * abs(frac) * dt               # along the handle's pnr axis
        rn, vn = c["node"]
        d_icrf = prop.pnr_matrix(rn, vn)[:, dr["axis"]] * delta
        d_own = prop.frame_matrix(m.get("frame", "rtn"), rn, vn, self.v.truth.body.equator()).T @ d_icrf   # in the manoeuvre's own frame
        new = [round(float(x), 4) for x in np.asarray(m.get(key, [0.0, 0.0, 0.0]), float) + d_own]
        old = m.get(key)
        if old is not None and [float(x) for x in old] == new:   # (below the value's rounding: nothing changed, no
            return                                               # edit, no redraw)
        m[key] = new
        self._edited(False)

    def _edited(self, final: bool) -> None:
        self.edits += 1
        if self.live:
            self.state = "draft"                         # (U3: changed by the user, a draft again)
        self.invalidate()
        cb = self.target["on_edit"] if self.target else None
        if cb is not None:
            cb(final)
        self.v.node_edited(final)                       # (SimView: the live preview told, at most 2/s)
        if final:
            self._frame_pending = False
            self.v._draw_frame()
        else:
            self._frame_soon()

    def _frame_soon(self) -> None:
        """One frame drawn after the events of this turn of the event loop (audit 3, 17 December 2026: a drag along
        the path and a held handle drew a whole frame at every mouse move and every tick); the edit's state is up to
        date at once, only the drawing waits."""
        if getattr(self, "_frame_pending", False):
            return
        self._frame_pending = True

        def go() -> None:
            if self._frame_pending:
                self._frame_pending = False
                if self.v.truth is not None and not getattr(self.v.plotter, "_closed", False):
                    self.v._draw_frame()                # (not once the view is closed: its window is gone)
        QTimer.singleShot(0, go)

    # ------------------------------------------------------------------ the node along its path
    def _base_path(self) -> Optional[dict]:
        """The places the node can take: the body's path without this manoeuvre (its records before any change,
        then the preview of its other manoeuvres), from the playback time on, as the view draws it."""
        i = self.row()
        if i is None:
            return None
        tr, m = self.v.truth, self.target["m"]
        ms = self.target["owner"].get("manoeuvres", [])
        others = [x for x in ms if x is not m]
        st = self._start(i, self._t_from(ms))
        if st is None:
            return None
        t0, r0, v0 = st
        ts, r, _v, _pre = prop.preview_path(tr.body, self._bodies(), r0, v0, t0, self.v.horizon(), others,
                                            PREVIEW_STEP_S)
        lo = max(self.t_min(), float(tr.t_appear_s[i]))
        ks = np.flatnonzero(np.isfinite(tr.r_km[:, i, 0]) & (tr.t_s >= lo) & (tr.t_s < t0))
        rec = self._to_view(tr.t_s[ks], tr.r_km[ks, i]) if len(ks) else np.zeros((0, 3))
        keep = ts >= lo
        pts = np.concatenate([rec, self._to_view(ts[keep], r[keep])])
        times = np.concatenate([tr.t_s[ks], ts[keep]])
        if self.v._full_projection():
            pts = self.v._to_plane(pts)
        return dict(t=times, pts=pts)

    def _time_at(self, base: Optional[dict], x: float, y: float) -> Optional[float]:
        """The time of the path's point nearest to the display point (x, y) (on its segments)."""
        if base is None or len(base["t"]) < 2:
            return None
        d = cu.project(self.v.plotter.renderer, base["pts"])   # (every point at once, audit 3: one per point before)
        a, b = d[:-1], d[1:]
        ab = b - a
        L2 = np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-12)
        u = np.clip(np.einsum("ij,ij->i", np.array([x, y]) - a, ab) / L2, 0.0, 1.0)
        dist = np.linalg.norm(a + u[:, None] * ab - np.array([x, y]), axis=1)
        k = int(np.argmin(dist))
        t = base["t"][k] + u[k] * (base["t"][k + 1] - base["t"][k])
        return float(np.clip(t, self.t_min() if self.live else 0.0, self.v.horizon()))

