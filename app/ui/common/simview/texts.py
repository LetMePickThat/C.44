"""Text helpers: the track classification texts and operator menu entries, the ship's shown name, the Info box value formats, the bodies' facts.

Part of the SimView split (ui/common/sim_view.py, fix B2 17 December 2026): moved as is."""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Dict, List, Optional
import numpy as np
from infra.params import P
from truth import scenario as scn
from ui.common.simview.constants import CELESTIAL_INFO, TRACKS_SEL, TRACK_SEL


def _class_tag(t: dict) -> str:
    """(G4) ' RV 0.82': the CMS's most probable class of a track and its probability ('' before its first answer);
    (MANUAL-CHAR, user 14 December 2026) ' RV M': the class the operator gave it by hand, 'M' for manual."""
    pr = t.get("class_probs")
    if not pr:
        return ""
    c = max(pr, key=pr.get)
    return f" {c} M" if t.get("class_manual") else f" {c} {pr[c]:.2f}"


AT_ENTRIES = ""                                  # the track menu's top-level entries (operator_menu_entries)


def operator_menu_entries(row: dict) -> Dict[str, list]:
    """MANUAL-ID / MANUAL-CHAR (user, 14 December 2026): the TAC DISP track menu's entries from the track's row:
    {"Classification": [...], "Characterisation": [...]}, each a list of (text, value, checked, enabled), value "" the
    removal. The identities: cms.MANUAL_IDENTITIES; the classes: cms.manual_classes() (the classes the CMS can
    propose: the target library minus cms.class_excluded). (ORT, user 16 December 2026) An own RV track: every entry
    greyed (its identity, class and active tracking are the system's)."""
    from cms.cms import MANUAL_IDENTITIES, manual_classes
    pr = row.get("class_probs") or {}
    cls = max(pr, key=pr.get) if pr else None
    ident = [(i.capitalize(), i, bool(row.get("manual")) and row.get("identity") == i, True) for i in MANUAL_IDENTITIES]
    ident.append(("Remove manual classification", "", False, bool(row.get("manual"))))
    chars = [(c, c, bool(row.get("class_manual")) and cls == c, True) for c in manual_classes()]
    chars.append(("Remove manual characterisation", "", False, bool(row.get("class_manual"))))
    # (user, 15 December 2026) at the menu's top level: Force / Prohibit Active Tracking, one greyed while the other
    # is checked; a checked one chosen again removes it
    at = row.get("at_op") or ""
    top = [("Force Active Tracking", "force", at == "force", at != "prohibit"),
           ("Prohibit Active Tracking", "prohibit", at == "prohibit", at != "force")]
    out = {AT_ENTRIES: top, "Classification": ident, "Characterisation": chars}
    if row.get("ort"):
        out = {k: [(text, value, False, False) for text, value, _c, _e in v] for k, v in out.items()}
    return out


def operator_menu_entries_many(rows: List[dict]) -> Dict[str, list]:
    """Box selection (user, 15 December 2026, B6): the track menu's entries for several tracks at once: an entry
    checked when every track has it, enabled when any track can take it."""
    per = [operator_menu_entries(r) for r in rows] or [operator_menu_entries({})]
    out = {}
    for title, entries in per[0].items():
        out[title] = [(text, value, all(p[title][n][2] for p in per), any(p[title][n][3] for p in per))
                      for n, (text, value, _c, _e) in enumerate(entries)]
    return out


def track_mode_name(mode: str) -> str:
    """A track's mode as the operator reads it: a track updated in Ku is in "active tracking" (user, 15 December
    2026), TWS as is."""
    return "ACTIVE TRACKING" if str(mode).lower() == "ku" else str(mode).upper()


def selected_tracks(sel: Optional[str]) -> List[str]:
    """The track keys (TRACK_SEL + number) of a selection: one track, several (box selection), else none."""
    if not sel:
        return []
    if sel.startswith(TRACKS_SEL):
        return [f"{TRACK_SEL}{n}" for n in sel[len(TRACKS_SEL):].split("|") if n]
    return [sel] if sel.startswith(TRACK_SEL) else []


def _manual_tag(t: dict) -> str:
    """(MANUAL-ID, user 14 December 2026) ' hostile M': the identity the operator gave a track by hand, 'M' for manual
    ('' when the identity is the CMS's own)."""
    return f" {t.get('identity') or 'pending'} M" if t.get("manual") else ""


def _char_text(t: dict) -> str:
    """(MANUAL-CHAR, user 14 December 2026) The Info panel's characterisation line: 'RV M (operator)' for a class given
    by hand, 'RV 0.82 (CMS)' for the CMS's most probable class, 'pending (CMS)' before its first answer."""
    pr = t.get("class_probs")
    if not pr:
        return "pending (CMS)"
    c = max(pr, key=pr.get)
    if t.get("ort"):                                   # (ORT: the class the system gives an own RV)
        return f"{c} (system: ORT)"
    return f"{c} M (operator)" if t.get("class_manual") else f"{c} {pr[c]:.2f} (CMS)"




def shown_ship_name(sc: Optional[dict]) -> str:
    """The ship's name on screen (user, 13 December 2026): the scenario's default name (OWNSHIP) shown as the specific
    ship's, ownship.name; a name the scenario gives, as given. Display only: the ids and files keep theirs."""
    name = scn.ship_name(sc) if sc else scn.DEFAULT_SHIP_NAME
    return str(P.get("ownship.name")) if name == scn.DEFAULT_SHIP_NAME else name


@lru_cache(maxsize=1)
def celestial_info() -> dict:
    """The facts shown for the Earth, the Moon and the Sun (assets/celestial_info.json), {} if missing."""
    try:
        with open(CELESTIAL_INFO, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _kv(label: str, value: str) -> str:
    """One row of the Info box (controls.InfoTable): its label, a tab, its value."""
    return f"{label}\t{value}"


def _dist_text(d: float) -> str:
    """A distance (km) in km, or in m below 1 km (to 0.1 mm below 1 m)."""
    return f"{d:.3f} km" if d >= 1.0 else f"{1e3 * d:.1f} m" if d >= 1e-3 else f"{1e3 * d:.4f} m"


def _rcs_text(band: str, dbsm: float) -> str:
    """A data box's radar cross section (user, 6 December 2026): in dBsm, in m2 between brackets; '--' when unknown
    (the object not there at that record)."""
    if not np.isfinite(dbsm):
        return f"RCS {band} --"
    m2 = 10.0 ** (dbsm / 10.0)
    return f"RCS {band} {dbsm:.1f} dBsm ({m2:.3g} m²)"


def _aspect_text(angle: float, el: float, az: float) -> str:
    """An object's aspect (user, 6 December 2026): el / az of the radar in its body frame when known (an RCS table, or
    a full attitude: for information), else its single angle off the nose (a class model); '--' when unknown."""
    if np.isfinite(el) and np.isfinite(az):
        return f"el {el:.1f} / az {az:.1f} deg"
    return f"{angle:.1f} deg" if np.isfinite(angle) else "--"


def body_info_lines(name: str) -> List[str]:
    """The facts of a celestial body (celestial_info.json), one per row, under their short labels."""
    info = celestial_info()
    labels = info.get("labels", {})
    facts = info.get("bodies", {}).get(name, {})
    return [_kv("name", name)] + [_kv(labels.get(f, f), facts.get(f, "")) for f in info.get("fields", [])]


def _vec_lines(label: str, vec, unit: str, dec: int) -> List[str]:
    """A vector on three lines, one component each."""
    return [_kv(f"{label} {a}", f"{float(x):.{dec}f} {unit}".rstrip()) for a, x in zip("xyz", vec)]
