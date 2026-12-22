#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK LOG -- the track events of a played run kept in a text file (user, 18 December 2026: tracks drop and reopen,
the identity is lost; the run left no trace of why). A measurement tool, no effect on what is played or drawn.

The engine process (ui/common/radar_process.py) gives the tracker's own events of every step (Player._take: opened,
re-acquired, lost, dropped, with the cause the tracker states) to TrackLog.push, and every track snapshot the Player
exports (the live tracks at the tick's last step) to TrackLog.update, which writes them with the nearest neighbour.
Written to <work file>.track_events.txt (overwritten at each opening of the player), one line per event, columns
separated by " | ":
  t_s | track | event | level | mode | identity | why | job | updates | nearest | d_km | d_sigma
events: opened, re-acquired (a number back from the coast list), lost (kept in the coast list: why = the loss cause),
dropped (why = "merged into Tn", out of the domain, the CMS's cut-off, ...), identity (the CMS's or the operator's
identity changed: "old -> new", from the snapshots), reset (the play went back in time: a seek or a restart).
nearest / d_km / d_sigma: the nearest other live track, its distance in km and in transverse sigmas of this track
(range x angular sigma), from the last snapshot before the event for an end (lost, dropped), from the snapshot
after it for an opening; "-" when this track is not in that snapshot (it opened and ended within one tick). The
snapshot is up to one tick (about 0.1 s) away from the event: the distances are approximate.
LOAD lines (user, 19 December 2026: are the losses a face's shedding?): every tool.display.track_log_load_period_s of
scenario time, TrackLog.load (called with each engine step by the same wrapper) writes one comment line (starting "#LOAD",
so a reader of the events skips it):
  #LOAD | t_s | tws | ku | other | then, for each face 0..3, 8 fields: s_search ku_search s_conf ku_conf ku_upd lost fill level
t_s = the start of the period; the looks counted over the period (search looks of the volumes, confirmation looks, the Ku
updates of the tracks, the looks lost by rotation); fill = the face's loop buffer at the period's end (0..1+), level = the
shedding level reached in the period (0 none, 1 P5, 2 P4); tws / ku / other = the live tracks by mode at the last snapshot.
LOSSX lines (user, 19 December 2026: why does a group of TWS tracks lose its detections?): for every TWS "lost", one comment
line after the loss, "#LOSSX", read from the tracker (the lost track kept in its coast list: last association, updates) and
from what the log kept for tool.display.track_log_det_keep_s of scenario time (the S detections of every step, the tracks'
states every track_log_hist_dt_s):
  #LOSSX | t_s | track | volume | since_tws_s | before | idle_s | updates | dets_beam | dets_gate | by_other | known | to_confirm | none | others
since_tws_s: time since the track entered TWS (a mode change from Ku, or its opening), before: the mode / event it came from
(a Ku -> TWS change sets the clock of the rule to that instant, radar/loop/track.py _set_mode); idle_s: the time without
association when it was lost; dets_beam: the S detections of the idle span within the gate's angle of the track's state at
their instant (the larger of GATE_SIGMA sigmas and MERGE_HPBW beamwidths, the manoeuvre envelope not counted); dets_gate: of
those, the ones also within GATE_SIGMA range sigmas; of dets_gate, what became of them: by_other (updated another track,
"others" lists their numbers), known (a plot known: job -2, not confirmed again), to_confirm (sent to a confirmation),
none (job -1 and no track at the loss: no confirmation, a direction no face observes, or not decided yet). dets_gate = 0: the radar saw nothing at the track's place (no S detection
at all), the cause is upstream of the association.
CHG lines (user, 20 December 2026: why does a Ku track become a TWS one, and what precedes a Ku loss?): every level and mode
change the tracker makes (events "level" and "mode"), one comment line "#CHG", in the order of the events:
  #CHG | t_s | track | kind (level / mode) | from | to | score | the track's mode after the change
for a level change `score` is the CMS's threat score that gave it. LOSSK lines: for every Ku "lost" (angular uncertainty),
one comment line "#LOSSK" read from the tracker's coast list and the last snapshot:
  #LOSSK | t_s | track | volume | level | idle_s | updates | misses | since_manoeuvre_s | sa_kmps2 | sigma_deg | snap_age_s | since_level_s | level_change
idle_s: time since the last association / Ku update (t_assoc); misses: consecutive missed Ku updates counted by the tracker;
since_manoeuvre_s: time since a manoeuvre was detected (the process noise is raised for MANOEUVRE_HOLD_S after it);
sigma_deg: the angular sigma of the last snapshot before the loss (snap_age_s old); since_level_s / level_change: the last
level change of the track ("from>to").
CLS lines (user, 20 December 2026: RV and decoy are often confused; the scenario holds no decoy): every
tool.display.track_log_cls_period_s of scenario time, one "#CLS" comment line per live track, and one when the track ends
(from its last snapshot, tag "end"):
  #CLS | t_s | track | tag (live / end) | identity | ort | level | updates | top class | p_top | probabilities (NAME=p ...) |
  rcs_s mean sd n | rcs_ku mean sd n | speed_kmps
the probabilities and the RCS statistics are the ones the CMS classified with (snapshot "class_probs" and "char").
Switched with the Player's perf log (tool.display.perf_log): off, nothing is written. Read by tools/track_loss_diag.py.
"""
from __future__ import annotations

import collections
import math
from typing import Dict, Iterable, Optional

import numpy as np

from infra.params import P

ENABLED = bool(P.get("tool.display.perf_log"))
LOAD_PERIOD_S = float(P.get("tool.display.track_log_load_period_s"))
CLS_PERIOD_S = float(P.get("tool.display.track_log_cls_period_s"))
DET_KEEP_S = float(P.get("tool.display.track_log_det_keep_s"))
HIST_DT_S = float(P.get("tool.display.track_log_hist_dt_s"))
GATE_SIGMA = float(P.get("tool.loop.track_gate_sigma"))
MERGE_HPBW = float(P.get("tool.loop.merge_hpbw"))
LOAD_FIELDS = ("s_search", "ku_search", "s_conf", "ku_conf", "ku_upd", "lost", "fill", "level")


class TrackLog:
    def __init__(self, path: str):
        self._f = open(path, "w", encoding="utf-8")
        self._f.write("# Radar Mission Player: track events (ui/common/track_log.py)\n")
        self._f.write("# t_s | track | event | level | mode | identity | why | job | updates | nearest | d_km | d_sigma\n")
        self._live: Dict[int, dict] = {}              # the tracks of the last snapshot
        self._pend: list = []                         # the tracker's events not written yet
        self._t = float("-inf")
        self._f.write("# #LOAD | t_s | tws | ku | other | per face 0..3: " + " ".join(LOAD_FIELDS) + "\n")
        self._k: Optional[int] = None                 # the LOAD period under way (index)
        self._n = np.zeros((4, 6))                    # its looks per face: the first six fields
        self._fill = np.zeros(4)
        self._lv = np.zeros(4, int)
        self._f.write("# #LOSSX | t_s | track | volume | since_tws_s | before | idle_s | updates | dets_beam | dets_gate | "
                      "by_other | known | to_confirm | none | others\n")
        self._dets: collections.deque = collections.deque()    # (t, range km, direction, S beamwidth, the detection)
        self._hist: Dict[int, collections.deque] = {}          # track -> (t, r km, v km/s, angle sigma deg, range sigma km)
        self._tws: Dict[int, tuple] = {}                       # track -> (t it entered TWS, what it came from)
        self._chg: list = []                                   # the level / mode changes not written yet
        self._cls_k = -1                                       # the CLS period last written (index)
        self._f.write("# #CLS | t_s | track | tag | identity | ort | level | updates | top | p_top | probabilities | "
                      "rcs_s mean sd n | rcs_ku mean sd n | speed_kmps\n")
        self._lvl: Dict[int, tuple] = {}                       # track -> (t, from, to) of its last level change
        self._f.write("# #CHG | t_s | track | kind | from | to | score | mode after\n")
        self._f.write("# #LOSSK | t_s | track | volume | level | idle_s | updates | misses | since_manoeuvre_s | sa_kmps2 | "
                      "sigma_deg | snap_age_s | since_level_s | level_change\n")

    def _keep_dets(self, st) -> None:
        """The S detections of one step (never raises)."""
        ds = [d for d in getattr(st, "detections", ()) if str(d.band) == "S" and getattr(d, "dir_meas", None) is not None]
        if not ds:
            return
        lid = np.asarray(st.lk_id, np.int64) if hasattr(st, "lk_id") else None
        for d in ds:
            hp = math.nan
            try:
                j = int(np.searchsorted(lid, int(d.look_id))) if lid is not None else None
                if j is not None and j < len(lid) and int(lid[j]) == int(d.look_id):
                    hp = float(st.look_object(j).hpbw_deg)
            except Exception:
                pass
            self._dets.append((float(d.t_s), float(d.range_km), np.asarray(d.dir_meas, float), hp, d))   # (the detection itself:
            #  its job / track are set when the radar decides it, later than its step: read at the loss)
        t1 = float(st.t1_s)
        while self._dets and self._dets[0][0] < t1 - DET_KEEP_S:
            self._dets.popleft()

    def load(self, st, thermal: Optional[dict]) -> None:
        """One engine step (Step / FastStep) and the faces' thermal status ({face: (fill, level, alert)}): accumulated by
        period, a LOAD line written when the period ends. Never raises (a measurement tool)."""
        try:
            k = int(math.floor(float(st.t1_s) / LOAD_PERIOD_S + 1e-9))
            if self._k is None or k < self._k:         # (first step, or the play went back in time: start again)
                self._k = k
                self._n[:] = 0.0
                self._lv[:] = 0
            elif k > self._k:
                self._write_load()
                self._k = k
                self._n[:] = 0.0
                self._lv[:] = 0
            self._keep_dets(st)
            n = self._n
            if getattr(st, "n_looks", 0):
                ev = st.ev
                faces = np.asarray(ev["face"])[st.lk_e].astype(int)
                bands = np.asarray(ev["band"])[st.lk_e].astype(int)       # 0 S, 1 Ku
                for b in (0, 1):
                    n[:, b] += np.bincount(faces[bands == b], minlength=4)[:4]
            elif getattr(st, "looks", None):
                for lk in st.looks:
                    n[int(lk.face), 0 if lk.band == "S" else 1] += 1.0
            for lk in getattr(st, "conf_looks", ()):
                n[int(lk.face), 2 if lk.band == "S" else 3] += 1.0
            for h in getattr(st, "track_hits", ()):
                n[int(h["face"]), 4] += 1.0
            n[:, 5] += np.asarray(getattr(st, "lost", np.zeros(4)), float)[:4]
            for f, (fill, lv, _a) in (thermal or {}).items():
                self._fill[int(f)] = float(fill)
                self._lv[int(f)] = max(int(self._lv[int(f)]), int(lv))
        except Exception:
            pass

    def _write_load(self) -> None:
        modes = [str(d.get("mode", "")) for d in self._live.values()]
        tws, ku = modes.count("tws"), modes.count("ku")
        cols = []
        for f in range(4):
            cols += [f"{int(x)}" for x in self._n[f]] + [f"{self._fill[f]:.2f}", str(int(self._lv[f]))]
        self._f.write(f"#LOAD | {self._k * LOAD_PERIOD_S:.1f} | {tws} | {ku} | {len(modes) - tws - ku} | "
                      + " ".join(cols) + "\n")

    def push(self, e: dict) -> None:
        """One tracker event (TrackManager.events row) of a step; written by the next update."""
        ev = str(e.get("event"))
        if ev in ("opened", "re-acquired", "lost", "dropped"):
            self._pend.append(dict(e))
        if ev in ("level", "mode"):
            self._chg.append(dict(e))
        if ev in ("opened", "re-acquired", "mode"):     # (the instant a track enters TWS, for the #LOSSX line)
            tid = int(e["track"])
            if str(e.get("mode")) == "tws":
                self._tws[tid] = (float(e["t_s"]), str(e.get("previous") or ev))
            else:
                self._tws.pop(tid, None)

    @staticmethod
    def _nearest(tid: int, d: Optional[dict], others: Dict[int, dict]):
        if d is None:
            return "-", "-", "-"
        r = np.asarray(d["r_km"], float)
        best = None
        for k, o in others.items():
            if k != tid:
                dk = float(np.linalg.norm(np.asarray(o["r_km"], float) - r))
                if best is None or dk < best[0]:
                    best = (dk, k)
        if best is None:
            return "-", "-", "-"
        sig = max(float(np.linalg.norm(r)) * math.radians(float(d.get("sigma_deg", 0.0))), 1e-9)
        return str(best[1]), f"{best[0]:.3f}", f"{best[0] / sig:.2f}"

    def _lossx(self, te: float, tid: int, e: dict, tr) -> None:
        """The #LOSSX line of a TWS track lost at te (tr: the track kept in the coast list, or None)."""
        t_as = float(getattr(tr, "t_assoc", math.nan)) if tr is not None else math.nan
        t0 = t_as if math.isfinite(t_as) else te - DET_KEEP_S
        t_in, before = self._tws.get(tid, (math.nan, "-"))
        hist = self._hist.get(tid)
        n_b = n_g = 0
        kind = collections.Counter()
        others = []
        if hist:
            for td, rk, dd, hp, det in self._dets:
                trk, job = int(getattr(det, "track", -1)), int(getattr(det, "job", -1))
                if td < t0 - 1e-9 or td > te + 1e-9:
                    continue
                h = min(hist, key=lambda x: abs(x[0] - td))
                if abs(h[0] - td) > 2.0 * max(HIST_DT_S, 0.1) + 1.0:
                    continue
                pos = h[1] + h[2] * (td - h[0])
                rr = float(np.linalg.norm(pos))
                ang = math.degrees(math.acos(max(-1.0, min(1.0, float(pos @ dd) / max(rr, 1e-12)))))
                if ang > max(GATE_SIGMA * h[3], MERGE_HPBW * (hp if math.isfinite(hp) else 0.0)):
                    continue
                n_b += 1
                if abs(rk - rr) > GATE_SIGMA * h[4]:
                    continue
                n_g += 1
                if trk >= 0 and trk != tid:
                    kind["other"] += 1
                    others.append(trk)
                elif job == -2:
                    kind["known"] += 1
                elif job >= 0:
                    kind["conf"] += 1
                else:
                    kind["none"] += 1
        sid = getattr(tr, "sid", "") if tr is not None else ""
        self._f.write(f"#LOSSX | {te:.3f} | {tid} | {sid} | "
                      f"{(te - t_in) if math.isfinite(t_in) else float('nan'):.1f} | {before} | "
                      f"{(te - t_as) if math.isfinite(t_as) else float('nan'):.1f} | {getattr(tr, 'n_upd', '')} | {n_b} | {n_g} | "
                      f"{kind['other']} | {kind['known']} | {kind['conf']} | {kind['none']} | "
                      f"{','.join('T' + str(o) for o in sorted(set(others))[:6])}\n")

    def _cls(self, t: float, tid: int, d: dict, tag: str) -> None:
        """One #CLS line of a track from its snapshot row d."""
        pr = d.get("class_probs") or {}
        top = max(pr, key=pr.get) if pr else "-"
        ch = d.get("char") or {}
        stat = lambda k: " ".join("-" if v is None else f"{float(v):.2f}" for v in (ch.get(k) or (None, None, 0)))
        sp = ch.get("speed_kmps")
        self._f.write(f"#CLS | {t:.3f} | {tid} | {tag} | {d.get('identity', '')} | {int(bool(d.get('ort')))} | "
                      f"{d.get('level', '')} | {d.get('updates', '')} | {top} | {pr.get(top, math.nan):.3f} | "
                      f"{' '.join(f'{k}={v:.3f}' for k, v in sorted(pr.items()))} | {stat('rcs_s')} | {stat('rcs_ku')} | "
                      f"{'-' if sp is None else format(float(sp), '.3f')}\n")

    def _lossk(self, te: float, tid: int, tr) -> None:
        """The #LOSSK line of a Ku track lost at te (tr: the track kept in the coast list, or None)."""
        d = self._live.get(tid) or {}
        t_as = float(getattr(tr, "t_assoc", math.nan)) if tr is not None else math.nan
        t_man = float(getattr(tr, "t_man", -math.inf)) if tr is not None else -math.inf
        lv = self._lvl.get(tid)
        snap_age = te - float(d["t_s"]) if "t_s" in d else math.nan
        self._f.write(f"#LOSSK | {te:.3f} | {tid} | {getattr(tr, 'sid', '')} | {d.get('level', getattr(tr, 'level', ''))} | "
                      f"{(te - t_as) if math.isfinite(t_as) else float('nan'):.1f} | {getattr(tr, 'n_upd', '')} | "
                      f"{getattr(tr, 'misses', '')} | {(te - t_man) if math.isfinite(t_man) else float('inf'):.1f} | "
                      f"{getattr(tr, 'sa_kmps2', math.nan):.3g} | {float(d.get('sigma_deg', math.nan)):.4f} | {snap_age:.2f} | "
                      f"{(te - lv[0]) if lv else float('nan'):.1f} | {('%s>%s' % (lv[1], lv[2])) if lv else '-'}\n")

    def _line(self, t: float, tid: int, ev: str, d: Optional[dict], why: str = "", nn=("-", "-", "-"),
              extra: Optional[dict] = None) -> None:
        d = d or extra or {}
        self._f.write(f"{t:10.3f} | {tid} | {ev} | {d.get('level', '')} | {d.get('mode', '')} | "
                      f"{d.get('identity', '')} | {why} | {d.get('job', '')} | {d.get('updates', '')} | "
                      f"{nn[0]} | {nn[1]} | {nn[2]}\n")

    def update(self, t: float, tracks: Iterable[dict], coast: Optional[dict] = None) -> None:
        """tracks: the snapshot rows (TrackManager.snapshot)."""
        t = float(t)
        if t < self._t - 1e-9:
            self._f.write(f"{t:10.3f} | - | reset | | | | the play went back in time (from {self._t:.3f}) | | | | |\n")
            self._live.clear()
            self._pend.clear()
            self._dets.clear()
            self._hist.clear()
            self._tws.clear()
            self._chg.clear()
            self._lvl.clear()
            self._cls_k = -1
        self._t = t
        now = {int(d["track"]): d for d in tracks}
        for e in self._chg:
            tid, te, kind = int(e["track"]), float(e["t_s"]), str(e["event"])
            prev = e.get("previous", "")
            if kind == "level":
                new = e.get("level", "")
                self._lvl[tid] = (te, prev, new)
                self._f.write(f"#CHG | {te:.3f} | {tid} | level | {prev} | {new} | {float(e.get('score', math.nan)):.3f} | "
                              f"{e.get('mode', '')}\n")
            else:
                self._f.write(f"#CHG | {te:.3f} | {tid} | mode | {prev} | {e.get('mode', '')} | | {e.get('mode', '')}\n")
        self._chg.clear()
        for e in self._pend:
            tid, ev, te = int(e["track"]), str(e["event"]), float(e["t_s"])
            why = str(e.get("why", ""))
            if e.get("merged_into") not in (None, -1) and "merged" not in why:
                why = f"{why} (merged into T{e['merged_into']})".strip()
            if ev in ("lost", "dropped"):
                d = self._live.get(tid)
                if d is not None:
                    try:
                        self._cls(te, tid, d, "end")
                    except Exception:
                        pass
                self._line(te, tid, ev, d, why, self._nearest(tid, d, self._live), extra=e)
                if ev == "lost":
                    try:
                        if str(e.get("mode", (d or {}).get("mode", ""))) == "tws":
                            self._lossx(te, tid, e, (coast or {}).get(tid))
                        else:
                            self._lossk(te, tid, (coast or {}).get(tid))
                    except Exception:
                        pass
            else:
                d = now.get(tid)
                self._line(te, tid, ev, d, why, self._nearest(tid, d, now), extra=e)
        self._pend.clear()
        for tid, d in now.items():                      # (the states kept for the #LOSSX lines)
            h = self._hist.setdefault(tid, collections.deque())
            if not h or t - h[-1][0] >= HIST_DT_S - 1e-9:
                sg = float(d.get("sigma_deg", 0.0))
                h.append((t, np.asarray(d["r_km"], float), np.asarray(d.get("v_kmps", (0.0, 0.0, 0.0)), float), sg,
                          float(d.get("sigma_r_km", 0.0))))
            while h and h[0][0] < t - DET_KEEP_S:
                h.popleft()
        for tid in [k for k, h in self._hist.items() if k not in now and (not h or h[-1][0] < t - DET_KEEP_S)]:
            del self._hist[tid]
        for tid, d in sorted(now.items()):
            old = self._live.get(tid)
            if old is not None and str(old.get("identity")) != str(d.get("identity")):
                self._line(t, tid, "identity", d, f"{old.get('identity')} -> {d.get('identity')}")
        self._live = now
        k = int(math.floor(t / CLS_PERIOD_S + 1e-9))
        if k != self._cls_k and CLS_PERIOD_S > 0.0:
            self._cls_k = k
            for tid, d in sorted(now.items()):
                try:
                    self._cls(t, tid, d, "live")
                except Exception:
                    pass
        self._f.flush()

    def close(self) -> None:
        try:
            if self._k is not None:
                self._write_load()
            self._f.close()
        except Exception:
            pass


def new_log(path: Optional[str]) -> Optional[TrackLog]:
    return TrackLog(path) if (ENABLED and path) else None
