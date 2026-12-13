#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LEGACY -- the module paths before R-1 (the project's files by segment, user 13 December 2026) resolve to their new
places, so that the files pickled before the move (mission plans, checkpoints, comparison caches) still load:

    core.infra -> infra            core.track.threat -> cms.threat        core.rf / plan / estimate / track -> radar.*
    loop.cms   -> cms.cms          loop.*            -> radar.loop.*      sim.<world module>          -> truth.*
    suite.*    -> ui.common.*      gui.*             -> ui.gui.*
    ui.suite.* -> ui.common.*      (Radar Suite dropped and ui/suite renamed ui/common: user, 13 December 2026)

The finder is the first of sys.meta_path (else a former package standing for a new one would load its files a second
time, as other modules); it answers only former paths. The code itself never uses one (tests/test_segments.py).
"""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
import types
from typing import Optional

TRUTH = ("propagate", "ephemeris", "attitude", "encounter", "kkv_launch", "kkv_pointing", "scenario", "geometry",
         "oracle", "rcs_truth", "fast", "engine", "radar_drift")
PACKAGES = ("core", "loop", "suite", "gui", "ui.suite")   # former packages that no longer exist (empty stand-ins)


def new_name(old: str) -> Optional[str]:
    """The module's path after R-1; None: not a former path."""
    p = old.split(".")
    if p[0] == "core" and len(p) > 1:
        if p[1] == "infra":
            return ".".join(["infra"] + p[2:])
        if p[1] == "track" and len(p) > 2 and p[2] == "threat":
            return ".".join(["cms", "threat"] + p[3:])
        if p[1] in ("rf", "plan", "estimate", "track"):
            return ".".join(["radar"] + p[1:])
    if p[0] == "loop" and len(p) > 1:
        return ".".join((["cms", "cms"] + p[2:]) if p[1] == "cms" else (["radar", "loop"] + p[1:]))
    if p[0] == "sim" and len(p) > 1 and p[1] in TRUTH:
        return ".".join(["truth"] + p[1:])
    if p[0] == "suite" and len(p) > 1:
        return ".".join(["ui", "common"] + p[1:])
    if p[:2] == ["ui", "suite"] and len(p) > 2:
        return ".".join(["ui", "common"] + p[2:])
    if p[0] == "gui" and len(p) > 1:
        return ".".join(["ui"] + p)
    return None


class _Alias(importlib.abc.Loader):
    def __init__(self, target: Optional[str]):
        self.target = target

    def create_module(self, spec):
        if self.target is None:                     # a former package: an empty stand-in
            m = types.ModuleType(spec.name)
            m.__path__ = []
            return m
        return importlib.import_module(self.target)

    def exec_module(self, module):
        pass


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in PACKAGES:
            return importlib.util.spec_from_loader(fullname, _Alias(None), is_package=True)
        new = new_name(fullname)
        if new is None:
            return None
        return importlib.util.spec_from_loader(fullname, _Alias(new))


def install() -> None:
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
