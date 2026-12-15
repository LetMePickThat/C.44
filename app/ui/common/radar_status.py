#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR STATUS panel (user, 13 December 2026: "a graphical interface for radar status rather than a block of text"):
the radar's technical follow-up in the Player's right column, as a schematic of the radar's flow
(ui/common/radar_schematic.py: cooling, faces F0-F3, transmit, processing, detection, confirmation, tracker, the ALL
FACES column and the plan's lines).

One view only (user, 15 December 2026: the TABLE view, unused, removed with its SCHEM / TABLE keys; a V2, a plain
table by face, was tried and removed on 14 December 2026). The caller throttles update_status (a few times a second);
the figures are digested once (radar_schematic.digest). Same interface as sim_view.StatusBox: .box (the widget to
place), set_visible(on).
"""
from __future__ import annotations

from typing import Optional

from PyQt5.QtWidgets import QGroupBox, QVBoxLayout

from ui.common.radar_schematic import RadarSchematic, digest


class RadarStatusPanel:
    """RADAR STATUS. Feed it with update_status(...) from the radar layer's raw dicts; place .box (a group box titled
    "Radar status" holding the schematic, top-aligned: the schematic takes the room the box is given)."""

    def __init__(self):
        self.box = QGroupBox("Radar status")
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        self.schematic = RadarSchematic()
        lay.addWidget(self.schematic, 1)
        self.set_idle()                         # (shown always, a mission loaded or not: user 13 December 2026)

    def set_visible(self, on: bool) -> None:
        """Shown always (user, 13 December 2026: the radar UI with no mission loaded); off: back to idle."""
        self.box.setVisible(True)
        if not on:
            self.set_idle()

    def set_idle(self) -> None:
        """No radar running: the schematic with no values."""
        self.schematic.set_idle()

    def update_status(self, name: str, load: Optional[dict], thermal: Optional[dict], rates: Optional[dict],
                      latency: Optional[dict], track_stats: Optional[dict], tracks: Optional[list],
                      drift, plan_line, carried_s: float = 0.0) -> None:
        """The raw figures of the radar layer (ui/common/radar_layer.py):
        load      live_load(): {face: {tx_S, tx_Ku, load, mem_frac, ...}}
        thermal   thermal(): {face: (buffer fill 0..1+, shedding level 0/1/2, overheat)}
        rates     rates(): {face: {looks_per_s, detections_per_s, false_alarms_per_s, lost_per_s, confirmed_per_s,
                  rejected_per_s, conf_eclipsed_per_s}}
        latency   latency(): {face: (q95 s, required s)}
        track_stats, tracks   track_stats(), tracks()
        drift     drift(): (value or None, error or None), value = (t, attitude deg, {face: sky dB or None})
        plan_line the plan's lines: a list of (text, colour), or one (text, colour), or a str
        carried_s the tracks' lag behind the engine step (shown above tool.display.status_lag_warn_s)."""
        args = (name, load, thermal, rates, latency, track_stats, tracks, drift, plan_line)
        self.schematic.update_status(*args, carried_s=carried_s, digested=digest(*args, carried_s=carried_s))
