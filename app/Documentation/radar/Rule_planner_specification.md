# Rule-based planner: specification and step tracker

Opened on 10 December 2026 (the user, after the question / answer pass on the RF model). Status of each step: this
file and `MVP_progress.toml` (phase `RP`).

## 1. Why

- The **exact optimiser** (`radar/plan/optimizer.py` with `radar/plan/margin.py`, the relief of `radar/plan/redundancy.py`) seeks a
  perfect optimisation of the instant under the model's hypotheses: frequency grids, the whole waveform catalogue per
  scan bin, every beam spacing at every frequency, receive weightings, Pfa candidates, multibeam variants, the margin
  reuse solver, the relief's second pass. Minutes per instant (8 to 52 min on the test missions), 25 to 45 hours for a
  time profile. No radar plans this way and it is not tenable in real time.
- The **fast estimate** (`radar/estimate/cost_estimate.py`, `cost_table.json`, `cost_profile.py`) is RF for the energy and the
  reach (same equations, simplified choices) but **mimics** the exact for the S time (a lower bound raw, up to x27 per
  cell; the recalibration ratio of `radar/estimate/calibration.py` carries it), and that ratio, measured at the exact's instant,
  is applied at any attitude without measurement.
- The split "exact / estimate" of the mission preparation only exists because the exact is too heavy.

Decision (the user, 10 December 2026): **a rule-based planner**, one physical model for the mission preparation (live)
and for the mission play (re-planning, M15 of `RMPv2_specification.md`); the exact kept as an **offline benchmark**:
its gap to the rules is a performance result, never a target to fit.

## 2. Layers (the user's answers, 10 December 2026)

| Layer | Content | Fate |
|---|---|---|
| A. Physics | look budget, Pd / Pfa, sky T_sys, surface clutter, eclipse, scan loss, antenna patterns | **kept, closed at V6.55.1** (the user: "the RF part proper is OK"); reorganised into an agnostic core (hardware x waveform x target class) and live environment corrections (sky, masking, clutter, jamming) read from generic tables |
| B. Management rules | priorities P0-P4, shedding P5 then P4, just need, relief of the volumes, revisits and deadlines, common S / Ku slots, recharge pauses, calibration phases | **kept** |
| C. Combinatorial searches | frequency grids, waveform catalogue per bin, multibeam variants, beam spacing options, receive weightings, Pfa candidates, D8 ranking, margin reuse solver, relief second pass, saturation | **replaced by rules**, except a search that gains much and costs almost nothing; **a reallocation of the unused resources is kept** (PRIO_TRACK / PRIO_SEARCH / NO_REALLOC) |

Further answers: no doctrine of search modes (fixed modes per range class to be tested, the operator keeping free
volumes, ranges and RR, which weighs on the waveforms able to meet the need); the method (ablation against the exact)
left to Claude; re-planning time: the lowest possible, measured at every step.

## 3. Inputs, outputs

- Inputs: the mission as the operator defines it (volumes, ranges, revisits, targets, priorities, reallocation mode) and
  the geometry of the instant given by the simulator (sky, bodies, jammers in the ship frame; the radar never computes
  where a body is).
- Output: a plan **in the format of the exact's result**, so that the GUI, the verdicts, the real-time engine and the
  Radar Mission Player use it unchanged and the comparison with the exact is field by field.

## 4. Decisions of the framing (the user, 10 December 2026, all as proposed)

