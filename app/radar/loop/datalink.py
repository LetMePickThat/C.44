#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DATALINK -- the ship's notional data link, radar side (framing D1-D10 accepted by the user on 16 December 2026,
Documentation/truth/Realtime_truth_specification.md section 6.3): the ship sends every friendly object the state of
every track its radar holds.

  D1  an ideal link: no range, no loss, no rate limit, no masking by a body.
  D2  a message per track at each of its publications by the tracker (radar/loop/track.py TrackManager._publish): its
      opening, each update (an S plot associated or re-offered, a Ku update), its end; sent at the radar's decision
      instant (the engines' judging order: the same messages played and headless); a merge sends the kept track's
      state; so does a change of the identity or the most probable class sent (a CMS verdict at its cycle, an
      operator's action at its instant) and an ORT's end (user, 16 December 2026, I1-I5).
  D3  received datalink.latency_s after it was sent.
  D4  a "state" message: track number, sent instant t_s, estimate instant t_est_s (= t_s: the state extrapolated to
      the sent instant by the tracker's model, user 16 December 2026), position and velocity in inertial
      axes (ICRF) from the central body's centre when the navigation gives the ship's orbit (frame "inertial"), else
      from the ship (frame "ship"), sigma_r_km, sigma_deg, sigma_v_kms (DL-SIGV, user 16 December 2026: the
      velocity's 1-sigma per axis, sqrt(trace(P_vv) / 3), as the uplink's), the identity and the most probable class
      the CMS gives;
      a "drop" message: the track ended (lost, dropped, merged) or became an own RV track; merged_into the kept
      track's number when it was merged, else -1.
  D5  every live track except the own RV tracks (ORT).
The receivers (D6: the friendly objects and the ownship's RVs) are the world's: sim/datalink.py; radar/loop/ never
sees a truth id.

  LATENCY_S      datalink.latency_s
  MSG_FIELDS     the message's keys (the journal's dl.* table, radar/loop/journal.py)
  LinkPicture    the tracks received: push(messages) as the engine publishes them, at(t) the latest state of each
                 track received by t (a dropped track gone), summary(t) (count, last instant received); reset() at a
                 seek (M8: the radar restarts with no track). Messages are applied in sent order up to the latest t
                 asked: a t asked below it answers the picture at that latest t (the play moves forward; a seek resets).
"""
from __future__ import annotations

import bisect
from typing import Dict, Iterable, List, Optional, Tuple

from infra.params import P

LATENCY_S = float(P.get("datalink.latency_s"))
RV_PERIOD_S = float(P.get("datalink.rv_period_s"))    # RV-0.1/RV-3: the radar -> RV feed's emission period
MSG_FIELDS = ("t_s", "track", "kind", "t_est_s", "frame", "r_km", "v_kms", "sigma_r_km", "sigma_deg", "sigma_v_kms",
              "identity", "cls", "merged_into")
KINDS = ("state", "drop")


class LinkPicture:
    """The tracks a receiver holds from the link (the same for every receiver: D1, a broadcast without loss)."""

    KEY = "track"                                             # the message field that numbers what is held

    def __init__(self, latency_s: float = LATENCY_S) -> None:
        self.latency_s = float(latency_s)
        self.reset()

    def reset(self) -> None:
        self._pending: List[Tuple[float, int, dict]] = []     # (received instant, sequence, message), sorted
        self._seq = 0
        self._now: Dict[int, dict] = {}
        self._t = float("-inf")
        self.t_last: Optional[float] = None                   # the last message received (sent instant)

    def push(self, messages: Iterable[dict]) -> None:
        for m in messages:
            key = (float(m["t_s"]) + self.latency_s, self._seq)
            self._seq += 1
            bisect.insort(self._pending, key + (m,), key=lambda e: e[:2])

    def _apply(self, t: float) -> None:
        if t <= self._t:
            return
        k = 0
        while k < len(self._pending) and self._pending[k][0] <= t + 1e-12:
            m = self._pending[k][2]
            if m["kind"] == "drop":
                self._now.pop(int(m[self.KEY]), None)
            else:
                self._now[int(m[self.KEY])] = m
            self.t_last = float(m["t_s"])
            k += 1
        del self._pending[:k]
        self._t = float(t)

    def at(self, t: float) -> Dict[int, dict]:
        """The latest state of each track received by t (track number -> message)."""
        self._apply(float(t))
        return dict(self._now)

    def summary(self, t: float) -> Tuple[int, Optional[float]]:
        """(tracks held, sent instant of the last message received) at t."""
        self._apply(float(t))
        return len(self._now), self.t_last


# ----------------------------------------------------------------------------- the uplink (friendly objects -> the ship)
UL_LATENCY_S = float(P.get("datalink.uplink_latency_s"))
UL_FIELDS = ("t_s", "sender", "kind", "frame", "r_km", "v_kms", "sigma_r_km", "sigma_v_kms", "identity", "level",
             "own")                                          # (ORT-H E2: an own RV's message; absent: False)


class UplinkPicture(LinkPicture):
    """(Uplink U1-U9, user 16 December 2026) What the ship holds from the friendly objects' own messages: a message
    {"t_s", "sender", "kind": "state" | "drop", "frame", "r_km", "v_kms", "sigma_r_km", "sigma_v_kms", "identity",
    "level" (UL-LEVEL: the threat level the sender gives the object; absent: none)}
    per sender (a link number, never a truth id), received uplink_latency_s after it was sent. at(t): the latest
    state of each sender received by t (sender number -> message); summary(t); reset() at a seek. The display reads
    it (the friendly objects shown); the tracker holds its own copy (TrackManager.push_uplink, UL-CORR) and
    correlates it with the radar tracks."""
    KEY = "sender"

    def __init__(self, latency_s: float = UL_LATENCY_S) -> None:
        super().__init__(latency_s)
