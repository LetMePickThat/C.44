"""The events: their marks along the paths, the slider's marks, the live (ownship manoeuvre) marks, the marks' and paths' groups.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
import numpy as np
from truth import fast
from ui.common.simview.constants import (
    BOX_CHAR_W, BOX_LINE_H, CLICK_PX, DYN, LIVE_MARK, MARK_FONT, MARK_GROUP_PX, MARK_PX, MUTED_COLOR,
)
from ui.common.simview.util import _rows_at, _shade_periods, symbol_path


class MarkersMixin:
    """SimView's markers methods (see the module's docstring)."""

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
            for a, b in _shade_periods(self.g.t_s, self.g.ship_shadow > 0.0):
                shade.append((a, "ship enters the shadow"))
                if b < self.t_known():
                    shade.append((b, "ship leaves the shadow"))
        self.events = sorted(ev + shade)
        span = max(self.span(), 1e-9)
        marks = [(int(round(10000 * t / span)), f"{t:.1f} s  {text}") for t, text in self.events]
        if marks != self.__dict__.get("_event_marks"):   # (the live record: the same marks at most refreshes)
            self._event_marks = marks
            self.slider.set_marks(marks)

    def _compute_markers(self) -> None:
        """The events' places, drawn at each frame (_draw_markers); L5: those within the run computed so far."""
        tr = self.truth
        t_end = float(tr.t_s[-1])
        times, pts, labels, rows, refs = [], [], [], [], []
        c = self.__dict__.get("_marker_pts")
        if c is None or c[0] != self._rec_gen:          # (kept while the live record only grows: its past the same)
            c = self._marker_pts = (self._rec_gen, {})
        for t, text, ref in self._marker_events():
            if t > t_end + 1e-9:
                continue
            oid = text.split()[0]
            if oid not in tr.ids:
                continue
            row = tr.row(oid)
            q = c[1].get((t, row))
            if q is None:
                q = c[1][(t, row)] = _rows_at(tr, t, [row])[0][0]   # (the event's body alone)
            if np.isfinite(q[0]):
                times.append(t)
                pts.append(q)
                labels.append(text)
                rows.append(row)
                refs.append(ref)
        self._markers = (np.array(times, float), np.array(pts, float).reshape(-1, 3), labels, np.array(rows, int))
        self._marker_refs = refs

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
        return bool(self.live_marks and self._radar_active() and self._global() and self.cb_planned.isChecked())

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
                r = _rows_at(tr, t, [0])[0][0]
                if np.isfinite(r[0]):
                    keys.append(str(ln["key"]))
                    q.append(r)
        if q:
            self._live_pts = (keys, np.array(q))
            self._glyph(f"{DYN}live_marks", self._live_pts[1], LIVE_MARK, MARK_PX, color=_tk.SELECT, line_width=2)
        h = float(self.radar.horizon)
        if self.t < h <= t_end:
            r, v = _rows_at(tr, h, [0])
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
