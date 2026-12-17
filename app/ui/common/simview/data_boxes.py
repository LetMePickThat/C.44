"""The data boxes beside the symbols: their placement and texts, the closest approaches, the live tracks' and RVs' values.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple
import numpy as np
from ui.common import camera_util as cu
from ui.common.simview.constants import (
    BOX_CHAR_W, BOX_GAP, BOX_LINE_H, BOX_MAX_PLACED, BOX_PAD_PX, BOX_PLACES, BOX_RETURN_PX, BOX_RINGS,
    CPA_LIVE_CHUNK, DATA_FONT, DYN, MUTED_COLOR, NODE_BOX_PX, SELECT_PX, SYMBOL_PX, TEXT_COLOR,
)
from ui.common.simview.util import _pairs
from ui.common.simview.texts import _aspect_text, _dist_text, _rcs_text


class DataBoxesMixin:
    """SimView's data boxes methods (see the module's docstring)."""

    def _box_anchor(self, q: np.ndarray) -> np.ndarray:
        """The top-left corner of each body's data box: right of its selection square (BOX_GAP of a symbol apart,
        user 30 October 2026: right of the symbol, the square covered it when the body was selected), level with the
        symbol's top, at the UI size; the box never covers the symbol nor its square."""
        cam = self.plotter.camera
        pos, fwd, up, right = cu.camera_basis(cam)
        k = cu.world_per_px(self.plotter, cam) * 0.5 * SYMBOL_PX * self.ui_scale
        half = np.maximum((q - pos) @ fwd, 1e-12)[:, None] * k   # half a symbol, world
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
        # every place of every box at once (rings x BOX_PLACES, ring-major: the order tried), then per box all its
        # tries tested against the rectangles taken in one numpy pass (a Python loop of up to 26 tests per box before)
        r_, dx_, dy_ = (np.array(v, float) for v in zip(*[(r, dx, dy) for r in range(1, BOX_RINGS + 1)
                                                          for dx, dy in BOX_PLACES]))
        bws, bhs = sizes[:, :1], sizes[:, 1:]
        px = side * r_ * dx_ - np.where(dx_ < 0, bws, np.where(dx_ == 0, 0.5 * bws, 0.0))
        py = (np.where((r_ == 1) & (dy_ == 0), half, side * r_ * dy_)
              + np.where(dy_ > 0, bhs, np.where((dy_ == 0) & (r_ > 1), 0.5 * bhs, 0.0)))
        n_places = len(r_)
        for k, (name, n, q, text) in enumerate(items):
            if not front[k]:
                continue
            bw, bh = sizes[k]
            key = (name, text.split("\n", 1)[0])
            was = last.get(key)
            cand = np.r_[0, [was] if was is not None else [], np.arange(n_places)].astype(int)
            pad = np.r_[BOX_RETURN_PX, [0.0] if was is not None else [], np.full(n_places, BOX_PAD_PX)][:, None]
            xs, ys = xy[k, 0] + px[k, cand], xy[k, 1] + py[k, cand]
            t = taken[:n_taken + k]
            ok = ~((xs < 0.0) | (ys - bh < 0.0) | (xs + bw > w) | (ys > h))
            ok &= ~np.any((xs[:, None] < t[:, 2] + pad) & (xs[:, None] + bw > t[:, 0] - pad)
                          & (ys[:, None] - bh < t[:, 3] + pad) & (ys[:, None] > t[:, 1] - pad), axis=1)
            slot = int(cand[int(np.argmax(ok))]) if ok.any() else (was or 0)
            self._box_slots[key] = slot
            x, y = xy[k, 0] + px[k, slot], xy[k, 1] + py[k, slot]
            taken[n_taken + k] = (x, y - bh, x + bw, y)
            scale = max(float((q - pos) @ fwd), 1e-12) * wpp
            anchors[name][n] = q + px[k, slot] * scale * right + py[k, slot] * scale * up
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
        if c is not None and c[0] == self._rec_key() and c[1] == k0:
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
            self._cpa_all_cache = (self._rec_key(), k0, (t_c, d_c, reached))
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
        if key is not None and key[0] is c and key[1] == self.t and key[2] == self._rec_key():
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
        self._live_cache = (c, self.t, self._rec_key(), (t_c, d_c, reached))
        return t_c, d_c, reached
