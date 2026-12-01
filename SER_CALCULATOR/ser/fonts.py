"""FONTS -- the single font of every product of the tool (user, 1 Dec 2026): the PNG images drawn by matplotlib
(maps, polar cuts, bubbles: titles, captions, legends, colour bars) and every text of the VTK views (3D window: floating
labels, title, information bottom left, colour bar, axes triad; preview of the GUI). One parameter: view.font, a
family name matplotlib knows (its bundled DejaVu Sans by default); VTK is given the TrueType file matplotlib finds."""
from __future__ import annotations

from functools import lru_cache


def family(P) -> str:
    return str(P.get("view.font"))


@lru_cache(maxsize=None)
def _file(name: str) -> str:
    from matplotlib import font_manager
    return font_manager.findfont(font_manager.FontProperties(family=name), fallback_to_default=False)


def font_file(P) -> str:
    """The TrueType file of view.font (an error if matplotlib does not find that family)."""
    try:
        return _file(family(P))
    except ValueError as e:
        raise SystemExit(f"{P.path}: view.font '{family(P)}' not found by matplotlib ({e})")


def use_in_matplotlib(P) -> None:
    """Every figure drawn afterwards in view.font."""
    import matplotlib
    font_file(P)                                        # fails early on an unknown family
    matplotlib.rcParams["font.family"] = family(P)
    matplotlib.rcParams["mathtext.fontset"] = "custom"  # the formulae in the same font
    for k in ("rm", "it", "bf", "sf"):
        matplotlib.rcParams[f"mathtext.{k}"] = family(P) + {"rm": "", "it": ":italic", "bf": ":bold", "sf": ""}[k]


def set_vtk(tp, P):
    """A vtkTextProperty in view.font; returns it."""
    import vtk
    tp.SetFontFamily(vtk.VTK_FONT_FILE)
    tp.SetFontFile(font_file(P))
    return tp
