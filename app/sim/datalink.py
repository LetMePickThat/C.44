#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DATALINK -- the receivers of the ship's notional data link, world side (D6, user 16 December 2026; the messages:
radar/loop/datalink.py, which never sees a truth id).

  receives(sc, oid, group)  True for a body that receives the link: an object or a group member of identity
                            "friendly" (truth/scenario.COOPERATIVE), an RV launched by the ownship ("ship/RV#<k>");
                            never the ship itself, never an RV launched by another ship (even a friendly one)
  receivers(sc)             the ids of the scenario's receivers, in its order (objects, group members, the
                            ownship's RVs); a body receives once it is there (the view shows it only then)

The uplink (friendly objects -> the ship, U1-U9, user 16 December 2026):
  senders(sc)               the friendly objects and group members (the receivers but the ownship's RVs, which the
                            ship controls); the link number of a sender is 1 + its rank in this list (U7: the radar
                            side never sees a truth id)
  UplinkSource              the messages the senders emit: at every multiple of datalink.uplink_period_s, a "state" per
                            sender that exists (its true position and velocity, ICRF from the central body's centre, plus
                            its own navigation noise: sigmas datalink.uplink_sigma_*), a "drop" at the first instant
                            it no longer exists. Pure in the instant (the noise seeded by seed, instant and sender), so
                            the same messages played and headless, whatever the steps' cut. The tracker does not use them.
