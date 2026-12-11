---
name: light-planner
description: "LIGHT planner 11 Dec 2026 (user): no-search plan in ~1 s, RF exact in the play; L0 measured, levers 1-5 + L3 CODED, uncommitted, not run; next: first LIGHT timing (ask OK)"
metadata:
  type: project
---

User, 11 Dec 2026: a radar scheduler cheaper than EXACT and RULES; scenarios played exact at the RF level (engine /
oracle per look unchanged) on a lightened plan. Framed in app/Documentation/Rule_planner_specification.md section 8,
progress tasks LP-0..LP-5 (answers SK-C).

Decisions (all as proposed): 1) < 1 s per plan on mission_example, < 5 s heaviest; 2) +/-10 % energy / time per face
vs exact, OK -> NOK flagged; 3) waveform in closed form first, precomputed table only if the cost is missed;
4) third kind LIGHT in Calculate, default of the in-play re-planning, RULES stays default of the preparation.

Not the shelved catalogue redesign ([[radar-control-redesign]]): do not pull that catalogue in without asking.

L0 (11 Dec): searches are not the cost (RULES minimal 32.6 s vs 29.3 s); levers 1-5 accepted and coded (spec 8.6-8.7):
exact Pd-curve store on disk, constructed catalogue 128 candidates, margin reuse 1 correction / no bisection, Ku budget
once per plan, lattice cache; Calculate kind LIGHT, tool.loop.replan_planner = LIGHT. Levers 1 and 5 touch EXACT /
RULES too (bit-identical by construction, to confirm by the N3).

**Why:** RULES still costs 24-451 s per plan (~200 s per re-plan on KKV test): no real-time re-planning.
**How to apply:** next = `python tools/rule_planner/profile_exact.py tests/missions/mission_example.json 70 --light`
with the user's OK ([[ask-before-tests]]), then commit, then L4 ablation, L5 N3.
