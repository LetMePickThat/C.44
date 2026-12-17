"""The Info panel: the texts of a multitrack, a track, a data-link object, a body, the ship; closest approaches and orbits; the panel's widths.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple
import numpy as np
from radar.plan import optimizer as opt
from ui.common import controls as uc
from truth import engine, geometry as sgeo, propagate as prop, scenario as scn
from ui.common.track_names import track_name
from ui.common.simview.constants import (
    BODY_NAMES, BODY_SEL, CPA_REFINE_ITER, INFO_WIDEST, LINK_SEL, MT_SEL, OWNSHIP, OWNSHIP_IDENTITY, TRACKS_SEL,
    TRACK_SEL, VIEW_KEY_H,
)
from ui.common.simview.util import _rows_at, symbol_path
from ui.common.simview.texts import (
    _aspect_text, _char_text, _dist_text, _kv, _vec_lines, body_info_lines, selected_tracks, track_mode_name,
)


class InfoMixin:
    """SimView's info text methods (see the module's docstring)."""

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
        r_s, v_s = _rows_at(self.truth, t_now, [0])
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
        c = self._cpa_cache.get(i)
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
            r, _ = _rows_at(tr, t, [0, i])               # (the two rows alone: 44 reads of every row before)
            d = float(np.linalg.norm(r[1] - r[0]))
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
        # (what _keep_cpa needs to keep it while the live record grows: its column, the record of the smallest
        # range and that range, the geometry's length then)
        self._cpa_cache[i] = (min(self.t, t_cpa), t_cpa, res, j, ia, float(g.range_km[ia, j]), len(g.t_s))
        return res

    def _keep_cpa(self, n_g_old: int) -> None:
        """The live record grew by the geometry's records from n_g_old: a closest approach of the Info box kept when
        it was not at the former last record and no new record comes closer (its record still the nearest: the same
        refinement); the others computed again when asked (they were all thrown away at every refresh)."""
        g = self.g
        keep = {}
        for i, c in self._cpa_cache.items():
            j, ia, r_ia, n_g = c[3], c[4], c[5], c[6]
            if n_g != n_g_old or ia >= n_g_old - 1:
                continue
            new = g.range_km[n_g_old:, j]
            new = new[np.isfinite(new)]
            if not new.size or float(new.min()) >= r_ia:
                keep[i] = c[:6] + (len(g.t_s),)
        self._cpa_cache = keep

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
