# Mission plans: every plan of the mission computed beforehand

User, 11 December 2026: "remove the notion of base plan; on Calculate the tool finds every instant of the scenario
where a change of plan is needed and computes a plan of the chosen fineness at each; the plans are kept with the
mission; the Player's scheduler uses the precomputed plans at their instants. This simulates that in 2050 the ship
would have the computing power to run REFERENCE in real time; RULES STANDARD and RULES LIGHT are lighter
alternatives only."

## Decisions (user, 11 December 2026: points 1-7 accepted as proposed, point 6 changed)

1. **Instants of a new plan**, found on the scenario when the calculation starts (world side: the ship's navigation
   and the sky the scenario gives; never the threats' truth): the start of the scenario (t = 0); the ship has turned by
   `tool.loop.replan_attitude_deg` (2 deg) since the last instant, one per turn (at the end of the turn, below
   `replan_settle_dps`, or `replan_hold_max_s` after it was seen); a body moved by `tool.light.sky_reuse_deg` (0.5 deg)
   in the ship frame or changed its apparent size by `sky_reuse_dist_pct` (2 %); a body or a jammer enters or leaves a
   volume; at the latest every `tool.loop.replan_period_s` (60 s). Scanned every `tool.mission_plans.scan_step_s`.
   (Changed while coding, see below: the body trigger is `tool.mission_plans.sky_trigger_deg` 2 deg and
   `sky_trigger_dist_pct` 2 %, not the LIGHT sky reuse.)
2. **Cost** (one instant after the other; resumable instant by instant): TEST_MOON_RV_ATTACK ~11 instants (REFERENCE 1.5-3 h,
   RULES STANDARD 15-35 min, RULES LIGHT ~4 min); TEST_MOON_VELOCITY_FRAME ~300 instants (days / 5-15 h / 1.5-3 h).
3. **Storage**: the mission keeps the summary of each instant (key `mission_plans`, a derived section never part of
   the mission's signature: instant, why, verdict, face loads, computing time); the detailed plans go to files next to
   the work file (`<work file>.mission_plans/<type>_<signature>/t_<t>.pkl`, as the play's plan caches; since
   13 December 2026 the folder is `<kind>_<mission signature 16>_<stamp 8>`, the kind in lower case: `exact` for
   REFERENCE, `rules`, `light`; see the last section).
4. **Any edit of the mission or the scenario makes the set stale** (its signature); the instants whose inputs did not
   change are reused at the next calculation (their files kept), the others computed again.
   (Status 14 December 2026, as coded in `sim/mission_plans.compute`: the files are kept in a folder of the mission
   signature and parameter stamp, so a calculation takes again the instants already computed for the same signature
   and stamp (a resume), never those of a set made stale by an edit; since 13 December 2026 an instant whose plan
   inputs equal those of the last plan computed in the same calculation takes that plan again, `same_inputs`, settings
   `tool.display.plan_reuse`.)
5. **Delay of application**: a plan applies at its own instant (0 s: the 2050 assumption).
6. **Player without a current set of mission plans: it plays the mission with RULES LIGHT re-planning online**
   (the plan of the start computed at load, then the online re-planning of P6) **and says so on screen once the
   mission is loaded** (user: not a refusal).
7. **Interface**: Calculate offers "Mission plans: REFERENCE / RULES STANDARD / RULES LIGHT"; the single-instant
   calculations stay as an analysis tool (no longer the base of the play); the Profile timeline shows the instants
   computed and their verdict.

Boundary (accepted with the proposal): the precomputed plans cover what is known before the play (navigation, sky,
structure, the mission's volumes and parameters). What depends on the play (tracks, domain of interest, threats seen)
is handled online by the scheduler later, never by plans computed from the scenario's truth.

Since RT-6 (13 December 2026, `Realtime_pointing_model.md` section 12.2 point 9): the Player's default is the
real-time model (`tool.display.rt.player_model` = `realtime`); the mission plans are one of the choices of Tools >
Radar model, kept as an analysis tool.

## Steps

| Step | Content | State |
|---|---|---|
| MP-1 | instants of a new plan (`sim/mission_plans.instants`) | done 11 December 2026; TEST_MOON_RV_ATTACK: 10 instants (scan 124 s) |
| MP-2 | batch calculation, storage, resume (`sim/mission_plans.compute`, command line) | done 11 December 2026; TEST_MOON_RV_ATTACK RULES LIGHT 10 plans in 381 s, resume 0.03 s |
| MP-3 | play: precomputed plans at their instants; no set: RULES LIGHT online, said | done 11 December 2026 (`radar/loop/replan.PrecomputedPlans`, `sim/radar_run.prepare`); headless play of TEST_MOON_RV_ATTACK: 550 s in 243 s |
| MP-4 | interface: Calculate entries, calculation process, Player message | coded, not seen on screen; Profile marks to do |
| MP-5 | tests, documentation, progress | doing: test_loop / test_sim / test_rules / test_pointing passed (12 December 2026); N3 run since (12 and 13 December 2026), snapshots refrozen |

## Measured and changed while coding (11 December 2026)

- **Sky trigger 0.5 deg was too fine**: on TEST_MOON_RV_ATTACK it fired every 17 s (the Sun and the galaxy turn ~1.7 deg/min in the
  ship frame) and every second during the turn (the ship's own rotation moves every body): 33 instants. Changed
  (confirmed by the user, 11 December 2026): its own threshold `tool.mission_plans.sky_trigger_deg` = 2 deg (as the attitude rule), and no sky
  trigger while the ship turns faster than `replan_settle_dps` (the attitude rule's case). TEST_MOON_RV_ATTACK: 10 instants
  (t = 0, 60, 120, 180, 240 period; 257 attitude; 317, 377, 437, 497 period). The LIGHT sky reuse (0.5 deg, a
  computing shortcut, not a trigger) is unchanged.
- **The start of the play**: t = 0 (the first instant), the mission's instant (scenario link) no longer used by the
  play. No plan of base: the kept single-instant calculations are analysis only.
- **Storage**: the summary in the work file's section `mission_plans` (`{"sets": [one per type]}`), written by the
  mission preparation (and by the command line when the set is complete); plans in
  `<work file>.mission_plans/<type>_<signature>/t_<t>.pkl` (not in the repository; folder named
  `<kind>_<signature 16>_<stamp 8>` since 13 December 2026, file `t_<t, 10.3f>.pkl`, `sim/mission_plans.store_dir`).

## Parameter stamp and the set played (user, 13 December 2026)

- A set of mission plans is computed with the parameter values of radar_system.toml: its summary and each plan file
  keep their stamp (`params_stamp`, infra/params.values_stamp: every value the computations use). Its folder is
  `<kind>_<mission signature 16>_<stamp 8>`. A set whose stamp is not that of the parameter file now is neither played
  nor taken again by a new calculation; the mission preparation shows it "parameters changed"
  (`sim/mission_plans.state`: incomplete / stale / parameters changed / files missing / current).
- Found when the TEST_MOON_RV_ATTACK REFERENCE plans were asked after the alignment bias change: the store was keyed by the
  mission signature only, and the calculation took again in 0.04 s the files of 12 December. Those were set aside
  (`exact_af90c232b85fb46f_old_20261212`), the set computed again (75 min, 10 / 10), then stamped (the parameter file
  unchanged since before its start).
- The Suite's Mission step reads the mission plans the play reads (`current`), no longer the single calculation kept
  at t_nav: the plans hold every instant where the plan changes, whatever t_nav (user). Current: their type and worst
  verdict; a set not current: its state (WARN); none: the play re-plans online with RULES LIGHT (INFO).
- Status 14 December 2026: the Radar Suite was dropped by the user on 13 December 2026. The same reading is now done
  by `sim/document.playable` for the Radar Mission Player (refused only without a scenario or with a mission that
  does not read; a worst verdict other than OK asked, play anyway?; no current set: `NO PLANS`, played with RULES LIGHT
  online and said) and by the Mission plans box of the mission preparation (`ui/common/prep_tab.py`: each set's
  state and the one the Player plays). The user can choose the set played (`sim/mission_plans.set_played`, 13 December
  2026); `current` returns that set when it is valid, else the newest valid set.
