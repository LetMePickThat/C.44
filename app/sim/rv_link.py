#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RV LINK -- the radar -> RV guidance feed, the world's side (RV-0.1/RV-3, user 17 December 2026,
Documentation/truth/Realtime_truth_specification.md section 6.1): the radar engine publishes the state of every
engaged track (a target of one of the ownship's RVs in flight) at each multiple of datalink.rv_period_s
(radar/loop/track.py TrackManager._publish_rv_due, at the CMS cycle); the truth propagation consumes the messages
through the target-state supplier of RV-2 (truth/propagate.LiveSim.set_target_supply).

  RvPicture   the feed messages held for the truth: push(messages) as the radar emits them (the sim, per engine
              stretch); state(tid, t): the latest state of the track sent by t - LEAD_S (the truth runs LEAD_S
              ahead of the radar: at the instant the truth computes t, the radar has emitted up to its own
              t - LEAD_S), extrapolated to the consumption instant t at constant velocity (RV-0.2, the tracker's
              state prediction model, radar/loop/track.py _predict: the position carried by the velocity, the
              manoeuvre noise grows the covariance only); None before the first message (the RV is held, RV-2).
              A "drop" message (RV-4, the engaged track ended): merged_into >= 0 (a merge, M4) redirects the
              track to the kept number (resolve follows the alias chains); merged_into -1 (lost, dropped, out of
              the DI, an ORT) arms the self-destruction: the last state goes on being extrapolated (RV-0.3) and
              lost_deadline(tid) answers the truth instant rv.lost_selfdestruct_s after the drop; a "state" newer
              than the drop (D10: a reacquisition takes the number back) cancels it. reset() at a seek (M8: the
              play restarts, the radar restarts with no track).
  RvSource    the engaged track numbers at the radar's instant t, from the ownship's own launch log only (the
              targets of its track-sourced launches, a merge resolved to the kept number): the ownship never reads
              the truth record for its fire control. supply(kid, t): the RV-2 supplier; lost(kid): the kid RV's
              self-destruct truth instant (None when not armed). The supplier the truth's world is given
              (set on TruthStream.set_target_supply). covered_to (audit 5 C1, 18 December 2026): the radar instant
              the feed has published up to (the caller advances it, publish(t), after each engine stretch's push);
              feed_horizon(): the truth instant the stream may compute, covered_to + LEAD_S, or None when no
              track-sourced RV is in flight (no gate: the truth keeps its full lead while the feed publishes
              nothing it needs).
"""
from __future__ import annotations

from bisect import bisect_right, insort
from typing import Callable, Optional, Set, Tuple

import numpy as np

from infra.params import P
from truth import scenario as scn

LEAD_S = float(P.get("sim.stream.lead_s"))            # the truth's lead over the radar (sim.stream.lead_s)
if LEAD_S <= float(P.get("sim.stream.lead_min_s")) + float(P.get("sim.log_step_s")):
    # (audit 2 M4) the feed gate lets the truth run to covered_to + LEAD_S while the engine's readable limit is
    # the record less lead_min_s: with a smaller lead the played clock would wait for ever (TRUTH LAG).
    raise ValueError("sim.stream.lead_s must exceed sim.stream.lead_min_s + sim.log_step_s (the RV feed gate)")
LOST_SELFDESTRUCT_S = float(P.get("rv.lost_selfdestruct_s"))   # (RV-0.3/RV-4) a lost track's RV self-destructs
                                                      # this long after the drop (radar time), truth instant + LEAD_S


class RvPicture:
    """What the truth holds of the radar -> RV feed (the same idea as radar/loop/datalink.py LinkPicture, without
    the latency: the freshness against the truth's lead is the caller's)."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._messages: dict = {}                     # track number -> state messages, ordered by t_s
        self._dropped: dict = {}                      # (RV-4) track number -> (t_s of its drop, merged_into)
        self._alias: dict = {}                        # (RV-4) a merged track number -> the kept number (M4)

    def push(self, messages) -> None:
        for m in messages:
            tid = int(m["track"])
            if m.get("kind") == "drop":
                self._dropped[tid] = (float(m["t_s"]), int(m.get("merged_into", -1)))
                if int(m.get("merged_into", -1)) >= 0:
                    self._alias[tid] = int(m["merged_into"])      # (M4: its queries now resolve to the kept track)
                continue
            d = self._dropped.get(tid)
            if d is not None and d[1] < 0 and float(m["t_s"]) > d[0] + 1e-9:
                del self._dropped[tid]                # (D10: a reacquisition took the number back, the loss cancels)
            insort(self._messages.setdefault(tid, []), m, key=lambda x: float(x["t_s"]))

    def resolve(self, tid: int) -> int:
        """(RV-4, M4) The track a query for tid resolves to: the alias chains followed (a kept track may itself
        merge later), a loop cut off (cannot happen: a number is never reused)."""
        tid, seen = int(tid), set()
        while tid in self._alias and tid not in seen:
            seen.add(tid)
            tid = self._alias[tid]
        return tid

    def state(self, tid: int, t: float) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """(r_km, v_kms) of the track tid consumed at the truth's instant t: the latest message sent by
        t - LEAD_S, extrapolated to the consumption instant t at constant velocity (RV-0.2); a merged track
        answered by the kept track's messages; None when nothing was sent yet (the RV is held, RV-2)."""
        messages = self._messages.get(self.resolve(tid))
        if not messages:
            return None
        k = bisect_right(messages, float(t) - LEAD_S, key=lambda x: float(x["t_s"])) - 1
        if k < 0:
            return None
        m = messages[k]
        v = np.asarray(m["v_kms"], float)
        r = np.asarray(m["r_km"], float) + (float(t) - float(m["t_est_s"])) * v
        return r, v

    def lost_deadline(self, tid: int) -> Optional[float]:
        """(RV-4, RV-0.3) The truth instant the RV on the track tid self-destructs: the drop with merged_into -1
        (a loss, no kept track) + rv.lost_selfdestruct_s, carried to the truth's clock (t_drop + LEAD_S + 60 s);
        None when the track is not dropped-lost (live, merged, or re-acquired since)."""
        d = self._dropped.get(self.resolve(tid))
        if d is None or d[1] >= 0:
            return None
        return d[0] + LEAD_S + LOST_SELFDESTRUCT_S


class RvSource:
    """The world's side of the feed: the engaged track numbers and the target track of each ownship RV, read
    from the ownship's launch log (the live scenario), never from the truth record."""

    def __init__(self, scenario_getter: Callable) -> None:
        self._sc = scenario_getter                    # () -> the live scenario (ahead of the record on an inject)
        self._targets: dict = {}                      # own RV id -> (target track number, launch reference)
        self._rv_over = None                          # (kid) -> truth instant the guidance is over, or None
        self.picture = RvPicture()
        self.covered_to = 0.0                         # (audit 5 C1) the radar instant the feed has published up to

    def set_rv_over(self, callback) -> None:
        """The current-truth callback giving the instant a RV's guidance is over (None while unknown).
        It is kept across resets, like the target supplier and the lost-track callback."""
        self._rv_over = callback

    def publish(self, t: float) -> None:
        """(audit 5 C1) The radar advanced to t: every message of an instant at or before t is in the picture.
        Called by the owner after each engine stretch's push, under its lock (monotone)."""
        if float(t) > self.covered_to:
            self.covered_to = float(t)

    def feed_horizon(self) -> Optional[float]:
        """(audit 5 C1) The truth instant the stream may compute while a track-sourced RV still needs guidance:
        covered_to + LEAD_S (a truth instant t consumes the messages sent by t - LEAD_S, which the picture
        then holds; before it, the stream waits, TRUTH LAG, instead of guiding on a stale message); None when
        no such RV is still in flight (no gate)."""
        for _ in range(3):                            # (audit 2 M3: the live scenario is mutated by inject on the
            try:                                      #  radar thread while the truth worker reads: read again)
                engaged = self.in_flight(self.covered_to)
                break
            except RuntimeError:
                engaged = None
        if engaged is None:
            return self.covered_to + LEAD_S           # (still changing: hold the gate, the next read settles)
        if not engaged:
            return None
        return self.covered_to + LEAD_S

    def _track_launches(self):
        if self._sc is None:
            return
        for kid, owner, _j, la in scn.launched_rvs(self._sc()):
            if owner == "ship" and not la.get("cancelled"):
                src, tid = scn.target_ref(la)
                if src == "track" and isinstance(tid, int):
                    yield kid, la, tid

    def _target_track(self, kid: str) -> Optional[int]:
        cached = self._targets.get(kid)
        if cached is not None:
            tid, la = cached
            src, ref = scn.target_ref(la)
            if src == "track" and ref == tid:       # a target edited in place invalidates the cached pair
                return tid
            self._targets.pop(kid, None)
        for k, la, tid in self._track_launches():
            if k == kid:
                self._targets[kid] = (tid, la)
                return tid
        return None

    def in_flight(self, t: float) -> Set[int]:
        """The track numbers whose RV still needs the feed at the radar's instant t. The launch cutoff is
        the radar's. rv_over reports only ends already reached in the current truth; None means still in
        flight. Without the callback, keep the former engaged(t) behaviour."""
        out: Set[int] = set()
        for kid, la, tid in self._track_launches():
            if float(la["t_s"]) > float(t) + 1e-9:
                continue
            over = self._rv_over(kid) if self._rv_over is not None else None
            if over is None:
                out.add(self.picture.resolve(tid))
        return out

    def engaged(self, t: float) -> Set[int]:
        """The track numbers engaged at the radar's instant t: the targets of the ownship's track-sourced
        launches made up to t, a merged one resolved to the kept number (the feed must follow M4)."""
        out: Set[int] = set()
        for _kid, la, tid in self._track_launches():
            if float(la["t_s"]) <= float(t) + 1e-9:
                out.add(self.picture.resolve(tid))
        return out

    def supply(self, kid: str, t: float):
        """The supplier given to the truth's world (LiveSim.set_target_supply): the state of the kid's target
        track at the truth's instant t, None while the feed has sent nothing for it (the RV is held)."""
        tid = self._target_track(kid)
        return self.picture.state(tid, t) if tid is not None else None

    def lost(self, kid: str) -> Optional[float]:
        """(RV-4, RV-0.3) The truth instant the kid RV self-destructs (World._rv_selfdestructs): its target
        track's lost deadline, None when the target is not a dropped-lost track."""
        tid = self._target_track(kid)
        return self.picture.lost_deadline(tid) if tid is not None else None

    def push(self, messages) -> None:
        self.picture.push(messages)

    def reset(self, t0_s: float = 0.0) -> None:
        """A seek back (M8): the radar restarts with no track, the picture empties; the feed is held to cover
        the new start instant (a seek forward: nothing new to publish before the engine reaches it again)."""
        self.picture.reset()
        self._targets.clear()
        self.covered_to = float(t0_s)
