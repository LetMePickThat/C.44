"""UNITS -- RCS labels in dBsm with their m2 equivalent (user, 30 November 2026: m2 speaks to some radar users)."""
from __future__ import annotations


def m2(db: float, unit: str = "m²") -> str:
    """10 dBsm -> '10 m2', 5 dBsm -> '3.16 m2' (compact, 3 significant digits at most)."""
    v = 10.0 ** (db / 10.0)
    t = f"{v:.0f}" if v >= 100 else f"{v:.3g}"
    return f"{t} {unit}"


def ticks(P):
    """Graduations of every RCS scale (bubbles, maps, cuts): every view.tick_step_db from view.floor_dbsm to
    view.top_dbsm (user, 1 Dec 2026: -30 to +35 dBsm by 5, the same scale in S and Ku)."""
    import numpy as np
    lo, hi, st = float(P.get("view.floor_dbsm")), float(P.get("view.top_dbsm")), float(P.get("view.tick_step_db"))
    return np.arange(np.ceil(lo / st - 1e-9) * st, hi + 1e-9, st)


def label(db: float, sep: str = "  ", unit: str = "m²") -> str:
    """'+10 dBsm  (10 m2)'; unit = 'm2' for fonts without the superscript (VTK vector text)."""
    d = f"{db:+.0f} dBsm" if db else "0 dBsm"
    return f"{d}{sep}({m2(db, unit)})"
