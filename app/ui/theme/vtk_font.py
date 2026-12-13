#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VTK_FONT -- every text of the 3D views in DejaVu Sans Mono (user, 13 December 2026: the display font of the
prototype, the closest free match of the Orion displays' font, for every text, the 3D views included).

VTK has no default font: each text property names its family (Arial / Courier / Times) or a font file. install()
hooks the views' interactor (pyvistaqt.QtInteractor): before every render, the text properties of the props not seen
yet (text actors, label mappers, captions of the axes, corner annotations), in every renderer of the window, are given
the font file. Nothing else of a text changes (size, colour, bold, justification).
"""
from __future__ import annotations

import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT_DIR = os.path.join(APP_DIR, "assets", "fonts")
REGULAR = os.path.join(FONT_DIR, "DejaVuSansMono.ttf")
BOLD = os.path.join(FONT_DIR, "DejaVuSansMono-Bold.ttf")
VTK_FONT_FILE = 4


def _apply(tp) -> None:
    if tp is None:
        return
    path = BOLD if tp.GetBold() else REGULAR
    if tp.GetFontFamily() != VTK_FONT_FILE or tp.GetFontFile() != path:
        tp.SetFontFamily(VTK_FONT_FILE)
        tp.SetFontFile(path)


def _text_props(prop):
    for name in ("GetTextProperty", "GetCaptionTextProperty", "GetTitleTextProperty", "GetLabelTextProperty"):
        f = getattr(prop, name, None)
        if f is not None:
            try:
                yield f()
            except TypeError:
                pass
    m = prop.GetMapper() if hasattr(prop, "GetMapper") else None
    if m is not None and hasattr(m, "GetLabelTextProperty"):
        yield m.GetLabelTextProperty()
    for name in ("GetXAxisCaptionActor2D", "GetYAxisCaptionActor2D", "GetZAxisCaptionActor2D"):
        f = getattr(prop, name, None)
        if f is not None:
            yield f().GetCaptionTextProperty()


def _walk(window) -> None:
    rens = window.GetRenderers()
    rens.InitTraversal()
    for _ in range(rens.GetNumberOfItems()):
        ren = rens.GetNextItem()
        for coll in (ren.GetActors2D(), ren.GetViewProps()):
            coll.InitTraversal()
            for _k in range(coll.GetNumberOfItems()):
                prop = coll.GetNextProp()
                if prop is None:
                    continue
                for tp in _text_props(prop):
                    _apply(tp)
                parts = getattr(prop, "GetParts", None)          # assemblies (the axes)
                if parts is not None:
                    pc = parts()
                    pc.InitTraversal()
                    for _j in range(pc.GetNumberOfItems()):
                        sub = pc.GetNextProp()
                        if sub is not None:
                            for tp in _text_props(sub):
                                _apply(tp)


def install() -> None:
    """Every QtInteractor built from now on draws its texts in DejaVu Sans Mono."""
    import pyvistaqt
    cls = pyvistaqt.QtInteractor
    if getattr(cls, "_dejavu", False):
        return
    init = cls.__init__

    def __init__(self, *a, **k):
        init(self, *a, **k)
        win = self.ren_win
        win.AddObserver("StartEvent", lambda obj, _ev: _walk(obj))

    cls.__init__ = __init__
    cls._dejavu = True
