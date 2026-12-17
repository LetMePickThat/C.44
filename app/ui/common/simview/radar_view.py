"""The radar in the loop seen by the view: start / stop, its display reset, view keys, plan marks, notices, the data link, the RADAR STATUS box and the hold refresh.

A mixin of SimView (ui/common/sim_view.py, split by fix B2 17 December 2026): its methods moved as is; they
use the view's state through self."""
from __future__ import annotations

import time
from typing import Dict, Optional
from PyQt5.QtWidgets import QMessageBox
from radar.rf import hold as rhold
from radar.loop.replan import SKY_AGE_WARN_S
from ui.common.simview.constants import (
    ALERT_COLOR, MODEL_NAMES, PLAN_MARK_COLOR, PLAYED_REFRESH_S, RADAR_BOX_PERIOD_S, RADAR_SPEEDS, SPEEDS,
    TEXT_COLOR,
)
from ui.common.simview.util import _log_once
from ui.common.simview.texts import shown_ship_name


class RadarViewMixin:
    """SimView's radar view methods (see the module's docstring)."""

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
        self._reset_radar_display()                   # (a model change, another file: nothing of the former radar)
        self.radar.activate(path, t0_s=self.t, speed=1.0, model=model)
        self.notice_busy(True)                        # (the loading in the centre notice: user 13 Dec 2026)

    def stop_radar(self) -> None:
        """The radar stopped, the view's own speeds back."""
        if self._playing:
            self.toggle_play()
        self.radar.deactivate()
        self.slider.set_marks([], group="plans")      # (the changes of plan of the radar stopped)
        if getattr(self, "_ach_res", None) is not None:     # (the plan's figures with it)
            self._ach_res = None
            self.set_achieved(None)
        self._reset_radar_display()                   # (the hold lines, the revisit played, RADAR STATUS, trails)
        self._radar_pending = False
        self.bt_play.setEnabled(self._valid and self.truth is not None)
        self._radar_on = False
        self._set_speeds(SPEEDS)
        self.lb_pace.setVisible(False)
        self._radar_hidden()

    def _reset_radar_display(self) -> None:
        """The radar's drawing state forgotten (a radar stopped, failed or started again: a model change, another
        file): the volumes' hold lines and revisit played, RADAR STATUS back to idle, the plan marks' records, the
        track trails and the beams' last frame (a model change kept the former "not held" lines and status values)."""
        self._hold_lines, self._hold_map, self._hold_flags, self._hold_wall = {}, None, None, 0.0
        self._plan_mark_rec, self._plan_mark_list = None, []
        self._played, self._played_wall = {}, 0.0
        self._track_lag_s = 0.0
        self._radar_jumped()
        box = getattr(self, "status_box", None)
        if box is not None:
            box.set_idle()
        if self.__dict__.get("_vol"):
            self._place_volumes()

    def _radar_jumped(self) -> None:
        """A jump of the instant played (a seek, a restart): the track trails and the beams' last frame forgotten (the
        engine restarts empty with new track numbers: a new track's trail was joined to a former one of its number),
        the data boxes' texts written again at once (kept up to BOX_TEXT_S while playing)."""
        self._trk_hist = {}
        self._beam_t_prev, self._beam_span = None, 0.0
        self._box_last = None

    def _radar_seek(self, t: float) -> None:
        """The radar engine restarted at t (R5-min M8: empty), the view's radar drawing with it."""
        self._radar_jumped()
        self.radar.seek(t)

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
        return bool(self._radar_active() and (self.view_keys["radar"] or self.view_keys["tactical"]))

    def _radar_shows_plots(self) -> bool:
        # (user, 11 December 2026: the plots in every view, the global one included; TACDISP-PLOTS, user 14 December
        # 2026: the tactical display too, the S and Ku plots, their datablocks and the false alarms each by its key)
        return self._radar_data()

    def _radar_shows_tracks(self) -> bool:
        """The radar's tracks drawn: RADAR DATA (dots) or TAC DISP (tactical symbols; both on: symbols, once)."""
        return self._radar_data()

    def _tactical(self) -> bool:
        return bool(self._radar_active() and self.view_keys["tactical"])

    def _radar_active(self) -> bool:
        """radar.active (a Process.is_alive() system call at each read, dozens per frame) read once per frame or tick
        while one is drawn (_draw_frame, _tick), else read now."""
        a = self.__dict__.get("_active_frame")
        return bool(self.radar.active) if a is None else a

    def _show_radar_box(self, force: bool = False) -> None:
        """M17, M18: per face looks / detections / false alarms per second, then the attitude turned since t_nav and
        the real sky noise against the plan's per face (orange beyond tool.loop.drift_*_alert_*); a few times a
        second of wall time at most."""
        box = self._radar_box
        if box is None or not self._radar_active():   # (no radar: idle, set by _reset_radar_display)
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
        now = time.monotonic()                        # (the revisit played, every PLAYED_REFRESH_S of wall time)
        if now - getattr(self, "_played_wall", 0.0) >= PLAYED_REFRESH_S:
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
            except Exception as exc:  # noqa: BLE001 -- a mission the hold map refuses: no hold line (said once)
                _log_once("hold lines", exc)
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
        self._reset_radar_display()
        self._radar_hidden()

    def _radar_hidden(self) -> None:
        self._radar_on = False
        for k, b in self.radar_view_buttons.items():   # (shown always, greyed: user 13 December 2026; TRUTH
            b.setEnabled(k == "truth")                  # never greyed, VIEW-TOGGLES)
        for b in self.dl_buttons.values():
            b.setEnabled(False)
        for w in self._radar_opts:
            w.setEnabled(False)
