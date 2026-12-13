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
# Lucida Console (user, 13 December 2026: the font of NASA's 2008 Orion display study), a Windows system font with no
# bold face; DejaVu Sans Mono (shipped) where it is missing
_LUCIDA = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "lucon.ttf")


def _unicode_copy(src: str) -> str:
    """A local copy of the font without its Mac Roman character map: VTK's FreeType picks that table first and draws
    "²" as "≤". Kept in app/cache/ui/ (never committed: the font is not ours to ship); the system file if the copy
    cannot be made."""
    out = os.path.join(APP_DIR, "cache", "ui", "lucon_unicode.ttf")
    if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(src)
        f["cmap"].tables = [t for t in f["cmap"].tables if t.platformID != 1]
        os.makedirs(os.path.dirname(out), exist_ok=True)
        f.save(out)
        return out
    except Exception:
        return src


if os.path.isfile(_LUCIDA):
    REGULAR = BOLD = _unicode_copy(_LUCIDA)
else:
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
