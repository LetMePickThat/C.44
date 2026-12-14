---
name: light-planner
description: "LIGHT planner 11 Dec 2026 (user): no-search plan, RF exact in the play; v2 ablation median x1.00; RV play re-plans 64-135 s, Ku track-update budget is the cost; version lock removed; committed e13667a / 7a3c62e (11 Dec)"
metadata:
  type: project
---

User, 11 Dec 2026: a radar scheduler cheaper than EXACT and RULES; scenarios played exact at the RF level (engine /
oracle per look unchanged) on a lightened plan. Spec: app/Documentation/radar/Rule_planner_specification.md section 8
(8.1-8.19), progress tasks LP-0..LP-5 (answers SK-C; LP-2..LP-4 doing, LP-5 todo in MVP_progress.toml).

Decisions (all as proposed): 1) < 1 s per plan on mission_example, < 5 s heaviest; 2) +/-10 % energy / time per face
vs exact, OK -> NOK flagged; 3) closed form first; 4) Calculate kind LIGHT, default of in-play re-planning
(tool.loop.replan_planner), RULES stays the preparation default.

State: levers 1-7 pushed (ca8ef56, 0f379b3); LIGHT v2 (4 pulse ratios, spacings 1.4/2.0/1.3) coded after the v1
ablation failed decision 2; v2 ablation median x1.00, 30/41 within 10 %, no OK->NOK but target_library. mission_example
warm 1.67 s. TEST_MOON_RV_ATTACK play: re-plans 64-135 s, of which the Ku track-update budget (~34 s warm) dominates; search
plans < 1 s. User 11 Dec: version lock of the play removed (radar/loop/plan.rebuild plays a differing rebuilt plan,
"differs" key). A LIGHT plan was added to TEST_MOON_RV_ATTACK's kept calculations by Claude (user "fais tout"); backup in scratchpad.

Not the shelved catalogue redesign ([[radar-control-redesign]]).

Track budget (user 11 Dec "a, c, et b si nécessaire"): c done (exact caches of the Ku clutter gain and kappa, RV
warm 10 s); a done with thresholds 0.5 deg / 2 % / 300 s, whole sky never fires on RV (ship holds the Moon, Sun
turns 1.7 deg/min) so also per body: RV re-plans 19-22 s (65 before), plan identical; b (Ku catalogue) values to ask.
Attitude trigger (user 11 Dec "appliquer"): one re-plan per turn, settle 0.5 deg/s, hold max 30 s (D); RV 16 -> 11.

Names shown (user 11 Dec, option 1: display only, identifiers EXACT/RULES/LIGHT kept in code and files): REFERENCE,
RULES STANDARD, RULES LIGHT; use these words with the user. ESTIMATE kept as is for now (replacing it by RULES LIGHT
considered, deferred; ESTIMATE is NOT ~1 s: 0.2 s per instant bare, 80-140 s with relief on TEST_MOON_BASIC).

11 Dec late (pushed e13667a, 7a3c62e): Calculate menu no longer launches; Cancel = confirm then kill the
calculation process (ui/common/calc_process.py); Delete button for kept calcs (no Delete stale); signature without
planner, types kept side by side. Open: lever b values, settle 0.5 deg/s / hold 30 s to confirm, N3, user's
on-screen check (Calculate, Cancel, Delete, Player with RULES LIGHT).

**Why:** RULES costs 24-451 s per plan; real-time re-planning needs seconds.
**How to apply:** next = frame lever b with the user (Ku track budget ~13-19 s still first); the v2 / lock work is committed (e13667a, 7a3c62e); tests only with OK
([[ask-before-tests]]).
