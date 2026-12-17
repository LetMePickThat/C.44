#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VTK_FONT -- every text of the 3D views in the display font (user, 13 December 2026: the display font of the
prototype for every text, the 3D views included): Lucida Console (the font of NASA's 2008 Orion display study, a
Windows system font, in a local copy without its Mac Roman character map), DejaVu Sans Mono (shipped) where it is
missing.

VTK has no default font: each text property names its family (Arial / Courier / Times) or a font file. install()
hooks the views' interactor (pyvistaqt.QtInteractor): before every render, the text properties (text actors, label
mappers, captions of the axes, corner annotations), in every renderer of the window, are given the font file.
Nothing else of a text changes (size, colour, bold, justification).

Remembered per window (audit 3, 17 December 2026: every prop was walked again before every render): the props and
their text properties are collected again only when a renderer's props change (added, removed: the collection's
modification time) or a prop itself changed (its own modification time: a new text property or mapper); a text
property is checked again only when it changed since (its modification time: a family set back by its owner).
"""
from __future__ import annotations

import os
from typing import Optional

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
    except Exception as exc:  # noqa: BLE001 -- the system file kept (fontTools missing, a read-only cache)
        import logging
        logging.getLogger(__name__).warning("vtk_font: no Unicode copy of %s (%s); the system file used", src, exc)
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


def _collect(prop) -> list:
    """[text property] of a prop and of its parts (assemblies: the axes)."""
    out = [tp for tp in _text_props(prop) if tp is not None]
    parts = getattr(prop, "GetParts", None)
    if parts is not None:
        pc = parts()
        pc.InitTraversal()
        for _j in range(pc.GetNumberOfItems()):
            sub = pc.GetNextProp()
            if sub is not None:
                out += [tp for tp in _text_props(sub) if tp is not None]
    return out


def _signature(window) -> tuple:
    """What the window holds: its renderers and, for each, its props collection's modification time and size."""
    rens = window.GetRenderers()
    out = [rens.GetMTime(), rens.GetNumberOfItems()]
    rens.InitTraversal()
    for _ in range(rens.GetNumberOfItems()):
        props = rens.GetNextItem().GetViewProps()
        out += [props.GetMTime(), props.GetNumberOfItems()]
    return tuple(out)


def _rebuild(window, memo: dict) -> None:
    """Every prop of every renderer (the 2D actors and the view props, as before), each once."""
    entries, seen = [], set()
    rens = window.GetRenderers()
    rens.InitTraversal()
    for _ in range(rens.GetNumberOfItems()):
        ren = rens.GetNextItem()
        for coll in (ren.GetActors2D(), ren.GetViewProps()):
            coll.InitTraversal()
            for _k in range(coll.GetNumberOfItems()):
                prop = coll.GetNextProp()
                if prop is None or id(prop) in seen:
                    continue
                seen.add(id(prop))
                entries.append([prop, -1, []])           # (prop, its modification time when collected, [tp, mtime])
    memo["entries"] = entries
    memo["sig"] = _signature(window)


def _walk(window, memo: Optional[dict] = None) -> None:
    """Before a render: the font file on every text property of the window (memo: what was done, per window)."""
    memo = {} if memo is None else memo
    if memo.get("sig") != _signature(window):
        _rebuild(window, memo)
    for e in memo["entries"]:
        prop = e[0]
        if prop.GetMTime() != e[1]:
            e[2] = [[tp, -1] for tp in _collect(prop)]
        for t in e[2]:
            if t[0].GetMTime() != t[1]:
                _apply(t[0])
                t[1] = t[0].GetMTime()
        e[1] = prop.GetMTime()                           # (after the font set: a text actor's time includes its tp's)


def install() -> None:
    """Every QtInteractor built from now on draws its texts in the display font (REGULAR / BOLD)."""
    import pyvistaqt
    cls = pyvistaqt.QtInteractor
    if getattr(cls, "_dejavu", False):
        return
    init = cls.__init__

    def __init__(self, *a, **k):
        init(self, *a, **k)
        win = self.ren_win
        memo: dict = {}                                  # (this window's props and text properties already done)
        from ui.common.camera_util import render_hub     # (the view's one render dispatcher, its window stage: first)
        render_hub(self).add(lambda: _walk(win, memo), window=True)

    cls.__init__ = __init__
    cls._dejavu = True
