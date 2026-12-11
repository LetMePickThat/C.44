---
name: light-planner
description: "LIGHT planner 11 Dec 2026 (user): no-search plan, RF exact in the play; levers 1-5 pushed (ca8ef56), 6-7 coded uncommitted; mission_example warm 1.67 s (RULES 28 s); next commit (ask) then L4"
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
Measured 11 Dec: LIGHT cold 21.6 s, warm 1.67 s (RULES 75 / 28-32 s), verdict OK, cold = warm identical; levers 6-7 =
shared ConfirmStats memo + face_overlap geometry cache (bit-identical, all planners). Levers 1-5 pushed ca8ef56; the
commit of 6-7 was refused by the permission check: ask the user.

**How to apply:** next L4 (ablation vs EXACT / RULES, KKV play re-planning timing) then L5 N3, each with the user's
OK ([[ask-before-tests]]).
