# Rule-based planner: specification and step tracker

Opened on 10 December 2026 (the user, after the question / answer pass on the RF model). Status of each step: this
file and `MVP_progress.toml` (phase `RP`).

## 1. Why

- The **exact optimiser** (`core/plan/optimizer.py` with `core/plan/margin.py`, the relief of `core/plan/redundancy.py`) seeks a
  perfect optimisation of the instant under the model's hypotheses: frequency grids, the whole waveform catalogue per
  scan bin, every beam spacing at every frequency, receive weightings, Pfa candidates, multibeam variants, the margin
  reuse solver, the relief's second pass. Minutes per instant (8 to 52 min on the test missions), 25 to 45 hours for a
  time profile. No radar plans this way and it is not tenable in real time.
- The **fast estimate** (`core/estimate/cost_estimate.py`, `cost_table.json`, `cost_profile.py`) is RF for the energy and the
  reach (same equations, simplified choices) but **mimics** the exact for the S time (a lower bound raw, up to x27 per
  cell; the recalibration ratio of `core/estimate/calibration.py` carries it), and that ratio, measured at the exact's instant,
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
| 3 | missions of the ablation | the 10 frozen reference cases, KKV test, MOONTEST_VELOCITY |
| 4 | acceptance | no threshold imposed: the gap reported, the user decides per dimension; a verdict OK -> NOK flagged red |
| 5 | RF physics | declared closed at V6.55.1, no code change |
| 6 | version of the planner | V6.60.0 at the end of P4, then raised per step |
| 7 | follow-up | this file; phase `RP` of the progress page |
| 8 | P6 (re-planning in the play) | right after P5, before the rest of V2; the x100 pace of the player stays in V2 |

## 5. Steps

| Step | Content | State |
|---|---|---|
| P0 | Inventory: every decision of the exact chain (optimiser, margin, relief, saturation) classified A / B / C; the exact's real choices read on the reference missions (frequencies, spacings, weightings, multibeam modes, PRF regimes, pulses) to ground the rules | **done** 10 December 2026 (section 6) |
| P1 | Environment corrections tabulated: sky rise as a function of (beam-to-body distance, apparent radius) per band, surface clutter, jamming; accuracy against the full model | **done as measured** 10 December 2026: the environment corrections are not where the time goes; the Ku budget's centres were (section 7.1); no table built |
| P2 | Constructive waveform: PRI from the range and the closing speed, bandwidth from the resolution, the longest pulse allowed, N by inverting the cumulative criterion per scan bin, frequency by default moved only for an exclusion or a jammer; spacing, weighting, multibeam by rule | **done** (first version, values D; section 7.2) |
| P3 | Allocation: rules B kept; reallocation PRIO_TRACK / PRIO_SEARCH / NO_REALLOC by greedy filling (each volume at its just need, the rest by priority up to its revisit floor or the first saturated resource) | **done** (`allocation.solve_greedy`, section 7.2) |
| P4 | In the mission preparation: the planner replaces the fast estimate and the recalibration in the live display; the exact on demand as a comparison | **done** (section 7.3; the live preview stays the estimate) |
| P5 | Ablation against the exact: per dimension, the loss (energy, S / Ku time per face, range, verdict) and the computing time; the variant "fixed modes per range class" tested; the user decides per dimension | **doing**: first full pass done, the 5 cases with a relief re-run on V6.55.2 (section 7.5) |
| P6 | Re-planning in the mission play (correction M15 of the fixed plan A2) | **coded** (section 7.4), headless trial on KKV test to run |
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

### 6.2 The exact's real choices (45 volumes: 9 reference missions V6.55.1, KKV test, MOONTEST_VELOCITY)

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
  waveforms) or for fast / weak / fluctuating targets (25 km/s KKV class: pulse 100-400 us, N 4-32).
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

- Switch: mission global `planner` = `RULES` (`core/estimate/rules.py`, `rules.plan(mission)`); every sector marked `_rules`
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
  PRIO_TRACK) was already a greedy water-filling (`core/margin._fill`): kept.
- mission_example: 169 s -> **40 s**; energy and time per volume within 0-2 % of the exact, ranges >= asked, verdict
  OK -> OK.

### 7.3 The planner in the mission preparation (P4)

