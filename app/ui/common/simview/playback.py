"""The clock: time bounds, slider, play / pause / step / seek, speeds and pace, the playback tick, the time label.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import math
import time
from datetime import timedelta
import numpy as np
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QFont, QFontMetrics
from infra.params import P
from ui.common import controls as uc
from ui.common.player_perf import Timed
from truth import scenario as scn
from ui.common.simview.constants import ALERT_COLOR, FPS, MIN_IDLE_MS, PLAY_HEAVY_S, REPEAT_FRAME_MAX_S


class PlaybackMixin:
    """SimView's playback methods (see the module's docstring)."""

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
        """P1 (user, 29 October 2026), revised 13 December 2026: every element of the UI shown at start, a scenario
        loaded or not; on False only greys the view's keys (no scenario yet)."""
        self.view_panel.setEnabled(on)                  # (no scenario: every key shown, greyed; user 13 December 2026)
        self.view_panel.setVisible(True)
        radar_only = (self.lb_pace,)                    # (Truth / Radar / Both shown always, greyed without the radar)
        for i in range(self.play_bar.count()):
            w = self.play_bar.itemAt(i).widget()
            if w is not None:                           # (user, 11 December 2026: Truth / Radar / Both / Beams and
                w.setVisible(w not in radar_only or self._radar_on)   # the pace only with the radar)
        self.status.setVisible(True)
        self.progress.setVisible(True)
        self.side_panel.setVisible(True)
        self.info_panel.setVisible(True)

    def _enable_playback(self, on: bool) -> None:
        for w in (self.bt_back, self.bt_fwd, self.slider, self.cb_speed):
            w.setEnabled(on)
        self.bt_play.setEnabled(on and self._valid and not getattr(self, "_radar_pending", False))

    def set_valid(self, ok: bool) -> None:
        """The editor's validation (user, 30 October 2026): a scenario with problems cannot be played, Play greyed
        and any playback stopped; step and slider still show the last run."""
        self._valid = ok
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
            t = float(np.clip(v / 10000.0 * self.span(), 0.0, self.duration()))   # (L5: beyond the front, held at it)
            self._radar_seek(t)                          # (R5-min M8: the engine restarts there, empty; before the
            self.set_time(t)                             # frame, which showed the former plots at the new instant)

    def step(self, k: int) -> None:
        if self.truth is None:
            return
        tl = self.truth.t_s
        i = int(np.searchsorted(tl, self.t + (1e-9 if k > 0 else -1e-9), side="right" if k > 0 else "left"))
        i = i if k > 0 else i - 1
        t = float(np.clip(float(tl[int(np.clip(i, 0, len(tl) - 1))]), 0.0, self.duration()))
        self._radar_seek(t)
        self.set_time(t)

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
                    self._radar_seek(self.t)
                self.radar.play()
            self.timer.start(0)
            self.bt_play.setIcon(uc.std_icon(self.bt_play, "SP_MediaPause"))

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
            self._set_pace("radar stopped", f"color: {ALERT_COLOR};")
            self.lb_pace.setToolTip(err)
            return
        asked, got, alert = self.radar.pace()
        if asked is None:
            return
        self._show_radar_box()
        lag = bool(getattr(self.radar, "truth_lag", False))     # RTT-3: the truth stream holds the play back
        self._set_pace(f"x{asked:g} / " + (f"x{got:.0f}" if got is not None else "-")
                       + ("  TRUTH LAG" if lag else "") + ("  PREDICTING..." if self._predicting() else ""),
                       f"color: {ALERT_COLOR}; font-weight: bold;" if alert or lag else "")

    def _set_pace(self, text: str, style: str) -> None:
        """The pace badge's text and style, each set only when it changes (a style sheet set at every tick re-polished
        the label at every frame)."""
        if self.lb_pace.text() != text:
            self.lb_pace.setText(text)
        if self.__dict__.get("_pace_style") != style:
            self._pace_style = style
            self.lb_pace.setStyleSheet(style)

    def _predicting(self) -> bool:
        """RTT-5a (A10): after a live event the display's look-ahead record is computed again from the event on; until
        it is sim.stream.lookahead_s ahead of the instant shown again (less sim.stream.lead_s) the predicted future
        (PLN TRAJ, closest approach) stops short of its horizon."""
        if not getattr(self.radar, "live_events", None) or self.truth is None or getattr(self.truth, "complete", True):
            return False
        sp = self.__dict__.get("_stream_ahead")
        if sp is None:                                # (read once: two parameter reads per tick before)
            sp = self._stream_ahead = (float(P.get("sim.stream.lookahead_s")), float(P.get("sim.stream.lead_s")))
        return self.t_known() < min(self.t + sp[0], self.scenario_duration()) - sp[1]

    def _after_pause(self) -> None:
        if not self._playing:
            self._draw_frame()                        # (the data boxes' texts at t)
            self._draw_volumes()

    def _tick(self) -> None:
        """One frame; the next is scheduled after it with at least MIN_IDLE_MS left to the event loop, so the mouse
        (zoom, rotation) stays live during the playback whatever a frame costs."""
        if not self._playing:
            return
        own = self.__dict__.get("_active_frame") is None
        if own:                                       # (radar.active read once for the whole tick: _radar_active)
            self._active_frame = bool(self.radar.active)
        try:
            self._tick_now()
        finally:
            if own:
                self._active_frame = None

    def _tick_now(self) -> None:
        now = time.perf_counter()
        log = self._perf()
        if log is not None and self._tick_end is not None and now - self._tick_end < 1.0:   # (not after a pause)
            log.add("view.gap", now - self._tick_end, 0.0)
        c0 = time.thread_time()
        dt = (now - self._wall) * self._speeds[self.cb_speed.currentIndex()]
        self._wall = now
        t = self.t + dt
        active = self._radar_active()
        if active:                                    # R5-min M4: the instant the radar engine reached
            pump = getattr(self.radar, "pump", None)  # (the freshest turn of the engine process at the frame's start;
            if pump is not None:                      #  RadarLayer.t no longer drains the queue: audit 5, Fix D 7.3)
                pump()
            t = self.radar.t
            with Timed(log, "view.pace_box"):
                self._show_pace()
        if t >= self.duration():                      # L5: the end of the run, or the front: the clock waits there
            t = self.duration()
            if self._run_complete():
                self.toggle_play()
        if active and REPEAT_FRAME_MAX_S > 0.0:       # (performance, 22 December 2026: the engine sent nothing new
            key = (getattr(self.radar, "turns", None), float(t), bool(self._playing))   # and the instant is the same:
            last = self.__dict__.get("_frame_key")    # the frame would be the last one again, with its render)
            if key[0] is not None and last is not None and key == last[0] and now - last[1] < REPEAT_FRAME_MAX_S:
                if log is not None:
                    log.add("view.repeat", time.perf_counter() - now, time.thread_time() - c0)
                    self._tick_end = time.perf_counter()
                if self._playing:
                    spent_ms = 1000.0 * (time.perf_counter() - now)
                    self.timer.start(int(max(MIN_IDLE_MS, 1000.0 / max(FPS, 1) - spent_ms)))
                return
            self._frame_key = (key, now)
        with Timed(log, "view.set_time"):
            self.set_time(t)
        # light playback in the player (R5m-e, user 10 December 2026: the rule of the RMP, scene_view.PLAY_HEAVY_S):
        # while the radar plays, the volumes are only turned with their frames, rebuilt at most every PLAY_HEAVY_S
        # (a rebuild cost up to 440 ms per frame at x100) and on pause (_after_pause)
        light = active and now - self._vol_heavy < PLAY_HEAVY_S
        self.defer_rebuild = light
        try:
            with Timed(log, "view.volumes"):
                self._draw_volumes()
        finally:
            self.defer_rebuild = False
        if active and not light:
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
