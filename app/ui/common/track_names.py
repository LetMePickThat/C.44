#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRACK_NAMES -- a radar track's shown name (user, 13 December 2026): the ship's code, then the track's number on four
digits. Moved out of ui/common/sim_view.py (audit 3, 17 December 2026) so the radar layer and the RADAR STATUS
schematic no longer import the whole 3D view for it; sim_view re-exports both names.
"""
from __future__ import annotations

from infra.params import P

SHIP_CODE = str(P.get("ownship.code"))             # the tracks numbered AAxxxx (user, 13 December 2026)


def track_name(n) -> str:
    """A track's shown number: the ship's code, then its unique number on four digits (after 9999: from 0001 again).
    The tracker numbers its tracks from 0: the first one shown as 0001 (user, 13 December 2026: it showed NE9999)."""
    return f"{SHIP_CODE}{int(n) % 9999 + 1:04d}"
