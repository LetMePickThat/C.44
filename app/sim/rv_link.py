#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RV LINK -- the radar -> RV guidance feed, the world's side (RV-0.1/RV-3, user 17 December 2026,
Documentation/truth/Realtime_truth_specification.md section 6.1): the radar engine publishes the state of every
engaged track (a target of one of the ownship's RVs in flight) at each multiple of datalink.rv_period_s
(radar/loop/track.py TrackManager._publish_rv_due, at the CMS cycle); the truth propagation consumes the messages
through the target-state supplier of RV-2 (truth/propagate.World.set_target_supply).

  RvPicture   the feed messages held for the truth: push(messages) as the radar emits them (the sim, per engine
              stretch); state(tid, t): the latest state of the track sent by t - LEAD_S (the truth runs LEAD_S
              ahead of the radar: at the instant the truth computes t, the radar has emitted up to its own
              t - LEAD_S), extrapolated to the radar's instant t - LEAD_S at constant velocity (the tracker's
              state prediction model, radar/loop/track.py _predict: the position carried by the velocity, the
              manoeuvre noise grows the covariance only); None before the first message (the RV is held, RV-2).
              A "drop" message (RV-4, the engaged track ended): merged_into >= 0 (a merge, M4) redirects the
              track to the kept number (resolve follows the alias chains); merged_into -1 (lost, dropped, out of
              the DI, an ORT) arms the self-destruction: the last state goes on being extrapolated (RV-0.3) and
              lost_deadline(tid) answers the truth instant rv.lost_selfdestruct_s after the drop; a "state" newer
              than the drop (D10: a reacquisition takes the number back) cancels it. reset() at a seek (M8: the
              play restarts, the radar restarts with no track).
  RvSource    the engaged track numbers at the radar's instant t, read from the truth (the world side, as the
              uplink's source, sim/datalink.py): the targets of the ownship's RVs in flight (launched, not yet
              impacted nor self-destructed) whose launch is of source "track" (a truth target needs no feed; an
              enemy ship's RVs are never fed, D6); a merge resolved to the kept number (the feed must go on).
              supply(kid, t): the RV-2 supplier; lost(kid): the kid RV's self-destruct truth instant (None when
              not armed). The supplier the truth's world is given (set on TruthStream.set_target_supply).
"""
from __future__ import annotations

from typing import Callable, Optional, Set, Tuple

import numpy as np

from infra.params import P

LEAD_S = float(P.get("sim.stream.lead_s"))            # the truth's lead over the radar (sim.stream.lead_s)
LOST_SELFDESTRUCT_S = float(P.get("rv.lost_selfdestruct_s"))   # (RV-0.3/RV-4) a lost track's RV self-destructs
                                                      # this long after the drop (radar time), truth instant + LEAD_S


class RvPicture:
    """What the truth holds of the radar -> RV feed (the same idea as radar/loop/datalink.py LinkPicture, without
    the latency: the freshness against the truth's lead is the caller's)."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._now: dict = {}                          # track number -> the latest message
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
            self._now[tid] = m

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
        t - LEAD_S, extrapolated to the radar's instant t - LEAD_S at constant velocity (the truth's t and
        the radar's t - LEAD_S are the same physical instant); a merged track answered by the kept track's
        messages; None when nothing was sent yet (the RV is held, RV-2)."""
        m = self._now.get(self.resolve(tid))
        if m is None or float(m["t_s"]) > float(t) - LEAD_S:
            return None
        v = np.asarray(m["v_kms"], float)
        r = np.asarray(m["r_km"], float) + (float(t) - LEAD_S - float(m["t_est_s"])) * v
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
    """The world's side of the feed: the engaged track numbers and the truth's supplier, both read from the
    truth record (the latest, which covers the radar's instant: the truth runs ahead)."""

    def __init__(self, truth_getter: Callable) -> None:
        self._truth = truth_getter                    # () -> truth.propagate.Truth (the latest record) | None
        self.picture = RvPicture()

    def engaged(self, t: float) -> Set[int]:
        """The track numbers engaged at the radar's instant t: the targets of the ownship's RVs in flight, a
        merged one resolved to the kept number (the feed must follow M4)."""
        tr = self._truth()
        out: Set[int] = set()
        if tr is None:
            return out
        for kid, r in tr.rv.items():
            if r.get("launcher") != "ship" or not isinstance(r.get("target"), int) or not r.get("launched"):
                continue                              # (a truth target needs no feed; an enemy's RV none, D6)
            if r.get("miss_distance_m") is not None:
                continue                              # its run is over (PN ended): ballistic, no feed needed
            if r.get("self_destruct_time_s") is not None:
                continue                              # (RV-4) self-destructed: gone
            try:
                row = tr.ids.index(kid)
            except ValueError:
                continue
            t_imp = float(tr.t_impact_s[row])
            if not np.isnan(t_imp) and t_imp <= float(t) + 1e-9:
                continue                              # impacted: gone
            out.add(self.picture.resolve(int(r["target"])))
        return out

    def supply(self, kid: str, t: float):
        """The supplier given to the truth's world (World.set_target_supply): the state of the kid's target
        track at the truth's instant t, None while the feed has sent nothing for it (the RV is held)."""
        tr = self._truth()
        if tr is None:
            return None
        r = tr.rv.get(kid)
        if r is None or not isinstance(r.get("target"), int):
            return None
        return self.picture.state(r["target"], t)

    def lost(self, kid: str) -> Optional[float]:
        """(RV-4, RV-0.3) The truth instant the kid RV self-destructs (World._rv_selfdestructs): its target
        track's lost deadline, None when the target is not a dropped-lost track."""
        tr = self._truth()
        if tr is None:
            return None
        r = tr.rv.get(kid)
        if r is None or not isinstance(r.get("target"), int):
            return None
        return self.picture.lost_deadline(r["target"])

    def push(self, messages) -> None:
        self.picture.push(messages)

    def reset(self) -> None:
        """A seek back (M8): the radar restarts with no track, the picture empties."""
        self.picture.reset()
