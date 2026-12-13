#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PATHS -- the app's folders. Every cache (a file rebuilt when missing or out of date) lives under cache/ (user, 13
December 2026), by segment:

    cache/radar/estimate/   calibration, cost profiles, instant profiles of the fast estimate
    cache/radar/rf/         antenna pattern, structure tables (both kept in git: ~8 s and more to rebuild), Pd tables
    cache/sim/              the runs of the copied flight plans, the measured durations of the exact calculation
    cache/ui/               the maps' dominant colours
    cache/tools/            exact_compare, scan_viewer_3d
    cache/tests/numba/      the tests' compiled kernels, one folder per test process (tests/conftest.py)
    cache/pytest/           pytest's own

Not caches, so not there: the mission plans and checkpoints beside their scenario (results the user keeps), the cost
table radar/estimate/cost_table.json (a derived file rebuilt by tools/gen_cost_table.py), Python's __pycache__.
"""
from __future__ import annotations

import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(APP_DIR, "cache")


def cache_path(*parts: str) -> str:
    """A path under cache/ (its folder created)."""
    p = os.path.join(CACHE_DIR, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p