| # | Variable | Decision |
|---|---|---|
| 1 | output format | the exact's result format |
| 2 | role of the exact | offline benchmark, run on demand ("compare with the exact"), the gap shown as a performance result |
| 3 | missions of the ablation | the 10 frozen reference cases, TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME |
| 4 | acceptance | no threshold imposed: the gap reported, the user decides per dimension; a verdict OK -> NOK flagged red. As coded (14 December 2026): `tools/rule_planner/summary.py` reports the spread of the ratios and flags OK -> NOK (`!!`), no gate in the code; the +/-10 % of LIGHT (8.3 #2) is the target its ablation is measured against, not a gate |
| 5 | RF physics | declared closed at V6.55.1, no code change |
| 6 | version of the planner | V6.60.0 at the end of P4, then raised per step. **Dropped (user, 14 December 2026):** the planner changed no RF value; MODEL_VERSION stays V6.57.1 until the RF model changes |
| 7 | follow-up | this file; phase `RP` of the progress page |
| 8 | P6 (re-planning in the play) | right after P5, before the rest of V7; the x100 pace of the player stays in V7 |

## 5. Steps

| Step | Content | State |
|---|---|---|
| P0 | Inventory: every decision of the exact chain (optimiser, margin, relief, saturation) classified A / B / C; the exact's real choices read on the reference missions (frequencies, spacings, weightings, multibeam modes, PRF regimes, pulses) to ground the rules | **done** 10 December 2026 (section 6) |
| P1 | Environment corrections tabulated: sky rise as a function of (beam-to-body distance, apparent radius) per band, surface clutter, jamming; accuracy against the full model | **done as measured** 10 December 2026: the environment corrections are not where the time goes; the Ku budget's centres were (section 7.1); no table built |
| P2 | Constructive waveform: PRI from the range and the closing speed, bandwidth from the resolution, the longest pulse allowed, N by inverting the cumulative criterion per scan bin, frequency by default moved only for an exclusion or a jammer; spacing, weighting, multibeam by rule | **done** (first version, values D; section 7.2) |
| P3 | Allocation: rules B kept; reallocation PRIO_TRACK / PRIO_SEARCH / NONE by greedy filling (each volume at its just need, the rest by priority up to its revisit floor or the first saturated resource) | **done** (`allocation.solve_greedy`, section 7.2) |
| P4 | In the mission preparation: the planner replaces the fast estimate and the recalibration in the live display; the exact on demand as a comparison | **done** (section 7.3; the live preview stays the estimate) |
| P5 | Ablation against the exact: per dimension, the loss (energy, S / Ku time per face, range, verdict) and the computing time; the variant "fixed modes per range class" tested; the user decides per dimension | **doing**: first full pass done, the 5 cases with a relief re-run on V6.55.2 (section 7.5) |
| P6 | Re-planning in the mission play (correction M15 of the fixed plan A2) | **coded** (section 7.4); headless trial on TEST_MOON_RV_ATTACK done 10 December 2026 (8 re-plans in 550 s of scenario, ~200 s each: not real time; RULES LIGHT re-planning since, section 8) |
| P7 | Clean-up and closure: the cost table, the recalibration and the SINC tolerances without object removed; N3 (the user's OK), refreeze, documentation | todo |

## 6. P0 inventory (10 December 2026)

### 6.1 Decisions of the exact chain, by layer

| Decision | Where | Layer |
|---|---|---|
| look budget, Pd / Pfa, detector, fluctuation, straddles, scan loss, patterns, sky T_sys, surface clutter, eclipse, jamming | `radar_model`, `antenna`, `sky`, `environment`, `optimizer._environment / _sky_and_env / _surface_columns` | A |
| priorities P0-P4, shedding, just need, revisits / deadlines, common S / Ku slots, recharge pauses, calibration phases, relief rule (need met), power tiers | `scheduler`, `allocation`, `redundancy.need_met`, `margin` (rules), `tracking` (brackets) | B |
| centre frequency: coarse grid (3 centres) then fine around the best; 18-19 when the spectrum has exclusions | `optimizer.coarse_centres / fine_centres / quiet_centres` | C |
| waveform catalogue per scan bin (pulse, pulses, PRI, bandwidth, integration, stagger, agility, Doppler windows), pruned by dominance, up to `max_wf_per_sector` groups | `candidate_waveforms`, `_range_matrix`, `_plan_waveforms` | C |
| beam spacing 1.3-2.0 HPBW, every option at every frequency | `_best_plan`, `_freq_ranges` | C |
| receive weighting options | `rx_sll_db` options | C |
| Pfa candidates by factors of 2 of the positions | `candidate_pfas` | C |
| multibeam variants (superposition, partition 2 / 4, TDM) | `tx_variants` | C |
| ranking of a short volume (D8 band) | `_best_plan` | C |
| global passes (`global_opt`, 3 passes), confirmation re-plans (up to 4), relief second pass | `optimizer._run` | C |
| margin reuse solver (scale per volume under every constraint), saturation sweep | `margin._solve / _back_off`, `margin.saturation` | C (the reallocation itself is kept as a rule, P3) |

### 6.2 The exact's real choices (45 volumes: 9 reference missions V6.55.1, TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME)

Tool: `tools/rule_planner/p0_choices.py` (read only), results `tools/rule_planner/results/p0_choices.json`.

- **Frequency**: 3 centres evaluated in 41 volumes (18-19 with spectrum exclusions); chosen 2.695 GHz (21), 2.77
  (11), 2.845 (10), others 3. The flight table's alternatives (another frequency with its own best spacing) cost
  x1.01-x1.10 the energy in most volumes, x1.2-x3.7 in some (there the spacing / multibeam differ too: P5 separates
  the dimensions).
- **Beam spacing**: every option used: 1.3 (5), 1.4 (10), 1.5 (5), 1.6-1.9 (8), 2.0 (17). 2.0 (the widest) for strong
  targets, short ranges, partition beams; 1.3-1.5 for weak or far targets (energy-limited).
- **Receive weighting**: -25 dB in 44 volumes, -30 dB once (a volume with the Earth in it).
- **Multibeam**: single beam in 97 waveforms, partition x4 in 8, x2 in 2 (short ranges, strong targets, many
  positions: time-limited volumes).
- **Pulse and pulses**: one pulse (N = 1, PRI 1 ms nominal) whenever the energy fits in one pulse; the pulse grows with
  the scan bin (the scan loss paid in energy). Several pulses when the pulse reaches the buffer limit (1999.8 us, 10
  waveforms) or for fast / weak / fluctuating targets (25 km/s RV class: pulse 100-400 us, N 4-32).
- **PRI of a multi-pulse look: always low PRF, unambiguous over the requested range**: PRI = 2 R_unamb / c + pulse,
  R_unamb 1.01-1.10 R (e.g. 500 km -> 530 km, 3.536 ms; 3000 km -> 3300 km, 22.0 ms; 21000 km -> 21300 km, 142 ms). No
  medium or high PRF chosen in any volume.
- **Integration**: coherent for N = 1 and for most N > 1 (24), noncoherent for 15 (long ranges, sky-limited, fluctuating).

### 6.3 What it suggests for the rules (to frame with the user in P2)

1. PRI: a closed form (low PRF unambiguous over the range), no search.
2. Pulse then pulses: the energy needed per position (inverse of the cumulative criterion) at the bin's scan loss,
   in one pulse up to the buffer limit, else N pulses; the cases of N > 1 below the limit (fast, weak, fluctuating
   targets) to explain from the criterion (looks per approach, fluctuation) before writing the rule.
3. Receive weighting: -25 dB, -30 dB when a hot body lies in the volume.
4. Frequency: few volumes gain more than 10 % from the search; a default centre per band, moved for an exclusion or a
   jammer, to be measured in P5.
5. Spacing and multibeam: the real lever (x1.2-x3.7 in some volumes): a rule from the volume's state (energy-limited ->
   narrow spacing, single beam; time-limited -> wide spacing, partition), to be measured in P5.

## 7. Work log (autonomous, user 10 December 2026: "advance alone up to the end of P6, small saved tasks, c, p often")

### 7.1 Where the exact's time goes (P1, measurement first)

`tools/rule_planner/profile_exact.py` (cProfile, sequential), mission_example, exact V6.55.1: **169 s**.
- the allocation's linear programmes (`allocation._fill` / `_lp`, HiGHS): about 140 s of the main process over the
  assemblies (progressive filling = one programme per level step and per demand probed);
- the sector plans (`_best_plan`: 11 frequency x spacing evaluations per volume, each `_freq_ranges` ~0.4 s): ~110 s
  of CPU in the workers;
- the Ku budget of the tracking, recomputed at every assembly over 3 Ku centres per volume: ~30 s in the workers;
- the sky, the surfaces and the jamming are absent from this mission: the environment corrections are not where the
  time goes on it.

mission_environment (Earth in a volume, a self-protection jammer, a jammed volume), **rule-based** plan: 418 s.
- 295 s in the five assemblies, nearly all of it the Ku budget of the tracking: an encumbered Ku spectrum gave **19 Ku
  centres per volume and per assembly** (coarse grid), each a full budget (2.4-7.1 s per volume per centre);
- the sector plans 117 s (the S frequency choice 24 s); the sky and environment summaries 4 s, the surface clutter of
  the Ku budget below 0.1 s per volume.

Rule (P1, kept): in an encumbered Ku spectrum the rules evaluate the quiet centres and the middle of each free fragment
(`tracking.ku_centres`), not the coarse grid: **418 s -> 175 s**, every volume within 0.5 % of the previous choice but
E_EARTH (Ku 2.660 GHz instead of 2.670), same verdict. **No environment table built**: the sky rise, clutter and
jamming cost seconds per plan; tabulating them is left for the sub-second live preview (after the MVP).

### 7.2 The rules coded (P2, P3 first cut)

- Switch: mission global `planner` = `RULES` (`radar/estimate/rules.py`, `rules.plan(mission)`); every sector marked `_rules`
  (the plans may run in worker processes), a context flag for the allocation; the exact's path untouched otherwise.
- P2 (as it stands after the ablation, section 7.5):
  - S frequency: one centre (rank `freq_centre_rank` among the quiet centres) at the first spacing; **every quiet
    centre** when the volume is short by structure (D8), a body blinds it, the sky rises more than `hot_sky_rise_db`
    (1 dB) or the target decorrelates with frequency (an agile train possible: near a band edge the excursion does not
    fit, synthetic_mix KV x1.50 at the lowest centre); an encumbered spectrum: its coarse centres.
  - Ku frequency: one centre in a quiet spectrum; in an encumbered one the quiet centres and the middle of each free
    fragment (P1).
  - Spacing: the frequency chosen at 1.4 HPBW, then `spacings_hpbw` = 1.4, 2.0, 1.7, 1.3 at that frequency (the first
    rule, "narrower when energy-limited", missed 29 % on mission_example S01: replaced by this sweep; 1.3 added for
    VEILLE_KV).
  - Catalogue: every bandwidth meeting the resolution (`narrowest_bandwidth` = false: the narrowest alone left
    sky_demo EARTH at 895 km instead of 2010), TX modes single + partition (superposition and TDM dropped: never
    chosen, no gain measured); the per-bin choice of pulse / pulses / PRI stays the exact's inversion of the
    criterion over that catalogue.
  - Global loop: couplings kept, mission-level choice dropped, 2 passes at most; up to 4 re-plannings of a degraded
    volume (`confirm_replans`, 1 left 7 verdicts of target_library OK -> NOK).
- P3: `allocation.solve_greedy`: each share on its cheapest face, the tiers in order, a common level per tier
  rising until the first resource reaches the ceiling (max-min in closed form for fixed faces), the spare to the
  revisits the same way (test: the greedy levels equal the LP's when no share moves). The margin reuse (PRIO_SEARCH,
  PRIO_TRACK) was already a greedy water-filling (`radar/plan/margin._fill`): kept.
- mission_example: 169 s -> **40 s**; energy and time per volume within 0-2 % of the exact, ranges >= asked, verdict
  OK -> OK.

### 7.3 The planner in the mission preparation (P4)

- "Calculate" offers three kinds: **rule-based plan** (the default), **exact (benchmark)**, along the flight plan
  (profile, unchanged). The kind sets the mission's `global.planner` on the frozen copy computed (`RULES` / `EXACT`);
  the progress window, the Results badge (RULE-BASED PLAN, teal / EXACT, green) and the kept selector ("rules" /
  "exact") say which planner made a result. A rule-based result carries `planner: {kind: RULES}` (an exact's result
  is unchanged: no key) and its computing time under `_planner_wall_s` (left out of the plan identity of the radar
  in the loop, so a kept rule-based plan is rebuilt identically by `radar/loop/plan.rebuild`).
- The kept calculation, the radar in the loop and the Radar Mission Player take a rule-based result as they take an
  exact one (same format): the play of a mission no longer waits for hours of exact calculation.
- The fast estimate stays the instant preview under the view (milliseconds, every edit); its recalibration is now
  measured on whatever plan the operator computed (rules by default). Replacing the live preview itself by the
  rules needs the plan under a second: not reached (section 7.5), left for after the MVP.
- Status (14 December 2026): Calculate now also offers RULES LIGHT (section 8) and the mission plans (RULES LIGHT /
  RULES STANDARD / REFERENCE at the scenario's change instants, `Mission_plans_specification.md`); RULES STANDARD stays
  the default kind. The play no longer rebuilds a kept calculation of t_nav (no plan of base, user 11 December 2026):
  `sim/radar_run.prepare` starts on the current mission plans, else on a RULES LIGHT plan of t = 0 computed and cached
  (`radar/loop/plan.cache_path(..., "LIGHT")`); `radar/loop/plan.rebuild` is now used by the tests only.

### 7.4 Re-planning in the mission play (P6, correction M15 of the plan fixed at t_nav)

- `radar/loop/replan.py`: the instants t_nav + k x period (k any integer but 0, `tool.loop.replan_period_s`, 0 = off),
  the mission at each instant **given by the world** (`sim/radar_run.mission_at_fn`: the scenario's navigation and
  sky at t, `truth/engine.mission_at`; the radar never computes where a body is), planned by the rules
  (`keep_plans`), the engine swapped (`swap_engine`): a new engine on the new plan brought to the instant like a
  restart (M8), its look ids following the old one's (unique over the run).
- Headless: `python -m sim.radar_run <work file> --replan <s>` (the journal's meta lists every re-planning: instant,
  wall time, volumes planned).
- Radar Mission Player: `BackgroundReplanner` computes the next instant's plan **ahead**, in a process of its own
  (the display and the engine keep the interpreter); the swap happens when the play reaches the instant and the plan
  is ready, else at the instant reached (the delay logged and shown in orange); a seek drops the plan in progress.
  The info box says "plan of t = ... s (... s to plan[, ... s late])".
- Not carried over a swap (MVP): the scheduler's state (the new plan starts its scans at the instant), the drift
  meter's reference (still the plan of t_nav); confirmation and tracking stay out of the loop (M9).
- Status (14 December 2026): the re-planning by the rules is now one of three models of the play
  (`tool.display.rt.player_model`, headless `python -m sim.radar_run <work file> --model realtime|plans|light`):
  `light_online` (`Replanner` / `BackgroundReplanner` with `tool.loop.replan_planner`, LIGHT), `mission_plans`
  (`replan.PrecomputedPlans`, the precomputed plans at their instants; none current: RULES LIGHT online) and `realtime`
  (`replan.RealTimePlans`, RT-6 of `Realtime_pointing_model.md`, no swap), the Player's default. Without mission
  plans the online grid starts at t = 0 (the plan of t = 0 replaces the kept t_nav plan).

### 7.5 Ablation against the exact (P5)

Tool: `tools/rule_planner/ablation.py <variant> [--set JSON] [--only cases]` (results `tools/rule_planner/results/
ablation_<variant>.md / .json`, summary `summary.py`); the exact's computing time `time_exact.py`. Cases: the 8
reference missions of V6.55.1 that have a mission file in `tests/missions/` (of the 9 frozen missions,
mission_example_csv has none) and the work files TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME against their kept
exact: 10 cases.

| Variant | What changed | Result |
|---|---|---|
| baseline | first rules | energy median x1.011, 90 % x1.248, worst x2.31; 7 verdicts OK -> NOK (target_library); sky_demo EARTH 895 km (exact 2010) |
| v2 | spacing 1.3 added, 4 re-plannings | target_library fixed (F1 / F3 energy better than the exact); VEILLE_KV 445 km (exact 446) |
| v3 | every quiet centre for a volume short by structure | EARTH 1143 km |
| v4 | every bandwidth meeting the resolution | EARTH 2013 km (exact 2010): the cause was the catalogue's bandwidth |
| v5 | superposition back | no gain: dropped |
| final | all of the above + hot sky + agile target + Ku fragments | below |

**final** (10 cases, 1644 s for all the rule-based plans; first pass, before V6.55.2):
- energy and S time per volume, rules / exact: median x1.00; 46 of 51 volumes within +/-3 %; better: T_SHIP x0.85,
  T_DECOY x0.89 (both kept their range), T_RV_RETRO / T_DEBRIS x0.97; worse: **E_EARTH x1.23** (spacing 1.7: the
  exact's 1.9 is not swept), **VEILLE_KV x1.12** (2.845 GHz / 1.4 instead of 2.770 / 1.3: the frequency chosen at the
  first spacing), TEST_MOON_VELOCITY_FRAME S02 x1.11, TEST_MOON_VELOCITY_FRAME S03 x8.34 (a relieved volume in the
  exact; re-run on V6.55.2);
- verdicts: **no OK -> NOK**; target_library better in 3 (F1, F3 energy, T_RV no longer shed at the peak);
- ranges at the worst scan: all >= the request where the exact's are, T_DECOY 372 km (exact 383, both short of 800 by
  structure);
- rule-based computing time: 24 s (veille500) to 451 s (target_library), 51 s on mission_example (exact 169 s); the
  exact's time on every case: `time_exact.py`, running. Status (14 December 2026): its progress file stops at case 7
  of 8 (mission_target_library) and no result of it is in the repository; the result files of the "final" variant
  (`ablation_final.md / .json`) are not in it either (only `ablation_final.progress.txt`): the figures above are this
  file's record.

Re-run on V6.55.2 (the relief's false alarms change the exact): mission_example, mission_frames,
mission_redundancy_demo, TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME (the other five have no relief: their results stand).

Variant **fixed modes per range class** (`--set '{"fixed_modes": true}'`: one spacing per class, below 1000 km 2.0,
1000-5000 km 1.4, beyond 1.4): run on the 8 missions; results to read. Status (14 December 2026): the run ended (8
cases in 1134 s, `ablation_fixedmodes.progress.txt`) but its `ablation_fixedmodes.md / .json` are not in the
repository: never read, to run again if needed (LIGHT v1 used these spacings, section 8.10, then replaced them, 8.11).

### 7.6 False alarms of a relief (V6.55.2, user 10 December 2026)

Seen by the user in the play: false alarms in S01, none in S02 relieved by S01. The plan's budget counted the relieving
volume's range cells out to its own range only, and the engines drew a false alarm's range up to the pointing's own
volume range. Now (`tracking.sector_budget`, `radar.loop.outcome.listen_weights`, both engines): a relieving volume's
positions in the relief cells test the cells out to the relieved range (more false alarms, more Ku confirmation), their
share of the (volume, face)'s false alarms follows their range extent, drawn out to that range. Test
`tests/test_rules.py::test_relief_false_alarms`. The exact changes where there is a relief: V6.55.2, N3 and refreeze.

The user's remark that follows (to frame after P6): a volume could offer a farther watch wherever its waveforms meet
another class's need (`redundancy.need_met` over its whole extent), at the cost of the false alarms of the cells added,
the eclipse of a longer reception and the processing.

## 8. Light planner LIGHT (user, 11 December 2026)

Asked by the user: a radar scheduler cheaper than EXACT and RULES, so that scenarios are played **exact at the RF
level** (every look of the play still judged by the full physics of layer A, engine and oracle unchanged) on a plan
whose **planning part is lightened**. It answers the gap SK-C ("planning fast enough") of
`Radar_skeleton_gap_analysis.md`.

### 8.1 Purpose, inputs, outputs

- Inputs: the same as RULES (section 3): the operator's mission (volumes, ranges, revisits, targets, priorities,
  reallocation mode) and the geometry of the instant from the simulator.
- Output: a plan in the exact's result format (`planner: {kind: LIGHT}`), so that the GUI, the verdicts, the engines and
  the player take it unchanged.
- EXACT and RULES untouched; LIGHT's gap to them reported as a performance result.

### 8.2 What LIGHT removes from RULES (no search at all)

1. Waveform constructed, not evaluated: one frequency (the default centre, moved only for an exclusion or a jammer),
   one spacing per range class (the `fixed_modes` variant), bandwidth / PRI / pulse by rule, N per scan bin by one
   inversion of the criterion per bin (no sweep of the catalogue).
2. Ku tracking budget: one centre, computed once per volume (not at every assembly).
3. Allocation: greedy filling in one pass, no re-planning of degraded volumes; margin reuse greedy (kept).
4. The plan's announced performance (range at the worst scan, Pd) by layer A on the chosen waveform only.

### 8.3 Decisions (user, 11 December 2026, all as proposed)

| # | Variable | Decision |
|---|---|---|
| 1 | cost per plan | < 1 s on mission_example, < 5 s on the heaviest case |
| 2 | loss accepted vs the exact | +/-10 % on energy and time per face; any verdict OK -> NOK flagged. The target of the LIGHT ablation (8.10, 8.11), not a gate: no code rejects a plan outside it (decision 4 of section 4 applies) |
| 3 | waveform | closed form at plan time first (no offline preparation); a precomputed table (band x range class x target class) only if the cost target is missed |
| 4 | use | a third kind "LIGHT" in Calculate; the default of the re-planning in the play (`radar/loop/replan.py`); RULES stays the default of the mission preparation. Status (14 December 2026): LIGHT is still `tool.loop.replan_planner` and the online fall-back without mission plans; the Player's default model is now the real-time model (RT-6, `tool.display.rt.player_model = "realtime"`), see the status note of section 7.4 |

### 8.4 Steps

| Step | Content | State |
|---|---|---|
| L0 | Measurement: RULES with every search at its minimum (fixed_modes, 1 global pass, 0 re-planning) on mission_example under the profiler: what is left | **done** 11 December 2026 (8.5) |
| L1 | Waveform constructed (8.2 point 1) | **coded** 11 December 2026 (8.7) |
| L2 | Ku budget once per volume, one-pass allocation (8.2 points 2-3) | **coded** 11 December 2026 (8.7) |
| L3 | Switch LIGHT, Calculate kind, default of the re-planning in the play | **coded** 11 December 2026 (8.7) |
| L4 | Ablation against EXACT and RULES (10 cases, TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME) + cost per plan | **doing**: v1 and v2 run 11 December 2026 (8.10, 8.11) |
| L5 | Tests, N3 (user's OK), refreeze, documentation | todo |

### 8.5 L0 result (11 December 2026)

`RADAR_RULES_SET='{"fixed_modes": true, "global_passes": 1, "confirm_replans": 0}' python tools/rule_planner/profile_exact.py
tests/missions/mission_example.json 70 --rules` (warm caches; the first run, 65.8 s, rebuilt the caches moved with the
radar/ sub-packages), `tools/rule_planner/results/profile_mission_example_rules_min.txt`: wall 55.7 s under cProfile,
`optimizer.run` 32.6 s (full RULES 10 December: 29.3 s). **Removing the remaining searches gains nothing: the cost is
no longer in the searches but in the evaluation of each waveform.** Cumulative (nested) times:

| Where | s | What |
|---|---|---|
| sector plans `_best_plan` | 23.7 | 18 `_freq_ranges`, 22 509 `solve_look` (one per scan position and candidate) |
| of which Pd curves `detection._pd_steady` | 8.6 | 730 curves computed numerically (mission-independent mathematics) |
| of which required SNR | 7.8 | 45 018 calls, 2 919 computed |
| of which polarisation GLRT loss | 5.2 | 428 computed |
| margin reuse `margin.reuse` | 12.0 | the plans re-solved at the reused levels |
| Ku tracking budget `tracking.budget` | 5.7 | 7 assemblies |
| scheduler `scheduler.schedule` | 4.4 | `scanorder.sector_scan`, `face_uv` / `lattice` 2.8 |
| waits for worker processes | ~21 | work done in pools, not seen by the profiler |

Consequence for decision 3: the closed form alone (no search) cannot reach < 1 s (x30 needed). The time goes to
the layer A mathematics evaluated per position (Pd, required SNR, losses), the margin reuse and the scan lattice.

### 8.6 Levers accepted (user, 11 December 2026: "go pour 1-5") and a correction

1. Detection tables of layer A (Pd curves, required SNR, GLRT loss) prepared once, mission-independent.
2. Fewer evaluations per volume. **Correction (reading the code after the go)**: the per-position cost is already
   avoided (a cold sky: one solve at boresight scaled by the scan factor, `_range_parts`); the 22 509 `solve_look`
   come from the **catalogue of candidate waveforms**, which RULES still enumerates whole: on mission_example
   1 512 (S02, 500 km) to 3 276 (S01, S03) candidates per volume, centre and spacing (2 integrations x 6 TX variants
   filtered to 2 x 8 bandwidths x 10 N x 13 pulses x Doppler windows). The lever becomes a constructed catalogue
   (values to be asked).
3. Margin reuse without re-solving the plans (time scaled to the reallocated level, the reallocation kept).
4. Ku budget once per volume.
5. Scan lattice cached per face and spacing.

### 8.7 What is coded (11 December 2026; nothing run yet but imports)

- Switch: mission global `planner` = `LIGHT` (`rules.kind_of`, `is_light`, `rules.plan(mission, kind=LIGHT)`); every
  sector marked `_rules` and `_light`; `rules.running(on, light)`; the result says `planner: {kind: LIGHT}`.
  Parameters `[tool.light]` in `radar_system.toml` (status D).
- Lever 1 (every planner, bit-identical): `detection._steady_curve` reads / writes one `.npy` per (n, Pfa) under
  `cache/radar/rf/pd/v1_<grid>/` (git-ignored; written atomically; `RADAR_PD_STORE=0` turns it off).
- Lever 2: `optimizer.candidate_waveforms` for a LIGHT sector: the first `bandwidths` (2) bandwidths meeting the
  resolution, single beam + partition x4, N in `n_pulses` (1, 2, 4, 8, 16, 32), the longest pulse the volume allows
  and the longest at or under 1/10 of it, no extra Doppler weighting: **128 candidates** on mission_example (RULES
  1 512-3 276; the agile noncoherent variants make 128 rather than 96). One frequency (the rule's centre, no fall-back
  to the other quiet centres; an encumbered spectrum still evaluates its coarse centres), one spacing per range class
  (`fixed_modes_*`), `global_passes` 1, `confirm_replans` 0.
- Lever 3: `margin._solve` in a LIGHT run: `reuse_corrections` (1) correction, then, still over the ceiling, the
  nominal revisits kept and flagged (no bisection); the ranges at the real revisits not re-solved.
- Lever 4: `tracking.budget` in a LIGHT run keeps each volume's Ku budget by a key without its revisit (the margin
  reuse keeps targets and false alarms per second), reset at the start of each LIGHT plan.
- Lever 5 (every planner, bit-identical): `scanorder.face_uv` and the scan order's lattices kept per process.
- L3: Calculate > "LIGHT plan (no search)", badge LIGHT PLAN, kept selector "light"; `tool.loop.replan_planner` =
  LIGHT (the in-play re-planning, decision 4).

### 8.8 First LIGHT measurements (mission_example, 11 December 2026)

Three plans in a row in one process (`RADAR_MAX_WORKERS=1`, no profiler; the play's re-planner keeps its process,
so the warm figure is the one of the play), verdict OK and S01-S03 OK in every plan:

| Planner | 1st plan (cold process) | 2nd | 3rd |
|---|---|---|---|
| RULES | 75.2 s | 28.3 s | 31.7 s |
| **LIGHT** | **21.5 s** | **5.7 s** | **6.0 s** |

Fix found on the way (lever 4): the Ku budget's key held the waveform's Pfa, which the margin reuse divides by the
revisit factor (false alarms per second kept): left out of the key; 6 Ku budgets per plan instead of 18 (S02 and S03
change for real after the reuse: the relief's listening range, the false-alarm scale). With the pool (default
workers) the cold LIGHT plan is slower (35.4 s under the profiler against 30.9 s sequential): cold workers.

Warm LIGHT plan profiled (6.0 s): the Ku budget 3.6 s (S2 confirmation margins `tracking.s2_vec` 3.0 s, of which
`_tx_gain` 1.5 s), `optimizer.face_overlap` 1.0 s, the scheduler 0.55 s, the margin reuse 0.57 s; **the search
plans themselves 0.3 s**. Target < 1 s (decision 1) not met: x6.

### 8.9 Levers 6-7 (user "go", 11 December 2026)

- Lever 6 was proposed as the S2 margins of the Ku budget, lever 7 as the face overlap; coded as:
  - `tracking.ConfirmStats`: objects built with the same arguments share their memo in the process
    (`_CONFIRM_MEMOS`), and `s2_min_margins` is kept in it (the touch parts and the margins were rebuilt by every
    sector budget of every assembly);
  - `optimizer.face_overlap`: its geometry (owner, solid angle, scan angles from each face) kept per (raster,
    selection) (`_overlap_geometry`).
  Both bit-identical, for every planner (the code comments call both "lever 7").
- mission_example, three LIGHT plans in one process: **21.6 s / 1.67 s / 1.66 s** (6.0 s warm before), verdict OK;
  a cold and a warm plan with the diagnostics compared as JSON: identical.
- Caveat: the same mission three times is the best case of the caches; in the play the mission of each instant
  changes (navigation, sky): the real figure is the one of the re-planning on TEST_MOON_RV_ATTACK (L4).

### 8.10 L4 ablation of LIGHT against the exact (11 December 2026)

`python tools/rule_planner/ablation.py light --light` (option added), the 8 reference missions of V6.55.1 with a mission
file, TEST_MOON_RV_ATTACK and TEST_MOON_VELOCITY_FRAME against their kept exact; `tools/rule_planner/results/ablation_light.md / .json`,
558 s for the 10 cases (cold plans, pool on: 7-121 s each, not the play's warm figure).

- Energy (sum over faces) per volume, LIGHT / exact, 41 volumes: **median x1.18, 90 % x1.84**; 11 within +/-10 %,
  none better, 30 above +10 % (RULES "final", section 7.5: median x1.00, 46 of 51 within +/-3 %). Worst:
  TEST_MOON_VELOCITY_FRAME S03 x462 (relieved in the exact of V6.55.1: the same artefact as RULES' x8.34), KV x2.35,
  B3_EDGE x2.33, T_DEBRIS x2.28, T_DECOY x1.96, E_RV_SPJ x1.84.
- **Verdicts OK -> not OK in 4 missions**: mission_environment (E_RV_SPJ range 462 km for 500), synthetic_mix (KV
  412 km for 500), TEST_MOON_VELOCITY_FRAME (SP 702 km for 800), target_library (F4 and ship energy, five revisits). Unchanged
  elsewhere (TEST_MOON_RV_ATTACK OK -> OK).
- Two patterns: (a) the short, fast, energy-limited volumes (RV class) get the class spacing 2.0 where the exact takes
  1.3: range short; (b) many volumes reach far beyond their request (S01 8219 km for 5000, A1_TRIM 4725 for 2000) at
  x1.1-x1.4 the energy: the two pulses of the catalogue are too coarse (the shortest is 1/10 of the longest), the plan
  pays a pulse longer than the need.
- **Decision 2 (+/-10 %) not met.** To decide with the user (section 8.11).

### 8.11 LIGHT v2 (user "go", 11 December 2026)

- Pulses: `[tool.light] pulse_ratios` = 1, 1/3, 1/10, 1/30 of the longest the volume allows (each the longest of the
  search space under the ratio); replaces `pulse_short_ratio`.
- Spacings: `[tool.light] spacings_hpbw` = 1.4 (at the frequency choice), then 2.0 and 1.3 at the frequency kept;
  replaces the spacing per range class.
- Catalogue: 256 candidates per volume on mission_example (v1 128); pulses S01 / S03 50, 100, 600, 1999.8 us, S02 5, 20,
  50, 200 us.

LIGHT v2 ablation (`ablation.py light_v2 --light`, same 10 cases; plan times not valid: a TEST_MOON_RV_ATTACK LIGHT plan ran at the
same time): energy per volume LIGHT / exact, 41 volumes: **median x1.00, 90 % x1.29, 30 within +/-10 %** (v1 11), 2
better, 9 above. **No verdict OK -> not OK any more** but in mission_target_library (NOK in the exact already: T_DEBRIS,
T_DECOY, T_RV_RETRO, T_SHIP revisits and the ship energy worse; F1 energy, T_RV / T_RV_RETRO ranges, T_RV no longer
shed better). The largest ratios are volumes the exact leaves short of their range where LIGHT reaches it (T_DEBRIS
164 km against 77, asked 300; T_RV_RETRO 857 against 370, asked 800: x1.73), T_SHIP x1.55, and
TEST_MOON_VELOCITY_FRAME S03 x8.25 (relieved in the exact of V6.55.1, the artefact of section 7.5). KV x2.35 -> x1.29
(517 km for 500), E_RV_SPJ and TEST_MOON_VELOCITY_FRAME SP back to OK.

### 8.12 Version lock of the play removed (user, 11 December 2026)

`radar/loop/plan.rebuild` no longer refuses a rebuilt plan that differs from the kept calculation (the user: "supprime ce
verrou débile de version"): the play runs the rebuilt plan (the current model's) and the plan carries the differences
under "differs"; `sim.radar_run` says it and writes `plan_differs` (their count) in the run's meta;
`tests/test_loop.py` adapted. TEST_MOON_RV_ATTACK: a LIGHT plan at t_nav added to the kept calculations (the two exact ones
kept), 174.6 s cold while the ablation ran, verdict OK. Status (14 December 2026): since the play no longer rebuilds a
kept calculation (section 7.3 status note), `sim.radar_run` writes `plan_differs` = 0 in every run's meta.

### 8.13 TEST_MOON_RV_ATTACK played headless with the LIGHT re-planning (11 December 2026)

`python -m sim.radar_run "scenarios/TEST_MOON_RV_ATTACK.json"` (the LIGHT plan kept at t_nav = 330 s, period 60 s, attitude 2 deg):
550 s of scenario played in 1 399 s, 846 210 looks, 6 634 detections, 16 re-plannings, every one 2 / 2 volumes planned,
**64-135 s each** (median ~85 s; RULES in RP-P6t: ~200 s). Six attitude re-plannings at t = 251-256 s, one per
second: the ship turns faster than 2 deg/s and each plan is computed at its own instant (headless: synchronous).

Profile of a LIGHT plan of TEST_MOON_RV_ATTACK's mission at t_nav (sequential): cold 132 s; the same mission again 37 s (under the
profiler), of which **the Ku track-update budget 34 s** (`tracking._track_update` x404, `cheapest` 17 s, the clutter
gain of the Ku looks `_clutter_gain` 15 s, `_accuracy_kappa` 10 s, 420 000 `radar_model.coherent_blocks`, scipy `sf` 6.5 s); the
search plans 0.9 s. On TEST_MOON_RV_ATTACK the search planning is no longer the cost: the tracking budget (AT of the track
brackets, Ku looks against the surfaces' clutter) is, outside the levers 1-7.

### 8.14 Track budget: lever c done, a to frame (user "a, c, et b si nécessaire", 11 December 2026)

- Lever c (every planner, bit-identical): `tracking._clutter_gain` kept per (look space, target, surfaces), each
  surface's beta / rho factors per (look space, target, velocities, closing speed, spread); `_accuracy_kappa` (track
  look + kappa, deterministic) kept on the look space per (candidate, mode, SNR gain, velocity span, track target, Ku
  frequency, RX option, pointing law). TEST_MOON_RV_ATTACK LIGHT plan at t_nav computed with and without them: identical JSON,
  diagnostics included.
- TEST_MOON_RV_ATTACK, the same mission twice in one process: 114 s cold, **10.2 s** warm (20.2 s before c, 37 s profiled
  before). Plans at successive instants in one process (t = 330, 390, 450, 251, 252, 510 s): **108 s then ~65 s each**,
  even one second apart: the caches do not carry over the instants (the navigation and the sky change their inputs).
- Profile of the plan at 252 s after the one at 251 s (56 s under the profiler): **the sky noise rise 41 s**
  (`optimizer.sector_sky` -> `sky.rise_k` / `body_rise_k`, `_disk_sum` 18.7 s and `_near_sum` 13.6 s already
  compiled, `optimizer._subsampled_rise` 34 s: the Earth / Moon near the ship, refined cells); the Ku track budget 12 s
  (`montecarlo.miss_chain_pds` 4.4 s, the clutter gain at new clutter ratios 3.6 s). The search plans themselves stay small.
- Lever a (user "go", thresholds 0.5 deg, 2 %, 300 s, `tool.light.sky_reuse_*`, status D), in-play LIGHT re-plans
  only (radar/loop/replan.py, both re-planners, through `rules.replan_reuse`):
  - the whole sky of the previous re-plan taken again when every body and the galactic frame moved less than 0.5 deg
    in the ship frame, every angular radius changed less than 2 %, the rest of the sky equal, the previous re-plan at
    most 300 s older (`rules.reuse_sky`): never fires on TEST_MOON_RV_ATTACK, whose ship keeps the Moon fixed (0.000 deg) while
    the Sun and the galaxy turn 1.7 deg a minute (2.7 deg a second in the turn at 251-256 s);
  - so the same thresholds also per body (`sky.body_rise_k` through `sky._body_rise_reused`, keyed by body, band,
    frequency, RX option, face frame and the beam directions): the Moon's rise, the cost, is taken again, the Sun's
    and the galaxy's computed. An approximation (the body's rise of a nearby instant), off outside re-planning.
- TEST_MOON_RV_ATTACK, successive re-plans in one process (330, 390, 450, 510, 251, 252, 253, 256 s): 108 s (first), then
  **22, 40, 21 s**, 55 s (251: back in time, nothing reused), **19-20 s** in the fast turn. Plan at 390 s after 330 s
  against a fresh one: identical JSON (loads, statuses, frequencies, verdict).
- Profile of the 390 s re-plan (25.6 s under the profiler): the Ku track / confirmation budget 19 s again first
  (`_track_update` 12.9 s: `ku_look` 6.2 s, `miss_chain_pds` 4.4 s, the clutter gain 4.0 s at the new clutter
  ratios), sky 9.8 s (the Sun and galaxy, the refined cells, the environment). Lever b (a constructed Ku catalogue)
  would act on `ku_look` and the clutter gain: its values to ask the user.

### 8.15 One attitude re-plan per turn (user "Appliquer le déclencheur d'attitude", 11 December 2026)

- Before: a re-plan every second while the ship turned faster than 2 deg/s (TEST_MOON_RV_ATTACK 251-256 s: six re-plans, each
  out of date before the next). Now (`radar/loop/replan.Replanner.attitude_due`, both re-planners): once the ship has
  turned by `tool.loop.replan_attitude_deg` (2 deg) since the plan played, the re-plan waits until it turns slower
  than `tool.loop.replan_settle_dps` (0.5 deg/s, D) over the last second of its own navigation (past only), or until
  `tool.loop.replan_hold_max_s` (30 s, D) after the turn was first seen; the periodic re-plans unchanged.
- TEST_MOON_RV_ATTACK, triggers replayed on its navigation (no plan computed): 16 re-plans -> **11** (0 s attitude, 30, 90,
  150, 210 s period, **257 s attitude** at the end of the turn instead of 251-256 s, 270 s period, 337 s attitude,
  390, 450, 510 s period).
- tests/test_pointing.py::test_attitude_triggers_a_replan adapted (slow turn: at the angle; fast turn: after the hold);
  not run yet (since passed with tests/test_pointing.py, 12 December 2026).

### 8.16 Names shown to the user (user, 11 December 2026)

- The planners are shown as **REFERENCE** (identifier EXACT), **RULES STANDARD** (RULES) and **RULES LIGHT** (LIGHT):
  Calculate menu and button, badges (REFERENCE PLAN, RULES STANDARD PLAN, RULES LIGHT PLAN, "· OUTDATED"), the
  Results window titles, the kept-calculation selector ("Kept calculation"), the tooltips of the load bar and of the
  Profile, the Radar Mission Player's question, the play's stage lines. `rules.display_name(kind)` gives the name.
- Option 1 of the user: the identifiers in the code, the work files (kept calculations, `planner.kind`) and the
  parameters (`tool.loop.replan_planner = "LIGHT"`) are unchanged; the documentation already written keeps its words.
- ESTIMATE (the fast estimate) is kept as it is for now (user, same day); replacing it with RULES LIGHT was considered
  (measure first: its time per instant on a TEST_MOON_VELOCITY_FRAME profile, the estimate's functions LIGHT lacks) and
  deferred.

### 8.17 Calculate menu and Cancel (user, 11 December 2026)

- Choosing a kind in the Calculate menu no longer launches it: the button does. The RULES LIGHT entry says "reduced
  catalogue" (it still picks the cheapest of 256 waveforms per volume: not "no search"), its tooltip gives the
  measured times.
- Cancel stayed on "Cancelling..." because the stop was checked only between volumes and at each assembly. Now it is
  also checked at each centre's ranges and each sky summary of a volume (`_freq_ranges`, `_sky_and_env`), in each Ku
  budget and track update (`_ku_freq_task`, `_track_update`), and every 0.2 s while waiting for the worker pool
  (`optimizer._completed_or_cancel`: frequencies of a volume, Ku budgets, track costs). The relief stage no longer
  swallows a Cancel (its `except Exception`). The tasks already running in a worker end there, their results unused.
  Not run yet.

### 8.18 Kept calculations of several types at one instant (user, 11 December 2026)

- Every calculation stays kept with the mission (M2, no cap). Since 10 December the mission sent to a calculation
  holds the type asked (`global.planner`), so its signature never matched the mission edited: a calculation just
  made was "stale" / OUTDATED at once. Now `sim/document.mission_signature` leaves `global.planner` out;
  `ui/common/kept_results.add` (M1) replaces only at the same instant, same mission **and same type**: REFERENCE, RULES
  STANDARD and RULES LIGHT at one instant are kept side by side.
- The play's plan cache: one file per type (`radar/loop/plan.cache_path(..., kind)`, `_rules` / `_light` suffix; the
  REFERENCE files keep their name), and a cache is taken only for the same type (`rebuild`). TEST_MOON_RV_ATTACK's LIGHT plan
  cache renamed accordingly. Tests added in test_sim (kept calculations) and test_loop (cache path); not run yet (since
passed with test_sim and test_loop, 12 December 2026).

### 8.19 Cancel at once, Delete a kept calculation (user, 11 December 2026)

- Cancel asks first ("Stop the calculation now?"); yes stops it at once: the calculation runs in a calculation
  process of its own (`ui/common/calc_process.py`, kept between calculations so its caches stay warm), killed with its
  worker processes (psutil, the whole tree) within 0.1 s; the next calculation starts a fresh process (cold start).
  The parts already done stay on disk and a new calculation of the same mission resumes after them. The cooperative
  checks of 8.17 stay for the headless runs. Closing the tool kills the calculation process too.
- Results: a Delete button beside "Kept calculation" (shown as soon as one calculation is kept): the calculation
  shown removed after a confirmation (`kept_results.remove`, `prep.delete_result`), the last one left shown, the
  Results closed when none is left; written at the next save. No "Delete stale" (user).
- Not run yet; to check on screen.