- "Calculate" offers three kinds: **rule-based plan** (the default), **exact (benchmark)**, along the flight plan
  (profile, unchanged). The kind sets the mission's `global.planner` on the frozen copy computed (`RULES` / `EXACT`);
  the progress window, the Results badge (RULE-BASED PLAN, teal / EXACT, green) and the kept selector ("rules" /
  "exact") say which planner made a result. A rule-based result carries `planner: {kind: RULES}` (an exact's result
  is unchanged: no key) and its computing time under `_planner_wall_s` (left out of the plan identity of the radar
  in the loop, so a kept rule-based plan is rebuilt identically by `loop/plan.rebuild`).
- The kept calculation, the radar in the loop and the Radar Mission Player take a rule-based result as they take an
  exact one (same format): the play of a mission no longer waits for hours of exact calculation.
- The fast estimate stays the instant preview under the view (milliseconds, every edit); its recalibration is now
  measured on whatever plan the operator computed (rules by default). Replacing the live preview itself by the
  rules needs the plan under a second: not reached (section 7.5), left for after the MVP.

### 7.4 Re-planning in the mission play (P6, correction M15 of the plan fixed at t_nav)

- `loop/replan.py`: the instants t_nav + k x period (k any integer but 0, `tool.loop.replan_period_s`, 0 = off),
  the mission at each instant **given by the world** (`sim/radar_run.mission_at_fn`: the scenario's navigation and
  sky at t, `sim/engine.mission_at`; the radar never computes where a body is), planned by the rules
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

### 7.5 Ablation against the exact (P5)

Tool: `tools/rule_planner/ablation.py <variant> [--set JSON] [--only cases]` (results `tools/rule_planner/results/
ablation_<variant>.md / .json`, summary `summary.py`); the exact's computing time `time_exact.py`. Cases: the 9
reference missions of V6.55.1 that have a mission file (mission_example_csv has none) and the work files KKV test,
MOONTEST_VELOCITY against their kept exact.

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
  T_DECOY x0.89 (both kept their range), T_KKV_RETRO / T_DEBRIS x0.97; worse: **E_EARTH x1.23** (spacing 1.7: the
  exact's 1.9 is not swept), **VEILLE_KV x1.12** (2.845 GHz / 1.4 instead of 2.770 / 1.3: the frequency chosen at the
  first spacing), MOONTEST S02 x1.11, MOONTEST S03 x8.34 (a relieved volume in the exact; re-run on V6.55.2);
- verdicts: **no OK -> NOK**; target_library better in 3 (F1, F3 energy, T_KKV no longer shed at the peak);
- ranges at the worst scan: all >= the request where the exact's are, T_DECOY 372 km (exact 383, both short of 800 by
  structure);
- rule-based computing time: 24 s (veille500) to 451 s (target_library), 51 s on mission_example (exact 169 s); the
  exact's time on every case: `time_exact.py`, running.

Re-run on V6.55.2 (the relief's false alarms change the exact): mission_example, mission_frames,
mission_redundancy_demo, KKV test, MOONTEST_VELOCITY (the other five have no relief: their results stand).

Variant **fixed modes per range class** (`--set '{"fixed_modes": true}'`: one spacing per class, below 1000 km 2.0,
1000-5000 km 1.4, beyond 1.4): run on the 8 missions; results to read.

### 7.6 False alarms of a relief (V6.55.2, user 10 December 2026)

Seen by the user in the play: false alarms in S01, none in S02 relieved by S01. The plan's budget counted the relieving
volume's range cells out to its own range only, and the engines drew a false alarm's range up to the pointing's own
volume range. Now (`tracking.sector_budget`, `loop.outcome.listen_weights`, both engines): a relieving volume's
positions in the relief cells test the cells out to the relieved range (more false alarms, more Ku confirmation), their
share of the (volume, face)'s false alarms follows their range extent, drawn out to that range. Test
`tests/test_rules.py::test_relief_false_alarms`. The exact changes where there is a relief: V6.55.2, N3 and refreeze.

The user's remark that follows (to frame after P6): a volume could offer a farther watch wherever its waveforms meet
another class's need (`redundancy.need_met` over its whole extent), at the cost of the false alarms of the cells added,
the eclipse of a longer reception and the processing.