"""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import numpy as np

from infra.params import P
from truth import geometry as geo
from truth import scenario as scn
from truth.propagate import TruthAhead

SEED_UPLINK = 600000                 # generator stream of the uplink's noise (navigation: 400000.., 500000..)
UL_PERIOD_S = float(P.get("datalink.uplink_period_s"))
UL_SIGMA_R_KM = float(P.get("datalink.uplink_sigma_r_km"))
UL_SIGMA_V_KMS = float(P.get("datalink.uplink_sigma_v_kms"))
UL_LEVEL = int(P.get("datalink.uplink_level"))
OWN_RV_LEVEL = int(P.get("cms.ort_level"))            # (ORT-H E2: the level an own RV declares, an ORT's)


def own_report(sc: Optional[dict], obj: str) -> dict:
    """(UL-LEVEL, user 16 December 2026) What a friendly object says of itself in its own-state message, beside its
    state: its identity and its threat level (datalink.uplink_level, the same for every friend for now). The receiver
    reads these fields as sent, whatever the sender: a later message kind (a friend's radar tracks) carries its own.
    (ORT-H E2, user 16 December 2026) An own RV (launched by the ownship) adds "own": True (the fire control knows the
    link numbers of its own RVs) and declares an ORT's level."""
    if scn.launcher_of(obj) == "ship":
        return {"identity": "friendly", "level": OWN_RV_LEVEL, "own": True}
    return {"identity": "friendly", "level": UL_LEVEL}


def receives(sc: Optional[dict], oid: str, group: Optional[str] = None) -> bool:
    if not sc or not oid or oid == "ship":
        return False
    owner = None if group else scn.launcher_of(oid)
    if owner is not None:
        return owner == "ship"
    return scn.identity_of(sc, oid, group) in scn.COOPERATIVE


def receivers(sc: Optional[dict]) -> List[str]:
    if not sc:
        return []
    out = [o["id"] for o in sc.get("objects", []) if isinstance(o, dict) and receives(sc, o.get("id", ""))]
    for g in sc.get("groups", []):
        if isinstance(g, dict) and isinstance(g.get("n"), int) and receives(sc, f"{g.get('id')}#0", g.get("id")):
            out += [f"{g['id']}#{k}" for k in range(g["n"])]
    out += [kid for kid, owner, _j, _la in scn.launched_rvs(sc) if owner == "ship"]
    return out


def senders(sc: Optional[dict]) -> List[str]:
    """(Uplink U1) The friendly objects and group members, in the scenario's order, then (ORT-H E1, user 16 December
    2026) the ownship's RVs: every receiver sends its own state."""
    return receivers(sc)


class UplinkSource:
    """(Uplink U2-U9) The friendly objects' messages. world() -> (sc, truth), read at each call (a truth stream's
    record grows); messages_to(t) the messages of the instants after the last asked up to t, ordered by instant then
    sender; reset(t0) starts again after t0 (a seek). The fields are radar/loop/datalink.UL_FIELDS."""

    def __init__(self, world: Callable[[], Tuple[dict, object]], period_s: float = UL_PERIOD_S,
                 sigma_r_km: float = UL_SIGMA_R_KM, sigma_v_kms: float = UL_SIGMA_V_KMS) -> None:
        self.world = world
        self.period_s, self.sigma_r_km, self.sigma_v_kms = float(period_s), float(sigma_r_km), float(sigma_v_kms)
        self.reset(-1e-6)

    def reset(self, t0: float) -> None:
        self._k = int(np.floor(float(t0) / self.period_s + 1e-9))      # the last instant index done
        if not hasattr(self, "_num"):
            self._num: dict = {}                       # (ORT-H) sender id -> link number, kept across seeks
        self._alive: set = set()                       # link numbers present at the previous period instant
        self._alive_ready = False                      # no historical drop on the first instant after a reset

    def number(self, oid: str) -> int:
        """(ORT-H) A sender's link number: given at its first listing, in the senders' order, never changed (bodies
        added during the play, RVs launched, take the next ones; the friends of a scenario keep 1, 2, ...)."""
        n = self._num.get(oid)
        if n is None:
            n = self._num[oid] = len(self._num) + 1
        return n

    def _exists(self, truth, rows: List[int], t: float) -> np.ndarray:
        if t < 0.0 or not rows:
            return np.zeros(len(rows), bool)
        r, _v = geo.states_at(truth, t)
        return np.isfinite(r[rows, 0])

    def messages_to(self, t1: float) -> List[dict]:
        sc, truth = self.world()
        who = senders(sc)
        out: List[dict] = []
        rows = [truth.ids.index(o) for o in who if o in truth.ids]
        link = [self.number(o) for o in who if o in truth.ids]
        attrs = [own_report(sc, o) for o in who if o in truth.ids]
        seed = int(sc["meta"]["seed"])
        last = int(np.floor(float(t1) / self.period_s + 1e-9))
        if not who and not self._alive and (self._alive_ready or not self._num):
            self._k = max(self._k, last)                    # no sender and no drop to emit
            return out
        for k in range(self._k + 1, last + 1):
            t = k * self.period_s
            try:
                r, v = geo.states_at(truth, t)              # (one states_at per instant, was three; same values)
                if not self._alive_ready:
                    known = [(truth.ids.index(oid), n) for oid, n in self._num.items() if oid in truth.ids]
                    previous = self._exists(truth, [row for row, _n in known], t - self.period_s)
                    known_link = [n for _row, n in known]
            except TruthAhead:
                break                                       # (the record does not reach t yet: the next call)
            here = np.isfinite(r[rows, 0]) if (t >= 0.0 and rows) else np.zeros(len(rows), bool)
            present = {n for n, ok in zip(link, here) if ok}
            if not self._alive_ready:                       # all known links, including removed senders
                self._alive = {n for n, ok in zip(known_link, previous) if ok}
                self._alive_ready = True
            events = [{"t_s": float(t), "sender": n, "kind": "drop"}
                      for n in sorted(self._alive - present)]
            for j, (row, n, at_) in enumerate(zip(rows, link, attrs)):
                if here[j]:
                    g = np.random.default_rng([seed, SEED_UPLINK, k, n])
                    dr, dv = self.sigma_r_km * g.standard_normal(3), self.sigma_v_kms * g.standard_normal(3)
                    events.append({"t_s": float(t), "sender": n, "kind": "state", "frame": "inertial",
                                   "r_km": [float(a) for a in r[row] + dr], "v_kms": [float(a) for a in v[row] + dv],
                                   "sigma_r_km": self.sigma_r_km, "sigma_v_kms": self.sigma_v_kms, **at_})
            out.extend(sorted(events, key=lambda m: m["sender"]))
            self._alive = present                           # a removed sender is gone; a reappearing id is present
            self._k = k
        return out
