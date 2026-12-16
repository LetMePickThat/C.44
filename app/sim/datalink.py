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
"""
from __future__ import annotations

from typing import List, Optional

from truth import scenario as scn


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
