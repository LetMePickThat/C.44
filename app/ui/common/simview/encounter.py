"""The Scenario Editor's encounter planning: target marks and glyphs, encounter planes, node marks.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

from typing import Optional
import numpy as np
from truth import encounter as enc, geometry as sgeo
from ui.common.simview.constants import (
    CPA_CROSS, DYN, EQ_NODE_DOWN, EQ_NODE_UP, MARK_PX, MT_SEL, NODE_DOWN, NODE_UP, OWNSHIP, TARGET_BARS, TARGET_PX,
)
from ui.common.simview.util import _rows_at
from ui.common.simview.texts import _dist_text


class EncounterMixin:
    """SimView's encounter methods (see the module's docstring)."""

    def _mark_at(self, t: float, q: np.ndarray) -> np.ndarray:
        """A place of the central body's frame at the time t as the view draws the planned paths."""
        if self._global():
            return np.asarray(q, float)
        q = (q - _rows_at(self.truth, t, [0])[0][0]) @ self._view_axes(min(t, self.t_known()))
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
        if (c is None or c[0] != self._rec_key() or c[1] != sel.tobytes() or c[2] != pair or c[3] is not pre_a
                or c[4] is not pre_b):
            n_a = enc.orbit_normal(r_a, v_a)
            n_b = None if tgt is None else enc.orbit_normal(r_b, v_b)
            c = self._enc_cache = (self._rec_key(), sel.tobytes(), pair, pre_a, pre_b, n_a, n_b,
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
