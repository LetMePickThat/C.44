#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REDUNDANCY -- does another watch sector already meet the need of this one?

Sector A meets sector B's need in a direction when, with the waveform plan the optimiser chooses for A (same code
path as run(): radar.plan.optimizer.sector_plan), A's search in that direction:
  - revisits every direction at least as often as B asks: rr_A (asked, or held if slower) <= rr_B (user, 13 November
    2026: B's revisit is a requirement of its own, a target may APPEAR inside B, unmasked or launched, and must be seen
    within rr_B; a range margin no longer makes up for a slower revisit);
  - reaches B's range on B's target (RCS, Swerling, migration at v_close_max) with B's cumulative criterion (step 2.3:
    Pd at range_km over the looks spaced v_B x rr_A; 1 % of R_B tolerance, as the optimiser's "short of range"). In the scan bin of
    the direction, R_AB = solve(A's waveform, B's target) x (A's power scale)^(1/4): A only transmits the power that
    just reaches A's own range ("no excess energy"), and range goes as P^(1/4); A's echoes are processed with B's RX
    weighting (B's rx_sll_db: the digital RX can apply both to the same dwell);
  - keeps B's range unambiguous (A's PRI, same rule as the optimiser, unless B allows ambiguity) and resolves at
    least as finely (B's res_max_m).
v_close_min_mps plays no part: the model evaluates migration at v_close_max only.

Every sector is tested against every OTHER sector that geometrically overlaps it, in both directions, regardless of
mission list order -- a sector built first is not assumed "senior": a sector calibrated for 5000 km necessarily also
sees at 2000 km, so it can make an earlier, shorter-range sector redundant just as well as the other way round (the
two directions are independent tests, need_met(A covers B) and need_met(B covers A), and either, both or neither can
hold -- e.g. the long-range one here needs no fast revisit, so no v_close penalty stands in its way, while the
short-range one is simply too slow/short to reciprocate: see REASON_RANGE). For each sector B, the part of its need
met is the union over every OTHER sector A that covers some of it; B is fully redundant above COVER_FULL of its
scanned solid angle. A partial overlap comes with a trim proposal -- B's box minus the boxes of the covering sectors
that meet its need over their whole overlap with B -- when those shapes are boxes (the difference involving a cap is
neither a box nor a cap, so no proposal then). A mutual case (A covers B AND B covers A over the same volume, e.g.
near-identical sectors) yields two independent Findings, one per sector, each proposing to trim/drop the other --
not a conflict: applying either one is a valid fix, and the other's Finding is simply recomputed away on the next
check once the mission has changed.
[D] Where A is short of its OWN range (high scan angles, flagged by the optimiser for A), A meeting B's need is
judged on the rest of the overlap: that shortfall is A's to fix. The proposal then reports the share of the removed
part where A is short, since B's need is not met there until A is fixed.

find_redundancies() also returns pair_notes: one line per tested ordered (A, B) direction (regardless of whether B
ends up counting as redundant), naming the dominant REASON_* this module's physics test found in the part of the
overlap A does not cover for B -- e.g. a long-range/slow-revisit watch sector and a short-range/fast-closing
self-defence one can geometrically overlap and never be redundant either way (REASON_RANGE never closes in the
slow-revisit direction, and the short-range side simply cannot reach the other's need). Since both directions of a
geometric overlap are tested, a pair can carry up to two notes, one per direction -- ui.common.prep_tab looks up both.
radar.plan.optimizer.overlaps() flags every geometric overlap on its own, independently of this module and without
planning any waveform; ui.common.prep_tab uses pair_notes to turn that generic "budgeted independently, check for a
duplicated requirement if not" into the actual reason(s), instead of running a second, duplicate physics check.

No Qt dependency: ui.common.prep_tab.RedundancyWorker runs find_redundancies() on a background thread.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from radar.rf import frames
from radar.rf import geometry as geo
from infra import mission as md
from radar.plan import optimizer as mo
from infra import progress as pgr
from radar.rf import radar_model as rm
from infra.params import P

# Values from radar_system.toml [tool.redundancy].
COVER_FULL = P.get("tool.redundancy.cover_full")        # fraction of B's scanned solid angle above which B is fully redundant
RELIEF_ON = bool(P.get("tool.redundancy.relief"))       # A (11 Nov 2026): relief of the needs another volume meets
COVER_MIN = P.get("tool.redundancy.cover_min")          # partial overlaps below this fraction are not reported
RANGE_TOL = P.get("tool.redundancy.range_tol")          # same tolerance as the optimiser's "short of range"
MIN_PIECE_DEG = P.get("tool.redundancy.min_piece_deg")  # trimmed boxes thinner than this (phi or eps) are dropped

# Why a cell of an A/B overlap is NOT met by A's plan (REASON_NONE where it is). A geometric overlap
# (radar.plan.optimizer.overlaps, reported independently of this module) is not necessarily a duplicated requirement --
# e.g. a long-range/slow-revisit watch sector overlapping a short-range/fast-closing self-defence one are
# physically different missions, since REASON_RANGE's revisit-compensation term will not close for them. The
# codes let find_redundancies() name the dominant reason instead of leaving the overlap unexplained.
REASON_NONE = 0
REASON_NO_WAVEFORM = 1
REASON_RESOLUTION = 2
REASON_AMBIGUITY = 3
REASON_RANGE = 4
REASON_BLIND = 5
REASON_REVISIT = 6                      # (13 November 2026: A revisits slower than B asks)
REASON_TEXT = {
    REASON_REVISIT: "{a} revisits its directions more slowly than {b} requires (each direction every {b}'s revisit)",
    REASON_BLIND: "{a}'s pulses leave a blind range beyond {b}'s shortest range of interest",
    REASON_NO_WAVEFORM: "{a} has no waveform planned in that direction (outside its own reach)",
    REASON_RESOLUTION: "{a}'s range resolution is coarser than {b} requires",
    REASON_AMBIGUITY: "{a}'s waveform would leave {b}'s range ambiguous, which {b} disallows",
    REASON_RANGE: "{a}'s reach on {b}'s target (cumulative criterion at {a}'s revisit) falls short of {b}'s range",
}

# every sector field the optimiser's plan, the need test or the shape depends on
PLAN_FIELDS = geo.SECTOR_GEOMETRY_FIELDS + frames.SECTOR_FRAME_FIELDS + (
    "range_km", "rr_target_s", "v_close_max_mps", "res_max_m", "range_min_km", "allow_ambiguous",
    "max_wf_per_sector", "short_tol", "freq_ghz_candidates", "spectrum_exclusions_ghz", "rx_sll_db",
    "_popup_n") + rm.SECTOR_TARGET_KEYS

_PLANS: Dict[str, Optional[dict]] = {}
_PLAN_CACHE_MAX = P.get("tool.redundancy.plan_cache_max")
_PLANS_LOCK = threading.Lock()
_MISS = object()


@dataclass
class Finding:
    index: int                          # index of the redundant sector (B) in the mission
    sid: str
    by: List[str]                       # earlier sectors meeting part of B's need, mission order
    fraction: float                     # fraction of B's scanned solid angle whose need is already met
    full: bool
    pieces: Optional[List[dict]]        # trim proposal (sectors replacing B), None if none can be made
    note: str = ""                      # why there is no trim proposal
    caveat: str = ""                    # earlier sectors short of their own range in the part a trim removes
    detail: str = ""                    # per covering sector: guaranteed detection range vs B's need


def mission_signature(mission: dict) -> str:
    """Everything find_redundancies() depends on: a result is current while the signature is unchanged."""
    g = mission.get("global", {})
    return json.dumps({"g": [g.get("eps_min_deg"), g.get("eps_max_deg"), g.get("face_elec_mw"), g.get("sky"), g.get("nav"),
                             g.get("spectrum_exclusions_ghz")],
                       "s": [[s.get("id")] + [s.get(f) for f in PLAN_FIELDS] for s in mission.get("sectors", [])]},
                      default=str)


def sector_signature(sec: dict) -> str:
    return json.dumps([sec.get("id")] + [sec.get(f) for f in PLAN_FIELDS], default=str)


def _plan(sec: dict, eps_min: float, eps_max: float, p_avg_max_w: float, sky: Optional[dict] = None) -> Optional[dict]:
    key = json.dumps([sec.get(f) for f in PLAN_FIELDS] + [eps_min, eps_max, p_avg_max_w, sky], default=str)
    with _PLANS_LOCK:                                 # (plans may run side by side in threads: mo.side_by_side)
        hit = _PLANS.get(key, _MISS)
    if hit is not _MISS:
        return hit
    res = mo.sector_plan(sec, eps_min, eps_max, p_avg_max_w, sky)
    with _PLANS_LOCK:
        if len(_PLANS) >= _PLAN_CACHE_MAX:
            _PLANS.clear()
        _PLANS[key] = res
    return res


def guaranteed_range_km(range_km: float, rr_s: float, v_mps: float) -> float:
    """Detection range guaranteed by a search reaching range_km with revisit rr_s on a target closing at v_mps. Since
    step 2.3 the search criterion is the cumulative probability reached AT range_km over the looks spaced v x RR
    (the revisit is inside the criterion), so the guaranteed range is range_km itself (it was range_km - v RR)."""
    return range_km


def judged(sec_a: dict, served: Optional[Tuple[float, float]] = None) -> Tuple[float, float]:
    """(rho, revisit) A's cover of another volume is judged with (V6.43.0, user, 12 November 2026): the range share
    the allocation serves A, never above 1, and A's revisit ASKED, or the one it holds if slower. A revisit faster than
    asked comes from the free margin (PRIO_SEARCH): a cover that only holds with it would vanish as the mission loads
    (TEST_MOON_VELOCITY_FRAME t = 3332 s: SP served RR 2.95 s for 30 s asked, reach 9 277 km on S02's target against 8 000 km
    needed; at 30 s 7 220 km)."""
    asked = float(sec_a.get("rr_target_s", 1.0) or 1.0)
    if not served:
        return 1.0, asked
    return min(float(served[0]), 1.0), max(float(served[1]), asked)


def need_met(grid: geo.SphereGrid, sec_a: dict, plan: Optional[dict], sec_b: dict,
             cells: np.ndarray, served: Optional[Tuple[float, float]] = None
             ) -> Tuple[np.ndarray, np.ndarray, Optional[float], np.ndarray]:
    """Subsets of `cells` (directions inside both sectors) where sector A, as planned, (1) meets sector B's need and
    (2) falls short of its own range; (3) A's worst reach on B's target where it meets the need (km, None if
    nowhere); (4) per cell, which REASON_* code explains why it is not met (REASON_NONE where it is).
    served (user, 11 November 2026, B): (rho, revisit) A is actually given by the allocation (its range share and the
    revisit it holds), judged as judged() says (its revisit asked unless it holds a slower one); None: its reference
    power, its revisit asked."""
    rho_a, rr_a = judged(sec_a, served)
    if plan is None:
        z = np.zeros_like(cells)
        return z, z, None, np.where(cells, REASON_NO_WAVEFORM, REASON_NONE).astype(np.int8)
    # B's revisit is a requirement of its own (user, 13 November 2026): every direction of B is looked at least every
    # rr_target_s, so that a target APPEARING inside B (unmasked at the limb, launched) is seen within it, not only one
    # closing from beyond B's range. A whose revisit (as judged) is slower never meets B's need, whatever its reach.
    if rr_a > float(sec_b["rr_target_s"]) * (1.0 + 1e-9):
        bins = np.minimum((grid.theta / mo.THETA_BIN_DEG).astype(int), len(plan["wf"]) - 1)
        return (np.zeros_like(cells), cells & np.asarray(plan["short"])[bins], None,
                np.where(cells, REASON_REVISIT, REASON_NONE).astype(np.int8))
    v_b = sec_b["v_close_max_mps"]
    tgt_b = mo.sector_target(sec_b)                      # B's target: class + sector values (step 2.4)
    g_need = sec_b["range_km"] * (1.0 - RANGE_TOL)          # A's cumulative reach on B's need (step 2.3)
    cum = (float(v_b), rr_a, float(sec_b["range_km"]))     # A's revisit (as judged), B's target and range
    res_b = sec_b.get("res_max_m", mo.RES_MAX_M_DEFAULT)
    f = plan["freq_ghz"]
    nb = len(plan["wf"])
    theta = mo._theta_centres(f, nb)
    ok = np.zeros(nb, dtype=bool)
    reach = np.full(nb, np.inf)
    reason = np.full(nb, REASON_NO_WAVEFORM, dtype=np.int8)
    for i, w in enumerate(plan["wf"]):
        if w is None:
            continue
        if mo.resolution_m(sec_b, w.sig_bw_mhz) > res_b + 1e-9:       # physical resolution, B's sidelobes (2.1)
            reason[i] = REASON_RESOLUTION
            continue
        if (w.n > 1 and not sec_b.get("allow_ambiguous")
                and w.pri_s < rm.unambiguous_pri_s(rm.BAND_S, sec_b["range_km"], w.tau_s) - 1e-12):
            reason[i] = REASON_AMBIGUITY
            continue
        if rm.blind_range_km(rm.BAND_S, w.tx_block_s) > mo.range_min_km(sec_b) + 1e-9:
            reason[i] = REASON_BLIND
            continue
        r = mo.range_at(w, f, float(theta[i]), tgt_b, mo.rx_sll_db(sec_b), mo.velocity_span_mps(sec_b),
                        plan["pfa"][i], cum,        # A's echoes and false-alarm setting, B's RX weighting and need
                        spacing=plan.get("beam_spacing_hpbw"))           # A's lattice (step 3.1, P5)
        if r is not None:
            reach[i] = r * plan["pulse_scale"][i] ** 0.25 * rho_a          # (A's served share of its range, B)
            ok[i] = reach[i] >= g_need
        reason[i] = REASON_NONE if ok[i] else REASON_RANGE
    bins = np.minimum((grid.theta / mo.THETA_BIN_DEG).astype(int), nb - 1)
    met = cells & ok[bins]
    worst = float(reach[np.unique(bins[met])].min()) if met.any() else None
    return met, cells & np.asarray(plan["short"])[bins], worst, np.where(cells, reason[bins], REASON_NONE)


def _dominant_reason(grid: geo.SphereGrid, reason_cells: np.ndarray, unmet: np.ndarray) -> int:
    """The REASON_* code covering the most solid angle of `unmet` (REASON_RANGE if nothing is set, e.g. an
    empty mask -- the most common case, so it is the least surprising fallback)."""
    weights = {code: float((grid.d_omega * unmet * (reason_cells == code)).sum())
              for code in (REASON_RESOLUTION, REASON_AMBIGUITY, REASON_BLIND, REASON_RANGE, REASON_NO_WAVEFORM,
                           REASON_REVISIT)}
    weights = {c: w for c, w in weights.items() if w > 0.0}
    return max(weights, key=weights.get) if weights else REASON_RANGE


def _pair_note(sa_id: str, sb_id: str, om_met: float, om_inter: float, reason_cells: np.ndarray,
               unmet: np.ndarray, grid: geo.SphereGrid) -> str:
    """One line on why an A/B geometric overlap (radar.plan.optimizer.overlaps, reported independently of this module)
    is, or is not, a duplicated requirement -- the dominant REASON_* over the part still unmet, so an operator
    does not have to guess between 'checked and fine' and 'never checked'."""
    frac = om_met / om_inter if om_inter > 0.0 else 0.0
    if frac >= COVER_FULL:
        return f"{sa_id} meets {sb_id}'s need over their whole shared volume (see the redundancy alert below)"
    reason = REASON_TEXT[_dominant_reason(grid, reason_cells, unmet)].format(a=sa_id, b=sb_id)
    if frac >= COVER_MIN:
        return f"{sa_id} covers only {100 * frac:.0f} % of the shared volume for {sb_id}'s need -- {reason} elsewhere"
    return f"{reason} -- not a duplicated requirement"


def find_redundancies(mission: dict, grid: geo.SphereGrid,
                      plans: Optional[Dict[str, Optional[dict]]] = None,
                      served: Optional[Dict[str, Tuple[float, float]]] = None, resolved: bool = False,
                      cut: Optional[Dict[str, Tuple[np.ndarray, List[str]]]] = None
                      ) -> Tuple[List[Finding], Dict[Tuple[str, str], str]]:
    """Step 3.0: computed on the mission turned into the ship frame (radar/rf/frames.py); nothing if its frames are invalid.
    plans: the waveform plan of each sector by id (step 5.3 P3: the plans of a finished run); a sector without one is
    planned here alone, at the reference power (radar.plan.optimizer.sector_plan). grid: any radar.plan.optimizer.Sphere.
    resolved: the sectors are already in the ship frame (their frame_m applied: check_ship).
    cut (user, 13 November 2026, with the relief): {id: (cells the relief takes out of the volume, ids relieving it,
    None: any covering volume)}:
    the findings limited to the cut volume -- only the volumes relieved, their share = the relief's, "by" = the
    relieving volumes, deleted only when the relief takes cover_full of it, trimmed only by the boxes of relieving
    volumes whose overlap the relief takes (cover_full of it): a trim never removes a part the volume still searches.
    The pair notes stay over every pair."""
    if not resolved:
        try:
            mission, _ = frames.resolve(mission)
        except ValueError:
            return [], {}
    mission = mo.with_spectrum(mission)
    g = mission.get("global", {})
    eps_min, eps_max = g.get("eps_min_deg", -90.0), g.get("eps_max_deg", 90.0)
    p_avg_max_w = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)     # the optimiser's reference (step 4.1)
    plans = plans or {}
    sectors = mission.get("sectors", [])
    scanned = grid.scanned(eps_min, eps_max)
    masks: List[Optional[np.ndarray]] = []
    for i, sec in enumerate(sectors):
        masks.append(grid.mask(sec) & scanned if not md.validate_sector(sec, i) else None)
    ids = [s.get("id") for s in sectors]
    out = []
    pair_notes: Dict[Tuple[str, str], str] = {}
    for j, sb in enumerate(sectors):
        mb = masks[j]
        if mb is None or not mb.any():
            continue
        om_b = float((grid.d_omega * mb).sum())
        covered = np.zeros_like(mb)
        by, clean, short_notes, details = [], [], [], []
        v_b = sb["v_close_max_mps"]
        g_b = guaranteed_range_km(sb["range_km"], sb["rr_target_s"], v_b)
        cut_b = None if cut is None else cut.get(str(sb["id"]))
        if cut_b is not None:
            cut_b = (np.asarray(cut_b[0], bool) & mb, None if cut_b[1] is None else {str(x) for x in cut_b[1]})
        for i, sa in enumerate(sectors):
            if i == j:
                continue
            pgr.check_cancel()                      # (P5: the calculation's stop, user 7 December 2026)
            ma = masks[i]
            if ma is None:
                continue
            inter = ma & mb
            if not inter.any():
                continue
            plan_a = plans[sa["id"]] if sa["id"] in plans else _plan(sa, eps_min, eps_max, p_avg_max_w, g.get("sky"))
            met, short, worst, reason_cells = need_met(grid, sa, plan_a, sb, inter,
                                                       (served or {}).get(str(sa["id"])))
            om_met = float((grid.d_omega * met).sum())
            om_inter = float((grid.d_omega * inter).sum())
            pair_notes[(sa["id"], sb["id"])] = _pair_note(sa["id"], sb["id"], om_met, om_inter, reason_cells,
                                                           inter & ~met, grid)
            if om_met <= 0.0:
                continue
            if cut is not None and (cut_b is None or (cut_b[1] is not None and str(sa["id"]) not in cut_b[1])):
                continue                               # (not relieving B: no part of its finding)
            by.append(sa["id"])
            details.append(f"{sa['id']} detects {sb['id']}'s target from {worst:.0f} km (worst scan angle), revisit "
                           f"{sa['rr_target_s']:g} s: {guaranteed_range_km(worst, sa['rr_target_s'], v_b):.0f} km "
                           f"guaranteed at {v_b:.0f} m/s, vs {g_b:.0f} km for {sb['id']}'s own spec "
                           f"({sb['range_km']:.0f} km, revisit {sb['rr_target_s']:g} s)")
            covered |= met
            om_short = float((grid.d_omega * short).sum())
            om_ok = om_met if cut_b is None else float((grid.d_omega * (cut_b[0] & inter)).sum())
            if om_ok >= COVER_FULL * (float((grid.d_omega * inter).sum()) - om_short):
                clean.append(sa)
                if om_short > 0.0 and sa.get("shape", "box") == "box":
                    short_notes.append(f"{sa['id']} is short of its own range ({sa['range_km']:.0f} km) on "
                                       f"{100 * om_short / om_b:.0f} % of {sb['id']}'s volume (high scan angles): "
                                       f"{sb['id']}'s need is only met there once {sa['id']} is fixed")
        if cut is not None:
            if cut_b is None or not by:
                continue
            covered = cut_b[0]                         # (the relief's share)
        frac = float((grid.d_omega * covered).sum()) / om_b
        if frac < COVER_MIN:
            continue
        full = frac >= COVER_FULL
        pieces, note = (None, "") if full else trim_proposal(sb, clean, grid, scanned, ids)
        out.append(Finding(index=j, sid=sb["id"], by=by, fraction=frac, full=full, pieces=pieces, note=note,
                           caveat="; ".join(short_notes) if pieces else "", detail="\n".join(details)))
    return out, pair_notes


def rank(sec: dict) -> Tuple[int, int]:
    """The allocation tier of a volume's search (radar/plan/allocation: P1 self-protection, else P4_n)."""
    return (1, 0) if sec.get("self_protection") else (4, int(sec.get("search_priority", 1) or 1))


def _cost_cells(grid, sec: dict, plan: Optional[dict], served: Optional[Tuple[float, float]]) -> np.ndarray:
    """Search power of a volume per unit solid angle at each cell (W / sr, up to a constant): the energy of one
    position of its plan at that scan angle, over its beam cell (its lattice spacing squared) and its revisit (as
    served). Infinite where it has no waveform. The tie-break of a mutual relief (user, 12 November 2026)."""
    if plan is None:
        return np.full(grid.theta.shape, np.inf)
    nb = len(plan["wf"])
    e = np.full(nb, np.inf)
    for k, w in enumerate(plan["wf"]):
        if w is not None:
            e[k] = float(rm.search_position_costs(w, plan["pulse_scale"][k])[0])
    sp = float(plan.get("beam_spacing_hpbw") or 1.0)
    rr = judged(sec, served)[1]                        # (the revisit the cover is judged with)
    bins = np.minimum((grid.theta / mo.THETA_BIN_DEG).astype(int), nb - 1)
    return e[bins] / (sp * sp * max(rr, 1e-9))


def relief(sectors_ship: List[dict], grid, eps_min: float, eps_max: float, sky: Optional[dict] = None,
           g: Optional[dict] = None, served: Optional[Dict[str, Tuple[float, float]]] = None,
           plans: Optional[Dict[str, Optional[dict]]] = None) -> Dict[str, dict]:
    """relief_and_cover()'s relief."""
    return relief_and_cover(sectors_ship, grid, eps_min, eps_max, sky, g, served, plans)[0]


def relief_and_cover(sectors_ship: List[dict], grid, eps_min: float, eps_max: float, sky: Optional[dict] = None,
                     g: Optional[dict] = None, served: Optional[Dict[str, Tuple[float, float]]] = None,
                     plans: Optional[Dict[str, Optional[dict]]] = None) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    """(relief, cover) from ONE pass over the pairs (user, 12 November 2026: the check's and the relief's figures
    side by side, from the same computation). cover: {id: {"share": of its scanned solid angle whose need some other
    volume meets, any priority (the union, as find_redundancies), "by": [ids]}}, above tool.redundancy.cover_min;
    relief: below, the part of it actually taken out of the volume's budget (arbitrated)."""
    """A (user, 11 November 2026; rule recast 12 November 2026): the directions of each volume whose need another
    volume already meets, taken out of its demand. Every volume is compared with every other, in both directions
    (the place in the list plays no part): A may relieve B where A meets B's need and
      - A has a higher priority (tier, radar/plan/allocation), or
      - the same priority and B does not meet A's need there (a one-way cover), or
      - the same priority, both meet the other's need there (a mutual cover), and A's search costs less there
        (_cost_cells; equal: the smaller id);
    B is then relieved there only while A still searches the direction itself, so a direction is never left to
    nobody (the relief resolved by passes; a cell still in conflict after them: both search it). A meeting the need
    is judged with what the allocation serves it (served: {id: (rho, revisit)}, as judged(): its revisit asked unless
    it holds a slower one) and its plan (plans, else planned
    alone at the reference power). A relief under tool.redundancy.cover_min of the volume is ignored. Sectors in the
    ship frame. -> {id: {"code": the "_relief" key (radar.plan.optimizer.relief_code), "share": of its scanned solid angle,
    "by": [ids], "listen": {coverer: share of its positions}, "range_km"}}."""
    served, plans = served or {}, plans or {}
    p_avg = rm.face_elec_avail_w(rm.FACE_ELEC_POWER_MW)
    secs = [{k: v for k, v in s.items() if k != "_relief"} for s in sectors_ship]
    secs = mo.with_spectrum({"global": dict(g or {}), "sectors": secs})["sectors"]
    scanned = grid.scanned(eps_min, eps_max)
    masks: Dict[int, np.ndarray] = {}
    for i, s in enumerate(secs):
        try:
            m = grid.mask(s) & scanned if not md.validate_sector(s, i) else None
        except (KeyError, TypeError, ValueError):
            m = None
        if m is not None and m.any():
            masks[i] = m
    ids = {i: str(secs[i].get("id")) for i in masks}
    plan_of: Dict[int, Optional[dict]] = {}

    def one(i):
        sa = secs[i]
        try:
            return plans[sa["id"]] if sa["id"] in plans else _plan(sa, eps_min, eps_max, p_avg, sky)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None

    def plan(i):
        if i not in plan_of:
            plan_of[i] = one(i)
        return plan_of[i]

    # the plans the pairs below will ask (every volume sharing directions with another), computed side by side
    # (user, 6 December 2026: the same plans, the worker pool filled with the frequencies of all of them)
    need = [i for i in masks if any(b != i and (masks[i] & masks[b]).any() for b in masks)]
    for i, p_ in zip(need, mo.side_by_side(one, [(i,) for i in need])):
        plan_of[i] = p_

    met_all: Dict[Tuple[int, int], np.ndarray] = {}    # (a, b): where a meets b's need, any priority (the cover)
    for a in masks:
        pgr.check_cancel()                          # (P5)
        for b in masks:
            if a == b:
                continue
            inter = masks[a] & masks[b]
            if not inter.any():
                continue
            try:
                m = need_met(grid, secs[a], plan(a), secs[b], inter, served.get(ids[a]))[0]
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
            if m.any():
                met_all[(a, b)] = m
    cover: Dict[str, dict] = {}
    for b, mb in masks.items():
        u = np.zeros_like(mb)
        by_c = []
        for (a, bb), m in met_all.items():
            if bb == b:
                u |= m
                by_c.append(ids[a])
        share = float((grid.d_omega * u).sum() / (grid.d_omega * mb).sum()) if by_c else 0.0
        if share >= COVER_MIN:
            cover[ids[b]] = {"share": share, "by": sorted(by_c)}
    # (a, b): where a meets b's need with a priority at least b's (the relief's candidates)
    met = {k: m for k, m in met_all.items() if rank(secs[k[0]]) <= rank(secs[k[1]])}
    cost: Dict[int, np.ndarray] = {}
    may: Dict[Tuple[int, int], np.ndarray] = {}        # (a, b): where a may relieve b
    for (a, b), m in met.items():
        if rank(secs[a]) < rank(secs[b]):
            may[(a, b)] = m
            continue
        back = met.get((b, a))
        if back is None:
            may[(a, b)] = m
            continue
        for k in (a, b):
            if k not in cost:
                cost[k] = _cost_cells(grid, secs[k], plan(k), served.get(ids[k]))
        wins = (cost[a] < cost[b]) | ((cost[a] == cost[b]) & (ids[a] < ids[b]))
        may[(a, b)] = m & (~back | wins)
    # resolved by passes: b relieved where some a that may relieve it still searches
    relieved = {b: np.zeros_like(mb) for b, mb in masks.items()}
    for _pass in range(2 * len(masks) + 2):
        new = {b: np.zeros_like(mb) for b, mb in masks.items()}
        for (a, b), m in may.items():
            new[b] |= m & masks[a] & ~relieved[a]
        for b in new:
            share = float((grid.d_omega * new[b]).sum() / (grid.d_omega * masks[b]).sum())
            if share < COVER_MIN:
                new[b][:] = False
        if all(np.array_equal(new[b], relieved[b]) for b in new):
            break
        relieved = new
    else:                                              # (no fixed point: the cells in conflict searched by both)
        for (a, b), m in may.items():
            relieved[b] &= ~(m & relieved[a])
    wpos = grid.w * grid.d_omega                       # (the search positions go as w dOmega)
    out: Dict[str, dict] = {}
    for b, rb in relieved.items():
        if not rb.any():
            continue
        share = float((grid.d_omega * rb).sum() / (grid.d_omega * masks[b]).sum())
        by, listen = [], {}
        for (a, bb), m in may.items():
            if bb != b:
                continue
            cells = m & rb & masks[a] & ~relieved[a]
            if cells.any():
                by.append(ids[a])
                listen[ids[a]] = float((wpos * cells).sum() / max(float((wpos * masks[a]).sum()), 1e-12))
        out[ids[b]] = {"code": mo.relief_code(rb), "share": share, "by": sorted(by), "listen": listen,
                       "range_km": float(secs[b].get("range_km", 0.0) or 0.0)}
    return out, cover


def check_ship(sectors_ship: List[dict], grid, eps_min: float, eps_max: float, sky: Optional[dict],
               g: Optional[dict], served: Optional[Dict[str, Tuple[float, float]]],
               rl: Optional[Dict[str, dict]] = None) -> Tuple[List[Finding], Dict[Tuple[str, str], str]]:
    """find_redundancies() on volumes already in the ship frame, with the relief's inputs (the same instant, sky,
    shares served and, in the same process, the same cached plans: after relief_and_cover it costs almost nothing;
    it ran > 3 min on its own). rl: the relief of relief_and_cover() on the same grid, the findings then limited to
    the cut volume (find_redundancies' cut)."""
    gl = {k: v for k, v in dict(g or {}).items() if k in ("spectrum_exclusions_ghz", "face_elec_mw")}
    gl.update(eps_min_deg=eps_min, eps_max_deg=eps_max, sky=sky)
    secs = [{k: v for k, v in s.items() if k != "_relief"} for s in sectors_ship]
    cut = None if rl is None else {k: (mo.relief_grid(r["code"]), list(r.get("by") or [])) for k, r in rl.items()}
    return find_redundancies({"global": gl, "sectors": secs}, grid, served=served, resolved=True, cut=cut)


# the fast estimate's relief, computed in the background (as radar/estimate/cost_profile) and kept
_R_LOCK = threading.Lock()
_R_CACHE: Dict[str, Dict[str, dict]] = {}
_R_JOBS: Dict[str, object] = {}
_R_GEN = 0
_R_POOL = None
_R_GRIDS: Dict[float, object] = {}


def round_served(served: Dict[str, Tuple[float, float]]) -> Dict[str, Tuple[float, float]]:
    """(rho to 0.02, revisit to 3 digits: the relief kept while the allocation moves a little)"""
    return {k: (round(float(r) * 50.0) / 50.0, float(f"{float(rr):.3g}")) for k, (r, rr) in sorted(served.items())}


def relief_package(sectors_ship, grid, eps_min, eps_max, sky, g, served) -> dict:
    """The fast estimate's relief, the cover and the redundancy check, in one go (user, 12 November 2026): {"relief",
    "cover" (relief_and_cover), "findings", "notes" (check_ship; findings by volume id, notes by (id, id))}."""
    rl, cover = relief_and_cover(sectors_ship, grid, eps_min, eps_max, sky, g, served)
    try:
        findings, notes = check_ship(sectors_ship, grid, eps_min, eps_max, sky, g, served,
                                     rl if RELIEF_ON else None)
    except Exception:  # noqa: BLE001 -- a check the model refuses: no findings (the relief kept)
        findings, notes = [], {}
    return {"relief": rl, "cover": cover, "findings": {str(f.sid): f for f in findings}, "notes": notes}


def _relief_task(sectors_ship, res_deg, eps_min, eps_max, sky, g, served):
    grid = _R_GRIDS.get(res_deg)
    if grid is None:
        grid = _R_GRIDS[res_deg] = geo.SphereGrid(res_deg)
    return relief_package(sectors_ship, grid, eps_min, eps_max, sky, g, served)


_R_FAILED: set = set()    # (audit 2 M5) the keys whose relief failed once


def _relief_done(k: str, fut) -> None:
    global _R_GEN
    from radar.estimate import background
    background.RELIEF.done(k)
    failed = False
    try:
        res = fut.result()
    except Exception:  # noqa: BLE001 -- a failed relief: none (the volumes budgeted in full)
        res = {"relief": {}, "cover": {}, "findings": {}, "notes": {}}
        failed = True
    with _R_LOCK:
        _R_JOBS.pop(k, None)
        if failed and k not in _R_FAILED:      # (audit 2 M5: a first failure may be transient: not kept, the next
            _R_FAILED.add(k)                   #  request computes it again; a second one is kept as before)
            return
        if len(_R_CACHE) > 64:
            _R_CACHE.clear()
        _R_CACHE[k] = res
        _R_GEN += 1


def relief_cached(sectors_ship: List[dict], grid, eps_min: float, eps_max: float, sky: Optional[dict],
                  g: Optional[dict], served: Dict[str, Tuple[float, float]], wait: bool = False
                  ) -> Optional[dict]:
    """relief_package() of the fast estimate: kept per volumes, instant, settings and served shares (rounded);
    computed in a background process (None meanwhile) unless wait."""
    global _R_POOL
    served = round_served(served)
    gk = {x: (g or {}).get(x) for x in ("spectrum_exclusions_ghz", "face_elec_mw")}   # (audit 2 M4: the electrical
    #                                                                       cap check_ship reads is part of the key)
    res_deg = float(getattr(grid, "res_deg", 1.0))
    k = json.dumps([[{x: v for x, v in s.items() if x != "_relief"} for s in sectors_ship], eps_min, eps_max, sky,
                    gk, served, res_deg], sort_keys=True, default=str)
    with _R_LOCK:
        if k in _R_CACHE:
            return _R_CACHE[k]
        if not wait and k in _R_JOBS:
            return None
    if not wait:
        with _R_LOCK:
            try:
                if _R_POOL is None:
                    import atexit
                    from radar.estimate.background import job_executor
                    _R_POOL = job_executor("relief")      # (a thread of the estimate's process, E2)
                    atexit.register(lambda: _R_POOL.shutdown(wait=False, cancel_futures=True))
                fut = _R_POOL.submit(_relief_task, [dict(s) for s in sectors_ship], res_deg, eps_min, eps_max,
                                     sky, dict(g or {}), served)
            except Exception:  # noqa: BLE001 -- no worker process (frozen install): computed here
                fut = None
            if fut is not None:
                from radar.estimate import background
                background.RELIEF.start(k)
                _R_JOBS[k] = fut
                fut.add_done_callback(lambda f_, k_=k: _relief_done(k_, f_))
                return None
    res = relief_package(sectors_ship, grid, eps_min, eps_max, sky, g, served)
    with _R_LOCK:
        _R_CACHE[k] = res
    return res


_F_POOL = None


def _find_task(mission: dict, res_deg: float, served):
    grid = _R_GRIDS.get(res_deg)
    if grid is None:
        grid = _R_GRIDS[res_deg] = geo.SphereGrid(res_deg)
    return find_redundancies(mission, grid, served=served)


def find_redundancies_process(mission: dict, grid, served=None):
    """find_redundancies() in a worker process (user, 11 November 2026: in a thread of the window it held the
    interpreter ~60 s and the window froze); counted by radar.estimate.background.REDUNDANCY. Blocks the calling thread only."""
    from radar.estimate import background
    key = f"check-{id(mission)}-{threading.get_ident()}"
    background.REDUNDANCY.start(key)
    try:
        try:
            from radar.estimate import cost_estimate as ce  # (E2: in the live estimate's process, its caches shared)
            fut = ce.estimate_pool().submit(_find_task, mission, float(getattr(grid, "res_deg", 1.0)), served)
        except Exception:  # noqa: BLE001 -- no worker process (frozen install): here
            return find_redundancies(mission, grid, served=served)
        return fut.result()
    finally:
        background.REDUNDANCY.done(key)


def relief_pending() -> int:
    with _R_LOCK:
        return len(_R_JOBS)


def relief_generation() -> int:
    return _R_GEN


def in_plan(mission: dict, plans: Dict[str, dict], grid, out: dict,
            relieved: Optional[Dict[str, dict]] = None) -> List[dict]:
    """Step 5.3 (P3, user, 27 October 2026): the redundancies of a finished run, tested with the plans it kept (a
    sector without one, e.g. NO_WAVEFORM, planned alone at the reference power), each with what the redundant sector
    costs (its search energy and S time per face, fractions of the face reference as in its "faces"): the relief if it
    is dropped (full) or trimmed (pieces; the relief then scales with the part removed, an estimate). Information:
    the plan is not changed. With the relief on (user, 13 November 2026): limited to the cut volume, as the fast
    estimate's check (find_redundancies' cut): the volumes carrying a "_relief", relieved by relieved[id]["by"] (the
    run's relief; without it, any covering volume), judged on their whole volume."""
    cut = None
    if RELIEF_ON:
        cut = {str(s["id"]): (mo.relief_cells(s["_relief"], grid.phi, grid.eps),
                              (relieved or {}).get(s["id"], {}).get("by"))
               for s in mission.get("sectors", []) if s.get("_relief")}
        mission = dict(mission, sectors=[{k: v for k, v in s.items() if k != "_relief"}
                                         for s in mission.get("sectors", [])])
    findings, _notes = find_redundancies(mission, grid, plans, cut=cut)
    res = {r["id"]: r for r in out.get("sectors", [])}
    rows = []
    for f in findings:
        faces = {k: {"energy_fraction": float(v.get("energy_fraction", 0.0)),
                     "time_fraction": float(v.get("time_fraction", 0.0))}
                 for k, v in (res.get(f.sid, {}).get("faces") or {}).items()}
        rows.append({"sector": f.sid, "by": list(f.by), "fraction": float(f.fraction), "full": bool(f.full),
                     "pieces": f.pieces, "note": f.note, "caveat": f.caveat, "detail": f.detail, "faces": faces})
    return rows


# ----------------------------------------------------------------------------- trim proposal (box algebra)
def _phi_intervals(sec: dict) -> List[Tuple[float, float]]:
    lo, hi = sec["phi_min_deg"], sec["phi_max_deg"]
    if hi - lo >= 360.0:
        return [(0.0, 360.0)]
    p1, p2 = lo % 360.0, hi % 360.0
    return [(p1, p2)] if p1 <= p2 else [(p1, 360.0), (0.0, p2)]


def _subtract(intervals: List[Tuple[float, float]], cuts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out = []
    for a, b in intervals:
        segs = [(a, b)]
        for c, d in cuts:
            nxt = []
            for x, y in segs:
                if d <= x or c >= y:
                    nxt.append((x, y))
                    continue
                if c > x:
                    nxt.append((x, c))
                if d < y:
                    nxt.append((d, y))
            segs = nxt
        out.extend(segs)
    return out


def _phi_boxes(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """(phi_min, phi_max) box spans, joining an interval ending at 360 with one starting at 0 into one wrapping span."""
    iv = sorted(intervals)
    if iv == [(0.0, 360.0)]:
        return iv
    if len(iv) > 1 and iv[0][0] == 0.0 and iv[-1][1] == 360.0:
        iv = [(iv[-1][0], iv[0][1])] + iv[1:-1]
    return iv


def trim_proposal(sb: dict, clean: List[dict], grid: mo.Sphere, scanned: np.ndarray,
                  existing_ids: List[str]) -> Tuple[Optional[List[dict]], str]:
    """B's box minus the boxes of the earlier sectors meeting B's need over their whole overlap with B. The first
    piece keeps B's id; the others get B's id with a _2, _3... suffix."""
    if sb.get("shape", "box") != "box":
        return None, f"{sb['id']} is a cap; an automatic trim needs box shapes"
    boxes = [a for a in clean if a.get("shape", "box") == "box" and frames.frame_key(a) == frames.frame_key(sb)]
    if not boxes:
        return None, ("no earlier box sector in the same frame meets the need over its whole overlap with "
                      f"{sb['id']} (coverage depends on the scan angle, or the covering sector is a cap or in "
                      f"another frame)")
    e_lo, e_hi = sb["eps_min_deg"], sb["eps_max_deg"]
    edges = sorted({e_lo, e_hi} | {min(max(e, e_lo), e_hi) for a in boxes for e in (a["eps_min_deg"], a["eps_max_deg"])})
    bands: List[Tuple[float, float, Tuple]] = []
    for e0, e1 in zip(edges[:-1], edges[1:]):
        cuts = [iv for a in boxes if a["eps_min_deg"] <= e0 and a["eps_max_deg"] >= e1 for iv in _phi_intervals(a)]
        phi = tuple(_phi_boxes(_subtract(_phi_intervals(sb), cuts)))
        if bands and bands[-1][2] == phi and bands[-1][1] == e0:
            bands[-1] = (bands[-1][0], e1, phi)
        else:
            bands.append((e0, e1, phi))
    pieces = []
    for e0, e1, phi in bands:
        if e1 - e0 < MIN_PIECE_DEG:
            continue
        for p0, p1 in phi:
            if (p1 - p0) % 360.0 < MIN_PIECE_DEG and not (p0 == 0.0 and p1 == 360.0):
                continue
            piece = dict(sb, phi_min_deg=round(p0, 6), phi_max_deg=round(p1, 6),
                         eps_min_deg=round(e0, 6), eps_max_deg=round(e1, 6))
            if (grid.mask(piece) & scanned).any():
                pieces.append(frames.unresolved(piece))
    if not pieces:
        return None, "nothing left to scan once the covered part is removed"
    taken = set(existing_ids) - {sb["id"]}
    n = 2
    for k, piece in enumerate(pieces):
        if k == 0:
            piece["id"] = sb["id"]
            continue
        while f"{sb['id']}_{n}" in taken:
            n += 1
        piece["id"] = f"{sb['id']}_{n}"
        taken.add(piece["id"])
    return pieces, ""
