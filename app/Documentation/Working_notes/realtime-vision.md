---
name: realtime-vision
description: "Target product (user 7 Dec 2026): real-time radar play of a test scenario in RMP, up to x100, truth on/off vs CMS view; prep may take 1-2 h; +/-10 % vs exact; fork planned"
metadata:
  node_type: memory
  type: project
  originSessionId: c223f33f-7df3-4235-9c26-13651de99931
  modified: 2026-12-07T18:43:07.939Z
---

User decisions, 7 Dec 2026 (after the N3 on the main PC, discussion "exact calc = one instant, too costly to project in time"):
- Goal of the game loop: the player configures the ship for a campaign mission. 1) scenario editor: reference scenario from the briefing; 2) RMP, scenario loaded: radar configuration; 3) TEST the configuration on the scenario: detection moments, automatic radar characterisation + behavioural characterisation (CMS), resource consumption, etc.
- Test view: truth can be shown (real situation) or hidden -> pure radar view = what the ship's CMS *understands* of truth (see [[radar-no-identity]]).
- Speed: real time wished, acceleration up to x100 if possible.
- Preparation (building the configuration): no limit, 1-2 h acceptable.
- Real-time model vs exact calculation: +/-10 % acceptable (exact stays the reference on witness instants).

Decided 7 Dec 2026 (user): RMPv2 = a NEW TOOL in the V6 repo with a SHARED CORE (radar/, sim/, radar/loop/ reused, not copied); RMP kept untouched as the reference (git tag before the work); a real-time need that rewrites part of the core is added beside the old code, never replacing RMP's exact path. Pace not held -> the tool SLOWS DOWN and shows it (fidelity kept). Whole PC incl. GPU available during Pmiss (UE5 not loaded then). Test play writes a LOG.

Architecture proposed (framing to do): two stages -- offline preparation (waveform library per volume / freq / angle, range-detection tables, clutter maps, reference plan) + online play (fast resource manager with the existing P0-P4 / shedding / just-need rules, per-look table lookups compiled, oracle, online tracking). Overlap: 6.4-2..6.4-6 (Radar_in_the_loop_specification.md, framed 6 Dec as a deferred run, real-time 'later') are the engine pieces RMPv2 needs (see [[live-architecture]] for the RS precedent). Order of magnitude: x100 = 1e5-1e6 looks/s -> ~1 us per look.

**Why:** the exact calc (~28 min / instant on TEST_MOON_RV_ATTACK) and the fast estimate (5-9 min / instant near a body) cannot follow time; see [[performance-risks]].
**How to apply:** frame the fork from these values; still ask the remaining variables ([[ask-for-every-variable]]) before coding.

Order changed (user 9 Dec 2026): a MINIMAL R5 (clock, Truth / radar view, raw detections on TEST_MOON_RV_ATTACK, fixed plan) comes right after R1 (R1 g numba, R1 h), before R2-R4, then grows with each step (spec tracker row R5-min).

State 14 Dec 2026 (app/Documentation/project/MVP_progress.toml): R0, R1 a-f, R1 g, R1h-a..c and R5m-a..f, R5m-h done
(R5m-g, the user's on-screen MVP check, todo); real-time pointing RT-1..RT-6b done (the live model is the Player's
default, app/Documentation/radar/Realtime_pointing_model.md), RT-7 (live model against exact slices) next, RT-8 and
R2-R6 todo.
