# Rule-based planner: specification and step tracker

Opened on 10 December 2026 (the user, after the question / answer pass on the RF model). Status of each step: this
file and `MVP_progress.toml` (phase `RP`).

## 1. Why

- The **exact optimiser** (`core/optimizer.py` with `core/margin.py`, the relief of `core/redundancy.py`) seeks a
  perfect optimisation of the instant under the model's hypotheses: frequency grids, the whole waveform catalogue per
  scan bin, every beam spacing at every frequency, receive weightings, Pfa candidates, multibeam variants, the margin
  reuse solver, the relief's second pass. Minutes per instant (8 to 52 min on the test missions), 25 to 45 hours for a
  time profile. No radar plans this way and it is not tenable in real time.
- The **fast estimate** (`core/cost_estimate.py`, `cost_table.json`, `cost_profile.py`) is RF for the energy and the
  reach (same equations, simplified choices) but **mimics** the exact for the S time (a lower bound raw, up to x27 per
  cell; the recalibration ratio of `core/calibration.py` carries it), and that ratio, measured at the exact's instant,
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
| P1 | Environment corrections tabulated: sky rise as a function of (beam-to-body distance, apparent radius) per band, surface clutter, jamming; accuracy against the full model | todo |
| P2 | Constructive waveform: PRI from the range and the closing speed, bandwidth from the resolution, the longest pulse allowed, N by inverting the cumulative criterion per scan bin, frequency by default moved only for an exclusion or a jammer; spacing, weighting, multibeam by rule | todo |
| P3 | Allocation: rules B kept; reallocation PRIO_TRACK / PRIO_SEARCH / NO_REALLOC by greedy filling (each volume at its just need, the rest by priority up to its revisit floor or the first saturated resource) | todo |
| P4 | In the mission preparation: the planner replaces the fast estimate and the recalibration in the live display; the exact on demand as a comparison | todo |
| P5 | Ablation against the exact: per dimension, the loss (energy, S / Ku time per face, range, verdict) and the computing time; the variant "fixed modes per range class" tested; the user decides per dimension | todo |
| P6 | Re-planning in the mission play (correction M15 of the fixed plan A2) | todo |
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
