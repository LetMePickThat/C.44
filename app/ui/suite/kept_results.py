"""Exact calculations kept with a mission (step 5.7, block F1; decisions of the user, 29 November 2026).

The work file's "results" section holds every exact calculation of the mission, oldest first:
    {"kept": [entry, ...]}
an entry being what the mission preparation stored for one calculation (step 5.5):
    {"exact": the result, "computed": local time text, "t_s": instant of the flight plan (None without a scenario),
     "mission_sig": signature of the mission computed, "mission": the mission computed (its flight plan left out)}

Rules (M1-M4):
  M1 a new calculation at the same instant of an unchanged mission (same signature) with the same type of plan
     (REFERENCE / RULES STANDARD / RULES LIGHT, user 11 December 2026) replaces the former one; at the same instant of
     an edited mission, or with another type of plan, both are kept; at another instant it is added;
  M2 no cap on the number kept (user: no limit);
  M3 a calculation whose mission was edited since is kept and said stale (shown on the volumes it was computed for);
  M4 a mission opened shows the last calculation made (the last of the list: a replaced one moves to the end).
The former format (one calculation: the entry itself as the section) is read as a list of one.
No Qt here: the rules are tested on their own.
"""
from __future__ import annotations

from typing import List, Optional

T_TOL_S = 1e-6                  # two instants closer than this are the same instant of the flight plan


def _valid(e) -> bool:
    return isinstance(e, dict) and isinstance(e.get("exact"), dict)


def entries(section) -> List[dict]:
    """The calculations kept in a "results" section, oldest first (the former single-calculation format included)."""
    if not isinstance(section, dict):
        return []
    if "kept" in section:
        return [e for e in (section.get("kept") or []) if _valid(e)]
    return [section] if _valid(section) else []


def same_instant(a, b) -> bool:
    """Two calculation instants (t_s, None without a scenario) are the same instant."""
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= T_TOL_S


def add(section, entry: dict) -> dict:
    """The section with a new calculation (M1): the one at the same instant of the same mission replaced, the new one
    last. Returns a new section (the input is not modified)."""
    if not _valid(entry):
        raise ValueError("a kept calculation needs its exact result")
    from radar.estimate import rules
    kind = rules.planner_of(entry.get("exact"))
    kept = [e for e in entries(section)
            if not (same_instant(e.get("t_s"), entry.get("t_s")) and e.get("mission_sig") == entry.get("mission_sig")
                    and rules.planner_of(e.get("exact")) == kind)]
    kept.append(entry)
    return {"kept": kept}


def remove(section, index: int) -> Optional[dict]:
    """The section without the calculation at index (user, 11 December 2026: a Delete button in the Results); None
    when none is left. Returns a new section (the input is not modified); IndexError for an index out of range."""
    kept = entries(section)
    if not 0 <= int(index) < len(kept):
        raise IndexError(f"no kept calculation {index}")
    kept = kept[:int(index)] + kept[int(index) + 1:]
    return {"kept": kept} if kept else None


def last_index(section) -> Optional[int]:
    """M4: the calculation shown when the mission is opened (the last made), None when none is kept."""
    n = len(entries(section))
    return n - 1 if n else None


def fits(entry: dict, mission_sig: str) -> bool:
    """The calculation was made for the mission as it is now (else it is stale, M3)."""
    return isinstance(entry, dict) and entry.get("mission_sig") == mission_sig


def label(entry: dict, mission_sig: str) -> str:
    """One line of the selector: the instant, the time of the calculation, current or stale."""
    t = entry.get("t_s")
    inst = f"t = {float(t):g} s" if t is not None else "mission instant"
    when = entry.get("computed") or ""
    from radar.estimate import rules
    kind = rules.gui_kind(entry.get("exact"))   # P4; LIGHT (spec 8)
    return (inst + f" · {rules.display_name(kind)}" + (f" · {when}" if when else "")
            + (" · current" if fits(entry, mission_sig) else " · stale"))


def markers(section, mission_sig: str) -> List[tuple]:
    """(t_s, current, index) of every kept calculation that has an instant: the marks of the Profile timeline."""
    return [(float(e["t_s"]), fits(e, mission_sig), i) for i, e in enumerate(entries(section)) if e.get("t_s") is not None]
