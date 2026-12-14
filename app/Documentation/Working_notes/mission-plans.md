---
name: mission-plans
description: User 11 Dec 2026 - no base plan; every plan of the mission precomputed at the scenario's change instants (REFERENCE / RULES STANDARD / RULES LIGHT) and played at its instant; no plans -> RULES LIGHT online, said on screen
metadata:
  type: project
---
Decided by the user on 11 December 2026 (Documentation/radar/Mission_plans_specification.md): the plan of base is removed.
Calculate > Mission plans finds every instant of the scenario where the plan must change (start, end of each turn,
a body moved 2 deg, a body / jammer in or out of a volume, at the latest 60 s) and computes a plan of the chosen
type at each; the Player swaps them at their instants (0 s delay: "in 2050 the ship runs REFERENCE in real time";
RULES STANDARD and RULES LIGHT are lighter stand-ins only). Without a current set the Player does NOT refuse: it
plays RULES LIGHT online and says so once loaded.

**Why:** a single base plan cannot be representative of a whole mission; precomputing all plans simulates a future
real-time planner.

**How to apply:** the sky trigger is 2 deg (user chose it over 0.5). Plans and their scans / look tables live in
`<work file>.mission_plans/` (not in git); the summary in the work file's `mission_plans` section. Play-dependent
adjustments (tracks, threats) stay online later, never computed from truth. State 11 Dec: MP-1..3 done, MP-4
(Profile marks) and N3 open. State 14 Dec (MVP_progress.toml): MP-1..3, MP-6..8 and MP-stamp done, MP-4 and MP-5
doing. Since RT-6 (14 Dec) the Player's default is the real-time model (tool.display.rt.player_model = realtime); mission plans
are played when chosen in Tools > Radar model (Mission plans), RULES LIGHT online when no current set. See [[light-planner]], [[radar-no-identity]].
